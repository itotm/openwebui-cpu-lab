#!/usr/bin/env python3
"""Writes the in-app note "Guida agli strumenti" from the Open WebUI tools: for each tool what it does, how to ask
for it, the user menus (UserValves) and the admin settings (Valves) with title, value and description taken from the
pydantic schema in the code.
Runs INSIDE the open-webui container (pydantic is there):  python3 guida_strumenti.py < sorgenti.json > guida.md
sorgenti.json = {"immagini_sdcpp": "<code>", ...} in the order of the guide."""
import json, sys, types

INTRO = {'scritte_sdcpp': "Immagini con le parole giuste: progetti e disegni con etichette e spiegazioni, titoli, didascalie, insegne. **La accende 🧰 Auto tools** se nel messaggio chiedi parole, etichette o un progetto, oppure l'interruttore 🔤 Lettering del +. Per i **progetti** la scena la disegna FLUX.3 klein, 👁️ Qwen3-VL 4B trova le parti e lo strumento compone etichette, spiegazioni, frecce e nota con caratteri veri; il titolo lo disegna 🌿 MOSS-Image, 👁 Qwen3-VL 4B lo rilegge e, se è sbagliato, si rifà una volta: circa 7–9 minuti. «Titolo semplice» = titolo scritto con il carattere, più rapido. Una **scritta in alto, in basso, al centro o a lato** la disegna a parte 🌿 MOSS-Image e si appoggia sull'immagine, che resta identica; se non c'è posto l'immagine si allunga. Nella chat restano tutte e due, senza e con la scritta: circa 6 minuti, o poco più di 2 se l'immagine c'era già. Se una parte non è nel disegno la sua etichetta resta senza freccia. Lo stile si scrive nel messaggio con le parole qui sotto; se manca, lo strumento **chiede**: i 32 stili, più «✨ Custom» per una descrizione nuova, inventata sul momento o scritta da te in «Other». Per non avere la domanda: uno stile fisso nel menu «📐 Stile dei progetti». Con un modello o uno stile scelto nel menu Image si usa quello, e caratteri, frecce e titolo si accordano allo stile: caratteri, stili e modi di disegnare il titolo hanno 4–5 parole chiave ciascuno (epoca, tecnica, tono), le parole in comune danno i candidati e 💧 Gemma 4 E4B sceglie fra alcuni estratti a caso: lo stesso stile, anche uno dei 32, dà di solito caratteri e titolo un poco diversi. La carta intorno alla scena è sempre abbastanza chiara, o abbastanza scura, da leggere bene i testi. **Bozza** (anche in Images): «in bozza» nel messaggio, o la voce «bozza» del menu 📏 Dimensione, dà una prova piccola e veloce. Il **cerchio con il dettaglio ingrandito** compare circa una volta su 5; per averlo scrivi «con un dettaglio della leva», per escluderlo «senza dettaglio».", 'immagini_sdcpp': "Crea e modifica immagini (stable-diffusion.cpp). **La accende 🧰 Auto tools** quando chiedi un'immagine, oppure a mano il pulsante **Image** del +, che non è più acceso di serie e serve soprattutto a scegliere il modello. Per ingrandire, togliere lo sfondo, sistemare i visi e convertire in SVG c'è 🪄 Retouch. Il modello si sceglie, se vuoi, dal menu «Choose image model» del pulsante **Image** (acceso e con una voce scelta): i modelli sono divisi per uso, in ogni gruppo il ✅ segna quello consigliato, poi gli altri dal più veloce al più lento, dopo il «·» il tempo indicativo con la dimensione predefinita; le voci con 🧬 o 💬 sono stili. I gruppi si aprono a fisarmonica; il simbolo dopo il nome di uno stile dice il modello su cui gira (🌈 = FLUX.3 klein) e se usa una LoRA (🧬) o solo una descrizione (💬). Se nel menu non scegli niente e nel messaggio non nomini né un modello né uno stile, **lo strumento chiede** con una scelta multipla di 10 voci (le voci da proporre le sceglie 💧 Gemma 4 E4B leggendo la richiesta); per le modifiche FLUX.2 klein 4B. Chi sceglie il modello: **una voce scelta nel menu vince su tutto**, anche su un modello nominato nel messaggio (la riga di stato lo dice); con **Auto** nel menu vale il modello nominato nel messaggio («fallo con RealVisXL», «con flux») o lo stile chiesto; **se non nomini né un modello né uno stile** (e il menu 🖌 Stile è vuoto) **compare la scelta multipla** (uno stile aggiunto di sua iniziativa dal modello di chat non conta). Anche uno stile scritto che non c'è («alla maniera di Botero») fa comparire la scelta. La scelta multipla compare anche nei casi dubbi: un nome che vale per più modelli («flux» = klein 4B o 9B, «anima», «illustrious»; «sdxl» è SDXL 1.0 base), un modello che non esiste, uno stile chiesto che non gira sul modello nominato, una modifica chiesta a un modello che non sa modificare (anche quello del menu). La prima opzione è la consigliata, «Other» serve a scrivere un altro nome; senza risposta in 4 minuti, o con Cancel, non si fa niente. Passando il mouse su una voce del menu, o su un'opzione della scelta, compare un'immagine di esempio con la descrizione (sul telefono: tocca la ⓘ). Uno stile si può anche nominare nel messaggio («stile acquerello») o basta descriverlo («come un fumetto francese», «un dipinto a olio»). Gli stili hanno nomi italiani che dicono il genere (Fumetto francese, Fumetto americano vintage, Dipinto fantasy epico…; valgono anche i nomi di prima e quelli inglesi) e si riconoscono anche dai riferimenti («fumetto francese», «bande dessinée», «acquerello», «Corto Maltese», «come Tintin», «foto su pellicola», «stile Raffaello»); parole generiche da sole («foto», «pittura») non scelgono uno stile. I modelli di immagini capiscono soprattutto l'inglese: il prompt lo scrive in inglese il modello di chat; se lo scrive in italiano o in un'altra lingua, lo strumento lo rifiuta subito e il modello lo riscrive in inglese da solo (nomi e scritte tra virgolette restano come sono). Mostra in chat l'avanzamento, un'anteprima durante il disegno e i tempi delle fasi.", 'ritocchi_sdcpp': "Ingrandisce le immagini della chat e toglie lo sfondo (stable-diffusion.cpp; lo sfondo con BiRefNet). **Si accende dal menu +** con l'interruttore **🪄 Retouch**, spento all'inizio di ogni chat: è separato da Images perché le sue descrizioni (circa 240 token) peserebbero su ogni richiesta. Stesso codice e stesse impostazioni dell'amministratore di Images (ingrandimento, sfondo, SeedVR2).", 'musica_acestep': 'Canzoni con voce e testo, anche in italiano, con ACE-Step 1.5 (servizio ace-server nel container ai) o con ACE-Music V1 Flash (variante ace-music). Mostra in chat le fasi (composizione, sintesi) con la stima del tempo e poi il lettore. Rifà anche una canzone della chat o un audio allegato (remix, cover, un tratto da rifare, allungamento) e separa voce e strumenti (Demucs): queste due cose sono nello strumento 🎛️ Remix, così con Music acceso il modello legge meno istruzioni. Gli stili LoRA sono nel menu «🎸 Stile».', 'remix_acestep': 'Rifà una canzone della chat o un audio allegato con ACE-Step (remix in un altro stile, cover, un tratto da rifare, allungamento, aggiunta o estrazione di una parte) e separa voce e strumenti (Demucs). Separato da 🎵 Music per risparmiare contesto: si accende da **+ → Tools** solo quando serve, anche senza Music. Stesso codice di Music: i suoi menu sono come quelli di Music, ma sono suoi.', 'suoni_stable_audio': 'Musica strumentale, loop esatti ed effetti sonori, senza voce cantata: Stable Audio 3 small e medium, Magenta RealTime 3 e MOSS-SoundEffect v2 (tre livelli). Il prompt va in inglese: lo traduce il modello di chat.', 'video_sdcpp': "Video brevi con audio, da testo, da un'immagine iniziale (e finale) o con persone e oggetti presi da immagini di riferimento: MiniMax-H3 Flash, H3 Ref, H3 pruned e LTX-2.5. Su CPU sono lenti: decine di minuti per pochi secondi.", 'documenti': "PDF, Word (DOCX), LibreOffice (ODT), PowerPoint (PPTX), HTML e Markdown da un testo (anche con grafici e diagrammi dentro), fogli di calcolo XLSX/ODS/CSV (con formule e un grafico), grafici (HTML interattivo, SVG, PNG) e diagrammi Mermaid o Graphviz (SVG, PNG). Anche **figure esatte** (geometria, teoremi, forme con le misure) che il modello di chat scrive direttamente in SVG: con 📄 Documents acceso, grafici e figure si disegnano sempre così e non con 🎨 Images, che sbaglia le misure. Il lavoro lo fa il container Open Terminal. Sotto la risposta compare un pannello con l'anteprima e un pulsante di download per ogni file, sempre anche il sorgente (.md, .mmd, .dot, .json); i file restano anche nel terminale (cartella documenti, una sottocartella per lavoro).", 'web': "Ricerca sul web con SearXNG (container searxng, privato) e lettura delle pagine (testo principale di HTML e PDF), con risultati corti e le fonti numerate sotto la risposta. Non legge indirizzi della rete di casa né della tailnet.", 'visi_photomaker': 'Immagini nuove con il volto di una persona presa da 1–4 sue foto allegate (PhotoMaker su RealVisXL): nuova scena, vestiti o stile. Per ritoccare una sola foto si usa la modifica di Images.'}
INTRO["libri"] = "Traduce un libro intero in formato EPUB, in sottofondo: dura ore, continua a chat chiusa e alla fine arriva una notifica. Il libro tradotto conserva impaginazione, immagini e indice. Se si interrompe, riprende da dov'era. Un libro alla volta, gli altri aspettano; intanto le chat sono più lente. Tre qualità: **veloce** (un romanzo di 140 000 parole in circa 6 ore), **consigliata** (circa 12 ore, quella di serie), **accurata** (circa 15 ore e mezza). Solo EPUB senza protezione (DRM), non PDF né MOBI."
COME = {
    "immagini_sdcpp": ("🎨 Images", [
        "«Fammi un'immagine di una volpe nel bosco all'alba, verticale 9:16» (generate_image)",
        "«Fammi una bozza di…» o «… in bozza»: con 🌈 FLUX.3 e 🎀 Fibo la disegna a metà dei lati, la ingrandisce e la rifinisce, e l'immagine esce a misura piena in poco più di un minuto; con gli altri modelli è piccola (circa 256×256, o 512×512 con quelli che più in piccolo sbagliano) e con metà passi; anche nelle modifiche e dal menu 📏 Dimensione",
        "allegando una foto: «togli la persona sullo sfondo» (edit_image; fino a 3 immagini di partenza, 16 con MiniMax): le modifiche le fa 🎀 Fibo 2.0, circa 6 minuti; per farle in meno di 3 scegli 🐇 FLUX.2 klein 4B nel menu Image",
        "«… in stile pittura a olio, **con Fibo**», oppure «fammelo con Fibo» dopo un'immagine: ogni stile parte già dal modello che gli riesce meglio (280 su 🎀 Fibo 2.0, quasi tutti gli altri su 🌈 FLUX.3), ma puoi chiedere l'altro. Per avere sempre Fibo c'è la preferenza **🎀 FLUX.3 o Fibo** (di serie il migliore per ogni stile). Vince il menu Image, poi la preferenza, poi il messaggio. Vale per 546 stili; Ghibli cupo, che ha una LoRA di FLUX.3, resta su FLUX.3",
        "«… con 8 passi», o la preferenza **👣 Passi**: più passi, più tempo. Ideogram, MOSS-Image, Krea 2 e i modelli SDXL hanno i passi fissi",
        "«… con Krea» (rapido, 2 minuti, illustrazioni) e «… con Juggernaut» (foto, 3 minuti)",
        "una voce scelta nel menu Image vince anche sugli stili scritti nel messaggio; anche lo stile del menu 🖌 Stile vince su quello scritto nel messaggio (con un modello scelto nel menu Image, solo se gira su quel modello); «non in stile manga» e un nome che è il soggetto («disegna Tintin») non lo cambiano: per lo stile scrivi «in stile Tintin»",
        "«rifallo in stile foto 35mm»: immagine nuova con lo stesso soggetto, posa e inquadratura cambiano",
        "«…come un fumetto francese» (stile Fumetto francese), «…ad acquerello» (Acquerello), «…in stile manga» (Manga in bianco e nero), «…in stile webtoon» (Manhwa), «…pittura cinese» (Inchiostro cinese), «…in stile sumi-e» (Sumi-e), «…come una stampa ukiyo-e» (Ukiyo-e), «…in stile liberty» (Art Nouveau), «…di plastilina» (Plastilina), «…stile risograph» (Stampa risograph), «…in stile Van Gogh» o «…alla Vermeer» (stili dei pittori: il nome da solo è il soggetto), «…in stile medievale» (Pittura medievale), «…impressionismo» (Impressionismo), «…una carta dei tarocchi» (Carta dei tarocchi), «…come un manifesto sovietico» (Manifesto sovietico), «…come un dipinto fantasy epico» (Dipinto fantasy epico), «…come Corto Maltese» (Pratt), «…alla Tintin» (Fumetto belga alla Tintin), «…foto su pellicola» (Foto su pellicola 35mm), «…scena da film» (Scena da film), «…Technicolor» (Film Technicolor), «…foto realistica» (Foto realistica) (oppure il menu «🖌 Stile», che vale per tutte le immagini finché non lo cambi, oppure una voce dei gruppi del menu delle immagini: 📷 Foto, 🎨 Arte e pittura, 🧵 Materiali e artigianato, 🌸 Anime e manga, 🗯 Fumetti, 🕹 Pixel art e icone…). Ogni stile funziona su una famiglia di modelli: se nel menu hai scelto un modello della stessa famiglia (per esempio Fumetto americano vintage con BEYOND REALITY, Anime retrò PC-98 con Anima 1.2b) si usa quello; con un altro modello scelto nel menu vale il modello e lo stile no (la riga di stato lo dice); con Auto si passa al modello dello stile; con un modello nominato nel messaggio che non va con lo stile compare la scelta multipla",
        "«…fallo con RealVisXL» (rapido, 45s), «…con Qwen-Image 2.1» (la qualità migliore, 4m20), «…con Mage-Flow» (scritte, rapido), «…con Ideogram 4.6» (manifesti e titoli grandi, sempre da 768 px, 3m45), «…con Raehoshi» (anime, 1m15), «…con SDXL» (SDXL 1.0 base, 1m15), «…con DreamShaper» (1m15), «…con SD 1.5» (circa 1m20, sempre con la seconda passata): vale solo con Auto nel menu Image; i nomi sono quelli del menu, bastano anche «flux», «anima», «illustrious» (se indicano più modelli compare la scelta multipla)"]),
    "scritte_sdcpp": ("🔤 Lettering", [
        "«Fammi un progetto di una macchina che spreme le lenticchie, con spiegazioni divertenti» (tavola a colori)",
        "«Un **blueprint** di…» o «una **cianografia** di…»: linee bianche su carta blu, solo se lo scrivi",
        "altri stili dei progetti: «taccuino dell'inventore» o «stile Leonardo», «come un brevetto dell'Ottocento», «steampunk», «a fumetti», «spaccato da enciclopedia», «anni '50», «isometrico», «schizzo da designer», «ologramma» o «futuristico», «storia naturale»; anche «villaggio fiammingo», «miniatura», «heavy metal», «art déco», «costruttivista», «circo», «lavagna», «pixel art», «plastilina», «istruzioni di montaggio», «anni '70», «cubista», «synthwave», «linoleografia», «disegno tecnico», «libro illustrato», «cyberpunk», «schizzo a china», «vaso greco», «scultura di ghiaccio»",
        "«Progetto di una macchina… in stile Bruegel» (o qualunque stile del menu Image): anche i caratteri e il titolo sono di quel mondo; «… con lettere gotiche» o «… con caratteri da macchina da scrivere» per deciderli tu",
        "il **tono** lo decidi tu: senza dire niente il progetto è neutro, con parole semplici; «… con tono ironico», «… serio», «… poetico», «… appena spiritoso», «… per bambini» per averlo diverso. Il riquadro «Attenzione» esce circa una volta su 10, oppure quando lo chiedi («… con un avviso»); «senza avviso» per non averlo mai",
        "«… in bozza»: prova rapida, piccola e con meno passi, per vedere composizione e testi; poi «ora fallo in versione definitiva» (è un disegno nuovo, non la bozza ingrandita)",
        "«Un poster vintage con la scritta VISITA GENOVA», «scrivi CHIUSO sull'insegna del negozio», «scrivici sotto BUON NATALE» dopo un'immagine: la scritta si controlla rileggendola, se è sbagliata si compone con un carattere vero",
        "«… e inventa uno stile»: lo stile lo inventa 🔎 Gemma 4 E4B, ogni volta diverso",
        "«… con un titolo semplice»: titolo scritto con il carattere invece che disegnato",
        "«… con il titolo in basso a destra» (o in alto, a sinistra…): il posto del titolo; il titolo grande è il nome della macchina, che si inventa se non lo dai; «… inventata dal prof. Mario Rossi»: l'inventore nel sottotitolo e dentro la scena (al lavoro sulla macchina, che la prova, che rincorre un pezzo…), solo se lo nomini; se non lo nomini non c'è nessun autore",
        "su un'immagine della chat: «metti le etichette alle parti di questa macchina»"]),
    "ritocchi_sdcpp": ("🪄 Retouch", [
        "«Ingrandisci questa immagine» (upscale_image, ×4 senza ridisegnarla, meno di un minuto)",
        "«Ingrandisci con la massima qualità» (upscale_image fine: Kandinsky ImageSR 2.0, ×2 in circa 6 minuti; «… ×4» in circa 20; immagini fino a circa 768×768)",
        "«Allarga questa immagine» (expand_image, circa 10 minuti): inventa la scena oltre i bordi e lascia intatto l'originale; di serie a destra e a sinistra, oppure «verso l'alto», «in 16:9», «… e a destra metti un faro»",
        "«Togli lo sfondo» (remove_background, PNG trasparente in circa 6 s con BiRefNet lite): su un'immagine fatta prima nella chat, oppure su una foto allegata scegliendo un modello di chat che vede le immagini (💎 Gemma 4, 👁️ … · images); funziona su un soggetto staccato, non su una scena intera",
        "«Sistema i visi» (fix_faces, circa 45 s a viso): ridisegna i visi piccoli o rovinati; solo foto, non disegni",
        "«Trasforma in SVG» (image_to_svg, circa 1 minuto): icone, loghi, grafici e schemi semplici; l'SVG appare nella chat e si scarica. Non va bene per le foto",
        "«Fanne un'altra versione» (image_to_svg, circa 1 minuto): la stessa immagine dà sempre lo stesso SVG; così se ne ha uno diverso, uno per richiesta"]),
    "musica_acestep": ("🎵 Music", [
        "«Fai una canzone pop italiana su una mattina in città, voce femminile, chitarra acustica»",
        "«…variante bozza» per sentire prima un'idea, «…variante massima» per la versione da tenere",
        "«…con ACE-Music» o variante ace-music: un altro modello (ACE-Music V1 Flash), circa 15 minuti per 60 s e quasi un'ora per 2:30 (il tempo massimo cresce con la stima); niente stili né remix",
        "dando il testo: «usa questo testo: [Verse] … [Chorus] …»",
        "«…lunga 2 minuti e 30» (anche «2:30», «90 secondi», «un minuto e mezzo»): la durata scritta nel messaggio vale sempre, fino a 10 minuti (il limite dei modelli; oltre, la canzone si accorcia e il modello lo dice); senza durata si stima dal testo",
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
    "libri": ("📚 Books", [
        "allegando un EPUB: «Traduci questo epub» (translate_book; anche «versione veloce», «la più accurata», «in inglese»)",
        "anche in un'altra chat: «A che punto è il libro?» (book_status; se è finito dà il file da scaricare)",
        "«Annulla la traduzione» (cancel_book). Riallegando lo stesso EPUB e chiedendo di nuovo la stessa qualità, riprende da dov'era"]),
}
sorgenti = json.load(sys.stdin)
# Le valvole salvate in Open WebUI (Images ha stili, LoRA e prompt lì, non nel codice)
SALVATE = sorgenti.pop("_valvole", {})
out = ["# 🧰 Guida agli strumenti", "",
       "Le novità, giorno per giorno, "
       "sono in fondo alla nota **📘 Guida ai modelli**. **All'inizio di ogni chat gli strumenti sono tutti spenti** e "
       "🧰 Auto tools accende quelli che servono al messaggio: si chiede in chat e il modello li chiama da solo. A mano si "
       "accendono dal **+**: 🎨 Images con il pulsante Image (il suo menu «Choose image model» sceglie anche il modello), "
       "🔤 Lettering, 🪄 Retouch, 📄 Documents, 🌐 Web e 📚 Books con il loro interruttore, gli altri da **+ → Tools**. Spenti costano zero; "
       "accesi, ognuno aggiunge da 150 a 600 token al prompt (circa 1500 il Terminal), letti una volta e poi tenuti in memoria.", "",
       "| Nel + | Che cosa fa |",
       "|---|---|",
       "| **Image** (con «Choose image model») | accende a mano 🎨 Images e ne sceglie il modello (facoltativo: senza, la accende Auto tools) |",
       "| **🧰 Auto tools** (interruttore, acceso di serie) | legge il messaggio e accende gli strumenti che servono: Images, Lettering, Retouch, Faces, Video, Music e Sounds (insieme), Remix, Documents, Web. Lo scrive sopra la risposta («Auto tools: Music, Sounds on») e restano accesi per tutta la chat. Lettering solo se chiedi parole, etichette o un progetto: «un adesivo per pubblicizzare…» accende solo Images. Web solo se c'è un link o chiedi di cercare; il Terminal si accende a mano. Gli interruttori accesi a mano valgono sempre |",
       "| **🪄 Retouch** (interruttore) | ingrandisce le immagini, toglie lo sfondo, sistema i visi nelle foto, converte icone e schemi in SVG |",
       "| **Tools → Music**, **🎛️ Remix**, **Sounds**, **Video**, **Faces** | gli strumenti omonimi (Remix: rifà o separa una canzone) |",
       "| **📄 Documents** (interruttore) | file PDF, Word, LibreOffice, PowerPoint, fogli di calcolo, grafici, diagrammi |",
       "| **🌐 Web** (interruttore) | ricerca web con SearXNG (container searxng) e lettura delle pagine |",
       "| **📚 Books** (interruttore) | traduce un EPUB intero in sottofondo e dà il libro tradotto; lo accende anche Auto tools |",
       "| **Machines → 🖥️ Terminal** | il container Open Terminal: il modello esegue comandi; pannello file per caricare, "
       "vedere e scaricare file (anche `outputs/`, le uscite dell'IA in sola lettura, e `inputs/`). Aggiunge circa 1150 token (le ricerche il modello le fa con i comandi grep e find) |", "",
       "Accendere o spegnere uno strumento a metà chat fa rileggere al modello tutta la conversazione una volta. "
       "Se Auto tools è spento o non ha riconosciuto la richiesta, il modello ti dice quale interruttore accendere.", "",
       "Senza accendere niente:", "",
       "- **Data e ora**: la data è nel prompt di sistema, l'ora la aggiunge in fondo al tuo messaggio un filtro invisibile "
       "(«Current time»), così il modello sa che ore sono senza rileggere la conversazione.",
       "- **Pulsante ⬇️ Export files** sotto ogni risposta (freccia in un vassoio, accanto a copia e rigenera): salva la "
       "risposta in Markdown e PDF e ogni blocco come file (un diagramma Mermaid come SVG, PNG e .mmd, un grafico, il "
       "codice con la sua estensione), nello stesso pannello di Documents. Non passa dal modello e non costa token.",
       "- **Un lavoro pesante per volta** (coda unica): chat con i modelli grandi, immagini, video, suoni, musica e libri si mettono in "
       "fila in ordine di arrivo. Gli strumenti dicono «in coda, 2 davanti · ora lavora …» e l’attesa non conta nel loro tempo massimo; una "
       "chat che aspetta resta senza testo, ma l'icona ⓘ in basso a destra ha un pallino arancione e, al passaggio del mouse, dice «⏸ 1 in coda». I modelli piccoli (scelta degli strumenti, "
       "titoli, lettura delle immagini) lavorano sempre.", "",
       "Ci sono due tipi di parametri, con un'icona che li fa riconoscere:", "",
       "- **I tuoi menu** (valgono solo per te): nella chat **Chat Controls → Valves → nome dello strumento**. In Images, "
      "Retouch, Lettering, Music, Remix, Sounds e Video quello che scegli qui **vince sempre**, anche su quello che scrivi nel messaggio: stile, formato, dimensione, passi, Fibo, variante, modello, durata. Se qui non hai scelto niente vale il messaggio; se non dici lo stile, o lo dici in modo vago, si apre una finestra con le voci più adatte. Accanto al + della casella un segno arancione ⚙️ mostra le icone degli strumenti con menu non predefiniti: toccalo per vedere quali. ⭐ = consigliato.",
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
        if nome == "scritte_sdcpp" and cls == "Valves":   # stesso codice di Images: impostazioni nella sezione di Images
            continue
        if not props:
            continue
        out += [intesta, ""]
        if cls == "UserValves":
            out += ["| Menu | A che cosa serve | Scelte |", "|---|---|---|"]
            for k, p in props.items():
                if nome == "scritte_sdcpp" and k != "progetto":   # gli altri menu sono quelli di Images
                    continue
                scelte = p.get("enum") or (p.get("anyOf") or [{}])[0].get("enum") or []
                out.append(f"| **{cella(p.get('title', k))}** | {cella(p.get('description', ''))} | "
                           f"{'<br>'.join(cella(s) for s in scelte) if scelte else cella(p.get('default', ''))} |")
        else:
            out += ["| Parametro | Valore | A che cosa serve |", "|---|---|---|"]
            for k, p in props.items():
                v = (SALVATE.get(nome) or {}).get(k, p.get("default", ""))
                if isinstance(v, str) and len(v) > 400:
                    v = v[:400].rsplit(" ", 1)[0] + f" … ({len(v)} caratteri)"
                v = "(nascosta)" if "key" in k and v else ("(vuoto)" if v in ("", None) else ("sì" if v is True else "no" if v is False else v))
                out.append(f"| {cella(p.get('title', k))} | `{cella(v)}` | {cella(p.get('description', ''))} |")
        out.append("")
out += ["I valori mostrati sono quelli in uso: quelli di serie degli strumenti, o quelli impostati dall'amministratore "
        "(indirizzi di Open Terminal e SearXNG per Documents e Web; stili, LoRA e prompt di Images e "
        "Retouch, dal catalogo comune con server2). I valori lunghi sono accorciati."]
print("\n".join(out))
