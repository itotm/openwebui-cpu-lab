#!/bin/bash
# Builds loader.js from the catalogue (generate_loader.py) and publishes it with custom.css: the mounted file is used at the
# next start of the container, the copy in the static folder is served at once (reload the page).
set -eu
C=$HOME/owui/catalog; S=/srv/open-webui
python3 $C/generate_loader.py
cp $C/loader.js $S/loader.js
podman cp $S/loader.js open-webui:/app/backend/open_webui/static/loader.js
podman cp $S/custom.css open-webui:/app/backend/open_webui/static/custom.css
echo "loader.js and custom.css published $(date '+%F %T')"
