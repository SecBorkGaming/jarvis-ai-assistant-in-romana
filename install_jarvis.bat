@echo off
chcp 65001 >nul
title Jarvis AI - Ghid Interactiv de Instalare (v0.1 Beta)
color 0B

echo ========================================================================
echo    BINE AI VENIT LA INSTALAREA JARVIS AI ASSISTANT (v0.1 Beta)
echo ========================================================================
echo.
echo [ATENTIE] Acest script te va ghida pas cu pas prin instalare.
echo Proiectul este in limba romana, ruleaza 100%% offline si este in
echo dezvoltare activa (produs brut).
echo.
pause

:: ---------------- PASUL 1: VERIFICARE PYTHON ----------------
cls
echo [PASUL 1/5] Verificare Python...
echo.
python --version >nul 2>&1
if %errorlevel% neq 0 (
    color 0C
    echo [EROARE] Python NU este instalat sau NU a fost adaugat in PATH!
    echo.
    echo CE TREBUIE SA FACI:
    echo   1. Descarca Python 3.12+ de la: https://www.python.org/downloads/
    echo   2. La instalare, BIFEAZA OBLIGATORIU casuta: "Add python.exe to PATH"
    echo   3. Dupa instalare, redeschide acest fisier install_jarvis.bat.
    echo.
    set /p OPEN_PY="Vrei sa iti deschid pagina de download in browser? (D/N): "
    if /i "%OPEN_PY%"=="D" start https://www.python.org/downloads/
    pause
    exit /b
)
for /f "tokens=*" %%i in ('python --version') do set PY_VER=%%i
echo [OK] S-a gasit: %PY_VER%
echo.
pause

:: ---------------- PASUL 2: VERIFICARE OLLAMA ----------------
cls
echo [PASUL 2/5] Verificare Ollama (creierul AI local)...
echo.
ollama --version >nul 2>&1
if %errorlevel% neq 0 (
    color 0C
    echo [EROARE] Ollama NU este instalat!
    echo.
    echo CE TREBUIE SA FACI:
    echo   1. Descarca Ollama de la: https://ollama.com/download/windows
    echo   2. Instaleaza OllamaSetup.exe.
    echo   3. Asigura-te ca iconita alba cu lama apare jos langa ceas.
    echo   4. Redeschide acest fisier install_jarvis.bat.
    echo.
    set /p OPEN_OL="Vrei sa iti deschid pagina de download Ollama? (D/N): "
    if /i "%OPEN_OL%"=="D" start https://ollama.com/download/windows
    pause
    exit /b
)
echo [OK] Ollama este instalat!
echo [ATENTIE] Asigura-te ca Ollama ruleaza in fundal (iconita cu lama langa ceas).
echo.
pause

:: ---------------- PASUL 3: ALEGERE MODEL CU ALL-UNCENSORED-AI ----------------
cls
echo [PASUL 3/5] Alegerea celui mai bun model AI pentru PC-ul tau
echo ========================================================================
echo.
echo In loc sa alegi modelul "orbeste", poti folosi tool-ul:
echo   all-uncensored-ai (de la 51bodila)
echo   https://github.com/51bodila/all-uncensored-ai
echo.
echo Acesta te ajuta sa gasesti modelul potrivit pentru hardware-ul tau.
echo.
echo   [1] Deschide all-uncensored-ai in browser si alege modelul recomandat
echo   [2] Cloneaza all-uncensored-ai aici (necesita Git instalat)
echo   [3] Stiu deja ce model vreau (introduc numele direct)
echo   [4] Sari peste acest pas (am deja modelul "my-ai" in Ollama)
echo.
set /p TOOL_OPT="Scrie optiunea (1/2/3/4) si apasa Enter: "

if "%TOOL_OPT%"=="1" (
    start https://github.com/51bodila/all-uncensored-ai
    echo.
    echo S-a deschis pagina in browser. Urmeaza instructiunile de acolo pentru
    echo a vedea ce model Ollama ti se potriveste cel mai bine.
    echo.
)

if "%TOOL_OPT%"=="2" (
    git --version >nul 2>&1
    if %errorlevel% neq 0 (
        color 0E
        echo [AVERTISMENT] Git nu este instalat. Se deschide pagina in browser...
        start https://github.com/51bodila/all-uncensored-ai
        color 0B
    ) else (
        echo Se cloneaza all-uncensored-ai in folderul all-uncensored-ai...
        git clone https://github.com/51bodila/all-uncensored-ai.git
        echo [OK] Gata! Verifica folderul "all-uncensored-ai" pentru instructiuni.
    )
    echo.
)

if "%TOOL_OPT%"=="4" goto SKIP_MODEL

echo ------------------------------------------------------------------------
set /p CHOSEN_MODEL="Scrie numele exact al modelului Ollama recomandat (ex. qwen2.5:3b): "
if "%CHOSEN_MODEL%"=="" (
    echo [AVERTISMENT] Nu ai introdus niciun nume. Se sare peste descarcare.
    goto SKIP_MODEL
)

echo.
echo Se descarca modelul "%CHOSEN_MODEL%"... (poate dura cateva minute)
ollama pull %CHOSEN_MODEL%
if %errorlevel% neq 0 (
    color 0C
    echo [EROARE] Nu s-a putut descarca modelul "%CHOSEN_MODEL%".
    echo Verifica daca Ollama ruleaza in fundal si daca numele modelului e corect.
    pause
    exit /b
)
echo Se configureaza alias-ul "my-ai" pentru Jarvis...
ollama cp %CHOSEN_MODEL% my-ai
echo [OK] Modelul "%CHOSEN_MODEL%" este gata sub numele "my-ai"!
echo.
pause

:SKIP_MODEL

:: ---------------- PASUL 4: VOCEA PIPER TTS ----------------
cls
echo [PASUL 4/5] Configurare voce offline in romana (Piper TTS)...
echo.
if not exist "piper_voices" mkdir piper_voices

if exist "piper_voices\ro_RO-mihai-medium.onnx" if exist "piper_voices\ro_RO-mihai-medium.onnx.json" (
    echo [OK] Fisierele pentru vocea romana au fost deja gasite in folderul piper_voices!
) else (
    color 0E
    echo [AVERTISMENT] Fisierele pentru vocea offline lipsesc!
    echo.
    echo CE TREBUIE SA FACI ACUM:
    echo   1. Descarca ambele fisiere de pe Hugging Face:
    echo
