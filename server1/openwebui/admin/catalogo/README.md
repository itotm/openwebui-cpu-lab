# server1/openwebui/admin/catalogo

<!-- generated: file list of this folder -->

[← up](../README.md)

Image catalogue: models, styles, menu groups, measured times, and the scripts that build the menu, the hover texts, the thumbnails and the three image tools from it.

The code is shared by the two servers: [shared/](../../../../shared/README.md).

| Name | Content |
| --- | --- |
| [aggiorna_tempi.py](aggiorna_tempi.py) | Copies the times measured by miniature.py (esempi.json, field "secondi") into tempi.json, rounded to 5 s and written as "45s" or "1m30" |
| [miniature.py](miniature.py) | Makes the example thumbnails of the image menu and measures the time of each entry |
| [pubblica.sh](pubblica.sh) | Builds loader.js from the catalogue (genera_loader.py) and publishes it with custom.css |
| [tempi.json](tempi.json) | speeds and image times measured on this server, used in the menu names and descriptions |
