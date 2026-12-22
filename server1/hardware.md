# server1 — hardware

| Part | Detail |
| --- | --- |
| CPU | Intel Core i9-10900 (Comet Lake), 10 cores / 20 threads, 2.8 GHz base, 5.2 GHz max boost |
| Instruction sets | AVX2, FMA, F16C. No AVX-512, no AVX-VNNI |
| RAM | 128 GB DDR4 (4 × 32 GB DDR4-3200 modules, dual rank, non-ECC) run at 3333 MT/s, dual channel: 53 GB/s theoretical, 41–43.5 GB/s measured ([tests](tests/README.md#memory-bandwidth)) |
| GPU | none used (all inference runs on the CPU) |
| Model storage | 2 TB NVMe SSD (PCIe 3.0) |

## Memory budget of the AI services

The configuration is sized for about 100 GiB available to the AI services; the rest of the 128 GB is left to the host, its
file-system cache and the other services. llama-swap may use 84 GiB of them ([router](architecture.md#router-capacity)), the
servers outside it the rest.

| What can be loaded at the same time | GiB declared in the router |
| --- | --- |
| up to 3 chat models | 18–35 each; the default Gemma 4 26B 18 |
| up to 2 image models | 6–27 each |
| task model Gemma 4 E2B, always loaded | 5 |
| helpers of the tools Gemma 4 E4B and Qwen3-VL 4B, always loaded | 10 and 7 |
| embeddings | 1 |
| one sound model | 3–8 |
| one video model | 28–30 |
| upscaling, background removal, track separation, image to SVG | 3–7 |
| **all of them together** | **84** |
| ace-server (songs) and the voice service, outside llama-swap | up to about 10 while working |

The four models loaded at start take 40 GiB. What does not fit makes room by unloading the models that cost least to bring
back.

Model weights are read with `mmap`, so they live in the page cache and are shared by every process that maps them.
