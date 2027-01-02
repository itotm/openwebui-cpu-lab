"""Lettering dall'inizio alla fine senza modelli: l'aiutante e la generazione delle immagini sono finti, il resto è lo strumento vero.

Ogni scena controlla che cosa arriva nella tavola: titolo, autore con i suoi titoli, etichette, stile, tentativi.
Le immagini finte sono disegnate qui; i caratteri sono copie di DejaVu con i nomi di lettering.json."""
import asyncio
import io
import json
import os
import random
import re
import shutil
import tempfile

from base import LANGUAGES, load, outcome, of_file

DEJAVU = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
PARTS = (("hopper", "Tramoggia", "Hopper"), ("hand crank", "Manovella", "Hand crank"), ("big gear", "Ruota dentata", "Big gear"), ("steam whistle", "Fischietto", "Steam whistle"))
EXPLAIN = {"it": "raccoglie le noci e le accompagna piano verso gli ingranaggi senza rovesciarne nemmeno una",
          "en": "collects the walnuts and leads them slowly to the gears without ever spilling a single one"}
# (chiave, messaggi dell'utente, autore scritto dal modello di chat, che cosa risponde l'aiutante, autore giusto)
AUTHORS = {
    "it": [("titolo_vero", ["Fai il progetto di uno schiaccianoci a vapore del rag. Ezechiele Bullonari"], "Prof. Bullonari",
            {"quote": "del rag. Ezechiele Bullonari", "before": "rag.", "name": "Ezechiele Bullonari", "role": "author"}, "rag. Ezechiele Bullonari"),
           ("titolo_inventato", ["Progetto di uno schiaccianoci ideato dal Gran Visir delle Viti Ezechiele Bullonari"], "Ing. Bullonari",
            {"quote": "", "before": "Gran Visir delle Viti", "name": "Ezechiele Bullonari", "role": "author"}, "Gran Visir delle Viti Ezechiele Bullonari"),
           ("messaggio_di_prima", ["Progetto di uno schiaccianoci del cav. Bullonari", "rifallo con più ingranaggi"], "",
            [{"name": "", "role": "", "same": True}, {"before": "cav.", "name": "Bullonari", "role": "author"}], "cav. Bullonari"),
           ("nessun_autore", ["Progetto di uno schiaccianoci a vapore"], "Ing. Inventato", {"name": "", "role": ""}, ""),
           ("autore_tolto", ["Progetto di uno schiaccianoci del cav. Bullonari", "togli l'autore"], "cav. Bullonari", {"name": "", "without": "author", "same": True}, ""),
           ("aiutante_fermo", ["Progetto di uno schiaccianoci del rag. Bullonari"], "Prof. Bullonari", None, "Bullonari")],
    "en": [("titolo_vero", ["Make the project of a steam nutcracker by Dr. Ezekiel Boltworth"], "Prof. Boltworth",
            {"quote": "by Dr. Ezekiel Boltworth", "before": "Dr.", "name": "Ezekiel Boltworth", "role": "author"}, "Dr. Ezekiel Boltworth"),
           ("titolo_inventato", ["Project of a nutcracker designed by the Grand Vizier of Screws Ezekiel Boltworth"], "Eng. Boltworth",
            {"quote": "", "before": "Grand Vizier of Screws", "name": "Ezekiel Boltworth", "role": "author"}, "Grand Vizier of Screws Ezekiel Boltworth"),
           ("messaggio_di_prima", ["Project of a nutcracker by Sir Boltworth", "redo it with more gears"], "",
            [{"name": "", "role": "", "same": True}, {"before": "Sir", "name": "Boltworth", "role": "author"}], "Sir Boltworth"),
           ("nessun_autore", ["Project of a steam nutcracker"], "Eng. Invented", {"name": "", "role": ""}, ""),
           ("autore_tolto", ["Project of a nutcracker by Sir Boltworth", "remove the author"], "Sir Boltworth", {"name": "", "without": "author", "same": True}, ""),
           ("aiutante_fermo", ["Project of a nutcracker by Dr. Boltworth"], "Prof. Boltworth", None, "Boltworth")],
}
NAME = {"it": "Schiaccianoci Aurora", "en": "Aurora Nutcracker"}
SIMPLE = {"it": "un faro sul mare al tramonto con la scritta BUON VIAGGIO in basso", "en": "a lighthouse by the sea at sunset with the words SAFE TRAVELS at the bottom"}
LETTERING = {"it": "BUON VIAGGIO", "en": "SAFE TRAVELS"}


def _png(im):
    b = io.BytesIO()
    im.save(b, format="PNG")
    return b.getvalue()


def _scene(measure=(1024, 1024)):
    from PIL import Image, ImageDraw
    im = Image.new("RGB", measure, (244, 238, 222))
    d = ImageDraw.Draw(im)
    l, a = measure
    for i in range(4):
        x, y = l * (0.3 + 0.25 * (i % 2)), a * (0.35 + 0.25 * (i // 2))
        d.rectangle((x, y, x + l * 0.14, y + a * 0.14), fill=(170, 90 + 30 * i, 60), outline=(40, 30, 20), width=4)
    return im


def _title(text):
    from PIL import Image, ImageDraw, ImageFont
    im = Image.new("RGB", (1280, 320), "white")
    ImageDraw.Draw(im).text((640, 160), text, font=ImageFont.truetype(DEJAVU, 70), fill=(150, 30, 20), anchor="mm")
    return im


class Fake:
    """lo strumento vero con sotto un aiutante e un generatore di immagini finti; tiene nota di tutto quello che passa"""

    def __init__(self, module, folder, author=None, readings=None):
        self.m, self.t = module, module.Tools()
        self.author = list(author) if isinstance(author, list) else author
        self.readings, self.questions, self.created, self.statuses, self.saved, self.composed = list(readings or []), [], [], [], [], []
        self.t.valves.font_folder = folder
        self.t._user = lambda u: u
        self.t._resolve_model = self._async(("http://127.0.0.1:1", "", "FLUX.3 klein", "768x768"))
        self.t._menu_names = self._async(["⭐ FLUX.3 klein", "🔤 Ideogram 4.6"])
        self.t._message_file = self._async([])
        for name in ("_ask_helper", "_create", "_save", "_check_lettering"):
            setattr(self.t, name, getattr(self, name))
        for name in ("_compose_free", "_compose_project"):
            self._spy(name)

    @staticmethod
    def _async(value):
        async def f(*a, **k):
            return value
        return f

    def _spy(self, name):
        actual = getattr(self.m, "_vera" + name, None) or getattr(self.m, name)
        setattr(self.m, "_vera" + name, actual)

        def f(*a, **k):
            self.composed.append((name, a))
            return actual(*a, **k)
        setattr(self.m, name, f)

    async def _ask_helper(self, model, content, *a, **k):
        t = content if isinstance(content, str) else " ".join(x.get("text", "") for x in content)
        if "find the author of the machine" in t:
            self.questions.append("author")
            if self.author is None:
                raise TimeoutError("fake")
            r = self.author.pop(0) if isinstance(self.author, list) else self.author
            return "```json\n" + json.dumps({"quote": "", "before": "", "after": "", "woman": False, "figure": "", "without": "", "same": False, **r}) + "\n```"
        if "For each numbered part" in t:
            self.questions.append("parts")
            n = len(re.findall(r"(?m)^\d+\. ", t))
            places = [[300, 350, 440, 490], [550, 350, 690, 490], [300, 600, 440, 740], [550, 600, 690, 740]]
            return json.dumps([{"n": i + 1, "label": "x", "bbox_2d": places[i] if i < 4 else None} for i in range(n)])
        if "Invent a short proper name" in t:
            self.questions.append("name")
            return self.name
        self.questions.append("other")
        return "{}"

    async def _create(self, edit, prompt, size, *a, collect=None, title="", choice="", **k):
        first = a[11] if len(a) > 11 else choice
        self.created.append({"prompt": prompt, "size": size, "title": title, "choice": first})
        lettering = re.search(r'"([^"]+)"', str(prompt))
        im = _title(lettering.group(1) if lettering else "?") if str(size or "").startswith("1280x") else _scene()
        collect.update({"png": _png(im), "alias": first or "FLUX.3 klein", "style": None, "prompt": prompt, "times": {}})
        return ""

    async def _check_lettering(self, image, wait, *a):
        self.questions.append("reread")
        if self.readings:
            was_read = self.readings.pop(0)
            return self.m._lettering_right(wait, was_read)[0], was_read
        return True, wait

    async def _save(self, request, user, png, body, *a, **k):
        self.saved.append(png)
        return [{"url": "/prova.png"}], [{"type": "image", "url": "/prova.png"}]

    async def events(self, e):
        if e.get("type") == "status":
            self.statuses.append(e["data"]["description"])

    def call(self, messages, valves=None, **k):
        r = asyncio.run(self.t.image_with_text(**k, __request__=object(), __user__={"id": "u", "valves": valves or {}}, __event_emitter__=self.events, __chat_id__="",
                                               __message_id__=self.mid, __metadata__={},
                                               __messages__=[{"role": "user", "content": x} for x in messages]))
        return json.loads(r) if r.startswith("{") else {"error": r}

    mid, name = "", ""


def _labels(language, n=4):
    return "\n".join(f"{p[0]} | {p[1 if language == 'it' else 2]} | {EXPLAIN[language]}" for p in PARTS[:n])


def _fonts(m, language, folder):
    d = json.loads(of_file(m, language, "lettering.json"))
    for f in d["fonts"]:
        shutil.copyfile(DEJAVU, os.path.join(folder, f + ".ttf"))
    json.dump({**d, "styles": {}}, open(os.path.join(folder, "lettering.json"), "w", encoding="utf-8"), ensure_ascii=False)


def _written_ben(f):
    """gli avvisi in chat senza segni, campi vuoti o eccezioni"""
    return [s for s in f.statuses if re.search(r"⟦|⟧|\{\w*\}|Traceback|\bNone\b|Error", s)]


def _board(f, r):
    from PIL import Image
    faults = [] if r.get("status") == "success" else [str(r)[:400]]
    faults += _written_ben(f)
    if len(f.saved) != 1:
        faults.append(f"salvate {len(f.saved)}")
    elif min(Image.open(io.BytesIO(f.saved[0])).size) < 500:
        faults.append("immagine piccola")
    return faults


def test(machines):
    random.seed(7)
    for language in LANGUAGES:
        module = load(of_file(machines[0], language, "openwebui-tool-images_sdcpp.py"), f"lettering_{language}")
        prompt = "a steam nutcracker with a hopper on top, a hand crank on the left, a big gear in the middle and a steam whistle"
        with tempfile.TemporaryDirectory() as folder:
            _fonts(machines[0], language, folder)

            faults = []
            for case, messages, written, reply, correct in AUTHORS[language]:
                f = Fake(module, folder, reply)
                r = f.call(messages, text=f"{NAME[language]} | {written}" if written else NAME[language], prompt=prompt, labels=_labels(language))
                g = _board(f, r)
                titles = [str(a[4] if name == "_compose_free" else a[5]) for name, a in f.composed]
                expected = f"{NAME[language]} | {correct}" if correct else NAME[language]
                if str(r.get("author", "")).partition(" (")[0] != correct or not titles or set(titles) != {expected}:
                    g.append(f"{r.get('author')!r} {titles} / {expected!r}")
                faults += [f"{case}: {x}" for x in g]
            outcome(not faults, "lettering_author", faults, language=language, n=len(AUTHORS[language]))

            f = Fake(module, folder, {"name": ""}, readings=["XXXXX", "YYYYY"])
            r = f.call([AUTHORS[language][3][1][0]], text=NAME[language], prompt=prompt, labels=_labels(language))
            faults = _board(f, r)
            titles = sum(c["size"].startswith("1280x") for c in f.created if c["size"])
            if titles != 2 or f.questions.count("reread") != 2:
                faults.append(f"titoli {titles}, riletture {f.questions.count('reread')}")
            outcome(not faults, "lettering_reread", faults, language=language)

            f = Fake(module, folder, {"name": ""})
            f.name, generic = NAME[language], {"it": "Progetto di uno schiaccianoci", "en": "Project of a nutcracker"}[language]
            r = f.call([{"it": "Fammi uno schiaccianoci a vapore con le etichette, come progetto", "en": "Make me a steam nutcracker with labels, as a project"}[language]],
                         text=generic, prompt=prompt, labels=_labels(language))
            outcome(not _board(f, r) and r.get("title") == NAME[language], "lettering_name", [r, f.questions], language=language)

            projects = [p["name"] for k, p in module._PROJECTS.items() if k != module._NORMAL_PROJECT]
            f = Fake(module, folder, {"name": ""})
            r = f.call([AUTHORS[language][3][1][0] + {"it": " in stile blueprint", "en": " in blueprint style"}[language]], {"project": projects[-1]},
                         text=NAME[language], prompt=prompt, labels=_labels(language))
            g = _board(f, r)
            f2 = Fake(module, folder, {"name": ""})
            r2 = f2.call([AUTHORS[language][3][1][0] + {"it": " in stile blueprint", "en": " in blueprint style"}[language]], text=NAME[language], prompt=prompt, labels=_labels(language))
            blue = module._PROJECTS["blueprint"]["name"]
            outcome(not g and r.get("style") == projects[-1] and r2.get("style") == blue, "lettering_style", [*g, r.get("style"), r2.get("style")], language=language)

            f = Fake(module, folder, {"name": ""})
            f.mid = f"m-{language}"
            k = dict(text=NAME[language], prompt=prompt)
            r = f.call([AUTHORS[language][3][1][0]], labels="hopper | " + PARTS[0][1], **k)
            r2 = f.call([AUTHORS[language][3][1][0]], labels=_labels(language), **k)
            outcome("error" in r and "image_with_text again" in r.get("instructions", "") and not _written_ben(f) and r2.get("status") == "success",
                  "lettering_postponed", [r, r2], language=language)

            faults = []
            for method, readings in (("", []), ("font", []), ("ai", ["XXX", "YYY"])):
                f = Fake(module, folder, {"name": ""}, readings=readings)
                r = f.call([SIMPLE[language]], text=LETTERING[language], prompt="a lighthouse by the sea at sunset, calm water", method=method, model="FLUX.3 klein")
                faults += [f"{method or 'auto'}: {x}" for x in _board(f, r)]
                if "bottom" not in f.created[0]["prompt"] and "lower" not in f.created[0]["prompt"]:
                    faults.append(f"{method or 'auto'}: {f.created[0]['prompt']}")
            outcome(not faults, "lettering_text", faults, language=language)
