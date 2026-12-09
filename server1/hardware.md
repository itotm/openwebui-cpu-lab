# server1 — hardware

| Part | Detail |
| --- | --- |
| CPU | Intel Core i9-10900 (Comet Lake), 10 cores / 20 threads, 2.8 GHz base, 5.2 GHz max boost |
| Instruction sets | AVX2, FMA, F16C. No AVX-512, no AVX-VNNI |
| RAM | 128 GB DDR4 (4 × 32 GB DDR4-3200 modules, dual rank, non-ECC) run at 3333 MT/s, dual channel: 53 GB/s theoretical, 41–43.5 GB/s measured ([tests](tests/README.md#memory-bandwidth)) |
| GPU | none used (all inference runs on the CPU) |
| Model storage | 2 TB NVMe SSD (PCIe 3.0) |

## Memory budget of the AI services

The configuration is sized for about 100 GiB available to the AI services:

| What can be loaded at the same time | Approximate size |
| --- | --- |
| one large chat model (group `chat`) | 15–25 GiB |
| one image model (group `immagini`) | 5–25 GiB |
| small models that stay loaded beside it (task model, translator, embeddings; group `piccoli`) | about 12 GiB |
| one sound, video, face or utility model (groups `suoni`, `video`, `volti`, `utilita`, `ingrandimento`) | 1–30 GiB |
| ace-server (songs) and the voice service, outside llama-swap | up to about 10 GiB while working |

Model weights are read with `mmap`, so they live in the page cache and are shared by every process that maps them.
