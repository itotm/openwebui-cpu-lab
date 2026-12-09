#!/usr/bin/env python3
"""Removes the "alpha" entry from the metadata of a LoRA .safetensors file when it is descriptive text instead of
a number: stable-diffusion.cpp reads it as a global alpha and rejects the file ("invalid LoRA alpha metadata", then
"cannot build LoRA variant of denoiser"). Known case: minimax_h3_pdmd_2nfe_comfyui.safetensors (MiniMax-H3 in 2
steps), which already has the right alpha in a tensor per layer. The note is kept as "alpha_nota". Idempotent.
Usage:  correggi-lora-metadati.py file.safetensors ..."""
import json
import os
import shutil
import struct
import sys

for nome in sys.argv[1:]:
    with open(nome, "rb") as f:
        n = struct.unpack("<Q", f.read(8))[0]
        h = json.loads(f.read(n))
        meta = h.get("__metadata__") or {}
        a = meta.get("alpha")
        try:
            float(a) if a is not None else None
            print(f"{nome}: niente da correggere")
            continue
        except ValueError:
            pass
        meta["alpha_nota"] = meta.pop("alpha")
        testa = json.dumps(h, separators=(",", ":")).encode()
        testa += b" " * (-len(testa) % 8)
        tmp = nome + ".tmp"
        with open(tmp, "wb") as g:
            g.write(struct.pack("<Q", len(testa)))
            g.write(testa)
            shutil.copyfileobj(f, g, 64 << 20)
    os.replace(tmp, nome)
    print(f"{nome}: tolto alpha testuale dai metadati")
