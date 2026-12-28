# server2/openwebui/tools

<!-- generated: file list of this folder -->

[← up](../README.md)

Open WebUI tools, as installed.

| Name | Content |
| --- | --- |
| [documenti.py](documenti.py) | Creates documents (PDF, DOCX, ODT, HTML, Markdown, PPTX), spreadsheets (XLSX, ODS, CSV), charts and diagrams (Mermaid, Graphviz, SVG for exact figures) in the strumenti container, with a download panel in the chat. |
| [immagini_sdcpp.py](immagini_sdcpp.py) | Creates and edits images with stable-diffusion.cpp sd-server via llama-swap, with progress, preview and timings in the chat. Replaces the built-in generate_image and edit_image (upscale and background removal: Retouch tool). |
| [libri.py](libri.py) | Translates a whole EPUB book attached to the chat, in the background (hours); tells how far it is and gives the translated EPUB. |
| [musica_acestep.py](musica_acestep.py) | Songs with vocals and music from a text prompt and lyrics, made with ACE-Step 1.5 (acestep.cpp ace-server in the local ai container) or ACE-Music V1 Flash (audio.cpp), and played in the chat (remixes: Remix tool). |
| [remix_acestep.py](remix_acestep.py) | Reworks a song of the conversation or an attached audio file with ACE-Step: remix in a new style, add or extract an instrument part, complete an arrangement; played in the chat. |
| [ritocchi_sdcpp.py](ritocchi_sdcpp.py) | Removes the background of an image, upscales it, repairs faces and hands in photos or turns it into an SVG (models served by llama-swap), with progress and timings in the chat. |
| [scritte_sdcpp.py](scritte_sdcpp.py) | Images with exact words: labelled projects, machines and diagrams with explanations, arrows and their own styles, titles, captions and signs; the scene from any image model, the words typeset or drawn and read back. |
| [suoni_stable_audio.py](suoni_stable_audio.py) | Instrumental music, exact loops, sound effects and mixed audio scenes (no singing) from an English prompt: Stable Audio 3 small/medium (sa3.cpp), Magenta RealTime 3, MOSS-SoundEffect v2 and MiDashengLM-Gen (audio.cpp), all via llama-swap, played in the chat. |
| [web.py](web.py) | Searches the web through a private SearXNG and reads web pages (main text of HTML pages and PDFs), with compact results sized for small context windows. |
