"""Site-specific values for strumenti.py and funzioni.py: addresses as seen from the open-webui container (stack
network), stack .env file, tool list, toggle list and the valves of the image tools (catalogo/valvole-immagini.json,
written by catalogo/strumenti_immagini.py). The only file to adapt to another installation."""
import os

OWUI = os.path.dirname(os.path.abspath(__file__))   # ~/owui: file degli strumenti e delle funzioni
ENV_FILE = "/srv/open-webui/stack/.env"   # .env dello stack, con TERMINAL_API_KEY (modo 600)
ENV = {k.strip(): v.strip().strip('"') for k, v in
       (r.split("=", 1) for r in open(ENV_FILE) if "=" in r and not r.lstrip().startswith("#"))}

TERMINALE_URL = "http://open-terminal:8000"   # Open Terminal (immagine localhost/open-terminal-custom)
TERMINALE_CHIAVE = ENV.get("TERMINAL_API_KEY", "")
MACCHINA = "open-terminal"
SEARXNG_URL = "http://searxng:8080"
CARTELLA_LAVORI = "/home/user/documenti"      # nel container open-terminal
DOVE = "Sul server"                         # etichetta del percorso nel pannello dei download
HOME_HOST = "/srv/open-terminal/home"   # /home/user del terminale visto dall'host
ESEGUI_IN_STRUMENTI = ["docker", "exec", "-i", "open-terminal"]   # per generare le icone mancanti

VALVOLE_IMMAGINI = __import__("json").load(open(os.path.join(OWUI, "catalogo", "valvole-immagini.json"), encoding="utf-8"))

# Strumenti di strumenti.py: (id in Open WebUI, file in OWUI, valvole da impostare o None). Id di sempre.
STRUMENTI = [
    ("musica_ace_step", "musica_acestep.py", None),
    ("remix_ace_step", "remix_acestep.py", None),
    ("immagini_sd_cpp", "immagini_sdcpp.py", VALVOLE_IMMAGINI),
    ("ritocchi_sd_cpp", "ritocchi_sdcpp.py", VALVOLE_IMMAGINI),
    ("scritte_sd_cpp", "scritte_sdcpp.py", VALVOLE_IMMAGINI),
    ("suoni_stable_audio", "suoni_stable_audio.py", None),
    ("video_sd_cpp", "video_sdcpp.py", None),
    ("visi_photomaker", "visi_photomaker.py", None),
    ("documenti", "documenti.py", {"terminal_url": TERMINALE_URL, "terminal_key": TERMINALE_CHIAVE,
                                   "cartella": CARTELLA_LAVORI, "dove": DOVE, "home_host": HOME_HOST}),
    ("web", "web.py", {"searxng_url": SEARXNG_URL}),
    # 📚 Books translates an EPUB in the background. libri.py and its service are in the server/ folder of the Novel Translator
    # plugin (github.com/itotm/calibre-novel-translator): without them remove this line and "attiva_libri" below.
    ("libri", "libri.py", {"queue": "/app/backend/data/libri"}),
]
STRUMENTI_TOLTI = ["grafici"]

# Interruttori di funzioni.py: id -> (emoji dell'icona, nome nel menu, descrizione, strumenti, machine, riga per il
# prompt di sistema[, pulsante di Open WebUI da seguire invece di avere un interruttore proprio]).
INTERRUTTORI = {
    "attiva_immagini": ("🎨", "Images (Image button)", "Image tools when the Image button is on (sd.cpp)",
                        ["immagini_sd_cpp"], None, "", "image_generation"),
    "attiva_ritocchi": ("🪄", "Retouch", "Upscale images, remove backgrounds, repair faces in photos, convert to SVG", ["ritocchi_sd_cpp"], None, ""),
    "attiva_scritte": ("🔤", "Lettering", "Images with exact words: labelled projects, machines and diagrams with explanations, titles and signs",
                       ["scritte_sd_cpp"], None,
                       "Lettering is on: call image_with_text for projects, blueprints and labelled drawings, and when the user asks for "
                       "words in the image. For titles and signs use the user's own words. For projects and labelled drawings "
                       "write them yourself in the user's language and tone: the title in text, and one label with its "
                       "explanation per part in labels. All explanations go in the image: in the chat answer with one short "
                       "sentence. If the user asked for no words, add none. Never put words in generate_image's prompt."),
    "attiva_documenti": ("📄", "Documents", "Create PDF, Word, spreadsheets, slides, charts and diagrams to download",
                         ["documenti"], None,
                         # riga di sistema (la mette anche Auto tools): senza, Gemma scrive mermaid e SVG nella risposta
                         "Documents is on: draw every chart, graph, diagram, flowchart or geometric figure the user asks for by "
                         "calling create_chart or create_diagram (language svg for exact geometry: points, lines, angles, circles, "
                         "triangles, with labels), one call per figure. Never write mermaid, svg or chart code in the chat answer: "
                         "the user sees only the code."),
    "attiva_web": ("🌐", "Web", "Search the web and read web pages (private SearXNG)", ["web"], None, ""),
    # Auto tools switches it on too
    "attiva_libri": ("📚", "Books", "Translate a whole EPUB book in the background and get the translated EPUB", ["libri"], None,
                     "Books is on: when the user wants an attached EPUB translated, call translate_book once. Never open, read or "
                     "translate the book in the chat. For how far it is, or to get the finished book, call book_status every time: "
                     "earlier answers are out of date. Answer in the user's language, in two or three sentences."),
}
FUNZIONI_TOLTE = ["strumento_musica", "strumento_suoni", "strumento_video", "strumento_visi", "strumento_documenti",
                  "strumento_grafici", "immagini_ponte"]

# Icona del pulsante 📥 Export files: SVG nello stile delle icone di Open WebUI sotto le risposte (heroicons
# "arrow-down-tray", tratto grigio); Open WebUI inverte le icone SVG delle azioni nel tema scuro (dark:invert-[80%]).
_SVG_ESPORTA = ("<svg xmlns='http://www.w3.org/2000/svg' fill='none' viewBox='0 0 24 24' stroke-width='1.8' stroke='#4b5563'>"
                "<path stroke-linecap='round' stroke-linejoin='round' d='M3 16.5v2.25A2.25 2.25 0 0 0 5.25 21h13.5A2.25 2.25 0 0 0 "
                "21 18.75V16.5M16.5 12 12 16.5m0 0L7.5 12m4.5 4.5V3'/></svg>")
ICONA_ESPORTA = "data:image/svg+xml;base64," + __import__("base64").b64encode(_SVG_ESPORTA.encode()).decode()
