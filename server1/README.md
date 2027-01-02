# server1

Intel Core i9-10900 with 128 GB of DDR4, no GPU.

[← back to the repository](../README.md)

## Documents

| File | Content |
| --- | --- |
| [hardware.md](hardware.md) | CPU, memory, storage and the memory budget of the AI services |
| [software.md](software.md) | every component with its exact version, build options |
| [architecture.md](architecture.md) | how the pieces fit: ports, llama-swap groups and macros, services, Open WebUI |
| [lettering.md](lettering.md) | the Lettering tool, images with exact words: use cases, workflow with diagrams, styles, valves |
| [setup.md](setup.md) | how to replicate the configuration, step by step |
| [models.md](models.md), [models.tsv](models.tsv) | every model file used: size, origin, sha256, which entries use it; local conversions |
| [tests/](tests/README.md) | test results with charts: chat quality and speed, engines and their versions, threads, memory bandwidth, images, video, songs, sounds, voices |
| [progress.md](progress.md) | from the first tests to today, with charts: how much faster chat, images, songs and video became, and why |

## Configuration and code

| Path | Content |
| --- | --- |
| [config/llama-swap/config.yaml](config/llama-swap/config.yaml) | the llama-swap configuration (61 entries: chat, vision, embeddings, translation, small helpers, images, upscaling, video, faces, sounds, utilities) |
| [config/systemd/](config/systemd/README.md) | units: [llama-swap](config/systemd/llama-swap.service), [queue](config/systemd/coda-ai.service), [ace-server](config/systemd/ace-server.service), [voice service](config/systemd/voci.service), [transcription service](config/systemd/trascrizione.service), [status service](config/systemd/stato-ai.service) |
| [config/open-webui/](config/open-webui/README.md) | [compose.yaml](config/open-webui/compose.yaml) (Open WebUI, Open Terminal, SearXNG), [custom.css](../shared/comune/catalogo/custom.css), [loader.js](../shared/comune/catalogo/loader_modello.js), [Open Terminal image](config/open-webui/open-terminal/Dockerfile) with the [document converter](config/open-webui/open-terminal/documenti/README.md), [SearXNG settings](config/open-webui/searxng/settings.yml) |
| [shared/](../shared/README.md) | Open WebUI tools (Images, Retouch, Lettering, Music, Remix, Sounds, Video, Faces, Documents, Web), filters (⏱ Timings, Translator, 🧰 Auto tools), admin scripts, image catalogue (554 styles) and services, one copy for both servers; the values of this one are in [server1.json](../shared/macchine/server1.json) |
| [openwebui/admin/](openwebui/admin/README.md) | what only this server has: the in-app guide, the thumbnails and measured times of the image menu |
| [openwebui/admin/catalogo/](openwebui/admin/catalogo/README.md) | the image catalogue: 27 models, 554 styles, 17 menu groups, times, hover texts, and the one source of the three image tools |
| [scripts/](scripts/README.md) | [router_f32.py](scripts/router_f32.py), which makes some GGUF files acceptable to the Janas converter; [bf16_q8.py](scripts/bf16_q8.py), BF16 tensors of a GGUF rewritten as Q8_0; [converti_dora.py](scripts/converti_dora.py), DoRA music adapters rewritten as LoKr for ace-server; [converti_dreamvae.py](scripts/converti_dreamvae.py), the DreamVAE decoder in BF16, and [acestep-dreamvae-threads.patch](scripts/acestep-dreamvae-threads.patch), the change of acestep.cpp that reads it; [estrai_visione.py](scripts/estrai_visione.py), the image encoder of Gemma 4 for Janas |
| [services/](services/README.md) | [queue](services/queue/README.md) in front of llama-swap (one heavy job at a time), [voice service](services/voices/README.md) (text-to-speech, OpenAI API), [transcription service](services/transcription/README.md) (dictation, OpenAI API), [face service](services/faces/README.md) (PhotoMaker), [utility services](services/utilities/README.md) (background removal, track separation), [status service](services/status/README.md) (memory, CPU and loaded models for the status bar of Open WebUI) |

## Still to add

| Part | State |
| --- | --- |
| Model origins | missing for some files (marked `?` in [models.md](models.md)) |
