# server1/openwebui/functions

<!-- generated: file list of this folder -->

[← up](../README.md)

Open WebUI functions installed from their own file.

| Name | Content |
| --- | --- |
| [filtro_traduzione.py](filtro_traduzione.py) | Prepares the request for the Hy-MT translator: to Italian, to English if the text is Italian, or to the language named at the start ("in French: ..."). |
| [tempi_risposta.py](tempi_risposta.py) | Shows above every chat answer how long it took, from send to the end: model loading, choice of the tools (Auto tools), waiting, prompt reading, thinking, tools, reading of the tool results, answer, tokens per second measured by the engine, draft acceptance, context used. Long answers also send an ntfy notification. |
