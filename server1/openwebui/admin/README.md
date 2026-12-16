# server1/openwebui/admin

<!-- generated: file list of this folder -->

[← up](../README.md)

Scripts that configure Open WebUI through its API (run them in the order given in setup.md).

| Name | Content |
| --- | --- |
| [__pycache__/](__pycache__/README.md) |  |
| [compiti.py](compiti.py) | Open WebUI task model and embedding model |
| [domande.txt](domande.txt) |  |
| [esporta.py](esporta.py) | Saves the code blocks of this message as files (Mermaid and Graphviz as SVG, PNG and source; charts as HTML, SVG, PNG; SVG, HTML, code) plus the message as Markdown and PDF, with a download panel. |
| [esporta.py.modello](esporta.py.modello) | template of the Export files action, completed by funzioni.py with the shared part of the Documents tool |
| [etichette.py](etichette.py) | _ETICHETTE of the Images tool |
| [funzioni.py](funzioni.py) | Open WebUI functions (filters and action) |
| [guida_strumenti.py](guida_strumenti.py) | Writes the in-app note "Guida agli strumenti" from the Open WebUI tools |
| [icone_funzioni.json](icone_funzioni.json) | PNG icons (data URIs) of the filters and actions |
| [immagini_conn.py](immagini_conn.py) | Open WebUI image connection aligned with the llama-swap aliases (voci_en.py) |
| [immagini_gruppi.py](immagini_gruppi.py) | Open WebUI image-model menu split into groups by use (menu_v25.py) |
| [installa_tempi.py](installa_tempi.py) | Installs or updates the global ⏱ Timings filter (id tempi_risposta) in Open WebUI, from ~/owui/filtri/tempi_risposta.py (source in openwebui/functions/), and makes it active and global |
| [menu_v25.py](menu_v25.py) | Image-model menu of Open WebUI |
| [modelli.py](modelli.py) | Chat models in the Open WebUI menu |
| [nomi_it.py](nomi_it.py) | Italian names of the Open WebUI Image menu (the chat is in Italian) |
| [owui.py](owui.py) | Small client for the Open WebUI API, with the admin API key in ~/.owui-chiave (never printed) |
| [remix.py](remix.py) | Writes the two Open WebUI song tools from the full Music source (musica_acestep-<version>.py, all methods public), so the code stays one |
| [ritocchi.py](ritocchi.py) | Writes the two Open WebUI image tools from the full Images source (immagini_sd_cpp-<version>.py, all methods public), so the code stays one |
| [sito.py](sito.py) | Site-specific values for strumenti.py and funzioni.py |
| [strumenti.py](strumenti.py) | Creates or updates the Open WebUI tools from the files in ~/owui |
| [tag.txt](tag.txt) |  |
| [titolo.txt](titolo.txt) |  |
| [trascrizione_owui.py](trascrizione_owui.py) | switches Open WebUI dictation between the transcription service models and the built-in Whisper |
| [voci_en.py](voci_en.py) | English names, aliases and descriptions of the llama-swap entries, used by modelli.py (Open WebUI model menu) and to write the aliases in the llama-swap configuration |
| [voci_owui.py](voci_owui.py) | Open WebUI text-to-speech settings |
