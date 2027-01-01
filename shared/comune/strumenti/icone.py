#!/usr/bin/env python3
"""Icone dei titoli e dei parametri di Images, Retouch e Lettering, e funzioni comuni di strumenti_immagini.py, che li genera."""
import re

STRUMENTI = {
    "immagini_sdcpp.py": ("🎨", "Images (sd.cpp)"),
}

# parametro -> (icona, etichetta). Vale per tutti e tre gli strumenti; i nomi uguali hanno lo stesso significato.
PARAMETRI = {
    # immagini
    "anteprima": ("👀", "⟦icone.anteprima⟧"),
    "larghezza_anteprima": ("📏", "⟦icone.larghezza_dell_anteprima⟧"),
    "formato_predefinito": ("🖼️", "⟦icone.proporzioni_predefinite⟧"),
    "dimensioni_fisse": ("📐", "⟦icone.modelli_a_dimensione_fissa⟧"),
    "avviso_megapixel": ("🚧", "⟦icone.avviso_oltre_questi_megapixel⟧"),
    "modelli_modifica": ("🪄", "⟦icone.modelli_che_sanno_modificare⟧"),
    "lora_modelli": ("🧬", "⟦icone.lora_per_modello⟧"),
    "prompt_modelli": ("💬", "⟦icone.parole_in_testa_al_prompt⟧"),
    "megapixel_modifica": ("📐", "⟦icone.megapixel_massimi_di_una_modifica⟧"),
    "max_immagini_modifica": ("🔢", "⟦icone.immagini_di_partenza_massimo⟧"),
    "max_immagini_per_modello": ("🔢", "⟦icone.immagini_di_partenza_eccezioni_per⟧"),
    "modello_ingrandimento": ("🔍", "⟦icone.voce_che_ingrandisce⟧"),
    "upscaler": ("🔍", "⟦icone.modello_di_ingrandimento⟧"),
    "megapixel_ingrandimento": ("📐", "⟦icone.megapixel_massimi_da_ingrandire⟧"),
    "stili": ("🖌", "⟦icone.stili_per_nome_e_famiglia⟧"),
    "stile": ("🖌", "⟦icone.stile⟧"),
    "passi_fissi": ("👣", "⟦icone.modelli_con_i_passi_fissi⟧"),
    "modelli_veloci": ("⚡", "⟦icone.modelli_con_la_bozza_a⟧"),
    "motore_fine": ("🔍", "⟦icone.motore_dell_ingrandimento_fine⟧"),
    "file_kandinsky": ("🔍", "⟦icone.file_di_kandinsky_imagesr⟧"),
    "modello_allarga": ("↔", "⟦icone.modello_per_allargare⟧"),
    "lora_allarga": ("↔", "⟦icone.lora_per_allargare⟧"),
    "megapixel_allarga": ("↔", "⟦icone.area_di_lavoro_per_allargare⟧"),
    "generi": ("🧭", "⟦icone.scelta_dell_utente_per_gli⟧"),
    "nomi": ("🏷", "⟦icone.nomi_in_piu_dei_modelli⟧"),
    "modello_sfondo": ("✂️", "⟦icone.voce_che_toglie_lo_sfondo⟧"),
    "modello_svg": ("📐", "⟦icone.voce_che_crea_gli_svg⟧"),
    "token_svg": ("📏", "⟦icone.lunghezza_massima_di_un_svg⟧"),
    # scritte (🔤 Lettering) e aiutanti piccoli
    "modello_scelta": ("🧭", "⟦icone.aiutante_che_sceglie_le_voci⟧"),
    "tempo_scelta": ("⏱️", "⟦icone.aiutante_della_scelta_secondi_al⟧"),
    "modello_vista": ("👁️", "⟦icone.didascalie_aiutante_che_trova_le⟧"),
    "modello_progetti": ("🌈", "⟦icone.progetti_modello_che_li_disegna⟧"),
    "modello_titolo": ("🌿", "⟦icone.progetti_modello_che_disegna_il⟧"),
    "progetto": ("📐", "⟦icone.stile_dei_progetti⟧"),
    "margine_didascalie": ("↔️", "⟦icone.didascalie_larghezza_dei_margini⟧"),
    "impaginazione": ("🧩", "⟦icone.progetti_impaginazione_libera_o_margini⟧"),
    "modelli_scritte": ("🔤", "⟦icone.scritte_modelli_che_scrivono⟧"),
    "modello_verifica": ("🔎", "⟦icone.scritte_aiutante_che_rilegge⟧"),
    "tentativi_scritta": ("🔁", "⟦icone.scritte_tentativi_del_modello⟧"),
    "max_caratteri_scritta": ("📏", "⟦icone.scritte_lunghezza_massima_per_il⟧"),
    "megapixel_scritta": ("📐", "⟦icone.scritte_megapixel_massimi⟧"),
    "soglia_ricucitura": ("🧵", "⟦icone.scritte_soglia_della_ricucitura⟧"),
    "cartella_caratteri": ("📁", "⟦icone.scritte_cartella_dei_caratteri⟧"),
    "caratteri": ("🔠", "⟦icone.scritte_caratteri_per_aspetto⟧"),
    # riscrittura delle scritte (🔤 Lettering acceso)
    "riscrivi_scritte": ("✍️", "⟦icone.scritte_riscrivi_quelle_delle_immagini⟧"),
    "max_blocchi_scritte": ("🔢", "⟦icone.scritte_gruppi_di_testo_al⟧"),
    "temperatura_scritte": ("🌡️", "⟦icone.scritte_temperatura_dei_testi⟧"),
    "modello_fine": ("🔬", "⟦icone.voce_dell_ingrandimento_fine⟧"),
    "modello_ritocco": ("🩹", "⟦icone.voce_del_ritocco_di_visi⟧"),
    "ritocco_foto": ("🩹", "⟦icone.ritocco_modello_per_le_foto⟧"),
    "ritocco_vae_foto": ("🩹", "⟦icone.ritocco_vae_per_le_foto⟧"),
    "ritocco_rilevatori": ("🩹", "⟦icone.ritocco_cartella_dei_rilevatori⟧"),
    "ritocco_lato": ("🩹", "⟦icone.ritocco_lato_della_zona_ridisegnata⟧"),
    "ritocco_megapixel": ("🩹", "⟦icone.ritocco_megapixel_massimi⟧"),
    "file_seedvr2": ("📦", "⟦icone.file_di_seedvr2⟧"),
    "megapixel_seedvr2": ("📐", "⟦icone.megapixel_massimi_dell_ingrandimento_fin⟧"),
    "variante_rifai": ("🔁", "⟦icone.variante_del_remix⟧"),
    "variante_base": ("🧱", "⟦icone.variante_per_aggiungere_estrarre_complet⟧"),
    "stili_musica": ("🎸", "⟦icone.stili_lora_per_famiglia⟧"),
    "stile_musicale": ("🎸", "⟦icone.stile⟧"),
    "formato": ("📐", "⟦icone.formato⟧"),
    "dimensione": ("📏", "⟦icone.dimensione⟧"),
    # musica
    "ace_server_url": ("🔌", "⟦icone.indirizzo_di_ace_server⟧"),
    "lm_model": ("✍️", "⟦icone.modello_linguistico⟧"),
    "lm_costo": ("🧮", "⟦icone.stima_costo_del_modello_linguistico⟧"),
    "lm_model_bozza": ("📝", "⟦icone.modello_linguistico_della_bozza⟧"),
    "lm_costo_bozza": ("🧮", "⟦icone.stima_costo_del_modello_della⟧"),
    "modello_stili": ("🎀", "⟦icone.flux_3_o_fibo⟧"),
    "passi_finale": ("👣", "⟦icone.passi_di_finale_e_massima⟧"),
    "variante_predefinita": ("🎼", "⟦icone.variante_predefinita⟧"),
    "guidance_scale": ("🧭", "Guidance scale"),
    "default_duration": ("🕒", "⟦icone.durata_predefinita⟧"),
    "variante": ("🎼", "⟦icone.variante⟧"),
    "modello_linguistico": ("✍️", "⟦icone.modello_linguistico⟧"),
    "modello_linguistico_bozza": ("📝", "⟦icone.modello_linguistico_della_bozza⟧"),
    # suoni
    "llama_swap_url": ("🔌", "⟦icone.indirizzo_di_llama_swap⟧"),
    "llama_swap_api_key": ("🔑", "⟦icone.chiave_di_llama_swap⟧"),
    "modello_strumentale": ("🎹", "⟦icone.voce_stable_audio_small_musica⟧"),
    "modello_effetti": ("💥", "⟦icone.modello_per_gli_effetti⟧"),
    "modello_medium": ("🎹", "⟦icone.voce_stable_audio_medium⟧"),
    "modello_magenta": ("🎷", "⟦icone.voce_magenta_realtime_3⟧"),
    "modello_moss": ("💥", "⟦icone.voce_moss_soundeffect⟧"),
    "musica_predefinita": ("🎹", "⟦icone.musica_modello_predefinito⟧"),
    "effetti_predefiniti": ("💥", "⟦icone.effetti_modello_predefinito⟧"),
    "passi": ("👣", "⟦icone.passi⟧"),
    "coda_secondi": ("🔚", "⟦icone.coda_in_secondi⟧"),
    "coda": ("🔚", "⟦icone.coda⟧"),
    "tieni_modello": ("📌", "⟦icone.tieni_il_modello_in_memoria⟧"),
    "durata_strumentale": ("🕒", "⟦icone.durata_di_uno_strumentale⟧"),
    "durata_effetto": ("🕒", "⟦icone.durata_di_un_effetto⟧"),
    "durata_massima_wav": ("💾", "⟦icone.durata_massima_del_wav⟧"),
    "modello_musica": ("🎹", "⟦icone.modello_per_la_musica⟧"),
    "stima_fissa": ("🧮", "⟦icone.stima_secondi_fissi⟧"),
    "stima_per_secondo": ("🧮", "⟦icone.stima_secondi_per_secondo_di⟧"),
    # comuni
    "max_duration": ("🕒", "⟦icone.durata_massima⟧"),
    "mp3_bitrate": ("💾", "⟦icone.bitrate_dell_mp3⟧"),
    "poll_interval": ("🔁", "⟦icone.intervallo_di_controllo⟧"),
    "status_interval": ("📣", "⟦icone.intervallo_della_riga_di_stato⟧"),
    "timeout": ("⏳", "⟦icone.tempo_massimo⟧"),
    "margine_tempo": ("⏳", "⟦icone.margine_sulla_stima⟧"),
    "modello_ace_music": ("🎤", "⟦icone.voce_di_ace_music⟧"),
    "ace_music_secondi": ("🧮", "⟦icone.stima_ace_music_secondi_di⟧"),
    "ace_music_crescita": ("🧮", "⟦icone.stima_ace_music_crescita_con⟧"),
    "timeout_caricamento": ("⏳", "⟦icone.tempo_massimo_di_caricamento⟧"),
    "http_timeout": ("⏳", "⟦icone.tempo_massimo_di_una_richiesta⟧"),
    "correzione_stima": ("🧮", "⟦icone.correzione_della_stima⟧"),
}

CAMPO = re.compile(r"^(\s{8})(\w+)(: [^=\n]+ = Field\()", re.M)


# togli sfondo e ingrandimento passano in uno strumento a parte, «Retouch», che si accende dal menu «+», sopra Image
RITOCCHI = ("ritocchi_sdcpp.py", "🪄 Retouch (sd.cpp)",
            "Removes the background of an image, upscales it, extends it beyond its borders, repairs faces and hands in photos or turns it into an SVG (models served by llama-swap), "
            "with progress and timings in the chat.")


def nascondi(testo, metodi):
    for m in metodi:
        vecchio = f"    async def {m}("
        assert testo.count(vecchio) == 1, f"⟦icone.manca|vecchio=vecchio⟧"
        assert f"self.{m}(" not in testo, f"⟦icone.e_chiamato_dall_interno|m=m⟧"
        testo = testo.replace(vecchio, f"    async def _{m}(")
    return testo


# image_with_text sta in uno strumento a parte, «Lettering», interruttore del menu «+» spento
# di serie. Stesso codice e stesse valvole di Images (sito.STRUMENTI): la scena la sceglie come generate_image.
SCRITTE = ("scritte_sdcpp.py", "🔤 Lettering (sd.cpp)",
           "Images with exact words: labelled projects, machines and diagrams with explanations, arrows and their own styles, "
           "titles, captions and signs; the scene from any image model, the words typeset or drawn and read back.")


def senza_progetti(t):
    """La preferenza «📐 Stile dei progetti» resta solo in Lettering."""
    t, n = re.subn(r"        progetto: str = Field\([\s\S]*?\n        \)\n", "", t)
    assert n == 1, "⟦icone.preferenza_progetto_non_trovata⟧"
    return t
