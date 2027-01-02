# server1 — architecture

Two parts: the **AI host** runs every inference engine and the Python services; the **Open WebUI stack** (Docker
compose) runs the interface, Open Terminal and SearXNG. In the files the AI host is called `ai-host`: replace it with
the address of the machine that runs llama-swap (the same machine works, with the address the containers use to
reach the host).

```text
 browser ── :3000 ──┐
                    ▼
   ┌──────────── compose stack "open-webui" ─────────────┐
   │ open-webui :8080 (published as :3000)                │
   │ open-terminal :8000      searxng :8080               │
   └───────────────┬─────────────────────────────────────┘
                   │
   ┌───────────────▼──────────── AI host (ai-host) ───────────────────────────────────┐
   │ queue :8080 (one heavy job at a time)                                              │
   │   └─ llama-swap 127.0.0.1:8081                                                     │
   │                   ├─ llama-server (ik_llama.cpp, llama.cpp), janas-server          │
   │                   ├─ sd-server (leejet build, Unsloth build)                       │
   │                   ├─ sa3-server, audiocpp_server                                   │
   │                   └─ face service, utility services      (ports 10001 and up)      │
   │ ace-server :8085 (songs)                                                           │
   │ voice service :8086 (text-to-speech, OpenAI API) ── audiocpp_server 127.0.0.1:8087 │
   │ transcription service :8088 (speech-to-text) ── audiocpp_server 127.0.0.1:8089     │
   │ status service: writes a JSON file that Open WebUI serves (no port)                │
   │ /srv/models (model files)                                                         │
   └────────────────────────────────────────────────────────────────────────────────────┘
```

## Ports

| Port | Service | Who calls it |
| --- | --- | --- |
| 3000 | Open WebUI | the browser |
| ai-host:8080 | the queue, which passes everything on to llama-swap (same API key, `LLAMA_API_KEY`) | Open WebUI (chat, task model, embeddings, image connections), the tools and the Auto tools filter |
| 127.0.0.1:8081 | llama-swap | the queue only |
| ai-host:8085 | ace-server | Music and Remix tools |
| ai-host:8086 | voice service | Open WebUI text-to-speech |
| 127.0.0.1:8087 | audiocpp_server for Kokoro, Kitten, Reverb and Libra | voice service only |
| ai-host:8088 | transcription service | Open WebUI speech-to-text (dictation) |
| 127.0.0.1:8089 | audiocpp_server for Fluid Speech Pro and Cohere Transcribe | transcription service only |
| 127.0.0.1:10001+ | servers started by llama-swap | llama-swap only |
| open-terminal:8000 | Open Terminal (key `TERMINAL_API_KEY`) | Documents tool, Export files action and the Terminal machine, on the stack network |
| searxng:8080 | SearXNG | Web tool, on the stack network (not published) |

## llama-swap

[config/llama-swap/config.yaml](config/llama-swap/config.yaml): 61 entries (chat, vision, embeddings, translation,
small helpers, images, upscaling, video, faces, sounds, utilities). Every model is an entry with its own command line; llama-swap
starts the right server on demand and keeps it until its room is needed: there is no time limit (`globalTTL: 0`).

### Router (`capacity`)

Every entry declares how much memory it takes and its kind; an entry starts beside the others as long as both fit.

| Pool | Limit | Entries |
| --- | --- | --- |
| `ram` | 84 GiB | all: each one declares its GiB (1–39), measured where possible, otherwise estimated from the files |
| `chat` | 3 | chat and vision models, and the translator Hy-MT3 30B |
| `images` | 2 | image models, fine upscaler (Kandinsky ImageSR, SeedVR2), face and hand repair, PhotoMaker |
| `helpers` | 2 | helpers of the tools: Gemma 4 E4B (picks tools and image entries) and Qwen3-VL 4B (finds the parts of a drawing to label, reads words back) |
| `small` | 2 | Gemma 4 E2B (task model) |
| `sounds`, `video` | 1 each | sound entries; video entries |
| only `ram` | – | EmbeddingGemma 2, upscaler, background removal, track separation, image to SVG |

When there is no room, llama-swap stops the entries with the lowest `evict_cost` first:

| `evict_cost` | Entries |
| --- | --- |
| 1 | sounds, utilities, embeddings |
| 2 | video |
| 3 | the vision helper Qwen3-VL 4B |
| 10 | chat models |
| 11 | image models, face and hand repair |
| 12 | Gemma 4 26B, the default |
| 50 | Gemma 4 E4B and E2B, needed by every message |

The router adds up the costs of the entries it would stop and takes the cheapest set. With E4B and E2B at 3 each, an image
model stopped both (6) rather than one idle translator (10), and the next message found Auto tools without its helper. At 50
they go only when stopping everything else is not enough: in a simulation of 2,240 loads they were at risk in 1,259 before
and in none now. At equal cost it stops as few models as possible: there is no "least recently used" rule.

Image models cost more than idle chat models because the image tools draw through `/upstream`, which llama-swap does not
count as a request in progress. At 5, loading the vision helper stopped FLUX.3 in the middle of a drawing while an idle
chat model stayed in memory. At 11 the idle chat model goes first and the default Gemma 4 26B still stays: in a simulation
of 912 loads, those that stop an image model fell from 253 to 49. The queue takes care of those 49: before a helper loads
during a job, it stops the idle heavy models itself ([below](#one-heavy-job-at-a-time)). The limit is 84 GiB because
the AI services have about 100 and the servers outside llama-swap need the rest ([hardware](hardware.md#memory-budget-of-the-ai-services)).

- Four entries are preloaded at start (`hooks.on_startup.preload`): the default chat model Gemma 4 26B, the helpers Gemma 4
  E4B (every message goes through it) and Qwen3-VL 4B, and the task model Gemma 4 E2B: 39 of the 84 GiB. Another chat model
  loads beside them, so going back to an earlier chat costs no loading.
- Gemma 4 26B, Qwen4, Qwen3.6 and the uncensored Qwen3.6 run on Janas. Gemma 4 uses the GGUF as it is and reads pictures
  through the `.vision.jns` beside it ([how it is made](models.md#converted-quantized-or-modified-locally)); the others
  are text only: they can call the image tools but do not read pictures. Qwen4 is the Swift fine-tune in the GSQ-RCO
  IQ3_XXS quantization, with the Q8_0 n-gram table inside the `.jns`; Janas loads `langfix_v4.pt` (`--langfix`), which
  keeps Chinese and Cyrillic characters out of the Italian answers. NemoChonk Nano, the entry for code
  ([why](tests/README.md#programming-nemochonk-nano)), reads images on ik_llama.cpp with the
  projector (`--mmproj`) in its own entry; llama.cpp runs the two helpers, Hy-MT3, EmbeddingGemma 2 and, in a patched
  build, Unlimited-SVG.
- Chat entries run at temperature 0.7. NemoChonk Nano (2048 tokens) and Qwen3-VL (4096) have a fixed thinking cap on
  the command line (`--reasoning-budget`); Janas has 2048 as its default and follows the cap sent with each request;
  the Qwen3.6 documents entry on ik_llama.cpp gets the cap only from the reasoning selector of Open WebUI
  (see below).
- Every text entry keeps its KV cache in 8 bits: `-ctk q8_0 -ctv q8_0` on ik_llama.cpp and llama.cpp, `--kv 8` on Janas;
  Gemma 4 26B alone has `--kv 16`.
- Every entry has `disableKeepAlives: true`.
- With `-watch-config`, saving the configuration reloads it and stops every loaded model.

### One heavy job at a time

Two jobs at once on a CPU slow each other down and fill the memory, so a small proxy
([services/queue/ai_queue.py](services/queue/README.md)) sits on port 8080 in front of llama-swap and lets one heavy job
through at a time. A chat that arrives goes ahead of everything that waits, behind the other waiting chats; the rest is in order of
arrival, and the job at work is never interrupted. Addresses and API key stay the same for every client.

| Passes at once | Waits for its turn |
| --- | --- |
| the helpers (Gemma 4 E4B, Qwen3-VL 4B), the task model Gemma 4 E2B, EmbeddingGemma 2, background removal | chat with the other models (a translated book queues again at every request), images, retouching, video, sounds, faces, SVG, track separation, and the songs of ace-server |

- **Why the tools need it.** Image and sound servers work with asynchronous jobs polled every second. The tools used to
  protect a job with a placeholder: a POST to `/upstream/<model>` kept open until the end. llama-swap v278 counted it as a
  request in progress; since v283 it does not count anything sent to `/upstream`, and could stop the model that was drawing. Now the
  queue holds the placeholder, and the turn lasts as long as it stays open.
- **One job, several models.** A tool sends the same code in the `X-Job` header with the placeholder and with its other
  requests: they all belong to one turn, so a job that needs a second heavy model does not wait for itself.
- **ace-server** is outside llama-swap: Music and Remix take their turn with `POST /queue/turn/ace-server`.
- **A helper that has to load during a job**: the queue first stops the heavy models that are idle, cheapest first, until
  there is room; never the one at work.
- **Stop** closes the connection and gives the turn to the next job at once.
- **What the user sees**: "in queue, 2 ahead" with the model at work in the status line of the tools (waiting does not count
  towards their time limit), and "⏸ 2 in queue" in the status bar, with the list in its details. A chat that waits shows
  no text; its stream receives a comment every 10 seconds, so the connection stays open.
- `GET /queue` (with the API key) returns the job at work and those that wait; `GET /queue/history?days=7` a summary of the past turns
  by kind and by model: how many, how they ended, how long they waited and worked. If the queue is not there, the tools get a
  404 and work as before.
- It was tested with the real llama-swap and fake models: an image then a chat and a video, two jobs on the same model,
  a client that leaves while it waits or works, nested models, a helper that needs room.

### Macros

| Macro | Expands to |
| --- | --- |
| `ik` | ik_llama.cpp `llama-server`, `-t 6 -tb 20 --jinja` (6 threads generate: generation is limited by memory bandwidth; 20 read the prompt) |
| `c16`, `c32`, `c128` | context 16k / 32k / 128k |
| `mtp` | speculative decoding with the model's MTP head (`--spec-type mtp:n_max=2,p_min=0.0 -mtprot iq4_ks`) |
| `lc` | llama.cpp `llama-server`, `-t 10 -tb 20 --jinja`, without `LLAMA_API_KEY` in its environment |
| `janas` | `janas-server` |
| `sd`, `sdh` | leejet `sd-server`, `nice -n 19`: `sd` with 10 threads and model folder `images`, `sdh` with 20 and `video`, for the MiniMax-H3 video entries |
| `sdu`, `sdv` | Unsloth `sd-server`, `nice -n 19`: images and LTX video, 20 threads |
| `sa3`, `acpp` | sa3.cpp and audio.cpp servers, 10 threads, `nice -n 19` |
| `llm`, `img`, `tae`, `upscaler`, `vid`, `mus` | model folders under `/srv/models` |
| `h3common` | the VAE, audio VAE and text encoder shared by the MiniMax-H3 video entries |

## Services outside llama-swap

| Service | Unit | Code | Notes |
| --- | --- | --- | --- |
| ace-server (acestep.cpp) | [ace-server.service](config/systemd/ace-server.service) | — | models in `/srv/models/music/acestep`, LoRA adapters in `/srv/models/music/adapters` (top level only), one job at a time |
| voice service | [voices.service](config/systemd/voices.service) | [services/voices/](services/voices/README.md) | 27 voices: Kokoro 8, Kitten 4, Reverb 3 and Libra 8 through a child `audiocpp_server` ([audiocpp.json](services/voices/audiocpp.json)), Canora 1 (torch) and Piper 3 (onnx) in process; loaded at first use, unloaded after 15 minutes idle. Open WebUI lists the voices without sending a key, so the service is not behind llama-swap |
| transcription service | [transcription.service](config/systemd/transcription.service) | [services/transcription/](services/transcription/README.md) | dictation: Fluid Speech Pro (verbatim and clean, the default) and Cohere Transcribe 2.0 Nano through a child `audiocpp_server` ([audiocpp.json](services/transcription/audiocpp.json)); ffmpeg turns the browser recording (webm, ogg, mp4) into 16 kHz mono WAV, the only input audio.cpp takes; one transcription at a time, model unloaded after 15 minutes idle |

| queue | [ai-queue.service](config/systemd/ai-queue.service) | [services/queue/](services/queue/README.md) | port 8080: one heavy job at a time, in front of llama-swap |
| status service | [ai-status.service](config/systemd/ai-status.service) (user unit) | [services/status/](services/status/README.md) | every 5 s writes memory, CPU, temperature, loaded models, containers and the queue to `status.json`, which the Open WebUI container mounts read-only and serves as `/static/status/status.json`; it follows the event stream of llama-swap and reads `/proc` and the cgroups; no keys and no chat content in the file, but `/static` asks for no login |

Three small services are started by llama-swap like any other entry: the face service
([services/faces/](services/faces/README.md), entry `img-photomaker`), background removal
([background_server.py](../shared/common/services/background_server.py), BiRefNet lite, entry `img-background`) and track separation
([utility_service.py](../shared/common/services/utility_service.py), entry `audio-tracks`).

## Model files

- One folder, `/srv/models`, with subfolders `llm`, `images`, `video`, `music`, `voice`, `transcription`; the complete
  list with sha256 is in [models.md](models.md).
- Every file is checked against the sha256 published by Hugging Face (LFS oid) or Civitai before use.

## Open WebUI

- [config/open-webui/compose.yaml](config/open-webui/compose.yaml): Open WebUI, Open Terminal (local image built from
  [open-terminal/Dockerfile](config/open-webui/open-terminal/Dockerfile)) and SearXNG
  ([settings.yml](config/open-webui/searxng/settings.yml)). Secrets come from the stack `.env`: `LLAMA_API_KEY`,
  `TERMINAL_API_KEY`.
- [custom.css](../shared/common/catalog/custom.css) and [loader.js](../shared/common/catalog/loader_template.js) are mounted into the container:
  an image-model menu with groups that open and close, a hover box with description, example and thumbnail for each entry
  and style (also on the options the Images tool proposes) and a tooltip on every symbol; the block of a new chat a little
  above the centre, status lines shown whole, a status icon in the corner, and, in the light theme only, darker and
  larger small text, tables with a grid and black-on-white tooltips. Open WebUI serves a copy of both files made when it
  starts: restart the container after a change, or copy them into it as
  [publish.sh](openwebui/admin/catalog/publish.sh) does.
- **Configured through the API.** The scripts in [shared/](../shared/README.md) install tools and functions
  and write model cards, image connections, task model, embeddings, text-to-speech and the in-app guide; `site_settings.py` holds
  the list of the tools and [server1.json](../shared/machines/server1.json) the values of the machine. The order is in [setup.md](setup.md).
- **Chats start with no tools; 🧰 Auto tools switches them on.** Every tool costs tokens of description in every message,
  so none is tied to a model and the built-in ones are off. The Auto tools filter, on by default on the chat models (not
  on the translator), gives the last message, the one before and the kind of the attachments to Gemma 4 E4B, which answers
  with the tools needed: Images, Lettering, Retouch, Faces, Video, Music and Sounds (always together), Remix, Documents,
  Web, Books. They stay on for the whole chat, because a change of tools makes the model read the whole prompt again. Web also
  needs a link or a search request in the message; the Open Terminal *Machine* is always switched on by hand. What is
  switched on by hand is never switched off. A line above the answer says what was added ("Auto tools: Music, Sounds on")
  or that the right tool was on already. Two rules in the code correct the helper: Lettering counts only if the message asks
  for words, labels or a project (else Images), and charts, flowcharts and geometry go to Documents, not to an image model.
  The helper has 60 s, because after a picture it may have to load again; if it does not answer, rules in the code decide
  the plain cases, and otherwise the chat goes on without extra tools and the line says so. Cost: 1.5–1.7 s per message
  ([tests](tests/README.md#small-helper-models)). When the message says "search the web", a line in the system prompt makes
  the model really search, and first: without it, it skipped the search for a subject it found absurd.
- **By hand**: 🪄 Retouch, 🔤 Lettering, 📄 Documents and 🌐 Web have a switch in the *+* menu, the other tools are under
  *+ → Tools*. The *Image* button switches on Images and opens the menu of the image models; it is off by default. The
  system prompt tells the model to name the switch instead of faking a song, a document, an upscale or a search.
- **Status icon**: an ⓘ in the corner. Its tooltip shows the memory of the machine and of the AI services, the CPU and the loaded models,
  marking those at work; a click opens the details (memory and CPU of each model, GiB reserved in the router, containers, temperature). An
  orange dot means that jobs wait, a red one that llama-swap does not answer. When there is no room beside the chat it moves to the header.
- **Preferences win.** A preference (valve) chosen in Images, Lettering, Music, Remix, Sounds or Video is always used, before what the message
  asks. An orange ⚙️ next to the “+” shows which tools have one that is not the default. Auto tools tells the chat model which
  parameters are already set, so it leaves them empty ([how](../shared/README.md#rules-of-the-tools)).
- **Image catalogue.** Models, styles, groups, names, synonyms, LoRA files and prompt words are in
  [image_catalog.py](../shared/common/catalog/image_catalog.py) and the files beside it; the scripts of that
  [folder](openwebui/admin/catalog/README.md) write from it the image connections, the hover texts, the valves of the
  tools and the thumbnails, and it gives the aliases of the llama-swap entries. The menu has 17 groups (one connection
  each, all to the same llama-swap): ⭐ Consigliati, 🧱 Modelli base, 📷 Foto, 🎨 Arte e pittura, 🏺 Antichità e Medioevo, 🖼
  Dal Rinascimento al Romanticismo, 🌻 Arte moderna, 🌏 Asia e arte del mondo, 🧵 Materiali e artigianato, 🧪 Stili insoliti,
  🌸 Anime e manga, 🗯 Fumetti, 🧸 Cartoni e 3D, 🔤 Scritte, poster, loghi, 🕹 Pixel art e icone, ✏️ Modifiche e riferimenti, 🔓
  Sbloccati. In each the recommended entry ✅ comes first, then the models from the fastest, then the styles in
  alphabetical order. An entry can be in more than one group; the number above the menu counts the different styles.
- **Names in the image menu**: models are "🌈 FLUX.3 klein - stili artistici, scritte · *time*", with one symbol per
  model; styles are "Van Gogh · 🧱🧬 · *time*": the symbol of the model they run on, then 🧬 for a LoRA or 💬 for prompt only.
  Styles of artists carry only the artist's name. The times come from
  [times.json](openwebui/admin/catalog/times.json) and are indicative.
- **554 styles**, each on the model that draws it best, chosen by looking at the pictures side by side: 280 run on Fibo 2.0 and 266 on
  FLUX.3 klein as a long English description of the style, 8 on a LoRA: FLUX.2 klein 9B (3), SDXL 1.0 base (2), FLUX.3 klein, FLUX.2 klein 4B
  and Anima 1.2b (1 each). The list is in [styles.json](../shared/common/catalog/styles.json).
- **Which image model is used**: an entry picked in the menu wins over everything, also over a model named in the
  message. With *Auto* the tool takes the model or style named in the message; a name that fits several entries ("flux")
  brings up a choice among them. When nothing is named, Gemma 4 E4B reads the catalogue (about 550 lines, kept in its
  prompt cache) and either finds the one entry plainly asked for or proposes 6–8 in a multiple choice; for a generic
  request FLUX.3 klein, the default, is the first. The default size is the area of 768×768 (880×672 at 4:3); edits use
  Fibo 2.0 at 0.59 megapixels (FLUX.2 klein 4B, three times faster, when it is picked or named). Names are compared without case, accents or punctuation; generic words alone
  ("photo", "painting") choose no style, and neither do negated styles ("non in stile fumetto") or names that can be the
  subject ("un ritratto di Raffaello").
- **FLUX.3 or Fibo for the styles**: a style asked for in a message runs on its own model, also when the default model is another. The 546
  styles that are only a description run on both: "in oil painting style, with Fibo" uses it once; "do it again with Fibo" keeps the style of the previous image; the user valve `modello_stili`
  (🎀 FLUX.3 o Fibo, the best one for each style by default) makes it the rule. The entry of the menu wins over everything, then the valve, then the message. The style with a FLUX.3 LoRA stays on FLUX.3.
- **Steps**: the user valve `passi` (👣) or "with 8 steps" in the message change the steps of an image or an edit. Models that
  use a LoRA made for few steps (Ideogram, MOSS-Image, Krea 2, the SDXL ones…) keep their own.
- **Language**: names of styles and menus, messages, words recognised in a request and voices come from one file per language, chosen by `LANGUAGE`
  ([shared/](../shared/README.md#language)). server1 runs in Italian.
- **Image prompts in English**: image models understand English best. A prompt in another language is rejected with an
  error that asks the chat model to write it again in English; quoted words do not count.
- **Lettering**: for a project the chat model writes the title, a note and 2–20 lines "part in English | name |
  explanation"; how many is drawn at random for each message and passed in a note at the end of it; a call in the wrong form
  is sent back once. FLUX.3 klein draws the scene without words in one of 32 project styles; when the message names none, a
  window asks which one, or lets Gemma 4 E4B invent a new one. Qwen3-VL 4B finds each part with a box; MOSS-Image draws the
  title, which Qwen3-VL 4B reads back and has drawn once more if it is wrong; the tool then places title, names,
  explanations, arrows and notes where the drawing leaves empty paper. A part that is not in the drawing keeps its label
  without an arrow. A title or caption alone is drawn by MOSS-Image and laid over the scene, which stays as it is; words on an
  object of the scene (a sign) are written into it by a lettering model (Ideogram 4.6, then FLUX.3 klein). Both are read back
  by Gemma 4 E4B; after two failed attempts, or beyond 80 characters, the words are typeset with a font
  ([list](software.md#fonts-of-the-lettering-tool)). Full description with diagrams: [lettering.md](lettering.md).
- **Exact figures**: a theorem or a shape with measures cannot be left to an image model. With Documents on, a line of the
  system prompt tells the chat model to draw charts, diagrams and figures with the tool; `create_diagram` also takes a whole SVG
  written by the model, which the converter checks (valid XML, no scripts, no external links, size) and turns into a PNG.
- **Music and Remix share one source**: [build.py](../shared/build.py) writes 🎵 Music (new songs) and 🎛️ Remix
  (remix, cover, a part redone, extension, track separation) from the full Music source, so with Music on the model reads
  fewer instructions; Remix finds the source song in the chat and works with Music off. The 🎸 Stile menu of Music holds 47
  genres and nothing else: Country is a description without an adapter; Blues and Reggae are DoRA adapters rewritten as
  LoKr by [convert_dora.py](scripts/convert_dora.py), because ace-server does not read DoRA.
- **Images, Retouch and Lettering share one source**:
  [image_tools.py](../shared/common/tools/image_tools.py) writes the three tools and makes private, in
  each, the methods of the other two. Open WebUI shows the model only public methods, so a chat carries only the
  descriptions it needs, and the code stays one. All three have the same valves, taken from the catalogue.
- **Image to SVG**: Unlimited-SVG draws on a square canvas, so the tool crops the drawing to the proportions of the image.
  It stops the model when it repeats the same code, closes an unfinished drawing instead of failing and delivers only valid
  XML (a browser shows nothing for a single repeated attribute). The request switches the prompt cache off, so the same image
  always gives the same drawing; another version is drawn only on request.
- **One job per request**: chat models tend to repeat a tool call that has already succeeded. The success message of Images
  says that the request is complete, and `image_to_svg` refuses a second conversion of the same image in the same answer.
- **Reasoning selector**: on Gemma 4, Qwen3.6 (Janas, documents, uncensored) and Qwen4 the chat offers Off, Low (1024
  tokens of thinking), Medium (2048, the default of every entry) and High (4096). Off sends `enable_thinking: false`;
  the others send `thinking_budget_tokens`, which ik_llama.cpp honours only when its command line has no
  `--reasoning-budget`; Janas honours it also above the `--reasoning-budget` of its command line.
- **⏱ Timings**: a global filter writes above each answer how long it took from send to the end, split into model
  loading (from the llama-swap loading message), waiting, prompt reading (new and cached tokens, from the llama.cpp
  timings), thinking, tools and answer, with tokens and tokens/s. The model does not see it.
- **Translator**: Hy-MT3 has no chat and no system prompt, and follows only its own request format. A global filter that
  acts on that entry alone keeps the last message, finds the target language and writes the official prompt around the
  text; the filters that add the time and the tools skip it.
- **Date and time**: the system prompt contains only the date (`{{CURRENT_WEEKDAY}} {{CURRENT_DATE}}`); the time is
  appended by a filter at the end of the last user message, so the beginning of the prompt stays the same and
  llama-server reuses its prompt cache.
- **Task model** (chat titles, tags, follow-up questions, search queries): Gemma 4 E2B, without thinking. Open WebUI uses
  it only if it is in its own model list, otherwise it falls back to the chat model without saying so: the llama-swap
  entry is therefore not `unlisted`, and a hidden model card keeps it out of the menu. The title, follow-up and tag
  prompts are in Italian. **Embeddings**: EmbeddingGemma 2, both through llama-swap.
- **Open Terminal** is used by the Documents tool (converter in `/opt/documents`) and is offered to the models as a
  "Machine" (🖥️ Terminal) chosen from the + menu of the chat. Its home is `/srv/open-terminal/home`.
- **Text-to-speech**: OpenAI engine at `http://ai-host:8086/v1`, model `voices`, default voice `kokoro-if_sara`. In
  *Settings → Audio* `loader.js` puts a drop-down menu with every voice, grouped by engine, next to the "Set Voice" box.
- **Speech-to-text** (dictation): OpenAI engine at `http://ai-host:8088/v1`, request format `multipart`, model
  `fluid-clean` (no fillers or repeats), set by [transcription_owui.py](../shared/common/owui/transcription_owui.py).
