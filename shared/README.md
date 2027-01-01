# shared

[← back to the repository](../README.md)

The code of the two servers, in **one copy**: Open WebUI tools, functions and admin scripts, image catalogue, page script and
style sheet, small services. The code never asks which machine it runs on: everything that differs is a value in
[macchine/server1.json](macchine/server1.json) and [macchine/server2.json](macchine/server2.json).

## Build

```bash
python3 costruisci.py server1                     # writes the files of server1 in uscita/server1/
python3 costruisci.py server1 --lingua en         # the same in English, whatever the configuration says
python3 prove/prova.py --macchina server1         # checks them without models and without network (about 30 s)
python3 aggiorna.py server1                       # on the server: what would change; --apply installs, --ripristina COPY goes back
python3 confronta.py server1 FOLDER               # differences with the files in use, read only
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
- `"file"`: output path → source. server2 has no Video and no Faces, and each machine has its own in-app guide: these are the only differences.
- `#[[se remix]]` is the only block allowed: Music and Remix are two Open WebUI tools written from the same source, equal on every
  machine. A block tied to a machine, a missing value or an unused one stops the build.
- `aggiorna.py` copies only the files that changed, keeps the previous ones in `~/copie-versione-unica`, runs only the scripts that use them and
  does not restart services: it says which ones to restart. With host and container apart, run it on both.

## Language

`"LINGUA"` in the file of the machine is `"it"` or `"en"`. Everything the user reads or writes is in two files with the same keys,
[it.json](comune/lingue/it.json) and [en.json](comune/lingue/en.json); styles are in `stili.it.json` and `stili.en.json`, voices in `voci.it.json` and
`voci.en.json`. The sources contain only markers, and the builder puts the text in their place:

| In the source | In the built file |
| --- | --- |
| `"⟦section.key⟧"` | the text, as a Python constant |
| `f"⟦section.key\|name=expression⟧"` | an f-string: `{name}` in the text becomes the expression |
| `⟦!section.key⟧` | the plain text, for pages, style sheets and docstrings |
| `⟦#name⟧` | the whole `name.<language>.json`, as a Python constant |

- The two languages are symmetric: also the words recognised in a message (sizes, positions, durations, "draft", "without a box") are in these files.
- Instructions to the models are in English in both, except chat titles and tags, which follow the language.
- Internal names and comments are in Italian: they never reach the user.
- A third language is a copy of the three files with the values translated; `prove/prova.py lingue` lists what is missing.
- On a new machine, or after changing language, run `alias_config.py --apply --solo-catalogo`: the Image menu asks llama-swap for models by the names
  of the catalogue, so its configuration must have the same ones.

## Tests

```bash
python3 prove/prova.py                                        # all the parts that need no server
python3 prove/prova.py script lettering                       # only some
bash prove/su.sh HOST PYTHON installa                         # on another computer, over ssh
python3 prove/prova.py server --macchina server1              # on the server, read only
python3 prove/prova.py modelli --macchina server1             # on the server: short questions to the real models
```

| Part | What it checks | Time |
| --- | --- | --- |
| `lingue` | same keys and fields in the two languages, regular expressions, no Italian left in the English build, output equal to the saved one | 4 s |
| `script` | every file compiles, no machine named in the code, and what the tools understand from a message, names and errors of the document converter and of the face service, in both languages ([casi.json](prove/casi.json)) | 2 s |
| `lettering` | a whole project and a sign with fake models and a fake picture: author and titles, words, box, colours, reread words, draft, preferences | 12 s |
| `installa` | every installation script against a fake Open WebUI, twice: things of the user stay, the second run changes nothing, the Image menu only offers names that llama-swap has | 12 s |
| `server` | llama-swap configuration and model files, services, installed files, tools, functions, model cards and connections of Open WebUI | 1 s |
| `modelli` | one sum and two tool calls for each chat model, one with a shape and a size together; for the helpers the real questions of Auto tools, Lettering, titles, vision; embeddings, voice and dictation | 7 min |

Messages are in the language of the first machine; `PROVE_LINGUA=en` changes it. A new phrase a tool should understand goes in `casi.json` first.

`modelli` draws no picture. Do not test a vision model with a line of large black text on plain white: Qwen3-VL 4B misreads it when the sides are
multiples of 32 (so the picture is not resized), on two engines, while it reads 48 drawn titles exactly as it did a week before. The same is
reported for Qwen3.6, also with the reference implementation ([llama.cpp #29970](https://github.com/ggml-org/llama.cpp/issues/29970)).

## Updating a machine built before the two languages

1. Add `"LINGUA": "it"` (or `"en"`) to `"valori"` in the file of the machine, and take the `"file"` list from the one of the same kind here: the eight
   `stili_*.py` are gone, `stili.json`, `stili_testi.json` and `alias_config.py` are new. `"DOVE"` can be a text or `{"it": …, "en": …}`.
2. Scripts of your own that import the catalogue: `catalogo_immagini._o.RINOMINATI` and `catalogo_immagini._FINALE` no longer exist. Old names are in
   `PRIMA` (`{name now: name before}`): `{before: now for now, before in catalogo_immagini.PRIMA.items()}` replaces both.
3. Build, run the tests, then `python3 aggiorna.py MACHINE` and, if the list is right, `--apply`. In Italian menus, preferences and answers stay as they were.
4. Restart the voice and dictation services when convenient. The old `stili_*.py` in the folder of the scripts can be deleted.

## Content

| Folder | Content |
| --- | --- |
| [comune/strumenti/](comune/strumenti) | Open WebUI tools. [immagini_sdcpp.py](comune/strumenti/immagini_sdcpp.py) is the one source of Images, Retouch and Lettering, split by [strumenti_immagini.py](comune/strumenti/strumenti_immagini.py) with the icons of [icone.py](comune/strumenti/icone.py); [musica_acestep.py](comune/strumenti/musica_acestep.py) is Music and Remix; [suoni_stable_audio.py](comune/strumenti/suoni_stable_audio.py) Sounds, [video_sdcpp.py](comune/strumenti/video_sdcpp.py) Video, [visi_photomaker.py](comune/strumenti/visi_photomaker.py) Faces |
| [comune/owui/](comune/owui) | The other tools ([documenti.py](comune/owui/documenti.py), [web.py](comune/owui/web.py), [libri.py](comune/owui/libri.py)), the ⏱ Timings and Translator filters, 🧰 Auto tools, the Export files action, and the scripts that configure Open WebUI through its API: [sito.py](comune/owui/sito.py) lists tools and toggles, [strumenti.py](comune/owui/strumenti.py) and [funzioni.py](comune/owui/funzioni.py) install them, [modelli.py](comune/owui/modelli.py) and [voci_chat.py](comune/owui/voci_chat.py) are the chat models, [compiti.py](comune/owui/compiti.py) the task model |
| [comune/catalogo/](comune/catalogo) | Image catalogue: [catalogo_immagini.py](comune/catalogo/catalogo_immagini.py) (models, menu groups, words of the messages), the styles in [stili.json](comune/catalogo/stili.json), [lettering.json](comune/catalogo/lettering.json) (fonts of each style), [genera_loader.py](comune/catalogo/genera_loader.py) with the page script [loader_modello.js](comune/catalogo/loader_modello.js), [custom.css](comune/catalogo/custom.css), [connessioni.py](comune/catalogo/connessioni.py) (one Open WebUI connection per menu group) |
| [comune/servizi/](comune/servizi) | [coda.py](comune/servizi/coda.py) queue in front of llama-swap, [stato_ai.py](comune/servizi/stato_ai.py) status bar data, [voci_server.py](comune/servizi/voci_server.py) text-to-speech, [trascrizione_server.py](comune/servizi/trascrizione_server.py) dictation, [sfondo_server.py](comune/servizi/sfondo_server.py) background removal, [servizio_utilita.py](comune/servizi/servizio_utilita.py) track separation, [volti.py](comune/servizi/volti.py) face service, [convertitore.py](comune/servizi/convertitore.py) document converter of the Open Terminal image |
| [comune/guide/](comune/guide) | In-app guides: tools (server1), models and tools (server2) |
| [comune/lingue/](comune/lingue) | Texts in Italian and English, styles and voices |
| [prove/](prove) | Tests of the code, of the installation, of the server and of the models |
| [comune/prove/](comune/prove) | Common parts of the tests: test server, queue of the test jobs, port check |

## Rules of the tools

- **A preference wins.** What is chosen in the preferences of a tool (Images, Lettering, Music, Remix, Sounds, Video) is always used; then
  comes what the message asks for. For an image or lettering style, with neither of the two, a window offers the entries that fit. The chat model can
  propose the entries of the window, it never picks the style itself.
- **The chat model knows the preferences.** Auto tools (0.5.1) reads those of the tools it switches on and writes one line per parameter:
  already set, so leave it empty even if the message asks for something else; or free, so pass it only if the message asks for it. For Images
  and Lettering the lines go at the end of the last message, in the automatic note these tools remove before reading it; for the others in the
  system prompt. In the system prompt Gemma 4 26B still passed the style named in the message, at the end of the message it did not.
- **One parameter, one thing.** Images and Lettering take the shape (`aspect_ratio`) and the size or draft (`size`) apart: with one parameter
  for both, the chat models passed one and dropped the other. The message is read by the chat model, the code only turns “9:16” into pixels.
- **A tool repairs what it can** instead of sending the call back to the chat model: on a CPU a second call costs minutes.
- An orange ⚙️ next to the “+” of the chat box shows which tools have a preference that is not the default.
- In a project the author and their titles, real or invented, are found by a language model and copied letter for letter from the message; the code only
  checks that the words are there. Without an author none is written.
- Lettering writes in a neutral tone unless the message asks for another.
- The chat model is asked for a precise description of the scene or of the music, of what is seen or heard, not of the style.
- The styles are described without a subject, so that the subject of the message is the only one in the picture. Each was
  checked by drawing a red bicycle: 150 descriptions that added people, animals or objects were rewritten ([test](../server2/tests/README.md#styles-without-a-subject)).
- The status bar is an ⓘ in the corner: the summary is its tooltip, a click opens the details.

The catalogue has 554 styles, the same on both servers: [stili.json](comune/catalogo/stili.json) has the model of each (280 on Fibo 2.0, 267 on FLUX.3
klein, 7 on other models), its LoRA and its fonts; names, descriptions and synonyms are in the language files.
