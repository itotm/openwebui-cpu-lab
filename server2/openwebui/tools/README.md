# server2/openwebui/tools

<!-- generated: file list of this folder -->

[← up](../README.md)

Open WebUI tools, as installed.

| Name | Content |
| --- | --- |
| [documenti.py](documenti.py) | Creates documents (PDF, DOCX, ODT, HTML, Markdown, PPTX), spreadsheets (XLSX, ODS, CSV), charts and diagrams (Mermaid, Graphviz) in the strumenti container, with a download panel in the chat. |
| [immagini_sdcpp.py](immagini_sdcpp.py) | Creates and edits images with stable-diffusion.cpp sd-server via llama-swap, with progress, preview and timings in the chat. Replaces the built-in generate_image and edit_image (upscale and background removal: Retouch tool). |
| [musica_acestep.py](musica_acestep.py) | Songs with vocals and music from a text prompt and lyrics, made with ACE-Step 1.5 (acestep.cpp ace-server in the local ai container) and played in the chat; remixes, adds or extracts parts of a song of the conversation. |
| [ritocchi_sdcpp.py](ritocchi_sdcpp.py) | Removes the background of an image, upscales it or turns it into an SVG (models served by llama-swap), with progress and timings in the chat. |
| [suoni_stable_audio.py](suoni_stable_audio.py) | Instrumental music, exact loops, sound effects and mixed audio scenes (no singing) from an English prompt: Stable Audio 3 small/medium (sa3.cpp), Magenta RealTime 2, MOSS-SoundEffect v2 and MiDashengLM-Gen (audio.cpp), all via llama-swap, played in the chat. |
| [web.py](web.py) | Searches the web through a private SearXNG and reads web pages (main text of HTML pages and PDFs), with compact results sized for small context windows. |
