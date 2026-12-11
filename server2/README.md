# server2

AMD Ryzen 9 9900X3D with 64 GB of DDR5, no GPU used. Everything runs in Docker on a desktop that is also used for
other work: one container with the inference engines, Open WebUI, SearXNG and an Open Terminal sandbox.

[← back to the repository](../README.md)

## Documents

| File | Content |
| --- | --- |
| [hardware.md](hardware.md) | CPU, memory, storage and the memory budget of the AI services |
| [software.md](software.md) | every component with its exact version, build options |
| [architecture.md](architecture.md) | how the pieces fit: containers, ports, llama-swap capacity router and macros, services, Open WebUI |
| [setup.md](setup.md) | how to replicate the configuration, step by step |
| [models.md](models.md), [models.tsv](models.tsv) | every model file used: size, origin, sha256, which entries use it; local conversions |
| [tests/](tests/README.md) | test results with charts: memory bandwidth, chat quality and speed, threads, Gemma 4 and Qwen4 options, engine versions, reasoning selector, long documents, images, timings |

## Configuration and code

| Path | Content |
| --- | --- |
| [config/compose.yaml](config/compose.yaml) | the four containers: `ai` (llama-swap, ace-server, voice service), Open WebUI, SearXNG, Open Terminal (`strumenti`) |
| [config/ai-image/](config/ai-image/README.md) | [Dockerfile](config/ai-image/Dockerfile) of the `ai` image (every engine built for this CPU), [supervisord.conf](config/ai-image/supervisord.conf) and the two [engine patches](config/ai-image/patch/README.md) |
| [config/llama-swap/config.yaml](config/llama-swap/config.yaml) | the llama-swap configuration (49 entries: chat, vision, embeddings, translation, images, upscaling, background removal, image to SVG, sounds) |
| [config/tempi.json](config/tempi.json) | speeds and image times measured on this server, written into the menu names and descriptions by [voci_en.py](openwebui/admin/voci_en.py) |
| [config/open-webui/](config/open-webui/README.md) | [custom.css](config/open-webui/custom.css) (look of the interface) and [loader.js](config/open-webui/loader.js) (image-model menu) |
| [config/open-terminal/](config/open-terminal/README.md) | [Open Terminal image](config/open-terminal/Dockerfile) with the [document converter](config/open-terminal/documenti/README.md) |
| [config/searxng/](config/searxng/README.md) | [settings.yml](config/searxng/settings.yml) and [limiter.toml](config/searxng/limiter.toml) |
| [openwebui/tools/](openwebui/tools/README.md) | Open WebUI tools: Images, Retouch, Music, Sounds, Documents, Web |
| [openwebui/functions/](openwebui/functions/README.md) | the ⏱ Timings filter (time of each answer, split into loading, prompt reading, thinking, tools and answer) |
| [openwebui/admin/](openwebui/admin/README.md) | scripts that configure Open WebUI through its API ([sito.py](openwebui/admin/sito.py) holds the values of the installation) |
| [services/](services/README.md) | [voice service](services/voices/README.md) (text-to-speech, OpenAI API) and [background removal](services/background/README.md) (BiRefNet), run inside the `ai` container |
| [scripts/](scripts/README.md) | model download from the [manifest](scripts/manifest-modelli.tsv) with sha256 checks (also with parallel connections), local Q8_0 conversions, LoRA metadata fix |

## In short

| | |
| --- | --- |
| Chat | 💎 Gemma 4 26B-A4B (default), 🐉 Qwen4 35B-A3B, 🐲 Qwen4 35B-A3B GSQ (3 bits, lighter and faster), 🦉 Qwen3.6 35B-A3B, 🦑 Inkling 2 Mini, 🔓 Qwen3.6 uncensored, 📄 Qwen3.6 documents 128k, 🌍 Hy-MT3 30B-A3B translator; all on ik_llama.cpp except the translator (llama.cpp); every entry except the translator reads images |
| Hidden models | LFM2.5 8B-A1B (task model: titles, search queries), EmbeddingGemma 2 (embeddings), Unlimited-SVG (image to SVG) |
| Images | 22 image entries plus 7 fast-decode (TAE) variants: FLUX.2 klein 4B and 9B, Z-Image, Qwen-Image 2.1, MiniMax-H3, Anima, SDXL models, MOSS-Image, Ming-Image, Ideogram 4.6, ERNIE-Image, Iris, Mage-Flow; 18 styles named by genre in Italian, with synonyms; edits, upscaling x4, fine upscaling x2 (SeedVR2), background removal, image to SVG |
| Songs and sounds | ACE-Step 1.5 (songs with lyrics; remix, add, extract and complete a part; 40 LoRA styles); Stable Audio 3, Magenta RealTime 2, MOSS-SoundEffect v2, MiDashengLM-Gen |
| Voice | 16 Italian voices (Kokoro, Kitten, Canora, Piper) for read-aloud; dictation with Whisper inside Open WebUI |
| Documents and web | PDF, DOCX, ODT, PPTX, XLSX, charts and diagrams in the Open Terminal sandbox (no internet); SearXNG search and page reading |
