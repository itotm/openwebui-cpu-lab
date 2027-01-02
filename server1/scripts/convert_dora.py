#!/usr/bin/env python3
"""Converts a PEFT DoRA of ACE-Step 1.5 (lora_A, lora_B, lora_magnitude_vector, BF16) into a LyCORIS LoKr file that
acestep.cpp (src/adapter-merge.h) applies with the DoRA scaling; ace-server does not read the PEFT DoRA format.

  PEFT:  W' = m * (W + s·B·A) / ||W + s·B·A||_row,   s = alpha / r
  LoKr:  delta = (alpha / r) * kron(w1, w2_a @ w2_b), then the same per-row scaling with dora_scale
  so w1 = [[1.0]] (F32 1×1), w2_a = B (out×r), w2_b = A (r×in), alpha = alpha of PEFT, dora_scale = m.

Names: base_model.model.layers.N.<block>.<proj> -> lycoris_layers_N_<block>_<proj> (acestep.cpp maps them back to
decoder.layers.N.<block>.<proj>.weight). The bytes of A, B and m are copied as they are (BF16): no computation.
Standard library only. Usage: python3 convert_dora.py DORA.safetensors METADATA.json OUTPUT.safetensors"""
import json
import struct
import sys

ing, meta, out = sys.argv[1:4]
m = json.load(open(meta, encoding="utf-8"))
alpha = float(m["training"]["alpha"])
rank = int(m["training"]["rank"])
assert m["model"]["type"] == "dora", m["model"]

with open(ing, "rb") as f:
    n = struct.unpack("<Q", f.read(8))[0]
    head = json.loads(f.read(n))
    data = f.read()

modules = {}
for k, v in head.items():
    if k == "__metadata__":
        continue
    assert k.startswith("base_model.model."), k
    name = k[len("base_model.model."):]
    if name.endswith(".lora_A.weight"):
        p, part = name[: -len(".lora_A.weight")], "A"
    elif name.endswith(".lora_B.weight"):
        p, part = name[: -len(".lora_B.weight")], "B"
    elif name.endswith(".lora_magnitude_vector"):
        p, part = name[: -len(".lora_magnitude_vector")], "m"
    else:
        raise SystemExit(f"tensore inatteso: {k}")
    modules.setdefault(p, {})[part] = v

output, pieces, pos = {}, [], 0


def aggiungi(name, dtype, shape, byte):
    global pos
    output[name] = {"dtype": dtype, "shape": shape, "data_offsets": [pos, pos + len(byte)]}
    pieces.append(byte)
    pos += len(byte)


one = struct.pack("<f", 1.0)
a_byte = struct.pack("<f", alpha)
for p, t in sorted(modules.items()):
    assert set(t) == {"A", "B", "m"}, (p, sorted(t))
    A, B, M = t["A"], t["B"], t["m"]
    r, input_ = A["shape"]
    out, r2 = B["shape"]
    assert r == r2 == rank and M["shape"] == [out], (p, A["shape"], B["shape"], M["shape"])
    lyc = "lycoris_" + p.replace(".", "_")
    aggiungi(f"{lyc}.lokr_w1", "F32", [1, 1], one)
    aggiungi(f"{lyc}.lokr_w2_a", B["dtype"], B["shape"], data[B["data_offsets"][0]:B["data_offsets"][1]])
    aggiungi(f"{lyc}.lokr_w2_b", A["dtype"], A["shape"], data[A["data_offsets"][0]:A["data_offsets"][1]])
    aggiungi(f"{lyc}.alpha", "F32", [], a_byte)
    aggiungi(f"{lyc}.dora_scale", M["dtype"], M["shape"], data[M["data_offsets"][0]:M["data_offsets"][1]])

output["__metadata__"] = {"origine": m.get("id", ""), "conversione": "DoRA PEFT -> LoKr+dora_scale (convert_dora.py)",
                          "rank": str(rank), "alpha": str(alpha)}
testa_b = json.dumps(output, separators=(",", ":")).encode()
testa_b += b" " * (-len(testa_b) % 8)
with open(out, "wb") as f:
    f.write(struct.pack("<Q", len(testa_b)))
    f.write(testa_b)
    for b in pieces:
        f.write(b)
print(f"{out}: {len(modules)} moduli, rank {rank}, alpha {alpha:g}, {pos / 1e6:.0f} MB di tensori")
