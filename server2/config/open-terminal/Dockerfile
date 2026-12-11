# syntax=docker/dockerfile:1
FROM ghcr.io/open-webui/open-terminal:0.19.0
USER root
RUN apt-get update && apt-get install -y --no-install-recommends graphviz librsvg2-bin fonts-liberation2 \
 && rm -rf /var/lib/apt/lists/*
RUN pip install --no-cache-dir odfpy==1.4.1
ENV PUPPETEER_SKIP_DOWNLOAD=true
RUN npm install -g @mermaid-js/mermaid-cli@12.2.0 chart.js@4.6.3 && npm cache clean --force \
 && test -f /usr/lib/node_modules/chart.js/dist/chart.umd.min.js
COPY documenti/ /opt/documenti/
RUN chmod 755 /opt/documenti/converti.py /opt/documenti/icone.py && python3 -m py_compile /opt/documenti/converti.py /opt/documenti/icone.py
USER user
