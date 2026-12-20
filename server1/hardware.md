# server1 — hardware

| Part | Detail |
| --- | --- |
| CPU | Intel Core i9-10900 (Comet Lake), 10 cores / 20 threads, 2.8 GHz base, 5.2 GHz max boost |
| Instruction sets | AVX2, FMA, F16C. No AVX-512, no AVX-VNNI |
| RAM | 128 GB DDR4 (4 × 32 GB DDR4-3200 modules, dual rank, non-ECC) run at 3333 MT/s, dual channel: 53 GB/s theoretical, 41–43.5 GB/s measured ([tests](tests/README.md#memory-bandwidth)) |
| GPU | none used (all inference runs on the CPU) |
| Model storage | 2 TB NVMe SSD (PCIe 3.0) |

## Memory budget of the AI services

The configuration is sized for about 100 GiB available to the AI services (a chat model, an image model and the small models together take 65–70 GiB; a large chat model with the translator and an image model, or chat with video and image, reaches 95–100 GiB; the rest of the 128 GB is left to the host, its file-system cache and the other services):

| What can be loaded at the same time | Approximate size |
| --- | --- |
| one large chat model (group `chat`) | 19–28 GiB; Qwen4 on Janas about 44 GiB |
| one image model (group `immagini`) | 3–25 GiB |
| small models beside it (group `piccoli`): task model, always loaded, and embeddings | about 4 GiB |
| helpers of the tools (group `aiutanti`): Gemma 4 E4B and Qwen3-VL 4B, always loaded | about 11 GiB |
| the translator (group `piccoli`), only while it is used | up to about 31 GiB, part of it mapped weights that can be dropped |
| one sound, video, face or utility model (groups `suoni`, `video`, `volti`, `utilita`, `ingrandimento`) | 1–30 GiB |
| ace-server (songs) and the voice service, outside llama-swap | up to about 10 GiB while working |

Model weights are read with `mmap`, so they live in the page cache and are shared by every process that maps them.
