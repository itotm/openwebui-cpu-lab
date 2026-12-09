#!/usr/bin/env python3
"""64x64 PNG icons of emoji (Noto Color Emoji) for Open WebUI filters and actions: prints {emoji: data URI}.
Usage (called by owui/funzioni.py for the emoji missing from icone_funzioni.json):  icone.py 🎨 🎵 ...
SVG icons do not work: Open WebUI inverts them in the dark theme (dark:invert)."""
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
