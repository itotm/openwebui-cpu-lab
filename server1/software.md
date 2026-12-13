# server1 — software and versions

How to install each piece is in [setup.md](setup.md).

## Base system

| Component | Version |
| --- | --- |
| Debian | 13.8 "trixie" |
| GCC / CMake | 14.2.0 / 3.31.6 |
| Python | 3.13.5 |
| FFmpeg | 7.1.5 (video assembly, audio conversion) |

## Inference engines

Each engine is built in its own versioned directory under `~/src`; the llama-swap macros point to these paths.

| Engine | Version | Directory | Used for | Build / run options |
| --- | --- | --- | --- | --- |
| [llama-swap](https://github.com/mostlygeek/llama-swap) | v280 (acb9e0b), official Linux binary | `/usr/local/bin/llama-swap` | single OpenAI-compatible endpoint on `:8080` for every model | run with `-watch-config` |
| [ik_llama.cpp](https://github.com/ikawrakow/ik_llama.cpp) | 3fb19c50 | `ik_llama.cpp-3fb19c50` | most chat models, also reading images for Gemma 4 and Inkling 2 Mini (macro `ik`) | `-DGGML_NATIVE=ON` |
| [Janas](https://github.com/prabanta-dev/janas) | v2026.12.11, built from source (`./build.sh release build`) | `janas-2026.12.11` | Qwen3.6 35B-A3B, its uncensored variant and Swift Qwen4 35B-A3B in Janas format (`.jns`), text only | env `JANAS_EXPERT_IO=buffered`; Qwen4 with `--langfix langfix_v4.pt` |
| [llama.cpp](https://github.com/ggml-org/llama.cpp) | v1.1.1 | `llama.cpp-v1.1.1` | Hy-MT3 30B, EmbeddingGemma 2 (macro `lc`) | `-DGGML_NATIVE=ON -DGGML_LLAMAFILE=ON -DBUILD_SHARED_LIBS=ON -DLLAMA_CURL=OFF`; started with `env -u LLAMA_API_KEY` |
| [stable-diffusion.cpp](https://github.com/leejet/stable-diffusion.cpp) | master-1218-1f84309 | `stable-diffusion.cpp-1218` | MiniMax-H3, Nova Comic, RealArchvis, video (macros `sd`, `sdv`), Ideogram 4.6, upscaling (`img-upscale`), face service (PhotoMaker) | `-DGGML_NATIVE=ON -DGGML_LLAMAFILE=ON -DSD_WEBM=ON -DSD_WEBP=ON -DSD_SERVER_BUILD_FRONTEND=ON`; 10 threads (Ideogram 4.6: 20) |
| stable-diffusion.cpp, [Unsloth build](https://github.com/unslothai/stable-diffusion.cpp) | master-982-0518b34-u1cffa3d, prebuilt Linux x86-64 zip | `sd-unsloth/master-982-0518b34-u1cffa3d` | most image models (macro `sdu`) | 20 threads; `LD_LIBRARY_PATH` set to its folder |
| [sa3.cpp](https://github.com/betweentwomidnights/sa3.cpp) | v0.2.8 | `sa3.cpp-0.2.8` | Stable Audio 3 small and medium | `-DGGML_NATIVE=ON -DGGML_LLAMAFILE=ON -DBUILD_SHARED_LIBS=ON -DSA3_BUILD_TOOLS=ON -DSA3_BUILD_SAT=ON` |
| [audio.cpp](https://github.com/0xShug0/audio.cpp) | main e6f39a4e (later than v0.9.8) | `audio.cpp-e6f39a4e` | Magenta RealTime 3, MOSS-SoundEffect v2, MiDashengLM-Gen, ACE-Music V1 Flash; Kokoro, Kitten, Reverb and Libra voices; Fluid Speech Pro and Cohere Transcribe dictation | `-DGGML_NATIVE=ON -DGGML_LLAMAFILE=ON -DAUDIOCPP_DEPLOYMENT_BUILD=ON -DAUDIOCPP_MODEL_SET=full -DAUDIOCPP_STATIC_ESPEAK=ON` |
| [acestep.cpp](https://github.com/ServeurpersoCom/acestep.cpp) | 973517b | `acestep.cpp` | ACE-Step 1.5 songs (`ace-server`, `:8085`) | `-DGGML_NATIVE=ON -DGGML_LLAMAFILE=ON -DGGML_BLAS=OFF` |

All CMake builds use `-DCMAKE_BUILD_TYPE=Release`.

## Python services (venvs)

| venv | Packages | Used by |
| --- | --- | --- |
| `~/venv-tts` | kokoro 0.7.16, piper-tts 1.8.0, torch 2.15.0+cpu, transformers 5.24.1, onnxruntime 1.32.0, soundfile 0.14.0 | voice service ([services/voices/](services/voices/README.md)) |
| `~/venv-volti` | insightface 0.7.3, onnxruntime 1.32.0, pillow 13.0.0 | face service ([services/faces/](services/faces/README.md)) |
| `~/venv-sfondo` | rembg 2.0.88, onnxruntime 1.32.0 | background removal ([services/utilities/](services/utilities/README.md)) |
| `~/venv-stems` | demucs 4.1.0, torch 2.15.0+cpu, torchaudio 2.11.1+cpu | track separation ([services/utilities/](services/utilities/README.md)) |

All with numpy 2.5.5.

## Open WebUI stack

| Service | Image / version | Role |
| --- | --- | --- |
| Open WebUI | `ghcr.io/open-webui/open-webui:v0.14.0` | the interface, configured through its API by the scripts in [openwebui/admin/](openwebui/admin/README.md) |
| Open Terminal | `ghcr.io/open-webui/open-terminal:0.19.0` + local layer `open-terminal-custom:0.19.0-1` | sandbox for documents, charts and diagrams; the layer adds graphviz, plantuml, librsvg, mermaid-cli 12.2.0, Chart.js 4.5.1, odfpy 1.4.1 and the converter in `/opt/documenti` ([Dockerfile](config/open-webui/open-terminal/Dockerfile)) |
| SearXNG | `searxng/searxng:2026.12.6-410179429` | meta search for the Web tool |

## Open WebUI tools and functions

Source in [openwebui/tools/](openwebui/tools/README.md):

| Tool | Version | What it does |
| --- | --- | --- |
| 🎨 Images ([immagini_sdcpp.py](openwebui/tools/immagini_sdcpp.py)) | 0.9.14 | generate and edit; model chosen by name in the message (read from the message itself if the chat model does not pass it), menu pick, kind, or default; 20 styles named by genre (LoRA + prompt) with Italian and English synonyms; a style or model picked by the user changes only on an explicit request |
| 🪄 Retouch ([ritocchi_sdcpp.py](openwebui/tools/ritocchi_sdcpp.py)) | 0.9.14 | upscale, remove background, repair faces in photos, convert icons, logos, charts and diagrams to SVG; same code as Images, written by [ritocchi.py](openwebui/admin/ritocchi.py) with the other two methods private |
| Music ([musica_acestep.py](openwebui/tools/musica_acestep.py)) | 0.10.0 | songs with ACE-Step (variants, LoRA styles, remix, cover, repaint, extend), track separation; variant `ace-music` with ACE-Music V1 Flash on audio.cpp (on trial: no styles, no remix) |
| Sounds ([suoni_stable_audio.py](openwebui/tools/suoni_stable_audio.py)) | 0.6.2 | sound effects and short music (Stable Audio 3, MOSS-SoundEffect, Magenta RT3, MiDashengLM-Gen) |
| Video ([video_sdcpp.py](openwebui/tools/video_sdcpp.py)) | 0.3.1 | short clips (MiniMax-H3, LTX-2.3), audio added for mute models |
| Faces ([visi_photomaker.py](openwebui/tools/visi_photomaker.py)) | 0.3.1 | PhotoMaker v1/v2 portraits from a reference photo |
| Documents ([documenti.py](openwebui/tools/documenti.py)) | 0.2.0 | PDF, DOCX, ODT, PPTX, XLSX, CSV, charts and Mermaid/Graphviz diagrams through Open Terminal, with a download panel |
| Web ([web.py](openwebui/tools/web.py)) | 0.1.0 | SearXNG search and page reading |

Functions:

| Function | Type | What it does |
| --- | --- | --- |
| Images | global filter, always on | adds the Images tool to every chat request (not to task requests or the translator); from [funzioni.py](openwebui/admin/funzioni.py) |
| 🪄 Retouch | switch in the + menu, off by default | adds the Retouch tool to the chat; from [funzioni.py](openwebui/admin/funzioni.py) |
| Current time | global filter, invisible | appends the current time to the last user message; from [funzioni.py](openwebui/admin/funzioni.py) |
| Translator ([filtro_traduzione.py](openwebui/functions/filtro_traduzione.py)) | global filter, only for the translator entry | sends Hy-MT3 only the last message, inside its official prompt; target language from the first words ("in French: …"), else English for an Italian text and Italian for any other; installed by [funzioni.py](openwebui/admin/funzioni.py) |
| Export files | action (button under each answer) | saves code blocks, diagrams and charts of the message as files, plus Markdown and PDF; from [funzioni.py](openwebui/admin/funzioni.py) |
| ⏱ Timings 0.1.0 ([tempi_risposta.py](openwebui/functions/tempi_risposta.py)) | global filter | a status line above each answer with the total time split into loading, waiting, prompt reading (new and cached tokens), thinking, tools and answer, with tokens and tokens/s; installed by [installa_tempi.py](openwebui/admin/installa_tempi.py) |

The other tools are switched on per chat from + → Tools.
