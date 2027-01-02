#!/usr/bin/env python3
"""Removes the "alpha" entry from the metadata of a LoRA .safetensors file when it is descriptive text instead of
a number: stable-diffusion.cpp reads it as a global alpha and rejects the file ("invalid LoRA alpha metadata", then
"cannot build LoRA variant of denoiser"). Known case: minimax_h3_pdmd_2nfe_comfyui.safetensors (MiniMax-H3 in 2
steps), which already has the right alpha in a tensor per layer. The note is kept as "alpha_note". Idempotent.
Usage:  fix-lora-metadata.py file.safetensors ..."""
import json
import os
import shutil
import struct
import sys

for name in sys.argv[1:]:
    with open(name, "rb") as f:
        n = struct.unpack("<Q", f.read(8))[0]
        h = json.loads(f.read(n))
        meta = h.get("__metadata__") or {}
        a = meta.get("alpha")
        try:
            float(a) if a is not None else None
            print(f"{name}: nothing to fix")
            continue
        except ValueError:
            pass
        meta["alpha_note"] = meta.pop("alpha")
        head = json.dumps(h, separators=(",", ":")).encode()
        head += b" " * (-len(head) % 8)
        tmp = name + ".tmp"
        with open(tmp, "wb") as g:
            g.write(struct.pack("<Q", len(head)))
            g.write(head)
            shutil.copyfileobj(f, g, 64 << 20)
    os.replace(tmp, name)
    print(f"{name}: text alpha removed from the metadata")
