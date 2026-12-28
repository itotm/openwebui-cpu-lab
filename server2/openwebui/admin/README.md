# server2/openwebui/admin

<!-- generated: file list of this folder -->

[← up](../README.md)

Scripts that configure Open WebUI through its API (run them in the order given in setup.md).

| Name | Content |
| --- | --- |
| [auto_strumenti.py.modello](auto_strumenti.py.modello) | template of the 🧰 Auto tools filter, installed by funzioni.py: a small model reads the message and switches on the tools it needs |
| [compiti.py](compiti.py) | Open WebUI task model and embedding model |
| [esporta.py.modello](esporta.py.modello) | template of the Export files action, completed by funzioni.py with the shared part of the Documents tool |
| [funzioni.py](funzioni.py) | Open WebUI functions (filters and action) |
| [genera_loader.py](genera_loader.py) | Writes owui/loader.js from owui/loader_modello.js, filling the DESCR (English description of each entry and style of the image menu, with base model, LoRA or prompt only, and largest size in megapixels from massimi.json), DOPPI (groups of the entries that are in more than one group, for the ⧉), ESEMPI (example sentence and thumbnail address), PROGETTI (project styles of the Lettering tool) and SEGNI (tooltip of each symbol) tables from voci_en.py, the llama-swap configuration (only the entries present, as immagini_conn.py) and the thumbnails folder esempi/ (esempi.json and mini/*.webp, served as /static/esempi through compose.yaml) |
| [guida.py](guida.py) | Writes two Open WebUI notes with the in-app guide, created or updated by title |
| [icone_funzioni.json](icone_funzioni.json) | PNG icons (data URIs) of the filters and actions |
| [immagini_conn.py](immagini_conn.py) | Open WebUI image connections aligned with the menu names of voci_en.py |
| [installa_tempi.py](installa_tempi.py) | Installs or updates the global ⏱ Timings filter (id tempi_risposta) in Open WebUI, from owui/filtri/tempi_risposta.py (source in openwebui/functions/), and makes it active and global |
| [lettering.json](lettering.json) | fonts of the Lettering tool with their tags, the tags of the styles, shapes and titles; copied into the fonts folder |
| [lettering_controlla.py](lettering_controlla.py) | Checks lettering.json against the fonts folder: missing files, unknown tags |
| [massimi.json](massimi.json) | largest image size of each model in megapixels, shown in the hover box of the image menu |
| [modelli.py](modelli.py) | Chat models in the Open WebUI menu |
| [owui.py](owui.py) | Small client for the Open WebUI API (http://127.0.0.1:3000), with the admin API key in ~/.local/share/ai/.owui-chiave (never printed) |
| [prompt_compiti.py](prompt_compiti.py) | Italian prompts for the Open WebUI tasks, applied by compiti.py |
| [sito.py](sito.py) | Site-specific values for strumenti.py and funzioni.py |
| [stili_aggiunti.py](stili_aggiunti.py) | More styles with their Italian names; read by voci_en.py after stili_epoche.py |
| [stili_epoche.py](stili_epoche.py) | Styles of art periods and other styles, with their Italian names; read by voci_en.py |
| [stili_flux3.py](stili_flux3.py) | Described FLUX.3 styles, generated from a style list and one description per style (do not edit by hand) |
| [stili_raccolta.py](stili_raccolta.py) | A second collection of described FLUX.3 styles (crafts and materials, ancient and folk art, painters, illustrators, film and print looks), generated from a style list (do not edit by hand); read by voci_en.py after stili_flux3.py |
| [stili_scelte.py](stili_scelte.py) | Choices on the styles of the catalogue, read by voci_en.py |
| [strumenti.py](strumenti.py) | Creates or updates the Open WebUI tools from the files in this folder (Images, Retouch, Lettering, Music, Remix, Sounds, Documents, Web, Books) and the Machine connection to the Open Terminal container `strumenti` |
| [trascrizione_owui.py](trascrizione_owui.py) | switches Open WebUI dictation between the transcription service models and the built-in Whisper |
| [voci_en.py](voci_en.py) | English names, aliases and descriptions (with an icon) of the llama-swap entries, used by modelli.py and immagini_conn.py (Open WebUI menus) and to write names and aliases in the llama-swap configuration |
| [voci_owui.py](voci_owui.py) | Open WebUI text-to-speech settings |
