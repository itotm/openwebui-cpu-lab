# server2 — how to replicate

Steps to rebuild this configuration on a Linux machine with Docker and the Compose plugin. Versions are in
[software.md](software.md), the layout in [architecture.md](architecture.md). Everything lives in one folder,
`~/.local/share/ai`, of a host user whose home is `/home/user` (uid 1000, the same uid as the user inside the
containers); with another home, change the absolute paths in the admin scripts (`grep -rn /home/user openwebui/`).

The `ai` image is compiled with `-DGGML_NATIVE=ON`, so it runs only on CPUs with the same instruction set as the one
that built it (here Zen 5 with AVX-512): build it on the machine that will run it.

## 1. Folder layout

The repo folders map onto `~/.local/share/ai` as follows:

```sh
( cd ../shared && python3 build.py server2 && python3 tests/run.py --machine server2 )    # the values of the machine, language included, are in machines/server2.json
A=~/.local/share/ai
mkdir -p $A/{image/{voices,patch,transcription,ai-queue},books/data,config/llama-swap,owui,services,monitor/output,bin,open-terminal/home,searxng,models,open-webui/data/fonts,tests/example-images/mini,janas-cache,queue-data}

cp config/compose.yaml                         $A/
cp config/ai-image/Dockerfile config/ai-image/supervisord.conf $A/image/
cp config/ai-image/patch/*.patch               $A/image/patch/
cp services/voices/audiocpp.json               $A/image/voices/
cp services/transcription/audiocpp.json        $A/image/transcription/
cp -r ../shared/output/server2/.               $A/        # tools, scripts, catalogue, services
cp config/books/{Dockerfile,config.json}       $A/books/
cp $A/owui/lettering.json              $A/open-webui/data/fonts/
cp config/llama-swap/config.yaml               $A/config/llama-swap/
cp config/times.json scripts/models-manifest.tsv $A/config/
cp openwebui/admin/*                           $A/owui/
cp scripts/*.sh scripts/*.py                   $A/bin/
cp -r config/open-terminal/*                   $A/open-terminal/
cp config/searxng/*                            $A/searxng/

sed -i 's|<TIMEZONE>|Etc/UTC|' $A/compose.yaml      # your time zone
```

In `compose.yaml` list in `CORS_ALLOW_ORIGIN` every address you open Open WebUI from, separated by `;`, and drop the tailnet
one if you have none.

Two things are not in this repository:

- **The fonts of the Lettering tool**: download the fonts listed in [software.md](software.md#fonts-of-the-lettering-tool)
  into `open-webui/data/fonts/` (`Montserrat-VF.ttf`, `Anton-Regular.ttf`, … as named in the `fonts` valve and in
  [lettering.json](../shared/common/catalog/lettering.json)); `python3 owui/check_lettering.py` says what is missing. Without them the
  tool uses DejaVu Sans Bold.
- **The thumbnails of the image menu** (`tests/example-images/mini/*.webp` and `tests/example-images/examples.json`): without them the hover box
  shows the description and the example only.

The result:

```text
~/.local/share/ai/
├── compose.yaml      the five containers
├── .env              secrets (step 2)
├── .owui-key      Open WebUI admin API key for the scripts (step 6)
├── image/            Dockerfile and supervisord.conf of the ai image, patch/ = patches of llama.cpp and Janas, voices/ = the voice
│                     service, transcription/ = the dictation service, ai-queue/ = the queue
├── config/           llama-swap/config.yaml (mounted as /etc/llama-swap), times.json, models-manifest.tsv
├── owui/             admin scripts, tools, style catalogues, custom.css, loader.js and its template
├── monitor/          status service; output/ = its JSON file (/static/status in Open WebUI)
├── services/         background removal service (mounted read-only as /home/user/services)
├── bin/              download and conversion scripts
├── books/            the book translator: Dockerfile, config.json, data/ = its cache
├── open-terminal/    Open Terminal image (Dockerfile, documents/), home/ = the terminal home
├── searxng/          settings.yml and limiter.toml (mounted read-only)
├── models/           the models (/srv/models in the ai container)
├── janas-cache/      Janas calibration cache (~/.cache/janas in the ai container)
├── tests/example-images/mini/  thumbnails of the image menu (/static/examples in Open WebUI)
└── open-webui/data/  Open WebUI database and files; fonts/ = fonts of the Lettering tool
```

## 2. Secrets

```sh
cd ~/.local/share/ai
printf 'LLAMA_API_KEY=%s\nWEBUI_SECRET_KEY=%s\nTERMINAL_API_KEY=%s\nSEARXNG_SECRET=%s\n' \
  $(openssl rand -hex 32) $(openssl rand -hex 32) $(openssl rand -hex 32) $(openssl rand -hex 32) > .env
chmod 600 .env
```

Add `CIVITAI_TOKEN=<your key>` to `.env` too: some image models and LoRA files come from civitai.com, which needs an
API key for downloads.

## 3. Models

```sh
cd ~/.local/share/ai
python3 bin/download-manifest.py --also-uncertain config/models-manifest.tsv
```

[download-manifest.py](scripts/download-manifest.py) downloads the 427 files of
[models-manifest.tsv](scripts/models-manifest.tsv) (about 508 GB, without the 44 Civitai files whose size the list
does not give) into `models/`, resumes interrupted files and checks each one against its sha256. `--also-uncertain`
also fetches the bf16 sources of the image models that are converted locally in step 4. A group name after the
manifest (first column) downloads only that group. Re-running skips the files already verified. When a single
connection is slow, `bin/download-group-parallel.sh config/models-manifest.tsv GROUP [N]` downloads the
Hugging Face files of a group with N parallel connections each ([download-parallel.sh](scripts/download-parallel.sh)) and checks
them the same way; the Civitai files are left to `download-manifest.py`.

The image builds Janas with the two published patches. `JANAS_HEAD1` and `JANAS_HEAD1_DRAFT` in the
llama-swap configuration belong to a change of our own that is not published (the
[1-bit output head](../server1/tests/README.md#output-head-at-1-bit-janas)): without it Janas ignores them.

The dictation models are not in the manifest: once the containers run (step 4), the model manager of audio.cpp downloads them.

```sh
for p in fluid_speech_pro_clean_q8_0 fluid_speech_pro_q8_0 cohere_transcribe_2_nano_q8_0; do
  docker exec -w /home/user/src/audio.cpp ai python3 tools/model_manager_v2.py install $p --models-root /srv/models/transcription
done
```

## 4. Images and start

```sh
cd ~/.local/share/ai
docker compose build --pull ai open-terminal books   # about half an hour; each engine is a separate stage
touch owui/loader.js                         # section 6 writes it; without the file Docker would mount a folder in its place
docker compose up -d
bin/convert-q8.sh                           # Q8_0 conversions inside the ai container, then the LoRA metadata fix
```

[convert-q8.sh](scripts/convert-q8.sh) makes the five local Q8_0 files listed at the top of [models.md](models.md) and
fixes the metadata of the 2-step MiniMax-H3 LoRA. The other local files of [models.md](models.md) (the Janas `.jns`
files of Qwen3.6 and of the uncensored Qwen3.6, the language fix, the Hy-MT3 file, the `.vision.jns` file of Gemma 4, the YOLOv8 detectors of the face repair, the Blues,
Reggae and eurobeat song adapters) are made once by hand as described there. Without its `.vision.jns` file Gemma 4 does not
read images. llama-swap starts no model until the first request; its interface is
at http://127.0.0.1:8080 (the API key from `.env` as password).

The containers have `restart: unless-stopped`, so they come back with Docker at boot. After adding a music LoRA or
DiT model, restart ace-server, which reads its model folders only at start:

```sh
docker exec ai supervisorctl -s unix:///tmp/supervisor.sock restart ace-server
```

## 5. Open WebUI account

Open http://127.0.0.1:3000, create the admin account, then in *Settings → Account* create an API key and save it:

```sh
echo '<API key>' > ~/.local/share/ai/.owui-key && chmod 600 ~/.local/share/ai/.owui-key
```

## 6. Open WebUI configuration (through the API)

The scripts in `owui/` set everything through the Open WebUI API; addresses, keys and folders are in
[server2.json](../shared/machines/server2.json), the only file to adapt to another
installation. Run them on the host, in this order:

| Script | What it sets |
| --- | --- |
| `python3 owui/owui.py backup` | a copy of the database and the current settings, before any change |
| `python3 owui/image_tools.py <list of the LoRA files>` | writes 🎨 Images, 🪄 Retouch and 🔤 Lettering |
| `python3 owui/tools.py` | the tools 🎨 Images, 🪄 Retouch, 🔤 Lettering, 🎵 Music, 🎛️ Remix, 🔊 Sounds, 📄 Documents, 🌐 Web and 📚 Books, with their valves (styles and LoRA only for the files present) |
| `python3 owui/functions.py` | 🧰 Auto tools, the Images filter (follows the Image button), the Retouch, Lettering, Documents, Web and Books toggles, the current-time filter, the translator filter, the 📥 Export files action; switches off Code Interpreter |
| `python3 owui/install_response_times.py` | the global ⏱ Timings filter |
| `python3 owui/models.py` | the chat model cards: names, descriptions, capabilities (`usage` included), context, tags, system prompt, Auto tools on by default, default model, reasoning selector, hidden card of the task model, menu order |
| `python3 owui/alias_config.py --apply --only-catalog` | writes in the llama-swap configuration the names of the image menu in your language and with your times |
| `python3 owui/connections.py` | the image connections, one per group (17), with model names, style aliases and default model |
| `python3 owui/generate_loader.py` | writes `owui/loader.js` from `loader_template.js` with the descriptions, groups and examples of the image menu; copy it into the running container with `docker cp owui/loader.js open-webui:/app/backend/open_webui/static/loader.js` (the mounted file counts from the next start) |
| `python3 owui/tasks.py` | task model (Gemma 4 E2B, "System Model" in Open WebUI) with prompts in the chosen language, tags on and follow-up questions off, and embedding model (EmbeddingGemma 2) |
| `python3 owui/voices_owui.py` | text-to-speech: voice service, model `voices`, default voice |
| `python3 owui/transcription_owui.py` | speech-to-text: the dictation service, model `fluid-clean` (`whisper` as argument goes back to the built-in Whisper) |
| `python3 owui/model_guide.py` | the two in-app notes, models guide and tools guide, in the chosen language |

Every script can be run again: it updates what already exists. After a change to the llama-swap entries, the styles or
`config/times.json`, run `models.py`, `connections.py`, `generate_loader.py` and `model_guide.py` again; after adding LoRA
files, `tools.py` and `connections.py`.

## 7. Status bar

The service of the status bar runs on the host as the user, without root (it needs Python 3 with PyYAML and the right to run
`docker ps`). Without it the bar does not appear and nothing else changes.

```sh
mkdir -p ~/.config/systemd/user
cp config/systemd/ai-status.service ~/.config/systemd/user/      # from the folder of the repository
sudo loginctl enable-linger $USER                               # runs without a login too
systemctl --user daemon-reload && systemctl --user enable --now ai-status
```

## 8. Optional: links for the user

The Documents tool shows where its files are on the host as `~/AI/terminal/…` (`HOME_HOST` in
[server2.json](../shared/machines/server2.json)). To match it:

```sh
mkdir -p ~/AI
ln -s ~/.local/share/ai/open-terminal/home    ~/AI/terminal
ln -s ~/.local/share/ai/open-webui/data/uploads ~/AI/chat-files
ln -s ~/.local/share/ai/models            ~/AI/models
ln -s ~/.local/share/ai                    ~/AI/configuration
```
