"""Nomi uniformi degli artisti e stili tolti: li applica catalogo_immagini.py.

- STILI, GRUPPI_STILI, ESEMPI, SOGGETTI: vuoti: i 9 stili provati qui sono fra i TOLTI.
- RINOMINATI: {nome di prima: nome nuovo}. Regola: il nome con cui l'artista è conosciuto, senza «alla …» né il genere
  davanti. I nomi di prima restano come sinonimi e come alias di llama-swap (chat salvate).
- TOLTI: provati e tolti, con quelli dello stesso genere.
- SOGGETTI: nomi che possono essere il soggetto dell'immagine: contano solo con «stile X» o «alla X».
"""
_F = "img-flux3-klein"
# 15 dei 74 stili
# passati a FLUX.3 tornano alla loro LoRA, con le definizioni di catalogo_immagini.STILI e stili_epoche.py. Nomi di
# prima di RINOMINATI. Il nome che avevano su FLUX.3 resta come alias (chat salvate): catalogo_immagini.alias_voce.
ALLA_LORA = ["Van Gogh", "Munch", "Arte ottica", "Fauvismo", "Suprematismo", "Illustrazione fantasy", "Marina alla Aivazovsky",
             "Retrofuturo Art Déco", "Klimt", "Fumetto americano vintage", "Manifesto Art Déco", "Ritratto in studio", "Sumi-e",
             "Bosco alla Shishkin", "Manga in bianco e nero"]
STILI = []
GRUPPI_STILI = {}
ESEMPI = {}
RINOMINATI = {
    "Chiaroscuro alla Caravaggio": "Caravaggio", "Apocalisse alla John Martin": "John Martin",
    "Marina alla Aivazovsky": "Aivazovsky", "Realismo alla Courbet": "Courbet", "Bosco alla Shishkin": "Shishkin",
    "Luce alla Turner": "Turner", "Illustrazione alla Anton Pieck": "Anton Pieck", "Egon Schiele": "Schiele",
    "Surrealismo alla Magritte": "Magritte", "Distopia alla Beksinski": "Beksiński", "Biomeccanico alla Giger": "Giger",
    "Dripping alla Pollock": "Pollock", "Fumetto alla Manara": "Manara", "Fumetto alla Pratt": "Pratt",
    "Fantasy alla Frazetta": "Frazetta", "Fumetto alla Moebius": "Moebius",
    "Fantascienza alla Moebius": "Moebius fantascienza",
}
PRIMA = {nuovo: vecchio for vecchio, nuovo in RINOMINATI.items()}
SOGGETTI = []
TOLTI = ["Jacovitti", "Zerocalcare", "Cattivik", "Sturmtruppen", "Dilbert", "Gipi", "Simon's Cat", "Asterix", "Tom of Finland"]
