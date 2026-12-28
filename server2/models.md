# server2 — models

Every model file used by the configuration. The full list with complete sha256 values is in
[models.tsv](models.tsv); the same files, in the format read by the download script, are in
[scripts/manifest-modelli.tsv](scripts/manifest-modelli.tsv). Paths are relative to the models folder
(`~/.local/share/ai/modelli` on the host, mounted as `/srv/modelli` in the `ai` container), as referenced in
[config/llama-swap/config.yaml](config/llama-swap/config.yaml).

- **Origin**: `HF owner/repo` = downloaded from Hugging Face and checked against the sha256 published there (LFS oid);
  `Civitai modelVersion N` = downloaded from Civitai with the API (needs `CIVITAI_TOKEN`), checked against the
  published sha256; `local: converted or derived` = produced on this server (see below).
- **Used by**: the llama-swap entries whose command line references the file (or its folder), the image entries
  whose styles or fixed LoRA use it, or the services outside llama-swap: `(ace-server)` for songs,
  `(voice service)` for text-to-speech, `(dictation service)` for speech-to-text; `(source of a local conversion)` = downloaded only to be converted.
- LoRA adapters of the songs are shown as one row per kind.
- The dictation models are not in the manifest: the model manager of audio.cpp downloads them ([setup.md](setup.md#3-models)).

## Download

```sh
cd ~/.local/share/ai
python3 bin/scarica-manifest.py --anche-incerti config/manifest-modelli.tsv  # resumes, checks sha256, skips what is there
bin/converti-q8.sh                                                           # the local conversions below
```

## Converted or modified locally

| Result | Made from | How |
| --- | --- | --- |
| `immagini/mage-flow-turbo/mage_flow_turbo-Q8_0.gguf`, `mage_flow_edit_turbo-Q8_0.gguf`, `immagini/qwen-image-2.1-turbo/qwen_image_2.1_turbo-Q8_0.gguf`, `immagini/anima/anima-turbo-v1.2b-Q8_0.gguf`, `immagini/anima-finetune/one-obsession-anima-v5-Q8_0.gguf` | the published bf16 safetensors (rows marked "source of a local conversion") | `sd-cli -M convert --type q8_0`, run by [converti-q8.sh](scripts/converti-q8.sh); the source can be deleted afterwards |
| `immagini/lora/minimax_h3_pdmd_2nfe_comfyui.safetensors` | the published MiniMax-H3 2-step LoRA | the text `alpha` in the safetensors metadata is moved to `alpha_nota` by [correggi-lora-metadati.py](scripts/correggi-lora-metadati.py) (sd.cpp rejects the published header); size and sha256 change |
| `immagini/iris/iris-3b-turbo.safetensors` | the file published by speridlabs | renamed only |
| `llm/gemma-4-26b-a4b-qat/gemma-4-26B-A4B-it-qat.vision.jns` | the image encoder of `google/gemma-4-26B-A4B-it-qat-q4_0-unquantized`, the original QAT model (its last layer differs from the one of the normal Gemma 4) | [estrai_visione.py](../server1/scripts/estrai_visione.py), then `hf2jns_vision` of Janas; Janas finds the file beside the GGUF and reads images with it (it does not use the `mmproj` file) |
| `llm/qwen3.6-35b-a3b-janas/qwen3.6-35b-a3b-q4km.jns` | `Qwen_Qwen3.6-35B-A3B-Q4_K_M.gguf` of `bartowski/Qwen_Qwen3.6-35B-A3B-GGUF` | converted to the Janas format with the Janas tools; the GGUF can be deleted afterwards |
| `llm/qwen3.6-heretic/qwen3.6-35b-a3b-heretic-q4ks.jns` | the "heretic" Q4_K_S GGUF of `mradermacher` (row marked "source of a local conversion") | converted with `gguf2jns` of Janas and checked with `jns_check verify` (0 wrong tensors of 10496); the GGUF can be deleted afterwards |
| `llm/hy-mt3/Hy-MT3-30B-A3B-Q4_K_M-Q8.gguf` | `Hy-MT3-30B-A3B-Q4_K_M.gguf` of `tencent/Hy-MT3-30B-A3B-GGUF` | its 146 bf16 tensors rewritten in Q8_0 by [bf16_q8.py](scripts/bf16_q8.py), the others identical; the source can be deleted afterwards |
| `llm/qwen36-langfix/langfix_qwen36.pt` | `langfix_v4.pt` of [yi-sudo/qwen4-langfix](https://github.com/yi-sudo/qwen4-langfix) (Apache-2.0) | rebuilt for Qwen3.6, which has the same tokenizer and hidden size as Qwen4: the table of penalties for words in other scripts, used by Janas `--langfix` |
| `immagini/detectors/face_yolov8n.safetensors`, `hand_yolov8n.safetensors` | `face_yolov8n.pt`, `hand_yolov8n.pt` of `Bingsu/adetailer` | `scripts/convert_yolov8_to_safetensors.py` of stable-diffusion.cpp; used by the face and hand repair of the Retouch tool |
| `musica/adapters/eurobeat-2b/` | `adapter_model.originale.safetensors` of `tarn59/super_eurobeats_ACE_STEP-1.5-lora` | tensor names fixed (the `base_model.model.` prefix repeated four times becomes one) and an `adapter_config.json` written like the other genre adapters (r 128, alpha 256) |
| `musica/adapters/blues-2b-base.safetensors`, `reggae-2b-base.safetensors` | the Blues and Reggae DoRA adapters of ryanontheinside on Civitai (modelVersion 2999441 and 3024671) | rewritten as LyCORIS LoKr by [converti_dora.py](scripts/converti_dora.py), because ace-server does not read DoRA |
| BEYOND REALITY 3.0 (Z-Image Turbo) | the published bf16 safetensors | no file: quantized to Q8_0 when the entry loads (`--type q8_0`) |
| LUSTIFY, RealVisXL, WAI-Illustrious, RealArchvis and the other SDXL models | the published safetensors | no file: used as published (16 bit) |

<!-- generated; files: 439, total 508 GB -->

## Chat and language models

| File (under `/srv/modelli/llm`) | GB | Origin | sha256 | Used by (llama-swap entries) |
| --- | ---: | --- | --- | --- |
| `embeddinggemma-2/embeddinggemma-2-Q8_0.gguf` | 0.31 | HF `unsloth/embeddinggemma-2-GGUF` | 6f1bd4ac6c5d… | `embeddinggemma-2` |
| `gemma-4-26b-a4b-qat/gemma-4-26B-A4B-it-qat-UD-Q4_K_XL.gguf` | 14.25 | HF `unsloth/gemma-4-26B-A4B-it-qat-GGUF` | a7c5bc715f5f… | `gemma-4-26b-a4b` |
| `gemma-4-26b-a4b-qat/gemma-4-26B-A4B-it-qat.vision.jns` | 1.15 | local: made with hf2jns_vision of Janas | ba9ee2638a25… | `gemma-4-26b-a4b` |
| `gemma-4-26b-a4b-qat/mtp-gemma-4-26B-A4B-it-Q4_0.gguf` | 0.25 | HF `unsloth/gemma-4-26B-A4B-it-qat-GGUF` | 7272d97595f0… | `gemma-4-26b-a4b` |
| `gemma-4-e2b/gemma-4-E2B-it-Q8_0.gguf` | 5.05 | HF `unsloth/gemma-4-E2B-it-GGUF` | 605d3c2647d7… | `gemma-4-e2b-compiti` |
| `gemma-4-e4b-qat/gemma-4-E4B-it-qat-UD-Q4_K_XL.gguf` | 4.22 | HF `unsloth/gemma-4-E4B-it-qat-GGUF` | df0fd4ee0707… | `gemma-4-e4b` |
| `gemma-4-e4b-qat/mmproj-F16.gguf` | 0.99 | HF `unsloth/gemma-4-E4B-it-GGUF` | ddf46c21d707… | `gemma-4-e4b` |
| `hy-mt3/Hy-MT3-30B-A3B-Q4_K_M.gguf` | 19.50 | HF `tencent/Hy-MT3-30B-A3B-GGUF` | 6e301af0e6d3… | `(source of a local conversion)` |
| `hy-mt3/Hy-MT3-30B-A3B-Q4_K_M-Q8.gguf` | 18.79 | local: converted from tencent/Hy-MT3-30B-A3B-GGUF | d949d32638ec… | `hy-mt3-30b-a3b` |
| `nemochonk-nano/mmproj-NemoChonk-Nano-95B-A7B-Preview-Q8_0.gguf` | 1.83 | HF `ISTA-DASLab/NemoChonk-Nano-95B-A7B-Preview-GSQ-RCO-GGUF` | fb2f2b7bd583… | `nemochonk-nano` |
| `nemochonk-nano/NemoChonk-Nano-95B-A7B-Preview-GSQ-RCO-IQ3_XXS.gguf` | 37.01 | HF `ISTA-DASLab/NemoChonk-Nano-95B-A7B-Preview-GSQ-RCO-GGUF` | 2cf406d8e2e4… | `nemochonk-nano` |
| `qwen3.6-35b-a3b-janas/qwen3.6-35b-a3b-q4km.jns` |  | local: converted from bartowski/Qwen_Qwen3.6-35B-A3B-GGUF (Q4_K_M) |  | `qwen3.6-35b-a3b-janas` |
| `qwen3.6-35b-a3b-mtp/Qwen3.6-35B-A3B-UD-Q4_K_XL.gguf` | 22.85 | HF `unsloth/Qwen3.6-35B-A3B-MTP-GGUF` | 55983c5a75a1… | `qwen3.6-35b-a3b-documenti` |
| `qwen3.6-35b-a3b-mtp/mmproj-F16.gguf` | 0.90 | HF `unsloth/Qwen3.6-35B-A3B-MTP-GGUF` | 71f3cbc1f7cc… | `qwen3.6-35b-a3b-documenti` |
| `qwen3.6-heretic/qwen3.6-35b-a3b-heretic-q4ks.jns` | 20.37 | local: converted from the GGUF below | 1eb493f282d2… | `qwen3.6-35b-a3b-abliterated` |
| `qwen3.6-heretic/Qwen3.6-35B-A3B-uncensored-heretic-Native-MTP-Preserved.i1-Q4_K_S.gguf` | 20.37 | HF `mradermacher/Qwen3.6-35B-A3B-uncensored-heretic-Native-MTP-Preserved-i1-GGUF` | a01facbb6b30… | `(source of a local conversion)` |
| `qwen36-langfix/langfix_qwen36.pt` |  | local: derived from yi-sudo/qwen4-langfix |  | `qwen3.6-35b-a3b-abliterated`, `qwen3.6-35b-a3b-janas` |
| `qwen4-langfix/langfix_v4.pt` |  | GitHub yi-sudo/qwen4-langfix (v4) |  | `qwen4-35b-a3b` |
| `swift-qwen4-35b-a3b-gsq/Swift-Qwen4-35B-A3B-GSQ-RCO-IQ3_XXS-00001-of-00002.gguf` | 15.54 | HF `ukisai/Swift-Qwen4-35B-A3B-GSQ-RCO-GGUF` | f16bc2bd2fec… | `qwen4-35b-a3b` |
| `swift-qwen4-35b-a3b-gsq/Swift-Qwen4-35B-A3B-GSQ-RCO-IQ3_XXS-00002-of-00002.gguf` | 21.76 | HF `ISTA-DASLab/Qwen4-35B-A3B-GSQ-RCO-GGUF` | 537fac733dd3… | `qwen4-35b-a3b` |
| `unlimited-svg/Unlimited-SVG-Q8_0.gguf` | 3.13 | HF `Xylolabs/Unlimited-SVG-GGUF` | a47f8708d3c2… | `svg-unlimited` |
| `unlimited-svg/mmproj-Unlimited-SVG-BF16.gguf` | 0.87 | HF `Xylolabs/Unlimited-SVG-GGUF` | b2dbddb377e0… | `svg-unlimited` |

## Images

| File (under `/srv/modelli/immagini`) | GB | Origin | sha256 | Used by (llama-swap entries) |
| --- | ---: | --- | --- | --- |
| `anima-finetune/one-obsession-anima-v5-Q8_0.gguf` |  | local: converted or derived |  | `img-one-obsession-anima` |
| `anima-finetune/one-obsession-anima-v5.safetensors` |  | Civitai modelVersion 3443487 | fa070a789383… | `(source of a local conversion)` |
| `anima/anima-turbo-v1.2-Q8_0.gguf` | 2.37 | HF `Pentium95/Anima-Turbo-v1.2-GGUF` | 0d18e97b3462… | `img-anima-turbo` |
| `anima/anima-turbo-v1.2b-Q8_0.gguf` |  | local: converted or derived |  | `img-anima-turbo-12b` |
| `anima/anima-turbo-v1.2b.safetensors` | 4.18 | HF `circlestone-labs/Anima` | 15e47432107d… | `(source of a local conversion)` |
| `anima/qwen_3_06b_base.safetensors` | 1.19 | HF `circlestone-labs/Anima` | cd2a512003e2… | `img-anima-turbo`, `img-anima-turbo-12b`, `img-one-obsession-anima` |
| `anima/qwen_image_vae.safetensors` | 0.25 | HF `circlestone-labs/Anima` | a70580f0213e… | `img-anima-turbo`, `img-anima-turbo-12b`, `img-one-obsession-anima` |
| `detectors/face_yolov8n.pt` | 0.01 | HF `Bingsu/adetailer` | 70b640f8f60b… | `(source of a local conversion)` |
| `detectors/face_yolov8n.safetensors` |  | local: converted from Bingsu/adetailer face_yolov8n.pt |  | `img-ritocco` |
| `detectors/hand_yolov8n.pt` | 0.01 | HF `Bingsu/adetailer` | 3991202eb69e… | `(source of a local conversion)` |
| `detectors/hand_yolov8n.safetensors` |  | local: converted from Bingsu/adetailer hand_yolov8n.pt |  | `img-ritocco` |
| `ernie-image-turbo/Ministral-3-3B-Instruct-2512-Q8_0.gguf` | 3.65 | HF `unsloth/Ministral-3-3B-Instruct-2512-GGUF` | 920163471715… | `img-ernie-image-turbo` |
| `ernie-image-turbo/ernie-image-turbo-Q8_0.gguf` | 8.69 | HF `unsloth/ERNIE-Image-Turbo-GGUF` | c90af9c9a2cf… | `img-ernie-image-turbo` |
| `fibo2/fibo2_edit_turbo-Q8_0.gguf` | 9.35 | HF `vantagewithai/Fibo-2.0-Dev-and-Edit-Turbo-ComfyUI-GGUF` | 84ce1f2bbe59… | `img-fibo2` |
| `flux2-klein-4b/Qwen3-4B-Q8_0.gguf` | 4.28 | HF `unsloth/Qwen3-4B-GGUF` | eed555233267… | `img-flux2-klein-4b` |
| `flux2-klein-4b/flux-2-klein-4b-Q4_0.gguf` | 2.46 | HF `unsloth/FLUX.2-klein-4B-GGUF` | d7d4c306c1ad… | `img-flux2-klein-4b` |
| `flux2-klein-4b/flux2-vae.safetensors` | 0.34 | HF `Comfy-Org/Flux-2-Klein-4B` | 868fe7b343cc… | `img-ernie-image-turbo`, `img-fibo2`, `img-flux2-klein-4b`, `img-flux2-klein-9b`, `img-flux3-klein`, `img-ideogram-4.6` |
| `flux2-klein-9b/Qwen3-8B-Q8_0.gguf` | 8.71 | HF `unsloth/Qwen3-8B-GGUF` | 0cfbf745760f… | `img-flux2-klein-9b` |
| `flux2-klein-9b/flux-2-klein-9b-Q8_0.gguf` | 9.98 | HF `leejet/FLUX.2-klein-9B-GGUF` | 67ca777c7aa2… | `img-flux2-klein-9b` |
| `flux3-klein/flux-3-image-klein-Q8_0.gguf` | 6.09 | HF `unsloth/flux-3-image-klein-GGUF` | af562de40a97… | `img-flux3-klein` |
| `ideogram-4.6/ideogram_4.6-Q4_K_M.gguf` | 5.81 | HF `leejet/Ideogram-4.6-dev-GGUF` | 9eab2ae11245… | `img-ideogram-4.6` |
| `iris/iris-3b-turbo.safetensors` | 5.98 | HF `speridlabs/iris-3b` | 7148dbba3117… | `img-iris-3b-turbo` |
| `juggernaut-moss/juggernaut_moss_turbo_v1-Q8_0.gguf` | 5.71 | HF `Kandoo/Juggernaut-Moss-Turbo-Beta` | 7e01c141762c… | `img-juggernaut` |
| `kandinsky-imagesr-flash/Kandinsky-ImageSR-2.0-Flash-INT8-ConvRot.safetensors` | 2.08 | HF `kandinskylab/Kandinsky-ImageSR-2.0-Flash-INT8-ConvRot` | 8f40eb1821cf… | `img-seedvr2` |
| `krea2/krea2_turbo-Q4_0.gguf` | 7.49 | HF `vantagewithai/Krea-2-Turbo-GGUF` | f72f8aabe099… | `img-krea2` |
| `krea2/wan_2.1_vae.safetensors` | 0.25 | HF `Comfy-Org/Wan_2.1_ComfyUI_repackaged` | 2fc39d31359a… | `img-krea2` |
| `lora/anima_hiroshige.safetensors` |  | Civitai modelVersion 2969752 | 75e103e03ae2… | `img-anima-turbo-12b` (Ukiyo-e) |
| `lora/anima_pc98.safetensors` | 0.09 | HF `Melon-Bread/anima-pc98-gal-style-v0.2` | 5d37e2a32652… | `img-anima-turbo-12b` (Anime retrò PC-98) |
| `lora/anima_urasawa_manga.safetensors` |  | Civitai modelVersion 3445857 | b9b696306262… | `img-anima-turbo-12b` (Manga in bianco e nero) |
| `lora/dmd2_sdxl_4step_lora_fp16.safetensors` | 0.39 | HF `tianweiy/DMD2` | b3d9173815a4… | `img-nova-comic`, `img-one-obsession`, `img-one-obsession` (Anime anni 90), `img-raehoshi`, `img-sdxl-base`, `img-sdxl-base` (Arazzo medievale) +15 |
| `lora/f3_80s_fantasy_movie.safetensors` | 0.16 | Civitai modelVersion 3411299 | b3985ead999d… | `img-flux3-klein` (Film fantasy anni 80) |
| `lora/f3_artgainz_storybook.safetensors` | 0.16 | Civitai modelVersion 3455793 | ab91a06aa8ad… | `img-flux3-klein` (Libro illustrato) |
| `lora/f3_charcoal_sketch.safetensors` | 0.16 | Civitai modelVersion 3409279 | 32a0b09d6cdf… | `img-flux3-klein` (Carboncino) |
| `lora/f3_dark_ghibli.safetensors` | 0.16 | Civitai modelVersion 3424366 | bdb9b705c2c4… | `img-flux3-klein` (Ghibli cupo) |
| `lora/f3_opulent_darkness.safetensors` | 0.16 | Civitai modelVersion 3428651 | cf9da7c0e16c… | `img-flux3-klein` (Opulenza oscura) |
| `lora/f3_sketchator.safetensors` | 0.16 | Civitai modelVersion 3497278 | 92c207f60e16… | `img-flux3-klein` (Schizzo a china) |
| `lora/f3base_pastel.safetensors` | 0.32 | Civitai modelVersion 3409162 | f564cd4d3ff6… | `img-flux3-klein` (Pastello) |
| `lora/f3base_retro_film.safetensors` | 0.16 | Civitai modelVersion 3517358 | 0299cb75975c… | `img-flux3-klein` (Pellicola retrò) |
| `lora/flux3_klein_outpaint.safetensors` | 0.16 | HF `ausboss/FLUX-3-Image-Klein-Outpaint-LoRA` | 25385da7f6bf… | `img-flux3-klein` |
| `lora/ideogram_4_turbotime_v1.safetensors` | 0.85 | HF `ostris/ideogram_4_turbotime_lora` | e44a95e54b41… | `img-ideogram-4.6` |
| `lora/il_ep_tarot.safetensors` |  | Civitai modelVersion 1360079 | 5f835adc0e6d… | `img-wai-illustrious` (Carta dei tarocchi) |
| `lora/klein4b_anatomy_fixer.safetensors` |  | Civitai modelVersion 2617474 | e035a00e6679… | `img-flux2-klein-4b` (Ritratto in studio) |
| `lora/klein4b_anime_koni.safetensors` | 0.18 | HF `Sawata97/flux2_4b_koni_animestyle` | c5f8fef8610f… | `img-flux2-klein-4b` (Illustrazione anime) |
| `lora/klein4b_ars_art_nouveau.safetensors` |  | Civitai modelVersion 2760649 | 45fff703c79f… | `img-flux2-klein-4b` (Art Nouveau) |
| `lora/klein4b_ars_sumie.safetensors` |  | Civitai modelVersion 2727562 | 20f58cac2220… | `img-flux2-klein-4b` (Sumi-e) |
| `lora/klein4b_ars_watercolor.safetensors` |  | Civitai modelVersion 2761149 | 59689b5e28d9… | `img-flux2-klein-4b` (Acquerello) |
| `lora/klein4b_claymation.safetensors` |  | Civitai modelVersion 2689803 | dca2517820db… | `img-flux2-klein-4b` (Plastilina) |
| `lora/klein4b_pixel_art.safetensors` | 0.37 | HF `adirik/pixel-art-lora-flux.2-klein-4B` | eec52255dd06… | `img-flux2-klein-4b` (Pixel art da videogioco) |
| `lora/klein4b_realistic_skin_face.safetensors` |  | Civitai modelVersion 3108164 | 4510bb289527… | `img-flux2-klein-4b` (Ritratto in studio) |
| `lora/klein9b_ep_aivazovsky.safetensors` |  | Civitai modelVersion 2823548 | ed222f51c75e… | `img-flux2-klein-9b` (Aivazovsky) |
| `lora/klein9b_ep_art_deco_vf.safetensors` |  | Civitai modelVersion 3392126 | 4a24787b88c5… | `img-flux2-klein-9b` (Retrofuturo Art Déco) |
| `lora/klein9b_ep_ghibli.safetensors` |  | Civitai modelVersion 2932509 | d91b9ab57e2a… | `img-flux2-klein-9b` (Studio Ghibli) |
| `lora/klein9b_ep_moebius.safetensors` |  | Civitai modelVersion 3313752 | a35abf7af621… | `img-flux2-klein-9b` (Moebius fantascienza) |
| `lora/klein9b_ep_stained_glass.safetensors` |  | Civitai modelVersion 3402831 | d69c4dd21965… | `img-flux2-klein-9b` (Vetrata gotica) |
| `lora/klein9b_painterly_fantasy.safetensors` |  | Civitai modelVersion 2922113 | f723989d6af3… | `img-flux2-klein-9b` (Illustrazione fantasy) |
| `lora/klein9b_tintin_comic.safetensors` |  | Civitai modelVersion 2826724 | af3e9113a4b6… | `img-flux2-klein-9b` (Fumetto belga alla Tintin) |
| `lora/klein9bbase_ep_pop_art.safetensors` |  | Civitai modelVersion 2973981 | fab97c113185… | `img-flux2-klein-9b` (Pop Art) |
| `lora/krea2_turbo_2passi_comfyui.safetensors` | 0.44 | HF `lvladikov/Krea2-Turbo-Distill-2step-LoRA` | 96751c921337… | `img-krea2` |
| `lora/lcm_lora_sd15.safetensors` | 0.13 | HF `latent-consistency/lcm-lora-sdv1-5` | 8f90d840e075… | `img-sd15`, `img-sd15` (Frazetta), `img-sd15` (Pennellate impressioniste), `img-sd15` (Pittura accademica), `img-sd15` (Shishkin), `img-sd15` (Xiaorenshu) |
| `lora/lenovo_ultrareal_zit.safetensors` | 0.09 | HF `Danrisi/Lenovo_UltraReal_Z_Image` | b77465f098a6… | `img-z-image-turbo` (Foto realistica) |
| `lora/minimax_h3_pdmd_2nfe_comfyui.safetensors` | 1.96 | HF `akhaliq/minimax-h3-image-pdmd-2step` | 5feaeef13df3… | `img-minimax-h3-2passi` |
| `lora/moss_gouache.safetensors` | 0.07 | HF `axiomofmind/Moss-image-gouache-lora` | 136736fd02a9… | `img-moss-image` (Guazzo) |
| `lora/moss_pixelart16.safetensors` | 0.15 | HF `Angais/MOSS-Image-PixelArt-16x16` | 955900cd3774… | `img-moss-image` (Icona pixel art) |
| `lora/moss_sft_4step_rank_64_lora.safetensors` | 0.59 | HF `lvladikov/MOSS-SFT-Distill-4step-LoRA` | 34fc05f0add5… | `img-moss-image`, `img-moss-image` (Guazzo), `img-moss-image` (Icona pixel art) |
| `lora/sd15_ep_bouguereau.safetensors` |  | Civitai modelVersion 96372 | 979cc1e02fb5… | `img-sd15` (Pittura accademica) |
| `lora/sd15_ep_frazetta.safetensors` |  | Civitai modelVersion 114765 | e88a7317c89b… | `img-sd15` (Frazetta) |
| `lora/sd15_ep_oil_brush.safetensors` |  | Civitai modelVersion 94277 | bc79e88ff5ea… | `img-sd15` (Pennellate impressioniste) |
| `lora/sd15_ep_shishkin.safetensors` |  | Civitai modelVersion 127407 | 3b3e973e2f10… | `img-sd15` (Shishkin) |
| `lora/sd15_ep_xiaorenshu.safetensors` |  | Civitai modelVersion 25661 | 50d66bdc578e… | `img-sd15` (Xiaorenshu) |
| `lora/sdxl_ep_classipeint.safetensors` |  | Civitai modelVersion 356771 | 74b377ee2785… | `img-sdxl-base` (Olio classico) |
| `lora/sdxl_ep_derain.safetensors` |  | Civitai modelVersion 153693 | aaa65d4c588e… | `img-sdxl-base` (Fauvismo) |
| `lora/sdxl_ep_diego_rivera.safetensors` |  | Civitai modelVersion 535785 | 496c62dcc661… | `img-sdxl-base` (Muralismo messicano) |
| `lora/sdxl_ep_giger.safetensors` |  | Civitai modelVersion 133736 | ef3fab768f22… | `img-sdxl-base` (Giger) |
| `lora/sdxl_ep_guofeng.safetensors` |  | Civitai modelVersion 130709 | 5bc9ce5e0767… | `img-sdxl-base` (Guofeng) |
| `lora/sdxl_ep_lempicka.safetensors` |  | Civitai modelVersion 154259 | f6feedc18212… | `img-sdxl-base` (Tamara de Lempicka) |
| `lora/sdxl_ep_malevich.safetensors` |  | Civitai modelVersion 209316 | 267e745e607d… | `img-sdxl-base` (Suprematismo) |
| `lora/sdxl_ep_moebius.safetensors` |  | Civitai modelVersion 154071 | 905f783d8ae5… | `img-sdxl-base` (Moebius) |
| `lora/sdxl_ep_munch.safetensors` |  | Civitai modelVersion 204378 | 45e7e6952d31… | `img-sdxl-base` (Munch) |
| `lora/sdxl_ep_op_art.safetensors` |  | Civitai modelVersion 154128 | 58046c0e7c26… | `img-sdxl-base` (Arte ottica) |
| `lora/sdxl_ep_picasso.safetensors` |  | Civitai modelVersion 182554 | 1bd36f18f8c2… | `img-sdxl-base` (Picasso) |
| `lora/sdxl_ep_tapestry.safetensors` |  | Civitai modelVersion 413269 | d4d81e616b1b… | `img-sdxl-base` (Arazzo medievale) |
| `lora/sdxl_ep_van_eyck.safetensors` |  | Civitai modelVersion 153789 | ef3335b5f40d… | `img-sdxl-base` (Pittura fiamminga) |
| `lora/sdxl_ep_van_gogh.safetensors` |  | Civitai modelVersion 177248 | d93cee0b0e6c… | `img-sdxl-base` (Van Gogh) |
| `lora/sdxl_ep_vermeer.safetensors` |  | Civitai modelVersion 210686 | 68895f38ca80… | `img-realvisxl-v5-lightning` (Vermeer) |
| `lora/zit_ep_art_deco_ce.safetensors` |  | Civitai modelVersion 2488279 | 6276e72a5319… | `img-z-image-turbo` (Manifesto Art Déco) |
| `lora/zit_ep_klimt.safetensors` |  | Civitai modelVersion 2518166 | ca01fd247555… | `img-z-image-turbo` (Klimt) |
| `lora/zit_ep_schiele.safetensors` |  | Civitai modelVersion 2540951 | 7ae460e9c7f4… | `img-z-image-turbo` (Schiele) |
| `lora/zit_retro_vintage_comics.safetensors` |  | Civitai modelVersion 2550274 | 10556fae3427… | `img-z-image-turbo` (Fumetto americano vintage) |
| `lustify-endgame-dmd2/lustifySDXLNSFW_endgameDMD2.safetensors` | 6.94 | HF `vvv111/lustifySDXLNSFW_endgameDMD2` | d65072108837… | `img-lustify-endgame` |
| `mage-flow-turbo/Qwen3VL-4B-Instruct-Q8_0.gguf` | 4.28 | HF `Qwen/Qwen3-VL-4B-Instruct-GGUF` | 054721f478bc… | `img-fibo2`, `img-flux3-klein`, `img-iris-3b-turbo`, `img-krea2`, `img-mage-flow-edit`, `img-mage-flow-turbo`, `qwen3-vl-4b` |
| `mage-flow-turbo/mage_flow_edit_turbo-Q8_0.gguf` |  | local: converted or derived |  | `img-mage-flow-edit` |
| `mage-flow-turbo/mage_flow_edit_turbo_bf16.safetensors` | 8.23 | HF `Comfy-Org/Mage-Flow` | 29c3726ecd64… | `(source of a local conversion)` |
| `mage-flow-turbo/mage_flow_turbo-Q8_0.gguf` |  | local: converted or derived |  | `img-mage-flow-turbo` |
| `mage-flow-turbo/mage_flow_turbo_bf16.safetensors` | 8.23 | HF `Comfy-Org/Mage-Flow` | 6df47df3d7ef… | `(source of a local conversion)` |
| `mage-flow-turbo/mage_flow_vae_bf16.safetensors` | 0.35 | HF `Comfy-Org/Mage-Flow` | 34e076dc1e8a… | `img-mage-flow-edit`, `img-mage-flow-turbo` |
| `mage-flow-turbo/mmproj-Qwen3VL-4B-Instruct-F16.gguf` | 0.84 | HF `Qwen/Qwen3-VL-4B-Instruct-GGUF` | 256f3a43bd42… | `img-fibo2`, `img-mage-flow-edit`, `qwen3-vl-4b` |
| `ming-image/Ming-Image-0.2-Design-Q8_0.gguf` | 7.22 | HF `realrebelai/Ming-Image-Design-0.2_GGUFs` | 5c892e08dacd… | `img-ming-image` |
| `ming-image/Ming-Image-0.2-Ling-Mini-2.0-Q3_K_M.gguf` | 9.69 | HF `Abiray/Ming-Image-0.2-Design-GGUF` | 021e02f2b967… | `img-ming-image` |
| `ming-image/ming_image_vae_bf16.safetensors` | 0.25 | HF `Comfy-Org/Ming-Image` | 7f5bed402dc8… | `img-ming-image` |
| `ming-image/tokenizer.json` | 0.01 | HF `inclusionAI/Ming-Image-0.1-Design` | e7ff01708d50… | `img-ming-image` |
| `minimax-h3-image/minimax_h3_image_pruned-UD-Q4_K_XL.gguf` | 13.61 | HF `unsloth/MiniMax-H3-Image-GGUF` | 90616d8cef7d… | `img-minimax-h3-2passi`, `img-minimax-h3-image` |
| `minimax-h3-image/minimax_h3_image_vae_fp16.safetensors` | 1.17 | HF `Comfy-Org/MiniMax-H3-Image` | d80e9c2e5cfc… | `img-minimax-h3-2passi`, `img-minimax-h3-image` |
| `moss-image/MOSS-Image-SFT-Q8_0.gguf` | 5.48 | HF `unsloth/MOSS-Image-SFT-GGUF` | f18beeb8c610… | `img-moss-image` |
| `moss-image/Qwen3.5-9B-Q4_K_M.gguf` | 5.68 | HF `unsloth/Qwen3.5-9B-GGUF` | 03b74727a860… | `img-juggernaut`, `img-moss-image` |
| `moss-image/flux2-vae-small.safetensors` | 0.25 | HF `unsloth/MOSS-Image-SFT-FP8` | c3bdf94dc67e… | `img-juggernaut`, `img-moss-image` |
| `moss-image/tokenizer.json` | 0.02 | HF `unsloth/MOSS-Image-SFT-FP8` | 06b9509352d2… | `img-juggernaut`, `img-moss-image` |
| `qwen-image-2.1-turbo/Qwen3VL-8B-Instruct-Q8_0.gguf` | 8.71 | HF `Qwen/Qwen3-VL-8B-Instruct-GGUF` | 0d264b394118… | `img-ideogram-4.6`, `img-qwen-image-2.1-texfix`, `img-qwen-image-2.1-turbo` |
| `qwen-image-2.1-turbo/qwen_image_2.1_turbo-Q8_0.gguf` |  | local: converted or derived |  | `img-qwen-image-2.1-texfix`, `img-qwen-image-2.1-turbo` |
| `qwen-image-2.1-turbo/qwen_image_2.1_turbo_bf16.safetensors` | 14.23 | HF `Comfy-Org/Qwen-Image-2.1` | 8b74237a7f50… | `(source of a local conversion)` |
| `qwen-image-2.1-turbo/qwen_image_2.1_vae_bf16.safetensors` | 0.68 | HF `Comfy-Org/Qwen-Image-2.1` | bb21f7473051… | `img-qwen-image-2.1-turbo` |
| `qwen-image-2.1-turbo/texture_fix_vae_for_qwen_image_2.1_bf16.safetensors` | 0.68 | HF `madebyollin/texture-fix-vae-for-qwen-image-2.1` | 36f56608b020… | `img-qwen-image-2.1-texfix` |
| `raehoshi-illust-xl/raehoshi-illust-xl-12.safetensors` | 6.94 | HF `Raelina/Raehoshi-illust-XL-12` | 7b87f6df05f8… | `img-raehoshi` |
| `realarchvis-xl/RealArchvisXL_v3_Lightning.safetensors` |  | Civitai modelVersion 1450596 | c0c402bb3af0… | `img-realarchvis` |
| `realvisxl-v5-lightning/RealVisXL_V5.0_Lightning_fp16.safetensors` | 6.94 | HF `SG161222/RealVisXL_V5.0_Lightning` | fabcadd9330d… | `img-realvisxl-v5-lightning` |
| `realvisxl-v5-lightning/realvisxl-vae.safetensors` | 0.33 | HF `SG161222/RealVisXL_V5.0_Lightning` | 78f6189c8492… | `img-realvisxl-v5-lightning` |
| `sd15/v1-5-pruned-emaonly.safetensors` | 4.27 | HF `stable-diffusion-v1-5/stable-diffusion-v1-5` | 6ce0161689b3… | `img-sd15` |
| `sdxl/base-1.0/sd_xl_base_1.0_0.9vae.safetensors` | 6.94 | HF `stabilityai/stable-diffusion-xl-base-1.0` | e6bb9ea85bbf… | `img-sdxl-base` |
| `sdxl/dreamshaper-xl-lightning/DreamShaperXL_Lightning-SFW.safetensors` | 6.94 | HF `Lykon/dreamshaper-xl-lightning` | 832e7bb2302c… | `img-dreamshaper-xl` |
| `sdxl/nova-comic-v2/NovaComicILV2.safetensors` | 7.14 | Civitai modelVersion 2431039 | 312ffbe08194… | `img-nova-comic` |
| `sdxl/oneObsession_v22.safetensors` | 6.94 | Civitai modelVersion 3016651 | 42cba375d474… | `img-one-obsession` |
| `seedvr2/seedvr2_3b_int8_convrot.safetensors` | 3.46 | HF `Comfy-Org/SeedVR2` | c3dec8bcc591… | `img-seedvr2` |
| `seedvr2/seedvr2_ema_vae_fp16.safetensors` | 0.50 | HF `Comfy-Org/SeedVR2` | 20678548f420… | `img-seedvr2` |
| `sfondo/BiRefNet_lite.onnx` | 0.22 | HF `onnx-community/BiRefNet_lite-ONNX` | 5600024376f5… | `img-sfondo` |
| `upscaler/4xNomos2_hq_mosr.pth` | 0.02 | HF `Phips/4xNomos2_hq_mosr` | c60dbfc7e6f7… | `img-upscale` |
| `upscaler/RealESRGAN_x4plus.pth` | 0.07 | [download](https://github.com/xinntao/Real-ESRGAN/releases/download/v0.1.0/RealESRGAN_x4plus.pth) | 4fa0d38905f7… | `img-upscale` |
| `wai-illustrious/waiIllustriousSDXL_v170.safetensors` |  | Civitai modelVersion 2883731 | f116b0c78ff4… | `img-wai-illustrious` |
| `z-image-beyond-reality/beyond_reality_z_image_3.0_bf16.safetensors` | 12.31 | Civitai modelVersion 2648189 | 9474b16ff3af… | `img-beyond-reality` |
| `z-image-turbo-nsfw/z_image_nsfw_v2-Q8_0.gguf` | 7.22 | HF `lesliemore/z-image-turbo-nsfw-v2-GGUF` | e5924b423618… | `img-z-image-turbo-nsfw` |
| `z-image-turbo/Qwen3-4B-Instruct-2507-Q8_0.gguf` | 4.28 | HF `unsloth/Qwen3-4B-Instruct-2507-GGUF` | 391c1e410fd9… | `img-beyond-reality`, `img-z-image-turbo`, `img-z-image-turbo-nsfw` |
| `z-image-turbo/ae.safetensors` | 0.34 | HF `Comfy-Org/Z-Image-Turbo` | afc8e28272cd… | `img-beyond-reality`, `img-seedvr2`, `img-z-image-turbo`, `img-z-image-turbo-nsfw` |
| `z-image-turbo/z_image_turbo-Q8_0.gguf` | 6.58 | HF `leejet/Z-Image-Turbo-GGUF` | df1c5baa86d1… | `img-z-image-turbo` |

## Images: shared encoders

| File (under `/srv/modelli/video`) | GB | Origin | sha256 | Used by (llama-swap entries) |
| --- | ---: | --- | --- | --- |
| `h3/p-h3-image_text_encoder_bf16.safetensors` | 9.14 | HF `PrunaAI/P-Image-OSS-Comfy` | ae0c83cb3520… | `img-minimax-h3-2passi`, `img-minimax-h3-image` |

## Music and sound

| File (under `/srv/modelli/musica`) | GB | Origin | sha256 | Used by (llama-swap entries) |
| --- | ---: | --- | --- | --- |
| `ace-music-v1-flash/ace-music-v1-flash-q8_0.gguf` | 6.77 | HF `audio-cpp/ACE-Music-V1-Flash-GGUF` | ba4214d5165a… | `audio-ace-music` |
| `acestep/Qwen3-Embedding-0.6B-Q8_0.gguf` | 0.78 | HF `Serveurperso/ACE-Step-1.5-GGUF` | 972f23255e46… | `(ace-server)` |
| `acestep/acestep-5Hz-lm-1.7B-Q8_0.gguf` | 1.98 | HF `Serveurperso/ACE-Step-1.5-GGUF` | 726f99a82f05… | `(ace-server)` |
| `acestep/acestep-5Hz-lm-4B-Q6_K.gguf` | 3.44 | HF `Serveurperso/ACE-Step-1.5-GGUF` | d39b8b5070fa… | `(ace-server)` |
| `acestep/acestep-v15-base-Q4_K_M.gguf` | 1.45 | HF `Serveurperso/ACE-Step-1.5-GGUF` | 942ec6a7bc11… | `(ace-server)` |
| `acestep/acestep-v15-sft-Q4_K_M.gguf` | 1.45 | HF `Serveurperso/ACE-Step-1.5-GGUF` | 2531bb61b9e5… | `(ace-server)` |
| `acestep/acestep-v15-sftturbo50-Q8_0.gguf` | 2.55 | HF `Serveurperso/ACE-Step-1.5-GGUF` | 3fab14cf0d8e… | `(ace-server)` |
| `acestep/acestep-v15-turbo-Q4_K_M.gguf` | 1.45 | HF `Serveurperso/ACE-Step-1.5-GGUF` | 55b4d8514850… | `(ace-server)` |
| `acestep/acestep-v15-xl-base-Q4_K_M.gguf` | 2.99 | HF `Serveurperso/ACE-Step-1.5-GGUF` | 13b08ac84e0c… | `(ace-server)` |
| `acestep/acestep-v15-xl-sft-Q4_K_M.gguf` | 2.99 | HF `Serveurperso/ACE-Step-1.5-GGUF` | fa144d3ea8a8… | `(ace-server)` |
| `acestep/acestep-v15-xl-sftturbo50-Q4_K_M.gguf` | 2.99 | HF `Serveurperso/ACE-Step-1.5-GGUF` | 7f7619d78037… | `(ace-server)` |
| `acestep/acestep-v15-xl-turbo-Q4_K_M.gguf` | 2.99 | HF `Serveurperso/ACE-Step-1.5-GGUF` | 475e60e8644b… | `(ace-server)` |
| `acestep/vae-BF16.gguf` | 0.34 | HF `Serveurperso/ACE-Step-1.5-GGUF` | 0599862ac5d1… | `(ace-server)` |
| `adapters/` (genre LoRA) | 10.94 | 85 HF repositories (see models.tsv) | 247 files | `(ace-server)`, `(source of a local conversion)` |
| `adapters/blues-2b-base.safetensors` | 0.17 | local: converted from civitai:modelVersion 2999441 (DoRA) | 790991a8a0fe… | `(ace-server)` |
| `adapters/eurobeat-xl.safetensors` | 1.28 | Civitai modelVersion 3034855 | e373f059bac5… | `(ace-server)` |
| `adapters/reggae-2b-base.safetensors` | 0.17 | local: converted from civitai:modelVersion 3024671 (DoRA) | e73181c9c377… | `(ace-server)` |
| `magenta-rt3/magenta-rt3-base-q8_0.gguf` | 3.59 | HF `audio-cpp/Magenta-RealTime-3-GGUF` | a2446c79d8da… | `audio-magenta-rt3` |
| `midashenglm-gen/midashenglm-gen-q8_0.gguf` | 3.38 | HF `audio-cpp/audio.cpp-gguf` | 1b0ec63a3e1c… | `audio-midasheng` |
| `moss-soundeffect-v2/moss-soundeffect-v2-q8_0.gguf` | 4.00 | HF `audio-cpp/audio.cpp-gguf` | 99feab80176e… | `audio-moss-sfx` |
| `sa3/stable-audio-3-medium-conditioner-v1.0-F32.gguf` | <0.01 | HF `thepatch/stable-audio-3-medium-GGUF` | 8482cc42559f… | `audio-sa3-medium`, `audio-sa3-music`, `audio-sa3-sfx` |
| `sa3/stable-audio-3-medium-dit-1.5B-v1.0-Q4_K_M.gguf` | 1.01 | HF `thepatch/stable-audio-3-medium-GGUF` | eb91cce41996… | `audio-sa3-medium`, `audio-sa3-music`, `audio-sa3-sfx` |
| `sa3/stable-audio-3-medium-same-l-v1.0-Q4_K_M.gguf` | 0.60 | HF `thepatch/stable-audio-3-medium-GGUF` | b2a39c6113ae… | `audio-sa3-medium`, `audio-sa3-music`, `audio-sa3-sfx` |
| `sa3/stable-audio-3-small-music-conditioner-v1.0-F32.gguf` | <0.01 | HF `thepatch/stable-audio-3-small-music-GGUF` | b9c24f2617a9… | `audio-sa3-medium`, `audio-sa3-music`, `audio-sa3-sfx` |
| `sa3/stable-audio-3-small-music-dit-0.5B-v1.0-Q4_K_M.gguf` | 0.33 | HF `thepatch/stable-audio-3-small-music-GGUF` | 0efe300deccc… | `audio-sa3-medium`, `audio-sa3-music`, `audio-sa3-sfx` |
| `sa3/stable-audio-3-small-music-same-s-v1.0-Q4_K_M.gguf` | 0.08 | HF `thepatch/stable-audio-3-small-music-GGUF` | 9f4a9da93c0c… | `audio-sa3-medium`, `audio-sa3-music`, `audio-sa3-sfx` |
| `sa3/stable-audio-3-small-sfx-conditioner-v1.0-F32.gguf` | <0.01 | HF `thepatch/stable-audio-3-small-sfx-GGUF` | c4f253c47d8f… | `audio-sa3-medium`, `audio-sa3-music`, `audio-sa3-sfx` |
| `sa3/stable-audio-3-small-sfx-dit-0.5B-v1.0-Q4_K_M.gguf` | 0.32 | HF `thepatch/stable-audio-3-small-sfx-GGUF` | 09eaa89a98d2… | `audio-sa3-medium`, `audio-sa3-music`, `audio-sa3-sfx` |
| `sa3/stable-audio-3-small-sfx-same-s-v1.0-Q4_K_M.gguf` | 0.08 | HF `thepatch/stable-audio-3-small-sfx-GGUF` | b1f75f772657… | `audio-sa3-medium`, `audio-sa3-music`, `audio-sa3-sfx` |
| `sa3/t5gemma-b-b-ul2-encoder-0.3B-v1.0-F16.gguf` | 0.56 | HF `thepatch/t5gemma-b-b-ul2-GGUF` | 26d7da5bdbe7… | `audio-sa3-medium`, `audio-sa3-music`, `audio-sa3-sfx` |
| `sa3/t5gemma-b-b-ul2-v1.0-vocab.gguf` | 0.01 | HF `thepatch/t5gemma-b-b-ul2-GGUF` | d58ef7556878… | `audio-sa3-medium`, `audio-sa3-music`, `audio-sa3-sfx` |

## Voice (TTS)

| File (under `/srv/modelli/voce`) | GB | Origin | sha256 | Used by (llama-swap entries) |
| --- | ---: | --- | --- | --- |
| `KittenTTS-GGUF/kitten-tts-2-mini-f32.gguf` | 0.39 | HF `audio-cpp/audio.cpp-gguf` | 25d3209988f1… | `(voice service)` |
| `Kokoro-82M-GGUF/kokoro-82m-q8_0.gguf` | 0.19 | HF `audio-cpp/audio.cpp-gguf` | 9a4ca6176460… | `(voice service)` |
| `canora-italian/` | 0.33 | HF `empiriolabsai/canora-italian` | 4 files | `(voice service)` |
| `piper/` | 0.15 | HF `rhasspy/piper-voices` | 6 files | `(voice service)` |

## Dictation (STT)

| File (under `/srv/modelli/trascrizione`) | GB | Origin | sha256 | Used by (llama-swap entries) |
| --- | ---: | --- | --- | --- |
| `Cohere-Transcribe-2-GGUF/cohere-transcribe-2.0-nano-q8_0.gguf` | 0.54 | audio.cpp tools/model_manager_v2.py, package cohere_transcribe_2_nano_q8_0 | c2df7d2113cb… | `(dictation service)` |
| `Fluid-Speech-Pro-Clean-GGUF/fluid-speech-pro-clean-q8_0.gguf` | 0.92 | audio.cpp tools/model_manager_v2.py, package fluid_speech_pro_clean_q8_0 | 0c9a3b641651… | `(dictation service)` |
| `Fluid-Speech-Pro-GGUF/fluid-speech-pro-q8_0.gguf` | 0.92 | audio.cpp tools/model_manager_v2.py, package fluid_speech_pro_q8_0 | 2e60fe75f946… | `(dictation service)` |
