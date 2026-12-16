FROM ghcr.io/open-webui/open-terminal:0.19.3
USER root
RUN apt-get update && apt-get install -y --no-install-recommends \
      graphviz plantuml librsvg2-bin fonts-liberation2 fonts-noto-core fonts-dejavu \
 && rm -rf /var/lib/apt/lists/*
RUN pip install --no-cache-dir odfpy==1.4.1
ENV PUPPETEER_SKIP_DOWNLOAD=1
RUN npm install -g @mermaid-js/mermaid-cli@12.2.0 chart.js@4.6.3 \
 && printf "{\"executablePath\":\"/usr/bin/chromium\",\"args\":[\"--no-sandbox\"]}\n" > /etc/puppeteer.json \
 && npm cache clean --force \
 && test -f /usr/lib/node_modules/chart.js/dist/chart.umd.min.js
COPY documenti/ /opt/documenti/
RUN chmod 755 /opt/documenti/converti.py /opt/documenti/icone.py \
 && python3 -m py_compile /opt/documenti/converti.py /opt/documenti/icone.py
COPY nascondi_funzioni.py /tmp/nascondi_funzioni.py
RUN cat /tmp/nascondi_funzioni.py >> /usr/local/lib/python3.12/site-packages/open_terminal/main.py && rm /tmp/nascondi_funzioni.py \
 && OPEN_TERMINAL_API_KEY=prova python3 -c "from open_terminal.main import app; s=str(app.openapi()); assert 'run_command' in s and 'grep_search' not in s; print('schema ok')"
COPY descrizioni_corte.py /tmp/descrizioni_corte.py
RUN cat /tmp/descrizioni_corte.py >> /usr/local/lib/python3.12/site-packages/open_terminal/main.py && rm /tmp/descrizioni_corte.py \
 && OPEN_TERMINAL_API_KEY=prova python3 -c "from open_terminal.main import app; s=str(app.openapi()); assert 'List files and directories at a path.' in s and 'Return a structured listing' not in s; print('descrizioni ok')"
USER user
