# server2/openwebui/admin

<!-- generated: file list of this folder -->

[← up](../README.md)

Scripts that configure Open WebUI through its API (run them in the order given in setup.md).

| Name | Content |
| --- | --- |
| [compiti.py](compiti.py) | Open WebUI task model and embedding model |
| [esporta.py.modello](esporta.py.modello) | template of the Export files action, completed by funzioni.py with the shared part of the Documents tool |
| [funzioni.py](funzioni.py) | Open WebUI functions (filters and action) |
| [guida.py](guida.py) | Writes two Open WebUI notes with the in-app guide, created or updated by title |
| [icone_funzioni.json](icone_funzioni.json) | PNG icons (data URIs) of the filters and actions |
| [immagini_conn.py](immagini_conn.py) | Open WebUI image connections aligned with the menu names of voci_en.py |
| [installa_tempi.py](installa_tempi.py) | Installs or updates the global ⏱ Timings filter (id tempi_risposta) in Open WebUI, from owui/filtri/tempi_risposta.py (source in openwebui/functions/), and makes it active and global |
| [modelli.py](modelli.py) | Chat models in the Open WebUI menu |
| [owui.py](owui.py) | Small client for the Open WebUI API (http://127.0.0.1:3000), with the admin API key in ~/.local/share/ai/.owui-chiave (never printed) |
| [sito.py](sito.py) | Site-specific values for strumenti.py and funzioni.py |
| [strumenti.py](strumenti.py) | Creates or updates the Open WebUI tools from the files in this folder (Images, Retouch, Music, Sounds, Documents, Web) and the Machine connection to the Open Terminal container `strumenti` |
| [voci_en.py](voci_en.py) | English names, aliases and descriptions (with an icon) of the llama-swap entries, used by modelli.py and immagini_conn.py (Open WebUI menus) and to write names and aliases in the llama-swap configuration |
| [voci_owui.py](voci_owui.py) | Open WebUI text-to-speech settings |
