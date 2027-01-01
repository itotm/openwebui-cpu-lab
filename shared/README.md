# shared

[← back to the repository](../README.md)

The code of the two servers, in **one copy**: Open WebUI tools, functions and admin scripts, image catalogue, page script and
style sheet, small services. The code never asks which machine it runs on: everything that differs is a value in
[macchine/server1.json](macchine/server1.json) and [macchine/server2.json](macchine/server2.json).

## Build

```bash
python3 costruisci.py server1            # writes the files of server1 in uscita/server1/
python3 verifica.py server1              # checks them without models and without network (about 20 s)
python3 confronta.py server1 FOLDER      # compares them with the files in use, read only
```

For another machine copy one of the two JSON files, change the values and build with its name.

```mermaid
flowchart LR
    C["comune/<br/>one source"] --> B["costruisci.py"]
    M["macchine/&lt;machine&gt;.json<br/>values and list of files"] --> B
    B --> U["uscita/&lt;machine&gt;/<br/>files to install"]
    U --> G["on the machine: strumenti_immagini.py,<br/>genera_loader.py, strumenti.py, funzioni.py"]
```

- `"valori"`: `@@NAME@@` in a source becomes the value. A text goes in as it is, anything else (numbers, lists, tables) as a Python
  constant. Paths, addresses, threads, container engine, times shown in the menus, folder names of the music adapters, tools a machine
  does not have.
- `"file"`: output path → source. server2 has no Video and no Faces, so its list is two files shorter: that is the only difference.
- `#[[se remix]]` is the only block allowed: Music and Remix are two Open WebUI tools written from the same source, equal on every
  machine. A block tied to a machine, a missing value or an unused one stops the build.
- `verifica.py` builds each machine with the values of the other one and checks that every common file comes out identical, byte for byte.

## Content

| Folder | Content |
| --- | --- |
| [comune/strumenti/](comune/strumenti) | Open WebUI tools. [immagini_sdcpp.py](comune/strumenti/immagini_sdcpp.py) is the one source of Images, Retouch and Lettering, split by [strumenti_immagini.py](comune/strumenti/strumenti_immagini.py) with the icons of [icone.py](comune/strumenti/icone.py); [musica_acestep.py](comune/strumenti/musica_acestep.py) is Music and Remix; [suoni_stable_audio.py](comune/strumenti/suoni_stable_audio.py) Sounds, [video_sdcpp.py](comune/strumenti/video_sdcpp.py) Video, [visi_photomaker.py](comune/strumenti/visi_photomaker.py) Faces |
| [comune/owui/](comune/owui) | The other tools ([documenti.py](comune/owui/documenti.py), [web.py](comune/owui/web.py), [libri.py](comune/owui/libri.py)), the ⏱ Timings and Translator filters, 🧰 Auto tools, the Export files action, and the scripts that configure Open WebUI through its API: [sito.py](comune/owui/sito.py) lists tools and toggles, [strumenti.py](comune/owui/strumenti.py) and [funzioni.py](comune/owui/funzioni.py) install them, [modelli.py](comune/owui/modelli.py) and [voci_chat.py](comune/owui/voci_chat.py) are the chat models, [compiti.py](comune/owui/compiti.py) the task model |
| [comune/catalogo/](comune/catalogo) | Image catalogue: [catalogo_immagini.py](comune/catalogo/catalogo_immagini.py) (models, menu groups, words of the messages), the styles in `stili_*.py`, [lettering.json](comune/catalogo/lettering.json) (fonts of each style), [genera_loader.py](comune/catalogo/genera_loader.py) with the page script [loader_modello.js](comune/catalogo/loader_modello.js), [custom.css](comune/catalogo/custom.css), [connessioni.py](comune/catalogo/connessioni.py) (one Open WebUI connection per menu group) |
| [comune/servizi/](comune/servizi) | [coda.py](comune/servizi/coda.py) queue in front of llama-swap, [stato_ai.py](comune/servizi/stato_ai.py) status bar data, [voci_server.py](comune/servizi/voci_server.py) text-to-speech, [trascrizione_server.py](comune/servizi/trascrizione_server.py) dictation, [sfondo_server.py](comune/servizi/sfondo_server.py) background removal, [servizio_utilita.py](comune/servizi/servizio_utilita.py) track separation |
| [comune/prove/](comune/prove) | Common parts of the tests: test server, queue of the test jobs, port check |

## Rules of the tools

- **A preference wins.** What is chosen in the preferences of a tool (Images, Lettering, Music, Remix, Sounds, Video) is always used; then
  comes what the message asks for. For an image or lettering style, with neither of the two, a window offers the entries that fit. The chat model can
  propose the entries of the window, it never picks the style itself.
- **The chat model knows the preferences.** Auto tools (0.5.0) reads those of the tools it switches on and writes one line per parameter:
  already set, so leave it empty even if the message asks for something else; or free, so pass it only if the message asks for it. For Images
  and Lettering the lines go at the end of the last message, in the automatic note these tools remove before reading it; for the others in the
  system prompt. In the system prompt Gemma 4 26B still passed the style named in the message, at the end of the message it did not.
- **A tool repairs what it can** instead of sending the call back to the chat model: on a CPU a second call costs minutes.
- An orange ⚙️ next to the “+” of the chat box shows which tools have a preference that is not the default.
- Lettering writes in a neutral tone unless the message asks for another.
- The chat model is asked for a precise description of the scene or of the music, of what is seen or heard, not of the style.
- The styles are described without a subject, so that the subject of the message is the only one in the picture. Each was
  checked by drawing a red bicycle: 150 descriptions that added people, animals or objects were rewritten ([test](../server2/tests/README.md#styles-without-a-subject)).
- The status bar is an ⓘ in the corner: the summary is its tooltip, a click opens the details.

The catalogue has 554 styles, the same on both servers. [stili_definitivi.py](comune/catalogo/stili_definitivi.py) is applied last and has the
final word on each: the model it runs on (280 on Fibo 2.0, 267 on FLUX.3 klein, 7 on other models), the description, the styles left out and the
names kept as synonyms.
