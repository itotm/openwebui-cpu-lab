#!/usr/bin/env python3
"""Writes the in-app note "Guida agli strumenti" from the Open WebUI tools: for each tool what it does, how to ask
for it, the user menus (UserValves) and the admin settings (Valves) with title, value and description taken from the
pydantic schema in the code.
Runs INSIDE the open-webui container (pydantic is there):  python3 tool_guide.py < sources.json > guide.md
sources.json = {"images_sdcpp": "<code>", ...} in the order of the guide."""
import json, sys, types

INTRO = {'lettering_sdcpp': "⟦tool_guide.pictures_right_words_projects_drawings⟧", 'images_sdcpp': "⟦tool_guide.creates_edits_pictures_stable_diffusion_cpp⟧", 'retouch_sdcpp': "⟦tool_guide.enlarges_pictures_chat_removes_background⟧", 'music_acestep': "⟦tool_guide.songs_voice_lyrics_ace_step_1⟧", 'remix_acestep': "⟦tool_guide.redoes_song_chat_attached_audio_file⟧", 'sounds_stable_audio': "⟦tool_guide.instrumental_music_exact_loops_sound_effects⟧", 'video_sdcpp': "⟦tool_guide.short_videos_audio_text_starting_final⟧", 'documents': "⟦tool_guide.pdf_word_docx_libreoffice_odt_powerpoint⟧", 'web': "⟦tool_guide.web_search_searxng_searxng_container_private⟧", 'faces_photomaker': "⟦tool_guide.new_pictures_face_person_taken_14⟧"}
INTRO["books"] = "⟦tool_guide.translates_whole_book_epub_format_background⟧"
COME = {
    "images_sdcpp": ("⟦tool_guide.images⟧", [
        "⟦tool_guide.make_me_picture_fox_woods_dawn⟧",
        "⟦tool_guide.make_me_draft_draft_flux_3⟧",
        "⟦tool_guide.attaching_photo_remove_person_background⟧",
        "⟦tool_guide.oil_painting_style_fibo_do_fibo⟧",
        "⟦tool_guide.8_steps_preference_steps_more_steps⟧",
        "⟦tool_guide.krea_fast_2_minutes_illustrations_juggernaut⟧",
        "⟦tool_guide.entry_chosen_image_menu_also_wins⟧",
        "⟦tool_guide.do_again_35mm_photo_new_picture⟧",
        "⟦tool_guide.like_french_comic_style_french_comic⟧",
        "⟦tool_guide.do_realvisxl_fast_45s_qwen_image⟧"]),
    "lettering_sdcpp": ("⟦tool_guide.lettering⟧", [
        "⟦tool_guide.make_me_project_machine_squeezes_lentils⟧",
        "⟦tool_guide.blueprint_cyanotype_white_lines_blue_paper⟧",
        "⟦tool_guide.other_project_styles_inventor_notebook⟧",
        "⟦tool_guide.project_machine_bruegel_style_any_style⟧",
        "⟦tool_guide.you_decide_tone_if_you_say⟧",
        "⟦tool_guide.draft_quick_trial_small_fewer_steps⟧",
        "⟦tool_guide.vintage_poster_words_visit_genoa_write⟧",
        "⟦tool_guide.invent_style_gemma_4_e4b_invents⟧",
        "⟦tool_guide.simple_title_title_set_font_instead⟧",
        "⟦tool_guide.title_bottom_right_top_left_place⟧",
        "⟦tool_guide.picture_chat_put_labels_parts_machine⟧"]),
    "retouch_sdcpp": ("⟦tool_guide.retouch⟧", [
        "⟦tool_guide.enlarge_picture_upscale_image_4_without⟧",
        "⟦tool_guide.enlarge_best_quality_upscale_image_fine⟧",
        "⟦tool_guide.extend_picture_expand_image_about_10⟧",
        "⟦tool_guide.remove_background_remove_background⟧",
        "⟦tool_guide.fix_faces_fix_faces_about_45⟧",
        "⟦tool_guide.turn_into_svg_image_svg_about⟧",
        "⟦tool_guide.make_another_version_image_svg_about⟧"]),
    "music_acestep": ("⟦tool_guide.music⟧", [
        "⟦tool_guide.make_pop_song_about_morning_city⟧",
        "⟦tool_guide.draft_variant_hear_idea_first_maximum⟧",
        "⟦tool_guide.giving_lyrics_use_these_lyrics_verse⟧",
        "⟦tool_guide.2_minutes_30_long_also_2⟧",
        "⟦tool_guide.lora_style_menu_style_one_style⟧",
        "⟦tool_guide.redo_song_separate_its_tracks_remix⟧"]),
    "remix_acestep": ("⟦tool_guide.remix⟧", [
        "⟦tool_guide.last_song_chat_attached_audio_file⟧",
        "⟦tool_guide.separate_voice_backing_4_tracks_6⟧",
        "⟦tool_guide.piece_add_electric_guitar_lego_extract⟧",
        "⟦tool_guide.rifai_canzone_remix_cover_extension_adding⟧"]),
    "sounds_stable_audio": ("⟦tool_guide.sounds⟧", [
        "⟦tool_guide.30_second_lo_fi_hip_hop⟧",
        "⟦tool_guide.8_bar_drum_loop_90_bpm⟧",
        "⟦tool_guide.sound_creaking_wooden_door_moss_high⟧",
        "⟦tool_guide.scene_station_announcement_train_milan⟧"]),
    "video_sdcpp": ("⟦tool_guide.video⟧", [
        "⟦tool_guide.make_3_second_video_cat_jumping⟧",
        "⟦tool_guide.attaching_picture_animate_leaves_move_wind⟧",
        "⟦tool_guide.attaching_photos_people_objects_two_them⟧"]),
    "faces_photomaker": ("⟦tool_guide.faces⟧", [
        "⟦tool_guide.attaching_14_photos_person_put_them⟧",
        "⟦tool_guide.more_alike_freer_changes_how_much⟧"]),
    "documents": ("⟦tool_guide.documents⟧", [
        "⟦tool_guide.make_me_pdf_recipe_carbonara_create⟧",
        "⟦tool_guide.create_ods_sheet_december_expenses_total⟧",
        "⟦tool_guide.draw_flow_chart_create_diagram_mermaid⟧",
        "⟦tool_guide.make_me_bar_chart_average_temperatures⟧"]),
    "web": ("⟦tool_guide.web⟧", [
        "⟦tool_guide.look_month_news_about_open_webui⟧",
        "⟦tool_guide.read_page_summarise_https_fetch_url⟧"]),
    "books": ("⟦tool_guide.books⟧", [
        "⟦tool_guide.attaching_epub_translate_epub_translate_book⟧",
        "⟦tool_guide.also_another_chat_how_far_book⟧",
        "⟦tool_guide.cancel_translation_cancel_book_attaching⟧"]),
}
sources = json.load(sys.stdin)
# Le valvole salvate in Open WebUI (Images ha stili, LoRA e prompt lì, non nel codice)
SAVED = sources.pop("_valves", {})
out = ["⟦tool_guide.tools_guide⟧", "",
       "⟦tool_guide.news_day_day_end_note_models⟧", "",
       "⟦tool_guide.what_does⟧",
       "|---|---|",
       "⟦tool_guide.image_choose_image_model_turns_images⟧",
       "⟦tool_guide.auto_tools_switch_default_reads_message⟧",
       "⟦tool_guide.retouch_switch_enlarges_pictures_removes⟧",
       "⟦tool_guide.tools_music_remix_sounds_video_faces⟧",
       "⟦tool_guide.documents_switch_pdf_word_libreoffice⟧",
       "⟦tool_guide.web_switch_web_search_searxng_searxng⟧",
       "⟦tool_guide.books_switch_translates_whole_epub⟧",
       "⟦tool_guide.machines_terminal_open_terminal_container⟧", "",
       "⟦tool_guide.turning_tool_off_middle_chat_makes⟧", "",
       "⟦tool_guide.without_turning_anything⟧", "",
       "⟦tool_guide.date_time_date_system_prompt_invisible⟧",
       "⟦tool_guide.export_files_button_below_each_answer⟧",
       "⟦tool_guide.one_heavy_job_time_single_queue⟧", "",
       "⟦tool_guide.there_two_kinds_parameters_icon_tells⟧", "",
       "⟦tool_guide.your_menus_only_you_chat_chat⟧",
       "⟦tool_guide.administrator_settings_everyone_workspace⟧", "",
       "⟦tool_guide.models_times_explained_note_models_guide⟧", ""]


def cell(s):
    return str(s).replace("|", "\\|").replace("\n", " ")


for name, code_ in sources.items():
    mod = types.ModuleType(name)
    exec(compile(code_, name, "exec"), mod.__dict__)
    T = mod.Tools
    title, examples = COME[name]
    descr = INTRO[name]
    version = next((r.split(":", 1)[1].strip() for r in code_.splitlines() if r.startswith("version:")), "")
    out += [f"## {title}", "", f"⟦tool_guide.version|descr=descr|version=version⟧", "", "⟦tool_guide.how_ask⟧", ""]
    out += [f"- {e}" for e in examples] + [""]
    if name in ("retouch_sdcpp", "remix_acestep"):  # stesso codice di Images / di Music: menu e impostazioni sono quelli della sezione di Images
        continue
    for cls, head in (("UserValves", f"⟦tool_guide.your_menus_chat_controls_valves|title=title⟧"),
                         ("Valves", "⟦tool_guide.administrator_settings⟧")):
        if not hasattr(T, cls):  # Documents e Web non hanno menu dell'utente
            continue
        sch = getattr(T, cls).model_json_schema()
        props = sch.get("properties") or {}
        if name == "lettering_sdcpp" and cls == "Valves":   # stesso codice di Images: impostazioni nella sezione di Images
            continue
        if not props:
            continue
        out += [head, ""]
        if cls == "UserValves":
            out += ["⟦tool_guide.menu_what_choices⟧", "|---|---|---|"]
            for k, p in props.items():
                if name == "lettering_sdcpp" and k != "project":   # gli altri menu sono quelli di Images
                    continue
                choices = p.get("enum") or (p.get("anyOf") or [{}])[0].get("enum") or []
                out.append(f"| **{cell(p.get('title', k))}** | {cell(p.get('description', ''))} | "
                           f"{'<br>'.join(cell(s) for s in choices) if choices else cell(p.get('default', ''))} |")
        else:
            out += ["⟦tool_guide.parameter_value_what⟧", "|---|---|---|"]
            for k, p in props.items():
                v = (SAVED.get(name) or {}).get(k, p.get("default", ""))
                if isinstance(v, str) and len(v) > 400:
                    v = v[:400].rsplit(" ", 1)[0] + f"⟦tool_guide.fonts|v=len(v)⟧"
                v = "⟦tool_guide.nascosta⟧" if "key" in k and v else ("⟦tool_guide.empty⟧" if v in ("", None) else ("⟦tool_guide.self⟧" if v is True else "⟦tool_guide.no⟧" if v is False else v))
                out.append(f"| {cell(p.get('title', k))} | `{cell(v)}` | {cell(p.get('description', ''))} |")
        out.append("")
out += ["⟦tool_guide.values_shown_those_use_defaults_tools⟧"]
print("\n".join(out))
