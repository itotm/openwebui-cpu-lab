# server2

AMD Ryzen 9 9900X3D with 64 GB of DDR5, no GPU used. Everything runs in Docker on a desktop that is also used for
other work: one container with the inference engines, Open WebUI, SearXNG, an Open Terminal sandbox and a book translator.

[← back to the repository](../README.md)

## Documents

| File | Content |
| --- | --- |
| [hardware.md](hardware.md) | CPU, memory, storage and the memory budget of the AI services |
| [software.md](software.md) | every component with its exact version, build options |
| [architecture.md](architecture.md) | how the pieces fit: containers, ports, llama-swap capacity router and macros, services, Open WebUI |
| [setup.md](setup.md) | how to replicate the configuration, step by step |
| [models.md](models.md), [models.tsv](models.tsv) | every model file used: size, origin, sha256, which entries use it; local conversions |
| [tests/](tests/README.md) | test results with charts: memory bandwidth, chat quality and speed, threads and engines, Gemma 4 and Qwen4 options, engine versions, reasoning selector, long documents, small helper models, images, lettering, music, timings |

## Configuration and code

| Path | Content |
| --- | --- |
| [config/compose.yaml](config/compose.yaml) | the five containers: `ai` (queue, llama-swap, ace-server, voice and dictation services), Open WebUI, SearXNG, Open Terminal (`strumenti`), book translator (`libri`) |
| [config/books/](config/books/README.md) | image and settings of the book translator |
| [config/ai-image/](config/ai-image/README.md) | [Dockerfile](config/ai-image/Dockerfile) of the `ai` image (every engine built for this CPU), [supervisord.conf](config/ai-image/supervisord.conf) and the [patches](config/ai-image/patch/README.md) of llama.cpp and Janas |
| [config/llama-swap/config.yaml](config/llama-swap/config.yaml) | the llama-swap configuration (53 entries: chat, translation, embeddings, task model, two helpers of the tools, images, face repair, upscaling, background removal, image to SVG, songs, sounds) |
| [config/tempi.json](config/tempi.json) | speeds and image times measured on this server, written into the menu names and descriptions by [voci_en.py](openwebui/admin/voci_en.py) |
| [config/open-webui/](config/open-webui/README.md) | [custom.css](config/open-webui/custom.css) (look of the interface) and [loader.js](config/open-webui/loader.js) (image-model menu, status bar, voice drop-down), generated from [loader_modello.js](config/open-webui/loader_modello.js) |
| [config/systemd/](config/systemd/README.md) | the user service of the status bar, the only one that runs on the host |
| [config/open-terminal/](config/open-terminal/README.md) | [Open Terminal image](config/open-terminal/Dockerfile) with the [document converter](config/open-terminal/documenti/README.md) and a shorter function schema |
| [config/searxng/](config/searxng/README.md) | [settings.yml](config/searxng/settings.yml) and [limiter.toml](config/searxng/limiter.toml) |
| [openwebui/tools/](openwebui/tools/README.md) | Open WebUI tools: Images, Retouch, Lettering, Music, Remix, Sounds, Documents, Web, Books |
| [openwebui/functions/](openwebui/functions/README.md) | the ⏱ Timings filter (time of each answer, split into loading, choice of the tools, prompt reading, thinking, tools and answer) |
| [openwebui/admin/](openwebui/admin/README.md) | scripts that configure Open WebUI through its API ([sito.py](openwebui/admin/sito.py) holds the values of the installation), the 🧰 Auto tools filter, the image-style catalogue and the task-model prompts |
| [services/](services/README.md) | [queue](services/queue/README.md) in front of llama-swap (one heavy job at a time), [voice service](services/voices/README.md) (text-to-speech, OpenAI API), [dictation service](services/transcription/README.md) (speech-to-text, OpenAI API) and [background removal](services/background/README.md) (BiRefNet), run inside the `ai` container; [status service](services/status/README.md) (memory, CPU, containers and loaded models for the status bar of Open WebUI), run on the host |
| [scripts/](scripts/README.md) | model download from the [manifest](scripts/manifest-modelli.tsv) with sha256 checks (also with parallel connections), local Q8_0 conversions, LoRA metadata fix, DoRA to LoKr conversion of two song genres |

## In short

| | |
| --- | --- |
| Chat | 💎 Gemma 4 26B-A4B (default), 🐲 Qwen4 35B-A3B (Swift, 3 bits), 🐉 Qwen3.6 35B-A3B, 🔓 Qwen3.6 uncensored, 📄 Qwen3.6 documents 128k, 💻 NemoChonk Nano 95B-A7B, 🌍 Hy-MT3 30B-A3B translator; Gemma 4 (with images), Qwen4, Qwen3.6 and the uncensored Qwen3.6 (text only) on Janas, the translator on llama.cpp, the others on ik_llama.cpp with images; reasoning Off, Low, Medium, High |
| Tools of a chat | switched on by 🧰 Auto tools: Gemma 4 E4B reads the message and picks what it needs |
| Hidden models | Gemma 4 E2B (task model: titles, tags, search queries, in Italian; no follow-up questions), Gemma 4 E4B (picks tools and image models, reads drawn words back), Qwen3-VL 4B (finds the parts to label, reads drawn titles back), EmbeddingGemma 2 (embeddings), Unlimited-SVG (image to SVG) |
| Images | 33 image entries: FLUX.3 klein (default), Fibo 2.0 (default for edits), FLUX.2 klein 4B and 9B, Krea 2, Z-Image and BEYOND REALITY, Qwen-Image 2.1, MiniMax-H3, Anima, SDXL and SD 1.5 models, MOSS-Image and Juggernaut, Ming-Image, Ideogram 4.6, ERNIE-Image, Iris, Mage-Flow; 522 styles named in Italian (475 on FLUX.3 klein, 467 of them as a long prompt that also runs on Fibo 2.0), in 17 menu groups; edits, labelled projects and exact words with real fonts, face repair, upscaling x4, fine upscaling x2 and x4 (Kandinsky ImageSR), outpainting, background removal, image to SVG |
| Songs and sounds | ACE-Step 1.5 and ACE-Music V1 Flash (songs with lyrics, up to 10 minutes; 48 genre styles); Remix (remix, add, extract and complete a part); Stable Audio 3, Magenta RealTime 3, MOSS-SoundEffect v2, MiDashengLM-Gen |
| Voice | 27 voices (Kokoro, Libra, Kitten, Piper, Reverb, Canora) for read-aloud; dictation with Fluid Speech Pro on audio.cpp |
| Documents and web | PDF, DOCX, ODT, PPTX, XLSX, charts, diagrams and exact figures in the Open Terminal sandbox (no internet); SearXNG search and page reading |
| Books | a whole EPUB translated in the background, one at a time |
