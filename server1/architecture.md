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
   │ llama-swap :8080 ─┬─ llama-server (ik_llama.cpp, llama.cpp), janas-server          │
   │                   ├─ sd-server (leejet build, Unsloth build)                       │
   │                   ├─ sa3-server, audiocpp_server                                   │
   │                   └─ face service, utility service       (ports 10001 and up)      │
   │ ace-server :8085 (songs)                                                           │
   │ voice service :8086 (text-to-speech, OpenAI API) ── audiocpp_server 127.0.0.1:8087 │
   │ transcription service :8088 (speech-to-text) ── audiocpp_server 127.0.0.1:8089     │
   │ /srv/modelli (model files)                                                         │
   └────────────────────────────────────────────────────────────────────────────────────┘
```

## Ports

| Port | Service | Who calls it |
| --- | --- | --- |
| 3000 | Open WebUI | the browser |
| ai-host:8080 | llama-swap (API key `LLAMA_API_KEY`) | Open WebUI (chat, task model, embeddings, image connections) and the tools |
| ai-host:8085 | ace-server | Music and Remix tools |
| ai-host:8086 | voice service | Open WebUI text-to-speech |
| 127.0.0.1:8087 | audiocpp_server for Kokoro, Kitten, Reverb and Libra | voice service only |
| ai-host:8088 | transcription service | Open WebUI speech-to-text (dictation) |
| 127.0.0.1:8089 | audiocpp_server for Fluid Speech Pro and Cohere Transcribe | transcription service only |
| 127.0.0.1:10001+ | servers started by llama-swap | llama-swap only |
| open-terminal:8000 | Open Terminal (key `TERMINAL_API_KEY`) | Documents tool, Export files action and the Terminal machine, on the stack network |
| searxng:8080 | SearXNG | Web tool, on the stack network (not published) |

## llama-swap

[config/llama-swap/config.yaml](config/llama-swap/config.yaml): 62 entries (chat, vision, embeddings, translation,
images, upscaling, video, faces, sounds, utilities). Every model is an entry with its own command line; llama-swap
starts the right server on demand and stops it after `globalTTL` (30 min).

### Groups (router `group`)

| Group | Swap | Members |
| --- | --- | --- |
| `chat` | yes | large chat and vision models: one loaded at a time |
| `immagini` | yes | image models: one at a time |
| `piccoli` | no | Gemma 4 E2B (task model and prompt translation for Images), Hy-MT3 30B (translator), EmbeddingGemma 2: stay loaded beside the chat model |
| `ingrandimento` | no | upscaler, beside an image model |
| `suoni`, `video`, `volti` | yes | sound, video and PhotoMaker entries |
| `utilita` | no | background removal, track separation |

- The default chat model `gemma-4-26b-a4b` is preloaded at start (`hooks.on_startup.preload`) and has `ttl: 0`.
- Qwen4, Qwen3.6 and the uncensored Qwen3.6 run on Janas, text only: they can call the image tools but do not read
  pictures. Qwen4 is the Swift fine-tune in the GSQ-RCO IQ3_XXS quantization, with the Q8_0 n-gram table inside the
  `.jns`; Janas loads `langfix_v4.pt` (`--langfix`), which keeps Chinese and Cyrillic characters out of the Italian
  answers. Inkling 2 Mini reads images on ik_llama.cpp with the projector (`--mmproj`) in its own entry; llama.cpp runs only Hy-MT3 and EmbeddingGemma 2.
- Chat entries run at temperature 0.7. Inkling 2 Mini (1536 tokens) and Qwen3-VL (4096) have a fixed thinking cap on
  the command line (`--reasoning-budget`); Janas has 2048 as its default and follows the cap sent with each request;
  Gemma 4 and the Qwen3.6 documents entry on ik_llama.cpp get the cap only from the reasoning selector of Open WebUI
  (see below).
- Every text entry keeps its KV cache in 8 bits: `-ctk q8_0 -ctv q8_0` on ik_llama.cpp and llama.cpp, `--kv 8` on Janas.
- Every entry has `disableKeepAlives: true`.
- With `-watch-config`, saving the configuration reloads it and stops every loaded model.

### Macros

| Macro | Expands to |
| --- | --- |
| `ik` | ik_llama.cpp `llama-server`, `-t 6 -tb 20 --jinja` (6 threads generate: generation is limited by memory bandwidth; 20 read the prompt) |
| `c16`, `c32`, `c128` | context 16k / 32k / 128k |
| `mtp` | speculative decoding with the model's MTP head (`--spec-type mtp:n_max=2,p_min=0.0 -mtprot iq4_ks`) |
| `lc` | llama.cpp `llama-server`, `-t 10 -tb 20 --jinja`, without `LLAMA_API_KEY` in its environment |
| `janas` | `janas-server` |
| `sd`, `sdv` | leejet `sd-server`, 10 threads, `nice -n 19`, model folder `immagini` / `video` |
| `sdu` | Unsloth `sd-server`, 20 threads, `nice -n 19` |
| `sa3`, `acpp` | sa3.cpp and audio.cpp servers, 10 threads, `nice -n 19` |
| `llm`, `img`, `tae`, `upscaler`, `vid`, `mus` | model folders under `/srv/modelli` |
| `h3comuni` | the VAE, audio VAE and text encoder shared by the MiniMax-H3 video entries |

## Services outside llama-swap

| Service | Unit | Code | Notes |
| --- | --- | --- | --- |
| ace-server (acestep.cpp) | [ace-server.service](config/systemd/ace-server.service) | — | models in `/srv/modelli/musica/acestep`, LoRA adapters in `/srv/modelli/musica/adapters` (top level only), one job at a time |
| voice service | [voci.service](config/systemd/voci.service) | [services/voices/](services/voices/README.md) | 27 voices: Kokoro 8, Kitten 4, Reverb 3 and Libra 8 through a child `audiocpp_server` ([audiocpp.json](services/voices/audiocpp.json)), Canora 1 (torch) and Piper 3 (onnx) in process; loaded at first use, unloaded after 15 minutes idle. Open WebUI lists the voices without sending a key, so the service is not behind llama-swap |
| transcription service | [trascrizione.service](config/systemd/trascrizione.service) | [services/transcription/](services/transcription/README.md) | dictation: Fluid Speech Pro (verbatim and clean, the default) and Cohere Transcribe 2.0 Nano through a child `audiocpp_server` ([audiocpp.json](services/transcription/audiocpp.json)); ffmpeg turns the browser recording (webm, ogg, mp4) into 16 kHz mono WAV, the only input audio.cpp takes; one transcription at a time, model unloaded after 15 minutes idle |

Two small services are started by llama-swap like any other entry: the face service
([services/faces/](services/faces/README.md), entry `img-photomaker`) and the utility service
([services/utilities/](services/utilities/README.md), entries `img-sfondo` and `audio-tracce`).

## Model files

- One folder, `/srv/modelli`, with subfolders `llm`, `immagini`, `video`, `musica`, `voce`, `trascrizione`; the complete list with
  sha256 is in [models.md](models.md).
- Every file is checked against the sha256 published by Hugging Face (LFS oid) or Civitai before use.

## Open WebUI

- [config/open-webui/compose.yaml](config/open-webui/compose.yaml): Open WebUI, Open Terminal (local image built from
  [open-terminal/Dockerfile](config/open-webui/open-terminal/Dockerfile)) and SearXNG
  ([settings.yml](config/open-webui/searxng/settings.yml)). Secrets come from the stack `.env`: `LLAMA_API_KEY`,
  `TERMINAL_API_KEY`.
- [custom.css](config/open-webui/custom.css) and [loader.js](config/open-webui/loader.js) are mounted into the
  container: a wider image-model menu with a description (ⓘ) for each entry and style, status lines shown whole, and, in
  the light theme only, darker and larger small text, tables with a grid and black-on-white tooltips. Open WebUI serves a copy of
  `custom.css` made when it starts: restart the container after a change.
- **Configured through the API.** The scripts in [openwebui/admin/](openwebui/admin/README.md) install tools and functions and
  write model cards, image connections, task model, embeddings, text-to-speech and the in-app guide; `sito.py` holds
  the values of the installation. The order is in [setup.md](setup.md).
- **Chats start with no tools except Images.** Built-in tools are off; 🪄 Retouch (upscale, background, faces, SVG) has
  its own switch in the *+* menu; Music, Remix, Sounds, Video, Faces, Documents and Web are switched on per chat from
  *+ → Tools*, and Open Terminal is chosen as a *Machine* from the same menu. The system prompt tells the model to say
  so in one sentence (naming Retouch or the Tools entry) instead of faking a song, a document, an upscale or a search. With nothing
  switched on a "hello" costs under 800 prompt tokens on Gemma 4 (system prompt and the Images tool).
- **Images are always available**: a global filter adds the Images tool to every chat request (not to task requests or
  to the translator), and the *Image* button is on by default. An entry picked in the image-model menu wins over
  everything, also over a model named in the message; with *Auto* the tool takes the model or style named in the message
  (from the last user message if the chat model does not pass it), and when nothing is named it asks with a multiple
  choice of 10 entries, FLUX.2 klein 9B first; edits default to FLUX.2 klein 4B. A style that the user did not write
  never counts. Doubtful cases (a name that fits several models, a style that does not run on the named model, an edit
  asked of a model that cannot edit) also bring up the choice. Image entries appear in the image-model menu grouped by
  use, with Italian names, the recommended entry of each group marked and approximate times in the names; the 117 styles
  (LoRA and prompt words) are named by genre ("Fumetto franco-belga", "Manga in bianco e nero"), the English names
  ("Franco-Belgian comic") still match, and synonyms ("fumetto francese", "Corto Maltese") let a request in plain words
  find them: the tool compares normalised text (no case, accents or punctuation), first an exact name or synonym, then
  the most specific one contained in the request; generic words alone ("photo", "painting") choose no style. A style
  picked in the 🖌 menu wins over one written in the message; negated styles ("non in stile fumetto", "senza stile
  manga") and names that can be the subject ("disegna Tintin", "un ritratto di Raffaello") choose nothing.
- **Image prompts in English**: image models understand English best. When the prompt written by the chat model still
  looks non-English, the tool has it translated by the small Gemma 4 E2B entry (valve `modello_traduzione`, 1–2 s);
  names and quoted text stay as they are.
- **Music and Remix share one source**: [remix.py](openwebui/admin/remix.py) writes 🎵 Music (new songs) and 🎛️ Remix
  (remix, cover, a part redone, extension, track separation) from the full Music source, so with Music on the model
  reads fewer instructions; Remix finds the source song in the chat and works with Music off.
- **Images and Retouch share one source**: [ritocchi.py](openwebui/admin/ritocchi.py) writes both tools from the full
  Images file, making `upscale_image`, `remove_background`, `fix_faces` and `image_to_svg` private in Images and `generate_image` and `edit_image`
  private in Retouch. Open WebUI shows the model only public methods, so the Retouch
  descriptions are sent only when Retouch is on, and the code stays one.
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
  text; the filters that add the time and the Images tool skip it.
- **Date and time**: the system prompt contains only the date (`{{CURRENT_WEEKDAY}} {{CURRENT_DATE}}`); the time is
  appended by a filter at the end of the last user message, so the beginning of the prompt stays the same and
  llama-server reuses its prompt cache.
- **Task model** (chat titles, tags, follow-up questions, search queries): Gemma 4 E2B, without thinking. Open WebUI uses it only if it is in
  its own model list, otherwise it falls back to the chat model without saying so: the llama-swap entry is therefore not
  `unlisted`, and a hidden model card keeps it out of the menu. The title, follow-up and tag prompts are in Italian. **Embeddings**: EmbeddingGemma 2, both through
  llama-swap.
- **Open Terminal** is used by the Documents tool (converter in `/opt/documenti`) and is offered to the models as a
  "Machine" (🖥️ Terminal) chosen from the + menu of the chat. Its home is `/srv/open-terminal/home`.
- **Text-to-speech**: OpenAI engine at `http://ai-host:8086/v1`, model `voci`, default voice `kokoro-if_sara`. In
  *Settings → Audio* `loader.js` puts a drop-down menu with every voice, grouped by engine, next to the "Set Voice" box.
- **Speech-to-text** (dictation): OpenAI engine at `http://ai-host:8088/v1`, request format `multipart`, model
  `fluid-clean` (no fillers or repeats), set by [trascrizione_owui.py](openwebui/admin/trascrizione_owui.py).
