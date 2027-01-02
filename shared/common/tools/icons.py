#!/usr/bin/env python3
"""Icone dei titoli e dei parametri di Images, Retouch e Lettering, e funzioni comuni di image_tools.py, che li genera."""
import re

TOOLS = {
    "images_sdcpp.py": ("🎨", "Images (sd.cpp)"),
}

# parametro -> (icona, etichetta). Vale per tutti e tre gli strumenti; i nomi uguali hanno lo stesso significato.
PARAMS = {
    # immagini
    "preview": ("👀", "⟦icons.preview⟧"),
    "preview_width": ("📏", "⟦icons.preview_width⟧"),
    "default_format": ("🖼️", "⟦icons.default_proportions⟧"),
    "fixed_sizes": ("📐", "⟦icons.models_fixed_size⟧"),
    "megapixel_notice": ("🚧", "⟦icons.warning_above_these_megapixels⟧"),
    "edit_models": ("🪄", "⟦icons.models_can_edit⟧"),
    "model_lora": ("🧬", "⟦icons.loras_per_model⟧"),
    "model_prompt": ("💬", "⟦icons.words_start_prompt_per_model⟧"),
    "edit_megapixel": ("📐", "⟦icons.maximum_megapixels_edit⟧"),
    "max_edit_images": ("🔢", "⟦icons.source_images_maximum⟧"),
    "max_images_per_model": ("🔢", "⟦icons.source_images_exceptions_per_model⟧"),
    "upscale_model": ("🔍", "⟦icons.entry_upscales⟧"),
    "upscaler": ("🔍", "⟦icons.upscale_model⟧"),
    "upscale_megapixel": ("📐", "⟦icons.maximum_megapixels_upscale⟧"),
    "styles": ("🖌", "⟦icons.styles_name_family⟧"),
    "style": ("🖌", "⟦icons.style⟧"),
    "fixed_steps": ("👣", "⟦icons.models_fixed_steps⟧"),
    "fast_models": ("⚡", "⟦icons.models_full_size_draft⟧"),
    "fine_engine": ("🔍", "⟦icons.engine_fine_upscale⟧"),
    "file_kandinsky": ("🔍", "⟦icons.kandinsky_imagesr_files⟧"),
    "outpaint_model": ("↔", "⟦icons.model_expanding⟧"),
    "outpaint_lora": ("↔", "⟦icons.lora_expanding⟧"),
    "outpaint_megapixel": ("↔", "⟦icons.working_area_expanding⟧"),
    "genres": ("🧭", "⟦icons.user_choice_generic_styles⟧"),
    "names": ("🏷", "⟦icons.extra_names_models⟧"),
    "background_model": ("✂️", "⟦icons.entry_removes_background⟧"),
    "svg_model": ("📐", "⟦icons.entry_creates_svgs⟧"),
    "token_svg": ("📏", "⟦icons.maximum_length_svg_tokens⟧"),
    # scritte (🔤 Lettering) e aiutanti piccoli
    "choice_model": ("🧭", "⟦icons.helper_picks_entries_offer⟧"),
    "choice_time": ("⏱️", "⟦icons.choice_helper_maximum_seconds⟧"),
    "vision_model": ("👁️", "⟦icons.captions_helper_finds_parts⟧"),
    "project_model": ("🌈", "⟦icons.projects_model_draws_them⟧"),
    "title_model": ("🌿", "⟦icons.projects_model_draws_title⟧"),
    "project": ("📐", "⟦icons.project_style⟧"),
    "caption_margin": ("↔️", "⟦icons.captions_width_margins⟧"),
    "layout": ("🧩", "⟦icons.projects_layout_libera_margini⟧"),
    "lettering_models": ("🔤", "⟦icons.lettering_models_write⟧"),
    "check_model": ("🔎", "⟦icons.lettering_helper_rereads⟧"),
    "lettering_attempts": ("🔁", "⟦icons.lettering_attempts_model⟧"),
    "max_lettering_chars": ("📏", "⟦icons.lettering_maximum_length_model⟧"),
    "lettering_megapixel": ("📐", "⟦icons.lettering_maximum_megapixels⟧"),
    "stitching_threshold": ("🧵", "⟦icons.lettering_threshold_merging⟧"),
    "font_folder": ("📁", "⟦icons.lettering_fonts_folder⟧"),
    "fonts": ("🔠", "⟦icons.lettering_fonts_look⟧"),
    # riscrittura delle scritte (🔤 Lettering acceso)
    "rewrite_lettering": ("✍️", "⟦icons.lettering_rewrite_one_images⟧"),
    "max_lettering_blocks": ("🔢", "⟦icons.lettering_text_groups_maximum⟧"),
    "lettering_temperature": ("🌡️", "⟦icons.lettering_temperature_texts⟧"),
    "fine_model": ("🔬", "⟦icons.entry_fine_upscale⟧"),
    "retouch_model": ("🩹", "⟦icons.entry_face_hand_retouch⟧"),
    "photo_retouch": ("🩹", "⟦icons.retouch_model_photos⟧"),
    "retouch_photo_vae": ("🩹", "⟦icons.retouch_vae_photos⟧"),
    "retouch_detectors": ("🩹", "⟦icons.retouch_detectors_folder⟧"),
    "retouch_side": ("🩹", "⟦icons.retouch_side_redrawn_area⟧"),
    "retouch_megapixel": ("🩹", "⟦icons.retouch_maximum_megapixels⟧"),
    "file_seedvr2": ("📦", "⟦icons.seedvr2_files⟧"),
    "megapixel_seedvr2": ("📐", "⟦icons.maximum_megapixels_fine_upscale⟧"),
    "redo_variant": ("🔁", "⟦icons.remix_variant⟧"),
    "base_variant": ("🧱", "⟦icons.variant_add_extract_complete⟧"),
    "music_styles": ("🎸", "⟦icons.styles_lora_family⟧"),
    "music_style": ("🎸", "⟦icons.style⟧"),
    "format": ("📐", "⟦icons.format⟧"),
    "size": ("📏", "⟦icons.size⟧"),
    # musica
    "ace_server_url": ("🔌", "⟦icons.ace_server_address⟧"),
    "lm_model": ("✍️", "⟦icons.language_model⟧"),
    "lm_cost": ("🧮", "⟦icons.estimate_cost_language_model⟧"),
    "draft_lm_model": ("📝", "⟦icons.language_model_draft⟧"),
    "draft_lm_cost": ("🧮", "⟦icons.estimate_cost_draft_model⟧"),
    "style_model": ("🎀", "⟦icons.flux_3_fibo⟧"),
    "final_steps": ("👣", "⟦icons.steps_final_maximum⟧"),
    "default_variant": ("🎼", "⟦icons.default_variant⟧"),
    "guidance_scale": ("🧭", "Guidance scale"),
    "default_duration": ("🕒", "⟦icons.default_length⟧"),
    "variant": ("🎼", "⟦icons.variant⟧"),
    "language_model": ("✍️", "⟦icons.language_model⟧"),
    "draft_language_model": ("📝", "⟦icons.language_model_draft⟧"),
    # suoni
    "llama_swap_url": ("🔌", "⟦icons.llama_swap_address⟧"),
    "llama_swap_api_key": ("🔑", "⟦icons.llama_swap_key⟧"),
    "instrumental_model": ("🎹", "⟦icons.entry_stable_audio_small_music⟧"),
    "effect_model": ("💥", "⟦icons.effects_model⟧"),
    "medium_model": ("🎹", "⟦icons.entry_stable_audio_medium⟧"),
    "magenta_model": ("🎷", "⟦icons.entry_magenta_realtime_3⟧"),
    "moss_model": ("💥", "⟦icons.entry_moss_soundeffect⟧"),
    "default_music": ("🎹", "⟦icons.music_default_model⟧"),
    "default_effects": ("💥", "⟦icons.effects_default_model⟧"),
    "steps": ("👣", "⟦icons.steps⟧"),
    "tail_seconds": ("🔚", "⟦icons.tail_seconds⟧"),
    "tail": ("🔚", "⟦icons.queue⟧"),
    "keep_model": ("📌", "⟦icons.keep_model_memory⟧"),
    "instrumental_duration": ("🕒", "⟦icons.length_instrumental⟧"),
    "effect_duration": ("🕒", "⟦icons.length_effect⟧"),
    "wav_max_duration": ("💾", "⟦icons.maximum_length_wav⟧"),
    "music_model": ("🎹", "⟦icons.music_model⟧"),
    "fixed_estimate": ("🧮", "⟦icons.estimate_fixed_seconds⟧"),
    "estimate_per_second": ("🧮", "⟦icons.estimate_seconds_per_second_audio⟧"),
    # comuni
    "max_duration": ("🕒", "⟦icons.maximum_length⟧"),
    "mp3_bitrate": ("💾", "⟦icons.mp3_bitrate⟧"),
    "poll_interval": ("🔁", "⟦icons.check_interval⟧"),
    "status_interval": ("📣", "⟦icons.status_line_interval⟧"),
    "timeout": ("⏳", "⟦icons.maximum_time⟧"),
    "time_margin": ("⏳", "⟦icons.margin_estimate⟧"),
    "dcw": ("🌊", "⟦icons.dcw⟧"),
    "loading_timeout": ("⏳", "⟦icons.maximum_loading_time⟧"),
    "http_timeout": ("⏳", "⟦icons.maximum_time_request⟧"),
    "estimate_correction": ("🧮", "⟦icons.estimate_correction⟧"),
}

FIELD = re.compile(r"^(\s{8})(\w+)(: [^=\n]+ = Field\()", re.M)


# togli sfondo e ingrandimento passano in uno strumento a parte, «Retouch», che si accende dal menu «+», sopra Image
RETOUCHES = ("retouch_sdcpp.py", "🪄 Retouch (sd.cpp)",
            "Removes the background of an image, upscales it, extends it beyond its borders, repairs faces and hands in photos or turns it into an SVG (models served by llama-swap), "
            "with progress and timings in the chat.")


def hide(text, methods):
    for m in methods:
        old = f"    async def {m}("
        assert text.count(old) == 1, f"⟦icons.missing|old=old⟧"
        assert f"self.{m}(" not in text, f"⟦icons.called_inside|m=m⟧"
        text = text.replace(old, f"    async def _{m}(")
    return text


# image_with_text sta in uno strumento a parte, «Lettering», interruttore del menu «+» spento
# di serie. Stesso codice e stesse valvole di Images (sito.STRUMENTI): la scena la sceglie come generate_image.
LETTERINGS = ("lettering_sdcpp.py", "🔤 Lettering (sd.cpp)",
           "Images with exact words: labelled projects, machines and diagrams with explanations, arrows and their own styles, "
           "titles, captions and signs; the scene from any image model, the words typeset or drawn and read back.")


def without_projects(t):
    """La preferenza «📐 Stile dei progetti» resta solo in Lettering."""
    t, n = re.subn(r"        project: str = Field\([\s\S]*?\n        \)\n", "", t)
    assert n == 1, "⟦icons.project_preference_not_found⟧"
    return t
