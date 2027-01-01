# server2 — architecture

Five Docker containers from one [compose file](config/compose.yaml), all in the folder `~/.local/share/ai` of the
host user: `ai` runs every inference engine and the Python services, `open-webui` the interface, `searxng` the web
search, `strumenti` the Open Terminal sandbox, `libri` the translator of whole books. There is no systemd inside the containers: supervisord keeps the
services of `ai` running. One small service runs on the host itself, the [status service](#status-service) behind the
status bar of Open WebUI.

```text
 browser ── 127.0.0.1:3000 ──┐
                             ▼
 ┌─ network "ai" 10.0.0.0/24 ─────────────────────────────────────────────────────────────┐
 │  open-webui :8080 ───────────────┬──────────────────────────────┐                      │
 │                                  ▼                              ▼                      │
 │  ai 10.0.0.30                                            searxng 10.0.0.40:8080        │
 │   queue :8080 (also 127.0.0.1:8080 on the host)          libri (no port): books        │
 │   llama-swap :8081 ─┬─ janas-server, llama-server (ik_llama.cpp, llama.cpp)            │
 │                     ├─ sd-server (leejet build, Unsloth build)                         │
 │                     ├─ sa3-server, audiocpp_server                                     │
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
| 127.0.0.1:8080 | the queue, which passes on the web interface and API of llama-swap (API key as password) | the user on this machine, the status service |
| 10.0.0.30:8080 | the queue, which passes everything on to llama-swap (same API key, `LLAMA_API_KEY`) | Open WebUI (chat, task model, embeddings, image connections), the Auto tools filter, the tools (also for their helpers Gemma 4 E4B and Qwen3-VL 4B) and the book translator |
| 127.0.0.1:8081 (in `ai`) | llama-swap | the queue only |
| 10.0.0.30:8085 | ace-server | Music tool |
| 10.0.0.30:8086 | voice service | Open WebUI text-to-speech |
| 127.0.0.1:8087 (in `ai`) | audiocpp_server for the Kokoro, Kitten, Reverb and Libra voices | voice service only |
| 10.0.0.30:8088 | dictation service (OpenAI speech-to-text API) | Open WebUI speech-to-text |
| 127.0.0.1:8089 (in `ai`) | audiocpp_server for Fluid Speech Pro and Cohere Transcribe | dictation service only |
| 127.0.0.1:10001+ (in `ai`) | servers started by llama-swap | llama-swap only |
| strumenti:8000 | Open Terminal (key `TERMINAL_API_KEY`) | Documents tool, Export files action and the Machine of the chat |
| 10.0.0.40:8080 | SearXNG | Web tool (not published on the host) |

The fixed container addresses are set in the compose file; the tools and scripts use them.

## llama-swap

[config/llama-swap/config.yaml](config/llama-swap/config.yaml): 53 entries. Every model is an entry with its own
command line; llama-swap starts the right server on demand. No model is loaded at start; a model is unloaded after
15 minutes without requests (`globalTTL: 900`; no entry has a time of its own). With `--watch-config`, saving the file reloads it and stops every
loaded model.

### Capacity router

Every entry declares how many GiB it takes (pool `ram`, limit 44) and its kind (pools `chat`, `immagini`, `suoni`,
`piccoli`, one slot each, and `aiutanti`, two slots; embeddings, background removal, the upscaler and Unlimited-SVG have
no kind pool). When a
request does not fit, llama-swap unloads the entries that cost least to reload (`evict_cost`): sounds, embeddings,
background removal, the upscaler and Unlimited-SVG (1), then the task model and the two helpers (2), face repair (3),
images (5), the chat model last (10). The task model is in `piccoli` and the helpers of the tools are in `aiutanti`, so they
stay loaded beside the chat model without evicting it; if chat, image and helper do not fit together, the helper goes
first and loads again in about 3 seconds. The translator is in `chat`, so picking it unloads the chat model. The sizes are written in the file, not measured by llama-swap.

Every entry has
`disableKeepAlives: true`, so a closed connection is not reused for the next request. `sendLoadingState:
true` lets llama-swap write the loading progress into the answer, which the ⏱ Timings filter reads.

### One heavy job at a time

Two jobs at once on a CPU slow each other down, so a small proxy ([services/queue/coda.py](services/queue/README.md)) sits on
port 8080 in front of llama-swap and lets one heavy job through at a time, in order of arrival. Addresses and API key are the
same for every client. It is the program of [server1](../server1/architecture.md#one-heavy-job-at-a-time), with two
differences:

- **A helper that has to load during a job.** With 44 GiB (84 on server1) stopping idle heavy models is not enough or costs too
  much, so the queue counts the idle helpers too and stops the cheapest first: the other helper goes, loads again in 3 s, and
  the chat model stays. What was removed without need is put back in the count before anything is stopped.
- **Requests with a known length keep their `Content-Length`.** A body passed on as it arrives is otherwise sent in chunks, and a
  server that reads `Content-Length`, as the [background removal service](services/background/README.md) does, sees an empty
  request ([tests](tests/README.md#queue)).

| Passes at once | Waits for its turn |
| --- | --- |
| the helpers (Gemma 4 E4B, Qwen3-VL 4B), the task model Gemma 4 E2B, EmbeddingGemma 2, background removal | chat with the other models (a translated book queues again at every request), images, retouching, sounds, SVG, and the songs of ace-server |

Image and sound servers work with asynchronous jobs polled every second: the Images, Retouch, Lettering, Music, Remix and Sounds
tools keep a placeholder request open for the whole job, and the turn lasts as long as it stays open. Within one request nothing
runs in parallel either: the chat model waits while a tool works, and a tool calls its models one after the other. `GET /coda`
(with the API key) returns the job at work and those that wait; the status bar shows them as "⏸ 2 in coda".

### Macros

| Macro | Expands to |
| --- | --- |
| `ik` | ik_llama.cpp `llama-server`, `-t 6 -tb 12 -b 2048 -ub 2048 --jinja -ctk q8_0 -ctv q8_0` (6 threads generate: generation is limited by memory bandwidth; 12 read the prompt in blocks of 2048 tokens; KV cache in 8 bits) |
| `lc` | llama.cpp `llama-server`, `-t 12 -tb 12 --jinja -ctk q8_0 -ctv q8_0`, started without the `LLAMA_API_KEY` variable (llama-server would read it as its own key) |
| `janas` | Janas `janas-server` (context, KV cache, sampling and reasoning cap are given per entry) |
| `c16`, `c32`, `c128` | context 16k / 32k / 128k |
| `mtp` | speculative decoding with the MTP head inside the model file (`--spec-type mtp:n_max=2,p_min=0.0 -mtprot iq4_ks`) |
| `mtpg` | the same with a separate draft model (`-md`), without `-mtprot`, its KV cache in 8 bits too (`-ctkd q8_0 -ctvd q8_0`): for Gemma 4 on ik_llama.cpp, not used by any entry |
| `sd` | leejet `sd-server`, 24 threads, `nice -n 19`, model folder `immagini` |
| `sdu` | Unsloth `sd-server`, 12 threads, `nice -n 19` |
| `sa3`, `acpp` | sa3.cpp and audio.cpp servers, 12 threads, `nice -n 19` |
| `llm`, `img`, `upscaler`, `mus` | model folders under `/srv/modelli` |

### Chat entries

| Entry | Engine and options | Context | Declared size | Speed |
| --- | --- | --- | --- | --- |
| 💎 `gemma-4-26b-a4b` (default) | Janas, QAT UD-Q4_K_XL (the GGUF opened directly), MTP assistant Q4_0 (`--mtp`), images through a `.vision.jns` file beside the GGUF, `--kv 16`, `--think on --reasoning-budget 2048`, `--keep-memory 3`, temperature 0.7, top-k 64, top-p 0.95, min-p 0.05 | 32k | 22 GiB | 46.1 tokens/s (36–50 in real chats); prompt read at 340 tokens/s |
| 🐲 `qwen4-35b-a3b` | Janas, Swift Qwen4 GSQ-RCO IQ3_XXS (two-part GGUF), `--kv 16`, `--langfix` (removes words in the wrong language), `--reasoning-budget 2048`, temperature 0.7; text only | 32k | 18 GiB | 42.8 tokens/s |
| 🐉 `janas-qwen3.6-35b-a3b` | Janas, Q4_K_M converted to Janas' `.jns` format, `--kv 16`, `--langfix` (a probe retrained for Qwen3.6), `--reasoning-budget 2048`, temperature 0.7, min-p 0.05; text only | 32k | 21 GiB | 55.6 tokens/s |
| 🔓 `qwen3.6-35b-a3b-abliterated` | Janas, Qwen3.6 "heretic" Q4_K_S converted to `.jns`, same options and language fix as 🐉 Qwen3.6; text only (the id of the entry is still the one of the abliterated model it replaced) | 32k | 20 GiB | 58.1 tokens/s |
| 📄 `qwen3.6-35b-a3b-documenti` | ik_llama.cpp, UD-Q4_K_XL with MTP head (`mtp`), projector F16, temperature 0.7 | 128k | 35 GiB | 32.4 tokens/s; prompt read at 716 tokens/s up to 6k tokens, about 190 on a 97k-token document |
| 💻 `nemochonk-nano` | ik_llama.cpp, NemoChonk Nano 95B-A7B GSQ-RCO IQ3_XXS, projector Q8_0, `--reasoning-budget 2048`, temperature 0.7: the entry for code | 32k | 37 GiB | 14.7 tokens/s; prompt read at 354 tokens/s |
| 🌍 `hy-mt3-30b` | llama.cpp, Q4_K_M with the bf16 tensors in Q8_0, temperature 0.7, top-p 1.0, top-k 0, min-p 0, repeat penalty 1.0; translations only, 102 languages; 24k because the book translator sends long blocks | 24k | 23 GiB | 20 tokens/s on long texts |
| `gemma-4-e2b` (hidden) | llama.cpp, Gemma 4 E2B Q8_0, thinking off (`enable_thinking: false` in the chat template), temperature 0.2: the Open WebUI task model | 16k | 7 GiB (`piccoli`) | about 2 s per task |
| `gemma-4-e4b` (hidden) | llama.cpp, Gemma 4 E4B QAT UD-Q4_K_XL with projector F16, temperature 0.2, always without thinking: picks tools and image entries, writes the notes of the Lettering projects, reads drawn words back | 16k | 6 GiB (`aiutanti`) | 22 tokens/s; 0.4 s per choice, about 4 s when it has to load |
| `qwen3-vl-4b` (hidden) | llama.cpp, Qwen3-VL 4B Q8_0 with projector F16 (the text-encoder files of Mage-Flow and FLUX.3), temperature 0.2: finds the parts to label in a drawing and reads the drawn titles back | 16k | 7 GiB (`aiutanti`) | about 30 s per drawing; loads in 3.6 s |
| `embeddinggemma-2` (hidden) | llama.cpp `--embedding`, Q8_0 | 8k | 1 GiB | – |
| `svg-unlimited` (hidden) | llama.cpp, Unlimited-SVG Q8_0 with BF16 projector, `-np 1`, temperature 0: image to SVG code, called by the Retouch tool | 32k | 7 GiB | 80–95 tokens/s |

The ik_llama.cpp chat entries have no `--reasoning-budget` (except NemoChonk Nano): they follow the thinking cap sent with
each request by the reasoning selector of Open WebUI. Janas has a cap of 2048 in the command and also honours the cap
of each request. The Janas entries keep the KV cache in 16 bits: with 8 bits the Qwen were slower (Qwen4 35.1 against
40.8 tokens/s, Qwen3.6 36.7 against 40.9). Janas has no option for the threads: it calibrates itself at the first start and
keeps the result in `cache-janas/` (12 threads for Gemma 4).

Gemma 4 runs on Janas because it thinks faster there (61 against 47 tokens/s); ik_llama.cpp reads long prompts and images
faster ([tests](tests/README.md#threads-and-engine-of-the-chat-entries)). A local patch keeps the encoded
pictures in memory, so the photos of a chat are not read again at every message; a second one makes Janas count the file cache of
the container as free memory, without which the default model slowed down after a few model changes
([tests](tests/README.md#janas-in-a-container)). NemoChonk Nano declares 37 GiB, less than its file and context take together: the file is
memory-mapped, and at 37 a helper of 6 or 7 GiB still fits beside it in the 44 of the router. The router has one `chat` slot, so two Janas servers never run together; with more slots each would need
`--no-store`, because they would share the same store folder.

### Image, sound and utility entries

- One entry per image model (`img-…`), each with the build (leejet or Unsloth) and quantization measured as fastest on
  this machine. Each image entry has several aliases: the names of the Open WebUI image menu ("icon name - use ·
  time") and one alias per style, so changing style does not reload the model.
- Utility entries driven by the Retouch tool: `img-mage-flow-edit` (edits only), `img-upscale` (x4 with MoSR/ESRGAN),
  `img-seedvr2` (fine upscale x2 and x4 with Kandinsky ImageSR 2.0 Flash; SeedVR2, x2 only, can still be chosen in the valves) and `img-ritocco` (fix faces and hands: YOLOv8 face and hand detectors, then an SDXL
  inpaint of each area with RealVisXL V5 Lightning); the last three are `sd-server` with no model at start, driven by
  the DGL programs the tool sends (the x4 models are listed by `/sdapi/v1/upscalers`; the status line counts the tiles
  and the job can be cancelled). `img-sfondo` is background removal ([services/background/](services/background/README.md)).
- The SDXL and SD 1.5 entries with styles apply their LoRA at run time (`--lora-apply-mode forward`), so changing
  style does not keep a merged 16-bit copy of the weights for every LoRA combination. BEYOND REALITY is a bf16 file
  quantized to Q8_0 at load (`--type q8_0`).
- Songs and sounds: `audio-ace-music` (ACE-Music V1 Flash), `audio-sa3-music`, `audio-sa3-sfx`, `audio-sa3-medium`
  (Stable Audio 3, Q4_K_M), `audio-magenta-rt3`, `audio-moss-sfx` (audio.cpp, Q8_0).

Image entries (build and quantization chosen by measuring both builds; Q4_0 only where it saves at least 4 % of the
time; warm time of a 768×768 image through llama-swap):

| Entry | Model | Use | Build, quantization, steps | Warm time | Declared size |
| --- | --- | --- | --- | --- | --- |
| `img-anima-turbo-12b` | Anima Turbo 1.2b | anime, flat, base of the styles | Unsloth, Q8_0, 8 | 20s | 6 GiB |
| `img-one-obsession-anima` | One obsession Anima v5 | anime fine-tune | Unsloth, Q8_0, 8 | 20s | 6 GiB |
| `img-wai-illustrious` | WAI-Illustrious v17 + DMD2 (SDXL) | anime, popular | Unsloth, 16 bit, 8 | 20s | 12 GiB |
| `img-raehoshi` | Raehoshi illust XL 1.2 + DMD2 (SDXL) | anime, Illustrious, softer colors | Unsloth, 16 bit, 8 | 20s | 12 GiB |
| `img-one-obsession` | One Obsession v2.2 + DMD2 (SDXL) | anime, retro | Unsloth, 16 bit, 8 | 25s | 12 GiB |
| `img-nova-comic` | Nova Comic XL v2 + DMD2 (SDXL) | western comics | Unsloth, 16 bit, 8 | 25s | 12 GiB |
| `img-beyond-reality` | BEYOND REALITY 3.0 (Z-Image Turbo) | very real photos | Unsloth, Q8_0 at load (bf16 file), 10 | 55s | 13 GiB |
| `img-flux3-klein` | FLUX.3 Image Klein | the default: art styles, text; outpainting with a LoRA | Unsloth, Q8_0, 8 | 30s | 15 GiB |
| `img-fibo2` | Fibo 2.0 Edit Turbo | the default for edits; half of the styles | Unsloth, Q8_0, 4 | 35 s (1 min 21 s per edit) | 16 GiB |
| `img-krea2` | Krea 2 Turbo + 2-step LoRA | quick, watercolours | Unsloth, Q4_0, 2 | 25 s | 14 GiB |
| `img-juggernaut` | Juggernaut-Moss Turbo | photos, film stills | Unsloth, Q8_0, 6 | 30 s | 13 GiB |
| `img-sdxl-base` | SDXL 1.0 base + DMD2 | classic, painting styles | Unsloth, 16 bit, 8 | 25s | 14 GiB |
| `img-dreamshaper-xl` | DreamShaper XL Lightning (SDXL) | artistic, quick | Unsloth, 16 bit, 5 | 20s | 12 GiB |
| `img-sd15` | Stable Diffusion 1.5 + LCM | old classic, 2 passes | Unsloth, 16 bit, 6 | 20s | 11 GiB |
| `img-realarchvis` | RealArchvis XL v3 Lightning (SDXL) | architecture, interiors | Unsloth, 16 bit, 8 | 35s | 12 GiB |
| `img-moss-image` | MOSS-Image SFT + 4-step LoRA | text, layouts, styles | Unsloth, Q8_0, 4 | 30s | 13 GiB |
| `img-ming-image` | Ming-Image 0.2 Design | posters, graphic design | Unsloth, Q8_0, 12 | 1m15 | 20 GiB |
| `img-ideogram-4.6` | Ideogram 4.6 dev + TurboTime | typography, logos | leejet, Q4_K_M, 4 | 50s | 19 GiB |
| `img-minimax-h3-2passi` | MiniMax-H3-Image · 2-step pDMD | references, quick | leejet, UD-Q4_K_XL, 2 | 15s | 25 GiB |
| `img-qwen-image-2.1-texfix` | Qwen-Image 2.1 Turbo · texture-fix VAE | cleaner textures | Unsloth, Q8_0, 8 | 55s | 19 GiB |
| `img-flux2-klein-4b` | FLUX.2 klein 4B | everyday, edits | Unsloth, Q4_0, 4 | 15s | 10 GiB |
| `img-z-image-turbo` | Z-Image Turbo | best photos | Unsloth, Q8_0, 8 | 45s | 13 GiB |
| `img-z-image-turbo-nsfw` | Z-Image Turbo NSFW v2 | explicit, follows the prompt | Unsloth, Q8_0, 8 | 50s | 13 GiB |
| `img-flux2-klein-9b` | FLUX.2 klein 9B | high quality | Unsloth, Q8_0, 4 | 35s | 20 GiB |
| `img-mage-flow-turbo` | Mage-Flow Turbo | lettering, follows the prompt | Unsloth, Q8_0, 4 | 5s | 10 GiB |
| `img-qwen-image-2.1-turbo` | Qwen-Image 2.1 Turbo | top quality, text | Unsloth, Q8_0, 8 | 55s | 19 GiB |
| `img-lustify-endgame` | LUSTIFY ENDGAME DMD2 (SDXL) | explicit photos, quick | Unsloth, 16 bit, 8 | 20s | 11 GiB |
| `img-realvisxl-v5-lightning` | RealVisXL V5 Lightning (SDXL) | quick photos | Unsloth, 16 bit, 6 | 15s | 11 GiB |
| `img-minimax-h3-image` | MiniMax-H3-Image | up to 16 references | leejet, UD-Q4_K_XL, 6 | 30s | 22 GiB |
| `img-mage-flow-edit` | Mage-Flow Edit Turbo | edits | leejet, Q8_0, 4 | not measured | 10 GiB |
| `img-anima-turbo` | Anima Turbo 1.2 | anime, the best | Unsloth, Q8_0, 8 | 20s | 8 GiB |
| `img-ernie-image-turbo` | ERNIE-Image Turbo | long text, posters | Unsloth, Q8_0, 8 | 1m | 14 GiB |
| `img-iris-3b-turbo` | Iris-3B Turbo | always 1024 px | leejet, 16 bit, 4 | 45s | 11 GiB |

### Styles

554 styles, named in Italian ("Fumetto francese", "Acquerello", "Van Gogh"), each with a list of synonyms (the English name,
Italian variants, artists and references):

| Base | Styles | How |
| --- | --- | --- |
| Fibo 2.0 | 280 | a long English description of the style (60–100 words: medium, technique, palette, light, composition) before the scene |
| FLUX.3 klein | 267 | 266 as the same kind of description; 1 with a LoRA |
| FLUX.2 klein 9B / 4B | 3 / 1 | LoRA |
| SDXL 1.0 base | 2 | LoRA |
| Anima 1.2b | 1 | LoRA |

A style asked for in a message runs on its own model. The 546 described styles run on both FLUX.3 and Fibo: the other one is used when it is
named ("in oil painting style, with Fibo") or chosen in the user valve `modello_stili`. Edits use Fibo 2.0 at 0.59 megapixels, or FLUX.2 klein 4B when it is picked or named. The user valve `passi` or
"with 4 steps" in the message changes the steps, except for the models with a LoRA made for few steps.

The model and the description of each style are in [stili_definitivi.py](../shared/comune/catalogo/stili_definitivi.py), applied last. LoRA, strengths, prompt words and synonyms are in
[catalogo_immagini.py](../shared/comune/catalogo/catalogo_immagini.py) (`STILI`, `SINONIMI_STILI`), with the larger catalogues in
[stili_epoche.py](../shared/comune/catalogo/stili_epoche.py) (styles by period), [stili_aggiunti.py](../shared/comune/catalogo/stili_aggiunti.py),
[stili_flux3.py](../shared/comune/catalogo/stili_flux3.py) and [stili_raccolta.py](../shared/comune/catalogo/stili_raccolta.py) (the FLUX.3
descriptions); the files are listed in [models.md](models.md).

## Services outside llama-swap

They run in the `ai` container under [supervisord](config/ai-image/supervisord.conf), like the queue and llama-swap, restarted if they stop:

| Service | Command | Notes |
| --- | --- | --- |
| ace-server (acestep.cpp) | `ace-server --port 8085 --models /srv/modelli/musica/acestep --adapters /srv/modelli/musica/adapters --max-batch 1` | DiT networks in Q4_K_M (sftturbo50 2B in Q8_0), language models 4B Q6_K and 1.7B Q8_0; reads models and LoRA adapters only at start (`docker exec ai supervisorctl -s unix:///tmp/supervisor.sock restart ace-server` after adding one) |
| voice service | [voci_server.py](../shared/comune/servizi/voci_server.py) on `:8086` | 27 voices: Kokoro (8), Libra (8), Kitten (4) and Reverb (3) through a child `audiocpp_server` ([audiocpp.json](services/voices/audiocpp.json)), Canora (1, torch) and Piper (3, onnx) in process; loaded at first use, unloaded after 15 minutes idle |
| dictation service | [trascrizione_server.py](../shared/comune/servizi/trascrizione_server.py) on `:8088` | ffmpeg turns the browser recording into 16 kHz WAV; a child `audiocpp_server` (127.0.0.1:8089, [audiocpp.json](services/transcription/audiocpp.json)) transcribes it with Fluid Speech Pro clean (the default), Fluid Speech Pro or Cohere Transcribe 2.0 Nano |

### Book translator

The `libri` container ([config/books/](config/books/README.md)) watches `open-webui/data/libri`, where the
[Books tool](../shared/comune/owui/libri.py) puts the attached EPUB, and translates one book at a time through the queue: Gemma 4 26B reads
the book and notes characters and terms, Hy-MT3 translates it in blocks. It has no port. If it stops, or the machine is switched
off, it goes on from where it was (`libri/dati`). [config.json](config/books/config.json) offers one quality, `recommended` (those
of server1 that use other models are left out), with the pace measured here for the estimate given in the chat
([tests](tests/README.md#books)).

### Status service

[stato_ai.py](../shared/comune/servizi/stato_ai.py) runs on the host as a systemd user service
([stato-ai.service](config/systemd/stato-ai.service)). Every 5 seconds it writes `monitor/uscita/stato.json`: memory, swap, CPU and
temperature of the machine, CPU and memory of each container (from the cgroup files), and the loaded models with their state,
declared GiB and minutes to unloading (from the event stream of llama-swap), and the queue. A model counts as at work also when llama-swap
sees no request: the image and sound tools call `/upstream/<model>`, so the service looks at the CPU of the process too. The
folder is mounted read-only in Open WebUI, which serves it as `/static/stato/`. The file holds no keys and no chat content, but
`/static` asks for no login.

## Model files

- One folder, `~/.local/share/ai/modelli` on the host (`/srv/modelli` in the container), with subfolders `llm`,
  `immagini`, `video` (the MiniMax-H3 text encoder), `musica`, `voce`, `trascrizione`; the list with sha256 is in [models.md](models.md).
- Files are downloaded by [scarica-manifest.py](scripts/scarica-manifest.py), which checks every file against the sha256
  published by Hugging Face or Civitai before giving it its final name.

## Open WebUI

- [config/compose.yaml](config/compose.yaml): Open WebUI with its data in `open-webui/data`, published only on
  127.0.0.1. The environment variables count only at the first start; after that the saved settings count, and the
  scripts in [shared/](../shared/README.md) write them through the API (order in [setup.md](setup.md)).
- `CORS_ALLOW_ORIGIN` lists the addresses Open WebUI is opened from; a page of any other origin cannot use its API with
  the login cookie of the browser. A new address must be added there.
- [custom.css](../shared/comune/catalogo/custom.css) and [loader.js](../shared/comune/catalogo/loader_modello.js) are mounted into the
  container, with the thumbnails folder `esempi/mini` as `/static/esempi` (the thumbnails are not in this repository).
  loader.js is generated by [genera_loader.py](../shared/comune/catalogo/genera_loader.py) from
  [loader_modello.js](../shared/comune/catalogo/loader_modello.js): a wider image-model menu with large group headings that
  open and close (accordion) and the number of different styles, the time in grey, a ⧉ on entries that are in more than one
  group, a tooltip on every symbol, a hover box with the description, an example, a thumbnail and the largest size of each
  model and style (also on the options the tools propose), a voice drop-down in *Settings → Audio* and the status bar.
- **Status bar**: a small box in the bottom right corner shows memory, CPU and the loaded models, marking those at work (✍️) and
  those being loaded (⏳); a click opens the details (temperature, containers, GiB declared, minutes to unloading, CPU of each
  model). On a phone it shows only memory and models.
- **Chats start with no tools; 🧰 Auto tools switches them on.** Every tool costs tokens of description in every message, so
  no model has fixed tools and the built-in ones are off. The Auto tools filter, on by default on the chat models
  (`defaultFilterIds`, not on the translator), gives the last message, the one before and the kind of the attachments to
  Gemma 4 E4B, which answers with the tools needed: Images, Lettering, Retouch, Music and Sounds (always together), Remix,
  Documents, Web; Books, for an attached EPUB to translate or a question on one in progress, is chosen by the code. They stay on for the whole chat, because a change of tools makes the model read the whole prompt again.
  Web also needs a link or a search request in the message. What is switched on by hand is never switched off. A line
  above the answer says what was added ("Auto tools: Images on") or that the right tool was on already. Rules in the
  code correct the helper, among them: Lettering counts only if the message asks for words, labels or a project (else Images), and
  charts, flowcharts and geometry go to Documents, not to an image model; to put, remove or change something in a photo is a job
  for Images, not Retouch. When a message names an image model whose name could also be drawn ("con Juggernaut", "con Iris"), the
  filter tells the chat model that it is only a model name. If the helper fails or takes more than 60 s, the
  rules decide the plain cases and otherwise the chat goes on without extra tools and the line says so. Cost: 0.4 s per message,
  about 4 s when the helper has to load.
- **Checks in the image tools.** `edit_image` uses the image model written in the message, when that model can edit. `generate_image`
  sends the prompt back once when the name of the chosen model is still in it.
- **Books without thinking.** For a message that goes to Books the filter switches the reasoning off. Without reasoning Gemma 4 does
  not notice the attached book (it receives its text as context) and asks for it, so the filter also writes the name of the file
  in the message: with it the tool was called every time ([tests](tests/README.md#books)).
- **By hand**: 🪄 Retouch, 🔤 Lettering, 📄 Documents, 🌐 Web and 📚 Books have a toggle at the first level of the "+" menu, off by
  default; 🎵 Music, 🎛️ Remix and 🔊 Sounds are in the Tools submenu; the Open Terminal sandbox is the Machine entry of the
  "+" menu. The *Image* button, off by default, switches on 🎨 Images and opens the menu of the image models. Code
  Interpreter is off (the Machine replaces it).
- **Images, Retouch and Lettering** are generated from one source file: in each, the functions of the other two are
  made private (`_name`), which Open WebUI does not offer to the model; all three have the same valves.
- **Image menu**: one connection per group, all pointing to llama-swap, so the menu shows a heading per group: ⭐ Consigliati,
  🧱 Modelli base, 📷 Foto, 🎨 Arte e pittura, 🏺 Antichità e Medioevo, 🖼 Dal Rinascimento al Romanticismo, 🌻 Arte moderna,
  🌏 Asia e arte del mondo, 🧵 Materiali e artigianato, 🧪 Stili insoliti, 🌸 Anime e manga, 🗯 Fumetti, 🧸 Cartoni e 3D,
  🔤 Scritte, poster, loghi, 🕹 Pixel art e icone, ✏️ Modifiche e riferimenti, 🔓 Sbloccati: 17 connections and about 750
  menu entries (an entry can be in more than one group). In each group the recommended entry ✅ comes first, then the models
  from the fastest, then the styles in alphabetical order. Models are "🌈 FLUX.3 klein - stili artistici, scritte · *time*", with
  one symbol per model; styles are "Van Gogh · 🧱🧬 · *time*": the symbol of the model they run on, then 🧬 for a LoRA or 💬
  for prompt only.
- **Which image model is used**: an entry picked in the menu wins over everything, also over a model named in the
  message. With *Auto* the tool takes the model or style named in the message; a name that fits several entries ("flux")
  brings up a choice among them. When nothing is named, Gemma 4 E4B reads the catalogue and either finds the one entry
  plainly asked for or proposes the ones that fit in a multiple choice, which stays open for up to 30 minutes. The default
  is FLUX.3 klein; new images have the area of 768×768 (880×672 at 4:3); edits use FLUX.2 klein 4B at 0.59 megapixels.
  Names are compared without case, accents or punctuation; generic words alone ("fumetto", "quadro") choose no style, and
  neither do negated styles ("non in stile fumetto") or names that can be the subject ("un ritratto di Raffaello").
  `edit_image` has no styles: to redo an image in another style its description points to `generate_image`. A prompt that is
  not in English is refused, so the chat model writes it again in English.
- **Lettering**: for a project the chat model writes the title, a note and 2–20 lines "part in English | name |
  explanation"; how many is drawn at random for each message and passed in a note at the end of it. FLUX.3 klein draws the
  scene without words in one of 32 project styles; when the message names none, a window asks which one (a grid of thumbnails in
  the valves), or lets Gemma 4 E4B invent a new one. Fonts and titles are chosen by tags for the style, also for the styles of the
  image menu, and change a little every time. "In bozza" (draft) gives a quick version, of the full size with FLUX.3 and Fibo. Before the scene E4B also writes captions, sections and side notes, in the language of the labels.
  Qwen3-VL 4B finds each part; MOSS-Image draws the title, which Qwen3-VL 4B reads back and has drawn once more if it is wrong; the
  tool then places title, names, explanations, arrows and notes where the drawing leaves empty paper (valve
  `impaginazione`: `libera`, or `margini` for a fixed layout). A part that is not in the drawing keeps its label without an
  arrow. A title or caption alone is drawn by MOSS-Image and laid over the scene, which stays as it is; words on an object of
  the scene (a sign) are written into it by a lettering model (Ideogram 4.6, then FLUX.3 klein). Both are read back by E4B;
  after two failed attempts, or beyond 80 characters, the words are typeset with a font
  ([list](software.md#fonts-of-the-lettering-tool)).
- **Exact figures**: a theorem or a shape with measures cannot be left to an image model. With Documents on, a line of the
  system prompt tells the chat model to draw charts, diagrams and figures with the tool; `create_diagram` also takes a whole
  SVG written by the model, which the converter checks (valid XML, no scripts, no external links, size) and turns into a
  PNG.
- **Music and Remix share one source** too. The 🎸 Stile menu of Music holds 48 entries: Country is a description without an
  adapter; Blues and Reggae are DoRA adapters rewritten as LoKr by [converti_dora.py](scripts/converti_dora.py), because
  ace-server does not read DoRA.
- **Image to SVG** (`image_to_svg` of Retouch): the image goes on a grey 2048×2048 canvas (bicubic resize) to Unlimited-SVG
  with the text ` SVG:`; the tool checks the code it gets back (valid XML, repeated attributes removed, no scripts or
  external links), crops it to the proportions of the image and shows it with a download button. Temperature 0 without
  prompt cache, so the same image always gives the same drawing; 0.3 for "another version", 0.6 for photos. Each image is
  converted once per answer: a second call gets `already_done`.
- **One call per request**: the result of `generate_image` and `edit_image` tells the chat model that the request is complete
  and not to call again, because Gemma 4 repeated edits that had already succeeded.
- **Reasoning selector**: on Gemma 4, Qwen4 and the Qwen3.6 entries the chat offers Off, Low (1024 tokens
  of thinking), Medium (2048) and High (4096); Medium is the default for Gemma 4 and Qwen4, High for the
  Qwen3.6 entries. Off sends `enable_thinking: false`; the others send `thinking_budget_tokens`, which ik_llama.cpp
  honours only when its command line has no `--reasoning-budget`, and Janas always. Every chat card has the `usage`
  capability, so the engines send the token counts the ⏱ Timings filter reads.
- **⏱ Timings**: a global filter writes above each answer how long it took from send to the end, split into model
  loading (from the llama-swap loading message), choice of the tools, waiting, prompt reading (new and cached tokens, from the engine
  timings), thinking, tools, reading of the tool results and answer, with tokens/s, draft acceptance and context used.
  The model does not see it.
- **Date and time**: the system prompt (about 28 tokens) contains only the date (`{{CURRENT_WEEKDAY}}
  {{CURRENT_DATE}}`), the user's name and the answer language; the time is appended by a filter at the end of the last
  user message, so the beginning of the prompt stays the same and the engine reuses its prompt cache.
- **Translator**: Hy-MT3 follows only its own request template in the user message, not a system prompt; a filter keeps
  the last message, drops the system prompt and translates into Italian, into English if the text is Italian, or into
  the language written at the start ("in French: …").
- **Task model** (chat titles, tags, search queries): Gemma 4 E2B without thinking, with Italian prompts
  ([titolo.txt, domande.txt, tag.txt](../shared/comune/owui)); follow-up questions are off. It must be among the models of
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
