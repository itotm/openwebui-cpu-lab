# server1/openwebui/admin/catalogo

<!-- generated: file list of this folder -->

[← up](../README.md)

Image catalogue: models, styles, menu groups, measured times, and the scripts that build the menu, the hover texts, the thumbnails and the three image tools from it.

| Name | Content |
| --- | --- |
| [originali/](originali/README.md) | Source of the three image tools |
| [aggiorna_tempi.py](aggiorna_tempi.py) | Copies the times measured by miniature.py (esempi.json, field "secondi") into tempi.json, rounded to 5 s and written as "45s" or "1m30" |
| [catalogo_immagini.py](catalogo_immagini.py) | Catalogue of the image menu |
| [connessioni.py](connessioni.py) | Open WebUI image connections from the catalogue |
| [genera_loader.py](genera_loader.py) | Writes loader.js from loader_modello.js, filling the tables DESCR (description of each entry and style of the image menu, with base model, LoRA or prompt only, and largest size in megapixels from massimi.json), DOPPI (groups of the entries that are in more than one group, for the ⧉), ESEMPI (example sentence and thumbnail address) and SEGNI (tooltip of each symbol) from the catalogue, config.yaml and lora.txt (only the entries and styles present) |
| [icone_valvole.py](icone_valvole.py) | Icons and Italian labels of the valves of the Open WebUI image tools, so that they are easy to recognise in Chat Controls → Valves |
| [lettering.json](lettering.json) | Lettering: tags of the 65 fonts and of the 522 image styles, ways of drawing titles, shapes of the letters (names and tags in Italian) |
| [lettering_controlla.py](lettering_controlla.py) | Checks lettering.json, measures new fonts and publishes it in the font folder of Open WebUI, where the tool reads it again by itself |
| [loader_modello.js](loader_modello.js) | template of loader.js: genera_loader.py fills in the tables of descriptions, groups and examples |
| [massimi.json](massimi.json) | largest image size of each model in megapixels, shown in the hover box of the image menu |
| [miniature.py](miniature.py) | Makes the example thumbnails of the image menu and measures the time of each entry |
| [pubblica.sh](pubblica.sh) | Builds loader.js from the catalogue (genera_loader.py) and publishes it with custom.css |
| [stili_aggiunti.py](stili_aggiunti.py) | More styles with their Italian names; read by catalogo_immagini.py after stili_epoche.py |
| [stili_epoche.py](stili_epoche.py) | Styles of art periods and other styles, with their Italian names; read by catalogo_immagini.py |
| [stili_flux3.py](stili_flux3.py) | Described FLUX.3 styles, generated from a style list and one description per style (do not edit by hand) |
| [stili_raccolta.py](stili_raccolta.py) | A second collection of described FLUX.3 styles (crafts and materials, ancient and folk art, painters, illustrators, film and print looks), generated from a style list (do not edit by hand); read by catalogo_immagini.py after stili_flux3.py |
| [stili_scelte.py](stili_scelte.py) | Choices on the styles of the catalogue, read by catalogo_immagini.py |
| [strumenti_immagini.py](strumenti_immagini.py) | Writes the three image tools of Open WebUI from one source, originali/openwebui-tool-immagini_sdcpp.py |
| [tempi.json](tempi.json) | speeds and image times measured on this server, used in the menu names and descriptions |
