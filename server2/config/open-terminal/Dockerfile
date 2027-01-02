# syntax=docker/dockerfile:1
# Image "open-terminal-documents": Open Terminal (official sandbox of Open WebUI) with graphviz, mermaid-cli, odfpy and the
# converter of the tool "📄 Documents" (/opt/documents); 8 functions hidden from the model and shorter descriptions.
# Open Terminal already has pandoc, LibreOffice headless, weasyprint, python-docx/pptx, openpyxl, matplotlib, plotly, chromium.
# Packages are installed here and not with OPEN_TERMINAL_*_PACKAGES, which would install them again at every start (and the
# container has no internet: internal Docker network "terminal").
FROM ghcr.io/open-webui/open-terminal:0.19.3
USER root
RUN apt-get update && apt-get install -y --no-install-recommends graphviz librsvg2-bin fonts-liberation2 \
 && rm -rf /var/lib/apt/lists/*
RUN pip install --no-cache-dir odfpy==1.4.1
ENV PUPPETEER_SKIP_DOWNLOAD=true
RUN npm install -g @mermaid-js/mermaid-cli@12.2.0 chart.js@4.6.3 && npm cache clean --force \
 && test -f /usr/lib/node_modules/chart.js/dist/chart.umd.min.js
COPY documents/ /opt/documents/
RUN chmod 755 /opt/documents/convert.py /opt/documents/icons.py \
 && python3 -m py_compile /opt/documents/convert.py /opt/documents/icons.py
COPY hide_functions.py /tmp/hide_functions.py
RUN cat /tmp/hide_functions.py >> /usr/local/lib/python3.12/site-packages/open_terminal/main.py && rm /tmp/hide_functions.py \
 && OPEN_TERMINAL_API_KEY=test python3 -c "from open_terminal.main import app; s=str(app.openapi()); assert 'run_command' in s and 'grep_search' not in s; print('schema ok')"
COPY short_descriptions.py /tmp/short_descriptions.py
RUN cat /tmp/short_descriptions.py >> /usr/local/lib/python3.12/site-packages/open_terminal/main.py && rm /tmp/short_descriptions.py \
 && OPEN_TERMINAL_API_KEY=test python3 -c "from open_terminal.main import app; s=str(app.openapi()); assert 'List files and directories at a path.' in s and 'Return a structured listing' not in s; print('descriptions ok')"
USER user
