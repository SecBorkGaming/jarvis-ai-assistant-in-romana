import os, re, time, threading, webbrowser, requests, yt_dlp
from youtube_transcript_api import YouTubeTranscriptApi
from datetime import datetime

JARVIS_DIR = os.path.dirname(os.path.abspath(__file__))
MEM_FILE = os.path.join(JARVIS_DIR, "jarvis_learned.txt")
THOUGHT_FILE = os.path.join(JARVIS_DIR, "jarvis_thoughts.txt")

def log_live(msg):
    ts = datetime.now().strftime("%H:%M:%S")
    line = f"[{ts}] {msg}"
    print(line)
    try:
        with open(THOUGHT_FILE, "a", encoding="utf-8") as f:
            f.write(line + "\n")
    except Exception:
        pass

def clean_text_for_speech(text):
    # Scoate blocurile <think>...</think>
    text = re.sub(r"<think>.*?</think>", "", text, flags=re.DOTALL)
    # Daca modelul a pus "Thinking Process:" fara tag, pastram doar partea finala daca exista dublu newline
    if "Thinking Process:" in text:
        parts = re.split(r"\n\s*\n(?=[A-ZĂÂÎȘȚ0-9])", text)
        # Cautam ultima bucata care nu e parte din analiza in engleza
        for p in reversed(parts):
            if not any(k in p for k in ["Analyze the Request", "Analyze the Source", "Persona:", "Constraints:", "Thinking Process"]):
                text = p
                break
    # Scoate simboluri markdown (*, **, #, _, `)
    text = re.sub(r"[*#`_]+", "", text)
    # Curata spatii si linii multiple
    text = re.sub(r"\n{2,}", "\n", text).strip()
    return text

def extract_yt_id(text):
    m = re.search(r"(?:v=|youtu\.be/|shorts/)([A-Za-z0-9_-]{11})", text or "")
    return m.group(1) if m else None


def get_media_is_playing():
    try:
        import asyncio
        from winsdk.windows.media.control import (
            GlobalSystemMediaTransportControlsSessionManager as MediaManager,
            GlobalSystemMediaTransportControlsSessionPlaybackStatus as PlaybackStatus,
        )
        async def _check():
            mgr = await MediaManager.request_async()
            sess = mgr.get_current_session()
            if not sess:
                return None
            info = sess.get_playback_info()
            return info.playback_status == PlaybackStatus.PLAYING
        return asyncio.run(_check())
    except Exception:
        return None

def _video_end_timer(title, duration_sec):
    time.sleep(duration_sec)
    log_live(f"[AUTO_YT] Video-ul '{title}' s-a terminat (durata: {duration_sec}s).")

def search_and_learn(query, open_browser=True):
    query = (query or "").strip()
    if not query:
        query = "Geometry Dash tutorial"

    duration = None
    vid_id = extract_yt_id(query)
    if vid_id:
        url = f"https://www.youtube.com/watch?v={vid_id}"
        title = f"Video YouTube ({vid_id})"
        log_live(f"[AUTO_YT] Link direct detectat: {url}")
        try:
            with yt_dlp.YoutubeDL({"quiet": True, "extract_flat": False}) as ydl:
                info = ydl.extract_info(url, download=False)
                if info:
                    title = info.get("title") or title
                    duration = info.get("duration")
        except Exception:
            pass
    else:
        log_live(f"[AUTO_YT] Caut primul video pentru: {query}")
        ydl_opts = {"quiet": True, "extract_flat": True, "default_search": "ytsearch1"}
        try:
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                info = ydl.extract_info(f"ytsearch1:{query}", download=False)
                entries = info.get("entries") or []
                if not entries:
                    return "Nu am gasit niciun video pe YouTube."
                vid = entries[0]
                vid_id = vid.get("id")
                title = vid.get("title", "Video necunoscut")
                duration = vid.get("duration")
                url = f"https://www.youtube.com/watch?v={vid_id}"
        except Exception as e:
            log_live(f"[AUTO_YT] Eroare cautare: {e}")
            return f"Eroare la cautarea pe YouTube: {e}"

    if open_browser:
        webbrowser.open(url)
        if duration:
            log_live(f"[AUTO_YT] Am deschis: {title} (durata: {int(duration)}s)")
            start_ts = time.time()
        else:
            log_live(f"[AUTO_YT] Am deschis: {title}")
            start_ts = None

    transcript_text = ""
    try:
        log_live("[AUTO_YT] Extrag transcriptul...")
        ytt = YouTubeTranscriptApi()
        fetched = ytt.fetch(vid_id, languages=["ro", "en"])
        transcript_text = " ".join([s.text for s in fetched])[:6000]
        log_live(f"[AUTO_YT] Transcript extras ({len(transcript_text)} caractere).")
    except Exception as e:
        log_live(f"[AUTO_YT] Fara transcript ({e}), folosesc titlul.")

    if transcript_text:
        prompt = (
            f"Raspunde DOAR in romana, direct, in 3-5 propozitii scurte, FARA asteriscuri, FARA formatare markdown, "
            f"FARA proces de gandire. IMPORTANT: Textul de mai jos este spus de creatorul/youtuberul din videoclip, NU de utilizator. "
            f"Vorbeste la persoana a treia despre ce a facut creatorul din video (ex: 'creatorul a adaugat...', 'in video se arata...'), NU spune 'ai facut'. "
            f"Videoclip: '{title}'. Ce idei practice si scurte ai invatat din:\n{transcript_text}"
        )
    else:
        prompt = (
            f"Raspunde DOAR in romana, direct, in 3 propozitii scurte, FARA asteriscuri, FARA formatare markdown, "
            f"FARA proces de gandire. Videoclipul '{title}' nu are subtitrari. Spune 3 reguli utile legate de acest subiect."
        )

    try:
        log_live("[AUTO_YT] Trimit la Ollama (my-ai) sa extraga ideile...")
        resp = requests.post(
            "http://localhost:11434/api/generate",
            json={
                "model": "my-ai",
                "prompt": prompt,
                "stream": False,
                "think": False,
                "options": {"num_thread": 12, "num_ctx": 4096, "num_predict": 250},
            },
            timeout=120,
        )
        raw = resp.json().get("response", "").strip()
        summary = clean_text_for_speech(raw)
        if not summary:
            summary = "Am parcurs videoclipul, dar nu am putut extrage idei clare."
        log_live(f"[AUTO_YT] Invatat: {summary}")
    except Exception as e:
        log_live(f"[AUTO_YT] Eroare Ollama: {e}")
        return f"Am deschis videoclipul {title}, dar Ollama a dat eroare: {e}"

    with open(MEM_FILE, "a", encoding="utf-8") as f:
        f.write(f"\n=== [{query}] {title} ({url}) ===\n{summary}\n")

    log_live("[AUTO_YT] Salvat permanent in jarvis_learned.txt")
    if open_browser and duration and 'start_ts' in locals() and start_ts:
        elapsed = time.time() - start_ts
        remaining = int(duration - elapsed)
        if remaining > 0:
            log_live(f"[AUTO_YT] Astept {remaining}s pana se termina videoclipul (monitorizez Play/Pause)...")
            pause_streak = 0
            waited = 0
            while waited < remaining:
                time.sleep(1)
                waited += 1
                is_playing = get_media_is_playing()
                if is_playing is False:
                    pause_streak += 1
                else:
                    pause_streak = 0
                if pause_streak >= 3:
                    log_live("[AUTO_YT] Am detectat ca videoclipul este pe pauza.")
                    print("\nJarvis: Videoclipul este pe pauza. Continuam vizionarea sau ma opresc? (ai 15s sa raspunzi: continua / stop)")
                    try:
                        import msvcrt
                        ans = ""
                        t0 = time.time()
                        while time.time() - t0 < 15:
                            if msvcrt.kbhit():
                                ans = input().strip().lower()
                                break
                            time.sleep(0.2)
                    except Exception:
                        ans = ""
                    if any(k in ans for k in ["continua", "da", "play", "hai"]):
                        log_live("[AUTO_YT] Continui vizionarea...")
                        pause_streak = 0
                        continue
                    else:
                        log_live("[AUTO_YT] Oprit la pauza / fara raspuns.")
                        return "Am oprit vizionarea pentru ca videoclipul a fost pus pe pauza si nu am primit confirmare sa continui."
            log_live(f"[AUTO_YT] Video-ul '{title}' s-a terminat. Acum raspund!")
    return f"Am invatat din {title}. {summary}"
