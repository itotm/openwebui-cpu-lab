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
ARG IK_COMMIT=acb18b1da8
RUN git clone -q https://github.com/ikawrakow/ik_llama.cpp ik_llama.cpp-acb18b1d \
 && cd ik_llama.cpp-acb18b1d && git checkout -q ${IK_COMMIT} && git rev-parse HEAD > COMMIT \
 && cmake -S . -B build -DCMAKE_BUILD_TYPE=Release -DGGML_NATIVE=ON -DLLAMA_CURL=OFF \
 && nice -n 10 cmake --build build --config Release -j 12 \
      --target llama-server llama-bench llama-sweep-bench llama-cli llama-perplexity \
 && rm -rf .git && find build -name '*.o' -delete

FROM base AS lcpp
ARG LCPP_TAG=b13068
RUN git clone -q --depth 1 --branch ${LCPP_TAG} https://github.com/ggml-org/llama.cpp llama.cpp-${LCPP_TAG} \
 && cd llama.cpp-${LCPP_TAG} && git rev-parse HEAD > COMMIT \
 && cmake -S . -B build -DCMAKE_BUILD_TYPE=Release -DGGML_NATIVE=ON -DLLAMA_CURL=OFF \
 && nice -n 10 cmake --build build --config Release -j 12 --target llama-server llama-bench llama-cli \
 && rm -rf .git && find build -name '*.o' -delete

FROM base AS sd
ARG SD_TAG_VECCHIO=master-1106-532d2c1
ARG SD_TAG=master-1204-682da3a
RUN git clone -q https://github.com/leejet/stable-diffusion.cpp stable-diffusion.cpp \
 && cd stable-diffusion.cpp \
 && git checkout -q ${SD_TAG_VECCHIO} \
 && git submodule update -q --init --recursive ggml $(ls -d thirdparty/libwebp thirdparty/libwebm 2>/dev/null) \
 && cmake -S . -B build-1106 -DCMAKE_BUILD_TYPE=Release -DGGML_NATIVE=ON -DGGML_LLAMAFILE=ON -DSD_SERVER_BUILD_FRONTEND=OFF \
 && nice -n 10 cmake --build build-1106 --config Release -j 12 --target sd-server \
 && find build-1106 -name '*.o' -delete \
 && git checkout -q ${SD_TAG} \
 && git submodule update -q --init --recursive ggml thirdparty/libwebp thirdparty/libwebm \
 && git rev-parse HEAD > COMMIT \
 && cmake -S . -B build -DCMAKE_BUILD_TYPE=Release -DGGML_NATIVE=ON -DGGML_LLAMAFILE=ON -DSD_SERVER_BUILD_FRONTEND=OFF \
 && nice -n 10 cmake --build build --config Release -j 12 --target sd-cli sd-server \
 && find build -name '*.o' -delete && rm -rf .git

FROM base AS sdu
ARG SDU_TAG=master-982-0518b34-uda39ff6
ARG SDU_SHA256=1fd461129fa422bcfd0bf4c5ca85475c4cc7882a73e7d0201c3243392d12560d
RUN mkdir -p sd-unsloth/${SDU_TAG} && cd sd-unsloth \
 && curl -fsSL -o sdu.zip https://github.com/unslothai/stable-diffusion.cpp/releases/download/${SDU_TAG}/sd-${SDU_TAG}-bin-Linux-Ubuntu-22.04-x86_64.zip \
 && echo "${SDU_SHA256}  sdu.zip" | sha256sum -c - \
 && unzip -q sdu.zip -d ${SDU_TAG} && rm sdu.zip \
 && ln -s "$(dirname "$(find /home/user/src/sd-unsloth/${SDU_TAG} -name sd-server -type f | head -1)")" corrente \
 && chmod +x corrente/sd-server corrente/sd-cli 2>/dev/null; ls -la /home/user/src/sd-unsloth/corrente/

FROM base AS ace
ARG ACE_COMMIT=973517b
RUN git clone -q https://github.com/ServeurpersoCom/acestep.cpp acestep.cpp \
 && cd acestep.cpp && git checkout -q ${ACE_COMMIT} && git submodule update -q --init --recursive && git rev-parse HEAD > COMMIT \
 && cmake -S . -B build -DCMAKE_BUILD_TYPE=Release -DGGML_NATIVE=ON -DGGML_LLAMAFILE=ON -DGGML_BLAS=OFF \
 && nice -n 10 cmake --build build --config Release -j 12 \
 && rm -rf .git .git/modules && find build -name '*.o' -delete

FROM base AS sa3
ARG SA3_COMMIT=v0.2.8
RUN git clone -q https://github.com/betweentwomidnights/sa3.cpp sa3.cpp \
 && cd sa3.cpp && git checkout -q ${SA3_COMMIT} && git submodule update -q --init --recursive && git rev-parse HEAD > COMMIT \
 && cmake -S . -B build -DCMAKE_BUILD_TYPE=Release -DSA3_BUILD_SAT=ON -DGGML_CUDA=OFF -DGGML_NATIVE=ON -DGGML_LLAMAFILE=ON \
 && nice -n 10 cmake --build build --config Release -j 12 \
 && rm -rf .git && find build -name '*.o' -delete

FROM base AS acpp
ARG ACPP_COMMIT=v0.9.7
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
ARG LLAMA_SWAP_VER=280
ARG LLAMA_SWAP_SHA256=6aa9d1b4bd0d650bf766aaf80ec8c1b8a96f334b7463ab71828ddd5207b7c9b8
USER root
RUN apt-get update && apt-get install -y --no-install-recommends espeak-ng libespeak-ng1 && rm -rf /var/lib/apt/lists/*
RUN cd /tmp && curl -fsSL -o ls.tgz https://github.com/mostlygeek/llama-swap/releases/download/v${LLAMA_SWAP_VER}/llama-swap_${LLAMA_SWAP_VER}_linux_amd64.tar.gz \
 && echo "${LLAMA_SWAP_SHA256}  ls.tgz" | sha256sum -c - \
 && tar xzf ls.tgz -C /usr/local/bin llama-swap && rm ls.tgz && /usr/local/bin/llama-swap --version
USER user
COPY --from=ik    --chown=user:user /home/user/src/ik_llama.cpp-acb18b1d /home/user/src/ik_llama.cpp-acb18b1d
COPY --from=lcpp  --chown=user:user /home/user/src/llama.cpp-b13068       /home/user/src/llama.cpp
COPY --from=sd    --chown=user:user /home/user/src/stable-diffusion.cpp  /home/user/src/stable-diffusion.cpp
COPY --from=sdu   --chown=user:user /home/user/src/sd-unsloth            /home/user/src/sd-unsloth
COPY --from=ace   --chown=user:user /home/user/src/acestep.cpp           /home/user/src/acestep.cpp
COPY --from=sa3   --chown=user:user /home/user/src/sa3.cpp               /home/user/src/sa3.cpp
COPY --from=acpp  --chown=user:user /home/user/src/audio.cpp             /home/user/src/audio.cpp
COPY --from=venv  --chown=user:user /home/user/venv-tts                  /home/user/venv-tts
COPY --chown=user:user voci/ /home/user/voci/
COPY supervisord.conf /etc/supervisor/ai.conf
RUN ln -s llama.cpp /home/user/src/llama.cpp-b13068
WORKDIR /home/user
EXPOSE 8080 8085 8086
ENTRYPOINT ["/usr/bin/tini", "--"]
CMD ["/usr/bin/supervisord", "-n", "-c", "/etc/supervisor/ai.conf"]
