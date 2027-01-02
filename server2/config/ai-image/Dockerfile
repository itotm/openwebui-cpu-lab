
# Image «local-ai»: every engine compiled for this CPU, so it does not run on other processors.
FROM debian:trixie AS base
ENV DEBIAN_FRONTEND=noninteractive LANG=C.UTF-8
RUN apt-get update && apt-get install -y --no-install-recommends \
      build-essential cmake git ca-certificates curl pkg-config unzip xz-utils \
      python3 python3-venv python3-dev libgomp1 libcurl4-openssl-dev \
      tini supervisor procps less nano jq tmux \
    && rm -rf /var/lib/apt/lists/*
RUN useradd -m -u 1000 -s /bin/bash user && mkdir -p /srv/models /etc/llama-swap && chown user:user /srv/models /etc/llama-swap
USER user
RUN mkdir -p /home/user/src
WORKDIR /home/user/src

# chat: ik_llama.cpp
FROM base AS ik
ARG IK_COMMIT=8de58eeb9
RUN git clone -q https://github.com/ikawrakow/ik_llama.cpp ik_llama.cpp \
 && cd ik_llama.cpp && git checkout -q ${IK_COMMIT} && git rev-parse HEAD > COMMIT \
 && cmake -S . -B build -DCMAKE_BUILD_TYPE=Release -DGGML_NATIVE=ON -DLLAMA_CURL=OFF \
 && nice -n 10 cmake --build build --config Release -j 12 \
      --target llama-server llama-bench llama-sweep-bench llama-cli llama-perplexity \
 && rm -rf .git && find build -name '*.o' -delete
# official llama.cpp with PR #33456 (Unlimited-SVG)
FROM base AS lcpp
ARG LCPP_TAG=b13361
COPY --chown=user:user patch/llamacpp-pr33456-096cffb6-b13361.patch /home/user/src/
RUN git clone -q --depth 1 --branch ${LCPP_TAG} https://github.com/ggml-org/llama.cpp llama.cpp-${LCPP_TAG} \
 && cd llama.cpp-${LCPP_TAG} && git apply ../llamacpp-pr33456-096cffb6-b13361.patch \
 && { git rev-parse HEAD; echo "+ PR #33456 096cffb6"; } > COMMIT \
 && cmake -S . -B build -DCMAKE_BUILD_TYPE=Release -DGGML_NATIVE=ON -DLLAMA_CURL=OFF \
 && nice -n 10 cmake --build build --config Release -j 12 --target llama-server llama-bench llama-cli \
 && rm -rf .git && find build -name '*.o' -delete
# Janas with two local patches: encoded pictures kept in memory, free memory read right inside a container
FROM base AS janas
ARG JANAS_TAG=v2026.12.28
COPY --chown=user:user patch/janas-v2026.12.28-picture-cache.patch patch/janas-v2026.12.28-container-memory.patch /home/user/src/
RUN git clone -q --depth 1 --branch ${JANAS_TAG} https://github.com/prabanta-dev/janas janas \
 && cd janas && git apply ../janas-v2026.12.28-picture-cache.patch && git apply ../janas-v2026.12.28-container-memory.patch \
 && { git rev-parse HEAD; echo "+ local changes"; } > COMMIT \
 && rm -f tests/test_gpu_selfcheck_*.c \
 && nice -n 10 ./build.sh release \
 && rm -rf .git
# pictures: stable-diffusion.cpp of leejet, without its web page
FROM base AS sd
ARG SD_TAG=master-1350-f8259ea
RUN git clone -q https://github.com/leejet/stable-diffusion.cpp stable-diffusion.cpp \
 && cd stable-diffusion.cpp \
 && git checkout -q ${SD_TAG} \
 && git submodule update -q --init --recursive ggml thirdparty/libwebp thirdparty/libwebm \
 && git rev-parse HEAD > COMMIT \
 && cmake -S . -B build -DCMAKE_BUILD_TYPE=Release -DGGML_NATIVE=ON -DGGML_LLAMAFILE=ON -DSD_SERVER_BUILD_FRONTEND=OFF \
 && nice -n 10 cmake --build build --config Release -j 12 --target sd-cli sd-server \
 && find build -name '*.o' -delete && rm -rf .git
# pictures: prebuilt CPU version of the Unsloth fork, picks the variant for the processor at start
FROM base AS sdu
ARG SDU_TAG=master-982-0518b34-ua1f8282
ARG SDU_SHA256=33dccd06427d9b717d74f8cd47974919b51409ccc4df9f2569f95a951123d79d
RUN mkdir -p sd-unsloth/${SDU_TAG} && cd sd-unsloth \
 && curl -fsSL -o sdu.zip https://github.com/unslothai/stable-diffusion.cpp/releases/download/${SDU_TAG}/sd-${SDU_TAG}-bin-Linux-Ubuntu-22.04-x86_64.zip \
 && echo "${SDU_SHA256}  sdu.zip" | sha256sum -c - \
 && unzip -q sdu.zip -d ${SDU_TAG} && rm sdu.zip \
 && ln -s "$(dirname "$(find /home/user/src/sd-unsloth/${SDU_TAG} -name sd-server -type f | head -1)")" current \
 && chmod +x current/sd-server current/sd-cli 2>/dev/null; ls -la /home/user/src/sd-unsloth/current/
# songs: acestep.cpp with the DreamVAE decoder and the number of threads from ACE_THREADS (empty = one per core)
FROM base AS ace
ARG ACE_COMMIT=dea01b490b
COPY --chown=user:user patch/acestep-dreamvae-threads.patch /home/user/src/
RUN git clone -q https://github.com/ServeurpersoCom/acestep.cpp acestep.cpp \
 && cd acestep.cpp && git checkout -q ${ACE_COMMIT} && git submodule update -q --init --recursive \
 && git apply ../acestep-dreamvae-threads.patch && { git rev-parse HEAD; echo "+ DreamVAE, ACE_THREADS"; } > COMMIT \
 && cmake -S . -B build -DCMAKE_BUILD_TYPE=Release -DGGML_NATIVE=ON -DGGML_LLAMAFILE=ON -DGGML_BLAS=OFF \
 && nice -n 10 cmake --build build --config Release -j 12 \
 && rm -rf .git .git/modules && find build -name '*.o' -delete
# sounds: sa3.cpp (Stable Audio 3)
FROM base AS sa3
ARG SA3_COMMIT=5e04b64
RUN git clone -q https://github.com/betweentwomidnights/sa3.cpp sa3.cpp \
 && cd sa3.cpp && git checkout -q ${SA3_COMMIT} && git submodule update -q --init --recursive && git rev-parse HEAD > COMMIT \
 && cmake -S . -B build -DCMAKE_BUILD_TYPE=Release -DSA3_BUILD_SAT=ON -DGGML_CUDA=OFF -DGGML_NATIVE=ON -DGGML_LLAMAFILE=ON \
 && nice -n 10 cmake --build build --config Release -j 12 \
 && rm -rf .git && find build -name '*.o' -delete

# sounds and voices: audio.cpp
FROM base AS acpp
ARG ACPP_COMMIT=cc24933d
RUN git clone -q https://github.com/0xShug0/audio.cpp audio.cpp \
 && cd audio.cpp && git checkout -q ${ACPP_COMMIT} && git submodule update -q --init --recursive && git rev-parse HEAD > COMMIT \
 && nice -n 10 scripts/build_linux.sh --deployment-build --backend cpu --target audiocpp_cli --target audiocpp_server \
 && rm -rf .git && find build -name '*.o' -delete \
 && ln -s linux-cpu-release/bin build/bin && ls -la build/bin/
# Python of the voice service (Canora needs torch, Piper onnxruntime), versions fixed in voices/requirements.txt
FROM base AS venv
COPY --chown=user:user voices/requirements.txt /home/user/requirements.txt
RUN python3 -m venv /home/user/venv-tts \
 && /home/user/venv-tts/bin/pip install --no-cache-dir torch==2.16.0 --index-url https://download.pytorch.org/whl/cpu \
 && /home/user/venv-tts/bin/pip install --no-cache-dir -r /home/user/requirements.txt \
 && /home/user/venv-tts/bin/pip install --no-cache-dir --no-deps kokoro==0.7.16

# separate tracks: services/utility_service.py --mode tracks
FROM base AS stems
RUN python3 -m venv /home/user/venv-stems \
 && /home/user/venv-stems/bin/pip install --no-cache-dir torch==2.15.0 torchaudio==2.11.1 --index-url https://download.pytorch.org/whl/cpu \
 && /home/user/venv-stems/bin/pip install --no-cache-dir numpy==2.5.5 demucs==4.1.0 \
 && /home/user/venv-stems/bin/python -c "import demucs.pretrained, demucs.apply"
# the queue in front of llama-swap
FROM base AS queue
RUN python3 -m venv /home/user/venv-queue && /home/user/venv-queue/bin/pip install --no-cache-dir aiohttp==3.14.5 PyYAML==6.0.5

# ---------- final image ----------
FROM base AS final
ARG LLAMA_SWAP_VER=288
ARG LLAMA_SWAP_SHA256=47a18a16de6b7dec4b7d53c9918a45af0f77c8382abe1752e92932817d998518
USER root
RUN apt-get update && apt-get install -y --no-install-recommends espeak-ng libespeak-ng1 ffmpeg && rm -rf /var/lib/apt/lists/*
RUN cd /tmp && curl -fsSL -o ls.tgz https://github.com/mostlygeek/llama-swap/releases/download/v${LLAMA_SWAP_VER}/llama-swap_${LLAMA_SWAP_VER}_linux_amd64.tar.gz \
 && echo "${LLAMA_SWAP_SHA256}  ls.tgz" | sha256sum -c - \
 && tar xzf ls.tgz -C /usr/local/bin llama-swap && rm ls.tgz && /usr/local/bin/llama-swap --version
USER user
COPY --from=ik    --chown=user:user /home/user/src/ik_llama.cpp /home/user/src/ik_llama.cpp
COPY --from=lcpp  --chown=user:user /home/user/src/llama.cpp-b13361       /home/user/src/llama.cpp
COPY --from=janas --chown=user:user /home/user/src/janas                 /home/user/src/janas
COPY --from=sd    --chown=user:user /home/user/src/stable-diffusion.cpp  /home/user/src/stable-diffusion.cpp
COPY --from=sdu   --chown=user:user /home/user/src/sd-unsloth            /home/user/src/sd-unsloth
COPY --from=ace   --chown=user:user /home/user/src/acestep.cpp           /home/user/src/acestep.cpp
COPY --from=sa3   --chown=user:user /home/user/src/sa3.cpp               /home/user/src/sa3.cpp
COPY --from=acpp  --chown=user:user /home/user/src/audio.cpp             /home/user/src/audio.cpp
COPY --from=venv  --chown=user:user /home/user/venv-tts                  /home/user/venv-tts
COPY --from=stems --chown=user:user /home/user/venv-stems                /home/user/venv-stems
COPY --chown=user:user voices/ /home/user/voices/
COPY --chown=user:user transcription/ /home/user/transcription/
COPY --from=queue --chown=user:user /home/user/venv-queue                 /home/user/venv-queue
COPY --chown=user:user ai-queue/ /home/user/ai-queue/
COPY supervisord.conf /etc/supervisor/ai.conf
RUN ln -s llama.cpp /home/user/src/llama.cpp-b13361
WORKDIR /home/user
EXPOSE 8080 8085 8086 8088
ENTRYPOINT ["/usr/bin/tini", "--"]
CMD ["/usr/bin/supervisord", "-n", "-c", "/etc/supervisor/ai.conf"]
