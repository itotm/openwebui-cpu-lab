# server2 — architecture

Four Docker containers from one [compose file](config/compose.yaml), all in the folder `~/.local/share/ai` of the
host user: `ai` runs every inference engine and the Python services, `open-webui` the interface, `searxng` the web
search, `strumenti` the Open Terminal sandbox. There is no systemd inside the containers: supervisord keeps the
services of `ai` running.

```text
 browser ── 127.0.0.1:3000 ──┐
                             ▼
 ┌─ network "ai" 10.0.0.0/24 ─────────────────────────────────────────────────────────────┐
 │  open-webui :8080 ───────────────┬──────────────────────────────┐                      │
 │                                  ▼                              ▼                      │
 │  ai 10.0.0.30                                            searxng 10.0.0.40:8080        │
 │   llama-swap :8080 ─┬─ llama-server (ik_llama.cpp, llama.cpp)                          │
 │   (also 127.0.0.1:  ├─ sd-server (leejet build, Unsloth build)                         │
 │    8080 on the host)├─ sa3-server, audiocpp_server                                     │
 │                     └─ background removal service        (ports 10001 and up)          │
 │   ace-server :8085 (songs)                                                             │
 │   voice service :8086 ── audiocpp_server 127.0.0.1:8087                                │
 │   /srv/modelli = ~/.local/share/ai/modelli                                             │
 └────────────────────────────────────────────────────────────────────────────────────────┘
 ┌─ network "strumenti" 10.0.1.0/24, internal (no internet) ─┐
 │  open-webui ──── strumenti :8000 (Open Terminal)           │
 └────────────────────────────────────────────────────────────┘
```

## Ports

| Address | Service | Who calls it |
| --- | --- | --- |
| 127.0.0.1:3000 | Open WebUI | the browser on this machine |
| 127.0.0.1:8080 | llama-swap web interface and API (API key as password) | the user on this machine |
| 10.0.0.30:8080 | llama-swap (API key `LLAMA_API_KEY`) | Open WebUI (chat, task model, embeddings, image connections) and the tools |
| 10.0.0.30:8085 | ace-server | Music tool |
| 10.0.0.30:8086 | voice service | Open WebUI text-to-speech |
| 127.0.0.1:8087 (in `ai`) | audiocpp_server for Kokoro and Kitten | voice service only |
| 127.0.0.1:10001+ (in `ai`) | servers started by llama-swap | llama-swap only |
| strumenti:8000 | Open Terminal (key `TERMINAL_API_KEY`) | Documents tool, Export files action and the Machine of the chat |
| 10.0.0.40:8080 | SearXNG | Web tool (not published on the host) |

The fixed container addresses are set in the compose file; the tools and scripts use them.

## llama-swap

[config/llama-swap/config.yaml](config/llama-swap/config.yaml): 49 entries. Every model is an entry with its own
command line; llama-swap starts the right server on demand. No model is loaded at start; a model is unloaded after
15 minutes without requests (`globalTTL: 900`). With `--watch-config`, saving the file reloads it and stops every
loaded model.

### Capacity router

Every entry declares how many GiB it takes (pool `ram`, limit 44) and its kind (pools `chat`, `immagini`, `suoni`,
`piccoli`, one slot each; embeddings, background removal, the upscaler and Unlimited-SVG have no kind pool). When a
request does not fit, llama-swap unloads the entries that cost least to reload (`evict_cost`): sounds and
Unlimited-SVG (1), then the task model (2), then images (5), the chat model last (10). The task model is in `piccoli`,
so it stays loaded beside the chat model without evicting it; the translator is in `chat`, so picking it unloads the
chat model. The sizes are written in the file, not measured by llama-swap.

llama-swap does not stop a model that is answering an HTTP request; it waits for it to finish. So two chats with the
same model queue (llama-server has one slot), and a chat that does not fit beside an image being drawn waits for the
image. Image and sound servers work with asynchronous jobs polled every second, so the Images, Retouch and Sounds
tools keep a placeholder request open for the whole job (a POST to the same entry whose body is sent one byte every 2
s): the model is not evicted halfway and the status line says "in queue" while another job runs. `sendLoadingState:
true` lets llama-swap write the loading progress into the answer, which the ⏱ Timings filter reads.

### Macros

| Macro | Expands to |
| --- | --- |
| `ik` | ik_llama.cpp `llama-server`, `-t 6 -tb 12 -b 2048 -ub 2048 --jinja` (6 threads generate: generation is limited by memory bandwidth; 12 read the prompt in blocks of 2048 tokens) |
| `lc` | llama.cpp `llama-server`, `-t 12 -tb 12 --jinja` |
| `c16`, `c32`, `c128` | context 16k / 32k / 128k |
| `mtp` | speculative decoding with the MTP head inside the model file (`--spec-type mtp:n_max=2,p_min=0.0 -mtprot iq4_ks`) |
| `mtpg` | the same for Gemma 4 with its separate assistant (`-md`), without `-mtprot` |
| `sd` | leejet `sd-server`, 24 threads, `nice -n 19`, model folder `immagini` |
| `sdu` | Unsloth `sd-server`, 12 threads, `nice -n 19` |
| `sa3`, `acpp` | sa3.cpp and audio.cpp servers, 12 threads, `nice -n 19` |
| `llm`, `img`, `tae`, `upscaler`, `mus` | model folders under `/srv/modelli` |

### Chat entries

| Entry | Engine and options | Context | Declared size | Speed |
| --- | --- | --- | --- | --- |
| 💎 `gemma-4-26b-a4b` (default) | ik_llama.cpp, QAT UD-Q4_K_XL, MTP assistant Q4_0 (`-md`, `n_max=2`), projector F16, temperature 0.7 | 32k | 23 GiB | 39 tokens/s |
| 🐉 `qwen4-35b-a3b` | ik_llama.cpp, IQ4_KS (43 GB with the n-gram table, read from the file with `-dple`), MTP head in the file (`n_max=1`), `-np 1`, temperature 0.7, top-p 0.95, top-k 20 | 32k | 29 GiB | 25 tokens/s |
| 🐲 `qwen4-35b-a3b-gsq` | ik_llama.cpp, GSQ-RCO IQ3_XXS (3.25 bits) with a Q8_0 n-gram table as second file, same options and projector as Qwen4 | 32k | 23 GiB | 31 tokens/s |
| 🦉 `qwen3.6-35b-a3b` | ik_llama.cpp, UD-Q4_K_XL with MTP head (`mtp`), temperature 1.0 | 32k | 27 GiB | 33 tokens/s |
| 🦑 `inkling-2-mini` | ik_llama.cpp, IQ4_NL, projector Q8_0, `--reasoning-budget 1536`, temperature 0.7 | 32k | 26 GiB | 15 tokens/s |
| 🔓 `qwen3.6-35b-a3b-abliterated` | ik_llama.cpp, Huihui abliterated Q4_K with MTP head, temperature 0.7 | 32k | 26 GiB | 38 tokens/s |
| 📄 `qwen3.6-35b-a3b-documenti` | as Qwen3.6, temperature 1.0 | 128k | 35 GiB | 33 tokens/s; prompt read at about 190 tokens/s |
| 🌍 `hy-mt3-30b-a3b` | llama.cpp, Q4_K_M, temperature 0.7, top-p 1.0, top-k 0, min-p 0, repeat penalty 1.0; translations only, 102 languages | 8k | 21 GiB | 20 tokens/s |
| `lfm2.5-8b-a1b-compiti` (hidden) | ik_llama.cpp, UD-Q4_K_XL, `--reasoning-budget 0`, temperature 0.2: the Open WebUI task model | 16k | 7 GiB (`piccoli`) | 54 tokens/s |
| `embeddinggemma-2` (hidden) | llama.cpp `--embedding`, Q8_0 | 8k | 1 GiB | – |
| `svg-unlimited` (hidden) | llama.cpp, Unlimited-SVG Q8_0 with BF16 projector, `-np 1`, temperature 0: image to SVG code, called by the Retouch tool | 32k | 7 GiB | 80–95 tokens/s |

The ik_llama.cpp entries have no `--reasoning-budget` (except Inkling and the task model): they follow the thinking
cap sent with each request by the reasoning selector of Open WebUI.

### Image, sound and utility entries

- One entry per image model (`img-…`), each with the build (leejet or Unsloth) and quantization measured as fastest on
  this machine, plus `-tae` twins that decode with a tiny autoencoder (faster, slightly softer). Each image entry has
  several aliases: the names of the Open WebUI image menu ("icon name - use · time") and one alias per style, so
  changing style does not reload the model.
- `img-mage-flow-edit` (edits only), `img-upscale` (x4 with MoSR/ESRGAN) and `img-seedvr2` (fine upscale x2): two
  `sd-server` with no model at start, driven by the DGL programs that the Retouch tool sends (the x4 models are listed by
  `/sdapi/v1/upscalers`; the status line counts the tiles and the job can be cancelled), `img-sfondo` (background
  removal, [services/background/](services/background/README.md)).
- The WAI-Illustrious (SDXL) entry applies its LoRA at run time (`--lora-apply-mode forward`), so changing style does
  not keep a merged 16-bit copy of the weights for every LoRA combination.
- Sounds: `audio-sa3-music`, `audio-sa3-sfx`, `audio-sa3-medium` (Stable Audio 3, Q4_K_M), `audio-magenta-rt2`,
  `audio-moss-sfx`, `audio-midasheng` (audio.cpp, Q8_0).

Image entries (build and quantization chosen by measuring both builds; Q4_0 only where it saves at least 4 % of the
time; warm time of a 768×768 image through llama-swap):

| Entry | Model | Use | Build, quantization, steps | Warm time | Declared size |
| --- | --- | --- | --- | --- | --- |
| `img-qwen-image-2.1-turbo` | Qwen-Image 2.1 Turbo | default of the menu: high quality, correct text, transparent background | Unsloth, Q8_0, 8 | 1 min | 19 GiB |
| `img-qwen-image-2.1-texfix` | Qwen-Image 2.1 Turbo, texture-fix VAE | as above, with the community VAE that removes the grid from textures | Unsloth, Q8_0, 8 | 1 min | 19 GiB |
| `img-flux2-klein-4b` | FLUX.2 klein 4B | everyday use and the **edit model**; base of the klein 4B styles | Unsloth, Q4_0, 4 | 20 s | 10 GiB |
| `img-flux2-klein-9b` | FLUX.2 klein 9B | high quality (non-commercial licence); base of the klein 9B styles | Unsloth, Q8_0, 4 | 40 s | 20 GiB |
| `img-z-image-turbo` | Z-Image Turbo | realistic photos (`kind=photo`); base of the Z-Image styles | Unsloth, Q8_0, 8 | 50 s | 13 GiB |
| `img-z-image-turbo-nsfw` | Z-Image Turbo NSFW v2 | uncensored, follows the prompt (`kind=explicit`) | Unsloth, Q8_0, 8 | 55 s | 13 GiB |
| `img-mage-flow-turbo` | Mage-Flow Turbo | the fastest; follows the prompt literally, good text | Unsloth, Q8_0, 4 | 10 s | 10 GiB |
| `img-mage-flow-edit` | Mage-Flow Edit Turbo | instruction edits only, not in the menu | leejet, Q8_0, 4 | – | 10 GiB |
| `img-minimax-h3-image` | MiniMax-H3-Image | images and edits with up to 16 references (licence excludes the EU) | leejet, UD-Q4_K_XL, 6 | 30 s | 22 GiB |
| `img-minimax-h3-2passi` | MiniMax-H3-Image, 2-step pDMD | the same in 2 steps with the pDMD LoRA (experimental) | leejet, UD-Q4_K_XL, 2 | 10 s | 25 GiB |
| `img-moss-image` | MOSS-Image SFT + 4-step LoRA | correct text, layouts, many styles (`kind=text`) | Unsloth, Q8_0, 4 | 25 s | 13 GiB |
| `img-ming-image` | Ming-Image 0.2 Design | posters, ads, infographics, interfaces, transparency (`kind=sticker`, `transparent`) | Unsloth, Q8_0, 12 | 1 min 25 s | 20 GiB |
| `img-ideogram-4.6` | Ideogram 4.6 dev + TurboTime LoRA | typography, logos, posters; also edits an image (non-commercial) | leejet, Q4_K_M, 4 | 1 min 5 s | 19 GiB |
| `img-ernie-image-turbo` | ERNIE-Image Turbo | long text, posters, comics | Unsloth, Q8_0, 8 | 1 min 5 s | 14 GiB |
| `img-iris-3b-turbo` | Iris-3B Turbo | always 1024×1024 (3B without VAE) | leejet, Q8_0, 4 | 50 s | 11 GiB |
| `img-anima-turbo-12b` | Anima Turbo 1.2b | flat anime (`kind=anime`); base of the Anima styles | Unsloth, Q8_0, 8 | 20 s | 6 GiB |
| `img-one-obsession-anima` | One obsession Anima v5 | community Anima fine-tune | Unsloth, Q8_0, 8 | 20 s | 6 GiB |
| `img-anima-turbo` | Anima Turbo 1.1 | anime | Unsloth, Q8_0, 10 | 25 s | 8 GiB |
| `img-wai-illustrious` | WAI-Illustrious v17 + DMD2 (SDXL) | anime SDXL, can do NSFW; base of the two SDXL styles | leejet, 16 bit, 8 | 30 s | 12 GiB |
| `img-realvisxl-v5-lightning` | RealVisXL V5 Lightning (SDXL) | fast realistic photos, always 768×768 | leejet, 16 bit, 6 | 25 s | 11 GiB |
| `img-lustify-endgame` | LUSTIFY ENDGAME DMD2 (SDXL) | fast explicit photos, always 768×768 | leejet, 16 bit, 8 | 30 s | 11 GiB |
| `img-realarchvis` | RealArchvis XL v3 Lightning (SDXL) | architecture and interiors (`kind=architecture`, `interior`) | leejet, 16 bit, 8 | 45 s | 12 GiB |

The `-tae` twins (klein 4B and 9B, Z-Image, Z-Image NSFW, Qwen-Image 2.1, LUSTIFY, RealVisXL) take 5–15 s less and are
not in the menu. Styles, each a LoRA on one of the base entries above (warm time with the LoRA):

| Base | Styles |
| --- | --- |
| Anima Turbo 1.2b (family: Anima 1.2b, One obsession Anima) | Pittura a olio, Dipinto fantasy epico, Manga in bianco e nero (25–30 s) |
| FLUX.2 klein 4B | Acquerello, Ritratto in studio (30–35 s) |
| FLUX.2 klein 9B | Illustrazione fantasy, Fumetto belga alla Tintin, Fumetto francese (50 s) |
| Z-Image Turbo (family: Z-Image) | Foto realistica, Film Technicolor, Foto su pellicola 35mm, Scena da film, Fumetto americano vintage, Fumetto alla Manara, Fumetto alla Pratt, Animazione 3D (1 min 5 s – 1 min 10 s) |
| WAI-Illustrious v17 (SDXL) | Cartone animato classico, Pixel art (35 s) |

LoRA, strengths, prompt words and synonyms of each style are in [voci_en.py](openwebui/admin/voci_en.py) (`STILI`,
`SINONIMI_STILI`); the files are listed in [models.md](models.md).

## Services outside llama-swap

Both run in the `ai` container under [supervisord](config/ai-image/supervisord.conf), restarted if they stop:

| Service | Command | Notes |
| --- | --- | --- |
| ace-server (acestep.cpp) | `ace-server --port 8085 --models /srv/modelli/musica/acestep --adapters /srv/modelli/musica/adapters --max-batch 1` | DiT networks in Q4_K_M (sftturbo50 2B in Q8_0), language models 4B Q6_K and 1.7B Q8_0; reads models and LoRA adapters only at start (`docker exec ai supervisorctl -s unix:///tmp/supervisor.sock restart ace-server` after adding one) |
| voice service | [voci_server.py](services/voices/voci_server.py) on `:8086` | 16 Italian voices: Kokoro and Kitten through a child `audiocpp_server` ([audiocpp.json](services/voices/audiocpp.json)), Canora (torch) and Piper (onnx) in process; loaded at first use, unloaded after 15 minutes idle |

## Model files

- One folder, `~/.local/share/ai/modelli` on the host (`/srv/modelli` in the container), with subfolders `llm`,
  `immagini`, `video` (the MiniMax-H3 text encoder), `musica`, `voce`; the list with sha256 is in [models.md](models.md).
- Files are downloaded by [scarica-manifest.py](scripts/scarica-manifest.py), which checks every file against the sha256
  published by Hugging Face or Civitai before giving it its final name.

## Open WebUI

- [config/compose.yaml](config/compose.yaml): Open WebUI with its data in `open-webui/data`, published only on
  127.0.0.1. The environment variables count only at the first start; after that the saved settings count, and the
  scripts in [openwebui/admin/](openwebui/admin/README.md) write them through the API (order in [setup.md](setup.md)).
- [custom.css](config/open-webui/custom.css) and [loader.js](config/open-webui/loader.js) are mounted into the
  container: the colours and shapes of the interface, status lines that wrap instead of being cut, a wider image-model
  menu with large group headings, the time in grey, a ⧉ on entries that are in more than one group and an ⓘ with the
  description of each model and style.
- **Tools are switched on per chat.** No model has fixed tools and the built-in tools are off, because every tool
  costs tokens of description in every message. The *Image* button of the "+" menu is **on by default** in every new
  chat (`defaultFeatureIds`, except on the translator): a global filter then adds the 🎨 Images tool, which offers only
  `generate_image` and `edit_image` and carries the image model chosen in the button's menu. 🪄 **Retouch** (background
  removal, upscaling x4 and fine upscaling x2, image to SVG) has its own toggle just above Image, off by default. The
  other tools are switched on from the Tools submenu: 🎵 Music, 🔊 Sounds, 📄 Documents, 🌐 Web; the Open Terminal sandbox
  from the Machine entry of the "+" menu. Code Interpreter is off (the Machine replaces it). A first message ("ciao")
  is a prompt of 76 tokens with Image off; the description of the Images tool adds about 480 tokens, Retouch about 350
  more.
- **Images and Retouch** are generated from one source file: in each, the functions of the other tool are made private
  (`_name`), which Open WebUI does not offer to the model; both have the same valves.
- **Images**: the image connections are one per group of use (⭐ Recommended, 📷 Photos, 🎨 Art & painting, 🌸 Anime &
  manga, 🗯 Comics, 🧸 Cartoons & 3D, 🔤 Text, posters, logos, 🕹 Pixel art & icons, ✏️ Edits & references, 🔞 Explicit),
  all pointing to llama-swap, so the menu shows a heading per group; the recommended entry of each group comes first
  with ✅. Default model: Qwen-Image 2.1 Turbo; edits use FLUX.2 klein 4B. The 18 styles (LoRA and prompt words) are
  named by genre in Italian ("Fumetto francese", "Acquerello"), each with a list of synonyms (the English name, Italian
  variants, artists and references). The chat model passes the style it reads in the request; the tool matches it
  ignoring case, accents and punctuation: an exact name or synonym, then the longest one contained in the request, then
  a name contained in the request, then the only style with most words in common; otherwise no style. A style applies
  to the chosen model when it is of the same family, otherwise the tool switches to the style's model and says so.
- **Which style wins**: first the one asked for in the message, then the user's choice (a model or style in the Image
  menu, or the 🖌 Style preference), then the one proposed by the chat model. Once the user has chosen, the choice
  changes only with "stile X" / "X style" in the message ("non in stile X" and "senza stile X" do not count), or with
  a style name in the message that the chat model proposes too. Generic words and names that can be the subject
  ("fumetto", "quadro", "Raffaello": `_GENERICI` in the tool) are not enough on their own. `edit_image` has no styles:
  to redo an image in another style its description points to `generate_image`.
- **Image to SVG** (`image_to_svg` of Retouch): the image goes on a grey 2048×2048 canvas (bicubic resize) to Unlimited-SVG
  with the text ` SVG:`; the tool checks the code it gets back (valid XML, repeated attributes removed, no scripts or
  external links), crops it to the proportions of the image and shows it with a download button. Temperature 0 without
  prompt cache, so the same image always gives the same drawing; 0.3 for "another version", 0.6 for photos. Each image is
  converted once per answer: a second call gets `already_done`.
- **One call per request**: the result of `generate_image` and `edit_image` tells the chat model that the request is complete
  and not to call again, because Gemma 4 repeated edits that had already succeeded.
- **Reasoning selector**: on Gemma 4, the two Qwen4 and the Qwen3.6 entries the chat offers Off, Low (768 tokens of
  thinking), Medium (1536), High (4096) and Max (32768); Medium is the default for Gemma 4 and Qwen4, Max for the
  Qwen3.6 entries. Off sends `enable_thinking: false`; the others send `thinking_budget_tokens`, which ik_llama.cpp
  honours only when its command line has no `--reasoning-budget`. Max is 32768 rather than −1 because with −1 Gemma 4
  on ik_llama.cpp thinks until the token limit and never answers.
- **⏱ Timings**: a global filter writes above each answer how long it took from send to the end, split into model
  loading (from the llama-swap loading message), waiting, prompt reading (new and cached tokens, from the llama.cpp
  timings), thinking, tools and answer, with tokens and tokens/s. The model does not see it.
- **Date and time**: the system prompt (about 28 tokens) contains only the date (`{{CURRENT_WEEKDAY}}
  {{CURRENT_DATE}}`), the user's name and the answer language; the time is appended by a filter at the end of the last
  user message, so the beginning of the prompt stays the same and llama-server reuses its prompt cache.
- **Translator**: Hy-MT3 follows only its own request template in the user message, not a system prompt; a filter keeps
  the last message, drops the system prompt and translates into Italian, into English if the text is Italian, or into
  the language written at the start ("in French: …").
- **Task model** (chat titles, search queries): LFM2.5 8B-A1B without thinking. It must be among the models of Open
  WebUI, otherwise the chat model writes the titles and the first answer waits 10–20 s: a card hides it from the
  menus. **Embeddings**: EmbeddingGemma 2 with its query and document prefixes. Both through llama-swap.
- **Open Terminal** (container `strumenti`) has no internet access; it is used by the Documents tool and the Export
  files action (converter in `/opt/documenti`) and offered as the Machine `strumenti`. Its home is
  `~/.local/share/ai/strumenti/home` on the host.
- **Text-to-speech**: OpenAI engine at `http://10.0.0.30:8086/v1`, model `voci`, default voice `kokoro-if_sara`.
  Dictation uses Whisper `small` inside Open WebUI.
