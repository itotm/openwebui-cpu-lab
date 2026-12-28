# server2 — hardware

| Part | Detail |
| --- | --- |
| CPU | AMD Ryzen 9 9900X3D (Zen 5), 12 cores / 24 threads on 2 CCDs, 3D V-Cache on CCD0 |
| Instruction sets | AVX-512 (with VNNI and BF16), AVX2, FMA, F16C |
| RAM | 64 GB DDR5-6000 (2 × 32 GB), dual channel: 96 GB/s theoretical, 63–67 GB/s measured ([tests](tests/README.md#memory-bandwidth)) |
| GPU | integrated AMD Radeon, not used (all inference runs on the CPU) |
| Model storage | 2 TB NVMe SSD (PCIe 5.0), btrfs; models in their own subvolume, outside snapshots and backups |
| OS | Debian 13, Docker |

## Memory budget of the AI services

The machine is also a work desktop, so the AI services have hard limits:

| Limit | Value |
| --- | --- |
| `ai` container (`mem_limit`) | 50 GiB; half the CPU priority of the other containers (`cpu_shares: 512`), first to be killed if memory runs out (`oom_score_adj: 800`) |
| models loaded by llama-swap (`ram` pool of the capacity router) | 44 GiB |
| the rest of the container | ace-server (4–8 GiB while it works), the voice service and the dictation service |
| Open Terminal / book translator / SearXNG containers | 6 GiB / 1 GiB / 512 MiB |

What can be loaded at the same time, within the 44 GiB (sizes as declared to llama-swap):

| Pool | Slots | Entries and declared size |
| --- | --- | --- |
| `chat` | 1 | Qwen4 18 GiB, uncensored 20, Qwen3.6 21 (documents 128k: 35), Gemma 4 22, the Hy-MT3 translator 23, NemoChonk Nano 37 |
| `immagini` | 1 | 6–27 GiB (Anima 6, FLUX.2 klein 4B 10, SDXL 11–14, Z-Image 13, Krea 2 14, Juggernaut 13, Fibo 2.0 16, FLUX.3 klein 15, Qwen-Image 19, FLUX.2 klein 9B 20, MiniMax-H3 22–25, face repair 12, fine upscale 12) |
| `suoni` | 1 | 3–10 GiB (ACE-Music V1 Flash 10) |
| `piccoli` | 1 | task model Gemma 4 E2B 7 GiB, beside the chat model |
| `aiutanti` | 2 | helpers of the tools: Gemma 4 E4B 10 GiB, Qwen3-VL 4B 7 GiB |
| no pool | – | EmbeddingGemma 2 1 GiB, background removal 3 GiB, upscaler 3 GiB, Unlimited-SVG 7 GiB |

A chat model and a mid-size image model fit together (for example Gemma 4 + Z-Image = 36 GiB, or Gemma 4 + FLUX.3
klein = 38 GiB). When a helper does not fit beside them, the helper is the one that is unloaded: it loads again in about 3
seconds. With a large image model, or with any image model after NemoChonk Nano, the chat model is unloaded and reloaded
for the answer. Hy-MT3 shows 31 GiB of resident memory, 18 of which are
the mapped model file that the kernel can drop. Model weights are read with `mmap`; zswap (zstd, at most
20 % of RAM) compresses idle programs well but not quantized weights, so models are never meant to live in swap.
