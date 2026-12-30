import json
import os
import requests

CONFIG_FILE = "config.json"

DEFAULT_CONFIG = {
    "provider": "ollama",
    "model": "my-ai",
    "ollama_url": "http://localhost:11434/api/generate",
    "lm_studio_url": "http://localhost:1234/v1/chat/completions",
    "api_key": ""
}

def load_config():
    if not os.path.exists(CONFIG_FILE):
        with open(CONFIG_FILE, "w", encoding="utf-8") as f:
            json.dump(DEFAULT_CONFIG, f, indent=2)
        return DEFAULT_CONFIG
    with open(CONFIG_FILE, "r", encoding="utf-8") as f:
        return json.load(f)

def ask_ai(prompt, system_prompt="Esti Jarvis, un asistent AI util care raspunde in limba romana."):
    cfg = load_config()
    provider = cfg.get("provider", "ollama").lower()
    model = cfg.get("model", "my-ai")
    api_key = cfg.get("api_key", "")

    # 1. OLLAMA (local)
    if provider == "ollama":
        r = requests.post(
            cfg.get("ollama_url", "http://localhost:11434/api/generate"),
            json={"model": model, "prompt": f"{system_prompt}\n\n{prompt}", "stream": False},
            timeout=120
        )
        r.raise_for_status()
        return r.json().get("response", "").strip()

    # 2. LM STUDIO (local, format OpenAI)
    elif provider == "lm_studio":
        r = requests.post(
            cfg.get("lm_studio_url", "http://localhost:1234/v1/chat/completions"),
            json={
                "model": model,
                "messages": [
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": prompt}
                ]
            },
            timeout=120
        )
        r.raise_for_status()
        return r.json()["choices"][0]["message"]["content"].strip()

    # 3. OPENAI (ChatGPT)
    elif provider == "openai":
        r = requests.post(
            "https://api.openai.com/v1/chat/completions",
            headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
            json={
                "model": model,
                "messages": [
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": prompt}
                ]
            },
            timeout=60
        )
        r.raise_for_status()
        return r.json()["choices"][0]["message"]["content"].strip()

    # 4. GOOGLE GEMINI
    elif provider == "gemini":
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={api_key}"
        r = requests.post(
            url,
            json={"contents": [{"parts": [{"text": f"{system_prompt}\n\n{prompt}"}]}]},
            timeout=60
        )
        r.raise_for_status()
        return r.json()["candidates"][0]["content"]["parts"][0]["text"].strip()

    # 5. ANTHROPIC CLAUDE
    elif provider == "claude":
        r = requests.post(
            "https://api.anthropic.com/v1/messages",
            headers={
                "x-api-key": api_key,
                "anthropic-version": "2023-06-01",
                "Content-Type": "application/json"
            },
            json={
                "model": model,
                "max_tokens": 1024,
                "system": system_prompt,
                "messages": [{"role": "user", "content": prompt}]
            },
            timeout=60
        )
        r.raise_for_status()
        return r.json()["content"][0]["text"].strip()

    else:
        raise ValueError(f"Provider necunoscut in config.json: {provider}")
