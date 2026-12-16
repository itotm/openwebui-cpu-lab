#!/usr/bin/env python3
"""Writes the in-app note "Guida agli strumenti" from the Open WebUI tools: for each tool what it does, how to ask
for it, the user menus (UserValves) and the admin settings (Valves) with title, value and description taken from the
pydantic schema in the code.
Runs INSIDE the open-webui container (pydantic is there):  python3 guida_strumenti.py < sorgenti.json > guida.md
sorgenti.json = {"immagini_sdcpp": "<code>", ...} in the order of the guide."""
import json, sys, types

INTRO = {'immagini_sdcpp': "Crea e modifica immagini (stable-diffusion.cpp). **È sempre acceso**. Per ingrandire, togliere lo sfondo, sistemare i visi e convertire in SVG c'è 🪄 Retouch. Il modello si sceglie, se vuoi, dal menu «Choose image model» del pulsante **Image** (acceso e con una voce scelta): i modelli sono divisi per uso, in ogni gruppo il ✅ segna quello consigliato, poi gli altri dal più veloce al più lento, tra parentesi il tempo con la dimensione predefinita (592×448); le voci 🖌 sono stili. Se nel menu non scegli niente e nel messaggio non nomini né un modello né uno stile, **lo strumento chiede** con una scelta multipla di 10 voci (prima 🎨 FLUX.2 klein 9B, circa 1m30, poi Z-Image, Qwen-Image, Anima, alcuni stili e Mage-Flow); per le modifiche FLUX.2 klein 4B. Chi sceglie il modello: **una voce scelta nel menu vince su tutto**, anche su un modello nominato nel messaggio (la riga di stato lo dice); con **Auto** nel menu vale il modello nominato nel messaggio («fallo con RealVisXL», «con flux») o lo stile chiesto; **se non nomini né un modello né uno stile** (e il menu 🖌 Stile è vuoto) **compare la scelta multipla** (uno stile aggiunto di sua iniziativa dal modello di chat non conta). Anche uno stile scritto che non c'è («alla maniera di Botero») fa comparire la scelta. La scelta multipla compare anche nei casi dubbi: un nome che vale per più modelli («flux» = klein 4B o 9B, «anima», «illustrious»; «sdxl» è SDXL 1.0 base), un modello che non esiste, uno stile chiesto che non gira sul modello nominato, una modifica chiesta a un modello che non sa modificare (anche quello del menu). La prima opzione è la consigliata, «Other» serve a scrivere un altro nome; senza risposta in 4 minuti, o con Cancel, non si fa niente. Passando il mouse su una voce del menu, o su un'opzione della scelta, compare un'immagine di esempio con la descrizione (sul telefono: tocca la ⓘ). Uno stile si può anche nominare nel messaggio («stile acquerello») o basta descriverlo («come un fumetto francese», «un dipinto a olio»). Gli stili hanno nomi italiani che dicono il genere (Fumetto franco-belga, Fumetto americano d'epoca, Pittura fantasy epica…; valgono anche i nomi inglesi, Franco-Belgian comic…) e si riconoscono anche dai riferimenti («fumetto francese», «bande dessinée», «acquerello», «Corto Maltese», «come Tintin», «foto su pellicola», «stile Raffaello»); parole generiche da sole («foto», «pittura») non scelgono uno stile. I modelli di immagini capiscono soprattutto l'inglese: se il modello di chat scrive il prompt in italiano o in un'altra lingua, lo strumento lo fa tradurre a 💧 Gemma 4 E2B (1-2 s; nomi e scritte tra virgolette restano come sono). Mostra in chat l'avanzamento, un'anteprima durante il disegno e i tempi delle fasi.", 'ritocchi_sdcpp': "Ingrandisce le immagini della chat e toglie lo sfondo (stable-diffusion.cpp; lo sfondo con BiRefNet). **Si accende dal menu +** con l'interruttore **🪄 Retouch**, spento all'inizio di ogni chat: è separato da Images perché le sue descrizioni (circa 240 token) peserebbero su ogni richiesta. Stesso codice e stesse impostazioni dell'amministratore di Images (ingrandimento, sfondo, SeedVR2).", 'musica_acestep': 'Canzoni con voce e testo, anche in italiano, con ACE-Step 1.5 (servizio ace-server nel container ai) o con ACE-Music V1 Flash (variante ace-music). Mostra in chat le fasi (composizione, sintesi) con la stima del tempo e poi il lettore. Rifà anche una canzone della chat o un audio allegato (remix, cover, un tratto da rifare, allungamento) e separa voce e strumenti (Demucs): queste due cose sono nello strumento 🎛️ Remix, così con Music acceso il modello legge meno istruzioni. Gli stili LoRA sono nel menu «🎸 Stile».', 'remix_acestep': 'Rifà una canzone della chat o un audio allegato con ACE-Step (remix in un altro stile, cover, un tratto da rifare, allungamento, aggiunta o estrazione di una parte) e separa voce e strumenti (Demucs). Separato da 🎵 Music per risparmiare contesto: si accende da **+ → Tools** solo quando serve, anche senza Music. Stesso codice di Music: i suoi menu sono come quelli di Music, ma sono suoi.', 'suoni_stable_audio': 'Musica strumentale, loop esatti, effetti sonori e scene sonore, senza voce cantata: Stable Audio 3 small e medium, Magenta RealTime 3, MOSS-SoundEffect v2 (tre livelli) e MiDashengLM-Gen. Il prompt va in inglese: lo traduce il modello di chat.', 'video_sdcpp': "Video brevi con audio, da testo, da un'immagine iniziale (e finale) o con persone e oggetti presi da immagini di riferimento: MiniMax-H3 Flash, H3 Ref, H3 pruned e LTX-2.3. Su CPU sono lenti: decine di minuti per pochi secondi.", 'documenti': "PDF, Word (DOCX), LibreOffice (ODT), PowerPoint (PPTX), HTML e Markdown da un testo (anche con grafici e diagrammi dentro), fogli di calcolo XLSX/ODS/CSV (con formule e un grafico), grafici (HTML interattivo, SVG, PNG) e diagrammi Mermaid o Graphviz (SVG, PNG). Il lavoro lo fa il container Open Terminal. Sotto la risposta compare un pannello con l'anteprima e un pulsante di download per ogni file, sempre anche il sorgente (.md, .mmd, .dot, .json); i file restano anche nel terminale (cartella documenti, una sottocartella per lavoro).", 'web': "Ricerca sul web con SearXNG (container searxng, privato) e lettura delle pagine (testo principale di HTML e PDF), con risultati corti e le fonti numerate sotto la risposta. Non legge indirizzi di reti private.", 'visi_photomaker': 'Immagini nuove con il volto di una persona presa da 1–4 sue foto allegate (PhotoMaker su RealVisXL): nuova scena, vestiti o stile. Per ritoccare una sola foto si usa la modifica di Images.'}
COME = {
    "immagini_sdcpp": ("🎨 Images", [
        "«Fammi un'immagine di una volpe nel bosco all'alba, verticale 9:16» (generate_image)",
        "allegando una foto: «togli la persona sullo sfondo» (edit_image; fino a 3 immagini di partenza, 16 con MiniMax)",
        "una voce 🖌 scelta nel menu Image vince anche sugli stili scritti nel messaggio; anche lo stile del menu 🖌 Stile vince su quello scritto nel messaggio (con un modello scelto nel menu Image, solo se gira su quel modello); «non in stile manga» e un nome che è il soggetto («disegna Tintin») non lo cambiano: per lo stile scrivi «in stile Tintin»",
        "«rifallo in stile foto 35mm»: immagine nuova con lo stesso soggetto, posa e inquadratura cambiano",
        "«…come un fumetto francese» (stile Fumetto franco-belga), «…ad acquerello» (Acquerello), «…in stile manga» (Manga in bianco e nero), «…in stile webtoon» (Manhwa e webtoon), «…pittura cinese» (Pittura cinese a inchiostro), «…in stile sumi-e» (Sumi-e a inchiostro), «…come una stampa ukiyo-e» (Stampa ukiyo-e), «…in stile liberty» (Liberty), «…di plastilina» (Pupazzi di plastilina), «…stile risograph» (Stampa risograph), «…in stile Alla Van Gogh» o «…alla Vermeer» (stili dei pittori: il nome da solo è il soggetto), «…in stile medievale» (Pittura medievale), «…impressionismo» (Impressionismo), «…una carta dei tarocchi» (Carta dei tarocchi), «…come un manifesto sovietico» (Manifesto sovietico), «…come un dipinto fantasy epico» (Pittura fantasy epica), «…come Corto Maltese» (Fumetto ad acquerello alla Pratt), «…alla Tintin» (Fumetto a linea chiara), «…foto su pellicola» (Foto su pellicola 35 mm), «…scena da film» (Fotogramma da film), «…Technicolor» (Film in Technicolor), «…foto realistica» (Foto di tutti i giorni) (oppure il menu «🖌 Stile», che vale per tutte le immagini finché non lo cambi, oppure una voce 🖌 nei gruppi del menu delle immagini: Photos, Art & painting, Anime & manga, Comics, Pixel art & icons). Ogni stile funziona su una famiglia di modelli: se nel menu hai scelto un modello della stessa famiglia (per esempio Vintage American comic con BEYOND REALITY, Retro PC-98 anime con Anima 1.2) si usa quello; con un altro modello scelto nel menu vale il modello e lo stile no (la riga di stato lo dice); con Auto si passa al modello dello stile; con un modello nominato nel messaggio che non va con lo stile compare la scelta multipla",
        "«…fallo con RealVisXL» (rapido, 45s), «…con Qwen-Image 2.1» (la qualità migliore, 2m30), «…con Mage-Flow» (scritte, rapido), «…con Ideogram 4.6» (manifesti e titoli grandi, sempre da 768 px, 3m40), «…con Raehoshi» (anime, 1m15), «…con SDXL» (SDXL 1.0 base, 1m10), «…con DreamShaper» (1m15), «…con SD 1.5» (1m15, sempre con la seconda passata): vale solo con Auto nel menu Image; i nomi sono quelli del menu, bastano anche «flux», «anima», «illustrious» (se indicano più modelli compare la scelta multipla)"]),
    "ritocchi_sdcpp": ("🪄 Retouch", [
        "«Ingrandisci questa immagine» (upscale_image, ×4 senza ridisegnarla, meno di un minuto)",
        "«Ingrandisci con la massima qualità / con i dettagli fini» (upscale_image fine: SeedVR2 3B ×2 ridisegna pori, ciglia e trame; meglio sulle foto, 5–15 minuti, immagini fino a circa 768×768)",
        "«Togli lo sfondo» (remove_background, PNG trasparente in circa 6 s con BiRefNet lite): su un'immagine fatta prima nella chat, oppure su una foto allegata scegliendo un modello di chat che vede le immagini (💎 Gemma 4, 👁️ … · images); funziona su un soggetto staccato, non su una scena intera",
        "«Sistema i visi» (fix_faces, circa 45 s a viso): ridisegna i visi piccoli o rovinati; solo foto, non disegni",
        "«Trasforma in SVG» (image_to_svg, circa 1 minuto): icone, loghi, grafici e schemi semplici; l'SVG appare nella chat e si scarica. Non va bene per le foto",
        "«Fanne un'altra versione» (image_to_svg, circa 1 minuto): la stessa immagine dà sempre lo stesso SVG; così se ne ha uno diverso, uno per richiesta"]),
    "musica_acestep": ("🎵 Music", [
        "«Fai una canzone pop italiana su una mattina in città, voce femminile, chitarra acustica»",
        "«…variante bozza» per sentire prima un'idea, «…variante massima» per la versione da tenere",
        "«…con ACE-Music» o variante ace-music: un altro modello (ACE-Music V1 Flash), circa 15 minuti per 60 s e quasi un'ora per 2:30 (il tempo massimo cresce con la stima); niente stili né remix",
        "dando il testo: «usa questo testo: [Verse] … [Chorus] …»",
        "stile LoRA: menu «🎸 Stile» (un solo stile per volta) oppure per nome nel messaggio: «…stile Eurobeat», «…genere jazz», «…voce a cappella»; c'è la versione per la 2B e per la XL, si usa quella della variante",
        "per rifare una canzone o separarne le tracce: strumento 🎛️ Remix (sotto), anche con Music spento"]),
    "remix_acestep": ("🎛️ Remix", [
        "sull'ultima canzone della chat o su un audio allegato: «fanne un remix jazz», «una cover folk», «rifai i secondi 20–35 con un assolo di chitarra», «allungala di 30 secondi» (rifai_canzone)",
        "«Separa la voce dalla base», «…in 4 tracce», «…in 6 tracce» (anche chitarra e piano), «…versione migliore» (separa_tracce: 60 s di brano in circa 20 s, la migliore in circa 75 s; ogni traccia con il suo lettore e il download)",
        "su un brano: «aggiungi una chitarra elettrica» (lego), «estrai solo la batteria» (extract), «completa l'arrangiamento intorno a questa voce» (complete); usano la DiT base, qualche minuto in più",
        "rifai_canzone (remix, cover, allungamento, aggiungi…) usa la variante veloce se non ne chiedi un'altra (2–4 minuti)"]),
    "suoni_stable_audio": ("🔊 Sounds", [
        "«Una base lo-fi hip hop di 30 secondi con piano elettrico»",
        "«Un loop di batteria di 8 battute a 90 bpm» (loop esatto, si ripete senza stacco)",
        "«L'effetto di una porta di legno che cigola, con MOSS alta»",
        "«Una scena: stazione, annuncio “The train to Milan is arriving on platform four”, freni e passi»"]),
    "video_sdcpp": ("🎬 Video", [
        "«Fai un video di 3 secondi di un gatto che salta su un divano»",
        "allegando un'immagine: «animala: le foglie si muovono col vento» (immagine iniziale; anche una finale)",
        "allegando foto di persone o oggetti: «loro due che ballano in una piazza» (riferimenti, H3 Ref)"]),
    "visi_photomaker": ("🙂 Faces", [
        "allegando 1–4 foto di una persona: «mettila su una spiaggia al tramonto, in stile acquerello»",
        "«…più somigliante» o «…più libero» cambia quanto conta il volto rispetto allo stile"]),
    "documenti": ("📄 Documents", [
        "«Fammi un PDF con la ricetta della carbonara» (create_document; anche «in Word», «in ODT», «come presentazione»)",
        "«Crea un foglio ODS delle spese di dicembre con il totale» (create_spreadsheet; xlsx, ods o csv)",
        "«Disegna il diagramma di flusso di…» (create_diagram; Mermaid o Graphviz: SVG, PNG e sorgente)",
        "«Fammi un grafico a barre delle temperature medie di Madrid da gennaio a giugno» (create_chart: HTML, SVG, PNG, JSON)"]),
    "web": ("🌐 Web", [
        "«Cerca le novità di Open WebUI di questo mese» (search_web, poi fetch_url sulle pagine utili)",
        "«Leggi questa pagina e riassumila: https://…» (fetch_url; anche PDF)"]),
}
sorgenti = json.load(sys.stdin)
out = ["# 🧰 Guida agli strumenti", "",
       "**🎨 Images è sempre acceso**: il pulsante **Image** del **+** serve solo a scegliere un modello dal menu (senza scelta lo decide lo strumento). **Gli altri strumenti sono spenti all'inizio di ogni chat**: 🪄 Retouch si accende con il suo interruttore nel **+**, gli altri da **+ → Tools**. Poi si chiede in chat e il modello li chiama da solo. Spenti costano zero: un «ciao» costa circa 630 token (830 con 🪄 Retouch acceso), quasi tutti di Images, e restano in cache da una chat all'altra.", "",
       "| Nel + | Che cosa fa |",
       "|---|---|",
       "| **Image** (con «Choose image model») | sceglie il modello di 🎨 Images, che è sempre acceso (facoltativo) |",
       "| **🪄 Retouch** (interruttore) | ingrandisce le immagini, toglie lo sfondo, sistema i visi nelle foto, converte icone e schemi in SVG |",
       "| **Tools → Music**, **🎛️ Remix**, **Sounds**, **Video**, **Faces** | gli strumenti omonimi (Remix: rifà o separa una canzone) |",
       "| **Tools → Documents** | file PDF, Word, LibreOffice, PowerPoint, fogli di calcolo, grafici, diagrammi |",
       "| **Tools → Web** | ricerca web con SearXNG (container searxng) e lettura delle pagine |",
       "| **Machines → 🖥️ Terminal** | il container Open Terminal: il modello esegue comandi; pannello file per caricare, "
       "vedere e scaricare file (anche `outputs/`, le uscite dell'IA in sola lettura, e `inputs/`). Aggiunge circa 1150 token (le ricerche il modello le fa con i comandi grep e find) |", "",
       "Accendere o spegnere uno strumento a metà chat fa rileggere al modello tutta la conversazione una volta. "
       "Se chiedi qualcosa con lo strumento spento, il modello ti dice quale interruttore accendere.", "",
       "Senza accendere niente:", "",
       "- **Data e ora**: la data è nel prompt di sistema, l'ora la aggiunge in fondo al tuo messaggio un filtro invisibile "
       "(«Current time»), così il modello sa che ore sono senza rileggere la conversazione.",
       "- **Pulsante ⬇️ Export files** sotto ogni risposta (freccia in un vassoio, accanto a copia e rigenera): salva la "
       "risposta in Markdown e PDF e ogni blocco come file (un diagramma Mermaid come SVG, PNG e .mmd, un grafico, il "
       "codice con la sua estensione), nello stesso pannello di Documents. Non passa dal modello e non costa token.",
       "- Se nella stessa chat chiedi due immagini (o due video, due suoni) con modelli diversi, la seconda aspetta che "
       "finisca la prima: la riga di stato dice «in coda, aspetto che finisca un'altra generazione».", "",
       "Ci sono due tipi di parametri, con un'icona che li fa riconoscere:", "",
       "- **I tuoi menu** (valgono solo per te): nella chat **Chat Controls → Valves → nome dello strumento**. Se nel "
       "messaggio chiedi qualcosa di diverso (formato, variante, modello), vale il messaggio. ⭐ = consigliato.",
       "- **Impostazioni dell'amministratore** (valgono per tutti): **Workspace → Tools → ⚙️ accanto allo strumento**. "
       "Di solito non vanno toccate.", "",
       "I modelli e i tempi sono spiegati nella nota **📘 Guida ai modelli**.", ""]


def cella(s):
    return str(s).replace("|", "\\|").replace("\n", " ")


for nome, codice in sorgenti.items():
    mod = types.ModuleType(nome)
    exec(compile(codice, nome, "exec"), mod.__dict__)
    T = mod.Tools
    titolo, esempi = COME[nome]
    descr = INTRO[nome]
    versione = next((r.split(":", 1)[1].strip() for r in codice.splitlines() if r.startswith("version:")), "")
    out += [f"## {titolo}", "", f"{descr} (versione {versione})", "", "**Come chiederlo:**", ""]
    out += [f"- {e}" for e in esempi] + [""]
    if nome in ("ritocchi_sdcpp", "remix_acestep"):  # stesso codice di Images / di Music: menu e impostazioni sono quelli della sezione di Images
        continue
    for cls, intesta in (("UserValves", f"### I tuoi menu (Chat Controls → Valves → {titolo})"),
                         ("Valves", "### Impostazioni dell'amministratore")):
        if not hasattr(T, cls):  # Documents e Web non hanno menu dell'utente
            continue
        sch = getattr(T, cls).model_json_schema()
        props = sch.get("properties") or {}
        if not props:
            continue
        out += [intesta, ""]
        if cls == "UserValves":
            out += ["| Menu | A che cosa serve | Scelte |", "|---|---|---|"]
            for k, p in props.items():
                scelte = p.get("enum") or (p.get("anyOf") or [{}])[0].get("enum") or []
                out.append(f"| **{cella(p.get('title', k))}** | {cella(p.get('description', ''))} | "
                           f"{'<br>'.join(cella(s) for s in scelte) if scelte else cella(p.get('default', ''))} |")
        else:
            out += ["| Parametro | Valore | A che cosa serve |", "|---|---|---|"]
            for k, p in props.items():
                v = p.get("default", "")
                v = "(nascosta)" if "key" in k and v else ("(vuoto)" if v in ("", None) else ("sì" if v is True else "no" if v is False else v))
                out.append(f"| {cella(p.get('title', k))} | `{cella(v)}` | {cella(p.get('description', ''))} |")
        out.append("")
out += ["I valori mostrati sono quelli di serie degli strumenti; l'amministratore ha impostato solo gli indirizzi di Open "
        "Terminal e SearXNG per Documents e Web. Se l'amministratore ne cambia uno, vale il suo."]
print("\n".join(out))
