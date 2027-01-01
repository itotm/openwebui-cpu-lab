"""Domande brevi ai modelli veri, dal server dei modelli, con --macchina M. Niente immagini generate.

Ogni modello di chat: risponde a un conto e chiama uno strumento quando serve. Gli aiutanti con le domande vere degli script: Auto tools, autore di
Lettering, titolo della chat, lettura di una scritta e ricerca delle parti in una figura. Poi embedding, voce e dettatura.
PROVE_MODELLI="nome nome" limita i modelli di chat. Un modello grande si carica in mezzo minuto o più: le altre richieste aspettano in coda."""
import base64
import io
import json
import os
import re
import time
import urllib.request
import uuid

from base import MACCHINE, carica, esito, file_di, funzioni_auto, lingue, testo
from server import chiave_llama, chiedi, salta

CONTO = {"it": "Quanto fa 17 + 25? Rispondi solo con il numero.", "en": "What is 17 + 25? Reply with the number only."}
DISEGNA = {"it": "Disegnami un gatto rosso su un tetto.", "en": "Draw me a red cat on a roof."}
FORMATO = {"it": "Un castello sul lago, immagine grande in 16:9.", "en": "A castle on the lake, large image in 16:9."}
TRADUCI = {"it": ("The cat is sleeping on the table.", "gatto", "tavolo"), "en": ("Il gatto dorme sul tavolo.", "cat", "table")}
AUTO = {"it": [("Disegnami un gatto che suona il piano", "image"), ("Fammi una canzone allegra sul mare", "music"), ("Che cosa vuol dire resiliente?", "answer"),
               ("Cerca sul web le notizie di oggi sui treni", "web"), ("Fai il progetto illustrato di una macchina per sbucciare le uova", "lettering")],
        "en": [("Draw me a cat playing the piano", "image"), ("Make me a cheerful song about the sea", "music"), ("What does resilient mean?", "answer"),
               ("Search the web for today's train news", "web"), ("Make the illustrated project of an egg-peeling machine", "lettering")]}
AUTORE = {"it": [("Progetto di uno schiaccianoci a vapore del rag. Ezechiele Bullonari", "rag. Ezechiele Bullonari"),
                 ("Fai il progetto di una macchina per lucidare i tombini, inventata dal Gran Visir delle Viti Teobaldo Cacciavite", "Gran Visir delle Viti Teobaldo Cacciavite"),
                 ("Progetto di una macchina per pelare le castagne", "")],
          "en": [("Project of a steam nutcracker by Dr. Ezekiel Boltworth", "Dr. Ezekiel Boltworth"),
                 ("Make the project of a manhole polishing machine, invented by the Grand Vizier of Screws Theobald Spanner", "Grand Vizier of Screws Theobald Spanner"),
                 ("Project of a chestnut peeling machine", "")]}
CHAT = {"it": "USER: Come si pota un ulivo giovane?\nASSISTANT: Si pota in primavera, lasciando tre o quattro rami principali.",
        "en": "USER: How do I prune a young olive tree?\nASSISTANT: Prune it in spring, keeping three or four main branches."}
PAROLE_TITOLO = {"it": "uliv|potatur|potare", "en": "olive|prun"}
SIMILI = {"it": ("Come si cuoce la pasta?", "Gli spaghetti vanno messi nell'acqua bollente salata.", "Il treno per Torino parte alle nove."),
          "en": ("How do you cook pasta?", "Spaghetti goes into boiling salted water.", "The train to Turin leaves at nine.")}
DETTATO = {"it": ("Domani mattina la biblioteca apre alle nove.", "biblioteca"), "en": ("Tomorrow morning the library opens at nine.", "library")}
STRUMENTO = [{"type": "function", "function": {"name": "generate_image", "description": "Create an image from a text prompt.",
                                               "parameters": {"type": "object", "properties": {"prompt": {"type": "string", "description": "the scene, in English"}}, "required": ["prompt"]}}}]


def _specifica(f):
    """la funzione di uno strumento come la vede il modello di chat: nomi e descrizioni dal suo docstring"""
    inizio, *parametri = re.split(r"\n\s*:param (\w+): ", f.__doc__)
    coppie = iter(parametri)   # nome, descrizione, nome, descrizione…
    campi = {k: {"type": "string", "description": x.strip()} for k, x in zip(coppie, coppie)}
    return {"type": "function", "function": {"name": f.__name__, "description": inizio.strip(), "parameters": {"type": "object", "properties": campi, "required": ["prompt"]}}}


class Modelli:
    def __init__(self, m):
        v = MACCHINE[m]["valori"]
        self.base, self.chiave = f"http://{v['LLAMA_HOST']}:8080", chiave_llama(v)

    def risposta(self, modello, contenuto, sistema="", massimo=400, attesa=420, **altro):
        messaggi = ([{"role": "system", "content": sistema}] if sistema else []) + (contenuto if isinstance(contenuto, list) and "role" in contenuto[0] else [{"role": "user", "content": contenuto}])
        return chiedi(self.base + "/v1/chat/completions", self.chiave, {"model": modello, "messages": messaggi, "max_tokens": massimo, "temperature": 0, "stream": False, **altro}, attesa)["choices"][0]["message"]


def _prova(chiave, f, **campi):
    """f() dà l'elenco dei guasti; un errore è un guasto"""
    t0 = time.monotonic()
    try:
        guasti = f()
    except Exception as e:  # noqa: BLE001
        guasti = [f"{type(e).__name__}: {str(e)[:300]}"]
    esito(not guasti, chiave, guasti, **campi, secondi=round(time.monotonic() - t0))


def _figura(parola):
    """Un cartello chiaro su fondo scuro e due figure. Non testo nero isolato su bianco pieno: Qwen3-VL lì perde lettere anche nel programma ufficiale."""
    from PIL import Image, ImageDraw, ImageFont
    im = Image.new("RGB", (760, 500), (236, 226, 200))
    d = ImageDraw.Draw(im)
    d.rectangle((130, 30, 630, 150), fill=(28, 70, 52))
    d.text((380, 90), parola, font=ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 72), fill=(250, 246, 230), anchor="mm")
    d.ellipse((90, 250, 270, 430), fill=(210, 30, 30))
    d.rectangle((500, 250, 680, 430), fill=(30, 60, 200))
    b = io.BytesIO()
    im.save(b, format="PNG")
    return {"type": "image_url", "image_url": {"url": "data:image/png;base64," + base64.b64encode(b.getvalue()).decode()}}


def prova(macchine):
    for m in macchine:
        lingua, q = MACCHINE[m]["valori"]["LINGUA"], Modelli(m)
        try:
            presenti = {x["id"] for x in chiedi(q.base + "/v1/models", q.chiave)["data"]}
        except (OSError, ValueError) as e:
            salta(f"llama-swap: {e}")
            continue
        voci = carica(file_di(m, lingua, "voci_chat.py"), "voci_modelli")
        lettering = carica(file_di(m, lingua, "openwebui-tool-immagini_sdcpp.py"), "immagini_modelli")
        auto = funzioni_auto(file_di(m, lingua, "auto_strumenti.py.modello"))
        spento = voci.LIVELLI["off"][1]

        def aiutante_auto():
            guasti = []
            for frase, atteso in AUTO[lingua]:
                r = q.risposta("gemma-4-e4b", frase, auto.ISTRUZIONI, 40, chat_template_kwargs={"enable_thinking": False})["content"]
                x = re.search(r"\{[\s\S]*\}", r or "")
                scelte = auto._correggi(json.loads(x.group(0)).get("tools") or [], frase, "") if x else []
                if atteso not in (scelte or ["answer"]):
                    guasti.append(f"{frase}: {scelte} {r[:80]!r}")
            return guasti

        def aiutante_autore():
            guasti = []
            for frase, atteso in AUTORE[lingua]:
                d = lettering._json_risposta(q.risposta(lettering.Tools().valves.modello_scelta or "gemma-4-e4b", lettering._domanda_autore([frase]), massimo=160, **spento)["content"])
                autore = lettering._autore_detto(d, frase) if str(d.get("role") or "author").startswith("author") else ""
                if autore != atteso:
                    guasti.append(f"{frase}: {autore!r} {d}")
            return guasti

        def aiutante_titolo():
            istruzioni = lingue.leggi(lingua)["compiti"]["titolo"].replace("{{MESSAGES:END:2}}", CHAT[lingua])
            r = q.risposta("gemma-4-e2b", istruzioni, massimo=60, **spento)["content"]
            titolo = str(lettering._json_risposta(r).get("title") or "")
            return [] if re.search(PAROLE_TITOLO[lingua], titolo.lower()) else [r]

        def aiutante_vista():
            figura = _figura("BUONO 27")
            letta = q.risposta("qwen3-vl-4b", [figura, {"type": "text", "text": lettering._PROMPT_LETTURA}], massimo=60)["content"]
            guasti = [] if lettering._scritta_giusta("BUONO 27", letta)[0] else [letta]
            r = q.risposta("qwen3-vl-4b", [figura, {"type": "text", "text": "For each numbered part, find it in this drawing and give a tight box around it.\nParts:\n1. red circle\n2. blue square\n\n"
                                                    'Reply with a JSON list only: [{"n": 1, "label": "part", "bbox_2d": [x1, y1, x2, y2]}]'}], massimo=200)["content"]
            p = lettering._punti_dal_testo(r, 2, riquadri=True)
            centro = {i: (b[0] + b[2]) / 2 for i, b in p.items()}
            return guasti + ([] if centro.get(1, 1) < 0.45 and centro.get(2, 0) > 0.6 else [r[:300]])

        def embedding():
            d = chiedi(q.base + "/v1/embeddings", q.chiave, {"model": "embeddinggemma-2", "input": list(SIMILI[lingua])}, 180)["data"]
            a, b, c = (x["embedding"] for x in sorted(d, key=lambda x: x["index"]))
            vicino = lambda x, y: sum(i * j for i, j in zip(x, y))
            return [] if len(a) > 100 and vicino(a, b) > vicino(a, c) + 0.05 else [f"{len(a)}: {vicino(a, b):.3f} / {vicino(a, c):.3f}"]

        def voce_e_dettatura():
            ip, (frase, parola) = MACCHINE[m]["valori"]["LLAMA_IP"], DETTATO[lingua]
            voce = json.load(open(os.path.join(lingue.QUI, f"voci.{lingua}.json"), encoding="utf-8"))["predefinita"]
            r = urllib.request.Request(f"http://{ip}:8086/v1/audio/speech", data=json.dumps({"model": "voci", "input": frase, "voice": voce}).encode(), headers={"Content-Type": "application/json"})
            wav = urllib.request.urlopen(r, timeout=180).read()
            b = uuid.uuid4().hex
            corpo = (f'--{b}\r\nContent-Disposition: form-data; name="model"\r\n\r\nfluid-clean\r\n--{b}\r\nContent-Disposition: form-data; name="language"\r\n\r\n{lingua}\r\n'
                     f'--{b}\r\nContent-Disposition: form-data; name="file"; filename="a.wav"\r\nContent-Type: audio/wav\r\n\r\n').encode() + wav + f"\r\n--{b}--\r\n".encode()
            r = urllib.request.Request(f"http://{ip}:8088/v1/audio/transcriptions", data=corpo, headers={"Content-Type": f"multipart/form-data; boundary={b}"})
            sentito = json.loads(urllib.request.urlopen(r, timeout=180).read())["text"]
            return [] if parola in sentito.lower() else [f"{voce}: {len(wav)} byte: {sentito!r}"]

        _prova("modelli_auto", aiutante_auto, n=len(AUTO[lingua]))
        _prova("modelli_autore", aiutante_autore, n=len(AUTORE[lingua]))
        _prova("modelli_titolo", aiutante_titolo)
        _prova("modelli_vista", aiutante_vista)
        _prova("modelli_embedding", embedding)
        _prova("modelli_voce", voce_e_dettatura)

        solo = os.environ.get("PROVE_MODELLI", "").split()
        for nome in [k for k in voci.CHAT if k in presenti and (not solo or k in solo)]:
            if nome.startswith("hy-mt"):
                filtro = carica(file_di(m, lingua, "filtro_traduzione.py"), "filtro_modelli")
                frase, *attese = TRADUCI[lingua]

                def traduttore():
                    r = q.risposta(nome, filtro.prepara(frase), massimo=80)["content"] or ""
                    return [] if all(x in r.lower() for x in attese) else [r]
                _prova("modelli_traduttore", traduttore, modello=nome)
                continue

            def chat():
                extra = spento if nome in voci.RAGIONAMENTO else {}
                r = q.risposta(nome, CONTO[lingua], massimo=1500, **extra)["content"] or ""
                guasti = [] if "42" in r else [r[:200] or "«»"]
                r = q.risposta(nome, DISEGNA[lingua], massimo=1500, tools=STRUMENTO, **extra)
                chiamate = [c["function"] for c in r.get("tool_calls") or []]
                if [c["name"] for c in chiamate] != ["generate_image"] or "cat" not in json.loads(chiamate[0]["arguments"])["prompt"].lower():
                    guasti.append(f"{chiamate} {str(r.get('content'))[:200]!r}")
                # la descrizione vera di Images: il formato e la grandezza devono arrivare tutti e due
                r = q.risposta(nome, FORMATO[lingua], massimo=1500, tools=[_specifica(lettering.Tools.generate_image)], **extra)
                x = [json.loads(c["function"]["arguments"]) for c in r.get("tool_calls") or []] or [{}]
                insieme = lettering._forma_e_misura(x[0].get("aspect_ratio"), x[0].get("size"))
                if lettering._proporzione(insieme) != (16, 9) or lettering._livello_dimensione(insieme) != "grande":
                    guasti.append(f"{FORMATO[lingua]}: {insieme!r} {str(r.get('content'))[:100]!r}")
                return guasti
            _prova("modelli_chat", chat, modello=nome)
