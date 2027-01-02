#!/usr/bin/env python3
"""Writes two Open WebUI notes with the in-app guide, created or updated by title:
  "📘 Guida ai modelli"     which model to choose, with the times measured on this server
  "🧰 Guida agli strumenti" toggles, Images, Music, Sounds, Documents, Web, Terminal and Export: how to ask, parameters
Names and times come from image_catalog.py (and so from config/times.json); the tool parameters from the installed tools,
read inside the open-webui container. The markdown is also saved as model-guide.md and tool-guide.md.
Run it again after new measurements or tool changes:  python3 owui/model_guide.py"""
import json
import os
import re
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from owui import api  # noqa: E402
import image_catalog as v  # noqa: E402

TODAY = time.strftime("%Y-%m-%d")
CONF = open(os.path.join(HERE, "..", "config", "llama-swap", "config.yaml"), encoding="utf-8").read()
try:   # file LoRA scaricati: gli stili senza file non vanno in guida
    LORA = set(os.listdir(os.path.join(HERE, "..", "models", "images", "lora")))
except FileNotFoundError:
    LORA = set()
CHOICES = json.load(open(os.path.join(HERE, "..", "config", "choices.json")))
TIMES_NOTE = ("⟦model_guide.values_estimates_not_measured_here_yet⟧")


def janas_ceiling():
    m = re.search(r"--reasoning-budget (\d+)", CONF)
    return int(m.group(1)) if m else None


def quant(entry):
    """Quantizzazione del modello di immagini della voce (Q4_0 dove l'ha scelto config/choices.json)."""
    m = re.search(rf"^  {re.escape(entry)}:\n(?:(?:    .*|\s*)\n)*?(?=^  \S|^\S|\Z)", CONF, re.M)
    block = m.group(0) if m else ""
    f = re.search(r"(?:--diffusion-model|--model|-m)\s+(\S+)", block)
    if not f:
        return "?"
    q = re.search(r"(UD-Q\w+?|Q\d_[A-Z0-9_]+?|bf16|fp16|f16)(?:[.-]|$)", os.path.basename(f.group(1)), re.I)
    if q:
        return q.group(1).replace("UD-", "")
    return "GGUF" if f.group(1).endswith(".gguf") else "⟦model_guide.16_bit_original⟧"


# ---------------------------------------------------------------- guida ai modelli
CHAT = [  # id, quando usarlo, legge immagini, contesto
    ("gemma-4-26b-a4b", "⟦model_guide.default_gemma_4_26b_a4b_google⟧", "⟦model_guide.self⟧", "32k"),
    ("qwen4-35b-a3b", "⟦model_guide.qwen4_35b_a3b_qwen_swift_version⟧", "⟦model_guide.no⟧", "32k"),
    ("janas-qwen3.6-35b-a3b", "⟦model_guide.most_accurate_code_analysis_tools_janas⟧", "⟦model_guide.no⟧", "32k"),
    ("nemochonk-nano", "⟦model_guide.nemochonk_nano_95b_a7b_code_most⟧", "⟦model_guide.self⟧", "32k"),
    ("hy-mt3-30b", "⟦model_guide.translations_tencent_102_languages_paste⟧", "⟦model_guide.no⟧", "24k"),
    ("qwen3.6-35b-a3b-abliterated", "⟦model_guide.no_refusals_heretic_version_explicit⟧", "⟦model_guide.no⟧", "32k"),
    ("qwen3.6-35b-a3b-documents", "⟦model_guide.long_documents_up_about_100_pages⟧", "⟦model_guide.self⟧", "128k"),
]


def speed(mid):
    """Token/s della voce: misurato qui (times.json) o una stima con '?'."""
    if mid.startswith("gemma"):
        return v.v("gemma-4-26b-a4b", "21")
    if mid.startswith("qwen4") and mid not in v._T:
        return "⟦model_guide.measured_pc_idle⟧"
    if mid.startswith(("nemochonk", "inkling", "nemotron", "flint", "lfm", "hy-mt", "qwen4")):
        return v.v(mid, {"hy-mt3-30b": "20"}.get(mid, "?"))
    if mid == "janas-qwen3.6-35b-a3b":
        return v.v("janas-qwen3.6-35b-a3b", "?")
    if mid.endswith("abliterated"):
        return v.v("qwen3.6-35b-a3b-abliterated", "18")
    return v.v("qwen3.6-35b-a3b", "18")

IMAGES = {  # id -> per cosa
    "img-flux2-klein-4b": "⟦model_guide.everyday_use_quick_edits⟧",
    "img-mage-flow-turbo": "⟦model_guide.lettering_follows_prompt_letter⟧",
    "img-realvisxl-v5-lightning": "⟦model_guide.fast_realistic_photo_light_censorship_always⟧",
    "img-minimax-h3-image": "⟦model_guide.pictures_edits_up_16_references_licence⟧",
    "img-z-image-turbo": "⟦model_guide.high_quality_realistic_photo⟧",
    "img-qwen-image-2.1-turbo": "⟦model_guide.best_quality_lettering_transparent⟧",
    "img-flux2-klein-9b": "⟦model_guide.good_z_image_non_commercial⟧",
    "img-anima-turbo": "⟦model_guide.anime_illustrations_non_commercial⟧",
    "img-iris-3b-turbo": "⟦model_guide.sempre⟧",
    "img-ernie-image-turbo": "⟦model_guide.long_texts_posters_comics⟧",
    "img-lustify-endgame": "⟦model_guide.explicit_photorealistic_fast_always_768768⟧",
    "img-z-image-turbo-nsfw": "⟦model_guide.explicit_follows_prompt_better⟧",
    "img-anima-turbo-12b": "⟦model_guide.anime_recommended_anima_1_2b_base⟧",
    "img-one-obsession-anima": "⟦model_guide.anime_fine_tune_anima_non_commercial⟧",
    "img-wai-illustrious": "⟦model_guide.anime_sdxl_wai_v17_very_popular⟧",
    "img-raehoshi": "⟦model_guide.anime_sdxl_raehoshi_illustrious_1_1⟧",
    "img-one-obsession": "⟦model_guide.anime_retro_touch_sdxl_base_style⟧",
    "img-nova-comic": "⟦model_guide.colour_american_comic_sdxl_always_768768⟧",
    "img-beyond-reality": "⟦model_guide.even_more_real_photos_fine_tune⟧",
    "img-moss-image": "⟦model_guide.lettering_various_styles_openmoss⟧",
    "img-ming-image": "⟦model_guide.posters_graphics_layout_ant_group_slow⟧",
    "img-ideogram-4.6": "⟦model_guide.typography_logos_posters_non_commercial⟧",
    "img-minimax-h3-2steps": "⟦model_guide.minimax_h3_2_steps_fast_references⟧",
    "img-qwen-image-2.1-texfix": "⟦model_guide.qwen_image_2_1_decoder_corrects⟧",
    "img-zenith": "⟦model_guide.realistic_people_portraits_z_image_fine⟧",
    "img-realarchvis": "⟦model_guide.architecture_interiors_always_768768⟧",
    "img-krea2": "⟦model_guide.fast_watercolours_drawings_2_steps_its⟧",
    "img-fibo2": "⟦model_guide.rich_well_composed_pictures_default_edits⟧",
    "img-juggernaut": "⟦model_guide.photos_movie_stills_moss_retrained_photos⟧",
    "img-flux3-klein": "⟦model_guide.flux_3_klein_black_forest_labs⟧",
    "img-sdxl-base": "⟦model_guide.sdxl_1_0_base_stability_ai⟧",
    "img-dreamshaper-xl": "⟦model_guide.dreamshaper_xl_lightning_artistic_fast_sdxl⟧",
    "img-sd15": "⟦model_guide.stable_diffusion_1_5_2022_lcm⟧",
}

_SU_FIBO = sum(x[0] == "img-fibo2" for x in v.STYLES)
_LORA_FLUX3 = "⟦model_guide.and⟧".join(x[2] for x in v.STYLES if x[0] == "img-flux3-klein" and x[5])


def model_guide():
    ceiling = janas_ceiling()
    r = ["⟦model_guide.models_guide_server2⟧", "",
         f"⟦model_guide.updated_times_measured_pc_ryzen_9|oggi=TODAY⟧" + TIMES_NOTE, "",
         "⟦model_guide.names_times_follow_catalogue_measurements⟧", "",
         "⟦model_guide.quick_choice⟧", "",
         "⟦model_guide.default_gemma_4_26b_a4b_almost⟧",
         "⟦model_guide.another_opinion_code_agents_qwen4_35b⟧",
         "⟦model_guide.quick_question_chat_gemma_4_reasoning⟧",
         "⟦model_guide.how_much_reason_reasoning_menu_above⟧",
         "⟦model_guide.hard_problem_code_analysis_long_calculations⟧",
         "⟦model_guide.long_document_up_about_100_pages⟧",
         "⟦model_guide.explicit_content_subjects_others_refuse⟧",
         "⟦model_guide.tools_no_need_turn_them_auto⟧",
         "⟦model_guide.any_picture_flux_3_klein_default⟧",
         "⟦model_guide.projects_diagrams_drawings_labels_posters⟧",
         "⟦model_guide.realistic_photo_realvisxl_fast_z_image⟧",
         "⟦model_guide.words_picture_mage_flow_fast_qwen⟧",
         "⟦model_guide.anime_anima_1_2b_recommended_one⟧",
         "⟦model_guide.painting_watercolour_comics_cinema_styles⟧",
         "⟦model_guide.painting_period_painter_styles_groups⟧",
         "⟦model_guide.removing_background_remove_background⟧",
         "⟦model_guide.picture_svg_logos_icons_diagrams_charts⟧",
         "⟦model_guide.architecture_interiors_realarchvis_xl⟧",
         "⟦model_guide.translating_text_hy_mt3_30b_translator⟧",
         "⟦model_guide.explicit_picture_lustify_fast_z_image⟧",
         "⟦model_guide.song_voice_lyrics_music_tool_redo⟧",
         "⟦model_guide.music_without_voice_loops_effects_sounds⟧",
         "⟦model_guide.reading_answers_aloud_loudspeaker_icon_below⟧",
         "",
         "⟦model_guide.no_model_loaded_start_first_message⟧", "",
         "⟦model_guide.chat⟧", "",
         "⟦model_guide.menu_when_use_speed_reads_pictures⟧", "|---|---|---|---|---|"]
    for mid, use, sees, ctx in CHAT:
        base = v.VARIANTS[mid][2] if mid in v.VARIANTS else mid      # schede ⚡ fast: stessa voce di llama-swap
        if not re.search(rf"^  {re.escape(base)}:$", CONF, re.M):
            continue
        name = v.VARIANTS[mid][0] if mid in v.VARIANTS else v.CHAT[mid][0]
        r.append(f"⟦model_guide.tokens_s|name=name|use=use|base=speed(base)|sees=sees|ctx=ctx⟧")
    r += ["",
          "⟦model_guide.how_much_they_reason_reasoning_models⟧", "",
          "⟦model_guide.tools_auto_tools_turns_them_switch⟧", "",
          "⟦model_guide.images⟧", "",
          f"⟦model_guide.they_chosen_menu_choose_image_model|styles=len(v.STYLES)⟧", ""]
    styles = {x[2]: x for x in v.STYLES}
    for gid, name, entries in v.GROUPS:
        lines = []
        for x in entries:
            if x in styles:
                b, i, c, t, u, file, words, descr = styles[x]
                if re.search(rf"^  {re.escape(b)}:$", CONF, re.M) and all(f.split(":")[0] in LORA for f in file.split("+")):
                    lines.append(f"⟦model_guide.style|c=v.menu_alias(c)|descr=descr|b=v.IMAGES[b][0]⟧")
            elif x in v.IMAGES and re.search(rf"^  {re.escape(x)}:$", CONF, re.M):
                lines.append(f"| {v.menu_alias(x)} | {IMAGES.get(x, v.IMAGES[x][1])} | {quant(x)} |")
        if lines:
            r += [f"### {name}", "", "⟦model_guide.menu_what_quantisation⟧", "|---|---|---|"] + lines + [""]
    r += ["",
          "⟦model_guide.proportions_size_just_write_them_request⟧", "",
          "⟦model_guide.edits_just_attach_picture_ask_change⟧", "",
          "⟦model_guide.explicit_pictures_chat_model_must_qwen3⟧", "",
          "⟦model_guide.music_voice_music_tool_ace_step⟧", "",
          "⟦model_guide.complete_songs_voice_lyrics_description⟧" + ("⟦model_guide.measured_here⟧" if "music-alta" in v._T else
                                                             "⟦model_guide.estimates_measured_here⟧") + ").", "",
          "⟦model_guide.variant_model_time_when⟧", "|---|---|---|---|"]
    for var, name, mod, pos, use in [
            ("lampo", "⟦model_guide.sketch⟧", "⟦model_guide.turbo_2b_without_composing_model⟧", "1:10", "⟦model_guide.hear_idea_once_simpler_structure⟧"),
            ("bozza", "⟦model_guide.draft⟧", "⟦model_guide.turbo_2b_1_7b_language_model⟧", "1:30", "⟦model_guide.try_lyrics_style_before_good_version⟧"),
            ("veloce", "⟦model_guide.fast⟧", "⟦model_guide.turbo_2b⟧", "2:00", "⟦model_guide.complete_everyday_song⟧"),
            ("veloce-plus", "⟦model_guide.fast_plus⟧", "⟦model_guide.sftturbo50_2b⟧", "2:00", "⟦model_guide.like_fast_more_detail_instruments⟧"),
            ("alta", "⟦model_guide.alta⟧", "⟦model_guide.xl_turbo_4b⟧", "3:00", "⟦model_guide.best_balance_quality_time⟧"),
            ("alta-plus", "⟦model_guide.high_plus⟧", "⟦model_guide.xl_sftturbo50⟧", "3:00", "⟦model_guide.like_high_richer_timbre⟧"),
            ("finale", "⟦model_guide.final⟧", "⟦model_guide.sft_2b_32_steps⟧", "3:30", "⟦model_guide.version_keep_more_refined⟧"),
            ("massima", "⟦model_guide.maximum⟧", "⟦model_guide.xl_sft_32_steps⟧", "7:30", "⟦model_guide.best_quality⟧")]:
        key = "music-" + var
        r.append(f"| {name} | {mod} | ~{v.v(key, pos)} | {use} |")
    r += ["",
          "⟦model_guide.networks_synthesise_music_dit_all_q4⟧", "",
          "⟦model_guide.write_lyrics_yourself_have_chat_model⟧", "",
          "⟦model_guide.sounds_without_voice_sounds_tool⟧", "",
          "⟦model_guide.prompt_must_english_chat_model_translates⟧", "",
          "⟦model_guide.what_model_time_strengths_limits⟧", "|---|---|---|---|"]
    for what, mod, key, pos, note in [
            ("⟦model_guide.instrumental_music_exact_loops⟧", "⟦model_guide.stable_audio_3_small_default⟧", "suoni-small-30s", "⟦model_guide.7_s_30_s⟧", "⟦model_guide.very_fast_44_1_khz_stereo⟧"),
            ("⟦model_guide.instrumental_music_exact_loops⟧", "⟦model_guide.stable_audio_3_medium⟧", "suoni-medium-30s", "⟦model_guide.30_s_30_s⟧", "⟦model_guide.richer_more_varied_up_120_s⟧"),
            ("⟦model_guide.instrumental_music⟧", "⟦model_guide.magenta_realtime_3⟧", "suoni-magenta3-20s", "⟦model_guide.1_15_20_s⟧", "⟦model_guide.48_khz_stereo_groove_acoustic_instruments⟧"),
            ("⟦model_guide.effects_ambiences⟧", "⟦model_guide.stable_audio_3_small_sfx_default⟧", "suoni-effetto-5s", "⟦model_guide.3_s_5_s⟧", "⟦model_guide.fast_up_120_s⟧"),
            ("⟦model_guide.effects_ambiences⟧", "⟦model_guide.moss_soundeffect_v2_medium_25_steps⟧", "suoni-moss-5s", "⟦model_guide.8_min_per_effect⟧", "⟦model_guide.more_precise_48_khz_mono_up⟧")]:
        r.append(f"| {what} | {mod} | ~{v.v(key, pos)} | {note} |")
    r += ["",
          "⟦model_guide.stable_audio_3_small_medium_runs⟧", "",
          "⟦model_guide.voice⟧", "",
          "⟦model_guide.reading_answers_voices_piper_kokoro_kitten⟧",
          "⟦model_guide.dictation_microphone_message_box⟧", "",
          "⟦model_guide.where_open⟧", "",
          "⟦model_guide.pc_http_127_0_0_1⟧", "",
          ]
    return "\n".join(r)


# ---------------------------------------------------------------- guida agli strumenti
TOOLS = [
    ("images_sdcpp", "⟦model_guide.images_2⟧", "⟦model_guide.creates_edits_pictures_stable_diffusion_cpp⟧",
     ["⟦model_guide.make_me_picture_fox_woods_dawn⟧",
      "⟦model_guide.8_steps_entry_steps_valves_more⟧",
      f"⟦model_guide.oil_painting_style_fibo_do_again|su_fibo=_SU_FIBO|lora_flux=_LORA_FLUX3⟧",
      f"⟦model_guide.draft_also_menu_size_try_quickly|draft=v._T.get('img-flux3-klein-draft', '?')|draft2=v._T.get('img-fibo2-draft', '?')⟧",
      "⟦model_guide.attaching_photo_remove_person_background⟧",
      "⟦model_guide.watercolor_style_described_like_tintin_menu⟧"]),
    ("retouch_sdcpp", "⟦model_guide.retouch⟧", "⟦model_guide.removes_background_picture_conversation⟧",
     ["⟦model_guide.enlarge_picture_upscale_image_x4_without⟧",
      "⟦model_guide.extend_picture_expand_image_invents_scene⟧",
      "⟦model_guide.remove_background_picture_remove_background⟧",
      "⟦model_guide.turn_logo_into_svg_image_svg⟧"]),
    ("lettering_sdcpp", "⟦model_guide.lettering⟧", "⟦model_guide.pictures_right_words_projects_drawings⟧",
     ["⟦model_guide.make_me_project_machine_squeezes_lentils⟧",
      "⟦model_guide.you_decide_tone_if_you_say⟧",
      "⟦model_guide.blueprint_leonardo_style_like_nineteenth⟧",
      "⟦model_guide.project_machine_bruegel_style_any_style⟧",
      "⟦model_guide.draft_quick_trial_then_now_make⟧",
      "⟦model_guide.invent_style_without_window_different_every⟧",
      "⟦model_guide.simple_title_title_set_font_instead⟧",
      "⟦model_guide.title_bottom_right_called_presser_inventor⟧",
      "⟦model_guide.draw_cat_write_hello_below_words⟧",
      "⟦model_guide.vintage_poster_words_visit_genoa_write⟧"]),
    ("music_acestep", "⟦model_guide.music⟧", "⟦model_guide.songs_voice_lyrics_ace_step_1⟧",
     ["⟦model_guide.make_pop_song_about_morning_city⟧",
      "⟦model_guide.draft_variant_hear_idea_first_maximum⟧",
      "⟦model_guide.giving_lyrics_use_these_lyrics_verse⟧",
      "⟦model_guide.genre_menu_style_chat_controls_valves⟧",
      "⟦model_guide.redo_song_turn_remix_too_below⟧"]),
    ("remix_acestep", "⟦model_guide.remix⟧", "⟦model_guide.redoes_song_conversation_attached_audio_file⟧",
     ["⟦model_guide.after_song_attaching_mp3_do_again⟧",
      "⟦model_guide.separate_voice_backing_split_into_4⟧",
      "⟦model_guide.redo_20_35_seconds_extend_30⟧",
      "⟦model_guide.add_drums_keep_only_voice_build⟧"]),
    ("sounds_stable_audio", "⟦model_guide.sounds⟧", "⟦model_guide.instrumental_music_exact_loops_sound_effects⟧",
     ["⟦model_guide.30_second_lo_fi_hip_hop⟧",
      "⟦model_guide.8_bar_drum_loop_90_bpm⟧",
      "⟦model_guide.sound_creaking_wooden_door_moss⟧",
      "⟦model_guide.scene_station_announcement_train_milan⟧"]),
    ("documents", "⟦model_guide.documents⟧", "⟦model_guide.pdf_docx_odt_html_markdown_pptx⟧",
     ["⟦model_guide.make_me_pdf_summary_conversation_table⟧",
      "⟦model_guide.ods_sheet_these_expenses_divided_month⟧",
      "⟦model_guide.flow_chart_approval_process_create_diagram⟧",
      "⟦model_guide.explain_pythagoras_theorem_figure_create⟧",
      "⟦model_guide.line_chart_these_values_create_chart⟧"]),
    ("web", "⟦model_guide.web⟧", "⟦model_guide.web_search_searxng_searxng_container_without⟧",
     ["⟦model_guide.look_month_news_about_open_webui⟧",
      "⟦model_guide.read_page_summarise_https⟧"]),
    ("books", "⟦model_guide.books⟧", "⟦model_guide.translates_whole_book_epub_format_background⟧",
     ["⟦model_guide.attaching_epub_translate_book_into_your⟧",
      "⟦model_guide.how_far_book_when_finished_answer⟧", "⟦model_guide.stop_translation⟧"]),
]

OTHER = ["⟦model_guide.terminal⟧", "",
         "⟦model_guide.linux_test_computer_tools_container_open⟧", "",
         "⟦model_guide.export_files_button_below_each_answer⟧", "",
         "⟦model_guide.saves_blocks_answer_files_mermaid_graphviz⟧", "",
         "⟦model_guide.where_files_pc⟧", "",
         "⟦model_guide.ai_terminale_documents_one_folder_each⟧",
         "⟦model_guide.ai_terminale_ingresso_files_model_read⟧",
         "⟦model_guide.ai_file_della_chat_everything_uploaded⟧", ""]


def read_params():
    """Parametri veri degli strumenti, letti nel container open-webui (che ha pydantic e le dipendenze)."""
    for f, *_ in TOOLS:
        subprocess.run(["docker", "cp", os.path.join(HERE, f + ".py"), f"open-webui:/tmp/guide-{f}.py"], check=True)
    code_ = r'''
import importlib.util, json, sys
out = {}
for f in sys.argv[1:]:
    s = importlib.util.spec_from_file_location(f, f"/tmp/guide-{f}.py"); m = importlib.util.module_from_spec(s)
    s.loader.exec_module(m)
    d = {}
    for cl in ("Valves", "UserValves"):
        d[cl] = [{"name": n, "title": x.title or n, "default": "-" if "key" in n else x.default,
                  "description": x.description or "", "options": (x.json_schema_extra or {}).get("enum")}
                 for n, x in getattr(getattr(m.Tools, cl, None), "model_fields", {}).items()]
    out[f] = d
print(json.dumps(out, ensure_ascii=False))
'''
    p = subprocess.run(["docker", "exec", "open-webui", "python3", "-c", code_, *[s[0] for s in TOOLS]],
                       capture_output=True, text=True, check=True)
    return json.loads(p.stdout)


def cell(s):
    return str(s).replace("|", "/").replace("\n", " ")


def tool_guide():
    par = read_params()
    r = ["⟦model_guide.tools_guide⟧", "",
         f"⟦model_guide.updated_auto_tools_turns_tools_switch|oggi=TODAY⟧", "",
         "⟦model_guide.your_menus_only_you_chat_chat⟧",
         "⟦model_guide.administrator_settings_everyone_workspace⟧", ""]
    for f, title, what, examples in TOOLS:
        p = par[f]
        r += [f"## {title}", "", what, "", "⟦model_guide.how_ask⟧", ""] + [f"- {e}" for e in examples] + [""]
        if p["UserValves"]:
            r += [f"⟦model_guide.your_menus_chat_controls_valves|title=title⟧", "", "⟦model_guide.menu_what_choices⟧", "|---|---|---|"]
            for x in p["UserValves"]:
                choices = "<br>".join(cell(o) for o in (x["options"] or []))
                r.append(f"| **{cell(x['title'])}** | {cell(x['description'])} | {choices} |")
            r.append("")
        r += ["⟦model_guide.administrator_settings⟧", "", "⟦model_guide.parameter_value_what⟧", "|---|---|---|"]
        for x in p["Valves"]:
            val = x["default"]
            val = "⟦model_guide.nascosta⟧" if val == "-" else "⟦model_guide.self⟧" if val is True else "⟦model_guide.no⟧" if val is False else (val if val != "" else "⟦model_guide.empty⟧")
            r.append(f"| {cell(x['title'])} | `{cell(val)}` | {cell(x['description'])} |")
        r.append("")
    r += OTHER
    r += ["⟦model_guide.values_shown_defaults_tool_if_administrator⟧", ""]
    return "\n".join(r)


# ---------------------------------------------------------------- pubblicazione
def publish(title, md, old=()):
    html = subprocess.run(["docker", "exec", "-i", "open-webui", "python3", "-c",
                           "import sys,markdown; print(markdown.markdown(sys.stdin.read(), extensions=['tables']))"],
                          input=md, capture_output=True, text=True, check=True).stdout
    content = {"json": None, "html": html, "md": md}
    note = [n for n in api("GET", "/api/v1/notes/") if n.get("title") in (title, *old)]
    if note:
        nid = note[0]["id"]
        pag = api("GET", f"/api/v1/notes/{nid}")["data"]["pages"][0]
        api("POST", f"/api/v1/notes/{nid}/update", {"title": title, "data": {"content": content}, "page_id": pag["id"],
                                                    "page_revision": int(pag.get("revision") or 0)})
        print("⟦model_guide.aggiornata⟧", title, nid)
    else:
        r = api("POST", "/api/v1/notes/create", {"title": title, "data": {"content": content}, "access_grants": []})
        print("⟦model_guide.creata⟧", title, r["id"])


def main():
    for name, title, md in (("model-guide.md", "⟦model_guide.models_guide⟧", model_guide()),
                             ("tool-guide.md", "⟦model_guide.tools_guide_2⟧", tool_guide())):
        open(os.path.join(HERE, name), "w", encoding="utf-8").write(md)
        publish(title, md)


if __name__ == "__main__":
    main()
