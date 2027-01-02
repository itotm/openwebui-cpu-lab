#!/usr/bin/env python3
"""Rewrites the BF16 tensors of a GGUF file as Q8_0, in a new file, and checks that every other tensor and the metadata are
identical. Used on Hy-MT3 30B Q4_K_M: 146 of its 766 tensors (output head, embeddings, shared experts, first layer) are
published in BF16; with Q8_0 the CPU reads fewer bytes for every token. Weights almost at full precision are quantized once,
so nothing is compressed twice.

Usage: python3 bf16_q8.py source.gguf result.gguf   (needs numpy and gguf-py, in the llama.cpp sources or from pip)"""
import os
import sys

import gguf
import numpy as np

SOURCE, RESULT = sys.argv[1:3]
Q8 = gguf.GGMLQuantizationType.Q8_0
assert not os.path.exists(RESULT), f"{RESULT} exists already"


def as_f32(t):
    raw = np.asarray(t.data).view(np.uint16).astype(np.uint32) << 16
    return raw.view(np.float32).reshape([int(x) for x in t.shape][::-1])


def metadata(reader):
    return {f.name: f.contents() for f in reader.fields.values() if not f.name.startswith("GGUF.")}


old = gguf.GGUFReader(SOURCE)
w = gguf.GGUFWriter(RESULT + ".part", old.get_field("general.architecture").contents(), endianess=old.endianess)
for f in old.fields.values():
    if f.name == "general.architecture" or f.name.startswith("GGUF."):
        continue
    kind = f.types[0]
    w.add_key_value(f.name, f.contents(), kind, sub_type=f.types[-1] if kind == gguf.GGUFValueType.ARRAY else None)
new = {}
for t in old.tensors:
    data, q = t.data, t.tensor_type
    if q.name == "BF16":
        data, q = gguf.quants.quantize(as_f32(t), Q8), Q8
        new[t.name] = data
    w.add_tensor_info(t.name, data.shape, data.dtype, data.nbytes, q)
w.write_header_to_file()
w.write_kv_data_to_file()
w.write_ti_data_to_file()
for t in old.tensors:
    w.write_tensor_data(new.get(t.name, t.data))
w.close()

check = gguf.GGUFReader(RESULT + ".part")
assert [t.name for t in check.tensors] == [t.name for t in old.tensors]
worst = 0.0
for a, b in zip(old.tensors, check.tensors):
    if a.tensor_type.name == "BF16":
        x, y = as_f32(a), gguf.quants.dequantize(b.data, Q8)
        worst = max(worst, float(np.linalg.norm(x - y) / np.linalg.norm(x)))
    else:
        assert a.tensor_type == b.tensor_type and np.array_equal(a.data, b.data), a.name
assert metadata(old) == metadata(check)
os.rename(RESULT + ".part", RESULT)
print(f"{len(new)} tensors rewritten, {len(old.tensors) - len(new)} identical; largest relative error {worst:.4%}")
