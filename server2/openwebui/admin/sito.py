"""Site-specific values for strumenti.py and funzioni.py: addresses as seen from the open-webui container, the
.env file, the tool list with their valves and the toggle list. The only file to adapt to another installation,
together with owui.py (Open WebUI address, API key file, database)."""
import os

OWUI = os.path.dirname(os.path.abspath(__file__))   # questa cartella: file degli strumenti e delle funzioni
import sys
sys.path.insert(0, OWUI)
from voci_en import valvole_immagini, valvola_stili_musica   # valvole di Images (stili, LoRA, dimensioni) e Music (LoRA)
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
    ("immagini_sd_cpp", "immagini_sdcpp.py", valvole_immagini(_lora_presenti())),   # stili e LoRA (voci_en.py)
    ("ritocchi_sd_cpp", "ritocchi_sdcpp.py", valvole_immagini(_lora_presenti())),
    ("scritte_sd_cpp", "scritte_sdcpp.py", valvole_immagini(_lora_presenti())),
    ("suoni_stable_audio", "suoni_stable_audio.py", None),
    ("documenti", "documenti.py", {"terminal_url": TERMINALE_URL, "terminal_key": TERMINALE_CHIAVE,
                                   "cartella": CARTELLA_LAVORI, "dove": DOVE, "home_host": HOME_HOST}),
    ("web", "web.py", {"searxng_url": SEARXNG_URL}),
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
    "attiva_scritte": ("🔤", "Lettering", "Images with exact words: scene from any image model, words from a lettering model, checked by Gemma",
                       ["scritte_sd_cpp"], None,
                       "Lettering is on: the words in every image you make or edit are read and rewritten correctly afterwards, "
                       "so add all the text the image needs (titles, labels, notes, signs, captions) even if the user did not ask: "
                       "in generate_image's prompt describe where it goes and write the wanted texts in quotes, in the user's "
                       "language and in the tone they asked for. Use image_with_text only for one exact title or caption "
                       "drawn in a special lettering."),
    "attiva_documenti": ("📄", "Documents", "Create PDF, Word, spreadsheets, slides, charts and diagrams to download",
                         ["documenti"], None, None),
    "attiva_web": ("🌐", "Web", "Search the web and read web pages (private SearXNG)", ["web"], None, None),
}
