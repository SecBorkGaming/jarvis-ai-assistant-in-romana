# Jarvis AI Assistant (v0.1 Beta)

> **Atentie:** Acesta este un **produs brut, nefinalizat**, aflat in dezvoltare activa. Momentan proiectul este in **limba romana**; pe viitor va aparea si o varianta in **limba engleza**.

Un asistent AI local construit in Python pe Windows, care ruleaza offline folosind **Ollama** pentru inteligenta si **Piper TTS** pentru voce. Scopul lui este sa execute comenzi hibride (voce + text), sa invete informatii din videoclipuri YouTube si sa arate in timp real ce gandeste.

---

## Specificatii pe care a fost construit si testat
Acest proiect ruleaza local chiar si fara placa video dedicata (pe CPU + grafica integrata):
- **Laptop:** Lenovo
- **Procesor (CPU):** AMD Ryzen 7 5700U (8 core-uri / 16 thread-uri)
- **GPU:** AMD Radeon Graphics (integrata)
- **RAM:** 16 GB (13.8 GB utilizabili in Windows, restul rezervat pentru grafica integrata)
- **Stocare:** SSD NVMe
- **OS:** Windows 11
- **Note de performanta:** Pentru ca ruleaza pe procesor (fara CUDA / GPU dedicat), modelele locale mari pot raspunde mai lent. Pentru viteza buna, sunt recomandate modele Ollama mai mici (ex. `qwen2.5:3b` sau `llama3.2:3b`).

---

## Ce poate sa faca acum (Testat si functional)
- **Mod hibrid (Voce + Text):** Poti sa ii dai comenzi cu voce (`Jarvis, ...`) sau sa le scrii direct in consola.
- **Voce locala offline:** Raspunde prin **Piper TTS** (model `ro_RO-mihai-medium`), fara sa trimita textul in cloud.
- **Fereastra separata de Live Logs & Gandire:** La pornire se deschid doua ferestre: consola principala si `Jarvis - Live Logs`, unde vezi in timp real ce face si ce gandeste (`jarvis_thoughts.txt`).
- **Output curat pentru voce:** Raspunsurile sunt curatate automat de blocuri `Thinking Process:`, tag-uri `<think>` si simboluri markdown (`*`, `#`, `_`).
- **Invatare de pe YouTube (`AUTO_LEARN_YT`):** Cauta un subiect sau primeste un link direct (`watch?v=`, `youtu.be/`, `shorts/`), deschide videoclipul in browser, extrage transcriptul (RO/EN), genereaza rezumatul cu Ollama (la persoana a III-a despre creatorul din video, fara sa il confunde cu utilizatorul) si salveaza ideile permanent in `jarvis_learned.txt`.
- **Memorie discreta (`RECALL`):** Isi aduce aminte ce a invatat in sesiunile anterioare din `jarvis_learned.txt` fara sa insire inutil tot continutul; raspunde concret atunci cand revine subiectul in discutie.
- **Asteptare pe durata videoclipului:** Stie durata clipului din `yt-dlp` si asteapta sa se termine inainte sa vorbeasca.
- **Detectie pauza (experimental, prin `winsdk`):** Monitorizeaza starea Play/Pause prin Windows Media Session; daca detecteaza pauza pe YouTube, intreaba daca sa continue vizionarea sau sa se opreasca (daca nu primeste raspuns in 15s, se opreste).
- **Fisiere izolate:** Logurile, memoria si fisierele temporare raman strict in folderul proiectului.

## Limitari actuale (La ce NU se descurca bine inca)
- **Produs brut / bug-uri de sincronizare:** Daca ruleaza o asteptare lunga pentru un videoclip (ex. 15-20 minute), comanda vocala 'opreste' inca **nu intrerupe instant** bucla de asteptare (urmeaza implementarea unui semnal de oprire / `stop_yt.flag`).
- **Detectia de pauza este experimentala:** Depinde de faptul ca browserul expune corect starea media catre Windows (SMTC); momentan confirmarea la pauza se face din tastatura in consola, nu din voce.
- **Recunoastere vocala (STT) imperfecta:** In medii cu zgomot sau fraze lungi, microfonul mai rateaza cuvinte sau intelege gresit expresii in romana.
- **Viteza si inteligenta limitate de hardware:** Fiind un model local rulat pe CPU/laptop (Ollama), raspunsurile sunt mai lente si mai putin precise decat ale modelelor mari din cloud.
- **OCR / click-uri pe ecran imature:** Cautarea de text pe ecran (OCR) poate da click pe elemente gresite.
- **Fara subtitrari = rezumat limitat:** Daca un videoclip YouTube nu are subtitrari/transcript disponibil, Jarvis genereaza doar reguli generale pe baza titlului.

## Planuri de viitor (Roadmap)
- [ ] Semnal de oprire instant (`stop_yt.flag`) pentru a intrerupe din voce asteptarea la videoclipuri lungi.
- [ ] Varianta in limba engleza a proiectului si a documentatiei.
- [ ] Finalizarea modulului autonom de joc pentru Geometry Dash (`GD_PLAY`).
- [ ] Trecerea recunoasterii vocale la un model local mai precis (ex. Whisper / `faster-whisper`).
- [ ] **Upgrade AI cand va fi buget:** Integrare optionala cu un abonament/API mai puternic (**Gemini** sau **Claude**, cand bugetul va permite, pastrand optiunea locala gratuita).

---

## Link-uri si resurse folosite
- **Python 3.12+:** https://www.python.org/downloads/
- **Ollama (modele AI locale):** https://ollama.com/download/windows
- **Piper TTS (voce offline):** https://github.com/rhasspy/piper | https://github.com/OHF-Voice/piper1-gpl
- **Voci Piper (inclusiv ro_RO-mihai-medium):** https://huggingface.co/rhasspy/piper-voices
- **yt-dlp:** https://pypi.org/project/yt-dlp/
- **youtube-transcript-api:** https://pypi.org/project/youtube-transcript-api/
- **SpeechRecognition:** https://pypi.org/project/SpeechRecognition/
- **PyAudio:** https://pypi.org/project/PyAudio/
- **pygame:** https://pypi.org/project/pygame/
- **pydirectinput:** https://pypi.org/project/PyDirectInput/
- **winsdk:** https://pypi.org/project/winsdk/
- **requests:** https://pypi.org/project/requests/

---

## Cerinte si Instalare (Windows 10/11 — pasii necesari)

### 1. Instaleaza programele de baza
- **Python 3.12+:** Descarca de la https://www.python.org/downloads/ si **bifeaza neaparat** casuta `Add Python to PATH` la instalare.
- **Ollama:** Descarca si instaleaza de la https://ollama.com/download/windows.

### 2. Pregateste modelul local AI in Ollama
Deschide **PowerShell** si descarca un model de baza, apoi copiaza-l sub numele `my-ai` (numele implicit cautat de Jarvis; daca vrei alt nume, il schimbi in `jarvis.py`):
```powershell
ollama pull qwen2.5:3b
ollama cp qwen2.5:3b my-ai
