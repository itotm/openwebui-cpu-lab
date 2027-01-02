"""Domande brevi ai modelli veri, dal server dei modelli, con --machine M. Niente immagini generate.

Ogni modello di chat: risponde a un conto e chiama uno strumento quando serve. Gli aiutanti con le domande vere degli script: Auto tools, autore di
Lettering, titolo della chat, lettura di una scritta e ricerca delle parti in una figura. Poi embedding, voce e dettatura.
TESTS_MODELS="nome nome" limita i modelli di chat. Un modello grande si carica in mezzo minuto o più: le altre richieste aspettano in coda."""
import base64
import io
import json
import os
import re
import time
import urllib.request
import uuid

from base import MACHINES, load, outcome, of_file, auto_functions, languages, text
from server import llama_key, ask, skip

TALLY = {"it": "Quanto fa 17 + 25? Rispondi solo con il numero.", "en": "What is 17 + 25? Reply with the number only."}
DRAW = {"it": "Disegnami un gatto rosso su un tetto.", "en": "Draw me a red cat on a roof."}
FORMAT = {"it": "Un castello sul lago, immagine grande in 16:9.", "en": "A castle on the lake, large image in 16:9."}
TRANSLATE = {"it": ("The cat is sleeping on the table.", "gatto", "tavolo"), "en": ("Il gatto dorme sul tavolo.", "cat", "table")}
AUTO = {"it": [("Disegnami un gatto che suona il piano", "image"), ("Fammi una canzone allegra sul mare", "music"), ("Che cosa vuol dire resiliente?", "answer"),
               ("Cerca sul web le notizie di oggi sui treni", "web"), ("Fai il progetto illustrato di una macchina per sbucciare le uova", "lettering")],
        "en": [("Draw me a cat playing the piano", "image"), ("Make me a cheerful song about the sea", "music"), ("What does resilient mean?", "answer"),
               ("Search the web for today's train news", "web"), ("Make the illustrated project of an egg-peeling machine", "lettering")]}
AUTHOR = {"it": [("Progetto di uno schiaccianoci a vapore del rag. Ezechiele Bullonari", "rag. Ezechiele Bullonari"),
                 ("Fai il progetto di una macchina per lucidare i tombini, inventata dal Gran Visir delle Viti Teobaldo Cacciavite", "Gran Visir delle Viti Teobaldo Cacciavite"),
                 ("Progetto di una macchina per pelare le castagne", "")],
          "en": [("Project of a steam nutcracker by Dr. Ezekiel Boltworth", "Dr. Ezekiel Boltworth"),
                 ("Make the project of a manhole polishing machine, invented by the Grand Vizier of Screws Theobald Spanner", "Grand Vizier of Screws Theobald Spanner"),
                 ("Project of a chestnut peeling machine", "")]}
CHAT = {"it": "USER: Come si pota un ulivo giovane?\nASSISTANT: Si pota in primavera, lasciando tre o quattro rami principali.",
        "en": "USER: How do I prune a young olive tree?\nASSISTANT: Prune it in spring, keeping three or four main branches."}
TITLE_WORDS = {"it": "uliv|potatur|potare", "en": "olive|prun"}
SIMILAR = {"it": ("Come si cuoce la pasta?", "Gli spaghetti vanno messi nell'acqua bollente salata.", "Il treno per Torino parte alle nove."),
          "en": ("How do you cook pasta?", "Spaghetti goes into boiling salted water.", "The train to Turin leaves at nine.")}
DICTATED = {"it": ("Domani mattina la biblioteca apre alle nove.", "biblioteca"), "en": ("Tomorrow morning the library opens at nine.", "library")}
TOOL = [{"type": "function", "function": {"name": "generate_image", "description": "Create an image from a text prompt.",
                                               "parameters": {"type": "object", "properties": {"prompt": {"type": "string", "description": "the scene, in English"}}, "required": ["prompt"]}}}]


def _spec(f):
    """la funzione di uno strumento come la vede il modello di chat: nomi e descrizioni dal suo docstring"""
    start, *params = re.split(r"\n\s*:param (\w+): ", f.__doc__)
    pairs = iter(params)   # nome, descrizione, nome, descrizione…
    fields = {k: {"type": "string", "description": x.strip()} for k, x in zip(pairs, pairs)}
    return {"type": "function", "function": {"name": f.__name__, "description": start.strip(), "parameters": {"type": "object", "properties": fields, "required": ["prompt"]}}}


class Models:
    def __init__(self, m):
        v = MACHINES[m]["values"]
        self.base, self.key = f"http://{v['LLAMA_HOST']}:8080", llama_key(v)

    def reply(self, model, content, system="", max_=400, wait=420, **other):
        messages = ([{"role": "system", "content": system}] if system else []) + (content if isinstance(content, list) and "role" in content[0] else [{"role": "user", "content": content}])
        return ask(self.base + "/v1/chat/completions", self.key, {"model": model, "messages": messages, "max_tokens": max_, "temperature": 0, "stream": False, **other}, wait)["choices"][0]["message"]


def _test(key, f, **fields):
    """f() dà l'elenco dei guasti; un errore è un guasto"""
    t0 = time.monotonic()
    try:
        faults = f()
    except Exception as e:  # noqa: BLE001
        faults = [f"{type(e).__name__}: {str(e)[:300]}"]
    outcome(not faults, key, faults, **fields, seconds=round(time.monotonic() - t0))


def _figure(word):
    """Un cartello chiaro su fondo scuro e due figure. Non testo nero isolato su bianco pieno: Qwen3-VL lì perde lettere anche nel programma ufficiale."""
    from PIL import Image, ImageDraw, ImageFont
    im = Image.new("RGB", (760, 500), (236, 226, 200))
    d = ImageDraw.Draw(im)
    d.rectangle((130, 30, 630, 150), fill=(28, 70, 52))
    d.text((380, 90), word, font=ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 72), fill=(250, 246, 230), anchor="mm")
    d.ellipse((90, 250, 270, 430), fill=(210, 30, 30))
    d.rectangle((500, 250, 680, 430), fill=(30, 60, 200))
    b = io.BytesIO()
    im.save(b, format="PNG")
    return {"type": "image_url", "image_url": {"url": "data:image/png;base64," + base64.b64encode(b.getvalue()).decode()}}


def test(machines):
    for m in machines:
        language, q = MACHINES[m]["values"]["LANGUAGE"], Models(m)
        try:
            present = {x["id"] for x in ask(q.base + "/v1/models", q.key)["data"]}
        except (OSError, ValueError) as e:
            skip(f"llama-swap: {e}")
            continue
        entries = load(of_file(m, language, "chat_voices.py"), "voci_modelli")
        lettering = load(of_file(m, language, "openwebui-tool-images_sdcpp.py"), "immagini_modelli")
        auto = auto_functions(of_file(m, language, "auto_tools.py.template"))
        off = entries.LEVELS["off"][1]

        def auto_helper():
            faults = []
            for sentence, expected_one in AUTO[language]:
                r = q.reply("gemma-4-e4b", sentence, auto.INSTRUCTIONS, 40, chat_template_kwargs={"enable_thinking": False})["content"]
                x = re.search(r"\{[\s\S]*\}", r or "")
                choices = auto._correct(json.loads(x.group(0)).get("tools") or [], sentence, "") if x else []
                if expected_one not in (choices or ["answer"]):
                    faults.append(f"{sentence}: {choices} {r[:80]!r}")
            return faults

        def author_helper():
            faults = []
            for sentence, expected_one in AUTHOR[language]:
                d = lettering._reply_json(q.reply(lettering.Tools().valves.choice_model or "gemma-4-e4b", lettering._author_question([sentence]), max_=160, **off)["content"])
                author = lettering._stated_author(d, sentence) if str(d.get("role") or "author").startswith("author") else ""
                if author != expected_one:
                    faults.append(f"{sentence}: {author!r} {d}")
            return faults

        def title_helper():
            instructions = languages.read(language)["tasks"]["title"].replace("{{MESSAGES:END:2}}", CHAT[language])
            r = q.reply("gemma-4-e2b", instructions, max_=60, **off)["content"]
            title = str(lettering._reply_json(r).get("title") or "")
            return [] if re.search(TITLE_WORDS[language], title.lower()) else [r]

        def vision_helper():
            figure = _figure("BUONO 27")
            was_read = q.reply("qwen3-vl-4b", [figure, {"type": "text", "text": lettering._READING_PROMPT}], max_=60)["content"]
            faults = [] if lettering._lettering_right("BUONO 27", was_read)[0] else [was_read]
            r = q.reply("qwen3-vl-4b", [figure, {"type": "text", "text": "For each numbered part, find it in this drawing and give a tight box around it.\nParts:\n1. red circle\n2. blue square\n\n"
                                                    'Reply with a JSON list only: [{"n": 1, "label": "part", "bbox_2d": [x1, y1, x2, y2]}]'}], max_=200)["content"]
            p = lettering._points_from_text(r, 2, boxes=True)
            center = {i: (b[0] + b[2]) / 2 for i, b in p.items()}
            return faults + ([] if center.get(1, 1) < 0.45 and center.get(2, 0) > 0.6 else [r[:300]])

        def embedding():
            d = ask(q.base + "/v1/embeddings", q.key, {"model": "embeddinggemma-2", "input": list(SIMILAR[language])}, 180)["data"]
            a, b, c = (x["embedding"] for x in sorted(d, key=lambda x: x["index"]))
            near = lambda x, y: sum(i * j for i, j in zip(x, y))
            return [] if len(a) > 100 and near(a, b) > near(a, c) + 0.05 else [f"{len(a)}: {near(a, b):.3f} / {near(a, c):.3f}"]

        def voice_and_dictation():
            ip, (sentence, word) = MACHINES[m]["values"]["LLAMA_IP"], DICTATED[language]
            entry = json.load(open(os.path.join(languages.HERE, f"voices.{language}.json"), encoding="utf-8"))["default"]
            r = urllib.request.Request(f"http://{ip}:8086/v1/audio/speech", data=json.dumps({"model": "voices", "input": sentence, "voice": entry}).encode(), headers={"Content-Type": "application/json"})
            wav = urllib.request.urlopen(r, timeout=180).read()
            b = uuid.uuid4().hex
            body = (f'--{b}\r\nContent-Disposition: form-data; name="model"\r\n\r\nfluid-clean\r\n--{b}\r\nContent-Disposition: form-data; name="language"\r\n\r\n{language}\r\n'
                     f'--{b}\r\nContent-Disposition: form-data; name="file"; filename="a.wav"\r\nContent-Type: audio/wav\r\n\r\n').encode() + wav + f"\r\n--{b}--\r\n".encode()
            r = urllib.request.Request(f"http://{ip}:8088/v1/audio/transcriptions", data=body, headers={"Content-Type": f"multipart/form-data; boundary={b}"})
            heard = json.loads(urllib.request.urlopen(r, timeout=180).read())["text"]
            return [] if word in heard.lower() else [f"{entry}: {len(wav)} byte: {heard!r}"]

        _test("models_auto", auto_helper, n=len(AUTO[language]))
        _test("models_author", author_helper, n=len(AUTHOR[language]))
        _test("models_title", title_helper)
        _test("models_view", vision_helper)
        _test("models_embedding", embedding)
        _test("models_voice", voice_and_dictation)

        only = os.environ.get("TESTS_MODELS", "").split()
        for name in [k for k in entries.CHAT if k in present and (not only or k in only)]:
            if name.startswith("hy-mt"):
                filter_ = load(of_file(m, language, "translation_filter.py"), "filtro_modelli")
                sentence, *expected = TRANSLATE[language]

                def translator():
                    r = q.reply(name, filter_.prepare(sentence), max_=80)["content"] or ""
                    return [] if all(x in r.lower() for x in expected) else [r]
                _test("models_translator", translator, model=name)
                continue

            def chat():
                extra = off if name in entries.REASONING else {}
                r = q.reply(name, TALLY[language], max_=1500, **extra)["content"] or ""
                faults = [] if "42" in r else [r[:200] or "«»"]
                r = q.reply(name, DRAW[language], max_=1500, tools=TOOL, **extra)
                calls = [c["function"] for c in r.get("tool_calls") or []]
                if [c["name"] for c in calls] != ["generate_image"] or "cat" not in json.loads(calls[0]["arguments"])["prompt"].lower():
                    faults.append(f"{calls} {str(r.get('content'))[:200]!r}")
                # la descrizione vera di Images: il formato e la grandezza devono arrivare tutti e due
                r = q.reply(name, FORMAT[language], max_=1500, tools=[_spec(lettering.Tools.generate_image)], **extra)
                x = [json.loads(c["function"]["arguments"]) for c in r.get("tool_calls") or []] or [{}]
                together = lettering._shape_and_measure(x[0].get("aspect_ratio"), x[0].get("size"))
                if lettering._ratio(together) != (16, 9) or lettering._size_level(together) != "grande":
                    faults.append(f"{FORMAT[language]}: {together!r} {str(r.get('content'))[:100]!r}")
                return faults
            _test("models_chat", chat, model=name)
