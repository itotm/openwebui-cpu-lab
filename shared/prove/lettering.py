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

from base import LINGUE, carica, esito, file_di

DEJAVU = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
PARTI = (("hopper", "Tramoggia", "Hopper"), ("hand crank", "Manovella", "Hand crank"), ("big gear", "Ruota dentata", "Big gear"), ("steam whistle", "Fischietto", "Steam whistle"))
SPIEGA = {"it": "raccoglie le noci e le accompagna piano verso gli ingranaggi senza rovesciarne nemmeno una",
          "en": "collects the walnuts and leads them slowly to the gears without ever spilling a single one"}
# (chiave, messaggi dell'utente, autore scritto dal modello di chat, che cosa risponde l'aiutante, autore giusto)
AUTORI = {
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
NOME = {"it": "Schiaccianoci Aurora", "en": "Aurora Nutcracker"}
SEMPLICE = {"it": "un faro sul mare al tramonto con la scritta BUON VIAGGIO in basso", "en": "a lighthouse by the sea at sunset with the words SAFE TRAVELS at the bottom"}
SCRITTA = {"it": "BUON VIAGGIO", "en": "SAFE TRAVELS"}


def _png(im):
    b = io.BytesIO()
    im.save(b, format="PNG")
    return b.getvalue()


def _scena(misura=(1024, 1024)):
    from PIL import Image, ImageDraw
    im = Image.new("RGB", misura, (244, 238, 222))
    d = ImageDraw.Draw(im)
    l, a = misura
    for i in range(4):
        x, y = l * (0.3 + 0.25 * (i % 2)), a * (0.35 + 0.25 * (i // 2))
        d.rectangle((x, y, x + l * 0.14, y + a * 0.14), fill=(170, 90 + 30 * i, 60), outline=(40, 30, 20), width=4)
    return im


def _titolo(testo):
    from PIL import Image, ImageDraw, ImageFont
    im = Image.new("RGB", (1280, 320), "white")
    ImageDraw.Draw(im).text((640, 160), testo, font=ImageFont.truetype(DEJAVU, 70), fill=(150, 30, 20), anchor="mm")
    return im


class Finto:
    """lo strumento vero con sotto un aiutante e un generatore di immagini finti; tiene nota di tutto quello che passa"""

    def __init__(self, modulo, cartella, autore=None, letture=None):
        self.m, self.t = modulo, modulo.Tools()
        self.autore = list(autore) if isinstance(autore, list) else autore
        self.letture, self.domande, self.creati, self.stati, self.salvati, self.composti = list(letture or []), [], [], [], [], []
        self.t.valves.cartella_caratteri = cartella
        self.t._utente = lambda u: u
        self.t._risolvi_modello = self._async(("http://127.0.0.1:1", "", "FLUX.3 klein", "768x768"))
        self.t._nomi_del_menu = self._async(["⭐ FLUX.3 klein", "🔤 Ideogram 4.6"])
        self.t._file_del_messaggio = self._async([])
        for nome in ("_chiedi_aiutante", "_crea", "_salva", "_verifica_scritta"):
            setattr(self.t, nome, getattr(self, nome))
        for nome in ("_componi_libero", "_componi_progetto"):
            self._spia(nome)

    @staticmethod
    def _async(valore):
        async def f(*a, **k):
            return valore
        return f

    def _spia(self, nome):
        vera = getattr(self.m, "_vera" + nome, None) or getattr(self.m, nome)
        setattr(self.m, "_vera" + nome, vera)

        def f(*a, **k):
            self.composti.append((nome, a))
            return vera(*a, **k)
        setattr(self.m, nome, f)

    async def _chiedi_aiutante(self, modello, contenuto, *a, **k):
        t = contenuto if isinstance(contenuto, str) else " ".join(x.get("text", "") for x in contenuto)
        if "find the author of the machine" in t:
            self.domande.append("autore")
            if self.autore is None:
                raise TimeoutError("finto")
            r = self.autore.pop(0) if isinstance(self.autore, list) else self.autore
            return "```json\n" + json.dumps({"quote": "", "before": "", "after": "", "woman": False, "figure": "", "without": "", "same": False, **r}) + "\n```"
        if "For each numbered part" in t:
            self.domande.append("parti")
            n = len(re.findall(r"(?m)^\d+\. ", t))
            posti = [[300, 350, 440, 490], [550, 350, 690, 490], [300, 600, 440, 740], [550, 600, 690, 740]]
            return json.dumps([{"n": i + 1, "label": "x", "bbox_2d": posti[i] if i < 4 else None} for i in range(n)])
        if "Invent a short proper name" in t:
            self.domande.append("nome")
            return self.nome
        self.domande.append("altro")
        return "{}"

    async def _crea(self, modifica, prompt, size, *a, raccogli=None, titolo="", scelta="", **k):
        primo = a[11] if len(a) > 11 else scelta
        self.creati.append({"prompt": prompt, "size": size, "titolo": titolo, "scelta": primo})
        scritta = re.search(r'"([^"]+)"', str(prompt))
        im = _titolo(scritta.group(1) if scritta else "?") if str(size or "").startswith("1280x") else _scena()
        raccogli.update({"png": _png(im), "alias": primo or "FLUX.3 klein", "stile": None, "prompt": prompt, "tempi": {}})
        return ""

    async def _verifica_scritta(self, immagine, attesa, *a):
        self.domande.append("rilettura")
        if self.letture:
            letta = self.letture.pop(0)
            return self.m._scritta_giusta(attesa, letta)[0], letta
        return True, attesa

    async def _salva(self, request, utente, png, corpo, *a, **k):
        self.salvati.append(png)
        return [{"url": "/prova.png"}], [{"type": "image", "url": "/prova.png"}]

    async def eventi(self, e):
        if e.get("type") == "status":
            self.stati.append(e["data"]["description"])

    def chiama(self, messaggi, valvole=None, **k):
        r = asyncio.run(self.t.image_with_text(**k, __request__=object(), __user__={"id": "u", "valves": valvole or {}}, __event_emitter__=self.eventi, __chat_id__="",
                                               __message_id__=self.mid, __metadata__={},
                                               __messages__=[{"role": "user", "content": x} for x in messaggi]))
        return json.loads(r) if r.startswith("{") else {"error": r}

    mid, nome = "", ""


def _etichette(lingua, n=4):
    return "\n".join(f"{p[0]} | {p[1 if lingua == 'it' else 2]} | {SPIEGA[lingua]}" for p in PARTI[:n])


def _caratteri(m, lingua, cartella):
    d = json.loads(file_di(m, lingua, "lettering.json"))
    for f in d["caratteri"]:
        shutil.copyfile(DEJAVU, os.path.join(cartella, f + ".ttf"))
    json.dump({**d, "stili": {}}, open(os.path.join(cartella, "lettering.json"), "w", encoding="utf-8"), ensure_ascii=False)


def _ben_scritti(f):
    """gli avvisi in chat senza segni, campi vuoti o eccezioni"""
    return [s for s in f.stati if re.search(r"⟦|⟧|\{\w*\}|Traceback|\bNone\b|Error", s)]


def _tavola(f, r):
    from PIL import Image
    guasti = [] if r.get("status") == "success" else [str(r)[:400]]
    guasti += _ben_scritti(f)
    if len(f.salvati) != 1:
        guasti.append(f"salvate {len(f.salvati)}")
    elif min(Image.open(io.BytesIO(f.salvati[0])).size) < 500:
        guasti.append("immagine piccola")
    return guasti


def prova(macchine):
    random.seed(7)
    for lingua in LINGUE:
        modulo = carica(file_di(macchine[0], lingua, "openwebui-tool-immagini_sdcpp.py"), f"lettering_{lingua}")
        prompt = "a steam nutcracker with a hopper on top, a hand crank on the left, a big gear in the middle and a steam whistle"
        with tempfile.TemporaryDirectory() as cartella:
            _caratteri(macchine[0], lingua, cartella)

            guasti = []
            for caso, messaggi, scritto, risposta, giusto in AUTORI[lingua]:
                f = Finto(modulo, cartella, risposta)
                r = f.chiama(messaggi, text=f"{NOME[lingua]} | {scritto}" if scritto else NOME[lingua], prompt=prompt, labels=_etichette(lingua))
                g = _tavola(f, r)
                titoli = [str(a[4] if nome == "_componi_libero" else a[5]) for nome, a in f.composti]
                atteso = f"{NOME[lingua]} | {giusto}" if giusto else NOME[lingua]
                if str(r.get("author", "")).partition(" (")[0] != giusto or not titoli or set(titoli) != {atteso}:
                    g.append(f"{r.get('author')!r} {titoli} / {atteso!r}")
                guasti += [f"{caso}: {x}" for x in g]
            esito(not guasti, "lettering_autore", guasti, lingua=lingua, n=len(AUTORI[lingua]))

            f = Finto(modulo, cartella, {"name": ""}, letture=["XXXXX", "YYYYY"])
            r = f.chiama([AUTORI[lingua][3][1][0]], text=NOME[lingua], prompt=prompt, labels=_etichette(lingua))
            guasti = _tavola(f, r)
            titoli = sum(c["size"].startswith("1280x") for c in f.creati if c["size"])
            if titoli != 2 or f.domande.count("rilettura") != 2:
                guasti.append(f"titoli {titoli}, riletture {f.domande.count('rilettura')}")
            esito(not guasti, "lettering_riletto", guasti, lingua=lingua)

            f = Finto(modulo, cartella, {"name": ""})
            f.nome, generico = NOME[lingua], {"it": "Progetto di uno schiaccianoci", "en": "Project of a nutcracker"}[lingua]
            r = f.chiama([{"it": "Fammi uno schiaccianoci a vapore con le etichette, come progetto", "en": "Make me a steam nutcracker with labels, as a project"}[lingua]],
                         text=generico, prompt=prompt, labels=_etichette(lingua))
            esito(not _tavola(f, r) and r.get("title") == NOME[lingua], "lettering_nome", [r, f.domande], lingua=lingua)

            progetti = [p["nome"] for k, p in modulo._PROGETTI.items() if k != modulo._PROGETTO_NORMALE]
            f = Finto(modulo, cartella, {"name": ""})
            r = f.chiama([AUTORI[lingua][3][1][0] + {"it": " in stile blueprint", "en": " in blueprint style"}[lingua]], {"progetto": progetti[-1]},
                         text=NOME[lingua], prompt=prompt, labels=_etichette(lingua))
            g = _tavola(f, r)
            f2 = Finto(modulo, cartella, {"name": ""})
            r2 = f2.chiama([AUTORI[lingua][3][1][0] + {"it": " in stile blueprint", "en": " in blueprint style"}[lingua]], text=NOME[lingua], prompt=prompt, labels=_etichette(lingua))
            blu = modulo._PROGETTI["blueprint"]["nome"]
            esito(not g and r.get("style") == progetti[-1] and r2.get("style") == blu, "lettering_stile", [*g, r.get("style"), r2.get("style")], lingua=lingua)

            f = Finto(modulo, cartella, {"name": ""})
            f.mid = f"m-{lingua}"
            k = dict(text=NOME[lingua], prompt=prompt)
            r = f.chiama([AUTORI[lingua][3][1][0]], labels="hopper | " + PARTI[0][1], **k)
            r2 = f.chiama([AUTORI[lingua][3][1][0]], labels=_etichette(lingua), **k)
            esito("error" in r and "image_with_text again" in r.get("instructions", "") and not _ben_scritti(f) and r2.get("status") == "success",
                  "lettering_rimandata", [r, r2], lingua=lingua)

            guasti = []
            for metodo, letture in (("", []), ("font", []), ("ai", ["XXX", "YYY"])):
                f = Finto(modulo, cartella, {"name": ""}, letture=letture)
                r = f.chiama([SEMPLICE[lingua]], text=SCRITTA[lingua], prompt="a lighthouse by the sea at sunset, calm water", method=metodo, model="FLUX.3 klein")
                guasti += [f"{metodo or 'auto'}: {x}" for x in _tavola(f, r)]
                if "bottom" not in f.creati[0]["prompt"] and "lower" not in f.creati[0]["prompt"]:
                    guasti.append(f"{metodo or 'auto'}: {f.creati[0]['prompt']}")
            esito(not guasti, "lettering_scritta", guasti, lingua=lingua)
