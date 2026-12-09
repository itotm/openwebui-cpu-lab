#!/usr/bin/env python3
"""Open WebUI image connection aligned with the llama-swap aliases (voci_en.py): model_ids, default model, name."""
import json, sys
sys.path.insert(0, "/home/user/owui")
from owui import api
import voci_en as v

c = api("GET", "/api/v1/images/config")
conn = c["IMAGE_CONNECTIONS"][0]
assert conn["url"].startswith("http://ai-host:8080"), conn["url"]
ids = [a for k, (_, _, a) in v.IMMAGINI.items() if k not in v.SOLO_MODIFICHE]
conn["name"] = "llama-swap (images)"
conn["config"]["model_ids"] = ids
c["IMAGE_GENERATION_DEFAULT_MODEL"] = f"{conn['id']}:{v.IMMAGINI['img-flux2-klein-4b'][2]}"
r = api("POST", "/api/v1/images/config/update", c)
rc = r["IMAGE_CONNECTIONS"][0]
print("predefinito:", r["IMAGE_GENERATION_DEFAULT_MODEL"].split(":", 1)[1])
print("modelli:", len(rc["config"]["model_ids"]), "· chiave conservata:", bool(rc.get("key")))
