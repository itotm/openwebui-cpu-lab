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
| [llama-swap](https://github.com/mostlygeek/llama-swap) | v286 (4d1736d), official Linux binary | `/usr/local/bin/llama-swap` | single OpenAI-compatible endpoint for every model, on 127.0.0.1:8081 behind the queue on `:8080` | run with `-watch-config` |
| [ik_llama.cpp](https://github.com/ikawrakow/ik_llama.cpp) | 8de58eeb9 | `ik_llama.cpp-8de58eeb9` | Qwen3.6 for long documents and NemoChonk Nano, also reading images, and the task model Gemma 4 E2B (macro `ik`) | `-DGGML_NATIVE=ON` |
| [Janas](https://github.com/prabanta-dev/janas) | v2026.12.28, built from source (`./build.sh release build`) | `janas-v2026.12.28` | Gemma 4 26B-A4B from the GGUF, also reading images (with a `.vision.jns` beside it); Qwen3.6 35B-A3B, its uncensored variant and Swift Qwen4 35B-A3B in Janas format (`.jns`), text only | env `JANAS_EXPERT_IO=buffered`; `--kv 8` (8-bit KV cache; Gemma 4 `--kv 16`); Qwen4 with `--langfix langfix_v4.pt`; `JANAS_HEAD_BITS=4` on the Qwen3.6 entries ([test](tests/README.md#output-head-at-4-bits-janas)); `JANAS_EXPERTS=7` on Gemma 4 ([test](tests/README.md#gemma-4-with-7-experts)); built with changes of our own, not published here: a [cache of the encoded pictures](tests/README.md#picture-cache-in-janas) and the [1-bit output head](tests/README.md#output-head-at-1-bit-janas) (`JANAS_HEAD1=1024`, on Qwen4 and Qwen3.6) |
| [llama.cpp](https://github.com/ggml-org/llama.cpp) | v1.2.0 | `llama.cpp-v1.2.0` | the helpers Gemma 4 E4B and Qwen3-VL 4B (with images), Hy-MT3 30B, EmbeddingGemma 2 (macro `lc`); Unlimited-SVG on a patched v1.1.1 (`llama.cpp-v1.1.1-svg`) | `-DGGML_NATIVE=ON -DGGML_LLAMAFILE=ON -DBUILD_SHARED_LIBS=ON -DLLAMA_CURL=OFF`; started with `env -u LLAMA_API_KEY` |
| [stable-diffusion.cpp](https://github.com/leejet/stable-diffusion.cpp) | master-1350-f8259ea | `stable-diffusion.cpp-1350` | MiniMax-H3, images and video (macros `sd`, `sdh`), Ideogram 4.6, upscaling (`img-upscale`, `img-seedvr2`), face and hand repair (`img-ritocco`), face service (PhotoMaker) | `-DGGML_NATIVE=ON -DGGML_LLAMAFILE=ON -DSD_WEBM=ON -DSD_WEBP=ON -DSD_SERVER_BUILD_FRONTEND=OFF`; 10 threads (Ideogram 4.6, upscaling and repair: 20) |
| stable-diffusion.cpp, [Unsloth build](https://github.com/unslothai/stable-diffusion.cpp) | master-982-0518b34-ua1f8282, prebuilt Linux x86-64 zip | `sd-unsloth/master-982-0518b34-ua1f8282` | most image models (macro `sdu`), LTX video (macro `sdv`) | 20 threads, 10 for video; `LD_LIBRARY_PATH` set to its folder |
| [sa3.cpp](https://github.com/betweentwomidnights/sa3.cpp) | main 5e04b64 (later than v0.2.8) | `sa3.cpp-5e04b64` | Stable Audio 3 small and medium, models and decoders in Q4_K_M (`--encoding q4_k_m --ae-encoding q4_k_m`) | `-DGGML_NATIVE=ON -DGGML_LLAMAFILE=ON -DBUILD_SHARED_LIBS=ON -DSA3_BUILD_TOOLS=ON -DSA3_BUILD_SAT=ON` |
| [audio.cpp](https://github.com/0xShug0/audio.cpp) | main cc24933d (later than v0.9.8) | `audio.cpp-cc24933d` | Magenta RealTime 3, MOSS-SoundEffect v2; Kokoro, Kitten, Reverb and Libra voices; Fluid Speech Pro and Cohere Transcribe dictation | `-DGGML_NATIVE=ON -DGGML_LLAMAFILE=ON -DAUDIOCPP_DEPLOYMENT_BUILD=ON -DAUDIOCPP_MODEL_SET=full -DAUDIOCPP_STATIC_ESPEAK=ON` |
| [acestep.cpp](https://github.com/ServeurpersoCom/acestep.cpp) | dea01b4 with [acestep-dreamvae-threads.patch](scripts/acestep-dreamvae-threads.patch) | `acestep.cpp-dea01b4-dreamvae` | ACE-Step 1.5 songs (`ace-server`, `:8085`), DreamVAE decoder, threads from the variable `FILI` | `-DGGML_NATIVE=ON -DGGML_LLAMAFILE=ON -DGGML_BLAS=OFF` |

All CMake builds use `-DCMAKE_BUILD_TYPE=Release`.

## Python services (venvs)

| venv | Packages | Used by |
| --- | --- | --- |
| `~/coda-ai/venv` | aiohttp 3.14.5, PyYAML 6.0.5 | queue in front of llama-swap ([services/queue/](services/queue/README.md)) |
| `~/venv-tts` | kokoro 0.7.16, piper-tts 1.8.0, torch 2.15.0+cpu, transformers 5.24.1, onnxruntime 1.32.0, soundfile 0.14.0 | voice service ([services/voices/](services/voices/README.md)) |
| `~/venv-volti` | insightface 0.7.3, onnxruntime 1.32.0, pillow 13.0.0 | face service ([services/faces/](services/faces/README.md)) |
| `~/venv-sfondo` | rembg 2.0.88, onnxruntime 1.32.0, pillow | background removal ([sfondo_server.py](../shared/comune/servizi/sfondo_server.py)), thumbnails of the image menu ([miniature.py](openwebui/admin/catalogo/miniature.py)) |
| `~/venv-stems` | demucs 4.1.0, torch 2.15.0+cpu, torchaudio 2.11.1+cpu | track separation ([services/utilities/](services/utilities/README.md)) |

All with numpy 2.5.5.

## Open WebUI stack

| Service | Image / version | Role |
| --- | --- | --- |
| Open WebUI | `ghcr.io/open-webui/open-webui:v0.14.3` | the interface, configured through its API by the scripts in [openwebui/admin/](openwebui/admin/README.md) |
| Open Terminal | `ghcr.io/open-webui/open-terminal:0.19.3` + local layer `open-terminal-custom:0.19.3-4` | sandbox for documents, charts and diagrams; the layer adds graphviz, plantuml, librsvg, mermaid-cli 12.2.0, Chart.js 4.6.3, odfpy 1.4.1 and the converter in `/opt/documenti`, hides 8 functions from the models and shortens the descriptions of the others ([Dockerfile](config/open-webui/open-terminal/Dockerfile)) |
| SearXNG | `searxng/searxng:2026.12.12-24d2ed53d` | meta search for the Web tool |

## Open WebUI tools and functions

Source in [shared/](../shared/README.md). A preference chosen in a tool wins over the message ([rules](../shared/README.md#rules-of-the-tools)):

| Tool | Version | What it does |
| --- | --- | --- |
| 🎨 Images ([immagini_sdcpp.py](../shared/comune/strumenti/immagini_sdcpp.py)) | 1.9.12 | generate and edit, also as a quick draft; the entry picked in the Image menu always wins, then the preferences, then the model or style named in the message, else a small helper model reads the catalogue and the tool asks with 6–8 fitting entries; 554 styles named in Italian, with synonyms, each on the model that draws it best; a prompt that is not in English is sent back to the chat model |
| 🪄 Retouch ([ritocchi_sdcpp.py](../shared/comune/strumenti/immagini_sdcpp.py)) | 1.9.12 | upscale (×4 in a minute, or "fine" ×2 and ×4 with Kandinsky ImageSR), extend an image beyond its borders, remove background, repair faces and hands in photos, convert icons, logos, charts and diagrams to SVG |
| 🔤 Lettering ([scritte_sdcpp.py](../shared/comune/strumenti/immagini_sdcpp.py)) | 1.9.12 | images with exact words: a title or caption laid over the scene, a sign inside it, or a project with 2–20 labels, explanations, arrows, notes and a title, in one of 32 styles (colour plate, blueprint, comic, steampunk, illuminated manuscript, …) or in a new one, with a different layout, fonts and title every time; neutral tone unless the message asks for another; a window asks for the style; the words typeset with real fonts, the titles drawn by an image model and read back ([lettering.md](lettering.md)) |
| 🎵 Music ([musica_acestep.py](../shared/comune/strumenti/musica_acestep.py)) | 0.12.0 | songs with ACE-Step (variants, 47 genres: 46 adapters, and Country made by its description alone), up to 10 minutes; a length written in the message always counts; default variant `alta-plus`, DCW on for the turbo models |
| 🎛️ Remix ([remix_acestep.py](../shared/comune/strumenti/musica_acestep.py)) | 0.12.0 | remix, cover, repaint and extend a song of the chat or an attached audio file, track separation; same code as Music, written by [costruisci.py](../shared/costruisci.py) with the other method private |
| Sounds ([suoni_stable_audio.py](../shared/comune/strumenti/suoni_stable_audio.py)) | 0.6.7 | sound effects and short music (Stable Audio 3, MOSS-SoundEffect, Magenta RT3) |
| Video ([video_sdcpp.py](../shared/comune/strumenti/video_sdcpp.py)) | 0.4.2 | short clips (MiniMax-H3, LTX-2.5 at 8 or 2 steps), audio added for mute models; the starting image can come from the chat or from the files of the Machine |
| Faces ([visi_photomaker.py](../shared/comune/strumenti/visi_photomaker.py)) | 0.3.2 | PhotoMaker v1/v2 portraits from a reference photo |
| Documents ([documenti.py](../shared/comune/owui/documenti.py)) | 0.3.1 | PDF, DOCX, ODT, PPTX, XLSX, CSV, charts, Mermaid/Graphviz diagrams and exact figures written as SVG (geometry, theorems, shapes with measures) through Open Terminal, with a download panel |
| Web ([web.py](../shared/comune/owui/web.py)) | 0.1.0 | SearXNG search and page reading |

Images, Retouch and Lettering are written by
[strumenti_immagini.py](../shared/comune/strumenti/strumenti_immagini.py) from
[one source](../shared/README.md): in each, the methods of the other two are private, so Open
WebUI does not offer them to the model.

Functions:

| Function | Type | What it does |
| --- | --- | --- |
| 🧰 Auto tools 0.5.1 ([auto_strumenti.py.modello](../shared/comune/owui/auto_strumenti.py.modello)) | switch in the + menu, on by default on the chat models | Gemma 4 E4B reads the message and switches on the tools it needs, Images included; they stay on for the whole chat; checks in the code correct it (Lettering when words are asked for and only then, charts and geometry to Documents, cut-outs to Retouch); tells the chat model which preferences of those tools are already set; installed by [funzioni.py](../shared/comune/owui/funzioni.py) |
| Images (Image button) | global filter | adds the Images tool when the *Image* button of the chat is on (off by default; it serves to pick the model); from [funzioni.py](../shared/comune/owui/funzioni.py) |
| 🪄 Retouch, 🔤 Lettering, 📄 Documents, 🌐 Web | switches in the + menu, off by default | each adds its tool to the chat; Lettering and Documents also add a line to the system prompt, and Lettering a note with the number of labels to write; from [funzioni.py](../shared/comune/owui/funzioni.py) |
| Current time | global filter, invisible | appends the current time to the last user message; from [funzioni.py](../shared/comune/owui/funzioni.py) |
| Translator ([filtro_traduzione.py](../shared/comune/owui/filtro_traduzione.py)) | global filter, only for the translator entry | sends Hy-MT3 only the last message, inside its official prompt; target language from the first words ("in French: …"), else English for an Italian text and Italian for any other; installed by [funzioni.py](../shared/comune/owui/funzioni.py) |
| Export files | action (button under each answer) | saves code blocks, diagrams and charts of the message as files, plus Markdown and PDF; from [funzioni.py](../shared/comune/owui/funzioni.py) |
| ⏱ Timings 0.4.0 ([tempi_risposta.py](../shared/comune/owui/tempi_risposta.py)) | global filter | a status line above each answer with the total time split into loading, choice of the tools, waiting, prompt reading (new and cached tokens), thinking, tools and answer, with tokens and tokens/s; installed by [installa_tempi.py](../shared/comune/owui/installa_tempi.py) |

Every tool can also be switched on by hand from + → Tools.

The **status icon** ⓘ in the corner of every page (summary as its tooltip, details on click, orange dot when jobs wait) and the orange ⚙️ next to the
“+”, which shows the tools with a preference that is not the default, are not functions: [loader.js](../shared/comune/catalogo/loader_modello.js) draws them, the first from a
small JSON file written by the [status service](services/status/README.md).

## Fonts of the Lettering tool

The Lettering tool typesets words with real fonts from a folder of the Open WebUI data
(`/app/backend/data/caratteri`, valve `cartella_caratteri`). [lettering.json](../shared/comune/catalogo/lettering.json), in the
same folder, gives each font its tags, its uses and the words that ask for it; the valve `caratteri` is only for exceptions.
The 65 font files are not in this repository. [Routed Gothic](https://github.com/dse/routed-gothic) (upright and half italic, the lettering of the
blueprint) comes from its own repository, the others from [Google Fonts](https://fonts.google.com/): Montserrat (the
default), Almendra, Amatic SC, Anton, Architects Daughter, Audiowide, B612 Mono, Bangers, Bebas Neue, Berkshire Swash,
Cabin Sketch, Caveat, Chakra Petch, Cinzel, Cinzel Decorative, Comic Neue, Cormorant, Covered By Your Grace, Creepster,
EB Garamond, Eagle Lake, Elsie Swash Caps, Federant, Fredoka, Gochi Hand, Great Vibes, Griffy, Homemade Apple, IBM Plex
Mono, IM Fell English, Josefin Sans, Jura, Kaushan Script, La Belle Aurore, Limelight, Lobster, Macondo, Metamorphous,
Monoton, New Rocker, Oswald, Oxanium, Pacifico, Patrick Hand, Permanent Marker, Pirata One, Playfair Display, Poiret
One, Press Start 2P, Reenie Beanie, Righteous, Rock Salt, Russo One, Rye, Sancreek, Shadows Into Light, Share Tech Mono,
Shrikhand, Special Elite, Stardos Stencil, Uncial Antiqua, UnifrakturMaguntia and VT323.
Without them the tool uses DejaVu Sans Bold.
