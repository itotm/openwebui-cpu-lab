#!/usr/bin/env python3
"""Writes two Open WebUI notes with the in-app guide, created or updated by title:
  "📘 Guida ai modelli"     which model to choose, with the times measured on this server
  "🧰 Guida agli strumenti" toggles, Images, Music, Sounds, Documents, Web, Terminal and Export: how to ask, parameters
Names and times come from catalogo_immagini.py (and so from config/tempi.json); the tool parameters from the installed tools,
read inside the open-webui container. The markdown is also saved as guida-modelli.md and guida-strumenti.md.
Run it again after new measurements or tool changes:  python3 owui/guida.py"""
import json
import os
import re
import subprocess
import sys
import time

QUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, QUI)
from owui import api  # noqa: E402
import catalogo_immagini as v  # noqa: E402

OGGI = time.strftime("%Y-%m-%d")
CONF = open(os.path.join(QUI, "..", "config", "llama-swap", "config.yaml"), encoding="utf-8").read()
try:   # file LoRA scaricati: gli stili senza file non vanno in guida
    LORA = set(os.listdir(os.path.join(QUI, "..", "modelli", "immagini", "lora")))
except FileNotFoundError:
    LORA = set()
SCELTE = json.load(open(os.path.join(QUI, "..", "config", "scelte.json")))
NOTA_TEMPI = ("⟦guida2.i_valori_con_sono_stime⟧")


def tetto_janas():
    m = re.search(r"--reasoning-budget (\d+)", CONF)
    return int(m.group(1)) if m else None


def quant(voce):
    """Quantizzazione del modello di immagini della voce (Q4_0 dove l'ha scelto config/scelte.json)."""
    m = re.search(rf"^  {re.escape(voce)}:\n(?:(?:    .*|\s*)\n)*?(?=^  \S|^\S|\Z)", CONF, re.M)
    blocco = m.group(0) if m else ""
    f = re.search(r"(?:--diffusion-model|--model|-m)\s+(\S+)", blocco)
    if not f:
        return "?"
    q = re.search(r"(UD-Q\w+?|Q\d_[A-Z0-9_]+?|bf16|fp16|f16)(?:[.-]|$)", os.path.basename(f.group(1)), re.I)
    if q:
        return q.group(1).replace("UD-", "")
    return "GGUF" if f.group(1).endswith(".gguf") else "⟦guida2.bit_originale⟧"


# ---------------------------------------------------------------- guida ai modelli
CHAT = [  # id, quando usarlo, legge immagini, contesto
    ("gemma-4-26b-a4b", "⟦guida2.predefinito_gemma_b_a_b⟧", "⟦guida2.si⟧", "32k"),
    ("qwen4-35b-a3b", "⟦guida2.qwen_b_a_b_qwen⟧", "⟦guida2.no⟧", "32k"),
    ("janas-qwen3.6-35b-a3b", "⟦guida2.il_piu_accurato_codice_analisi⟧", "⟦guida2.no⟧", "32k"),
    ("nemochonk-nano", "⟦guida2.nemochonk_nano_b_a_b⟧", "⟦guida2.si⟧", "32k"),
    ("hy-mt3-30b", "⟦guida2.traduzioni_tencent_lingue_incolla_il⟧", "⟦guida2.no⟧", "24k"),
    ("qwen3.6-35b-a3b-abliterated", "⟦guida2.nessun_rifiuto_versione_heretic_immagini⟧", "⟦guida2.no⟧", "32k"),
    ("qwen3.6-35b-a3b-documenti", "⟦guida2.documenti_lunghi_fino_a_circa⟧", "⟦guida2.si⟧", "128k"),
]


def velocita(mid):
    """Token/s della voce: misurato qui (tempi.json) o una stima con '?'."""
    if mid.startswith("gemma"):
        return v.v("gemma-4-26b-a4b", "21")
    if mid.startswith("qwen4") and mid not in v._T:
        return "⟦guida2.da_misurare_a_pc_fermo⟧"
    if mid.startswith(("nemochonk", "inkling", "nemotron", "flint", "lfm", "hy-mt", "qwen4")):
        return v.v(mid, {"hy-mt3-30b": "20"}.get(mid, "?"))
    if mid == "janas-qwen3.6-35b-a3b":
        return v.v("janas-qwen3.6-35b-a3b", "?")
    if mid.endswith("abliterated"):
        return v.v("qwen3.6-35b-a3b-abliterated", "18")
    return v.v("qwen3.6-35b-a3b", "18")

IMMAGINI = {  # id -> per cosa
    "img-flux2-klein-4b": "⟦guida2.uso_di_tutti_i_giorni⟧",
    "img-mage-flow-turbo": "⟦guida2.scritte_prompt_seguito_alla_lettera⟧",
    "img-realvisxl-v5-lightning": "⟦guida2.foto_realistica_rapida_censura_leggera⟧",
    "img-minimax-h3-image": "⟦guida2.immagini_e_modifiche_con_fino⟧",
    "img-z-image-turbo": "⟦guida2.foto_realistica_di_qualita⟧",
    "img-qwen-image-2.1-turbo": "⟦guida2.la_qualita_migliore_scritte_sfondo⟧",
    "img-flux2-klein-9b": "⟦guida2.rende_come_z_image_non⟧",
    "img-anima-turbo": "⟦guida2.illustrazioni_anime_non_commerciale⟧",
    "img-iris-3b-turbo": "⟦guida2.sempre⟧",
    "img-ernie-image-turbo": "⟦guida2.testi_lunghi_poster_fumetti⟧",
    "img-lustify-endgame": "⟦guida2.esplicito_fotorealistico_rapido_sempre⟧",
    "img-z-image-turbo-nsfw": "⟦guida2.esplicito_segue_meglio_il_prompt⟧",
    "img-anima-turbo-12b": "⟦guida2.anime_consigliato_anima_b_la⟧",
    "img-one-obsession-anima": "⟦guida2.anime_fine_tune_di_anima⟧",
    "img-wai-illustrious": "⟦guida2.anime_su_sdxl_wai_v⟧",
    "img-raehoshi": "⟦guida2.anime_su_sdxl_raehoshi_illustrious⟧",
    "img-one-obsession": "⟦guida2.anime_con_un_tocco_retro⟧",
    "img-nova-comic": "⟦guida2.fumetto_americano_a_colori_su⟧",
    "img-beyond-reality": "⟦guida2.foto_ancora_piu_vere_fine⟧",
    "img-moss-image": "⟦guida2.scritte_e_stili_diversi_openmoss⟧",
    "img-ming-image": "⟦guida2.poster_grafica_impaginazione_ant_group⟧",
    "img-ideogram-4.6": "⟦guida2.tipografia_loghi_e_poster_non⟧",
    "img-minimax-h3-2passi": "⟦guida2.minimax_h_in_passi_rapido⟧",
    "img-qwen-image-2.1-texfix": "⟦guida2.qwen_image_con_decodifica_che⟧",
    "img-zenith": "⟦guida2.persone_e_ritratti_realistici_z⟧",
    "img-realarchvis": "⟦guida2.architettura_e_interni_sempre_immagini⟧",
    "img-krea2": "⟦guida2.rapido_acquerelli_e_disegni_passi⟧",
    "img-fibo2": "⟦guida2.immagini_ricche_e_ben_composte⟧",
    "img-juggernaut": "⟦guida2.foto_e_fotogrammi_da_film⟧",
    "img-flux3-klein": "⟦guida2.flux_klein_black_forest_labs⟧",
    "img-sdxl-base": "⟦guida2.sdxl_base_di_stability_ai⟧",
    "img-dreamshaper-xl": "⟦guida2.dreamshaper_xl_lightning_sdxl_artistico⟧",
    "img-sd15": "⟦guida2.stable_diffusion_con_lcm_e⟧",
}

_SU_FIBO = sum(x[0] == "img-fibo2" for x in v.STILI)
_LORA_FLUX3 = "⟦guida2.e⟧".join(x[2] for x in v.STILI if x[0] == "img-flux3-klein" and x[5])


def guida_modelli():
    tetto = tetto_janas()
    r = ["⟦guida2.guida_ai_modelli_di_server⟧", "",
         f"⟦guida2.aggiornata_il_tempi_misurati_su|oggi=OGGI⟧" + NOTA_TEMPI, "",
         "⟦guida2.le_novita_sono_in_fondo⟧", "",
         "⟦guida2.scelta_rapida⟧", "",
         "⟦guida2.predefinito_gemma_b_a_b_2⟧",
         "⟦guida2.un_altro_parere_codice_e⟧",
         "⟦guida2.domanda_veloce_o_chiacchiera_gemma⟧",
         "⟦guida2.quanto_ragionare_il_menu_reasoning⟧",
         "⟦guida2.problema_difficile_codice_analisi_calcoli⟧",
         "⟦guida2.documento_lungo_fino_a_circa⟧",
         "⟦guida2.contenuti_espliciti_o_argomenti_che⟧",
         "⟦guida2.strumenti_non_serve_accenderli_auto⟧",
         "⟦guida2.immagine_qualsiasi_flux_klein_predefinito⟧",
         "⟦guida2.progetti_schemi_e_disegni_con⟧",
         "⟦guida2.foto_realistica_realvisxl_rapida_o⟧",
         "⟦guida2.scritte_nell_immagine_mage_flow⟧",
         "⟦guida2.anime_anima_b_il_consigliato⟧",
         "⟦guida2.pittura_acquerello_fumetti_cinema_gli⟧",
         "⟦guida2.pittura_di_un_epoca_o⟧",
         "⟦guida2.togliere_lo_sfondo_togli_lo⟧",
         "⟦guida2.da_immagine_a_svg_loghi⟧",
         "⟦guida2.architettura_e_interni_realarchvis_xl⟧",
         "⟦guida2.traduzione_di_un_testo_hy⟧",
         "⟦guida2.immagine_esplicita_lustify_rapida_o⟧",
         "⟦guida2.canzone_con_voce_e_testo⟧",
         "⟦guida2.musica_senza_voce_loop_effetti⟧",
         "⟦guida2.lettura_ad_alta_voce_delle⟧",
         "",
         "⟦guida2.nessun_modello_e_caricato_all⟧", "",
         "⟦guida2.chat⟧", "",
         "⟦guida2.nel_menu_quando_usarlo_velocita⟧", "|---|---|---|---|---|"]
    for mid, uso, vede, ctx in CHAT:
        base = v.VARIANTI[mid][2] if mid in v.VARIANTI else mid      # schede ⚡ fast: stessa voce di llama-swap
        if not re.search(rf"^  {re.escape(base)}:$", CONF, re.M):
            continue
        nome = v.VARIANTI[mid][0] if mid in v.VARIANTI else v.CHAT[mid][0]
        r.append(f"⟦guida2.token_s|nome=nome|uso=uso|base=velocita(base)|vede=vede|ctx=ctx⟧")
    r += ["",
          "⟦guida2.quanto_ragionano_i_modelli_che⟧", "",
          "⟦guida2.strumenti_li_accende_auto_tools⟧", "",
          "⟦guida2.immagini⟧", "",
          f"⟦guida2.si_scelgono_dal_menu_choose|stili=len(v.STILI)⟧", ""]
    stili = {x[2]: x for x in v.STILI}
    for gid, nome, voci in v.GRUPPI:
        righe = []
        for x in voci:
            if x in stili:
                b, i, c, t, u, file, parole, descr = stili[x]
                if re.search(rf"^  {re.escape(b)}:$", CONF, re.M) and all(f.split(":")[0] in LORA for f in file.split("+")):
                    righe.append(f"⟦guida2.stile_su|c=v.menu_alias(c)|descr=descr|b=v.IMMAGINI[b][0]⟧")
            elif x in v.IMMAGINI and re.search(rf"^  {re.escape(x)}:$", CONF, re.M):
                righe.append(f"| {v.menu_alias(x)} | {IMMAGINI.get(x, v.IMMAGINI[x][1])} | {quant(x)} |")
        if righe:
            r += [f"### {nome}", "", "⟦guida2.nel_menu_per_cosa_quantizzazione⟧", "|---|---|---|"] + righe + [""]
    r += ["",
          "⟦guida2.proporzioni_e_dimensione_basta_scriverle⟧", "",
          "⟦guida2.modifiche_basta_allegare_l_immagine⟧", "",
          "⟦guida2.per_le_immagini_esplicite_il⟧", "",
          "⟦guida2.musica_con_voce_strumento_music⟧", "",
          "⟦guida2.canzoni_complete_con_voce_e⟧" + ("⟦guida2.misurati_qui⟧" if "musica-alta" in v._T else
                                                             "⟦guida2.stime_qui_da_misurare⟧") + ").", "",
          "⟦guida2.variante_modello_tempo_quando⟧", "|---|---|---|---|"]
    for var, nome, mod, pos, uso in [
            ("lampo", "⟦guida2.var_lampo⟧", "⟦guida2.turbo_b_senza_il_modello⟧", "1:10", "⟦guida2.sentire_subito_un_idea_struttura⟧"),
            ("bozza", "⟦guida2.var_bozza⟧", "⟦guida2.turbo_b_modello_linguistico_b⟧", "1:30", "⟦guida2.provare_testo_e_stile_prima⟧"),
            ("veloce", "⟦guida2.var_veloce⟧", "⟦guida2.turbo_b⟧", "2:00", "⟦guida2.canzone_completa_di_tutti_i⟧"),
            ("veloce-plus", "⟦guida2.var_veloce_plus⟧", "⟦guida2.sftturbo_b⟧", "2:00", "⟦guida2.come_veloce_piu_dettaglio_negli⟧"),
            ("alta", "⟦guida2.alta⟧", "⟦guida2.xl_turbo_b⟧", "3:00", "⟦guida2.il_miglior_rapporto_qualita_tempo⟧"),
            ("alta-plus", "⟦guida2.var_alta_plus⟧", "⟦guida2.xl_sftturbo⟧", "3:00", "⟦guida2.come_alta_timbro_piu_ricco⟧"),
            ("finale", "⟦guida2.var_finale⟧", "⟦guida2.sft_b_passi⟧", "3:30", "⟦guida2.versione_da_tenere_piu_curata⟧"),
            ("massima", "⟦guida2.var_massima⟧", "⟦guida2.xl_sft_passi⟧", "7:30", "⟦guida2.la_qualita_migliore⟧")]:
        chiave = "musica-" + var
        r.append(f"| {nome} | {mod} | ~{v.v(chiave, pos)} | {uso} |")
    r += ["",
          "⟦guida2.le_reti_che_sintetizzano_la⟧", "",
          "⟦guida2.scrivi_tu_il_testo_della⟧", "",
          "⟦guida2.suoni_senza_voce_strumento_sounds⟧", "",
          "⟦guida2.il_prompt_va_in_inglese⟧", "",
          "⟦guida2.che_cosa_modello_tempo_punti⟧", "|---|---|---|---|"]
    for cosa, mod, chiave, pos, note in [
            ("⟦guida2.musica_strumentale_loop_esatti⟧", "⟦guida2.stable_audio_small_predefinito⟧", "suoni-small-30s", "⟦guida2.s_per_s⟧", "⟦guida2.rapidissimo_khz_stereo_fino_a⟧"),
            ("⟦guida2.musica_strumentale_loop_esatti⟧", "⟦guida2.stable_audio_medium⟧", "suoni-medium-30s", "⟦guida2.s_per_s_2⟧", "⟦guida2.piu_ricco_e_vario_fino⟧"),
            ("⟦guida2.musica_strumentale⟧", "⟦guida2.magenta_realtime⟧", "suoni-magenta3-20s", "⟦guida2.per_s⟧", "⟦guida2.khz_stereo_groove_e_strumenti⟧"),
            ("⟦guida2.effetti_e_ambienti⟧", "⟦guida2.stable_audio_small_sfx_predefinito⟧", "suoni-effetto-5s", "⟦guida2.s_per_s_3⟧", "⟦guida2.rapido_fino_a_s⟧"),
            ("⟦guida2.effetti_e_ambienti⟧", "⟦guida2.moss_soundeffect_v_media_passi⟧", "suoni-moss-5s", "⟦guida2.min_per_effetto⟧", "⟦guida2.piu_precisi_khz_mono_fino⟧")]:
        r.append(f"| {cosa} | {mod} | ~{v.v(chiave, pos)} | {note} |")
    r += ["",
          "⟦guida2.stable_audio_small_e_medium⟧", "",
          "⟦guida2.voce⟧", "",
          "⟦guida2.lettura_delle_risposte_voci_piper⟧",
          "⟦guida2.dettatura_microfono_nella_casella_del⟧", "",
          "⟦guida2.dove_si_apre⟧", "",
          "⟦guida2.da_questo_pc_http⟧", "",
          ]
    return "\n".join(r)


# ---------------------------------------------------------------- guida agli strumenti
STRUMENTI = [
    ("immagini_sdcpp", "⟦guida2.images⟧", "⟦guida2.crea_e_modifica_immagini_con⟧",
     ["⟦guida2.fammi_un_immagine_di_una⟧",
      "⟦guida2.con_passi_o_la_voce⟧",
      f"⟦guida2.in_stile_pittura_a_olio|su_fibo=_SU_FIBO|lora_flux=_LORA_FLUX3⟧",
      f"⟦guida2.in_bozza_anche_dal_menu|bozza=v._T.get('img-flux3-klein-bozza', '?')|bozza2=v._T.get('img-fibo2-bozza', '?')⟧",
      "⟦guida2.allegando_una_foto_togli_la⟧",
      "⟦guida2.stile_acquerello_o_descritto_come⟧"]),
    ("ritocchi_sdcpp", "⟦guida2.retouch⟧", "⟦guida2.toglie_lo_sfondo_a_un⟧",
     ["⟦guida2.ingrandisci_questa_immagine_upscale_image⟧",
      "⟦guida2.allarga_questa_immagine_expand_image⟧",
      "⟦guida2.togli_lo_sfondo_a_questa⟧",
      "⟦guida2.trasforma_questo_logo_in_svg⟧"]),
    ("scritte_sdcpp", "⟦guida2.lettering⟧", "⟦guida2.immagini_con_le_parole_giuste⟧",
     ["⟦guida2.fammi_un_progetto_di_una⟧",
      "⟦guida2.il_tono_lo_decidi_tu⟧",
      "⟦guida2.un_blueprint_di_stile_leonardo⟧",
      "⟦guida2.progetto_di_una_macchina_in⟧",
      "⟦guida2.in_bozza_prova_rapida_poi⟧",
      "⟦guida2.e_inventa_uno_stile_senza⟧",
      "⟦guida2.con_un_titolo_semplice_titolo⟧",
      "⟦guida2.titolo_in_basso_a_destra⟧",
      "⟦guida2.disegna_un_gatto_e_scrivici⟧",
      "⟦guida2.un_poster_vintage_con_la⟧"]),
    ("musica_acestep", "⟦guida2.music⟧", "⟦guida2.canzoni_con_voce_e_testo⟧",
     ["⟦guida2.fai_una_canzone_pop_italiana⟧",
      "⟦guida2.variante_bozza_per_sentire_prima⟧",
      "⟦guida2.dando_il_testo_usa_questo⟧",
      "⟦guida2.un_genere_dal_menu_stile⟧",
      "⟦guida2.per_rifare_una_canzone_accendere⟧"]),
    ("remix_acestep", "⟦guida2.remix⟧", "⟦guida2.rifa_una_canzone_della_conversazione⟧",
     ["⟦guida2.dopo_una_canzone_o_allegando⟧",
      "⟦guida2.separa_la_voce_dalla_base⟧",
      "⟦guida2.rifai_da_a_secondi_allungala⟧",
      "⟦guida2.aggiungi_la_batteria_tieni_solo⟧"]),
    ("suoni_stable_audio", "⟦guida2.sounds⟧", "⟦guida2.musica_strumentale_loop_esatti_ed⟧",
     ["⟦guida2.una_base_lo_fi_hip⟧",
      "⟦guida2.un_loop_di_batteria_di⟧",
      "⟦guida2.l_effetto_di_una_porta⟧",
      "⟦guida2.una_scena_stazione_annuncio_the⟧"]),
    ("documenti", "⟦guida2.documents⟧", "⟦guida2.documenti_pdf_docx_odt_html⟧",
     ["⟦guida2.fammi_un_pdf_con_il⟧",
      "⟦guida2.un_foglio_ods_con_queste⟧",
      "⟦guida2.un_diagramma_di_flusso_del⟧",
      "⟦guida2.spiegami_con_un_grafico_il⟧",
      "⟦guida2.un_grafico_a_linee_di⟧"]),
    ("web", "⟦guida2.web⟧", "⟦guida2.ricerca_sul_web_con_searxng⟧",
     ["⟦guida2.cerca_le_novita_di_open⟧",
      "⟦guida2.leggi_questa_pagina_e_riassumila⟧"]),
    ("libri", "⟦guida2.books⟧", "⟦guida2.traduce_un_libro_intero_in⟧",
     ["⟦guida2.allegando_un_epub_traduci_questo⟧",
      "⟦guida2.a_che_punto_e_il⟧", "⟦guida2.ferma_la_traduzione⟧"]),
]

ALTRO = ["⟦guida2.terminal⟧", "",
         "⟦guida2.un_computer_linux_di_prova⟧", "",
         "⟦guida2.export_files_pulsante_sotto_ogni⟧", "",
         "⟦guida2.salva_i_blocchi_della_risposta⟧", "",
         "⟦guida2.dove_sono_i_file_sul⟧", "",
         "⟦guida2.ai_terminale_documenti_una_cartella⟧",
         "⟦guida2.ai_terminale_ingresso_file_da⟧",
         "⟦guida2.ai_file_della_chat_tutto⟧", ""]


def leggi_parametri():
    """Parametri veri degli strumenti, letti nel container open-webui (che ha pydantic e le dipendenze)."""
    for f, *_ in STRUMENTI:
        subprocess.run(["docker", "cp", os.path.join(QUI, f + ".py"), f"open-webui:/tmp/guida-{f}.py"], check=True)
    codice = r'''
import importlib.util, json, sys
out = {}
for f in sys.argv[1:]:
    s = importlib.util.spec_from_file_location(f, f"/tmp/guida-{f}.py"); m = importlib.util.module_from_spec(s)
    s.loader.exec_module(m)
    d = {}
    for cl in ("Valves", "UserValves"):
        d[cl] = [{"nome": n, "titolo": x.title or n, "predefinito": "-" if "key" in n else x.default,
                  "descrizione": x.description or "", "opzioni": (x.json_schema_extra or {}).get("enum")}
                 for n, x in getattr(getattr(m.Tools, cl, None), "model_fields", {}).items()]
    out[f] = d
print(json.dumps(out, ensure_ascii=False))
'''
    p = subprocess.run(["docker", "exec", "open-webui", "python3", "-c", codice, *[s[0] for s in STRUMENTI]],
                       capture_output=True, text=True, check=True)
    return json.loads(p.stdout)


def cella(s):
    return str(s).replace("|", "/").replace("\n", " ")


def guida_strumenti():
    par = leggi_parametri()
    r = ["⟦guida2.guida_agli_strumenti⟧", "",
         f"⟦guida2.aggiornata_il_gli_strumenti_li|oggi=OGGI⟧", "",
         "⟦guida2.i_tuoi_menu_valgono_solo⟧",
         "⟦guida2.impostazioni_dell_amministratore_valgono_per⟧", ""]
    for f, titolo, cosa, esempi in STRUMENTI:
        p = par[f]
        r += [f"## {titolo}", "", cosa, "", "⟦guida2.come_chiederlo⟧", ""] + [f"- {e}" for e in esempi] + [""]
        if p["UserValves"]:
            r += [f"⟦guida2.i_tuoi_menu_chat_controls|titolo=titolo⟧", "", "⟦guida2.menu_a_che_cosa_serve⟧", "|---|---|---|"]
            for x in p["UserValves"]:
                scelte = "<br>".join(cella(o) for o in (x["opzioni"] or []))
                r.append(f"| **{cella(x['titolo'])}** | {cella(x['descrizione'])} | {scelte} |")
            r.append("")
        r += ["⟦guida2.impostazioni_dell_amministratore⟧", "", "⟦guida2.parametro_valore_a_che_cosa⟧", "|---|---|---|"]
        for x in p["Valves"]:
            val = x["predefinito"]
            val = "⟦guida2.nascosta⟧" if val == "-" else "⟦guida2.si⟧" if val is True else "⟦guida2.no⟧" if val is False else (val if val != "" else "⟦guida2.vuoto⟧")
            r.append(f"| {cella(x['titolo'])} | `{cella(val)}` | {cella(x['descrizione'])} |")
        r.append("")
    r += ALTRO
    r += ["⟦guida2.i_valori_mostrati_sono_quelli⟧", ""]
    return "\n".join(r)


# ---------------------------------------------------------------- pubblicazione
def pubblica(titolo, md, vecchi=()):
    html = subprocess.run(["docker", "exec", "-i", "open-webui", "python3", "-c",
                           "import sys,markdown; print(markdown.markdown(sys.stdin.read(), extensions=['tables']))"],
                          input=md, capture_output=True, text=True, check=True).stdout
    contenuto = {"json": None, "html": html, "md": md}
    note = [n for n in api("GET", "/api/v1/notes/") if n.get("title") in (titolo, *vecchi)]
    if note:
        nid = note[0]["id"]
        pag = api("GET", f"/api/v1/notes/{nid}")["data"]["pages"][0]
        api("POST", f"/api/v1/notes/{nid}/update", {"title": titolo, "data": {"content": contenuto}, "page_id": pag["id"],
                                                    "page_revision": int(pag.get("revision") or 0)})
        print("⟦guida2.aggiornata⟧", titolo, nid)
    else:
        r = api("POST", "/api/v1/notes/create", {"title": titolo, "data": {"content": contenuto}, "access_grants": []})
        print("⟦guida2.creata⟧", titolo, r["id"])


def main():
    for nome, titolo, md in (("guida-modelli.md", "⟦guida2.guida_ai_modelli⟧", guida_modelli()),
                             ("guida-strumenti.md", "⟦guida2.guida_agli_strumenti_2⟧", guida_strumenti())):
        open(os.path.join(QUI, nome), "w", encoding="utf-8").write(md)
        pubblica(titolo, md)


if __name__ == "__main__":
    main()
