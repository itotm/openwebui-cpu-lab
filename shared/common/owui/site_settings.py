"""Valori di questa macchina per tools.py e functions.py. Gli indirizzi sono quelli visti dal container open-webui.

Il codice è lo stesso su ogni macchina: i valori diversi sono in machines/<macchina>.json.
"""
import json
import os

OWUI = os.path.dirname(os.path.abspath(__file__))   # questa cartella: file degli strumenti e delle funzioni
ENV_FILE = "@@ENV_FILE@@"   # .env con TERMINAL_API_KEY (modo 600)
ENV = {k.strip(): v.strip().strip('"') for k, v in
       (r.split("=", 1) for r in open(ENV_FILE) if "=" in r and not r.lstrip().startswith("#"))}

TERMINAL_URL = "@@TERMINAL_URL@@"   # Open Terminal, che fa anche i documenti
TERMINAL_KEY = ENV.get("TERMINAL_API_KEY", "")
MACHINE = "@@TERMINAL_MACHINE@@"   # id della Machine del terminale in Open WebUI, se c'è
SEARXNG_URL = "@@SEARXNG_URL@@"
JOB_FOLDER = "/home/user/documents"   # nel container del terminale
WHERE = "@@WHERE@@"   # etichetta del percorso nel pannello dei download ("" = non mostrarlo)
HOME_HOST = "@@HOME_HOST@@"   # /home/user del terminale visto dall'host
TOOL_IN_RUN = ["@@CONTAINERS@@", "exec", "-i", "@@TERMINAL_CONTAINER@@"]   # per generare le icone mancanti

IMAGE_VALVES = json.load(open(os.path.join(OWUI, "@@CATALOG_FOLDER@@", "image-valves.json"), encoding="utf-8"))   # le scrive image_tools.py

# Strumenti di tools.py: (id in Open WebUI, file in OWUI, valvole da impostare o None). Gli id non vanno cambiati: li usano
# gli interruttori e le chat esistenti.
TOOLS = [
    ("music_ace_step", "music_acestep.py", None),   # gli stili sono nel sorgente
    ("remix_ace_step", "remix_acestep.py", None),
    # Images, Retouch e Lettering nascono dallo stesso file, con le stesse valvole (stili, LoRA, prompt, tipi, dimensioni fisse)
    ("images_sd_cpp", "images_sdcpp.py", IMAGE_VALVES),
    ("retouch_sd_cpp", "retouch_sdcpp.py", IMAGE_VALVES),
    ("lettering_sd_cpp", "lettering_sdcpp.py", IMAGE_VALVES),
    ("sounds_stable_audio", "sounds_stable_audio.py", None),
    ("video_sd_cpp", "video_sdcpp.py", None),
    ("faces_photomaker", "faces_photomaker.py", None),
    ("documents", "documents.py", {"terminal_url": TERMINAL_URL, "terminal_key": TERMINAL_KEY,
                                   "folder": JOB_FOLDER, "where": WHERE, "home_host": HOME_HOST}),
    ("web", "web.py", {"searxng_url": SEARXNG_URL}),
    # 📚 Books traduce un EPUB in sottofondo (books.py = server/books.py di calibre-novel-translator; container libri)
    ("books", "books.py", {"queue": "/app/backend/data/books"}),
]
MISSING = @@MISSING_TOOLS@@   # strumenti che questa macchina non ha
TOOLS = [x for x in TOOLS if x[0] not in MISSING]
# Strumenti da cancellare da Open WebUI (Charts sostituito da create_chart di Documents)
REMOVED_TOOLS = ["grafici"]

# Interruttori di functions.py: id funzione -> (emoji, nome nel menu, descrizione, strumenti, machine, riga per il prompt di sistema[, pulsante di
# Open WebUI da seguire invece di avere un interruttore proprio])
SWITCHES = {
    # Images segue il pulsante Image della chat, che serve a scegliere il modello; di serie è spento e la accende Auto tools quando serve
    # (~400 token in meno nelle chat di solo testo)
    "enable_images": ("🎨", "Images (Image button)", "Image tools when the Image button is on (sd.cpp)",
                        ["images_sd_cpp"], None, "", "image_generation"),
    # interruttore 🪄 Retouch nel menu +, spento di serie;
    # acceso aggiunge lo strumento ritocchi_sd_cpp (ingrandisci, togli lo sfondo)
    "enable_retouch": ("🪄", "Retouch", "Upscale images, extend them beyond their borders, remove backgrounds, repair faces in photos, convert to SVG", ["retouch_sd_cpp"], None, ""),
    # interruttore 🔤 Lettering nel menu +,
    # spento di serie; acceso aggiunge lo strumento lettering_sd_cpp e una riga al prompt di sistema (i testi li scrive il
    # modello della chat, nella lingua e nel tono dell'utente)
    "enable_lettering": ("🔤", "Lettering", "Images with exact words: labelled projects, machines and diagrams with explanations, titles and signs",
                       ["lettering_sd_cpp"], None,
                       # solo per progetti e disegni con le parti o quando si chiedono parole; niente parole se l'utente non ne vuole
                       "Lettering is on: call image_with_text for projects, blueprints and labelled drawings, and when the user asks for "
                       "words in the image. Call it at once, writing nothing before it. For titles and signs use the user's own words. For projects and labelled drawings "
                       "write them yourself in the user's language, in a neutral tone unless the user asks for another: the machine's name in text, and one label with its "
                       "explanation per part in labels. The descriptions the user asks for are these labels: never write them in the chat. After the image "
                       "answer with one short sentence and nothing else. If the user asked for no words, add none."),
    # Faces, Video, Music e Sounds non hanno un interruttore: si accendono da + → Tools; functions.py cancella gli enable_* che non sono qui
    # Documents e Web sono interruttori del menu +, spenti di serie, come Retouch; restano anche in + → Tools
    "enable_documents": ("📄", "Documents", "Create PDF, Word, spreadsheets, slides, charts and diagrams to download",
                         ["documents"], None,
                         # senza questa riga, con Documents acceso,
                         # Gemma ha scritto mermaid e SVG nella risposta invece di chiamare lo strumento): riga di sistema, la mette
                         # anche Auto tools
                         "Documents is on: draw every chart, graph, diagram, flowchart or geometric figure the user asks for by "
                         "calling create_chart or create_diagram (language svg for exact geometry: points, lines, angles, circles, "
                         "triangles, with labels), one call per figure. Never write mermaid, svg or chart code in the chat answer: "
                         "the user sees only the code."),
    "enable_web": ("🌐", "Web", "Search the web and read web pages (private SearXNG)", ["web"], None, None),
    "enable_books": ("📚", "Books", "Translate a whole EPUB book in the background and get the translated EPUB", ["books"], None,
                     "Books is on: when the user wants an attached EPUB translated, call translate_book once. Never open, read or "
                     "translate the book in the chat. For how far it is, or to get the finished book, call book_status every time: "
                     "earlier answers are out of date. Answer in the user's language, in two or three sentences."),
}
# Funzioni sostituite dagli interruttori enable_*: functions.py le cancella
REMOVED_FUNCTIONS = ["strumento_musica", "strumento_suoni", "strumento_video", "strumento_visi", "strumento_documenti",
                  "strumento_grafici", "immagini_ponte", "traduzione_hy_mt2"]

# Icona del pulsante 📥 Export files: SVG nello stile delle icone di Open WebUI sotto le risposte (heroicons
# "arrow-down-tray", tratto grigio); Open WebUI inverte le icone SVG delle azioni nel tema scuro (dark:invert-[80%]).
_EXPORT_SVG = ("<svg xmlns='http://www.w3.org/2000/svg' fill='none' viewBox='0 0 24 24' stroke-width='1.8' stroke='#4b5563'>"
                "<path stroke-linecap='round' stroke-linejoin='round' d='M3 16.5v2.25A2.25 2.25 0 0 0 5.25 21h13.5A2.25 2.25 0 0 0 "
                "21 18.75V16.5M16.5 12 12 16.5m0 0L7.5 12m4.5 4.5V3'/></svg>")
EXPORT_ICON = "data:image/svg+xml;base64," + __import__("base64").b64encode(_EXPORT_SVG.encode()).decode()
