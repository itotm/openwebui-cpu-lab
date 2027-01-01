# server1/config/open-webui/open-terminal/documenti

<!-- generated: file list of this folder -->

[← up](../README.md)

Converter of the Documents tool, copied to `/opt/documenti` in the Open Terminal image.

The converter itself is shared by the two servers: [convertitore.py](../../../../../shared/comune/servizi/convertitore.py), built as `converti.py`; the
[setup](../../../../setup.md) puts it next to these files before the image is built.

| Name | Content |
| --- | --- |
| [icone.py](icone.py) | Icone PNG 64x64 delle emoji (Noto Color Emoji) per filtri e azioni di Open WebUI |
| [mermaid.json](mermaid.json) | Mermaid settings of the converter (labels without HTML, wider wrapping) |
| [puppeteer.json](puppeteer.json) | Chromium settings used by mermaid-cli |
| [stile.css](stile.css) | style sheet of the HTML and PDF documents |
