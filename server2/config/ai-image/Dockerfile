# syntax=docker/dockerfile:1

FROM debian:trixie AS base
ENV DEBIAN_FRONTEND=noninteractive LANG=C.UTF-8
RUN apt-get update && apt-get install -y --no-install-recommends \
      build-essential cmake git ca-certificates curl pkg-config unzip xz-utils \
      python3 python3-venv python3-dev libgomp1 libcurl4-openssl-dev \
      tini supervisor procps less nano jq tmux \
    && rm -rf /var/lib/apt/lists/*
RUN useradd -m -u 1000 -s /bin/bash user && mkdir -p /srv/modelli /etc/llama-swap && chown user:user /srv/modelli /etc/llama-swap
USER user
RUN mkdir -p /home/user/src
WORKDIR /home/user/src

FROM base AS ik
ARG IK_COMMIT=30df28a3fa
RUN git clone -q https://github.com/ikawrakow/ik_llama.cpp ik_llama.cpp-30df28a3 \
 && cd ik_llama.cpp-30df28a3 && git checkout -q ${IK_COMMIT} && git rev-parse HEAD > COMMIT \
 && cmake -S . -B build -DCMAKE_BUILD_TYPE=Release -DGGML_NATIVE=ON -DLLAMA_CURL=OFF \
 && nice -n 10 cmake --build build --config Release -j 12 \
      --target llama-server llama-bench llama-sweep-bench llama-cli llama-perplexity \
 && rm -rf .git && find build -name '*.o' -delete

FROM base AS lcpp
ARG LCPP_TAG=b13361
COPY --chown=user:user patch/llamacpp-pr33456-096cffb6-b13361.patch /home/user/src/
RUN git clone -q --depth 1 --branch ${LCPP_TAG} https://github.com/ggml-org/llama.cpp llama.cpp-${LCPP_TAG} \
 && cd llama.cpp-${LCPP_TAG} && git apply ../llamacpp-pr33456-096cffb6-b13361.patch \
 && { git rev-parse HEAD; echo "+ PR #33456 096cffb6"; } > COMMIT \
 && cmake -S . -B build -DCMAKE_BUILD_TYPE=Release -DGGML_NATIVE=ON -DLLAMA_CURL=OFF \
 && nice -n 10 cmake --build build --config Release -j 12 --target llama-server llama-bench llama-cli \
 && rm -rf .git && find build -name '*.o' -delete

FROM base AS janas
ARG JANAS_TAG=v2026.12.16
RUN git clone -q --depth 1 --branch ${JANAS_TAG} https://github.com/prabanta-dev/janas janas \
 && cd janas && git rev-parse HEAD > COMMIT \
 && rm -f tests/test_gpu_selfcheck_cache.c \
 && nice -n 10 ./build.sh release \
 && rm -rf .git

FROM base AS sd
ARG SD_TAG=master-1248-c48ce01
RUN git clone -q https://github.com/leejet/stable-diffusion.cpp stable-diffusion.cpp \
 && cd stable-diffusion.cpp \
 && git checkout -q ${SD_TAG} \
 && git submodule update -q --init --recursive ggml thirdparty/libwebp thirdparty/libwebm \
 && git rev-parse HEAD > COMMIT \
 && cmake -S . -B build -DCMAKE_BUILD_TYPE=Release -DGGML_NATIVE=ON -DGGML_LLAMAFILE=ON -DSD_SERVER_BUILD_FRONTEND=OFF \
 && nice -n 10 cmake --build build --config Release -j 12 --target sd-cli sd-server \
 && find build -name '*.o' -delete && rm -rf .git

FROM base AS sdu
ARG SDU_TAG=master-982-0518b34-u1cffa3d
ARG SDU_SHA256=b9e032c42e26480d3a97654a1a1a05159f5197c4054717f5fed5076c505e11fd
RUN mkdir -p sd-unsloth/${SDU_TAG} && cd sd-unsloth \
 && curl -fsSL -o sdu.zip https://github.com/unslothai/stable-diffusion.cpp/releases/download/${SDU_TAG}/sd-${SDU_TAG}-bin-Linux-Ubuntu-22.04-x86_64.zip \
 && echo "${SDU_SHA256}  sdu.zip" | sha256sum -c - \
 && unzip -q sdu.zip -d ${SDU_TAG} && rm sdu.zip \
 && ln -s "$(dirname "$(find /home/user/src/sd-unsloth/${SDU_TAG} -name sd-server -type f | head -1)")" corrente \
 && chmod +x corrente/sd-server corrente/sd-cli 2>/dev/null; ls -la /home/user/src/sd-unsloth/corrente/

FROM base AS ace
ARG ACE_COMMIT=dea01b490b
RUN git clone -q https://github.com/ServeurpersoCom/acestep.cpp acestep.cpp \
 && cd acestep.cpp && git checkout -q ${ACE_COMMIT} && git submodule update -q --init --recursive && git rev-parse HEAD > COMMIT \
 && cmake -S . -B build -DCMAKE_BUILD_TYPE=Release -DGGML_NATIVE=ON -DGGML_LLAMAFILE=ON -DGGML_BLAS=OFF \
 && nice -n 10 cmake --build build --config Release -j 12 \
 && rm -rf .git .git/modules && find build -name '*.o' -delete

FROM base AS sa3
ARG SA3_COMMIT=2f61cb0f3f
RUN git clone -q https://github.com/betweentwomidnights/sa3.cpp sa3.cpp \
 && cd sa3.cpp && git checkout -q ${SA3_COMMIT} && git submodule update -q --init --recursive && git rev-parse HEAD > COMMIT \
 && cmake -S . -B build -DCMAKE_BUILD_TYPE=Release -DSA3_BUILD_SAT=ON -DGGML_CUDA=OFF -DGGML_NATIVE=ON -DGGML_LLAMAFILE=ON \
 && nice -n 10 cmake --build build --config Release -j 12 \
 && rm -rf .git && find build -name '*.o' -delete

FROM base AS acpp
ARG ACPP_COMMIT=4a41a5df33
RUN git clone -q https://github.com/0xShug0/audio.cpp audio.cpp \
 && cd audio.cpp && git checkout -q ${ACPP_COMMIT} && git submodule update -q --init --recursive && git rev-parse HEAD > COMMIT \
 && nice -n 10 scripts/build_linux.sh --deployment-build --backend cpu --target audiocpp_cli --target audiocpp_server \
 && rm -rf .git && find build -name '*.o' -delete \
 && ln -s linux-cpu-release/bin build/bin && ls -la build/bin/

FROM base AS venv
RUN python3 -m venv /home/user/venv-tts \
 && /home/user/venv-tts/bin/pip install --no-cache-dir numpy scipy loguru onnxruntime piper-tts \
 && /home/user/venv-tts/bin/pip install --no-cache-dir torch --index-url https://download.pytorch.org/whl/cpu \
 && /home/user/venv-tts/bin/pip install --no-cache-dir transformers huggingface_hub \
 && /home/user/venv-tts/bin/pip install --no-cache-dir --no-deps kokoro

FROM base AS finale
ARG LLAMA_SWAP_VER=283
ARG LLAMA_SWAP_SHA256=e67806018b771a6a56fd13513442d235ffc0c50bc05e85c61f1ddb2f6298ecaa
USER root
RUN apt-get update && apt-get install -y --no-install-recommends espeak-ng libespeak-ng1 ffmpeg && rm -rf /var/lib/apt/lists/*
RUN cd /tmp && curl -fsSL -o ls.tgz https://github.com/mostlygeek/llama-swap/releases/download/v${LLAMA_SWAP_VER}/llama-swap_${LLAMA_SWAP_VER}_linux_amd64.tar.gz \
 && echo "${LLAMA_SWAP_SHA256}  ls.tgz" | sha256sum -c - \
 && tar xzf ls.tgz -C /usr/local/bin llama-swap && rm ls.tgz && /usr/local/bin/llama-swap --version
USER user
COPY --from=ik    --chown=user:user /home/user/src/ik_llama.cpp-30df28a3 /home/user/src/ik_llama.cpp-30df28a3
COPY --from=lcpp  --chown=user:user /home/user/src/llama.cpp-b13361       /home/user/src/llama.cpp
COPY --from=janas --chown=user:user /home/user/src/janas                 /home/user/src/janas
COPY --from=sd    --chown=user:user /home/user/src/stable-diffusion.cpp  /home/user/src/stable-diffusion.cpp
COPY --from=sdu   --chown=user:user /home/user/src/sd-unsloth            /home/user/src/sd-unsloth
COPY --from=ace   --chown=user:user /home/user/src/acestep.cpp           /home/user/src/acestep.cpp
COPY --from=sa3   --chown=user:user /home/user/src/sa3.cpp               /home/user/src/sa3.cpp
COPY --from=acpp  --chown=user:user /home/user/src/audio.cpp             /home/user/src/audio.cpp
COPY --from=venv  --chown=user:user /home/user/venv-tts                  /home/user/venv-tts
COPY --chown=user:user voci/ /home/user/voci/
COPY --chown=user:user trascrizione/ /home/user/trascrizione/
COPY supervisord.conf /etc/supervisor/ai.conf
RUN ln -s llama.cpp /home/user/src/llama.cpp-b13361
WORKDIR /home/user
EXPOSE 8080 8085 8086 8088
ENTRYPOINT ["/usr/bin/tini", "--"]
CMD ["/usr/bin/supervisord", "-n", "-c", "/etc/supervisor/ai.conf"]
