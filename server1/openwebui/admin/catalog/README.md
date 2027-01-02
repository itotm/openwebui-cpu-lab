# server1/openwebui/admin/catalog

<!-- generated: file list of this folder -->

[← up](../README.md)

Image catalogue: models, styles, menu groups, measured times, and the scripts that build the menu, the hover texts, the thumbnails and the three image tools from it.

The code is shared by the two servers: [shared/](../../../../shared/README.md).

| Name | Content |
| --- | --- |
| [update_times.py](update_times.py) | Copies the times measured by thumbnails.py (examples.json, field "secondi") into times.json, rounded to 5 s and written as "45s" or "1m30" |
| [thumbnails.py](thumbnails.py) | Makes the example thumbnails of the image menu and measures the time of each entry |
| [publish.sh](publish.sh) | Builds loader.js from the catalogue (generate_loader.py) and publishes it with custom.css |
| [times.json](times.json) | speeds and image times measured on this server, used in the menu names and descriptions |
