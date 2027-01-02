#!/usr/bin/env python3
"""Copies the times measured by thumbnails.py (examples.json, field "secondi") into times.json, rounded to 5 s and written as
"45s" or "1m30". Key: the entry ("img-…") or "entry·Style name". The menu names change with the times: afterwards write
the aliases again in the llama-swap configuration (image_catalog.alias_voce) and run image_tools.py,
tools.py, connections.py and publish.sh.
Usage: python3 ~/owui/catalog/update_times.py ESEMPI.json"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import image_catalog as v  # noqa: E402


def fmt(s):
    s = max(5, int(round(s / 5.0)) * 5)
    if s < 60:
        return f"{s}s"
    m, r = divmod(s, 60)
    return f"{m}m{r:02d}" if r else f"{m}m"


f = os.path.join(HERE, "times.json")
t = json.load(open(f, encoding="utf-8"))
done = json.load(open(sys.argv[1], encoding="utf-8"))
changed = []
for k, d in done.items():
    if not d.get("seconds"):
        continue
    key = k if k in v.IMAGES else f"{v._style(k)[0]}·{v._style(k)[2]}"
    new = fmt(float(d["seconds"]))
    if t.get(key) != new:
        changed.append(f"{key}: {t.get(key, '-')} → {new}")
        t[key] = new
json.dump(t, open(f, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print(f"times.json: {len(done)} misure, {len(changed)} tempi cambiati")
for c in changed:
    print("  " + c)
