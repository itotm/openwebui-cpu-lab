"""Rewrites one tensor of a GGUF file from F16 to F32, on a copy of the file, so that Janas accepts the model.

Janas takes the expert router (ffn_gate_inp) only as F32 or BF16. In the abliterated Qwen3.6 GGUF the router of the MTP
block (blk.40) is F16: gguf2jns and jns_check accept the file, but janas-server stops with "tensor
blk.40.ffn_gate_inp.weight missing or unexpected". The F32 table is appended at the end of the file (exact conversion)
and the tensor header is updated.
Usage: python3 router_f32.py <copy.gguf>   (then gguf2jns, jns_planes, jns_check --verify)"""
import os, struct, sys
NOME = "blk.40.ffn_gate_inp.weight"
f = open(sys.argv[1], "r+b")
g = lambda s: struct.unpack("<" + s, f.read(struct.calcsize("<" + s)))
assert f.read(4) == b"GGUF"; g("I"); nt, nk = g("QQ")
F = {0: "B", 1: "b", 2: "H", 3: "h", 4: "I", 5: "i", 6: "f", 7: "?", 10: "Q", 11: "q", 12: "d"}
st = lambda: f.read(g("Q")[0]).decode("utf8", "replace")
all_ = 32
for _ in range(nk):
    k = st(); t = g("I")[0]
    if t == 8: st()
    elif t == 9:
        a, n = g("IQ")
        if a == 8:
            for _ in range(n): st()
        else: f.seek(struct.calcsize(F[a]) * n, 1)
    else:
        v = g(F[t])[0]
        if k == "general.alignment": all_ = v
pos = None
for _ in range(nt):
    n = st(); d = g("I")[0]; dim = g(f"{d}Q"); p = f.tell(); t, o = g("IQ")
    if n == NOME: pos, tipo, off, dims = p, t, o, dim
base = (f.tell() + all_ - 1) // all_ * all_
assert pos and tipo == 1 and dims == (2048, 256), (pos, tipo, dims)
N = 2048 * 256
f.seek(base + off); v = struct.unpack(f"<{N}e", f.read(2 * N))
f.seek(0, os.SEEK_END); fine = f.tell(); nuovo = (fine - base + all_ - 1) // all_ * all_
f.write(b"\0" * (base + nuovo - fine)); f.write(struct.pack(f"<{N}f", *v)); f.write(b"\0" * (-4 * N % all_))
f.seek(pos); f.write(struct.pack("<IQ", 0, nuovo)); f.flush()
f.seek(base + nuovo); assert struct.unpack(f"<{N}f", f.read(4 * N)) == v
print("ok", NOME, "F16 -> F32, min/max", min(v), max(v))
