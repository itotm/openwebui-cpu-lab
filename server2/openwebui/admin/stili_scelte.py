"""Choices on the styles of the catalogue, read by voci_en.py.
- ALLA_LORA: styles that run on their LoRA although stili_aggiunti.SPOSTATI has a FLUX.3 prompt for them: in a side-by-side
  comparison the LoRA was better. Their definition is the one of voci_en.STILI and stili_epoche.py.
- RINOMINATI: {long name: menu name}. Artists are listed by the name they are known by, without "alla …" or the genre; the
  long names stay as synonyms.
- STILI, GRUPPI_STILI, ESEMPI: empty, for local additions in the format of stili_aggiunti.py."""
_F = "img-flux3-klein"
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
