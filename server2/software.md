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
| [llama-swap](https://github.com/mostlygeek/llama-swap) | v288, official Linux binary (sha256 checked in the Dockerfile) | `/usr/local/bin/llama-swap` | single OpenAI-compatible endpoint for every model, on 127.0.0.1:8081 behind the queue on `:8080` | run by supervisord with `--watch-config` |
| [ik_llama.cpp](https://github.com/ikawrakow/ik_llama.cpp) | 8de58eeb9 (`main`) | `~/src/ik_llama.cpp` | Qwen3.6 documents (macro `ik`) | `-DGGML_NATIVE=ON -DLLAMA_CURL=OFF`; `-t 6 -tb 12 -b 2048 -ub 2048`, KV cache `q8_0` |
| [llama.cpp](https://github.com/ggml-org/llama.cpp) | b13361 + pull request [#33456](https://github.com/ggml-org/llama.cpp/pull/33456) ([patch](config/ai-image/patch/llamacpp-pr33456-096cffb6-b13361.patch): vision projector of Unlimited-SVG) | `~/src/llama.cpp` | task model Gemma 4 E2B, helpers Gemma 4 E4B and Qwen3-VL 4B, Hy-MT3 30B-A3B, Unlimited-SVG, EmbeddingGemma 2 (macro `lc`) | `-DGGML_NATIVE=ON -DLLAMA_CURL=OFF`; `-t 12 -tb 12`, KV cache `q8_0` |
| [Janas](https://github.com/prabanta-dev/janas) | v2026.12.28 + two [local patches](config/ai-image/patch/README.md): picture cache, free memory of the container | `~/src/janas` | 💎 Gemma 4 26B-A4B, 🐲 Qwen4 35B-A3B, 🐉 Qwen3.6 35B-A3B and 🔓 Qwen3.6 uncensored (macro `janas`) | `./build.sh release` (one GPU self-check test removed before the build, it needs a GPU); `--kv 16`; `--mtp` for the drafts of Gemma 4, `--langfix` against words in the wrong language for the Qwen entries; `JANAS_EXPERT_IO=buffered`; calibration cache in `~/.cache/janas` (volume `janas-cache`) |
| [stable-diffusion.cpp](https://github.com/leejet/stable-diffusion.cpp) | master-1350-f8259ea | `~/src/stable-diffusion.cpp/build` | MiniMax-H3, Iris, Mage-Flow Edit, Ideogram 4.6 (macro `sd`); fix faces, Kandinsky ImageSR fine upscale and x4 upscale (DGL jobs) | `-DGGML_NATIVE=ON -DGGML_LLAMAFILE=ON -DSD_SERVER_BUILD_FRONTEND=OFF`; 24 threads |
| stable-diffusion.cpp, [Unsloth build](https://github.com/unslothai/stable-diffusion.cpp) | master-982-0518b34-ua1f8282, prebuilt Linux x86-64 zip (sha256 checked) | `~/src/sd-unsloth/corrente` | most image models, FLUX.3 klein included (macro `sdu`); picks the CPU variant at start | 12 threads; `LD_LIBRARY_PATH` set to its folder |
| [sa3.cpp](https://github.com/betweentwomidnights/sa3.cpp) | 5e04b64 | `~/src/sa3.cpp` | Stable Audio 3 small and medium | `-DSA3_BUILD_SAT=ON -DGGML_CUDA=OFF -DGGML_NATIVE=ON -DGGML_LLAMAFILE=ON`; 12 threads; DiT and decoder quantized to Q4_K_M at load |
| [audio.cpp](https://github.com/0xShug0/audio.cpp) | cc24933d | `~/src/audio.cpp` | Magenta RealTime 3, MOSS-SoundEffect v2; Kokoro, Kitten, Reverb and Libra voices; dictation (Fluid Speech Pro) | `scripts/build_linux.sh --deployment-build --backend cpu`; 12 threads |
| [acestep.cpp](https://github.com/ServeurpersoCom/acestep.cpp) | dea01b490b with [acestep-dreamvae-threads.patch](config/ai-image/patch/acestep-dreamvae-threads.patch) | `~/src/acestep.cpp` | ACE-Step 1.5 songs (`ace-server`, `:8085`), DreamVAE decoder, threads from the variable `ACE_THREADS` | `-DGGML_NATIVE=ON -DGGML_LLAMAFILE=ON -DGGML_BLAS=OFF` |

All CMake builds use `-DCMAKE_BUILD_TYPE=Release`. Image servers run with `nice -n 19`.

## Python services

| Environment | Packages | Used by |
| --- | --- | --- |
| `~/venv-tts` | numpy, scipy, loguru, onnxruntime, piper-tts, torch (CPU wheel), transformers, huggingface_hub, kokoro | voice service ([services/voices/](services/voices/README.md)) and background removal ([services/background/](services/background/README.md)) |
| `~/venv-queue` | aiohttp 3.14.5, PyYAML 6.0.5 | queue in front of llama-swap ([services/queue/](services/queue/README.md)) |
| system Python 3 + ffmpeg | standard library | dictation service (`~/transcription`, `:8088`): ffmpeg turns the browser recording into 16 kHz WAV, a child `audiocpp_server` on 127.0.0.1:8089 transcribes it ([services/transcription/](services/transcription/README.md)) |

## Containers

| Container | Image / version | Role |
| --- | --- | --- |
| `ai` | `local-ai:latest`, built from [config/ai-image/](config/ai-image/README.md) | the queue, llama-swap, ace-server, the voice service and the dictation service, under supervisord |
| `open-webui` | `ghcr.io/open-webui/open-webui:v0.14.3` | the interface, configured through its API by the scripts in [openwebui/admin/](openwebui/admin/README.md) |
| `open-terminal` | `ghcr.io/open-webui/open-terminal:0.19.3` + local layer `open-terminal-documents` | sandbox for documents, charts and diagrams, with no internet access; the layer adds graphviz, librsvg, Liberation fonts, odfpy 1.4.1, mermaid-cli 12.2.0, Chart.js 4.6.3, the converter in `/opt/documents`, and two additions to Open Terminal's `main.py` that hide 8 functions from the schema the models see and shorten the descriptions of the others ([Dockerfile](config/open-terminal/Dockerfile)) |
| `books` | `book-translator:latest`, built from [config/books/](config/books/README.md): Python 3.13 slim with [calibre-novel-translator](https://github.com/itotm/calibre-novel-translator) at 574cd5c2, without calibre | translates the EPUBs given to the Books tool, in the background |
| `searxng` | `docker.io/searxng/searxng:2026.12.12-24d2ed53d` | meta search for the Web tool |

## Open WebUI tools and functions

Source in [shared/](../shared/README.md). The versions are those installed here; the shared copy is newer and is being installed:

| Tool | Version | What it does |
| --- | --- | --- |
| Images ([images_sdcpp.py](../shared/common/tools/images_sdcpp.py)) | 1.9.12 | generate and edit; the entry picked in the Image menu always wins, then the preferences, then the model or style named in the message, else Gemma 4 E4B reads the catalogue and the tool asks with the entries that fit; 554 styles named in Italian, with synonyms, each on the model that draws it best; a prompt that is not in English is sent back to the chat model; quick drafts ("in bozza"), steps on request; edits on Fibo 2.0 |
| Retouch ([ritocchi_sdcpp.py](../shared/common/tools/images_sdcpp.py)) | 1.9.12 | remove background, upscale (x4, or "fine" x2 and x4 with Kandinsky ImageSR), extend an image beyond its borders, fix faces and hands in photos, turn an image into an SVG (Unlimited-SVG) |
| Lettering ([scritte_sdcpp.py](../shared/common/tools/images_sdcpp.py)) | 1.9.12 | images with exact words: a title or caption laid over the scene, a sign inside it, or a project with 2–20 labels, explanations, arrows, notes and a title, in one of 32 styles or in a new one, with a different layout every time; the words typeset with real fonts, the titles drawn by an image model and read back; fonts and titles follow the style by tags ([lettering.json](../shared/common/catalog/lettering.json)) |
| Music ([music_acestep.py](../shared/common/tools/music_acestep.py)) | 0.12.0 | songs with ACE-Step 1.5 (variants, 48 genre styles: 47 adapters, and Country made by its description alone), up to 600 s |
| Remix ([remix_acestep.py](../shared/common/tools/music_acestep.py)) | 0.12.0 | remix a song of the chat or an attached file in a new style, add or extract an instrument part, complete an arrangement |
| Sounds ([sounds_stable_audio.py](../shared/common/tools/sounds_stable_audio.py)) | 0.6.7 | instrumental music, exact loops and sound effects (Stable Audio 3, Magenta RealTime 3, MOSS-SoundEffect v2) |
| Documents ([documents.py](../shared/common/owui/documents.py)) | 0.3.1 | PDF, DOCX, ODT, HTML, Markdown, PPTX, XLSX, ODS, CSV, charts, Mermaid/Graphviz diagrams and exact figures written as SVG (geometry, theorems, shapes with measures) through Open Terminal, with a download panel |
| Web ([web.py](../shared/common/owui/web.py)) | 0.1.0 | SearXNG search and page reading (HTML and PDF); private addresses refused |
| Books ([books.py](../shared/common/owui/books.py)) | 0.2.0 | starts the translation of an attached EPUB in the background, says how far it is and gives the translated EPUB |

Images, Retouch and Lettering are generated from one source: in each, the functions of the other two are private
(`_name`), so Open WebUI does not offer them to the model; all three have the same valves.

Functions, from [functions.py](../shared/common/owui/functions.py) unless noted:

| Function | Type | What it does |
| --- | --- | --- |
| 🧰 Auto tools 0.4.10 ([auto_tools.py.template](../shared/common/owui/auto_tools.py.template)) | toggle in the "+" menu, on by default on every chat model except the translator | Gemma 4 E4B reads the message and switches on the tools it needs, Images included; they stay on for the whole chat; checks in the code correct it (Lettering only when words are asked for, charts and geometry to Documents, dictated words, backgrounds to remove, files to download, explicit web searches) and decide the plain cases when it does not answer; Books, for a whole EPUB, is decided by the code alone |
| Images (Image button) | global filter | adds the Images tool to the request when the *Image* button of the chat is on (off by default; it serves to pick the model) |
| Retouch, Lettering, Documents, Web, Books | toggles in the "+" menu, off by default | each adds its tool; Lettering, Documents and Books also add a line to the system prompt, and Lettering a note with the number of labels to write; every toggle records its id in the request metadata, which the tools read |
| Current time | global filter, invisible | appends the current time to the last user message (not for the translator) |
| traduzione_hy_mt | global filter, acts on the translator only | builds the translation request Hy-MT3 expects from the last message |
| Export files | action (button under each answer) | saves code blocks, diagrams and charts of the message as files, plus Markdown and PDF |
| ⏱ Timings 0.4.0 ([response_times.py](../shared/common/owui/response_times.py)) | global filter | a status line above each answer with the total time split into loading, choice of the tools, waiting, prompt reading, thinking, tools, reading of the tool results and answer, with tokens/s measured by the engine, draft acceptance and context used; installed by [installa_tempi.py](../shared/common/owui/install_response_times.py) |

Music, Remix and Sounds have no toggle: Auto tools or the Tools submenu switch them on.

The **status bar** in the corner of every page is not a function: [loader.js](../shared/common/catalog/loader_template.js) draws it from a
small JSON file written by the [status service](services/status/README.md).

## Fonts of the Lettering tool

The Lettering tool typesets words with real fonts from a folder of the Open WebUI data
(`/app/backend/data/fonts`, valve `fonts_folder`; the valve `fonts` maps keywords to files, [lettering.json](../shared/common/catalog/lettering.json),
in the same folder, gives each file its tags): 65 files, all under the SIL OFL 1.1 or Apache 2.0 licence. The font files are not in
this repository;
[lettering_controlla.py](../shared/common/catalog/check_lettering.py) checks that every file named in the list is there. [Routed Gothic](https://github.com/dse/routed-gothic) (upright and half italic, the lettering of the blueprint) comes
from its own repository, the others from [Google Fonts](https://fonts.google.com/): Montserrat (the default), Almendra, Amatic
SC, Anton, Architects Daughter, Audiowide, B612 Mono, Bangers, Bebas Neue, Berkshire Swash, Cabin Sketch, Caveat, Chakra Petch,
Cinzel, Cinzel Decorative, Comic Neue, Cormorant, Covered By Your Grace, Creepster, EB Garamond, Eagle Lake, Elsie Swash Caps,
Federant, Fredoka, Gochi Hand, Great Vibes, Griffy, Homemade Apple, IBM Plex Mono, IM Fell English, Josefin Sans, Jura, Kaushan
Script, La Belle Aurore, Limelight, Lobster, Macondo, Metamorphous, Monoton, New Rocker, Oswald, Oxanium, Pacifico, Patrick Hand,
Permanent Marker, Pirata One, Playfair Display, Poiret One, Press Start 2P, Reenie Beanie, Righteous, Rock Salt, Russo One, Rye,
Sancreek, Shadows Into Light, Share Tech Mono, Shrikhand, Special Elite, Stardos Stencil, Uncial Antiqua, UnifrakturMaguntia and
VT323.
Without them the tool uses DejaVu Sans Bold.
