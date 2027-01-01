"""
title: Translator
description: Prepares the request for the Hy-MT translator:⟦!traduttore.verso⟧ or to the language named at the start ("in French: ...").
version: 1.0.0
"""

# Globale, sempre attivo, vale solo per le voci hy-mt* (Hy-MT non ha prompt di sistema e senza istruzione continua il testo
# invece di tradurlo). Manda solo l'ultimo messaggio, con il prompt ufficiale di Hy-MT3: quello cinese, con i nomi delle
# lingue in cinese, se c'è di mezzo il cinese.

import re

from pydantic import BaseModel, Field

MODELLI = ("hy-mt",)
# nome inglese: (nome cinese, altri nomi accettati all'inizio del messaggio)
LINGUE = {
    "Italian": ("意大利语", "italiano"), "English": ("英语", "inglese"), "French": ("法语", "francese français"),
    "German": ("德语", "tedesco deutsch"), "Spanish": ("西班牙语", "spagnolo español"), "Portuguese": ("葡萄牙语", "portoghese"),
    "Czech": ("捷克语", "ceco čeština česky"), "Slovak": ("斯洛伐克语", "slovacco"), "Polish": ("波兰语", "polacco"),
    "Russian": ("俄语", "russo"), "Ukrainian": ("乌克兰语", "ucraino"), "Romanian": ("罗马尼亚语", "romeno rumeno"),
    "Hungarian": ("匈牙利语", "ungherese"), "Bulgarian": ("保加利亚语", "bulgaro"), "Serbian": ("塞尔维亚语", "serbo"),
    "Croatian": ("克罗地亚语", "croato"), "Slovenian": ("斯洛文尼亚语", "sloveno"), "Albanian": ("阿尔巴尼亚语", "albanese"),
    "Greek": ("希腊语", "greco"), "Dutch": ("荷兰语", "olandese nederlandese"), "Swedish": ("瑞典语", "svedese"),
    "Danish": ("丹麦语", "danese"), "Norwegian": ("挪威语", "norvegese"), "Finnish": ("芬兰语", "finlandese"),
    "Icelandic": ("冰岛语", "islandese"), "Irish": ("爱尔兰语", "irlandese"), "Lithuanian": ("立陶宛语", "lituano"),
    "Latvian": ("拉脱维亚语", "lettone"), "Estonian": ("爱沙尼亚语", "estone"), "Catalan": ("加泰罗尼亚语", "catalano"),
    "Maltese": ("马耳他语", "maltese"), "Turkish": ("土耳其语", "turco"), "Arabic": ("阿拉伯语", "arabo"),
    "Hebrew": ("希伯来语", "ebraico"), "Persian": ("波斯语", "persiano farsi"), "Hindi": ("印地语", "hindi"),
    "Urdu": ("乌尔都语", "urdu"), "Bengali": ("孟加拉语", "bengalese"), "Japanese": ("日语", "giapponese"),
    "Korean": ("韩语", "coreano"), "Chinese": ("中文", "cinese"), "Traditional Chinese": ("繁体中文", "cinese tradizionale|cinese tradizionale"),
    "Cantonese": ("粤语", "cantonese"), "Vietnamese": ("越南语", "vietnamita"), "Thai": ("泰语", "tailandese thailandese"),
    "Indonesian": ("印尼语", "indonesiano"), "Filipino": ("菲律宾语", "filippino tagalog"), "Swahili": ("斯瓦希里语", "swahili"),
    "Esperanto": ("世界语", "esperanto"),
}  # fmt: skip
NOMI = {}
for _en, (_zh, _altri) in LINGUE.items():
    for _n in [_en, *(_altri.split("|") if "|" in _altri else _altri.split())]:
        NOMI[_n.lower()] = _en
INIZIO = re.compile(
    r"^\s*(?:(?:please\s+)?translate(?:\s+this)?|traduci(?:mi|lo|la)?(?:\s+questo)?)?\s*(?:in|into|to|al|allo|all'|en|auf|do)\s*(?:the\s+)?("
    + "|".join(sorted(map(re.escape, NOMI), key=len, reverse=True)) + r")\s*(?::|\n)\s*", re.I)
# parole frequenti per riconoscere la lingua
FREQUENTI = {
    "it": "il lo la i gli le di del della dei delle che è e non per con una un sono nel nella alla più anche questo questa ho hai ha si ma come mi ti ci ciao grazie buongiorno",
    "es": "el la los las de del que es y no por con una un son en al más también este esta he ha se pero como mi te hola gracias",
    "fr": "le la les de du des que est et ne pas pour avec une un sont dans au plus aussi ce cette je il se mais comme bonjour merci",
    "pt": "o a os as de do da dos que é e não por com uma um são em ao mais também este esta se mas como olá obrigado",
    "ca": "el la els les de del que és i no per amb una un són en al més també aquest aquesta però com",
    "en": "the a of to and is are in that it for on with as was at be this have i you not but hello thanks",
    "la": "et in est non ad cum sed qui quae quod ut ex per",
}  # fmt: skip
FREQUENTI = {k: set(v.split()) for k, v in FREQUENTI.items()}


def nella_lingua(testo):
    """Se il testo è nella lingua di chi usa il server."""
    parole = re.findall(r"[^\W\d_]+", testo.lower().replace("’", "'"))
    punti = {k: sum(p in v for p in parole) for k, v in FREQUENTI.items()}
    return punti["⟦comuni.codice⟧"] > 0 and punti["⟦comuni.codice⟧"] >= max(v for k, v in punti.items() if k != "⟦comuni.codice⟧")


def prepara(testo):
    m = INIZIO.match(testo)
    if m and testo[m.end():].strip():
        arrivo, testo = NOMI[m.group(1).lower()], testo[m.end():]
    else:
        arrivo = "⟦comuni.altra_lingua_in_inglese⟧" if nella_lingua(testo) else "⟦comuni.lingua_in_inglese⟧"
    testo = testo.strip()
    if "Chinese" in arrivo or arrivo == "Cantonese" or re.search(r"[一-鿿]", testo) and not re.search(r"[぀-ヿ]", testo):
        return f"将以下文本翻译为{LINGUE[arrivo][0]}，注意只需要输出翻译后的结果，不要额外解释：\n\n{testo}"
    return (f"Translate the following text into {arrivo}. Note that you should only output the translated result without "
            f"any additional explanation:\n\n{testo}")


class Filter:
    class Valves(BaseModel):
        priority: int = Field(default=0)

    def __init__(self):
        self.valves = self.Valves()

    async def inlet(self, body: dict, __metadata__=None) -> dict:
        if not str(body.get("model") or "").startswith(MODELLI) or (__metadata__ or {}).get("task"):
            return body
        ultimo = next((m for m in reversed(body.get("messages") or []) if m.get("role") == "user"), None)
        if ultimo is None:
            return body
        c = ultimo.get("content")
        if isinstance(c, list):
            c = "\n".join(p.get("text") or "" for p in c if isinstance(p, dict) and p.get("type") == "text")
        if c and c.strip():
            body["messages"] = [{"role": "user", "content": prepara(c)}]
        return body
