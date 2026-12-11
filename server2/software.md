# server2 — software and versions

How to install each piece is in [setup.md](setup.md).

## Base system

| Component | Version |
| --- | --- |
| Host | Debian 13 "trixie", Docker with Compose |
| `ai` image | `debian:trixie` with the Debian build tools (GCC, CMake, Python 3), supervisor, tini, eSpeak NG |

Every engine is compiled inside the image with `-DGGML_NATIVE=ON` (Zen 5, AVX-512 with VNNI): the image does not run
on a different CPU. The [Dockerfile](config/ai-image/Dockerfile) has one stage per engine, so changing a version
rebuilds only that stage.

## Inference engines

Paths are inside the `ai` container; the llama-swap macros point to them.

| Engine | Version | Directory | Used for | Build / run options |
| --- | --- | --- | --- | --- |
| [llama-swap](https://github.com/mostlygeek/llama-swap) | v280, official Linux binary (sha256 checked in the Dockerfile) | `/usr/local/bin/llama-swap` | single OpenAI-compatible endpoint on `:8080` for every model | run by supervisord with `--watch-config` |
| [ik_llama.cpp](https://github.com/ikawrakow/ik_llama.cpp) | b4d02540d1 + pull request [#3128](https://github.com/ikawrakow/ik_llama.cpp/pull/3128) ([patch](config/ai-image/patch/ik-pr3128-a805cc15.patch): faster cache index for Qwen4 on long prompts) | `~/src/ik_llama.cpp-b4d02540` | every chat model, the task model (macro `ik`) | `-DGGML_NATIVE=ON -DLLAMA_CURL=OFF`; `-t 6 -tb 12 -b 2048 -ub 2048` |
| [llama.cpp](https://github.com/ggml-org/llama.cpp) | b13132 + pull request [#33456](https://github.com/ggml-org/llama.cpp/pull/33456) ([patch](config/ai-image/patch/llamacpp-pr33456-3c21395d.patch): vision projector of Unlimited-SVG) | `~/src/llama.cpp` | Hy-MT3 30B-A3B, Unlimited-SVG, EmbeddingGemma 2 (macro `lc`) | `-DGGML_NATIVE=ON -DLLAMA_CURL=OFF`; `-t 12 -tb 12` |
| [stable-diffusion.cpp](https://github.com/leejet/stable-diffusion.cpp) | master-1218-1f84309 | `~/src/stable-diffusion.cpp/build` | SDXL models, MiniMax-H3, Iris, Mage-Flow Edit, Ideogram 4.6 (macro `sd`); SeedVR2 fine upscale and x4 upscale (DGL jobs) | `-DGGML_NATIVE=ON -DGGML_LLAMAFILE=ON -DSD_SERVER_BUILD_FRONTEND=OFF`; 24 threads |
| stable-diffusion.cpp, [Unsloth build](https://github.com/unslothai/stable-diffusion.cpp) | master-982-0518b34-u1cffa3d, prebuilt Linux x86-64 zip (sha256 checked) | `~/src/sd-unsloth/corrente` | most image models (macro `sdu`); picks the CPU variant at start | 12 threads; `LD_LIBRARY_PATH` set to its folder |
| [sa3.cpp](https://github.com/betweentwomidnights/sa3.cpp) | v0.2.8 | `~/src/sa3.cpp` | Stable Audio 3 small and medium | `-DSA3_BUILD_SAT=ON -DGGML_CUDA=OFF -DGGML_NATIVE=ON -DGGML_LLAMAFILE=ON`; 12 threads; DiT and decoder quantized to Q4_K_M at load |
| [audio.cpp](https://github.com/0xShug0/audio.cpp) | v0.9.8 | `~/src/audio.cpp` | Magenta RealTime 2, MOSS-SoundEffect v2, MiDashengLM-Gen; Kokoro and Kitten voices | `scripts/build_linux.sh --deployment-build --backend cpu`; 12 threads |
| [acestep.cpp](https://github.com/ServeurpersoCom/acestep.cpp) | 973517b | `~/src/acestep.cpp` | ACE-Step 1.5 songs (`ace-server`, `:8085`) | `-DGGML_NATIVE=ON -DGGML_LLAMAFILE=ON -DGGML_BLAS=OFF` |

All CMake builds use `-DCMAKE_BUILD_TYPE=Release`. Image servers run with `nice -n 19`.

## Python services (venv)

| venv | Packages | Used by |
| --- | --- | --- |
| `~/venv-tts` | numpy, scipy, loguru, onnxruntime, piper-tts, torch (CPU wheel), transformers, huggingface_hub, kokoro | voice service ([services/voices/](services/voices/README.md)) and background removal ([services/background/](services/background/README.md)) |

## Containers

| Container | Image / version | Role |
| --- | --- | --- |
| `ai` | `ai-locale:latest`, built from [config/ai-image/](config/ai-image/README.md) | llama-swap, ace-server and the voice service, under supervisord |
| `open-webui` | `ghcr.io/open-webui/open-webui:v0.14.0` | the interface, configured through its API by the scripts in [openwebui/admin/](openwebui/admin/README.md) |
| `strumenti` | `ghcr.io/open-webui/open-terminal:0.19.0` + local layer `strumenti-documenti` | sandbox for documents, charts and diagrams, with no internet access; the layer adds graphviz, librsvg, Liberation fonts, odfpy 1.4.1, mermaid-cli 12.2.0, Chart.js 4.6.3 and the converter in `/opt/documenti` ([Dockerfile](config/open-terminal/Dockerfile)) |
| `searxng` | `docker.io/searxng/searxng:2026.12.6-410179429` | meta search for the Web tool |

## Open WebUI tools and functions

Source in [openwebui/tools/](openwebui/tools/README.md):

| Tool | Version | What it does |
| --- | --- | --- |
| Images ([immagini_sdcpp.py](openwebui/tools/immagini_sdcpp.py)) | 0.8.8 | generate and edit; model chosen by name in the message, menu pick, kind, or default; 18 styles named by genre in Italian (LoRA + prompt), each with synonyms; a model or style picked by the user is not replaced by the chat model's choice |
| Retouch ([ritocchi_sdcpp.py](openwebui/tools/ritocchi_sdcpp.py)) | 0.8.8 | remove background, upscale (x4, or x2 "fine" with SeedVR2), turn an image into an SVG (Unlimited-SVG); same source as Images, with the other functions made private |
| Music ([musica_acestep.py](openwebui/tools/musica_acestep.py)) | 0.9.0 | songs with ACE-Step (variants, LoRA styles), remix, add, extract or complete a part of an existing song |
| Sounds ([suoni_stable_audio.py](openwebui/tools/suoni_stable_audio.py)) | 0.5.0 | instrumental music, exact loops, sound effects and sound scenes (Stable Audio 3, Magenta RT2, MOSS-SoundEffect, MiDashengLM-Gen) |
| Documents ([documenti.py](openwebui/tools/documenti.py)) | 0.1.0 | PDF, DOCX, ODT, HTML, Markdown, PPTX, XLSX, ODS, CSV, charts and Mermaid/Graphviz diagrams through Open Terminal, with a download panel |
| Web ([web.py](openwebui/tools/web.py)) | 0.1.0 | SearXNG search and page reading (HTML and PDF); private addresses refused |

Functions, from [funzioni.py](openwebui/admin/funzioni.py) unless noted:

| Function | Type | What it does |
| --- | --- | --- |
| Images (Image button) | global filter | adds the Images tool to the request when the *Image* button of the chat is on (on by default in new chats); the other tools are switched on from the Tools submenu |
| Retouch | toggle in the "+" menu, off by default | adds the Retouch tool to the request |
| Current time | global filter, invisible | appends the current time to the last user message (not for the translator) |
| traduzione_hy_mt | global filter, acts on the translator only | builds the translation request Hy-MT3 expects from the last message |
| Export files | action (button under each answer) | saves code blocks, diagrams and charts of the message as files, plus Markdown and PDF |
| ⏱ Timings 0.1.0 ([tempi_risposta.py](openwebui/functions/tempi_risposta.py)) | global filter | a status line above each answer with the total time split into loading, waiting, prompt reading (new and cached tokens), thinking, tools and answer, with tokens and tokens/s; installed by [installa_tempi.py](openwebui/admin/installa_tempi.py) |
