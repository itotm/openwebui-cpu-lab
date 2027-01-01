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
( cd ../shared && python3 costruisci.py server2 && python3 prove/prova.py --macchina server2 )    # the values of the machine, language included, are in macchine/server2.json
A=~/.local/share/ai
mkdir -p $A/{immagine/{voci,patch,trascrizione,coda},libri/dati,config/llama-swap,owui/filtri,servizi,monitor/uscita,bin,strumenti/home,searxng,modelli,open-webui/data/caratteri,esempi/mini,cache-janas}

cp config/compose.yaml                         $A/
cp config/ai-image/Dockerfile config/ai-image/supervisord.conf $A/immagine/
cp config/ai-image/patch/*.patch               $A/immagine/patch/
cp services/voices/audiocpp.json               $A/immagine/voci/
cp services/transcription/audiocpp.json        $A/immagine/trascrizione/
cp -r ../shared/uscita/server2/.               $A/        # tools, scripts, catalogue, services
cp config/books/{Dockerfile,config.json}       $A/libri/
cp $A/owui/lettering.json              $A/open-webui/data/caratteri/
cp config/llama-swap/config.yaml               $A/config/llama-swap/
cp config/tempi.json scripts/manifest-modelli.tsv $A/config/
cp openwebui/admin/*                           $A/owui/
cp scripts/*.sh scripts/*.py                   $A/bin/
cp -r config/open-terminal/*                   $A/strumenti/
cp config/searxng/*                            $A/searxng/

sed -i 's|<TIMEZONE>|Etc/UTC|' $A/compose.yaml      # your time zone
```

In `compose.yaml` list in `CORS_ALLOW_ORIGIN` every address you open Open WebUI from, separated by `;`, and drop the tailnet
one if you have none.

Two things are not in this repository:

- **The fonts of the Lettering tool**: download the fonts listed in [software.md](software.md#fonts-of-the-lettering-tool)
  into `open-webui/data/caratteri/` (`Montserrat-VF.ttf`, `Anton-Regular.ttf`, … as named in the `caratteri` valve and in
  [lettering.json](../shared/comune/catalogo/lettering.json)); `python3 owui/lettering_controlla.py` says what is missing. Without them the
  tool uses DejaVu Sans Bold.
- **The thumbnails of the image menu** (`esempi/mini/*.webp` and `esempi/esempi.json`): without them the hover box
  shows the description and the example only.

The result:

```text
~/.local/share/ai/
├── compose.yaml      the five containers
├── .env              secrets (step 2)
├── .owui-chiave      Open WebUI admin API key for the scripts (step 6)
├── immagine/         Dockerfile and supervisord.conf of the ai image, patch/ = patches of llama.cpp and Janas, voci/ = the voice
│                     service, trascrizione/ = the dictation service, coda/ = the queue
├── config/           llama-swap/config.yaml (mounted as /etc/llama-swap), tempi.json, manifest-modelli.tsv
├── owui/             admin scripts, tools, style catalogues, custom.css, loader.js and its template; filtri/ = the ⏱ Timings filter
├── monitor/          status service; uscita/ = its JSON file (/static/stato in Open WebUI)
├── servizi/          background removal service (mounted read-only as /home/user/servizi)
├── bin/              download and conversion scripts
├── libri/            the book translator: Dockerfile, config.json, dati/ = its cache
├── strumenti/        Open Terminal image (Dockerfile, documenti/), home/ = the terminal home
├── searxng/          settings.yml and limiter.toml (mounted read-only)
├── modelli/          the models (/srv/modelli in the ai container)
├── cache-janas/      Janas calibration cache (~/.cache/janas in the ai container)
├── esempi/mini/      thumbnails of the image menu (/static/esempi in Open WebUI)
└── open-webui/data/  Open WebUI database and files; caratteri/ = fonts of the Lettering tool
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
python3 bin/scarica-manifest.py --anche-incerti config/manifest-modelli.tsv
```

[scarica-manifest.py](scripts/scarica-manifest.py) downloads the 427 files of
[manifest-modelli.tsv](scripts/manifest-modelli.tsv) (about 508 GB, without the 44 Civitai files whose size the list
does not give) into `modelli/`, resumes interrupted files and checks each one against its sha256. `--anche-incerti`
also fetches the bf16 sources of the image models that are converted locally in step 4. A group name after the
manifest (first column) downloads only that group. Re-running skips the files already verified. When a single
connection is slow, `bin/scarica-gruppo-parallelo.sh config/manifest-modelli.tsv GROUP [N]` downloads the
Hugging Face files of a group with N parallel connections each ([scarica-parallelo.sh](scripts/scarica-parallelo.sh)) and checks
them the same way; the Civitai files are left to `scarica-manifest.py`.

The image builds Janas with the two published patches. `JANAS_HEAD1` and `JANAS_HEAD1_DRAFT` in the
llama-swap configuration belong to a change of our own that is not published (the
[1-bit output head](../server1/tests/README.md#output-head-at-1-bit-janas)): without it Janas ignores them.

The dictation models are not in the manifest: once the containers run (step 4), the model manager of audio.cpp downloads them.

```sh
for p in fluid_speech_pro_clean_q8_0 fluid_speech_pro_q8_0 cohere_transcribe_2_nano_q8_0; do
  docker exec -w /home/user/src/audio.cpp ai python3 tools/model_manager_v2.py install $p --models-root /srv/modelli/trascrizione
done
```

## 4. Images and start

```sh
cd ~/.local/share/ai
docker compose build --pull ai strumenti libri   # about half an hour; each engine is a separate stage
touch owui/loader.js                         # section 6 writes it; without the file Docker would mount a folder in its place
docker compose up -d
bin/converti-q8.sh                           # Q8_0 conversions inside the ai container, then the LoRA metadata fix
```

[converti-q8.sh](scripts/converti-q8.sh) makes the five local Q8_0 files listed at the top of [models.md](models.md) and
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
echo '<API key>' > ~/.local/share/ai/.owui-chiave && chmod 600 ~/.local/share/ai/.owui-chiave
```

## 6. Open WebUI configuration (through the API)

The scripts in `owui/` set everything through the Open WebUI API; addresses, keys and folders are in
[server2.json](../shared/macchine/server2.json), the only file to adapt to another
installation. Run them on the host, in this order:

| Script | What it sets |
| --- | --- |
| `python3 owui/owui.py backup` | a copy of the database and the current settings, before any change |
| `python3 owui/strumenti_immagini.py <list of the LoRA files>` | writes 🎨 Images, 🪄 Retouch and 🔤 Lettering |
| `python3 owui/strumenti.py` | the tools 🎨 Images, 🪄 Retouch, 🔤 Lettering, 🎵 Music, 🎛️ Remix, 🔊 Sounds, 📄 Documents, 🌐 Web and 📚 Books, with their valves (styles and LoRA only for the files present) |
| `python3 owui/funzioni.py` | 🧰 Auto tools, the Images filter (follows the Image button), the Retouch, Lettering, Documents, Web and Books toggles, the current-time filter, the translator filter, the 📥 Export files action; switches off Code Interpreter |
| `python3 owui/filtri/installa_tempi.py` | the global ⏱ Timings filter |
| `python3 owui/modelli.py` | the chat model cards: names, descriptions, capabilities (`usage` included), context, tags, system prompt, Auto tools on by default, default model, reasoning selector, hidden card of the task model, menu order |
| `python3 owui/alias_config.py --apply --solo-catalogo` | writes in the llama-swap configuration the names of the image menu in your language and with your times |
| `python3 owui/connessioni.py` | the image connections, one per group (17), with model names, style aliases and default model |
| `python3 owui/genera_loader.py` | writes `owui/loader.js` from `loader_modello.js` with the descriptions, groups and examples of the image menu; copy it into the running container with `docker cp owui/loader.js open-webui:/app/backend/open_webui/static/loader.js` (the mounted file counts from the next start) |
| `python3 owui/compiti.py` | task model (Gemma 4 E2B, "System Model" in Open WebUI) with prompts in the chosen language, tags on and follow-up questions off, and embedding model (EmbeddingGemma 2) |
| `python3 owui/voci_owui.py` | text-to-speech: voice service, model `voci`, default voice |
| `python3 owui/trascrizione_owui.py` | speech-to-text: the dictation service, model `fluid-clean` (`whisper` as argument goes back to the built-in Whisper) |
| `python3 owui/guida.py` | the two in-app notes, models guide and tools guide, in the chosen language |

Every script can be run again: it updates what already exists. After a change to the llama-swap entries, the styles or
`config/tempi.json`, run `modelli.py`, `connessioni.py`, `genera_loader.py` and `guida.py` again; after adding LoRA
files, `strumenti.py` and `connessioni.py`.

## 7. Status bar

The service of the status bar runs on the host as the user, without root (it needs Python 3 with PyYAML and the right to run
`docker ps`). Without it the bar does not appear and nothing else changes.

```sh
mkdir -p ~/.config/systemd/user
cp config/systemd/stato-ai.service ~/.config/systemd/user/      # from the folder of the repository
sudo loginctl enable-linger $USER                               # runs without a login too
systemctl --user daemon-reload && systemctl --user enable --now stato-ai
```

## 8. Optional: links for the user

The Documents tool shows where its files are on the host as `~/AI/terminale/…` (`HOME_HOST` in
[server2.json](../shared/macchine/server2.json)). To match it:

```sh
mkdir -p ~/AI
ln -s ~/.local/share/ai/strumenti/home    ~/AI/terminale
ln -s ~/.local/share/ai/open-webui/data/uploads ~/AI/file-della-chat
ln -s ~/.local/share/ai/modelli            ~/AI/modelli
ln -s ~/.local/share/ai                    ~/AI/configurazione
```
