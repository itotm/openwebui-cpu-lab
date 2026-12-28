#!/usr/bin/env python3
"""Icons and Italian labels of the valves of the Open WebUI image tools, so that they are easy to recognise in Chat
Controls → Valves: PARAMETRI (valve -> icon, label), the title and description of each tool, and nascondi(), which
makes methods private. Used by strumenti_immagini.py."""
import re


STRUMENTI = {
    "immagini_sdcpp.py": ("🎨", "Images (sd.cpp)"),
    "musica_acestep.py": ("🎵", "Music (ACE-Step)"),
    "suoni_stable_audio.py": ("🔊", "Sounds (Stable Audio, Magenta, MOSS, MiDashengLM)"),
}

# parametro -> (icona, etichetta). Vale per tutti e tre gli strumenti; i nomi uguali hanno lo stesso significato.
PARAMETRI = {
    # immagini
    "anteprima": ("👀", "Anteprima"),
    "larghezza_anteprima": ("📏", "Larghezza dell'anteprima"),
    "formato_predefinito": ("🖼️", "Proporzioni predefinite"),
    "dimensioni_fisse": ("📐", "Modelli a dimensione fissa"),
    "avviso_megapixel": ("🚧", "Avviso oltre questi megapixel"),
    "modelli_modifica": ("🪄", "Modelli che sanno modificare"),
    "lora_modelli": ("🧬", "LoRA per modello"),
    "prompt_modelli": ("💬", "Parole in testa al prompt per modello"),
    "megapixel_modifica": ("📐", "Megapixel massimi di una modifica"),
    "max_immagini_modifica": ("🔢", "Immagini di partenza, massimo"),
    "max_immagini_per_modello": ("🔢", "Immagini di partenza, eccezioni per modello"),
    "modello_ingrandimento": ("🔍", "Voce che ingrandisce"),
    "upscaler": ("🔍", "Modello di ingrandimento"),
    "megapixel_ingrandimento": ("📐", "Megapixel massimi da ingrandire"),
    "stili": ("🖌", "Stili per nome e famiglia"),
    "stile": ("🖌", "Stile"),
    "passi_fissi": ("👣", "Modelli con i passi fissi"),
    "motore_fine": ("🔍", "Motore dell'ingrandimento fine"),
    "file_kandinsky": ("🔍", "File di Kandinsky ImageSR"),
    "modello_allarga": ("↔", "Modello per allargare"),
    "lora_allarga": ("↔", "LoRA per allargare"),
    "megapixel_allarga": ("↔", "Area di lavoro per allargare"),
    "tipi": ("🗂", "Modello per tipo di immagine (scelta automatica)"),
    "generi": ("🧭", "Scelta dell'utente per gli stili generici"),
    "nomi": ("🏷", "Nomi in più dei modelli"),
    "modello_sfondo": ("✂️", "Voce che toglie lo sfondo"),
    "modello_svg": ("📐", "Voce che crea gli SVG"),
    "token_svg": ("📏", "Lunghezza massima di un SVG (token)"),
    "modello_fine": ("🔬", "Voce dell'ingrandimento fine"),
    "modello_ritocco": ("🩹", "Voce del ritocco di visi e mani"),
    "ritocco_foto": ("🩹", "Ritocco: modello per le foto"),
    "ritocco_vae_foto": ("🩹", "Ritocco: VAE per le foto"),
    "modelli_scritte": ("🔤", "Scritte: modelli che scrivono"),
    "modello_verifica": ("🔎", "Scritte: aiutante che rilegge"),
    "tentativi_scritta": ("🔁", "Scritte: tentativi del modello"),
    "max_caratteri_scritta": ("📏", "Scritte: lunghezza massima per il modello"),
    "megapixel_scritta": ("📐", "Scritte: megapixel massimi"),
    "soglia_ricucitura": ("🧵", "Scritte: soglia della ricucitura"),
    "cartella_caratteri": ("📁", "Scritte: cartella dei caratteri"),
    "caratteri": ("🔠", "Scritte: caratteri per aspetto"),
    "modello_scelta": ("🧭", "Aiutante che sceglie le voci da proporre"),
    "tempo_scelta": ("⏱️", "Aiutante della scelta: secondi al massimo"),
    "modello_vista": ("👁️", "Didascalie: aiutante che trova le parti"),
    "modello_progetti": ("🌈", "Progetti: modello che li disegna"),
    "modello_titolo": ("🌿", "Progetti: modello che disegna il titolo"),
    "progetto": ("📐", "Stile dei progetti"),
    "margine_didascalie": ("↔️", "Didascalie: larghezza dei margini"),
    "impaginazione": ("🧩", "Progetti: impaginazione (libera o margini)"),
    "ritocco_rilevatori": ("🩹", "Ritocco: cartella dei rilevatori"),
    "ritocco_lato": ("🩹", "Ritocco: lato della zona ridisegnata"),
    "ritocco_megapixel": ("🩹", "Ritocco: megapixel massimi"),
    "file_seedvr2": ("📦", "File di SeedVR2"),
    "megapixel_seedvr2": ("📐", "Megapixel massimi dell'ingrandimento fine"),
    "variante_rifai": ("🔁", "Variante del remix"),
    "variante_base": ("🧱", "Variante per aggiungere, estrarre, completare"),
    "stili_musica": ("🎸", "Stili (LoRA) per famiglia"),
    "stile_musicale": ("🎸", "Stile"),
    "formato": ("📐", "Formato"),
    "dimensione": ("📏", "Dimensione"),
    # musica
    "ace_server_url": ("🔌", "Indirizzo di ace-server"),
    "lm_model": ("✍️", "Modello linguistico"),
    "lm_costo": ("🧮", "Stima: costo del modello linguistico"),
    "lm_model_bozza": ("📝", "Modello linguistico della bozza"),
    "lm_costo_bozza": ("🧮", "Stima: costo del modello della bozza"),
    "modello_stili": ("🎀", "FLUX.3 o Fibo"),
    "passi_finale": ("👣", "Passi di finale e massima"),
    "variante_predefinita": ("🎼", "Variante predefinita"),
    "guidance_scale": ("🧭", "Guidance scale"),
    "default_duration": ("🕒", "Durata predefinita"),
    "variante": ("🎼", "Variante"),
    "modello_linguistico": ("✍️", "Modello linguistico"),
    "modello_linguistico_bozza": ("📝", "Modello linguistico della bozza"),
    # suoni
    "llama_swap_url": ("🔌", "Indirizzo di llama-swap"),
    "llama_swap_api_key": ("🔑", "Chiave di llama-swap"),
    "modello_strumentale": ("🎹", "Voce: Stable Audio small, musica"),
    "modello_effetti": ("💥", "Modello per gli effetti"),
    "modello_medium": ("🎹", "Voce: Stable Audio medium"),
    "modello_magenta": ("🎷", "Voce: Magenta RealTime 3"),
    "modello_moss": ("💥", "Voce: MOSS-SoundEffect"),
    "modello_scena": ("🎬", "Voce: MiDashengLM (scene)"),
    "musica_predefinita": ("🎹", "Musica: modello predefinito"),
    "effetti_predefiniti": ("💥", "Effetti: modello predefinito"),
    "passi": ("👣", "Passi"),
    "coda_secondi": ("🔚", "Coda in secondi"),
    "coda": ("🔚", "Coda"),
    "tieni_modello": ("📌", "Tieni il modello in memoria"),
    "durata_strumentale": ("🕒", "Durata di uno strumentale"),
    "durata_effetto": ("🕒", "Durata di un effetto"),
    "durata_scena": ("🕒", "Durata di una scena"),
    "durata_massima_wav": ("💾", "Durata massima del WAV"),
    "modello_musica": ("🎹", "Modello per la musica"),
    "stima_fissa": ("🧮", "Stima: secondi fissi"),
    "stima_per_secondo": ("🧮", "Stima: secondi per secondo di audio"),
    # comuni
    "max_duration": ("🕒", "Durata massima"),
    "mp3_bitrate": ("💾", "Bitrate dell'MP3"),
    "poll_interval": ("🔁", "Intervallo di controllo"),
    "status_interval": ("📣", "Intervallo della riga di stato"),
    "timeout": ("⏳", "Tempo massimo"),
    "margine_tempo": ("⏳", "Margine sulla stima"),
    "modello_ace_music": ("🎤", "Voce di ACE-Music"),
    "ace_music_secondi": ("🧮", "Stima: ACE-Music, secondi di calcolo per secondo"),
    "ace_music_crescita": ("🧮", "Stima: ACE-Music, crescita con la durata"),
    "timeout_caricamento": ("⏳", "Tempo massimo di caricamento"),
    "http_timeout": ("⏳", "Tempo massimo di una richiesta"),
    "correzione_stima": ("🧮", "Correzione della stima"),
}


CAMPO = re.compile(r"^(\s{8})(\w+)(: [^=\n]+ = Field\()", re.M)


RITOCCHI = ("ritocchi_sdcpp.py", "🪄 Retouch (sd.cpp)",
            "Removes the background of an image, upscales it, extends it beyond its borders, repairs faces and hands in photos or turns it into an SVG (models served by llama-swap), "
            "with progress and timings in the chat.")


SCRITTE = ("scritte_sdcpp.py", "🔤 Lettering (sd.cpp)",
           "Images with exact words: labelled projects, machines and diagrams with explanations, arrows and their own styles, "
           "titles, captions and signs; the scene from any image model, the words typeset or drawn and read back.")


def nascondi(testo, metodi):
    for m in metodi:
        vecchio = f"    async def {m}("
        assert testo.count(vecchio) == 1, f"manca {vecchio}"
        assert f"self.{m}(" not in testo, f"{m} è chiamato dall'interno"
        testo = testo.replace(vecchio, f"    async def _{m}(")
    return testo


