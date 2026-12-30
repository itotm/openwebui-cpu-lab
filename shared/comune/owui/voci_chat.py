"""Voci di chat di Open WebUI e di llama-swap: ogni macchina mostra quelle che ha nella
sua configurazione di llama-swap (modelli.py). Nomi e descrizioni in inglese, come il resto del menu.
CHAT: id -> (nome, descrizione, legge immagini, alias o None); TAG: tag del menu («default» e «vision» li mette modelli.py).
Le velocità sono misurate su ogni macchina: tempi.json dove c'è la voce, altrimenti VELOCITA."""
import json
import os

_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "@@TEMPI_CHAT@@")
_T = json.load(open(_FILE, encoding="utf-8")) if os.path.exists(_FILE) else {}
VELOCITA = @@VELOCITA_CHAT@@   # voce -> token/s


def _v(voce):
    return str(_T.get(voce) or VELOCITA.get(voce) or "?")


_PENSA = "Janas engine; thinks before answering (Reasoning selector)."
CHAT = {
    "gemma-4-26b-a4b": ("💎 Gemma 4 26B-A4B", f"The default: general purpose, writing, analysis, everyday questions. Reads images (photos, screenshots, scanned documents). {_PENSA} ~{_v('gemma-4-26b-a4b')} tokens/s, 32k context.", True, None),
    "qwen4-35b-a3b": ("🐲 Qwen4 35B-A3B", f"Qwen4 (December 2026) in the Swift version, which thinks less and answers sooner: code, analysis, tools, translations, long texts. {_PENSA} Text only. ~{_v('qwen4-35b-a3b')} tokens/s, 32k context.", False, None),
    "janas-qwen3.6-35b-a3b": ("🐉 Qwen3.6 35B-A3B", f"Code, analysis, tools, translations, long texts. {_PENSA} Text only: for images use 💎 Gemma 4. ~{_v('janas-qwen3.6-35b-a3b')} tokens/s, 32k context.", False, None),
    "qwen3.6-35b-a3b-abliterated": ("🔓 Qwen3.6 35B-A3B uncensored", f"No refusals (heretic version): for explicit images and topics the others avoid. {_PENSA} Text only: it calls the image tools but does not read pictures. ~{_v('qwen3.6-35b-a3b-abliterated')} tokens/s, 32k context.", False, None),
    "qwen3.6-35b-a3b-documenti": ("📄 Qwen3.6 35B-A3B · documents 128k", f"For long documents, up to about 100 pages (128k context): reading them takes minutes, then ~{_v('qwen3.6-35b-a3b-documenti')} tokens/s. Thinks, reads images.", True, "📄 Qwen3.6 35B-A3B · documents 128k"),
    "nemochonk-nano": ("💻 NemoChonk Nano 95B-A7B", f"For code, the most accurate one here. Thinks before answering, reads images; slow. ~{_v('nemochonk-nano')} tokens/s, 32k context.", True, None),
    "hy-mt3-30b": ("🌍 Hy-MT3 30B translator", f"Tencent translator (102 languages): write or paste the text; it goes to Italian, or to English if it is Italian, or to the language named at the start (\"in French: ...\"). One message at a time, no chat. ~{_v('hy-mt3-30b')} tokens/s, 24k context.", False, None),
}

# A che cosa serve la voce, poi che cosa sa leggere e come si comporta
TAG = {
    "gemma-4-26b-a4b": ["everyday", "writing", "analysis", "reasoning"],
    "qwen4-35b-a3b": ["newest", "code", "analysis", "translation", "long texts", "reasoning"],
    "janas-qwen3.6-35b-a3b": ["fast", "code", "analysis", "translation", "long texts", "reasoning"],
    "qwen3.6-35b-a3b-abliterated": ["uncensored", "fast", "reasoning"],
    "qwen3.6-35b-a3b-documenti": ["documents", "128k", "reasoning", "slow"],
    "nemochonk-nano": ["code", "reasoning", "slow"],
    "hy-mt3-30b": ["translation", "102 languages"],
}

# Schede ⚡ di Open WebUI basate su una voce esistente, senza ragionamento: id -> (nome, descrizione, voce di base, legge
# immagini, parametri della richiesta). Vuoto: Reasoning su Off fa lo stesso.
SENZA_RAGIONAMENTO = {"chat_template_kwargs": {"enable_thinking": False}}
VARIANTI = {}

# Selettore «Reasoning» della chat (model_controls di Open WebUI): tetto in token, mandato con la richiesta (ik_llama lo rispetta solo
# se il comando non ha --reasoning-budget, Janas sempre). Oltre 4096 nelle prove non dava risposte giuste in più.
LIVELLI = {
    "off": ("Off", SENZA_RAGIONAMENTO),
    "low": ("Low", {"thinking_budget_tokens": 1024}),
    "medium": ("Medium", {"thinking_budget_tokens": 2048}),
    "high": ("High", {"thinking_budget_tokens": 4096}),
}
# voce -> livello iniziale
RAGIONAMENTO = {
    "gemma-4-26b-a4b": "medium",
    "qwen4-35b-a3b": "medium",
    "janas-qwen3.6-35b-a3b": "medium",
    "qwen3.6-35b-a3b-documenti": "medium",
    "qwen3.6-35b-a3b-abliterated": "medium",
}
