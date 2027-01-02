# server1 — how to replicate

Steps to rebuild this configuration on a Debian 13 machine. Versions are in [software.md](software.md), the layout in
[architecture.md](architecture.md). Paths are the ones used by the configuration files: the AI services run as the
user `user` (home `/home/user`), models are in `/srv/models`, the Open WebUI stack keeps its data under `/srv`.
In every file, `ai-host` is the address of the machine that runs llama-swap, as seen from the Open WebUI containers.

## 1. Base packages

```sh
sudo apt install build-essential cmake git curl ffmpeg python3-venv python3-dev libopenblas-dev
```

## 2. Inference engines

Each engine goes in its own folder under `~/src`, named as in the llama-swap macros.

```sh
mkdir -p ~/src && cd ~/src
J=$(nproc)

# ik_llama.cpp (chat models)
git clone https://github.com/ikawrakow/ik_llama.cpp ik_llama.cpp-8de58eeb9
( cd ik_llama.cpp-8de58eeb9 && git checkout 8de58eeb9 \
  && cmake -B build -DCMAKE_BUILD_TYPE=Release -DGGML_NATIVE=ON \
  && cmake --build build -j $J --target llama-server )

# llama.cpp
git clone --depth 1 --branch v1.2.0 https://github.com/ggml-org/llama.cpp llama.cpp-v1.2.0
( cd llama.cpp-v1.2.0 \
  && cmake -B build -DCMAKE_BUILD_TYPE=Release -DGGML_NATIVE=ON -DGGML_LLAMAFILE=ON -DBUILD_SHARED_LIBS=ON -DLLAMA_CURL=OFF \
  && cmake --build build -j $J --target llama-server )

# llama.cpp with the Unlimited-SVG patch published next to the model (/srv/models must already hold it)
git clone --depth 1 --branch v1.1.1 https://github.com/ggml-org/llama.cpp llama.cpp-v1.1.1-svg
( cd llama.cpp-v1.1.1-svg && git apply /srv/models/llm/unlimited-svg/xylolabs/llama.cpp-unlimited-svg.patch \
  && cmake -B build -DCMAKE_BUILD_TYPE=Release -DGGML_NATIVE=ON && cmake --build build -j $J --target llama-server )

# stable-diffusion.cpp (leejet)
git clone --recursive https://github.com/leejet/stable-diffusion.cpp stable-diffusion.cpp-1350
( cd stable-diffusion.cpp-1350 && git checkout f8259ea && git submodule update --init --recursive \
  && cmake -B build -DCMAKE_BUILD_TYPE=Release -DGGML_NATIVE=ON -DGGML_LLAMAFILE=ON -DSD_WEBM=ON -DSD_WEBP=ON -DSD_SERVER_BUILD_FRONTEND=OFF \
  && cmake --build build -j $J )

# stable-diffusion.cpp, Unsloth build (prebuilt)
T=master-982-0518b34-ua1f8282; Z=sd-$T-bin-Linux-Ubuntu-22.04-x86_64.zip
mkdir -p sd-unsloth/$T && cd sd-unsloth/$T
curl -fLO "https://github.com/unslothai/stable-diffusion.cpp/releases/download/$T/$Z"
echo "33dccd06427d9b717d74f8cd47974919b51409ccc4df9f2569f95a951123d79d  $Z" | sha256sum -c
python3 -c "import zipfile,sys; zipfile.ZipFile(sys.argv[1]).extractall(sys.argv[2])" $Z ${Z%.zip}
chmod +x ${Z%.zip}/sd-*      # sd-server must end up in ${Z%.zip}/sd-server
cd ~/src

# sa3.cpp
git clone --recursive https://github.com/betweentwomidnights/sa3.cpp.git sa3.cpp-5e04b64
( cd sa3.cpp-5e04b64 && git checkout 5e04b64 && git submodule update --init --recursive \
  && cmake -B build -DCMAKE_BUILD_TYPE=Release -DGGML_NATIVE=ON -DGGML_LLAMAFILE=ON -DBUILD_SHARED_LIBS=ON -DSA3_BUILD_TOOLS=ON -DSA3_BUILD_SAT=ON \
  && cmake --build build -j $J )

# audio.cpp, for the sound entries, the voice service and the transcription service
git clone --recursive https://github.com/0xShug0/audio.cpp audio.cpp-cc24933d
( cd audio.cpp-cc24933d && git checkout cc24933d && git submodule update --init --recursive \
  && cmake -B build -DCMAKE_BUILD_TYPE=Release -DGGML_NATIVE=ON -DGGML_LLAMAFILE=ON -DAUDIOCPP_DEPLOYMENT_BUILD=ON \
       -DAUDIOCPP_MODEL_SET=full -DAUDIOCPP_STATIC_ESPEAK=ON -DAUDIOCPP_VERSION=main-cc24933d \
  && cmake --build build -j $J )

# acestep.cpp (ace-server)
git clone --recursive https://github.com/ServeurpersoCom/acestep.cpp acestep.cpp-dea01b4-dreamvae
( cd acestep.cpp-dea01b4-dreamvae && git checkout dea01b4 && git submodule update --init --recursive \
  && git apply /path/to/openwebui-cpu-lab/server1/scripts/acestep-dreamvae-threads.patch \
  && cmake -B build -DCMAKE_BUILD_TYPE=Release -DGGML_NATIVE=ON -DGGML_LLAMAFILE=ON -DGGML_BLAS=OFF \
  && cmake --build build -j $J )
```

Janas (without our own changes, which are not published: leave out `JANAS_HEAD1` and `JANAS_HEAD1_DRAFT`): clone its [repository](https://github.com/prabanta-dev/janas) in `~/src/janas-v2026.12.28`, check out `v2026.12.28`
and run `./build.sh release build`, so that `bin/x86_64-linux/janas-server` exists. The same
folder has `gguf2jns`, `jns_planes` and `jns_check`, used to convert the uncensored Qwen3.6 and Swift Qwen4, and
`hf2jns_vision`, for the image encoder of Gemma 4 ([models.md](models.md#converted-quantized-or-modified-locally)).
After a conversion, start the entry once and run the Janas calibration (`POST /janas/calibration` on the port of
`janas-server`, about 30 s; `GET` on the same path shows when it has finished): it chooses the threads of each phase
for that model on this machine.

llama-swap: download the v286 Linux amd64 binary from its
[releases](https://github.com/mostlygeek/llama-swap/releases), check it against the published sha256 and install it as
`/usr/local/bin/llama-swap`.

## 3. Models

Create `/srv/models` (readable by `user`) and download every file listed in [models.tsv](models.tsv) to
`/srv/models/<path>` from the origin in the fourth column. Then check them:

```sh
awk -F'\t' 'NR > 1 && $3 != "" {print $3 "  /srv/models/" $1}' models.tsv | sha256sum -c --quiet
```

The few files made locally (Q4_0 image models, the Janas files, one corrected LoRA, the Blues and Reggae adapters) are
described at the top of [models.md](models.md).

## 4. Python services

The services come from [shared/](../shared/README.md): write the values of the machine in
[server1.json](../shared/machines/server1.json) (paths, addresses, threads, time zone), then build and check the files. `"LANGUAGE"` is the language of everything the user reads and writes: `"it"` or `"en"`
([details](../shared/README.md#language)).

```sh
( cd ../shared && python3 build.py server1 && python3 prove/run.py --machine server1 )    # the tests need pydantic, aiohttp, fastapi, pillow, numpy, pyyaml

python3 -m venv ~/venv-tts    && ~/venv-tts/bin/pip install kokoro==0.7.16 piper-tts==1.8.0 \
    torch==2.15.0+cpu --extra-index-url https://download.pytorch.org/whl/cpu transformers==5.24.1 onnxruntime==1.32.0 soundfile==0.14.0
python3 -m venv ~/venv-faces  && ~/venv-faces/bin/pip install insightface==0.7.3 onnxruntime==1.32.0 pillow==13.0.0
python3 -m venv ~/venv-background && ~/venv-background/bin/pip install rembg==2.0.88 onnxruntime==1.32.0 pillow
python3 -m venv ~/ai-queue/venv && ~/ai-queue/venv/bin/pip install aiohttp==3.14.5 PyYAML==6.0.5
python3 -m venv ~/venv-stems  && ~/venv-stems/bin/pip install demucs==4.1.0 \
    torch==2.15.0+cpu torchaudio==2.11.1+cpu --extra-index-url https://download.pytorch.org/whl/cpu

mkdir -p ~/voices ~/transcription ~/face-service ~/utility-service
AI=../shared/output/server1/ai
cp $AI/voices/voice_server.py services/voices/audiocpp.json ~/voices/
cp $AI/transcription/transcription_server.py services/transcription/audiocpp.json ~/transcription/
cp $AI/ai-queue/ai_queue.py ~/ai-queue/
cp $AI/utility-service/*.py ~/utility-service/
cp $AI/face-service/face_service.py ~/face-service/
```

## 5. llama-swap and the services (systemd)

```sh
sudo install -d /etc/llama-swap /etc/llama
sudo cp config/llama-swap/config.yaml /etc/llama-swap/config.yaml
echo "LLAMA_API_KEY=$(openssl rand -hex 32)" | sudo tee /etc/llama/llama-swap.env > /dev/null
sudo chmod 600 /etc/llama/llama-swap.env
sudo cp config/systemd/{llama-swap,ai-queue,ace-server,voices,transcription}.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now llama-swap ai-queue ace-server voices transcription
curl -s -H "Authorization: Bearer <llama-swap key>" http://localhost:8080/v1/models | head
```

`ai-queue` is the queue: it answers on port 8080 and passes the requests on to llama-swap on 127.0.0.1:8081
([one heavy job at a time](architecture.md#one-heavy-job-at-a-time)). Without it, start llama-swap with `--listen 0.0.0.0:8080`.

The first start loads four models (Gemma 4 26B, E4B and E2B, Qwen3-VL 4B); the others load at the first request. ace-server reads its
adapters when it starts: restart it after adding one.

## 6. Open WebUI stack

```sh
sudo install -d -o $USER /srv/open-webui/stack /srv/open-webui/data /srv/open-webui/examples /srv/open-webui/status /srv/open-terminal/home /srv/searxng/config /srv/searxng/cache
cp config/open-webui/compose.yaml /srv/open-webui/stack/
cp ../shared/output/server1/owui/custom.css /srv/open-webui/
touch /srv/open-webui/loader.js      # section 7 writes it; without the file the engine would mount a folder in its place
cp config/open-webui/searxng/settings.yml /srv/searxng/config/     # then set server.secret_key
sed -i 's|<TIMEZONE>|Etc/UTC|' /srv/open-webui/stack/compose.yaml    # your time zone

# the same LLAMA_API_KEY as llama-swap, and a new key for Open Terminal
printf 'LLAMA_API_KEY=%s\nTERMINAL_API_KEY=%s\n' "<llama-swap key>" "$(openssl rand -hex 32)" > /srv/open-webui/stack/.env
chmod 600 /srv/open-webui/stack/.env

cp ../shared/output/server1/terminal/documents/convert.py config/open-webui/open-terminal/documents/     # the document converter
docker build -t localhost/open-terminal-custom:0.19.3-5 config/open-webui/open-terminal
cd /srv/open-webui/stack && docker compose up -d
```

The commands are written for Docker; the scripts call the engine named by `CONTAINERS` and `PYTHON_PILLOW` in
[server1.json](../shared/machines/server1.json), `podman` here: put `docker` there if you use it, and in `CGROUP_CONTAINER` its path.

`/srv/open-webui/examples` holds the thumbnails that `loader.js` shows beside image models and styles; it can stay empty, and
[thumbnails.py](openwebui/admin/catalog/thumbnails.py) makes them. The fonts of the Lettering tool
([list](software.md#fonts-of-the-lettering-tool)) go in `/srv/open-webui/data/fonts`;
[check_lettering.py](../shared/common/catalog/check_lettering.py) checks `lettering.json` and copies it there. Open WebUI creates its session key in `data/.webui_secret_key` at the first start (`WEBUI_SECRET_KEY_FILE`)
and keeps logins valid for 52 weeks (`JWT_EXPIRES_IN`).

The status icon needs its service, which runs as the user (no root). Its addresses, the stack `.env` with the key and the cgroup of the
containers are values of [server1.json](../shared/machines/server1.json); without the service the icon does not appear and nothing else changes.

```sh
mkdir -p ~/owui/status ~/.config/systemd/user
cp ../shared/output/server1/owui/status/ai_status.py ~/owui/status/ && cp config/systemd/ai-status.service ~/.config/systemd/user/
sudo loginctl enable-linger $USER
systemctl --user daemon-reload && systemctl --user enable --now ai-status
```

Replace `ai-host` in `compose.yaml` with the real address before the first start. List in
`CORS_ALLOW_ORIGIN` every address you open Open WebUI from, separated by `;`. Open `http://<server>:3000` and
create the admin account.

## 7. Open WebUI configuration (through the API)

1. In *Admin Panel → Settings → General* enable API keys; in *Settings → Account* create an API key and save it in
   `~/.owui-key` (mode 600) on the machine that runs the scripts.
2. The user that runs the scripts needs read access to the stack `.env` and permission to run `docker exec`.
3. Copy the files built in section 4 into one folder, `~/owui`, with those that only this server has:

   ```sh
   mkdir -p ~/owui && cp -r ../shared/output/server1/owui/. ~/owui/ && cp -r openwebui/admin/. ~/owui/
   cp config/llama-swap/config.yaml ~/owui/catalog/config.yaml
   ls /srv/models/images/lora > ~/owui/catalog/lora.txt      # styles without their LoRA file are left out
   ```

   `image_tools.py` writes Images, Retouch and Lettering from one source; Music and Remix are both written by `build.py`. A
   change is made in [shared/common](../shared/README.md), then the files are built again.

4. Run, in this order, from `~/owui`:

   | Script | What it sets |
   |---|---|
   | `python3 owui.py backup` | a copy of the database and the current settings, before any change |
   | `python3 catalog/image_tools.py catalog/lora.txt` | writes the three image tools and `catalog/image-valves.json`, which `site_settings.py` needs |
   | `python3 tools.py` | the ten tools, with their valves |
   | `python3 functions.py` | 🧰 Auto tools, the Images filter (Image button), the switches 🪄 Retouch, 🔤 Lettering, 📄 Documents and 🌐 Web, current-time filter, Translator filter, "Export files" action |
   | `python3 filters/install_response_times.py` | the ⏱ Timings filter |
   | `python3 models.py` | chat model cards: names, descriptions, tags, capabilities, context, default model, order, system prompt, reasoning selector; hidden card of the task model |
   | `python3 catalog/alias_config.py --apply --catalog-only` | writes in the llama-swap configuration the names of the image menu in your language and with your times; then copy the file where llama-swap reads it |
   | `python3 catalog/connections.py` | the image connections: one per group of the image-model menu, and the default model |
   | `bash catalog/publish.sh` | `loader.js` with the hover texts, published with `custom.css` (it uses `podman`: replace it with `docker` if needed) |
   | `python3 tasks.py` | task model (Gemma 4 E2B) with its title, follow-up and tag prompts, embedding model (EmbeddingGemma 2) |
   | `python3 voices_owui.py` | text-to-speech: voice service, model `voices`, default voice |

5. Optional: [tool_guide.py](../shared/common/guides/tool_guide.py) (the built copy is in `uscita/server1/owui/`) writes the in-app tool guide from the tools'
   valves; it runs inside the open-webui container and its output is pasted into a Note.

6. In *Admin Panel → Settings → Images* set the size to `768x768`: a 4:3 image comes out at 880×672.

### Times and thumbnails of the image menu

The times in the menu names are part of the llama-swap aliases, so they change together:

1. [thumbnails.py](openwebui/admin/catalog/thumbnails.py) (where llama-swap runs) makes one image per entry at the area
   of 768×768, saves the thumbnails and writes the seconds in `examples.json`; the whole menu takes most of a day.
2. [update_times.py](openwebui/admin/catalog/update_times.py) `examples.json` copies the seconds into `times.json`.
3. Write the aliases given by `image_catalog.alias_voce(entry)` into the `img-*` entries of the llama-swap
   configuration and copy the file again to `~/owui/catalog/config.yaml`.
4. Run again `image_tools.py`, `tools.py`, `connections.py` and `publish.sh`.

Every script can be run again: it updates what already exists.
