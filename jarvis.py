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
from ai_brain import ask_ai
import speech_recognition as sr
import requests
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
            f.write(
