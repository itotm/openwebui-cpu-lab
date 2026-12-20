# server1/openwebui/admin

<!-- generated: file list of this folder -->

[← up](../README.md)

Scripts that configure Open WebUI through its API (run them in the order given in setup.md).

| Name | Content |
| --- | --- |
| [catalogo/](catalogo/README.md) | Image catalogue: models, styles, menu groups, measured times, and the scripts that build the menu, the hover texts, the thumbnails and the three image tools from it |
| [auto_strumenti.py.modello](auto_strumenti.py.modello) | template of the 🧰 Auto tools filter, installed by funzioni.py: a small model reads the message and switches on the tools it needs |
| [compiti.py](compiti.py) | Open WebUI task model and embedding model |
| [domande.txt](domande.txt) | Italian prompt for the follow-up questions, applied by compiti.py |
| [esporta.py](esporta.py) | Saves the code blocks of this message as files (Mermaid and Graphviz as SVG, PNG and source; charts as HTML, SVG, PNG; SVG, HTML, code) plus the message as Markdown and PDF, with a download panel. |
| [esporta.py.modello](esporta.py.modello) | template of the Export files action, completed by funzioni.py with the shared part of the Documents tool |
| [funzioni.py](funzioni.py) | Open WebUI functions (filters and action) |
| [guida_strumenti.py](guida_strumenti.py) | Writes the in-app note "Guida agli strumenti" from the Open WebUI tools |
| [icone_funzioni.json](icone_funzioni.json) | PNG icons (data URIs) of the filters and actions |
| [installa_tempi.py](installa_tempi.py) | Installs or updates the global ⏱ Timings filter (id tempi_risposta) in Open WebUI, from ~/owui/filtri/tempi_risposta.py (source in openwebui/functions/), and makes it active and global |
| [modelli.py](modelli.py) | Chat models in the Open WebUI menu |
| [owui.py](owui.py) | Small client for the Open WebUI API, with the admin API key in ~/.owui-chiave (never printed) |
| [remix.py](remix.py) | Writes the two Open WebUI song tools from the full Music source (musica_acestep-<version>.py, all methods public), so the code stays one |
| [sito.py](sito.py) | Site-specific values for strumenti.py and funzioni.py |
| [strumenti.py](strumenti.py) | Creates or updates the Open WebUI tools from the files in ~/owui |
| [tag.txt](tag.txt) | Italian prompt for the chat tags, applied by compiti.py |
| [titolo.txt](titolo.txt) | Italian prompt for the chat titles, applied by compiti.py |
| [trascrizione_owui.py](trascrizione_owui.py) | switches Open WebUI dictation between the transcription service models and the built-in Whisper |
| [voci_en.py](voci_en.py) | English names, descriptions and tags of the llama-swap entries, used by modelli.py (Open WebUI model menu) |
| [voci_owui.py](voci_owui.py) | Open WebUI text-to-speech settings |
