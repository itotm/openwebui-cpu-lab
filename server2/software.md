# server2 — software and versions

How to install each piece is in [setup.md](setup.md).

## Base system

| Component | Version |
| --- | --- |
| Host | Debian 13 "trixie", Docker with Compose |
| `ai` image | `debian:trixie` with the Debian build tools (GCC, CMake, Python 3), supervisor, tini, eSpeak NG, ffmpeg |

Every engine is compiled inside the image with `-DGGML_NATIVE=ON` (Zen 5, AVX-512 with VNNI): the image does not run
on a different CPU. The [Dockerfile](config/ai-image/Dockerfile) has one stage per engine, so changing a version
rebuilds only that stage.

## Inference engines

Paths are inside the `ai` container; the llama-swap macros point to them.

| Engine | Version | Directory | Used for | Build / run options |
| --- | --- | --- | --- | --- |
| [llama-swap](https://github.com/mostlygeek/llama-swap) | v283, official Linux binary (sha256 checked in the Dockerfile) | `/usr/local/bin/llama-swap` | single OpenAI-compatible endpoint on `:8080` for every model | run by supervisord with `--watch-config` |
| [ik_llama.cpp](https://github.com/ikawrakow/ik_llama.cpp) | 30df28a3fa (`main`) | `~/src/ik_llama.cpp-30df28a3` | Gemma 4, MedGemma 2, Inkling 2 Mini, Qwen3.6 uncensored and documents (macro `ik`) | `-DGGML_NATIVE=ON -DLLAMA_CURL=OFF`; `-t 6 -tb 12 -b 2048 -ub 2048`, KV cache `q8_0` |
| [llama.cpp](https://github.com/ggml-org/llama.cpp) | b13361 + pull request [#33456](https://github.com/ggml-org/llama.cpp/pull/33456) ([patch](config/ai-image/patch/llamacpp-pr33456-096cffb6-b13361.patch): vision projector of Unlimited-SVG) | `~/src/llama.cpp` | task model Gemma 4 E2B, Hy-MT3 30B-A3B, Unlimited-SVG, EmbeddingGemma 2 (macro `lc`) | `-DGGML_NATIVE=ON -DLLAMA_CURL=OFF`; `-t 12 -tb 12`, KV cache `q8_0` |
| [Janas](https://github.com/prabanta-dev/janas) | v2026.12.16 | `~/src/janas` | 🐉 Qwen4 35B-A3B and 🐲 Qwen3.6 35B-A3B (macro `janas`) | `./build.sh release` (one GPU self-check test removed before the build, it needs a GPU); `--kv 16`, `--langfix` for words in the wrong language, `JANAS_EXPERT_IO=buffered`; calibration cache in `~/.cache/janas` (volume `cache-janas`) |
| [stable-diffusion.cpp](https://github.com/leejet/stable-diffusion.cpp) | master-1248-c48ce01 | `~/src/stable-diffusion.cpp/build` | SDXL and SD 1.5 models, MiniMax-H3, Iris, Mage-Flow Edit, Ideogram 4.6 (macro `sd`); fix faces, SeedVR2 fine upscale and x4 upscale (DGL jobs) | `-DGGML_NATIVE=ON -DGGML_LLAMAFILE=ON -DSD_SERVER_BUILD_FRONTEND=OFF`; 24 threads |
| stable-diffusion.cpp, [Unsloth build](https://github.com/unslothai/stable-diffusion.cpp) | master-982-0518b34-u1cffa3d, prebuilt Linux x86-64 zip (sha256 checked) | `~/src/sd-unsloth/corrente` | most image models, FLUX.3 klein included (macro `sdu`); picks the CPU variant at start | 12 threads; `LD_LIBRARY_PATH` set to its folder |
| [sa3.cpp](https://github.com/betweentwomidnights/sa3.cpp) | 2f61cb0f3f | `~/src/sa3.cpp` | Stable Audio 3 small and medium | `-DSA3_BUILD_SAT=ON -DGGML_CUDA=OFF -DGGML_NATIVE=ON -DGGML_LLAMAFILE=ON`; 12 threads; DiT and decoder quantized to Q4_K_M at load |
| [audio.cpp](https://github.com/0xShug0/audio.cpp) | 4a41a5df33 | `~/src/audio.cpp` | Magenta RealTime 3, MOSS-SoundEffect v2, MiDashengLM-Gen, ACE-Music V1 Flash; Kokoro, Kitten, Reverb and Libra voices; dictation (Fluid Speech Pro) | `scripts/build_linux.sh --deployment-build --backend cpu`; 12 threads |
| [acestep.cpp](https://github.com/ServeurpersoCom/acestep.cpp) | dea01b490b | `~/src/acestep.cpp` | ACE-Step 1.5 songs (`ace-server`, `:8085`) | `-DGGML_NATIVE=ON -DGGML_LLAMAFILE=ON -DGGML_BLAS=OFF` |

All CMake builds use `-DCMAKE_BUILD_TYPE=Release`. Image servers run with `nice -n 19`.

## Python services

| Environment | Packages | Used by |
| --- | --- | --- |
| `~/venv-tts` | numpy, scipy, loguru, onnxruntime, piper-tts, torch (CPU wheel), transformers, huggingface_hub, kokoro | voice service ([services/voices/](services/voices/README.md)) and background removal ([services/background/](services/background/README.md)) |
| system Python 3 + ffmpeg | standard library | dictation service (`~/trascrizione`, `:8088`): ffmpeg turns the browser recording into 16 kHz WAV, a child `audiocpp_server` on 127.0.0.1:8089 transcribes it; its source is not in this repository |

## Containers

| Container | Image / version | Role |
| --- | --- | --- |
| `ai` | `ai-locale:latest`, built from [config/ai-image/](config/ai-image/README.md) | llama-swap, ace-server, the voice service and the dictation service, under supervisord |
| `open-webui` | `ghcr.io/open-webui/open-webui:v0.14.0` | the interface, configured through its API by the scripts in [openwebui/admin/](openwebui/admin/README.md) |
| `strumenti` | `ghcr.io/open-webui/open-terminal:0.19.3` + local layer `strumenti-documenti` | sandbox for documents, charts and diagrams, with no internet access; the layer adds graphviz, librsvg, Liberation fonts, odfpy 1.4.1, mermaid-cli 12.2.0, Chart.js 4.6.3, the converter in `/opt/documenti`, and two additions to Open Terminal's `main.py` that hide 8 functions from the schema the models see and shorten the descriptions of the others ([Dockerfile](config/open-terminal/Dockerfile)) |
| `searxng` | `docker.io/searxng/searxng:2026.12.12-24d2ed53d` | meta search for the Web tool |

## Open WebUI tools and functions

Source in [openwebui/tools/](openwebui/tools/README.md):

| Tool | Version | What it does |
| --- | --- | --- |
| Images ([immagini_sdcpp.py](openwebui/tools/immagini_sdcpp.py)) | 1.3.0 | generate and edit; model chosen by name in the message, menu pick, kind, or default; 319 styles named in Italian, each with synonyms; a model or style picked by the user is not replaced by the chat model's choice; with Lettering on, the words in every image are read and rewritten |
| Retouch ([ritocchi_sdcpp.py](openwebui/tools/ritocchi_sdcpp.py)) | 1.3.0 | remove background, upscale (x4, or x2 "fine" with SeedVR2), fix faces and hands in photos, turn an image into an SVG (Unlimited-SVG) |
| Lettering ([scritte_sdcpp.py](openwebui/tools/scritte_sdcpp.py)) | 1.3.0 | images with exact words: the scene from any image model, the words from a lettering model, checked by Gemma 4 and typeset with a real font when wrong |
| Music ([musica_acestep.py](openwebui/tools/musica_acestep.py)) | 0.9.4 | songs with ACE-Step 1.5 (variants, 45 LoRA genre styles) or ACE-Music V1 Flash, up to 600 s |
| Remix ([remix_acestep.py](openwebui/tools/remix_acestep.py)) | 0.9.4 | remix a song of the chat or an attached file in a new style, add or extract an instrument part, complete an arrangement |
| Sounds ([suoni_stable_audio.py](openwebui/tools/suoni_stable_audio.py)) | 0.6.0 | instrumental music, exact loops, sound effects and sound scenes (Stable Audio 3, Magenta RealTime 3, MOSS-SoundEffect v2, MiDashengLM-Gen) |
| Documents ([documenti.py](openwebui/tools/documenti.py)) | 0.2.0 | PDF, DOCX, ODT, HTML, Markdown, PPTX, XLSX, ODS, CSV, charts and Mermaid/Graphviz diagrams through Open Terminal, with a download panel |
| Web ([web.py](openwebui/tools/web.py)) | 0.1.0 | SearXNG search and page reading (HTML and PDF); private addresses refused |

Images, Retouch and Lettering are generated from one source: in each, the functions of the other two are private
(`_name`), so Open WebUI does not offer them to the model; all three have the same valves.

Functions, from [funzioni.py](openwebui/admin/funzioni.py) unless noted:

| Function | Type | What it does |
| --- | --- | --- |
| Images (Image button) | global filter | adds the Images tool to the request when the *Image* button of the chat is on (on by default in new chats) |
| Retouch, Lettering, Documents, Web | toggles in the "+" menu, off by default | each adds its tool; Lettering also adds one line to the system prompt; every toggle records its id in the request metadata, which the tools read |
| Current time | global filter, invisible | appends the current time to the last user message (not for the translator) |
| traduzione_hy_mt | global filter, acts on the translator only | builds the translation request Hy-MT3 expects from the last message |
| Export files | action (button under each answer) | saves code blocks, diagrams and charts of the message as files, plus Markdown and PDF |
| ⏱ Timings 0.3.0 ([tempi_risposta.py](openwebui/functions/tempi_risposta.py)) | global filter | a status line above each answer with the total time split into loading, waiting, prompt reading, thinking, tools, reading of the tool results and answer, with tokens/s measured by the engine, draft acceptance and context used; installed by [installa_tempi.py](openwebui/admin/installa_tempi.py) |

Music, Remix and Sounds have no toggle: they are switched on per chat from the Tools submenu.

## Fonts of the Lettering tool

The Lettering tool typesets words with real fonts from a folder of the Open WebUI data
(`/app/backend/data/caratteri`, valve `cartella_caratteri`). The font files are not in this repository; they come from
[Google Fonts](https://fonts.google.com/):

| Font | Licence | Font | Licence |
| --- | --- | --- | --- |
| Montserrat (default) | SIL OFL 1.1 | Great Vibes | SIL OFL 1.1 |
| Anton | SIL OFL 1.1 | Pacifico | SIL OFL 1.1 |
| Bebas Neue | SIL OFL 1.1 | Lobster | SIL OFL 1.1 |
| Playfair Display | SIL OFL 1.1 | Permanent Marker | Apache 2.0 |
| Cinzel | SIL OFL 1.1 | Special Elite | Apache 2.0 |
| UnifrakturMaguntia | SIL OFL 1.1 | Press Start 2P | SIL OFL 1.1 |
| Architects Daughter | SIL OFL 1.1 | Share Tech Mono | SIL OFL 1.1 |
