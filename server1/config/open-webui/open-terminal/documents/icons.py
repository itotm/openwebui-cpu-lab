#!/usr/bin/env python3
"""PNG icons 64x64 of emoji (Noto Color Emoji) for filters and actions of Open WebUI: prints {emoji: data URI}.
Usage (owui/functions.py calls it for the emoji missing in function_icons.json):  icons.py 🎨 🎵 ...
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
