import os
JARVIS_DIR = os.path.dirname(os.path.abspath(__file__))

def load_learned_memory(max_chars=2500):
    mem_path = os.path.join(JARVIS_DIR, "jarvis_learned.txt")
    if not os.path.exists(mem_path):
        return ""
    try:
        with open(mem_path, "r", encoding="utf-8", errors="ignore") as mf:
            return mf.read()[-max_chars:].strip()
    except Exception:
        return ""

import gd_agent
import auto_yt
import speech_recognition as sr
import requests
import os
import re
import glob
import json
import time
import io
import base64
import wave
import queue
import socket
import shutil
import sys
import asyncio
import threading
import random
import edge_tts
import pygame
import subprocess
import webbrowser
import pyautogui
import pydirectinput
import psutil
import keyboard
import mss
from PIL import Image
from datetime import datetime
from urllib.parse import quote
from collections import deque
from duckduckgo_search import DDGS

# --- CONFIGURARE ---
DESKTOP = os.path.join(os.path.expanduser("~"), "Desktop")
MEMORY_FILE = os.path.join(JARVIS_DIR, "jarvis_memory.json")
LOG_FILE = os.path.join(JARVIS_DIR, "jarvis_logs.txt")
AUDIO_WAV = os.path.join(JARVIS_DIR, "jarvis_local.wav")
AUDIO_MP3 = os.path.join(JARVIS_DIR, "jarvis_reply.mp3")
PIPER_MODEL = os.path.join(JARVIS_DIR, "piper_voices", "ro_RO-mihai-medium.onnx")
FALLBACK_VOICE = "ro-RO-EmilNeural"
WAKE_WORDS = ["jarvis", "jarviz", "gervis", "giarvis", "jervis", "parbriz"]

pyautogui.FAILSAFE = False
pygame.mixer.init()
ISTORIC = deque(maxlen=14)
_ocr_reader = None
_piper_voice = None
_whisper_model = None
bot_activ = False
_comenzi_queue = queue.Queue()

# --- VERIFICARE INTERNET & WHISPER OFFLINE ---
def are_internet(timeout=1.5):
    try:
        socket.create_connection(("8.8.8.8", 53), timeout=timeout).close()
        return True
    except OSError:
        return False

def get_whisper_model():
    global _whisper_model
    if _whisper_model is None:
        from faster_whisper import WhisperModel
        print("[STT] Încarc Faster-Whisper local (base) pentru mod offline...")
        _whisper_model = WhisperModel("base", device="cpu", compute_type="int8")
    return _whisper_model

# --- ÎNCĂRCARE VOCE LOCALĂ PIPER ---
if os.path.exists(PIPER_MODEL):
    try:
        from piper.voice import PiperVoice
        print("[TTS] Încarc vocea locală Piper (ro_RO-mihai-medium)...")
        _piper_voice = PiperVoice.load(PIPER_MODEL)
        print("[TTS] Voce locală activă (offline, latență zero)!")
    except Exception as e:
        print(f"[TTS] Nu am putut încărca Piper ({e}), folosesc fallback edge-tts.")

def vorbeste(text):
    print(f"Jarvis: {text}")
    if _piper_voice is not None:
        try:
            with wave.open(AUDIO_WAV, "wb") as wav_file:
                wav_file.setnchannels(1)
                wav_file.setsampwidth(2)
                wav_file.setframerate(_piper_voice.config.sample_rate)
                if hasattr(_piper_voice, "synthesize_wav"):
                    _piper_voice.synthesize_wav(text, wav_file)
                else:
                    for chunk in _piper_voice.synthesize(text):
                        wav_file.writeframes(chunk.audio_int16_bytes)
            pygame.mixer.music.load(AUDIO_WAV)
            pygame.mixer.music.play()
            while pygame.mixer.music.get_busy():
                if keyboard.is_pressed("esc"):
                    pygame.mixer.music.stop()
                    print("[BARGE-IN] Oprit cu ESC.")
                    break
                pygame.time.Clock().tick(20)
            pygame.mixer.music.unload()
            return
        except Exception as e:
            print(f"[TTS] Eroare Piper: {e}, trec pe edge-tts...")

    async def _gen():
        comm = edge_tts.Communicate(text, FALLBACK_VOICE, rate="-3%", pitch="-3Hz")
        await comm.save(AUDIO_MP3)

    for incercare in range(2):
        try:
            asyncio.run(_gen())
            pygame.mixer.music.load(AUDIO_MP3)
            pygame.mixer.music.play()
            while pygame.mixer.music.get_busy():
                if keyboard.is_pressed("esc"):
                    pygame.mixer.music.stop()
                    break
                pygame.time.Clock().tick(20)
            pygame.mixer.music.unload()
            return
        except Exception as e:
            if incercare == 1:
                print(f"Eroare audio fallback: {e}")

# --- CORECȚIE CUVINTE ENGLEZĂ STÂLCITE ---
def corecteaza_comanda(text):
    inlocuiri = {
        "stimul": "steam",
        "the buying of i": "the binding of isaac",
        "buying of ice": "the binding of isaac",
        "building mobile": "the binding of isaac",
        "breiv": "brave",
    }
    t = text.lower()
    for gresit, corect in inlocuiri.items():
        t = t.replace(gresit, corect)
    return t

# --- MEMORIE PERSISTENTĂ ---
def incarca_memorie():
    if os.path.exists(MEMORY_FILE):
        try:
            with open(MEMORY_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return []
    return []

def salveaza_memorie(fapt):
    mem = incarca_memorie()
    if fapt not in mem:
        mem.append(fapt)
        with open(MEMORY_FILE, "w", encoding="utf-8") as f:
            json.dump(mem, f, ensure_ascii=False, indent=2)

# --- AGENT MONITOR (LOGURI) ---
def log_event(tip, mesaj):
    linie = f"[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] [{tip}] {mesaj}\n"
    try:
        with open(LOG_FILE, "a", encoding="utf-8") as f:
            f.write(linie)
    except Exception:
        pass

def get_ocr_reader():
    global _ocr_reader
    if _ocr_reader is None:
        import easyocr
        print("[OCR] Încarc modelul de viziune text...")
        _ocr_reader = easyocr.Reader(['en', 'ro'], gpu=False)
    return _ocr_reader

# --- VIZIUNE LIVE (MSS + MOONDREAM + TRADUCERE RO) ---
def captura_ecran_base64(latime_max=800):
    with mss.MSS() as sct:
        raw = sct.grab(sct.monitors[1])
        img = Image.frombytes("RGB", raw.size, raw.bgra, "raw", "BGRX")
        img.thumbnail((latime_max, latime_max))
        buf = io.BytesIO()
        img.save(buf, format="JPEG", quality=75)
        return base64.b64encode(buf.getvalue()).decode("utf-8")

def analizeaza_ecran(intrebare="Descrie scurt ce vezi pe ecran."):
    try:
        img_b64 = captura_ecran_base64()
        payload = {
            "model": "moondream",
            "prompt": intrebare,
            "images": [img_b64],
            "stream": False,
            "options": {"num_thread": 12, "num_predict": 120}
        }
        print("[VIZIUNE] Analizez ecranul cu moondream...")
        resp = requests.post("http://localhost:11434/api/generate", json=payload, timeout=45)
        text_en = resp.json().get("response", "").strip()
        if not text_en:
            return "Nu am putut analiza ecranul."
        tr_payload = {
            "model": "my-ai",
            "prompt": f"Traduce scurt și natural în limba română următorul text. Returnează DOAR traducerea în română:\n{text_en}",
            "stream": False,
            "think": False,
            "options": {"num_thread": 12, "num_predict": 150}
        }
        tr = requests.post("http://localhost:11434/api/generate", json=tr_payload, timeout=120)
        text_ro = tr.json().get("response", text_en)
        return re.sub(r"<think>.*?</think>", "", text_ro, flags=re.DOTALL).strip()
    except Exception as e:
        log_event("VISION_ERROR", str(e))
        return f"Eroare viziune: {e}"

# --- SCANARE AUTOMATĂ JOCURI STEAM ---
def cauta_joc_steam(nume_cautat):
    nume_cautat = nume_cautat.lower().strip()
    foldere_posibile = [
        r"C:\Program Files (x86)\Steam\steamapps",
        r"C:\Program Files\Steam\steamapps",
        r"D:\SteamLibrary\steamapps",
        r"E:\SteamLibrary\steamapps",
    ]
    jocuri_gasite = {}
    for folder in foldere_posibile:
        if not os.path.exists(folder):
            continue
        for acf in glob.glob(os.path.join(folder, "appmanifest_*.acf")):
            try:
                with open(acf, "r", encoding="utf-8", errors="ignore") as f:
                    continut = f.read()
                m_id = re.search(r'"appid"\s+"(\d+)"', continut)
                m_name = re.search(r'"name"\s+"([^"]+)"', continut)
                if m_id and m_name:
                    jocuri_gasite[m_name.group(1).lower()] = (m_name.group(1), m_id.group(1))
            except Exception:
                continue

    for nume_mic, (nume_real, app_id) in jocuri_gasite.items():
        if nume_cautat in nume_mic or all(w in nume_mic for w in nume_cautat.split()):
            return nume_real, app_id
    return None, None

# --- AUTO-PLAY BOT ---
def porneste_bot(mod="clicker"):
    global bot_activ
    if bot_activ:
        return "Botul este deja pornit."
    bot_activ = True
    def _loop():
        print(f"[BOT] Pornit ({mod})")
        if mod == "isaac":
            print("[BOT] Aștept 8 secunde să se încarce jocul...")
            time.sleep(8)
            for _ in range(3):
                if not bot_activ:
                    return
                pydirectinput.press("space")
                time.sleep(1.0)
                pydirectinput.press("enter")
                time.sleep(1.0)
            while bot_activ:
                miscare = random.choice(["w", "a", "s", "d"])
                directie_tras = random.choice(["up", "down", "left", "right"])
                pydirectinput.keyDown(miscare)
                pydirectinput.keyDown(directie_tras)
                time.sleep(random.uniform(0.4, 0.9))
                pydirectinput.keyUp(miscare)
                pydirectinput.keyUp(directie_tras)
        else:
            while bot_activ:
                if mod == "clicker":
                    pydirectinput.click()
                    time.sleep(0.15)
                else:
                    pydirectinput.keyDown("w")
                    time.sleep(1.2)
                    pydirectinput.keyUp("w")
                    pydirectinput.press("e")
                    time.sleep(0.5)
    threading.Thread(target=_loop, daemon=True).start()
    return f"Am pornit botul în modul {mod}."

_bot_processes = []

def porneste_mod_joc(nume_joc):
    global _bot_processes
    opreste_bot()

    bots_dir = os.path.join(JARVIS_DIR, "bots")
    if not os.path.isdir(bots_dir):
        return "Nu găsesc folderul bots in folderul Jarvis."

    if cere_confirmare(f"Vrei să caut întâi informații despre {nume_joc} pe net?"):
        vorbeste(f"Caut acum informații despre {nume_joc}.")
        subprocess.run([sys.executable, os.path.join(bots_dir, "researcher.py"), nume_joc])

    nume_real, app_id = cauta_joc_steam(nume_joc)
    if app_id:
        os.startfile(f"steam://rungameid/{app_id}")
        joc_lansat = nume_real
    else:
        joc_lansat = nume_joc

    p_rec = subprocess.Popen([sys.executable, os.path.join(bots_dir, "recorder.py"), joc_lansat])
    p_play = subprocess.Popen([sys.executable, os.path.join(bots_dir, "player.py"), joc_lansat])
    _bot_processes = [p_rec, p_play]

    return (
        f"Am pregătit modul joc pentru {joc_lansat}. "
        "Apas? Control plus I ca să încep să învăț ?i Control plus P ca să preiau controlul."
    )

def opreste_bot():
    global bot_activ, _bot_processes
    bot_activ = False
    for proc in _bot_processes:
        try:
            proc.terminate()
        except Exception:
            pass
    _bot_processes = []
    return "Am oprit botul și procesele de înregistrare."

# --- MICROFON HIBRID (ONLINE -> OFFLINE WHISPER) ---
r = sr.Recognizer()
r.pause_threshold = 1.8
r.phrase_threshold = 0.3
r.non_speaking_duration = 0.6
r.dynamic_energy_threshold = False
r.energy_threshold = 400
r.pause_threshold = 1.5
r.phrase_threshold = 0.3

with sr.Microphone() as source:
    print("Calibrez microfonul (1 secundă de liniște)...")
    r.adjust_for_ambient_noise(source, duration=1.0)

def asculta(mod="wake"):
    try:
        with sr.Microphone() as source:
            print("[MIC] Ascult...")
            audio = r.listen(source, timeout=None, phrase_time_limit=15)
            print("[MIC] Am captat audio, procesez...")
    except Exception as e:
        print(f"[MIC EROARE] {e}")
        return ""

    if are_internet():
        try:
            comanda = r.recognize_google(audio, language="ro-RO")
            print(f"Auzit [ONLINE]: {comanda}")
            return corecteaza_comanda(comanda.strip())
        except sr.UnknownValueError:
            return ""
        except sr.RequestError:
            print("[STT] Google indisponibil, trec pe Faster-Whisper offline...")

    try:
        temp_wav = os.path.join(JARVIS_DIR, "_jarvis_in.wav")
        with open(temp_wav, "wb") as f:
            f.write(audio.get_wav_data())
        model = get_whisper_model()
        segments, _ = model.transcribe(temp_wav, language="ro", vad_filter=True)
        comanda = " ".join([s.text for s in segments]).strip()
        try:
            os.remove(temp_wav)
        except Exception:
            pass
        if comanda:
            print(f"Auzit [OFFLINE]: {comanda}")
            return corecteaza_comanda(comanda)
        return ""
    except Exception as e:
        log_event("STT_ERROR", str(e))
        return ""

# --- CĂUTARE WEB CU REZUMAT ---
def cauta_web_rezumat(intrebare):
    if not are_internet():
        return "Nu am internet acum pentru căutare web."
    try:
        with DDGS() as ddgs:
            rezultate = list(ddgs.text(intrebare, max_results=3))
        if not rezultate:
            return "Nu am găsit informații relevante pe internet."
        snippeturi = "\n".join([f"- {x.get('title','')}: {x.get('body','')}" for x in rezultate])
        payload = {
            "model": "my-ai",
            "prompt": f"Rezumă în română, în maxim 2 propoziții scurte, răspunsul la întrebarea '{intrebare}' pe baza datelor:\n{snippeturi}",
            "stream": False,
            "think": False,
            "options": {"num_thread": 12, "num_ctx": 2048, "num_predict": 120}
        }
        resp = requests.post("http://localhost:11434/api/generate", json=payload, timeout=120)
        raw = resp.json().get("response", "Nu am putut rezuma.")
        return re.sub(r"<think>.*?</think>", "", raw, flags=re.DOTALL).strip()
    except Exception as e:
        log_event("WEB_ERROR", str(e))
        return "A apărut o eroare la căutarea pe internet."

# --- REMINDER PROACTIV ---
def seteaza_reminder(minute, mesaj):
    def _task():
        time.sleep(max(1, float(minute)) * 60)
        log_event("REMINDER", mesaj)
        vorbeste(f"Memento: {mesaj}")
    threading.Thread(target=_task, daemon=True).start()

# --- AGENT REVIEW LOGURI ---
def analizeaza_loguri():
    if not os.path.exists(LOG_FILE):
        return "Nu există încă loguri de analizat."
    try:
        with open(LOG_FILE, "r", encoding="utf-8") as f:
            ultimele = "".join(f.readlines()[-30:])
        payload = {
            "model": "my-ai",
            "prompt": f"Analizează scurt aceste loguri ale unui asistent AI și spune în 1-2 propoziții în română ce erori sau îmbunătățiri observi:\n{ultimele}",
            "stream": False,
            "think": False,
            "options": {"num_thread": 12, "num_ctx": 2048, "num_predict": 150}
        }
        resp = requests.post("http://localhost:11434/api/generate", json=payload, timeout=120)
        raw = resp.json().get("response", "Totul pare în regulă.")
        return re.sub(r"<think>.*?</think>", "", raw, flags=re.DOTALL).strip()
    except Exception as e:
        return f"Eroare la analiza logurilor: {e}"

# --- UNELTELE LUI JARVIS ---
_astept_raspuns = threading.Event()

def cere_confirmare(intrebare, timeout=25):
    _astept_raspuns.set()
    try:
        vorbeste(intrebare)
        print("[CONFIRMARE] Spune sau scrie: da / nu")
        limita = time.time() + timeout
        while time.time() < limita:
            try:
                sursa, rasp = _comenzi_queue.get(timeout=0.5)
            except queue.Empty:
                continue
            cuvinte = re.findall(r"\w+", rasp.lower())
            rasp = " ".join(w for w in cuvinte if w not in WAKE_WORDS)
            if rasp in ("da", "da da", "da sigur", "sigur", "confirm", "ok", "yes"):
                return True
            if rasp in ("nu", "nu nu", "stop", "no"):
                return False
        return False
    finally:
        _astept_raspuns.clear()

def executa_actiune(actiune, param):
    actiune = actiune.upper().strip()
    param = str(param).strip()
    print(f"[EXECUT] Acțiune: {actiune} | Param: {param}")
    log_event("ACTION", f"{actiune} | {param}")

    comenzi_sensibile = actiune in ("SHELL", "RUN_PYTHON") or (actiune == "HOTKEY" and any(k in param.lower() for k in ["alt+f4", "win+l"]))
    if comenzi_sensibile:
        print(f"\n--- DE EXECUTAT ({actiune}) ---\n{param}\n---")
        if not cere_confirmare("Vrei să execut comanda? Spune da sau nu."):
            log_event("BLOCKED", f"Refuzat: {actiune} {param}")
            return "Am anulat comanda."

    try:
        if actiune == "SEE_SCREEN":
            return analizeaza_ecran(param if param else "Descrie scurt ce vezi pe ecran.")

        elif actiune == "CLICK_TEXT":
            tinta = param.lower()
            reader = get_ocr_reader()
            temp_img = os.path.join(JARVIS_DIR, "_jarvis_screen.png")
            with mss.MSS() as sct:
                sct.shot(output=temp_img)
            rezultate = reader.readtext(temp_img)
            try:
                os.remove(temp_img)
            except Exception:
                pass
            for (bbox, text_gasit, conf) in rezultate:
                if tinta in text_gasit.lower() and conf > 0.3:
                    xs = [p[0] for p in bbox]
                    ys = [p[1] for p in bbox]
                    cx, cy = int(sum(xs) / 4), int(sum(ys) / 4)
                    pyautogui.moveTo(cx, cy, duration=0.5)
                    pyautogui.click()
                    return f"Am dat click pe {text_gasit}."
            return f"Nu am găsit textul {param} pe ecran."

        elif actiune == "LAUNCH_STEAM_GAME":
            nume_real, app_id = cauta_joc_steam(param)
            if app_id:
                os.startfile(f"steam://rungameid/{app_id}")
                return f"Pornesc {nume_real} prin Steam."
            os.startfile("steam://open/games")
            return f"Nu am găsit jocul {param}, dar am deschis biblioteca Steam."

        elif actiune == "START_BOT":
            return porneste_bot(param if param else "clicker")

        elif actiune == "STOP_BOT":
            return opreste_bot()

        elif actiune == "GAME_MODE":
            return porneste_mod_joc(param)

        elif actiune == "SHOW_LOGS":
            log_path = os.path.join(JARVIS_DIR, "jarvis_logs.txt")
            if not os.path.exists(log_path):
                return "Nu exista inca fisierul jarvis_logs.txt."
            with open(log_path, "r", encoding="utf-8", errors="ignore") as lf:
                ultimele = lf.readlines()[-12:]
            text_log = "".join(ultimele).strip()
            print("\n=== ULTIMELE LOGURI ===\n" + text_log + "\n=======================\n")
            return "Ti-am afisat ultimele 12 linii din loguri in consola."

        elif actiune == "AUTO_LEARN_YT":
            return auto_yt.search_and_learn(param, open_browser=True)

        elif actiune == "GD_STATUS":
            st = gd_agent.status()
            return f"Geometry Dash: {st['sessions_count']} sesiuni, dataset={'DA' if st['has_dataset'] else 'NU'}, model={'DA' if st['has_model'] else 'NU'}."

        elif actiune == "GD_PREP":
            return gd_agent.prep_data()

        elif actiune == "GD_TRAIN":
            epochs = int(param) if param.isdigit() else 8
            return gd_agent.train_model(epochs=epochs)

        elif actiune == "OPEN_APP":
            app = param.lower()
            comenzi_rapide = {
                "brave": "start brave", "chrome": "start chrome", "notepad": "start notepad",
                "calculator": "start calc", "calc": "start calc", "cmd": "start cmd",
                "powershell": "start powershell", "explorer": "start explorer", "files": "start explorer",
                "discord": "start discord://", "steam": "steam://open/main", "spotify": "start spotify:",
                "task manager": "start taskmgr", "settings": "start ms-settings:", "setari": "start ms-settings:",
            }
            if app == "steam":
                os.startfile(comenzi_rapide["steam"])
            elif app in comenzi_rapide:
                os.system(comenzi_rapide[app])
            else:
                w, h = pyautogui.size()
                pyautogui.moveTo(w // 2, h - 20, duration=0.3)
                pyautogui.press("win")
                pyautogui.sleep(0.6)
                pyautogui.write(param, interval=0.05)
                pyautogui.sleep(0.6)
                pyautogui.press("enter")

        elif actiune == "NEW_TAB":
            os.system("start brave")
            pyautogui.sleep(0.6)
            pyautogui.hotkey("ctrl", "t")

        elif actiune == "OPEN_URL":
            if not param.startswith("http"):
                param = "https://" + param
            webbrowser.open(param)

        elif actiune == "SEARCH_WEB":
            webbrowser.open(f"https://www.google.com/search?q={quote(param)}")

        elif actiune == "SEARCH_YOUTUBE":
            # Daca userul a cerut sa invete / puna video, redirectionam fortat la AUTO_LEARN_YT
            if any(k in str(comanda_user).lower() for k in ["invat", "învaț", "învăț", "primul", "videoclip"]):
                return auto_yt.search_and_learn(param, open_browser=True)
            webbrowser.open(f"https://www.youtube.com/results?search_query={quote(param)}")

        elif actiune == "WEB_ANSWER":
            return cauta_web_rezumat(param)
        elif actiune == "LEARN":
            rezumat = cauta_web_rezumat(param)
            if rezumat and "eroare" not in rezumat.lower() and "nu am" not in rezumat.lower():
                salveaza_memorie(f"{param}: {rezumat}")
                return f"Am căutat și am memorat despre {param}: {rezumat}"
            return rezumat

        elif actiune == "REMEMBER":
            salveaza_memorie(param)
            return f"Am memorat: {param}."

        elif actiune == "RECALL":
            mem = incarca_memorie()
            if not mem:
                return None
            return "Îmi amintesc următoarele: " + "; ".join(mem)

        elif actiune == "REMINDER":
            if "|" in param:
                minute, msg = param.split("|", 1)
                seteaza_reminder(minute.strip(), msg.strip())
                return f"Am setat un memento peste {minute.strip()} minute."
            return "Format reminder invalid."

        elif actiune == "REVIEW_LOGS":
            return analizeaza_loguri()

        elif actiune == "VOLUME":
            p = param.upper()
            if p == "UP":
                for _ in range(5):
                    pyautogui.press("volumeup")
            elif p == "DOWN":
                for _ in range(5):
                    pyautogui.press("volumedown")
            elif p == "MUTE":
                pyautogui.press("volumemute")

        elif actiune == "MEDIA":
            p = param.upper()
            if p in ("PLAY", "PAUSE", "PLAYPAUSE"):
                pyautogui.press("playpause")
            elif p == "NEXT":
                pyautogui.press("nexttrack")
            elif p == "PREV":
                pyautogui.press("prevtrack")

        elif actiune == "TYPE_TEXT":
            pyautogui.write(param, interval=0.03)

        elif actiune == "HOTKEY":
            keys = [k.strip().lower() for k in param.split("+")]
            pyautogui.hotkey(*keys)

        elif actiune == "SCREENSHOT":
            nume = f"screenshot_{datetime.now().strftime('%H%M%S')}.png"
            cale = os.path.join(JARVIS_DIR, nume)
            with mss.MSS() as sct:
                sct.shot(output=cale)

        elif actiune == "SYS_INFO":
            cpu = psutil.cpu_percent(interval=0.5)
            ram = psutil.virtual_memory().percent
            bat = psutil.sensors_battery()
            baterie = f"{bat.percent}%" if bat else "conectat la priză"
            return f"Procesorul este la {cpu}%, memoria RAM la {ram}%, iar bateria la {baterie}."

        elif actiune == "RUN_PYTHON":
            cod_curent = param
            for incercare in range(1, 4):
                print(f"[CODE #{incercare}] Execut cod Python:\n{cod_curent}")
                log_event(f"RUN_PYTHON_{incercare}", cod_curent)
                local_env = {
                    "os": os, "sys": sys, "subprocess": subprocess,
                    "pyautogui": pyautogui, "pydirectinput": pydirectinput,
                    "psutil": psutil, "shutil": shutil,
                    "time": time, "webbrowser": webbrowser, "glob": glob, "re": re,
                    "json": json, "DESKTOP": DESKTOP, "rezultat": None
                }
                try:
                    exec(cod_curent, local_env)
                    return str(local_env["rezultat"]) if local_env.get("rezultat") else "Am executat comanda."
                except Exception as err:
                    log_event("PYTHON_FIX_NEEDED", f"Încercarea {incercare}: {err}")
                    print(f"[AUTO-FIX] Eroare la încercarea #{incercare}: {err}")
                    if incercare == 3:
                        return f"Am încercat de 3 ori să repar codul, dar a dat eroare: {err}"
                    fix_payload = {
                        "model": "my-ai",
                        "prompt": (
                            f"Codul Python de mai jos a dat eroarea: {err}\n\n"
                            f"Cod:\n{cod_curent}\n\n"
                            "Corectează codul și returnează STRICT doar codul Python valid reparat, "
                            "fără explicații, fără markdown."
                        ),
                        "stream": False,
                        "think": False,
                        "options": {"num_thread": 12, "num_ctx": 2048, "num_predict": 300, "temperature": 0.4}
                    }
                    fix_resp = requests.post("http://localhost:11434/api/generate", json=fix_payload, timeout=120)
                    cod_nou = fix_resp.json().get("response", "").strip()
                    cod_nou = re.sub(r"<think>.*?</think>", "", cod_nou, flags=re.DOTALL).strip()
                    cod_nou = re.sub(r"^```(?:python)?\s*|\s*```$", "", cod_nou, flags=re.IGNORECASE).strip()
                    if not cod_nou:
                        return f"Nu am reușit să repar eroarea: {err}"
                    print(f"\n--- COD REPARAT ---\n{cod_nou}\n---")
                    if not cere_confirmare("Am reparat codul. Îl rulez?"):
                        return "Am anulat comanda."
                    cod_curent = cod_nou

        elif actiune == "SHELL":
            interzise = ["rm -rf", "format ", "del /s", "rd /s", "shutdown /s"]
            if any(x in param.lower() for x in interzise):
                log_event("BLOCKED", f"Comandă periculoasă: {param}")
                return "Comanda a fost blocată pentru siguranță."
            subprocess.Popen(param, shell=True)

    except Exception as e:
        log_event("EXEC_ERROR", f"{actiune} {param} -> {e}")
        return f"Eroare la execuție: {e}"
    return None

# Memorie discreta activata
SYSTEM_PROMPT = """Ești Jarvis, un sistem multi-agent AI pe Windows.
REGULĂ ABSOLUTĂ: Câmpul "reply" trebuie să fie ÎNTOTDEAUNA DOAR în limba română, chiar dacă utilizatorul vorbește în engleză sau în altă limbă.
Răspunde STRICT cu un singur obiect JSON valid, fără text în plus, fără markdown.
Poți returna una sau mai multe acțiuni în lista "steps".

Format obligatoriu:
{"steps": [{"action": "TIP_ACTIUNE", "param": "VALOARE"}], "reply": "Răspuns scurt în română"}

Acțiuni disponibile:
- SEE_SCREEN (param: întrebarea despre ce este pe ecran) - DOAR cand utilizatorul intreaba explicit ce se vede pe ecran.
- CLICK_TEXT (param: textul/butonul de pe ecran pentru click)
- LAUNCH_STEAM_GAME (param: numele jocului din Steam)
- START_BOT (param: "isaac", "clicker" sau "walk_farm") — dacă utilizatorul cere să DESCHIDĂ și să JOACE un joc (ex: Binding of Isaac), pune AMBELE acțiuni în "steps": întâi LAUNCH_STEAM_GAME, apoi START_BOT cu "isaac".
- GAME_MODE (param: numele jocului, ex: "Geometry Dash") ? PORNE?TE EL SINGUR JOCUL, deci NU mai pune ?i LAUNCH_STEAM_GAME! Folose?te folose?te c?nd utilizatorul cere s? porneasc? un joc cu modul de ?nv??are / bot universal (Ctrl+I pentru ?nregistrare, Ctrl+P pentru auto-play).
- STOP_BOT (param: "")
- SHOW_LOGS (param: "") - afiseaza ultimele actiuni si erori din jarvis_logs.txt in consola.
- AUTO_LEARN_YT (param: subiectul de cautat) - OBLIGATORIU de folosit in loc de SEARCH_YOUTUBE ori de cate ori utilizatorul zice "invata", "pune un video", "primul video" sau "de pe youtube". Cauta, deschide automat, extrage transcriptul si memoreaza.
- GD_STATUS (param: "") - verifica cate sesiuni Geometry Dash (.npz) sunt, daca exista dataset si model antrenat.
- GD_PREP (param: "") - combina si curata toate sesiunile Geometry Dash (.npz) in gd_dataset.npz.
- GD_TRAIN (param: numar epoci, ex: "8") - antreneaza modelul CNN pentru Geometry Dash pe CPU si salveaza gd_model.pt.
- OPEN_APP (param: "brave", "discord", "steam", "notepad", "calculator", "spotify", "task manager", etc.)
- NEW_TAB (param: "")
- OPEN_URL (param: adresa site-ului)
- SEARCH_WEB (param: ce să caute pe Google în browser)
- SEARCH_YOUTUBE (param: ce să caute pe YouTube)
- WEB_ANSWER (param: întrebarea pentru căutare live pe internet + rezumat vocal) — DOAR pentru fapte externe/actuale (vreme, știri, prețuri, definiții). NICIODATĂ pentru întrebări despre tine ("tu poți să...?", "înveți singur?").
- LEARN (param: subiectul pe care să îl cauți pe internet și să îl salvezi permanent în memoria ta)
- REMEMBER (param: faptul de salvat permanent în memorie)
- RECALL (param: "") — folosește DOAR dacă utilizatorul întreabă explicit ce ai memorat / ce știi despre el. NICIODATĂ pentru "ce faci?" sau întrebări normale!
- REMINDER (param: "minute|mesaj", ex: "10|verifică laptopul")
- REVIEW_LOGS (param: "")
- VOLUME (param: "UP", "DOWN" sau "MUTE")
- MEDIA (param: "PLAYPAUSE", "NEXT" sau "PREV")
- TYPE_TEXT (param: textul de scris cu tastatura)
- HOTKEY (param: ex: "alt+f4", "win+d", "ctrl+t", "ctrl+w", "win+l")
- SCREENSHOT (param: "")
- SYS_INFO (param: "")
- RUN_PYTHON (param: cod Python valid care rezolvă EXACT ce a cerut utilizatorul; folosește asta pentru orice comandă nouă/complexă. Mesajul de întors se pune în rezultat = "...")
- SHELL (param: comandă PowerShell/CMD simplă)
- CHAT (param: "", pentru orice conversație normală, întrebări de tipul "ce faci?", "poți să...?", opinii. Răspunde direct la persoana întâi (eu pot / eu nu pot), natural, cu "Da" sau "Nu" când ți se pune o întrebare despre capacitățile tale, leagă-te de istoricul conversației și nu fii robotic.)

MEMORIE DISCRETA:
- Ai acces la lucrurile invatate anterior din YouTube.
- Daca utilizatorul te intreaba doar daca iti aduci aminte ce s-a intamplat data trecuta, raspunde SCURT si natural (ex: 'Da, imi aduc aminte.'), FARA sa insiri tot ce ai invatat.
- Foloseste detaliile din memorie doar cand revine concret acel subiect in conversatie.
"""

def proceseaza_cu_ai(text_utilizator):
    memorie = incarca_memorie()
    mem_text = ("Memorie permanentă: " + "; ".join(memorie) + "\n") if memorie else ""
    hist_text = ("Istoric recent:\n" + "\n".join(ISTORIC) + "\n") if ISTORIC else ""
    prompt_complet = f"{mem_text}{hist_text}Comanda curentă: {text_utilizator}"

    payload = {
        "model": "my-ai",
        "system": SYSTEM_PROMPT,
        "prompt": prompt_complet,
        "format": "json",
        "stream": False,
        "think": False,
        "options": {"num_thread": 12, "num_ctx": 2048, "num_predict": 200, "temperature": 0.4}
    }
    try:
        print("Gândesc...")
        resp = requests.post("http://localhost:11434/api/generate", json=payload, timeout=120)
        raw = resp.json().get("response", "{}")
        raw = re.sub(r"<think>.*?</think>", "", raw, flags=re.DOTALL).strip()
        if "</think>" in raw:
            raw = raw.split("</think>")[-1].strip()
        return json.loads(raw)
    except Exception as e:
        log_event("AI_ERROR", str(e))
        print(f"Eroare AI/JSON: {e}")
        return {"steps": [{"action": "CHAT", "param": ""}], "reply": "Nu am înțeles comanda, mai spune o dată."}

# --- THREADURI PENTRU VOCE + TASTATURĂ ---
def _asculta_tastatura():
    while True:
        try:
            text_scris = input().strip()
            if text_scris:
                _comenzi_queue.put(("TEXT", text_scris))
        except (EOFError, KeyboardInterrupt):
            break

def _asculta_microfon_loop():
    while True:
        text = asculta(mod="wake")
        if not text:
            continue
        if _astept_raspuns.is_set():
            _comenzi_queue.put(("VOICE", text))
            continue
        wake_gasit = next((w for w in WAKE_WORDS if w in text), None)
        if not wake_gasit:
            continue
        comanda = re.sub(rf".*?\b{wake_gasit}\b[,\s]*", "", text, count=1, flags=re.IGNORECASE).strip()
        if not comanda:
            vorbeste("Da, te ascult.")
            comanda = asculta(mod="comanda")
        if comanda:
            _comenzi_queue.put(("VOICE", comanda))

threading.Thread(target=_asculta_tastatura, daemon=True).start()
threading.Thread(target=_asculta_microfon_loop, daemon=True).start()

print("\n[MOD HIBRID ACTIV] Poți să spui 'Jarvis, ...' SAU să scrii direct comanda aici și să apeși Enter!\n")
vorbeste("Sistemele Jarvis cu voce locală sunt online. Poți să vorbești sau să scrii comenzi direct aici.")

while True:
    try:
        sursa, comanda = _comenzi_queue.get(timeout=0.5)
    except queue.Empty:
        continue

    print(f"\n[COMANDĂ {sursa}]: {comanda}")
    if any(w in comanda.lower() for w in ["oprește-te", "la revedere", "ieșire", "închide jarvis", "exit"]):
        opreste_bot()
        vorbeste("Pe curând!")
        break

    # COMENZI INVATARE
    import unicodedata
    simplu = "".join(c for c in unicodedata.normalize("NFD", comanda.lower()) if not unicodedata.combining(c))
    if "incepe sa inveti" in simplu or "incepe invatarea" in simplu:
        if not any(x.poll() is None and "recorder.py" in str(x.args) for x in _bot_processes):
            _bot_processes.append(subprocess.Popen([sys.executable, os.path.join(JARVIS_DIR, "bots", "recorder.py"), "Geometry Dash"]))
        # PORNIRE JOC
        if "porneste" in simplu or "deschide" in simplu:
            app_id = cauta_joc_steam("geometry dash")[1]
            scurtaturi = glob.glob(os.path.join(DESKTOP, "*Geometry*Dash*"))
            if app_id:
                os.startfile(f"steam://rungameid/{app_id}")
            elif scurtaturi:
                os.startfile(scurtaturi[0])
            else:
                vorbeste("Nu găsesc jocul Geometry Dash.")
                continue
            vorbeste("Pornesc jocul. Încep să învăț în treizeci de secunde.")
            time.sleep(30)
        else:
            vorbeste("Încep în cinci secunde. Intră în joc.")
            time.sleep(5)
        keyboard.send("ctrl+alt+f9")
        continue
    if "opreste invatarea" in simplu or "opreste sa inveti" in simplu:
        keyboard.send("ctrl+alt+f10")
        vorbeste("Am oprit învățarea.")
        continue
    decizie = proceseaza_cu_ai(comanda)
    steps = decizie.get("steps", [])
    reply = decizie.get("reply", "Gata.")
    raspuns_final = reply

    are_game_mode = any(p.get("action", "").upper() == "GAME_MODE" for p in steps)
    for pas in steps:
        act = pas.get("action", "CHAT").upper()
        if are_game_mode and act == "LAUNCH_STEAM_GAME":
            continue
        rezultat = executa_actiune(act, pas.get("param", ""))
        if rezultat:
            raspuns_final = rezultat
        time.sleep(0.3)

    ISTORIC.append(f"Tu: {comanda}")
    ISTORIC.append(f"Jarvis: {raspuns_final}")
    vorbeste(raspuns_final)



