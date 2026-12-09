#!/usr/bin/env python3
"""Icone PNG 64x64 delle emoji (Noto Color Emoji) per filtri e azioni di Open WebUI: stampa {emoji: data URI}.
Uso (lo chiama owui/funzioni.py per le emoji che mancano in icone_funzioni.json):  icone.py 🎨 🎵 ...
Le icone SVG non vanno: Open WebUI le inverte nel tema scuro (dark:invert)."""
import base64
import io
import json
import sys

from PIL import Image, ImageDraw, ImageFont

font = ImageFont.truetype("/usr/share/fonts/truetype/noto/NotoColorEmoji.ttf", 109)
out = {}
for e in sys.argv[1:]:
    im = Image.new("RGBA", (136, 128), (0, 0, 0, 0))
    ImageDraw.Draw(im).text((0, 0), e, font=font, embedded_color=True)
    im = im.crop(im.getbbox()).resize((64, 64), Image.LANCZOS)
    b = io.BytesIO()
    im.save(b, "PNG", optimize=True)
    out[e] = "data:image/png;base64," + base64.b64encode(b.getvalue()).decode()
print(json.dumps(out))
