#!/usr/bin/env python3
"""Writes two Open WebUI notes with the in-app guide, created or updated by title:
  "📘 Guida ai modelli"     which model to choose, with the times measured on this server
  "🧰 Guida agli strumenti" toggles, Images, Music, Sounds, Documents, Web, Terminal and Export: how to ask, parameters
Names and times come from catalogo_immagini.py (and so from config/tempi.json); the tool parameters from the installed tools,
read inside the open-webui container. The markdown is also saved as guida-modelli.md and guida-strumenti.md.
Run it again after new measurements or tool changes:  python3 owui/guida.py"""
import json
import os
import re
import subprocess
import sys
import time

QUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, QUI)
from owui import api  # noqa: E402
import catalogo_immagini as v  # noqa: E402

OGGI = time.strftime("%Y-%m-%d")
CONF = open(os.path.join(QUI, "..", "config", "llama-swap", "config.yaml"), encoding="utf-8").read()
try:   # file LoRA scaricati: gli stili senza file non vanno in guida
    LORA = set(os.listdir(os.path.join(QUI, "..", "modelli", "immagini", "lora")))
except FileNotFoundError:
    LORA = set()
SCELTE = json.load(open(os.path.join(QUI, "..", "config", "scelte.json")))
NOTA_TEMPI = ("I valori con **?** sono stime non ancora misurate qui: si aggiornano da soli "
              "dopo le prove (config/tempi.json).")


def tetto_janas():
    m = re.search(r"--reasoning-budget (\d+)", CONF)
    return int(m.group(1)) if m else None


def quant(voce):
    """Quantizzazione del modello di immagini della voce (Q4_0 dove l'ha scelto config/scelte.json)."""
    m = re.search(rf"^  {re.escape(voce)}:\n(?:(?:    .*|\s*)\n)*?(?=^  \S|^\S|\Z)", CONF, re.M)
    blocco = m.group(0) if m else ""
    f = re.search(r"(?:--diffusion-model|--model|-m)\s+(\S+)", blocco)
    if not f:
        return "?"
    q = re.search(r"(UD-Q\w+?|Q\d_[A-Z0-9_]+?|bf16|fp16|f16)(?:[.-]|$)", os.path.basename(f.group(1)), re.I)
    if q:
        return q.group(1).replace("UD-", "")
    return "GGUF" if f.group(1).endswith(".gguf") else "16 bit (originale)"


# ---------------------------------------------------------------- guida ai modelli
CHAT = [  # id, quando usarlo, legge immagini, contesto
    ("gemma-4-26b-a4b", "**Predefinito.** Gemma 4 26B-A4B (Google): uso generale, scrittura, analisi, domande di tutti i giorni; motore Janas; ragiona (selettore); **legge le immagini**", "sì", "32k"),
    ("qwen4-35b-a3b", "Qwen4 35B-A3B (Qwen) nella versione Swift, motore Janas: codice, analisi, strumenti, traduzioni e testi lunghi; ragiona meno degli altri (selettore, parte da Medium); solo testo", "no", "32k"),
    ("janas-qwen3.6-35b-a3b", "Il più accurato: codice, analisi, strumenti; motore Janas con la correzione delle lingue; ragiona (selettore, parte da High); solo testo (per le immagini 💎 Gemma 4)", "no", "32k"),
    ("nemochonk-nano", "NemoChonk Nano 95B-A7B: **codice**, il più accurato qui; ragiona (tetto ~2000 token); **legge le immagini**; lento, e occupa quasi tutta la memoria dei modelli", "sì", "32k"),
    ("hy-mt3-30b", "**Traduzioni** (Tencent, 102 lingue): incolla il testo, risponde con la traduzione in italiano, o in inglese se il testo è italiano; per un'altra lingua scrivi all'inizio «in francese:». Ogni messaggio è tradotto a sé", "no", "24k"),
    ("qwen3.6-35b-a3b-abliterated", "Nessun rifiuto (versione heretic): immagini esplicite e argomenti delicati; motore Janas; ragiona; chiama gli strumenti di immagini ma non legge le foto (solo testo)", "no", "32k"),
    ("qwen3.6-35b-a3b-documenti", "Documenti lunghi, fino a circa 100 pagine: leggerli richiede minuti", "sì", "128k"),
]


def velocita(mid):
    """Token/s della voce: misurato qui (tempi.json) o una stima con '?'."""
    if mid.startswith("gemma"):
        return v.v("gemma-4-26b-a4b", "21")
    if mid.startswith("qwen4") and mid not in v._T:
        return "? (da misurare a PC fermo)"
    if mid.startswith(("nemochonk", "inkling", "nemotron", "flint", "lfm", "hy-mt", "qwen4")):
        return v.v(mid, {"hy-mt3-30b": "20"}.get(mid, "?"))
    if mid == "janas-qwen3.6-35b-a3b":
        return v.v("janas-qwen3.6-35b-a3b", "?")
    if mid.endswith("abliterated"):
        return v.v("qwen3.6-35b-a3b-abliterated", "18")
    return v.v("qwen3.6-35b-a3b", "18")

IMMAGINI = {  # id -> per cosa
    "img-flux2-klein-4b": "**Uso di tutti i giorni e modifiche rapide**",
    "img-mage-flow-turbo": "Scritte, prompt seguito alla lettera",
    "img-realvisxl-v5-lightning": "Foto realistica rapida (censura leggera), sempre 768×768",
    "img-minimax-h3-image": "Immagini e modifiche con fino a 16 riferimenti (licenza che esclude l'UE)",
    "img-z-image-turbo": "Foto realistica di qualità",
    "img-qwen-image-2.1-turbo": "La qualità migliore, scritte, sfondo trasparente (non commerciale)",
    "img-flux2-klein-9b": "Rende come Z-Image (non commerciale)",
    "img-anima-turbo": "Illustrazioni anime (non commerciale)",
    "img-iris-3b-turbo": "Sempre 1024×1024",
    "img-ernie-image-turbo": "Testi lunghi, poster, fumetti",
    "img-lustify-endgame": "**Esplicito** fotorealistico, rapido, sempre 768×768",
    "img-z-image-turbo-nsfw": "Esplicito, segue meglio il prompt",
    "img-anima-turbo-12b": "**Anime** (consigliato), Anima 1.2b: la base degli stili Anima (non commerciale)",
    "img-one-obsession-anima": "Anime, fine-tune di Anima (non commerciale)",
    "img-wai-illustrious": "Anime su SDXL (WAI v17, molto popolare), sempre 768×768",
    "img-raehoshi": "Anime su SDXL (Raehoshi, Illustrious 1.1 con colori meno saturi), sempre 768×768",
    "img-one-obsession": "Anime con un tocco retrò su SDXL, base dello stile Anime anni 90, sempre 768×768",
    "img-nova-comic": "Fumetto americano a colori su SDXL, sempre 768×768",
    "img-beyond-reality": "Foto ancora più vere (fine-tune di Z-Image, 10 passi)",
    "img-moss-image": "Scritte e stili diversi (OpenMOSS)",
    "img-ming-image": "Poster, grafica, impaginazione (Ant Group), lento",
    "img-ideogram-4.6": "Tipografia, loghi e poster (non commerciale)",
    "img-minimax-h3-2passi": "MiniMax-H3 in 2 passi: rapido, riferimenti",
    "img-qwen-image-2.1-texfix": "Qwen-Image 2.1 con decodifica che corregge le texture",
    "img-zenith": "Persone e ritratti realistici (Z-Image fine-tune)",
    "img-realarchvis": "Architettura e interni, sempre 768×768 (immagini non vendibili)",
    "img-krea2": "Rapido: acquerelli e disegni, 2 passi con la sua LoRA; debole nelle scene di notte",
    "img-fibo2": "Immagini ricche e ben composte; **predefinito per le modifiche** (non commerciale)",
    "img-juggernaut": "Foto e fotogrammi da film (MOSS riaddestrato su foto)",
    "img-flux3-klein": "FLUX.3 klein (Black Forest Labs): scritte e modifiche; licenza non commerciale",
    "img-sdxl-base": "SDXL 1.0 base di Stability AI (2023), con DMD2 a 4 passi: la base di molti stili di pittura, 768×768",
    "img-dreamshaper-xl": "DreamShaper XL Lightning: SDXL artistico e rapido, 768×768",
    "img-sd15": "Stable Diffusion 1.5 (2022) con LCM e una seconda passata che ingrandisce: base degli stili più vecchi, 512×512 → 768×768",
}

_SU_FIBO = sum(x[0] == "img-fibo2" for x in v.STILI)
_LORA_FLUX3 = [x[2] for x in v.STILI if x[0] == "img-flux3-klein" and x[5]]


def guida_modelli():
    tetto = tetto_janas()
    r = [f"# 📘 Guida ai modelli di server2", "",
         f"Aggiornata il {OGGI}. Tempi misurati su questo PC (Ryzen 9 9900X3D, 12 core, solo CPU, container `ai` "
         "con 50 GiB al massimo). I nomi sono quelli dei menu di Open WebUI. " + NOTA_TEMPI, "",
         "Le novità sono in fondo, in **🗓️ Ultime modifiche**.", "",
         "## Scelta rapida", "",
         "- 💎 **Predefinito:** Gemma 4 26B-A4B, per quasi tutto; legge anche le immagini allegate (foto, schermate, "
         "documenti fotografati).",
         "- 🐲 **Un altro parere, codice e agenti:** Qwen4 35B-A3B (solo testo). 💻 **Codice da fare bene:** NemoChonk Nano (il più accurato, ma lento).",
         "- ⚡ **Domanda veloce o chiacchiera:** 💎 Gemma 4 con il menu **Reasoning** su **Off**: risponde subito, senza ragionare.",
         "- 🧠 **Quanto ragionare:** il menu **Reasoning** sopra la chat (Off, Low, Medium, High) vale per Gemma 4, Qwen4 e Qwen3.6; High arriva a circa 4.000 token.",
         "- 🐉 **Problema difficile** (codice, analisi, calcoli lunghi): Qwen3.6 35B-A3B (solo testo).",
         "- 📄 **Documento lungo** (fino a circa 100 pagine): Qwen3.6 35B-A3B documents 128k.",
         "- 🔓 **Contenuti espliciti o argomenti che gli altri rifiutano**, comprese le immagini: Qwen3.6 35B-A3B uncensored.",
         "- 🧰 **Strumenti:** non serve accenderli: 🧰 **Auto tools** (acceso di serie) legge il messaggio e accende quelli che servono.",
         "- ⭐ **Immagine qualsiasi:** 🌈 FLUX.3 klein (predefinito, stili artistici e scritte), 🎨 FLUX.2 klein 9B, 🏆 Qwen-Image 2.1 (il migliore, circa 1 min) o 🐇 FLUX.2 klein 4B (più rapido; modifica anche le foto). Con **Auto** nel menu e senza modello né stile nel messaggio lo strumento propone le voci adatte (le sceglie 💧 Gemma 4 E4B) e chiede quale usare.",
         "- 🔤 **Progetti, schemi e disegni con etichette, poster con un titolo, insegne:** strumento 🔤 **Lettering** (lo accende Auto tools): parole giuste, rilette, con caratteri veri.",
         "- 📷 **Foto realistica:** RealVisXL (rapida) o Z-Image (migliore).",
         "- 🔤 **Scritte nell'immagine:** Mage-Flow (rapido), 🏆 Qwen-Image 2.1 (migliore), 📰 ERNIE-Image (testi lunghi, poster).",
         "- 🌸 **Anime:** Anima 1.2b (il consigliato, base degli stili), WAI v17 (SDXL, molto popolare), One obsession Anima; manga in bianco e nero con lo stile «Manga in bianco e nero».",
         "- 🖌 **Pittura, acquerello, fumetti, cinema:** gli **stili** (voci con il nome del genere in italiano, per esempio «Pittura a olio», «Acquerello», «Fumetto francese»): una descrizione dello stile, aggiunta da sola, sul modello che lo disegna meglio (quasi sempre 🎀 Fibo 2.0 o 🌈 FLUX.3). Si possono anche chiedere per nome («stile Acquerello»).",
         "- 🏺 **Pittura di un'epoca o di un pittore:** gli stili dei gruppi 🏺 Ancient & medieval, 🖼 Renaissance to Romanticism, 🌻 Modern art e 🌏 Asia & world art («stile Van Gogh», «alla Vermeer», «stile ukiyo-e»). Un nome di pittore o un aggettivo comune («medievale», «barocco») vale come stile solo con «stile» o «alla» davanti.",
         "- ✂️ **Togliere lo sfondo** («togli lo sfondo a questa immagine», pochi secondi) e 🔬 **ingrandimento fine** («ingrandisci con la massima qualità», ×2 o ×4 con Kandinsky ImageSR, alcuni minuti) e ↔ **allargare un'immagine** oltre i bordi («allarga questa immagine»): strumento 🪄 **Retouch**, da accendere nel menu «+», sopra Image.",
         "- 📐 **Da immagine a SVG** (loghi, icone, diagrammi, grafici: «trasforma questo logo in SVG», circa 20 s): ancora 🪄 Retouch.",
         "- 🏛 **Architettura e interni:** RealArchvis XL; 🪧 **poster e grafica:** Ming-Image Design; 🔤 **tipografia:** Ideogram 4.6 o MOSS-Image.",
         "- 🌍 **Traduzione di un testo:** Hy-MT3 30B translator.",
         "- 🔞 **Immagine esplicita:** LUSTIFY (rapida) o Z-Image NSFW (segue meglio il prompt).",
         "- 🎵 **Canzone con voce e testo** (anche in italiano): strumento Music; per rifarla in un altro stile, aggiungere o estrarre una parte, strumento 🎛️ Remix.",
         "- 🔊 **Musica senza voce, loop, effetti:** strumento Sounds.",
         "- 🗣️ **Lettura ad alta voce delle risposte:** icona dell'altoparlante sotto la risposta.",
         "",
         "Nessun modello è caricato all'avvio: il primo messaggio aspetta il caricamento (pochi secondi se il modello "
         "è stato usato da poco, fino a circa un minuto se va riletto dal disco). Un modello resta in memoria per "
         "15 minuti dall'ultima richiesta. In memoria stanno al massimo un modello di chat, uno di immagini e uno di "
         "suoni, entro 44 GiB in tutto: se non ci stanno, llama-swap chiude prima i suoni, poi le immagini e per "
         "ultimo la chat, che si ricarica al messaggio successivo.", "",
         "## 💬 Chat", "",
         "| Nel menu | Quando usarlo | Velocità | Legge immagini | Contesto |", "|---|---|---|---|---|"]
    for mid, uso, vede, ctx in CHAT:
        base = v.VARIANTI[mid][2] if mid in v.VARIANTI else mid      # schede ⚡ fast: stessa voce di llama-swap
        if not re.search(rf"^  {re.escape(base)}:$", CONF, re.M):
            continue
        nome = v.VARIANTI[mid][0] if mid in v.VARIANTI else v.CHAT[mid][0]
        r.append(f"| **{nome}** | {uso} | ~{velocita(base)} token/s | {vede} | {ctx} |")
    r += ["",
          "**Quanto ragionano.** I modelli che ragionano scrivono prima un ragionamento (si apre con «Thinking») e poi "
          "la risposta. Su Gemma 4, Qwen4 e Qwen3.6 lo decide il menu **Reasoning** in cima alla chat: **Off** risponde "
          "subito, **Low** ragiona al massimo ~1000 token, **Medium** ~2000 (il valore di serie), **High** ~4000. "
          "Partono da High 🐉 Qwen3.6 35B-A3B, 📄 documents e 🔓 uncensored: su domande difficili ragionano per qualche minuto. "
          "NemoChonk ha un tetto "
          "fisso di ~1500 token. Cambiare livello non ricarica niente; su Off i modelli sbagliano più spesso calcoli e logica.", "",
          "**Strumenti.** Li accende 🧰 **Auto tools** (interruttore del menu **+** sotto la casella del messaggio, "
          "acceso di serie): prima della risposta 💧 Gemma 4 E4B legge il messaggio e accende quelli che servono, che restano accesi "
          "per tutta la chat. La voce **Image** dello stesso menu non è più accesa di serie: serve a scegliere il modello di immagini. "
          "Si possono sempre accendere anche a mano: 🔤 **Lettering**, 🪄 **Retouch** "
          "(togliere lo sfondo, ingrandire, convertire in SVG), 📄 **Documents** (PDF, Word, fogli di calcolo, grafici) e 🌐 **Web** "
          "(ricerche e pagine web), spenti di serie. Gli altri sono nel "
          "sottomenu **Tools** dello stesso menu (🎵 Music, 🎛️ Remix, 🔊 Sounds; anche Documents e Web) e il terminale nella voce "
          "**Machine** (💻 strumenti): accesi valgono per tutta la chat. La data "
          "di oggi è nel prompt di sistema, l'ora viene aggiunta in fondo a ogni messaggio. La guida, con tutti i "
          "parametri, è nella nota **🧰 Guida agli strumenti**.", "",
          "## 🎨 Immagini", "",
          "Si scelgono dal menu «Choose image model» del pulsante Image, oppure si nominano nel "
          "messaggio («con FLUX.3», «con anima turbo»). La voce scelta nel menu vince su tutto: per far scegliere lo strumento "
          "si mette **Auto**; allora, se il messaggio non nomina né un modello né uno stile, o se il nome vale per più modelli "
          "(«con flux»), lo strumento chiede quale usare in una scheda (resta aperta finché la pagina è aperta, fino a 30 minuti; poi niente immagine). "
          f"Il menu è quello comune con server1 ({len(v.STILI)} stili, contati in cima con i modelli) ed è diviso in gruppi "
          "per uso, che si aprono e chiudono con un clic (⭐ Consigliati, 🧱 Modelli base, 📷 Foto, 🎨 Arte e pittura, 🏺 Antichità "
          "e Medioevo, 🖼 Dal Rinascimento al Romanticismo, 🌻 Arte moderna, 🌏 Asia e arte del mondo, 🧵 Materiali e artigianato, "
          "🧪 Stili insoliti, 🌸 Anime e manga, 🗯 Fumetti, 🧸 Cartoni e 3D, 🔤 Scritte, poster, loghi, 🕹 Pixel art e icone, "
          "✏️ Modifiche e riferimenti, 🔓 Sbloccati); una voce può stare in più gruppi (⧉). Il primo di ogni gruppo, con ✅, è il "
          "consigliato; poi i modelli dal più rapido al più lento, poi gli stili in ordine alfabetico. Ogni modello ha un suo "
          "simbolo (🌈 FLUX.3 klein, 🎨 FLUX.2 klein 9B, 🐇 klein 4B, 📷 Z-Image…) e, in grigio, il tempo per un'immagine 4:3 "
          "(880×672) con il modello già caricato. Predefinito: 🌈 **FLUX.3 klein**. Gli **stili** si chiamano «Nome · "
          "simbolo del modello + 🧬 o 💬 · tempo»: 🧬 = una LoRA addestrata sullo stile, 💬 = solo una descrizione lunga in testa "
          "al prompt (passando il mouse sui simboli lo dicono). Uno stile si può anche chiedere per nome («stile Acquerello», "
          "«alla Caravaggio») o descrivere («alla Corto Maltese»: Pratt), o scegliere una volta per tutte in "
          "**Chat Controls → Valves → 🎨 Images → 🖌 Stile**: se il modello scelto è della stessa famiglia (per esempio "
          "Cinematic movie still su Zenith) lo stile si applica lì, altrimenti si passa al modello dello stile e la riga di "
          "stato lo dice (⚠).", ""]
    stili = {x[2]: x for x in v.STILI}
    for gid, nome, voci in v.GRUPPI:
        righe = []
        for x in voci:
            if x in stili:
                b, i, c, t, u, file, parole, descr = stili[x]
                if re.search(rf"^  {re.escape(b)}:$", CONF, re.M) and all(f.split(":")[0] in LORA for f in file.split("+")):
                    righe.append(f"| {v.menu_alias(c)} | {descr} | stile su {v.IMMAGINI[b][0]} |")
            elif x in v.IMMAGINI and re.search(rf"^  {re.escape(x)}:$", CONF, re.M):
                righe.append(f"| {v.menu_alias(x)} | {IMMAGINI.get(x, v.IMMAGINI[x][1])} | {quant(x)} |")
        if righe:
            r += [f"### {nome}", "", "| Nel menu | Per cosa | Quantizzazione |", "|---|---|---|"] + righe + [""]
    r += ["",
          "**Proporzioni e dimensione.** Basta scriverle nella richiesta («verticale 9:16», «orizzontale», «grande»), "
          "oppure sceglierle una volta per tutte in **Chat Controls → Valves → 🎨 Images → 📐 Formato / 📏 Dimensione**. "
          "Le richieste in chat vincono sui menu; senza niente le immagini nuove sono 4:3 (Pixel art 1:1); le modifiche "
          "tengono le proporzioni dell'immagine di partenza.", "",
          "**Modifiche.** Basta allegare l'immagine e chiedere la modifica: lo strumento usa 🎀 Fibo 2.0 (o 🐇 klein 4B, più rapido, "
          "🪄 Mage-Flow Edit, 🧩 MiniMax-H3-Image se scelti o nominati); se nel menu c'è un modello che non sa modificare, chiede quale usare. **Ingrandimento:** «ingrandisci questa immagine» (x4, senza ridisegnarla, "
          "pochi secondi) oppure «ingrandisci con la massima qualità» (🔬 ×2, o ×4 se lo chiedi, con Kandinsky ImageSR 2.0, che ridisegna pelle, "
          "capelli e trame: alcuni minuti; le immagini oltre circa 775×775 vengono prima ridotte). **Allargare:** «allarga questa immagine» (↔ FLUX.3 klein: inventa la scena oltre "
          "i bordi e lascia intatto l'originale). **Sfondo:** «togli lo sfondo» "
          "(✂️ BiRefNet, pochi secondi): PNG trasparente con il solo soggetto. **SVG:** «trasforma in SVG» (📐 Unlimited-SVG di "
          "Baidu, circa 20 s): codice vettoriale modificabile, adatto a loghi, icone, diagrammi e grafici, non alle foto. "
          "Questi sono nello strumento 🪄 **Retouch**, da accendere nel menu «+».", "",
          "Per le immagini esplicite il modello di chat deve essere 🔓 **Qwen3.6 35B-A3B uncensored**: gli altri "
          "rifiutano di chiamare lo strumento.", "",
          "## 🎵 Musica con voce (strumento Music, ACE-Step 1.5)", "",
          "Canzoni complete con voce e testo, anche in italiano, da una descrizione dello stile e dal testo. La variante si "
          "scrive nella richiesta («variante bozza») o si sceglie in **Chat Controls → Valves → 🎵 Music → 🎼 Variante**. "
          "Predefinita: **alta**. Tempi per 60 s di musica (" + ("misurati qui" if "musica-alta" in v._T else
                                                             "stime, qui da misurare") + ").", "",
          "| Variante | Modello | Tempo | Quando |", "|---|---|---|---|"]
    for var, mod, pos, uso in [
            ("lampo", "turbo 2B, senza il modello che compone", "1:10", "sentire subito un'idea; struttura più semplice"),
            ("bozza", "turbo 2B, modello linguistico 1.7B", "1:30", "provare testo e stile prima della versione buona"),
            ("veloce", "turbo 2B", "2:00", "canzone completa di tutti i giorni"),
            ("veloce-plus", "sftturbo50 2B", "2:00", "come veloce, più dettaglio negli strumenti"),
            ("**alta** ⭐", "XL turbo (4B)", "3:00", "il miglior rapporto qualità/tempo"),
            ("alta-plus", "XL sftturbo50", "3:00", "come alta, timbro più ricco"),
            ("finale", "SFT 2B, 32 passi", "3:30", "versione da tenere, più curata"),
            ("massima", "XL SFT, 32 passi", "7:30", "la qualità migliore")]:
        chiave = "musica-" + re.sub(r"[^a-z-]", "", var)
        r.append(f"| {var} | {mod} | ~{v.v(chiave, pos)} | {uso} |")
    r += ["",
          "Le reti che sintetizzano la musica (DiT) sono tutte in Q4_K_M: nelle "
          "prove la sintesi era dal 25 al 50% più rapida che in Q8_0.", "",
          "Scrivi tu il testo della canzone, o fallo scrivere al modello di chat: quello inventato da ACE-Step è debole. "
          "Per la musica senza voce lo strumento Sounds è molto più rapido.", "",
          "## 🔊 Suoni senza voce (strumento Sounds)", "",
          "Il prompt va in inglese (il modello di chat lo traduce da solo). Il modello si chiede nella richiesta («con "
          "Magenta», «con MOSS») o si sceglie in **Chat Controls → Valves → 🔊 Sounds → 🎹 Modello per la musica / 💥 "
          "Modello per gli effetti**.", "",
          "| Che cosa | Modello | Tempo | Punti di forza e limiti |", "|---|---|---|---|"]
    for cosa, mod, chiave, pos, note in [
            ("Musica strumentale, loop esatti", "🎹 ⭐ **Stable Audio 3 small** (predefinito)", "suoni-small-30s", "7 s per 30 s", "rapidissimo, 44,1 kHz stereo, fino a 120 s"),
            ("Musica strumentale, loop esatti", "🎹 Stable Audio 3 medium", "suoni-medium-30s", "30 s per 30 s", "più ricco e vario, fino a 120 s"),
            ("Musica strumentale", "🎷 Magenta RealTime 3", "suoni-magenta3-20s", "1:15 per 20 s", "48 kHz stereo, groove e strumenti acustici; niente loop esatti"),
            ("Effetti e ambienti", "💥 ⭐ **Stable Audio 3 small sfx** (predefinito)", "suoni-effetto-5s", "3 s per 5 s", "rapido, fino a 120 s"),
            ("Effetti e ambienti", "💥 MOSS-SoundEffect v2 (media, 25 passi)", "suoni-moss-5s", "8 min per effetto", "più precisi, 48 kHz mono, fino a 30 s; tre livelli: «moss» 10 passi (~1 min 30 s), «moss media» 25, «moss alta» 50 (~7 min)")]:
        r.append(f"| {cosa} | {mod} | ~{v.v(chiave, pos)} | {note} |")
    r += ["",
          "Stable Audio 3 (small e medium) gira in Q4_K_M, dal 20 al 35% più rapido della versione a 16 bit; Magenta e "
          "MOSS in Q8_0.", "",
          "## 🗣️ Voce", "",
          "- **Lettura delle risposte:** 16 voci (Piper, Kokoro, Kitten, Canora) dal servizio voci del container; "
          "predefinita Kokoro *if_sara* (italiano). Si cambia in **Settings → Audio**.",
          "- **Dettatura:** microfono nella casella del messaggio, trascrizione con Whisper small dentro Open WebUI.", "",
          "## 🔗 Dove si apre", "",
          "- Da questo PC: http://127.0.0.1:3000", "",
          ]
    return "\n".join(r)


# ---------------------------------------------------------------- guida agli strumenti
STRUMENTI = [
    ("immagini_sdcpp", "🎨 Images", "Crea e modifica immagini con stable-diffusion.cpp. La accende 🧰 Auto tools quando chiedi un'immagine, "
     "o a mano il pulsante Image del +, che serve soprattutto a scegliere il modello (non è più acceso di serie). Con Auto nel "
     "menu e senza modello né stile nel messaggio, 💧 Gemma 4 E4B propone le voci adatte e lo strumento chiede quale usare. Mostra in chat "
     "l'avanzamento, un'anteprima durante il disegno e i tempi delle fasi.",
     ["«Fammi un'immagine di una volpe nel bosco all'alba, verticale 9:16» (generate_image)",
      "«… con 8 passi» (o la voce 👣 Passi nelle Valves): più passi, più tempo; i modelli con una LoRA per pochi passi tengono i loro",
      f"«in stile Pittura a olio, con Fibo», «rifallo con Fibo»: ogni stile parte già dal modello che gli riesce meglio ({_SU_FIBO} su 🎀 Fibo 2.0), ma puoi chiedere l'altro. Per avere sempre Fibo c'è la preferenza 🎀 FLUX.3 o Fibo; {' e '.join(_LORA_FLUX3)}, che ha una LoRA di FLUX.3, resta su FLUX.3",
      f"«… in bozza» (anche dal menu 📏 Dimensione), per provare in fretta: con 🌈 FLUX.3 e 🎀 Fibo esce a misura piena ma meno curata, in circa {v._T.get('img-flux3-klein-bozza', '?')} e {v._T.get('img-fibo2-bozza', '?')}; con gli altri modelli e nelle modifiche è piccola, con metà passi",
      "allegando una foto: «togli la persona sullo sfondo» (edit_image; fino a 3 immagini di partenza, 16 con MiniMax)",
      "«…stile Acquerello» (o descritto: «come Tintin») o il menu 🖌 Stile nelle Valves (stili per famiglia: vedi la guida ai modelli)"]),
    ("ritocchi_sdcpp", "🪄 Retouch", "Toglie lo sfondo a un'immagine della conversazione, la ingrandisce, la allarga oltre i bordi, ripara visi e mani o la converte in SVG. "
     "Si accende dal menu «+», subito sopra Image (spento di serie).",
     ["«Ingrandisci questa immagine» (upscale_image, x4 senza ridisegnarla); «Ingrandisci con la massima qualità» (quality=fine: Kandinsky ImageSR 2.0, ×2, oppure «… ×4»; immagini fino a circa 768×768)",
      "«Allarga questa immagine» (expand_image): inventa la scena oltre i bordi e lascia intatto l'originale; di serie a destra e a sinistra, oppure «verso l'alto», «in 16:9», «… e a destra metti un faro»",
      "«Togli lo sfondo a questa immagine» (remove_background, PNG trasparente)",
      "«Trasforma questo logo in SVG» (image_to_svg, con Unlimited-SVG: anteprima e pulsante per scaricare il file)"]),
    ("scritte_sdcpp", "🔤 Lettering", "Immagini con le parole giuste: progetti e disegni con etichette e spiegazioni, titoli, "
     "didascalie, insegne. La accende 🧰 Auto tools, oppure l'interruttore 🔤 Lettering del +. Per i **progetti** la scena la "
     "disegna 🌈 FLUX.3 klein senza parole, 👁 Qwen3-VL 4B trova le parti e lo strumento compone etichette, spiegazioni, frecce e "
     "nota con caratteri veri; il titolo lo disegna 🌿 MOSS-Image, 👁 Qwen3-VL 4B lo rilegge e, se è sbagliato, si rifà una "
     "volta. Se il messaggio non dice lo stile del progetto, compare una finestra con **32 stili e «✨ Custom»** (uno stile "
     "nuovo, inventato sul momento o scritto da te in «Other»). Le parole le scrive il modello della chat, nella tua lingua. I "
     "caratteri e titolo si accordano allo stile, anche a quelli del menu Image, e cambiano un poco ogni volta. **Bozza**: "
     "«in bozza» nel messaggio, o la voce «bozza» del menu 📏 Dimensione, dà una prova piccola e veloce.",
     ["«Fammi un progetto di una macchina che spreme le lenticchie, con spiegazioni divertenti» (chiede lo stile)",
      "il **tono** lo decidi tu: senza dire niente il progetto è serio; «… con tono ironico», «… per bambini» per averlo diverso. Il riquadro «Attenzione» esce circa una volta su 10, oppure quando lo chiedi («… con un avviso»)",
      "«Un **blueprint** di…», «stile Leonardo», «come un brevetto dell'Ottocento», «steampunk», «a fumetti», «isometrico»; anche "
      "«villaggio fiammingo», «miniatura», «heavy metal», «art déco», «costruttivista», «circo», «lavagna», «pixel art», «plastilina», "
      "«istruzioni di montaggio», «anni '70», «cubista», «synthwave», «linoleografia», «disegno tecnico», «libro illustrato», "
      "«cyberpunk», «schizzo a china», «vaso greco», «scultura di ghiaccio»",
      "«Progetto di una macchina… in stile Bruegel» (o qualunque stile del menu Image); «… con lettere gotiche» per decidere il carattere",
      "«… in bozza»: prova rapida; poi «ora fallo in versione definitiva» (è un disegno nuovo, non la bozza ingrandita)",
      "«… e inventa uno stile» (senza finestra, ogni volta diverso); «rifallo» tiene lo stile di prima",
      "«… con un titolo semplice»: titolo scritto con il carattere invece che disegnato",
      "«… titolo in basso a destra», «… si chiama La Stiratrice, inventore Mario Rossi» (senza nome lo inventa il modello; "
      "l'inventore compare solo se lo dici)",
      "«Disegna un gatto e scrivici sotto CIAO» (la scritta si appoggia sull'immagine, che resta com'è)",
      "«Un poster vintage con la scritta VISITA GENOVA», «scrivi CHIUSO sull'insegna del negozio»"]),
    ("musica_acestep", "🎵 Music", "Canzoni con voce e testo, anche in italiano, con ACE-Step 1.5 (servizio "
     "ace-server nel container ai). Mostra in chat le fasi (composizione, sintesi) con la stima del tempo e poi il lettore.",
     ["«Fai una canzone pop italiana su una mattina in città, voce femminile, chitarra acustica»",
      "«…variante bozza» per sentire prima un'idea, «…variante massima» per la versione da tenere",
      "dando il testo: «usa questo testo: [Verse] … [Chorus] …»",
      "un genere dal menu 🎸 Stile (Chat Controls → Valves → 🎵 Music), anche Blues e Reggae (variante base) e Country (senza LoRA)",
      "per rifare una canzone accendere anche 🎛️ Remix (sotto)"]),
    ("remix_acestep", "🎛️ Remix", "Rifà una canzone della conversazione o un file audio allegato con ACE-Step: remix in un "
     "altro stile, cover, rifacimento di un pezzo, allungamento, aggiunta o estrazione di una parte, arrangiamento intorno a una "
     "parte isolata; e separa voce e strumenti con Demucs. Separato da Music "
     "per risparmiare contesto: si accende dal sottomenu **Tools** solo quando serve, anche senza Music. "
     "Ha le stesse impostazioni di Music, ma sono sue (i tuoi menu di Music non valgono qui).",
     ["dopo una canzone, o allegando un MP3: «rifalla in versione jazz» (rifai_canzone remix, variante veloce, 2-4 min)",
      "«separa la voce dalla base», «dividila in 4 tracce», «in 6 tracce» con chitarra e piano (separa_tracce, Demucs, 1-2 min)",
      "«rifai da 20 a 35 secondi», «allungala di 30 secondi», «fanne una cover rock» (rifai_canzone repaint / extend / cover)",
      "«aggiungi la batteria», «tieni solo la voce», «costruisci un arrangiamento intorno a questa voce» (rifai_canzone "
      "add / extract / complete, con la DiT base a 50 passi: più lento)"]),
    ("suoni_stable_audio", "🔊 Sounds", "Musica strumentale, loop esatti ed effetti sonori, senza voce "
     "cantata: Stable Audio 3 small e medium, Magenta RealTime 3 e MOSS-SoundEffect v2.",
     ["«Una base lo-fi hip hop di 30 secondi con piano elettrico»",
      "«Un loop di batteria di 8 battute a 90 bpm» (loop esatto, ripetibile senza stacco)",
      "«L'effetto di una porta di legno che cigola, con MOSS»",
      "«Una scena: stazione, annuncio “The train to Milan is arriving on platform four”, freni e passi»"]),
    ("documenti", "📄 Documents", "Documenti PDF, DOCX, ODT, HTML, Markdown e PPTX; fogli XLSX, ODS e CSV; grafici "
     "(HTML interattivo, SVG, PNG), diagrammi Mermaid o Graphviz e figure esatte disegnate in SVG dal modello "
     "(geometria, teoremi, schemi con misure) (SVG, PNG). Lavora nel container strumenti, senza "
     "internet. Sotto la risposta compare un pannello con l'anteprima e un pulsante per ogni file, sempre anche il "
     "sorgente (.md, .mmd, .dot, .json).",
     ["«Fammi un PDF con il riepilogo di questa conversazione, con una tabella e un grafico a barre»",
      "«Un foglio ODS con queste spese divise per mese, con i totali»",
      "«Un diagramma di flusso del processo di approvazione» (create_diagram, Mermaid)",
      "«Spiegami con un grafico il teorema di Pitagora» (create_diagram, SVG: triangolo e quadrati esatti)",
      "«Un grafico a linee di questi valori» (create_chart: HTML, SVG e PNG)"]),
    ("web", "🌐 Web", "Ricerca sul web con SearXNG (container searxng, senza tracciamento) e lettura delle pagine "
     "(testo principale di HTML e PDF), con risultati corti adatti ai contesti piccoli.",
     ["«Cerca le novità di Open WebUI di questo mese e dammi i link»",
      "«Leggi questa pagina e riassumila: https://…»"]),
    ("libri", "📚 Books", "Traduce un libro intero in formato EPUB, in sottofondo: dura ore, continua a chat chiusa e, se si "
     "interrompe (anche spegnendo il PC), riprende da dov'era. 💎 Gemma 4 legge il libro e annota personaggi e termini, 🌍 Hy-MT3 "
     "traduce. Il libro tradotto conserva impaginazione, immagini e indice. Un libro per volta; intanto le chat aspettano di più. "
     "Solo EPUB senza protezione (DRM), non PDF né MOBI. Lo accende 🧰 Auto tools, o l'interruttore 📚 Books del +.",
     ["allegando un EPUB: «Traduci questo libro» (in italiano) o «… in francese»",
      "«A che punto è il libro?» (quando è finito, la risposta dà il file da scaricare)", "«Ferma la traduzione»"]),
]

ALTRO = ["## 💻 Terminal", "",
         "Un computer Linux di prova (container strumenti, Open Terminal) con Python, pandoc, LibreOffice, mermaid e "
         "graphviz, senza internet: il modello ci scrive file ed esegue comandi. Si accende dal menu **+** → **Machine** → "
         "💻 strumenti. Aggiunge 7 strumenti alla "
         "richiesta (circa 1500 token; le ricerche si fanno con i comandi, grep e find): meglio con i modelli a 32k. I file stanno sul PC in **~/AI/terminale** (i file da dargli "
         "vanno in ~/AI/terminale/ingresso).", "",
         "## 📥 Export files (pulsante sotto ogni risposta)", "",
         "Salva i blocchi della risposta come file: diagrammi Mermaid e Graphviz in SVG, PNG e sorgente, grafici in "
         "HTML, SVG e PNG, SVG anche in PNG, codice con l'estensione giusta, più la risposta intera in Markdown e PDF. "
         "I file compaiono in un pannello sotto la risposta, con un pulsante per scaricarli.", "",
         "## 📁 Dove sono i file sul PC", "",
         "- **~/AI/terminale/documenti/**: una cartella per ogni lavoro di Documents ed Export (`aaaammgg-hhmmss-nome`).",
         "- **~/AI/terminale/ingresso/**: file da far leggere al modello con il Terminal acceso.",
         "- **~/AI/file-della-chat/**: tutto quello che è caricato o generato in chat (immagini, canzoni, suoni, allegati).", ""]


def leggi_parametri():
    """Parametri veri degli strumenti, letti nel container open-webui (che ha pydantic e le dipendenze)."""
    for f, *_ in STRUMENTI:
        subprocess.run(["docker", "cp", os.path.join(QUI, f + ".py"), f"open-webui:/tmp/guida-{f}.py"], check=True)
    codice = r'''
import importlib.util, json, sys
out = {}
for f in sys.argv[1:]:
    s = importlib.util.spec_from_file_location(f, f"/tmp/guida-{f}.py"); m = importlib.util.module_from_spec(s)
    s.loader.exec_module(m)
    d = {}
    for cl in ("Valves", "UserValves"):
        d[cl] = [{"nome": n, "titolo": x.title or n, "predefinito": "(nascosta)" if "key" in n else x.default,
                  "descrizione": x.description or "", "opzioni": (x.json_schema_extra or {}).get("enum")}
                 for n, x in getattr(getattr(m.Tools, cl, None), "model_fields", {}).items()]
    out[f] = d
print(json.dumps(out, ensure_ascii=False))
'''
    p = subprocess.run(["docker", "exec", "open-webui", "python3", "-c", codice, *[s[0] for s in STRUMENTI]],
                       capture_output=True, text=True, check=True)
    return json.loads(p.stdout)


def cella(s):
    return str(s).replace("|", "/").replace("\n", " ")


def guida_strumenti():
    par = leggi_parametri()
    r = ["# 🧰 Guida agli strumenti", "",
         f"Aggiornata il {OGGI}. **Gli strumenti li accende 🧰 Auto tools** (interruttore del menu **+** sotto la "
         "casella del messaggio, acceso di serie): prima della risposta 💧 Gemma 4 E4B legge il messaggio e accende quelli che "
         "servono (Images, Lettering, Retouch, Music e Sounds insieme, Remix, Documents; Web solo con un link o se chiedi di "
         "cercare), lo scrive sopra la risposta («Auto tools: Images on») e restano accesi per tutta la chat; il tempo della "
         "scelta è nella riga ⏱ («scelta strumenti»). Se non li riconosce, si accendono a mano: 🔤 **Lettering**, 🪄 **Retouch**, "
         "📄 **Documents** e 🌐 **Web** nel menu **+**, la voce **Image** (che serve anche a scegliere il modello di immagini), "
         "gli altri dal sottomenu **Tools**, il terminale dalla voce "
         "**Machine**, e restano accesi per tutta la chat. Spenti non occupano contesto; accesi, la descrizione di ognuno costa qualche centinaio di "
         "token, quindi conviene accendere solo quelli che servono. Poi basta chiedere: il modello li chiama da solo. "
         "Ci sono due tipi di parametri, con un'icona che li fa riconoscere:", "",
         "- **I tuoi menu** (valgono solo per te): nella chat **Chat Controls → Valves → nome dello strumento**. Se nel "
         "messaggio chiedi qualcosa di diverso (formato, variante, modello), vale il messaggio. ⭐ = consigliato.",
         "- **Impostazioni dell'amministratore** (valgono per tutti): **Workspace → Tools → ⚙️ accanto allo strumento**. "
         "Di solito non vanno toccate.", ""]
    for f, titolo, cosa, esempi in STRUMENTI:
        p = par[f]
        r += [f"## {titolo}", "", cosa, "", "**Come chiederlo:**", ""] + [f"- {e}" for e in esempi] + [""]
        if p["UserValves"]:
            r += [f"### I tuoi menu (Chat Controls → Valves → {titolo})", "", "| Menu | A che cosa serve | Scelte |", "|---|---|---|"]
            for x in p["UserValves"]:
                scelte = "<br>".join(cella(o) for o in (x["opzioni"] or []))
                r.append(f"| **{cella(x['titolo'])}** | {cella(x['descrizione'])} | {scelte} |")
            r.append("")
        r += [f"### Impostazioni dell'amministratore", "", "| Parametro | Valore | A che cosa serve |", "|---|---|---|"]
        for x in p["Valves"]:
            val = x["predefinito"]
            val = "sì" if val is True else "no" if val is False else (val if val != "" else "(vuoto)")
            r.append(f"| {cella(x['titolo'])} | `{cella(val)}` | {cella(x['descrizione'])} |")
        r.append("")
    r += ALTRO
    r += ["I valori mostrati sono quelli di serie dello strumento; se l'amministratore ne cambia uno, vale il suo.", ""]
    return "\n".join(r)


# ---------------------------------------------------------------- pubblicazione
def pubblica(titolo, md, vecchi=()):
    html = subprocess.run(["docker", "exec", "-i", "open-webui", "python3", "-c",
                           "import sys,markdown; print(markdown.markdown(sys.stdin.read(), extensions=['tables']))"],
                          input=md, capture_output=True, text=True, check=True).stdout
    contenuto = {"json": None, "html": html, "md": md}
    note = [n for n in api("GET", "/api/v1/notes/") if n.get("title") in (titolo, *vecchi)]
    if note:
        nid = note[0]["id"]
        pag = api("GET", f"/api/v1/notes/{nid}")["data"]["pages"][0]
        api("POST", f"/api/v1/notes/{nid}/update", {"title": titolo, "data": {"content": contenuto}, "page_id": pag["id"],
                                                    "page_revision": int(pag.get("revision") or 0)})
        print("aggiornata:", titolo, nid)
    else:
        r = api("POST", "/api/v1/notes/create", {"title": titolo, "data": {"content": contenuto}, "access_grants": []})
        print("creata:", titolo, r["id"])


def main():
    for nome, titolo, md in (("guida-modelli.md", "📘 Guida ai modelli", guida_modelli()),
                             ("guida-strumenti.md", "🧰 Guida agli strumenti", guida_strumenti())):
        open(os.path.join(QUI, nome), "w", encoding="utf-8").write(md)
        pubblica(titolo, md)


if __name__ == "__main__":
    main()
