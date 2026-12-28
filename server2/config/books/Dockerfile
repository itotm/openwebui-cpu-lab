# 📚 Books: traduttore di EPUB in sottofondo (github.com/itotm/calibre-novel-translator, cartella server/), senza calibre.
# In container perché vuole Python ≥3.13 con pip (sull'host manca python3-venv) e scrive nella cartella dei dati di Open WebUI.
FROM python:3.13-slim
ARG COMMIT=574cd5c2aa7f0c7f0f1b29891a61210a5789b09b
RUN apt-get update && apt-get install -y --no-install-recommends git ca-certificates && rm -rf /var/lib/apt/lists/* \
 && git clone -q https://github.com/itotm/calibre-novel-translator /opt/calibre-novel-translator \
 && cd /opt/calibre-novel-translator && git checkout -q ${COMMIT} && rm -rf .git \
 && pip install --no-cache-dir -r server/requirements.txt
CMD ["python", "-B", "-u", "/opt/calibre-novel-translator/server/service.py", "--config", "/config.json"]
