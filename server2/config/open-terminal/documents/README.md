# server2/config/open-terminal/documents

<!-- generated: file list of this folder -->

[← up](../README.md)

Converter of the Documents tool, copied to `/opt/documents` in the Open Terminal image.

The converter itself is shared by the two servers: [converter.py](../../../../shared/common/services/converter.py), built as `convert.py`; the
[setup](../../../setup.md) puts it next to these files before the image is built.

| Name | Content |
| --- | --- |
| [icons.py](icons.py) | 64x64 PNG icons of emoji (Noto Color Emoji) for Open WebUI filters and actions |
| [mermaid.json](mermaid.json) | Mermaid settings of the converter (labels without HTML, wider wrapping) |
| [puppeteer.json](puppeteer.json) | Chromium settings used by mermaid-cli |
| [style.css](style.css) | style sheet of the HTML and PDF documents |
