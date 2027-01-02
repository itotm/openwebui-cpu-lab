#!/usr/bin/env python3
"""Downloads only the tensors of the image encoder from Google's original QAT model (1.1 GB instead of 50) and writes them as a
small safetensors file in ../hf-gemma, with the configuration files that hf2jns_vision of Janas needs. Then:
  hf2jns_vision hf-gemma gemma-4-26B-A4B-it-qat.vision.jns
and the result goes in the folder of the GGUF, with this name: Janas loads it by itself."""
import json, os, struct, sys, urllib.request
R = "https://huggingface.co/google/gemma-4-26B-A4B-it-qat-q4_0-unquantized/resolve/main/"
D = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "hf-gemma")
def get(u, a=None, b=None):
    h = {"User-Agent": "curl/8"}
    if a is not None: h["Range"] = f"bytes={a}-{b}"
    return urllib.request.urlopen(urllib.request.Request(u, headers=h), timeout=120)
os.makedirs(D, exist_ok=True)
for f in ("config.json", "processor_config.json", "preprocessor_config.json"):
    try: open(f"{D}/{f}", "wb").write(get(R + f).read()); print("ok", f)
    except Exception as e: print("missing", f, e)
u = R + "model-00001-of-00002.safetensors"
n = struct.unpack("<Q", get(u, 0, 7).read())[0]; h = json.loads(get(u, 8, 7 + n).read())
v = sorted(((k, x) for k, x in h.items() if "vision" in k), key=lambda t: t[1]["data_offsets"][0])
out, o = {}, 0
for k, x in v:
    l = x["data_offsets"][1] - x["data_offsets"][0]; out[k] = {"dtype": x["dtype"], "shape": x["shape"], "data_offsets": [o, o + l]}; o += l
j = json.dumps(out).encode(); j += b" " * (-len(j) % 8)
with open(f"{D}/model.safetensors", "wb") as w:
    w.write(struct.pack("<Q", len(j)) + j); i = 0
    while i < len(v):   # neighbouring tensors in one request
        e = i
        while e + 1 < len(v) and v[e + 1][1]["data_offsets"][0] == v[e][1]["data_offsets"][1]: e += 1
        a, b = v[i][1]["data_offsets"][0], v[e][1]["data_offsets"][1]; left = b - a
        with get(u, 8 + n + a, 7 + n + b) as r:
            while left:
                c = r.read(min(left, 1 << 22))
                if not c: sys.exit("interrupted")
                w.write(c); left -= len(c)
        i = e + 1
print("tensors", len(v), "bytes", o, "file", os.path.getsize(f"{D}/model.safetensors"))
