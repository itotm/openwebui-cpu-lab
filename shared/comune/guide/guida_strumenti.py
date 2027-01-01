#!/usr/bin/env python3
"""Writes the in-app note "Guida agli strumenti" from the Open WebUI tools: for each tool what it does, how to ask
for it, the user menus (UserValves) and the admin settings (Valves) with title, value and description taken from the
pydantic schema in the code.
Runs INSIDE the open-webui container (pydantic is there):  python3 guida_strumenti.py < sorgenti.json > guida.md
sorgenti.json = {"immagini_sdcpp": "<code>", ...} in the order of the guide."""
import json, sys, types

INTRO = {'scritte_sdcpp': "⟦guida1.immagini_con_le_parole_giuste⟧", 'immagini_sdcpp': "⟦guida1.crea_e_modifica_immagini_stable⟧", 'ritocchi_sdcpp': "⟦guida1.ingrandisce_le_immagini_della_chat⟧", 'musica_acestep': "⟦guida1.canzoni_con_voce_e_testo⟧", 'remix_acestep': "⟦guida1.rifa_una_canzone_della_chat⟧", 'suoni_stable_audio': "⟦guida1.musica_strumentale_loop_esatti_ed⟧", 'video_sdcpp': "⟦guida1.video_brevi_con_audio_da⟧", 'documenti': "⟦guida1.pdf_word_docx_libreoffice_odt⟧", 'web': "⟦guida1.ricerca_sul_web_con_searxng⟧", 'visi_photomaker': "⟦guida1.immagini_nuove_con_il_volto⟧"}
INTRO["libri"] = "⟦guida1.traduce_un_libro_intero_in⟧"
COME = {
    "immagini_sdcpp": ("⟦guida1.images⟧", [
        "⟦guida1.fammi_un_immagine_di_una⟧",
        "⟦guida1.fammi_una_bozza_di_o⟧",
        "⟦guida1.allegando_una_foto_togli_la⟧",
        "⟦guida1.in_stile_pittura_a_olio⟧",
        "⟦guida1.con_passi_o_la_preferenza⟧",
        "⟦guida1.con_krea_rapido_minuti_illustrazioni⟧",
        "⟦guida1.una_voce_scelta_nel_menu⟧",
        "⟦guida1.rifallo_in_stile_foto_mm⟧",
        "⟦guida1.come_un_fumetto_francese_stile⟧",
        "⟦guida1.fallo_con_realvisxl_rapido_s⟧"]),
    "scritte_sdcpp": ("⟦guida1.lettering⟧", [
        "⟦guida1.fammi_un_progetto_di_una⟧",
        "⟦guida1.un_blueprint_di_o_una⟧",
        "⟦guida1.altri_stili_dei_progetti_taccuino⟧",
        "⟦guida1.progetto_di_una_macchina_in⟧",
        "⟦guida1.il_tono_lo_decidi_tu⟧",
        "⟦guida1.in_bozza_prova_rapida_piccola⟧",
        "⟦guida1.un_poster_vintage_con_la⟧",
        "⟦guida1.e_inventa_uno_stile_lo⟧",
        "⟦guida1.con_un_titolo_semplice_titolo⟧",
        "⟦guida1.con_il_titolo_in_basso⟧",
        "⟦guida1.su_un_immagine_della_chat⟧"]),
    "ritocchi_sdcpp": ("⟦guida1.retouch⟧", [
        "⟦guida1.ingrandisci_questa_immagine_upscale_image⟧",
        "⟦guida1.ingrandisci_con_la_massima_qualita⟧",
        "⟦guida1.allarga_questa_immagine_expand_image⟧",
        "⟦guida1.togli_lo_sfondo_remove_background⟧",
        "⟦guida1.sistema_i_visi_fix_faces⟧",
        "⟦guida1.trasforma_in_svg_image_to⟧",
        "⟦guida1.fanne_un_altra_versione_image⟧"]),
    "musica_acestep": ("⟦guida1.music⟧", [
        "⟦guida1.fai_una_canzone_pop_italiana⟧",
        "⟦guida1.variante_bozza_per_sentire_prima⟧",
        "⟦guida1.con_ace_music_o_variante⟧",
        "⟦guida1.dando_il_testo_usa_questo⟧",
        "⟦guida1.lunga_minuti_e_anche_secondi⟧",
        "⟦guida1.stile_lora_menu_stile_un⟧",
        "⟦guida1.per_rifare_una_canzone_o⟧"]),
    "remix_acestep": ("⟦guida1.remix⟧", [
        "⟦guida1.sull_ultima_canzone_della_chat⟧",
        "⟦guida1.separa_la_voce_dalla_base⟧",
        "⟦guida1.su_un_brano_aggiungi_una⟧",
        "⟦guida1.rifai_canzone_remix_cover_allungamento⟧"]),
    "suoni_stable_audio": ("⟦guida1.sounds⟧", [
        "⟦guida1.una_base_lo_fi_hip⟧",
        "⟦guida1.un_loop_di_batteria_di⟧",
        "⟦guida1.l_effetto_di_una_porta⟧",
        "⟦guida1.una_scena_stazione_annuncio_the⟧"]),
    "video_sdcpp": ("⟦guida1.video⟧", [
        "⟦guida1.fai_un_video_di_secondi⟧",
        "⟦guida1.allegando_un_immagine_animala_le⟧",
        "⟦guida1.allegando_foto_di_persone_o⟧"]),
    "visi_photomaker": ("⟦guida1.faces⟧", [
        "⟦guida1.allegando_foto_di_una_persona⟧",
        "⟦guida1.piu_somigliante_o_piu_libero⟧"]),
    "documenti": ("⟦guida1.documents⟧", [
        "⟦guida1.fammi_un_pdf_con_la⟧",
        "⟦guida1.crea_un_foglio_ods_delle⟧",
        "⟦guida1.disegna_il_diagramma_di_flusso⟧",
        "⟦guida1.fammi_un_grafico_a_barre⟧"]),
    "web": ("⟦guida1.web⟧", [
        "⟦guida1.cerca_le_novita_di_open⟧",
        "⟦guida1.leggi_questa_pagina_e_riassumila⟧"]),
    "libri": ("⟦guida1.books⟧", [
        "⟦guida1.allegando_un_epub_traduci_questo⟧",
        "⟦guida1.anche_in_un_altra_chat⟧",
        "⟦guida1.annulla_la_traduzione_cancel_book⟧"]),
}
sorgenti = json.load(sys.stdin)
# Le valvole salvate in Open WebUI (Images ha stili, LoRA e prompt lì, non nel codice)
SALVATE = sorgenti.pop("_valvole", {})
out = ["⟦guida1.guida_agli_strumenti⟧", "",
       "⟦guida1.le_novita_giorno_per_giorno⟧", "",
       "⟦guida1.nel_che_cosa_fa⟧",
       "|---|---|",
       "⟦guida1.image_con_choose_image_model⟧",
       "⟦guida1.auto_tools_interruttore_acceso_di⟧",
       "⟦guida1.retouch_interruttore_ingrandisce_le_immagini⟧",
       "⟦guida1.tools_music_remix_sounds_video⟧",
       "⟦guida1.documents_interruttore_file_pdf_word⟧",
       "⟦guida1.web_interruttore_ricerca_web_con⟧",
       "⟦guida1.books_interruttore_traduce_un_epub⟧",
       "⟦guida1.machines_terminal_il_container_open⟧", "",
       "⟦guida1.accendere_o_spegnere_uno_strumento⟧", "",
       "⟦guida1.senza_accendere_niente⟧", "",
       "⟦guida1.data_e_ora_la_data⟧",
       "⟦guida1.pulsante_export_files_sotto_ogni⟧",
       "⟦guida1.un_lavoro_pesante_per_volta⟧", "",
       "⟦guida1.ci_sono_due_tipi_di⟧", "",
       "⟦guida1.i_tuoi_menu_valgono_solo⟧",
       "⟦guida1.impostazioni_dell_amministratore_valgono_per⟧", "",
       "⟦guida1.i_modelli_e_i_tempi⟧", ""]


def cella(s):
    return str(s).replace("|", "\\|").replace("\n", " ")


for nome, codice in sorgenti.items():
    mod = types.ModuleType(nome)
    exec(compile(codice, nome, "exec"), mod.__dict__)
    T = mod.Tools
    titolo, esempi = COME[nome]
    descr = INTRO[nome]
    versione = next((r.split(":", 1)[1].strip() for r in codice.splitlines() if r.startswith("version:")), "")
    out += [f"## {titolo}", "", f"⟦guida1.versione|descr=descr|versione=versione⟧", "", "⟦guida1.come_chiederlo⟧", ""]
    out += [f"- {e}" for e in esempi] + [""]
    if nome in ("ritocchi_sdcpp", "remix_acestep"):  # stesso codice di Images / di Music: menu e impostazioni sono quelli della sezione di Images
        continue
    for cls, intesta in (("UserValves", f"⟦guida1.i_tuoi_menu_chat_controls|titolo=titolo⟧"),
                         ("Valves", "⟦guida1.impostazioni_dell_amministratore⟧")):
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
            out += ["⟦guida1.menu_a_che_cosa_serve⟧", "|---|---|---|"]
            for k, p in props.items():
                if nome == "scritte_sdcpp" and k != "progetto":   # gli altri menu sono quelli di Images
                    continue
                scelte = p.get("enum") or (p.get("anyOf") or [{}])[0].get("enum") or []
                out.append(f"| **{cella(p.get('title', k))}** | {cella(p.get('description', ''))} | "
                           f"{'<br>'.join(cella(s) for s in scelte) if scelte else cella(p.get('default', ''))} |")
        else:
            out += ["⟦guida1.parametro_valore_a_che_cosa⟧", "|---|---|---|"]
            for k, p in props.items():
                v = (SALVATE.get(nome) or {}).get(k, p.get("default", ""))
                if isinstance(v, str) and len(v) > 400:
                    v = v[:400].rsplit(" ", 1)[0] + f"⟦guida1.caratteri|v=len(v)⟧"
                v = "⟦guida1.nascosta⟧" if "key" in k and v else ("⟦guida1.vuoto⟧" if v in ("", None) else ("⟦guida1.si⟧" if v is True else "⟦guida1.no⟧" if v is False else v))
                out.append(f"| {cella(p.get('title', k))} | `{cella(v)}` | {cella(p.get('description', ''))} |")
        out.append("")
out += ["⟦guida1.i_valori_mostrati_sono_quelli⟧"]
print("\n".join(out))
