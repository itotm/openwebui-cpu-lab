"""Site-specific values for strumenti.py and funzioni.py: addresses as seen from the open-webui container, the
.env file, the tool list with their valves and the toggle list. The only file to adapt to another installation,
together with owui.py (Open WebUI address, API key file, database)."""
import os

OWUI = os.path.dirname(os.path.abspath(__file__))   # questa cartella: file degli strumenti e delle funzioni
import sys
sys.path.insert(0, OWUI)
from voci_en import valvole_immagini, valvola_stili_musica, passi_fissi   # valvole di Images (stili, LoRA, dimensioni) e Music (LoRA)
ENV_FILE = "/home/user/.local/share/ai/.env"     # .env con TERMINAL_API_KEY (modo 600)
ENV = {k.strip(): v.strip().strip('"') for k, v in
       (r.split("=", 1) for r in open(ENV_FILE) if "=" in r and not r.lstrip().startswith("#"))}

TERMINALE_URL = "http://strumenti:8000"    # Open Terminal (container strumenti)
TERMINALE_CHIAVE = ENV.get("TERMINAL_API_KEY", "")
MACCHINA = "strumenti"                     # id della connessione Machine di Open WebUI per 💻 Terminal
SEARXNG_URL = "http://10.0.0.40:8080"     # SearXNG (container searxng)
CARTELLA_LAVORI = "/home/user/documenti"   # nel container strumenti
DOVE = "Sul PC"                            # etichetta del percorso nel pannello dei download ("" = non mostrarlo)
HOME_HOST = "~/AI/terminale"               # dove l'utente vede /home/user del terminale
ESEGUI_IN_STRUMENTI = ["docker", "exec", "-i", "strumenti"]   # per generare le icone mancanti (con Podman: podman exec)

def _lora_presenti():
    """I file LoRA scaricati: gli stili senza file non finiscono nelle valvole."""
    try:
        return set(os.listdir(os.path.expanduser("~/.local/share/ai/modelli/immagini/lora")))
    except FileNotFoundError:
        return set()


def _valvole_immagini():
    """Valvole del catalogo; le modifiche lavorano all'area di ~768x768 come le immagini nuove (megapixel_modifica 0,59);
    i titoli del Lettering li rilegge Qwen3-VL 4B (modello_verifica); i modelli con una LoRA per pochi passi
    tengono i loro (passi_fissi)."""
    return {**valvole_immagini(_lora_presenti()), "megapixel_modifica": 0.59, "modello_verifica": "qwen3-vl-4b",
            "passi_fissi": passi_fissi()}


def _adapter_presenti():
    """Le LoRA di ace-server (cartelle in modelli/musica/adapters)."""
    try:
        return set(os.listdir(os.path.expanduser("~/.local/share/ai/modelli/musica/adapters")))
    except FileNotFoundError:
        return set()


# Strumenti da installare con strumenti.py: (id in Open WebUI, file in OWUI, valvole da impostare o None).
# Gli id non vanno cambiati: li usano gli interruttori e le chat esistenti.
STRUMENTI = [
    ("musica_ace_step", "musica_acestep.py", {"stili_musica": valvola_stili_musica(_adapter_presenti())}),   # LoRA (voci_en.py)
    ("remix_ace_step", "remix_acestep.py", {"stili_musica": valvola_stili_musica(_adapter_presenti())}),
    ("immagini_sd_cpp", "immagini_sdcpp.py", _valvole_immagini()),   # stili e LoRA (voci_en.py)
    ("ritocchi_sd_cpp", "ritocchi_sdcpp.py", _valvole_immagini()),
    ("scritte_sd_cpp", "scritte_sdcpp.py", _valvole_immagini()),
    ("suoni_stable_audio", "suoni_stable_audio.py", None),
    ("documenti", "documenti.py", {"terminal_url": TERMINALE_URL, "terminal_key": TERMINALE_CHIAVE,
                                   "cartella": CARTELLA_LAVORI, "dove": DOVE, "home_host": HOME_HOST}),
    ("web", "web.py", {"searxng_url": SEARXNG_URL}),
    ("libri", "libri.py", {"queue": "/app/backend/data/libri"}),
]

# Interruttori di funzioni.py: id funzione -> (emoji, nome nel menu, descrizione, strumenti, machine, riga per il
# prompt di sistema[, pulsante di Open WebUI da seguire invece di avere un interruttore proprio]). L'icona si genera da sola dall'emoji.
# Al primo livello del menu «+» ci sono solo Images, acceso di serie (defaultFeatureIds in modelli.py), e
# Retouch, spento di serie. Music, Sounds, Documents e Web si accendono dal sottomenu «Tools» di Open WebUI (sono strumenti
# installati, li elenca da solo), il terminale dalla voce Machine nativa del menu «+». funzioni.py cancella gli
# interruttori tolti da qui. Niente riga nel prompt di sistema: bastano le descrizioni dello strumento.
INTERRUTTORI = {
    # Images non ha un interruttore suo: segue il pulsante Image di Open WebUI (7° campo), che porta anche il
    # modello di immagini scelto nella chat; così nel menu c'è una voce sola.
    "attiva_immagini": ("🎨", "Images (Image button)", "Image tools when the Image button is on (sd.cpp)",
                        ["immagini_sd_cpp"], None, None, "image_generation"),
    # Retouch: al primo livello del menu «+», sopra Image, spento di serie
    "attiva_ritocchi": ("🪄", "Retouch", "Upscale images, remove backgrounds, repair faces in photos, convert to SVG",
                        ["ritocchi_sd_cpp"], None, None),
    "attiva_scritte": ("🔤", "Lettering", "Images with exact words: labelled projects, machines and diagrams with explanations, titles and signs",
                       ["scritte_sd_cpp"], None,
                       "Lettering is on: call image_with_text for projects, blueprints and labelled drawings, and when the user asks for "
                       "words in the image. For titles and signs use the user's own words. For projects and labelled drawings "
                       "write them yourself in the user's language and tone: the title in text, and one label with its "
                       "explanation per part in labels. All explanations go in the image: in the chat answer with one short "
                       "sentence. If the user asked for no words, add none. Never put words in generate_image's prompt."),
    "attiva_documenti": ("📄", "Documents", "Create PDF, Word, spreadsheets, slides, charts and diagrams to download",
                         ["documenti"], None,
                         "Documents is on: draw every chart, graph, diagram, flowchart or geometric figure the user asks for by "
                         "calling create_chart or create_diagram (language svg for exact geometry: points, lines, angles, circles, "
                         "triangles, with labels), one call per figure. Never write mermaid, svg or chart code in the chat answer: "
                         "the user sees only the code."),
    "attiva_web": ("🌐", "Web", "Search the web and read web pages (private SearXNG)", ["web"], None, None),
    "attiva_libri": ("📚", "Books", "Translate a whole EPUB book in the background and get the translated EPUB", ["libri"], None,
                     "Books is on: when the user wants an attached EPUB translated, call translate_book once. Never open, read or "
                     "translate the book in the chat. For how far it is, or to get the finished book, call book_status every time: "
                     "earlier answers are out of date. Answer in the user's language, in two or three sentences."),
}
