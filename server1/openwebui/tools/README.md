# server1/openwebui/tools

<!-- generated: file list of this folder -->

[← up](../README.md)

Open WebUI tools, as installed.

| Name | Content |
| --- | --- |
| [documenti.py](documenti.py) | Creates documents (PDF, DOCX, ODT, HTML, Markdown, PPTX), spreadsheets (XLSX, ODS, CSV), charts and diagrams (Mermaid, Graphviz, SVG for exact figures) in the Open Terminal container, with a download panel in the chat. Switched on with the 📄 Documents toggle. |
| [immagini_sdcpp.py](immagini_sdcpp.py) | Creates and edits images with stable-diffusion.cpp sd-server via llama-swap, with progress, preview and timings in the chat. Replaces the built-in generate_image and edit_image (upscale and background removal: Retouch tool). |
| [musica_acestep.py](musica_acestep.py) | Songs with vocals and music from a text prompt and lyrics, made with ACE-Step 1.5 (acestep.cpp ace-server on server1) or ACE-Music V1 Flash (audio.cpp), and played in the chat (remix, cover, repaint, extend and track separation: 🎛️ Remix tool). |
| [remix_acestep.py](remix_acestep.py) | Reworks a song of the chat or an attached audio file with ACE-Step: remix in a new style, cover, repaint or extend a part, and separates vocals and instruments (Demucs); played in the chat. Generated from the Music tool by ~/owui/remix.py. |
| [ritocchi_sdcpp.py](ritocchi_sdcpp.py) | Removes the background of an image, upscales it, extends it beyond its borders, repairs faces and hands in photos or turns it into an SVG (models served by llama-swap), with progress and timings in the chat. |
| [scritte_sdcpp.py](scritte_sdcpp.py) | Images with exact words: labelled projects, machines and diagrams with explanations, arrows and their own styles, titles, captions and signs; the scene from any image model, the words typeset or drawn and read back. |
| [suoni_stable_audio.py](suoni_stable_audio.py) | Instrumental music, exact loops, sound effects and mixed audio scenes (no singing) from an English prompt: Stable Audio 3 small/medium (sa3.cpp), Magenta RealTime 3, MOSS-SoundEffect v2 and MiDashengLM-Gen (audio.cpp), all via llama-swap, played in the chat. |
| [video_sdcpp.py](video_sdcpp.py) | Short videos (with audio when the model supports it) from text, from a start (and end) image or with reference people and objects, made with stable-diffusion.cpp sd-server via llama-swap; progress, preview and timings in the chat. |
| [visi_photomaker.py](visi_photomaker.py) | New images with the face of a person taken from 1–4 of their photos in the conversation (PhotoMaker on SDXL, sd-server via llama-swap). Progress and timings in the chat. |
| [web.py](web.py) | Searches the web through a private SearXNG and reads web pages (main text of HTML pages and PDFs), with compact results sized for small context windows. |
