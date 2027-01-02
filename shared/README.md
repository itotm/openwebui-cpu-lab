# shared

[← back to the repository](../README.md)

The code of the two servers, in **one copy**: Open WebUI tools, functions and admin scripts, image catalogue, page script and
style sheet, small services. The code never asks which machine it runs on: everything that differs is a value in
[machines/server1.json](machines/server1.json) and [machines/server2.json](machines/server2.json).

## Build

```bash
python3 build.py server1                     # writes the files of server1 in output/server1/
python3 build.py server1 --language en         # the same in English, whatever the configuration says
python3 tests/run.py --machine server1         # checks them without models and without network (about 30 s)
python3 update.py server1                       # on the server: what would change; --apply installs, --restore COPY goes back
python3 compare.py server1 FOLDER               # differences with the files in use, read only
```

For another machine copy one of the two JSON files, change the values and build with its name.

```mermaid
flowchart LR
    C["common/<br/>one source"] --> B["build.py"]
    M["machines/&lt;machine&gt;.json<br/>values and list of files"] --> B
    B --> U["output/&lt;machine&gt;/<br/>files to install"]
    U --> G["on the machine: image_tools.py,<br/>generate_loader.py, tools.py, functions.py"]
```

- `"values"`: `@@NAME@@` in a source becomes the value. A text goes in as it is, anything else (numbers, lists, tables) as a Python
  constant. Paths, addresses, threads, container engine, times shown in the menus, folder names of the music adapters, tools a machine
  does not have.
- `"files"`: output path → source. server2 has no Video and no Faces, and each machine has its own in-app guide: these are the only differences.
- `#[[if remix]]` is the only block allowed: Music and Remix are two Open WebUI tools written from the same source, equal on every
  machine. A block tied to a machine, a missing value or an unused one stops the build.
- `#[[include tools/queue_placeholder.py]]` is replaced by that source during the build: an Open WebUI tool must be a single file, and the class
  that holds the turn in the queue is the same in five of them.
- `update.py` copies only the files that changed, keeps the previous ones in `~/shared-backups`, runs only the scripts that use them and
  does not restart services: it says which ones to restart. With host and container apart, run it on both.

## Language

`"LANGUAGE"` in the file of the machine is `"it"` or `"en"`. Everything the user reads or writes is in two files with the same keys,
[it.json](common/languages/it.json) and [en.json](common/languages/en.json); styles are in `styles.it.json` and `styles.en.json`, voices in `voices.it.json` and
`voices.en.json`. The sources contain only markers, and the builder puts the text in their place:

| In the source | In the built file |
| --- | --- |
| `"⟦section.key⟧"` | the text, as a Python constant |
| `f"⟦section.key\|name=expression⟧"` | an f-string: `{name}` in the text becomes the expression |
| `⟦!section.key⟧` | the plain text, for pages, style sheets and docstrings |
| `⟦#name⟧` | the whole `name.<language>.json`, as a Python constant |

- The two languages are symmetric: also the words recognised in a message (sizes, positions, durations, "draft", "without a box") are in these files.
- Instructions to the models are in English in both, except chat titles and tags, which follow the language.
- Names are in English: files, functions, variables, settings, ids in Open WebUI. Comments are in Italian.
- A third language is a copy of the three files with the values translated; `tests/run.py languages` lists what is missing.
- On a new machine, or after changing language, run `alias_config.py --apply --catalog-only`: the Image menu asks llama-swap for models by the names
  of the catalogue, so its configuration must have the same ones.

## Tests

```bash
python3 tests/run.py                                        # all the parts that need no server
python3 tests/run.py script lettering                       # only some
bash tests/on.sh HOST PYTHON install                         # on another computer, over ssh
python3 tests/run.py server --machine server1              # on the server, read only
python3 tests/run.py models --machine server1             # on the server: short questions to the real models
```

| Part | What it checks | Time |
| --- | --- | --- |
| `languages` | same keys and fields in the two languages, regular expressions, no Italian left in the English build, output equal to the saved one | 4 s |
| `script` | every file compiles, no machine named in the code, and what the tools understand from a message, names and errors of the document converter and of the face service, in both languages ([cases.json](tests/cases.json)) | 2 s |
| `lettering` | a whole project and a sign with fake models and a fake picture: author and titles, words, box, colours, reread words, draft, preferences | 12 s |
| `install` | every installation script against a fake Open WebUI, twice: things of the user stay, the second run changes nothing, the Image menu only offers names that llama-swap has | 12 s |
| `queue` | the queue with the real llama-swap and fake models: order, chat priority, jobs with several models, a client that leaves, history (17 cases; needs `LLAMA_SWAP=` the program) | 16 s |
| `server` | llama-swap configuration and model files, services, installed files, tools, functions, model cards and connections of Open WebUI | 1 s |
| `models` | one sum and two tool calls for each chat model, one with a shape and a size together; for the helpers the real questions of Auto tools, Lettering, titles, vision; embeddings, voice and dictation | 7 min |

Messages are in the language of the first machine; `TESTS_LANGUAGE=en` changes it. A new phrase a tool should understand goes in `cases.json` first.

`models` draws no picture. Do not test a vision model with a line of large black text on plain white: Qwen3-VL 4B misreads it when the sides are
multiples of 32 (so the picture is not resized), on two engines, while it reads 48 drawn titles exactly as it did a week before. The same is
reported for Qwen3.6, also with the reference implementation ([llama.cpp #29970](https://github.com/ggml-org/llama.cpp/issues/29970)).

## Updating a machine built before the two languages

1. Add `"LANGUAGE": "it"` (or `"en"`) to `"values"` in the file of the machine, and take the `"files"` list from the one of the same kind here: the eight
   `stili_*.py` are gone, `styles.json`, `style_texts.json` and `alias_config.py` are new. `"WHERE"` can be a text or `{"it": …, "en": …}`.
2. Scripts of your own that import the catalogue: `image_catalog._o.RINOMINATI` and `image_catalog._FINALE` no longer exist. Old names are in
   `BEFORE` (`{name now: name before}`): `{before: now for now, before in image_catalog.BEFORE.items()}` replaces both.
3. Build, run the tests, then `python3 update.py MACHINE` and, if the list is right, `--apply`. In Italian menus, preferences and answers stay as they were.
4. Restart the voice and dictation services when convenient. The old `stili_*.py` in the folder of the scripts can be deleted.

## Content

| Folder | Content |
| --- | --- |
| [common/tools/](common/tools) | Open WebUI tools. [images_sdcpp.py](common/tools/images_sdcpp.py) is the one source of Images, Retouch and Lettering, split by [image_tools.py](common/tools/image_tools.py) with the icons of [icons.py](common/tools/icons.py); [music_acestep.py](common/tools/music_acestep.py) is Music and Remix; [sounds_stable_audio.py](common/tools/sounds_stable_audio.py) Sounds, [video_sdcpp.py](common/tools/video_sdcpp.py) Video, [faces_photomaker.py](common/tools/faces_photomaker.py) Faces |
| [common/owui/](common/owui) | The other tools ([documents.py](common/owui/documents.py), [web.py](common/owui/web.py), [books.py](common/owui/books.py)), the ⏱ Timings and Translator filters, 🧰 Auto tools, the Export files action, and the scripts that configure Open WebUI through its API: [site_settings.py](common/owui/site_settings.py) lists tools and toggles, [tools.py](common/owui/tools.py) and [functions.py](common/owui/functions.py) install them, [models.py](common/owui/models.py) and [chat_voices.py](common/owui/chat_voices.py) are the chat models, [tasks.py](common/owui/tasks.py) the task model |
| [common/catalog/](common/catalog) | Image catalogue: [image_catalog.py](common/catalog/image_catalog.py) (models, menu groups, words of the messages), the styles in [styles.json](common/catalog/styles.json), [lettering.json](common/catalog/lettering.json) (fonts of each style), [generate_loader.py](common/catalog/generate_loader.py) with the page script [loader_template.js](common/catalog/loader_template.js), [custom.css](common/catalog/custom.css), [connections.py](common/catalog/connections.py) (one Open WebUI connection per menu group) |
| [common/services/](common/services) | [ai_queue.py](common/services/ai_queue.py) queue in front of llama-swap, [ai_status.py](common/services/ai_status.py) status bar data, [voice_server.py](common/services/voice_server.py) text-to-speech, [transcription_server.py](common/services/transcription_server.py) dictation, [background_server.py](common/services/background_server.py) background removal, [utility_service.py](common/services/utility_service.py) track separation, [face_service.py](common/services/face_service.py) face service, [converter.py](common/services/converter.py) document converter of the Open Terminal image |
| [common/guidess/](common/guides) | In-app guides: tools (server1), models and tools (server2) |
| [common/languages/](common/languages) | Texts in Italian and English, styles and voices |
| [tests/](tests) | Tests of the code, of the installation, of the server and of the models |
| [common/tests/](common/tests) | Common parts of the tests: test server, queue of the test jobs, port check |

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

The catalogue has 554 styles, the same on both servers: [styles.json](common/catalog/styles.json) has the model of each (280 on Fibo 2.0, 267 on FLUX.3
klein, 7 on other models), its LoRA and its fonts; names, descriptions and synonyms are in the language files.
