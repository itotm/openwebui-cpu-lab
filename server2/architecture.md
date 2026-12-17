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
 │   dictation service :8088 ── audiocpp_server 127.0.0.1:8089                            │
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
| 10.0.0.30:8080 | llama-swap (API key `LLAMA_API_KEY`) | Open WebUI (chat, task model, embeddings, image connections) and the tools (also Gemma 4 for the Lettering checks) |
| 10.0.0.30:8085 | ace-server | Music tool |
| 10.0.0.30:8086 | voice service | Open WebUI text-to-speech |
| 127.0.0.1:8087 (in `ai`) | audiocpp_server for the Kokoro, Kitten, Reverb and Libra voices | voice service only |
| 10.0.0.30:8088 | dictation service (OpenAI speech-to-text API) | Open WebUI speech-to-text |
| 127.0.0.1:8089 (in `ai`) | audiocpp_server for Fluid Speech Pro | dictation service only |
| 127.0.0.1:10001+ (in `ai`) | servers started by llama-swap | llama-swap only |
| strumenti:8000 | Open Terminal (key `TERMINAL_API_KEY`) | Documents tool, Export files action and the Machine of the chat |
| 10.0.0.40:8080 | SearXNG | Web tool (not published on the host) |

The fixed container addresses are set in the compose file; the tools and scripts use them.

## llama-swap

[config/llama-swap/config.yaml](config/llama-swap/config.yaml): 52 entries. Every model is an entry with its own
command line; llama-swap starts the right server on demand. No model is loaded at start; a model is unloaded after
15 minutes without requests (`globalTTL: 900`). With `--watch-config`, saving the file reloads it and stops every
loaded model.

### Capacity router

Every entry declares how many GiB it takes (pool `ram`, limit 44) and its kind (pools `chat`, `immagini`, `suoni`,
`piccoli`, one slot each; embeddings, background removal, the upscaler and Unlimited-SVG have no kind pool). When a
request does not fit, llama-swap unloads the entries that cost least to reload (`evict_cost`): sounds, embeddings,
background removal, the upscaler and Unlimited-SVG (1), then the task model (2), face repair (3), images (5), the chat
model last (10). The task model is in `piccoli`,
so it stays loaded beside the chat model without evicting it; the translator is in `chat`, so picking it unloads the
chat model. The sizes are written in the file, not measured by llama-swap.

llama-swap does not stop a model that is answering an HTTP request; it waits for it to finish. So two chats with the
same model queue (llama-server has one slot), and a chat that does not fit beside an image being drawn waits for the
image. Image and sound servers work with asynchronous jobs polled every second, so the Images, Retouch and Sounds
tools keep a placeholder request open for the whole job (a POST to the same entry whose body is sent one byte every 2
s): the model is not evicted halfway and the status line says "in queue" while another job runs. Every entry has
`disableKeepAlives: true`, so a closed connection is not reused for the next request. `sendLoadingState:
true` lets llama-swap write the loading progress into the answer, which the ⏱ Timings filter reads.

### Macros

| Macro | Expands to |
| --- | --- |
| `ik` | ik_llama.cpp `llama-server`, `-t 6 -tb 12 -b 2048 -ub 2048 --jinja -ctk q8_0 -ctv q8_0` (6 threads generate: generation is limited by memory bandwidth; 12 read the prompt in blocks of 2048 tokens; KV cache in 8 bits) |
| `lc` | llama.cpp `llama-server`, `-t 12 -tb 12 --jinja -ctk q8_0 -ctv q8_0`, started without the `LLAMA_API_KEY` variable (llama-server would read it as its own key) |
| `janas` | Janas `janas-server` (context, KV cache, sampling and reasoning cap are given per entry) |
| `c16`, `c32`, `c128` | context 16k / 32k / 128k |
| `mtp` | speculative decoding with the MTP head inside the model file (`--spec-type mtp:n_max=2,p_min=0.0 -mtprot iq4_ks`) |
| `mtpg` | the same for Gemma 4 and MedGemma 2 with the separate Gemma 4 assistant (`-md`), without `-mtprot`, its KV cache in 8 bits too (`-ctkd q8_0 -ctvd q8_0`) |
| `sd` | leejet `sd-server`, 24 threads, `nice -n 19`, model folder `immagini` |
| `sdu` | Unsloth `sd-server`, 12 threads, `nice -n 19` |
| `sa3`, `acpp` | sa3.cpp and audio.cpp servers, 12 threads, `nice -n 19` |
| `llm`, `img`, `upscaler`, `mus` | model folders under `/srv/modelli` |

### Chat entries

| Entry | Engine and options | Context | Declared size | Speed |
| --- | --- | --- | --- | --- |
| 💎 `gemma-4-26b-a4b` (default) | ik_llama.cpp, QAT UD-Q4_K_XL, MTP assistant Q4_0 (`-md`, `n_max=2`), projector F16, temperature 0.7 | 32k | 23 GiB | 39 tokens/s |
| 🐉 `qwen4-35b-a3b` | Janas, Swift Qwen4 GSQ-RCO IQ3_XXS (two-part GGUF), `--kv 16`, `--langfix` (removes words in the wrong language), `--reasoning-budget 2048`, temperature 0.7; text only | 32k | 18 GiB | 32 tokens/s |
| 🐲 `qwen3.6-35b-a3b-janas` | Janas, Q4_K_M converted to Janas' `.jns` format, `--kv 16`, `--langfix` (a probe retrained for Qwen3.6), `--reasoning-budget 2048`, temperature 0.7, min-p 0.05; text only | 32k | 21 GiB | 41 tokens/s |
| 🩺 `medgemma-2-26b-a4b` | ik_llama.cpp, UD-Q4_K_XL with the Gemma 4 MTP assistant (`-md`), projector F16, temperature 1.0, top-p 0.95, top-k 64 (model card) | 32k | 24 GiB | 29 tokens/s |
| 🔓 `qwen3.6-35b-a3b-abliterated` | ik_llama.cpp, Huihui abliterated Q4_K with MTP head, temperature 0.7 | 32k | 26 GiB | 38 tokens/s |
| 📄 `qwen3.6-35b-a3b-documenti` | ik_llama.cpp, UD-Q4_K_XL with MTP head (`mtp`), projector F16, temperature 0.7 | 128k | 35 GiB | 33 tokens/s; prompt read at about 190 tokens/s |
| 💻 `inkling-2-mini` | ik_llama.cpp, IQ4_NL, projector Q8_0, `--reasoning-budget 1536`, temperature 0.7 | 32k | 26 GiB | 14 tokens/s |
| 🌍 `hy-mt3-30b-a3b` | llama.cpp, Q4_K_M, temperature 0.7, top-p 1.0, top-k 0, min-p 0, repeat penalty 1.0; translations only, 102 languages | 8k | 21 GiB | 21 tokens/s |
| `gemma-4-e2b-compiti` (hidden) | llama.cpp, Gemma 4 E2B Q8_0, thinking off (`enable_thinking: false` in the chat template), temperature 0.2: the Open WebUI task model | 16k | 7 GiB (`piccoli`) | about 2 s per task |
| `embeddinggemma-2` (hidden) | llama.cpp `--embedding`, Q8_0 | 8k | 1 GiB | – |
| `svg-unlimited` (hidden) | llama.cpp, Unlimited-SVG Q8_0 with BF16 projector, `-np 1`, temperature 0, unloaded after 10 minutes idle: image to SVG code, called by the Retouch tool | 32k | 7 GiB | 80–95 tokens/s |

The ik_llama.cpp chat entries have no `--reasoning-budget` (except Inkling): they follow the thinking cap sent with
each request by the reasoning selector of Open WebUI. Janas has a cap of 2048 in the command and also honours the cap
of each request. The Janas entries keep the KV cache in 16 bits: with 8 bits both were slower (Qwen4 35.1 against
40.8 tokens/s, Qwen3.6 36.7 against 40.9).

### Image, sound and utility entries

- One entry per image model (`img-…`), each with the build (leejet or Unsloth) and quantization measured as fastest on
  this machine. Each image entry has several aliases: the names of the Open WebUI image menu ("icon name - use ·
  time") and one alias per style, so changing style does not reload the model.
- Utility entries driven by the Retouch tool: `img-mage-flow-edit` (edits only), `img-upscale` (x4 with MoSR/ESRGAN),
  `img-seedvr2` (fine upscale x2) and `img-ritocco` (fix faces and hands: YOLOv8 face and hand detectors, then an SDXL
  inpaint of each area with RealVisXL V5 Lightning); the last three are `sd-server` with no model at start, driven by
  the DGL programs the tool sends (the x4 models are listed by `/sdapi/v1/upscalers`; the status line counts the tiles
  and the job can be cancelled). `img-sfondo` is background removal ([services/background/](services/background/README.md)).
- The SDXL and SD 1.5 entries with styles apply their LoRA at run time (`--lora-apply-mode forward`), so changing
  style does not keep a merged 16-bit copy of the weights for every LoRA combination. BEYOND REALITY is a bf16 file
  quantized to Q8_0 at load (`--type q8_0`).
- Songs and sounds: `audio-ace-music` (ACE-Music V1 Flash), `audio-sa3-music`, `audio-sa3-sfx`, `audio-sa3-medium`
  (Stable Audio 3, Q4_K_M), `audio-magenta-rt3`, `audio-moss-sfx`, `audio-midasheng` (audio.cpp, Q8_0).

Image entries (build and quantization chosen by measuring both builds; Q4_0 only where it saves at least 4 % of the
time; warm time of a 768×768 image through llama-swap):

| Entry | Model | Use | Build, quantization, steps | Warm time | Declared size |
| --- | --- | --- | --- | --- | --- |
| `img-anima-turbo-12b` | Anima Turbo 1.2b | anime, flat, base of the styles | Unsloth, Q8_0, 8 | 20s | 6 GiB |
| `img-one-obsession-anima` | One obsession Anima v5 | anime fine-tune | Unsloth, Q8_0, 8 | 20s | 6 GiB |
| `img-wai-illustrious` | WAI-Illustrious v17 + DMD2 (SDXL) | anime, popular | leejet, 16 bit, 8 | 30s | 12 GiB |
| `img-raehoshi` | Raehoshi illust XL 1.2 + DMD2 (SDXL) | anime, Illustrious, softer colors | leejet, 16 bit, 8 | 30s | 12 GiB |
| `img-one-obsession` | One Obsession v2.2 + DMD2 (SDXL) | anime, retro | leejet, 16 bit, 8 | not measured | 12 GiB |
| `img-nova-comic` | Nova Comic XL v2 + DMD2 (SDXL) | western comics | leejet, 16 bit, 8 | not measured | 12 GiB |
| `img-beyond-reality` | BEYOND REALITY 3.0 (Z-Image Turbo) | very real photos | Unsloth, Q8_0 at load (bf16 file), 10 | not measured | 13 GiB |
| `img-flux3-klein` | FLUX.3 Image Klein | FLUX, text, edits | Unsloth, Q8_0, 8 | 35s | 15 GiB |
| `img-sdxl-base` | SDXL 1.0 base + DMD2 | classic, painting styles | leejet, 16 bit, 8 | 25s | 14 GiB |
| `img-dreamshaper-xl` | DreamShaper XL Lightning (SDXL) | artistic, quick | leejet, 16 bit, 5 | 25s | 12 GiB |
| `img-sd15` | Stable Diffusion 1.5 + LCM | old classic, 2 passes | leejet, 16 bit, 6 | 30s | 11 GiB |
| `img-realarchvis` | RealArchvis XL v3 Lightning (SDXL) | architecture, interiors | leejet, 16 bit, 8 | 45s | 12 GiB |
| `img-moss-image` | MOSS-Image SFT + 4-step LoRA | text, layouts, styles | Unsloth, Q8_0, 4 | 25s | 13 GiB |
| `img-ming-image` | Ming-Image 0.2 Design | posters, graphic design | Unsloth, Q8_0, 12 | 1m25 | 20 GiB |
| `img-ideogram-4.6` | Ideogram 4.6 dev + TurboTime | typography, logos | leejet, Q4_K_M, 4 | 1m05 | 19 GiB |
| `img-minimax-h3-2passi` | MiniMax-H3-Image · 2-step pDMD | references, quick | leejet, UD-Q4_K_XL, 2 | 10s | 25 GiB |
| `img-qwen-image-2.1-texfix` | Qwen-Image 2.1 Turbo · texture-fix VAE | cleaner textures | Unsloth, Q8_0, 8 | 1m | 19 GiB |
| `img-flux2-klein-4b` | FLUX.2 klein 4B | everyday, edits | Unsloth, Q4_0, 4 | 20s | 10 GiB |
| `img-z-image-turbo` | Z-Image Turbo | best photos | Unsloth, Q8_0, 8 | 50s | 13 GiB |
| `img-z-image-turbo-nsfw` | Z-Image Turbo NSFW v2 | explicit, follows the prompt | Unsloth, Q8_0, 8 | 55s | 13 GiB |
| `img-flux2-klein-9b` | FLUX.2 klein 9B | high quality | Unsloth, Q8_0, 4 | 40s | 20 GiB |
| `img-mage-flow-turbo` | Mage-Flow Turbo | lettering, follows the prompt | Unsloth, Q8_0, 4 | 10s | 10 GiB |
| `img-qwen-image-2.1-turbo` | Qwen-Image 2.1 Turbo | top quality, text | Unsloth, Q8_0, 8 | 1m | 19 GiB |
| `img-lustify-endgame` | LUSTIFY ENDGAME DMD2 (SDXL) | explicit photos, quick | leejet, 16 bit, 8 | 30s | 11 GiB |
| `img-realvisxl-v5-lightning` | RealVisXL V5 Lightning (SDXL) | quick photos | leejet, 16 bit, 6 | 25s | 11 GiB |
| `img-minimax-h3-image` | MiniMax-H3-Image | up to 16 references | leejet, UD-Q4_K_XL, 6 | 30s | 22 GiB |
| `img-mage-flow-edit` | Mage-Flow Edit Turbo | edits | leejet, Q8_0, 4 | not measured | 10 GiB |
| `img-anima-turbo` | Anima Turbo 1.2 | anime, the best | Unsloth, Q8_0, 8 | 20s | 8 GiB |
| `img-ernie-image-turbo` | ERNIE-Image Turbo | long text, posters | Unsloth, Q8_0, 8 | 1m05 | 14 GiB |
| `img-iris-3b-turbo` | Iris-3B Turbo | always 1024 px | leejet, 16 bit, 4 | 50s | 11 GiB |

### Styles

319 styles, named in Italian ("Fumetto francese", "Acquerello"), each with a list of synonyms (the English name, Italian
variants, artists and references):

| Base | Styles | How |
| --- | --- | --- |
| FLUX.3 klein | 287 | 279 as a long English description of the style (60–100 words: medium, technique, palette, light, composition) added to the prompt; 8 with a LoRA |
| SDXL 1.0 base | 9 | LoRA |
| FLUX.2 klein 4B / 9B | 5 / 5 | LoRA |
| Stable Diffusion 1.5 | 4 | LoRA |
| Z-Image Turbo, Anima 1.2b, MOSS-Image | 2 each | LoRA |
| RealVisXL, WAI-Illustrious, One Obsession | 1 each | LoRA |

LoRA, strengths, prompt words and synonyms are in [voci_en.py](openwebui/admin/voci_en.py) (`STILI`,
`SINONIMI_STILI`), with the larger catalogues in [stili_epoche.py](openwebui/admin/stili_epoche.py) (styles by period),
[stili_aggiunti.py](openwebui/admin/stili_aggiunti.py) and [stili_flux3.py](openwebui/admin/stili_flux3.py) (the FLUX.3
descriptions and submenus); the files are listed in [models.md](models.md).

## Services outside llama-swap

They run in the `ai` container under [supervisord](config/ai-image/supervisord.conf), restarted if they stop:

| Service | Command | Notes |
| --- | --- | --- |
| ace-server (acestep.cpp) | `ace-server --port 8085 --models /srv/modelli/musica/acestep --adapters /srv/modelli/musica/adapters --max-batch 1` | DiT networks in Q4_K_M (sftturbo50 2B in Q8_0), language models 4B Q6_K and 1.7B Q8_0; reads models and LoRA adapters only at start (`docker exec ai supervisorctl -s unix:///tmp/supervisor.sock restart ace-server` after adding one) |
| voice service | [voci_server.py](services/voices/voci_server.py) on `:8086` | 27 voices: Kokoro (8), Libra (8), Kitten (4) and Reverb (3) through a child `audiocpp_server` ([audiocpp.json](services/voices/audiocpp.json)), Canora (1, torch) and Piper (3, onnx) in process; loaded at first use, unloaded after 15 minutes idle |
| dictation service | `trascrizione_server.py` on `:8088` (source not in this repository) | ffmpeg turns the browser recording into 16 kHz WAV; a child `audiocpp_server` (127.0.0.1:8089) transcribes it with Fluid Speech Pro clean |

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
  container, with the thumbnails folder `esempi/mini` as `/static/esempi` (the thumbnails are not in this repository).
  loader.js is generated by [genera_loader.py](openwebui/admin/genera_loader.py) from
  [loader_modello.js](config/open-webui/loader_modello.js): a wider image-model menu with large group headings that
  open and close (accordion), the time in grey, a ⧉ on entries that are in more than one group, a hover box with the
  description, an example and a thumbnail of each model and style, and a voice drop-down in *Settings → Audio*.
- **Tools are switched on per chat.** No model has fixed tools and the built-in tools are off, because every tool
  costs tokens of description in every message. The *Image* button of the "+" menu is **on by default** in every new
  chat (`defaultFeatureIds`, except on the translator): a global filter then adds the 🎨 Images tool, which offers only
  `generate_image` and `edit_image` and carries the image model chosen in the button's menu. 🪄 **Retouch**
  (background removal, upscaling x4 and fine upscaling x2, fix faces, image to SVG), 🔤 **Lettering**, 📄 **Documents**
  and 🌐 **Web** have their own toggles at the first level of the "+" menu, off by default. 🎵 Music, 🎛️ Remix and
  🔊 Sounds are switched on from the Tools submenu; the Open Terminal sandbox from the Machine entry of the "+" menu.
  Code Interpreter is off (the Machine replaces it). The Images tool adds about 440 tokens of description; with
  Lettering on, the tools take about 860.
- **Images, Retouch and Lettering** are generated from one source file: in each, the functions of the other two are
  made private (`_name`), which Open WebUI does not offer to the model; all three have the same valves.
- **Images**: the image connections are one per group of the menu, all pointing to llama-swap, so the menu shows a
  heading per group: ⭐ Consigliati, 🧱 Modelli di base, 📷 Foto, 🎨 Arte e pittura, 🏺 Antichità e Medioevo, 🖼 Dal
  Rinascimento al Romanticismo, 🌻 Arte moderna, 🌏 Asia e arte del mondo, 🧪 Stili insoliti, 🌸 Anime e manga,
  🗯 Fumetti, 🧸 Cartoni e 3D, 🔤 Scritte, poster, loghi, 🕹 Pixel art e icone, ✏️ Modifiche e riferimenti, 🔓 Sbloccati,
  plus 12 "🎨 Stili FLUX.3 › …" submenus with every FLUX.3 style by subject: 28 connections and about 680 menu entries
  (a style can be in more than one group). The recommended entry of each group comes first with ✅. Default model:
  FLUX.2 klein 9B; edits use FLUX.2 klein 4B. The chat model passes the style it reads in the request; the tool
  matches it ignoring case, accents and punctuation: an exact name or synonym, then the longest one contained in the
  request, then a name contained in the request, then the only style with most words in common; otherwise no style. A
  style applies to the chosen model when it is of the same family, otherwise the tool switches to the style's model and
  says so. A prompt that is not in English is refused, so the chat model writes it again in English.
- **Which style wins**: first the one asked for in the message, then the user's choice (a model or style in the Image
  menu, or the 🖌 Style preference), then the one proposed by the chat model. Once the user has chosen, the choice
  changes only with "stile X" / "X style" in the message ("non in stile X" and "senza stile X" do not count), or with
  a style name in the message that the chat model proposes too. Generic words and names that can be the subject
  ("fumetto", "quadro", "Raffaello": `_GENERICI` in the tool) are not enough on their own. When neither the message
  nor the menu names a model or style, or the message fits more than one model, the tool asks with a multiple choice
  (with an example and thumbnail on each option). `edit_image` has no styles: to redo an
  image in another style its description points to `generate_image`.
- **Lettering** (🔤 toggle): when it is on, a line of the system prompt ("Lettering is on: …") tells the chat model to
  put every text the image needs in quotes in the prompt, in the user's language. Every image of `generate_image` and
  `edit_image` is then read with RapidOCR (already in the Open WebUI image); the lines are grouped into blocks (at
  most 40); Gemma 4 26B (no thinking, temperature 0.8) sees the image with numbered boxes and writes the text of each
  block; the old letters are erased (OpenCV Telea inpaint) and the new ones are typeset with a real font of the same
  height, colour and alignment. `image_with_text` puts one exact title or caption on a new or existing image: the
  scene from the chosen image model, the words added by a lettering model as an edit (Ideogram 4.6, then FLUX.3 klein),
  only the changed pixels kept, Gemma 4 reads the result back, and after two failed attempts (or for a text longer
  than 80 characters) the words are typeset with a font. Valves: `modelli_scritte`, `modello_verifica`,
  `tentativi_scritta` (2), `max_caratteri_scritta` (80), `megapixel_scritta` (1.0), `soglia_ricucitura` (24),
  `riscrivi_scritte`, `max_blocchi_scritte` (40), `temperatura_scritte` (0.8), `cartella_caratteri` and `caratteri`
  (keywords → font file, Montserrat by default; the fonts are listed in [software.md](software.md#fonts-of-the-lettering-tool)).
- **Image to SVG** (`image_to_svg` of Retouch): the image goes on a grey 2048×2048 canvas (bicubic resize) to Unlimited-SVG
  with the text ` SVG:`; the tool checks the code it gets back (valid XML, repeated attributes removed, no scripts or
  external links), crops it to the proportions of the image and shows it with a download button. Temperature 0 without
  prompt cache, so the same image always gives the same drawing; 0.3 for "another version", 0.6 for photos. Each image is
  converted once per answer: a second call gets `already_done`.
- **One call per request**: the result of `generate_image` and `edit_image` tells the chat model that the request is complete
  and not to call again, because Gemma 4 repeated edits that had already succeeded.
- **Reasoning selector**: on Gemma 4, MedGemma 2, Qwen4 and the Qwen3.6 entries the chat offers Off, Low (1024 tokens
  of thinking), Medium (2048) and High (4096); Medium is the default for Gemma 4, MedGemma 2 and Qwen4, High for the
  Qwen3.6 entries. Off sends `enable_thinking: false`; the others send `thinking_budget_tokens`, which ik_llama.cpp
  honours only when its command line has no `--reasoning-budget`, and Janas always. Every chat card has the `usage`
  capability, so the engines send the token counts the ⏱ Timings filter reads.
- **⏱ Timings**: a global filter writes above each answer how long it took from send to the end, split into model
  loading (from the llama-swap loading message), waiting, prompt reading (new and cached tokens, from the engine
  timings), thinking, tools, reading of the tool results and answer, with tokens/s, draft acceptance and context used.
  The model does not see it.
- **Date and time**: the system prompt (about 28 tokens) contains only the date (`{{CURRENT_WEEKDAY}}
  {{CURRENT_DATE}}`), the user's name and the answer language; the time is appended by a filter at the end of the last
  user message, so the beginning of the prompt stays the same and the engine reuses its prompt cache.
- **Translator**: Hy-MT3 follows only its own request template in the user message, not a system prompt; a filter keeps
  the last message, drops the system prompt and translates into Italian, into English if the text is Italian, or into
  the language written at the start ("in French: …").
- **Task model** (chat titles, tags, search queries): Gemma 4 E2B without thinking, with Italian prompts
  ([prompt_compiti.py](openwebui/admin/prompt_compiti.py)); follow-up questions are off. It must be among the models of
  Open WebUI, otherwise the chat model writes the titles and the first answer waits 10–20 s: a card hides it from the
  menus. It is in the `piccoli` pool, so it neither evicts the chat model nor spoils its prompt cache.
  **Embeddings**: EmbeddingGemma 2 with its query and document prefixes. Both through llama-swap.
- **Open Terminal** (container `strumenti`) has no internet access; it is used by the Documents tool and the Export
  files action (converter in `/opt/documenti`) and offered as the Machine `strumenti`. The image hides 8 of its
  functions from the schema the models see and shortens the descriptions of the others, to save tokens. Its home is
  `~/.local/share/ai/strumenti/home` on the host.
- **Text-to-speech**: OpenAI engine at `http://10.0.0.30:8086/v1`, model `voci`, default voice `kokoro-if_sara`.
  **Dictation**: OpenAI speech-to-text engine at `http://10.0.0.30:8088/v1` (the dictation service); Whisper `small`
  inside Open WebUI remains as the fallback.
