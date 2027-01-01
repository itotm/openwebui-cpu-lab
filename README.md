# openwebui-cpu-lab

An experiment: how far can local AI models go **without a GPU**? Two desktop-class machines run chat, vision, image
generation and editing, video, songs, sound effects, text-to-speech, document generation and web search entirely on
the CPU, behind [Open WebUI](https://github.com/open-webui/open-webui).

The goal is twofold:

- **understand how the models behave on a CPU**: what limits speed (memory bandwidth, prompt reading, quantization,
  threads), which engines and builds make the difference, how quality and speed trade off;
- **get the most out of the hardware**, pushing it to its limit: every engine is built for the exact CPU, every model
  and option is measured, and the configuration keeps the machine busy with what it does best.

This repository describes the configuration reached, with everything needed to replicate it: hardware, software
versions, configuration files, models with their origin and sha256, setup steps and test results with charts.

## Contents

| | server1 | server2 |
| --- | --- | --- |
| Overview | [server1/README.md](server1/README.md) | [server2/README.md](server2/README.md) |
| Hardware | [hardware.md](server1/hardware.md) | [hardware.md](server2/hardware.md) |
| Software and versions | [software.md](server1/software.md) | [software.md](server2/software.md) |
| Architecture | [architecture.md](server1/architecture.md) | [architecture.md](server2/architecture.md) |
| How to replicate | [setup.md](server1/setup.md) | [setup.md](server2/setup.md) |
| Models | [models.md](server1/models.md), [models.tsv](server1/models.tsv) | [models.md](server2/models.md), [models.tsv](server2/models.tsv) |
| Configuration files | [config/](server1/config/README.md) | [config/](server2/config/README.md) |
| Open WebUI tools, functions, admin scripts, image catalogue, services | [shared/](shared/README.md): one copy for both, with one configuration file per server: [server1.json](shared/macchine/server1.json) | [server2.json](shared/macchine/server2.json) |
| What only one server has | [openwebui/admin/](server1/openwebui/admin/README.md) | [openwebui/admin/](server2/openwebui/admin/README.md) |
| Services | [services/](server1/services/README.md) | [services/](server2/services/README.md) |
| Scripts | [scripts/](server1/scripts/README.md) (local conversions) | [scripts/](server2/scripts/README.md) (model download, local conversions) |
| Chat entries | [config.yaml](server1/config/llama-swap/config.yaml) | [config.yaml](server2/config/llama-swap/config.yaml) |
| Tests | [tests/](server1/tests/README.md) | [tests/](server2/tests/README.md) |
| From the first tests to today | [progress.md](server1/progress.md) | – |

The two servers side by side (speed, options, settings that differ): [comparison.md](comparison.md).

Repository tools: [tools/](tools/README.md) (leak check to run before committing).

## The two servers

| | server1 | server2 |
| --- | --- | --- |
| CPU | Intel Core i9-10900 (Comet Lake, 10 cores / 20 threads, AVX2, no AVX-512) | AMD Ryzen 9 9900X3D (Zen 5, 12 cores / 24 threads, AVX-512) |
| RAM | 128 GB DDR4 at 3333 MT/s (4 × 32 GB, dual channel) | 64 GB DDR5-6000 (2 × 32 GB, dual channel) |
| GPU | none | none used |
| Model storage | 2 TB NVMe (PCIe 3.0) | 2 TB NVMe (PCIe 5.0) |
| OS | Debian 13 | Debian 13 |
| Runs in | systemd units on the host, Open WebUI stack in containers | Docker containers only |

## Common stack

```text
browser ─ Open WebUI ─┬─ llama-swap ─┬─ ik_llama.cpp / llama.cpp / Janas       chat, vision, embeddings, translation, image to SVG
                      │              ├─ stable-diffusion.cpp (leejet, Unsloth)  images, edits, upscaling
                      │              ├─ sa3.cpp, audio.cpp                      sound effects, music, audio scenes
                      │              └─ small Python services                   background removal
                      ├─ acestep.cpp (ace-server)                               songs with lyrics
                      ├─ voice service (Kokoro, Kitten, Reverb, Libra, …)       read-aloud voices
                      ├─ dictation service (audio.cpp)                          speech to text
                      ├─ Open Terminal (sandbox)                                documents, charts, diagrams, shell
                      └─ SearXNG                                                web search
```

server1 adds video (stable-diffusion.cpp), faces (PhotoMaker) and stem separation.

## Conventions

- **Names.** The machines are called `server1` and `server2`. In the server1 files `ai-host` is the address of the
  machine that runs llama-swap and the services; server2 uses fixed container addresses on Docker networks
  (`10.0.0.0/24`, `10.0.1.0/24`).
- **Secrets.** No keys, tokens or passwords are stored here. Configuration files reference them through environment
  variables (`LLAMA_API_KEY`, `TERMINAL_API_KEY`, and on server2 `WEBUI_SECRET_KEY`, `SEARXNG_SECRET`) kept in
  `.env` files that are not part of the repository.
- **One code.** The scripts in [shared/](shared/README.md) are the same on every machine: paths, addresses, threads and missing tools are
  values of a configuration file, never a test on the machine in the code.
- **Placeholders.** `<TIMEZONE>` and `<COUNTRY>` stand for local values in prompts and compose files.
- **Language.** Documentation is in English. The two servers run in Italian, and the same code builds an English version: one value
  (`"LINGUA": "en"`) changes menus, messages, style names, voices, in-app guides and the words recognised in a request
  ([how](shared/README.md#language)). Code comments and internal names stay in
  Italian, and so do, for now, the error messages of two separate services (the document converter and the face service), which the chat model reports
  in the language of the user.

## License

| Part | License |
| --- | --- |
| Code: scripts, Open WebUI tools and functions, services, configuration files, everything not listed below | [GNU General Public License v3.0](LICENSE) |
| Documentation: all Markdown files (`*.md`) and the model tables (`models.tsv`) | [Creative Commons Attribution-NonCommercial-ShareAlike 4.0 International](LICENSE-docs) |
| Third-party code: the llama.cpp patch in [server2/config/ai-image/patch](server2/config/ai-image/patch/README.md) | MIT, as llama.cpp |

Both licenses ask that changed versions be shared under the same license. The models, engines and images listed here
keep their own licenses.

## About this repository

The setups, the tests and this documentation were developed with the help of an LLM (Anthropic Claude, via Claude Code),
under the direction and review of the repository owner. Several quality comparisons in the tests were graded blind by
the LLM, as stated in the [tests](server1/tests/README.md).
