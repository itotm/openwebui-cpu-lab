# server1 — models

Every model file used by the configuration. The full list with complete sha256 values is in
[models.tsv](models.tsv). Paths are relative to the models folder (`/srv/modelli`), as referenced in
[config/llama-swap/config.yaml](config/llama-swap/config.yaml).

- **Origin**: `HF owner/repo` = downloaded from Hugging Face and checked against the sha256 published there (LFS oid);
  `Civitai modelVersion N` = downloaded from Civitai with the API, checked against the published sha256;
  `local: converted or derived` = produced on this server (see below); `auto:` = fetched by the program that uses
  it the first time it runs; `?` = origin still to be added to this table.
- **Used by**: the llama-swap entries whose command line references the file (or its folder), or the services
  outside llama-swap: `(ace-server)` for songs, `(voice service)` for text-to-speech.
- LoRA, adapter and voice-embedding folders are shown as one row per folder.

## Converted, quantized or modified locally

These files are not downloaded as they are: they are produced from a downloaded file with the command shown.

| Result | Made from | How |
| --- | --- | --- |
| `immagini/*/*-Q4_0.gguf` (FLUX.2 klein 9B, Z-Image Turbo and NSFW, ERNIE-Image Turbo, RealVisXL) | the published safetensors or Q8 GGUF | `sd-cli -M convert --type q4_0` (Q4_0 is used with the Unsloth sd-server build); for SDXL checkpoints this also quantizes part of the VAE, see [the tests](tests/README.md#image-engines-and-quantization) |
| `immagini/realvisxl-v5-lightning/realvisxl-vae.safetensors` | the published RealVisXL V5 Lightning checkpoint | the `first_stage_model.*` tensors saved alone, with that prefix removed |
| LUSTIFY, WAI-Illustrious, One Obsession, Nova Comic, RealArchvis (SDXL), BEYOND REALITY | the published safetensors | no file: quantized at load time with `--type q4_0` / `--type q8_0` in the llama-swap entry |
| `llm/janas/qwen3.6-35b-a3b-abliterated-q4k.jns` | `Huihui-Qwen3.6-35B-A3B-abliterated-ggml-model-Q4_K.gguf` of `huihui-ai/Huihui-Qwen3.6-35B-A3B-abliterated-MTP-GGUF` (sha256 `63b75afb4b68fc61059c78115b580037074de88146e0762f4a496081e410cf81`) | [router_f32.py](scripts/router_f32.py) on a copy, then `gguf2jns copy.gguf flat.jns`, `jns_planes flat.jns result.jns` and `jns_check result.jns --verify` of Janas |
| `llm/qwen4-swift-gsq/swift-qwen4-35b-a3b-gsq-iq3xxs.jns` (+ `-mtp.jns`) | `Swift-Qwen4-35B-A3B-GSQ-RCO-IQ3_XXS-0000{1,2}-of-00002.gguf` of `ukisai/Swift-Qwen4-35B-A3B-GSQ-RCO-GGUF` (the second part is the Q8_0 n-gram table) | `gguf2jns`, `jns_planes` and `jns_check --verify` of Janas; the n-gram table ends up inside the `.jns`, the MTP block in the `-mtp.jns` next to it |
| `immagini/lora/minimax_h3_pdmd_2nfe_comfyui.safetensors` | the published MiniMax-H3 2-step LoRA | safetensors metadata corrected: sd-server aborts on the published header |
| `musica/adapters/cursore-*.safetensors` | ACE-Step XL concept sliders | renamed and placed at the top level of `adapters/`: ace-server scans only the top level |

<!-- generated; files: 454, total 611 GB, unknown origin: 27 -->

## Chat and language models

| File (under `/srv/modelli/llm`) | GB | Origin | sha256 | Used by (llama-swap entries) |
| --- | ---: | --- | --- | --- |
| `embeddinggemma-2/embeddinggemma-2-Q8_0.gguf` | 0.31 | HF `unsloth/embeddinggemma-2-GGUF` | 6f1bd4ac6c5d… | `embeddinggemma-2` |
| `gemma-4-26b-a4b-qat/gemma-4-26B-A4B-it-qat-UD-Q4_K_XL.gguf` | 14.25 | HF `unsloth/gemma-4-26B-A4B-it-qat-GGUF` | a7c5bc715f5f… | `gemma-4-26b-a4b` |
| `gemma-4-26b-a4b-qat/mmproj-F16.gguf` | 1.19 | HF `unsloth/gemma-4-26B-A4B-it-qat-GGUF` | d00f211a7d4f… | `gemma-4-26b-a4b` |
| `gemma-4-26b-a4b-qat/mtp-gemma-4-26B-A4B-it-Q4_0.gguf` | 0.25 | HF `unsloth/gemma-4-26B-A4B-it-qat-GGUF` | 7272d97595f0… | `gemma-4-26b-a4b`, `medgemma-2-26b-a4b` |
| `gemma-4-e2b/gemma-4-E2B-it-UD-Q4_K_XL.gguf` | 3.18 | HF `unsloth/gemma-4-E2B-it-GGUF` | b52f438017ef… | `gemma-4-e2b` |
| `hy-mt3/Hy-MT3-30B-A3B-Q4_K_M.gguf` | 19.50 | HF `tencent/Hy-MT3-30B-A3B-GGUF` | 6e301af0e6d3… | `hy-mt3-30b` |
| `inkling-2-mini/Inkling-2-Mini-UD-Q4_K_XL.gguf` | 17.63 | HF `unsloth/Inkling-2-Mini-GGUF` | e64276656f07… | `inkling-2-mini` |
| `inkling-2-mini/mmproj-F16.gguf` | 0.64 | HF `unsloth/Inkling-2-Mini-GGUF` | 3bff75ffeb2d… | `inkling-2-mini` |
| `janas/qwen3.6-35b-a3b-abliterated-q4k.jns` | 21.71 | local: converted from huihui-ai/Huihui-Qwen3.6-35B-A3B-abliterated-MTP-GGUF |  | `qwen3.6-35b-a3b-abliterated` |
| `janas/qwen3.6-35b-a3b-q4km.jns` | 22.29 | HF `prabanta-dev/Qwen3.6-35B-A3B-JNS` |  | `janas-qwen3.6-35b-a3b` |
| `medgemma-2-26b-a4b/medgemma-2-26B-A4B-it-UD-Q4_K_XL.gguf` | 17.01 | HF `unsloth/medgemma-2-26B-A4B-it-GGUF` | 9744ed7f62c5… | `medgemma-2-26b-a4b` |
| `medgemma-2-26b-a4b/mmproj-F16.gguf` | 1.19 | HF `unsloth/medgemma-2-26B-A4B-it-GGUF` | abd56fabc56a… | `medgemma-2-26b-a4b` |
| `qwen3-vl-30b-a3b-thinking/Qwen3-VL-30B-A3B-Thinking-UD-Q4_K_XL.gguf` | 17.72 | HF `unsloth/Qwen3-VL-30B-A3B-Thinking-GGUF` | c2e4ae9c8589… | `qwen3-vl-30b-a3b-thinking` |
| `qwen3-vl-30b-a3b-thinking/mmproj-F16.gguf` | 1.08 | HF `unsloth/Qwen3-VL-30B-A3B-Thinking-GGUF` | 7c5d39a9dc46… | `qwen3-vl-30b-a3b-thinking` |
| `qwen3.6-35b-a3b-mtp/Qwen3.6-35B-A3B-UD-Q4_K_XL.gguf` | 22.85 | HF `unsloth/Qwen3.6-35B-A3B-MTP-GGUF` | 55983c5a75a1… | `qwen3.6-35b-a3b-documenti` |
| `qwen3.6-35b-a3b-mtp/mmproj-F16.gguf` | 0.90 | HF `unsloth/Qwen3.6-35B-A3B-MTP-GGUF` | 71f3cbc1f7cc… | `qwen3.6-35b-a3b-documenti` |
| `qwen4-langfix/langfix_v4.pt` | 0.03 | GitHub yi-sudo/qwen4-langfix | 5c9126410c41… | `qwen4-35b-a3b` |
| `qwen4-swift-gsq/swift-qwen4-35b-a3b-gsq-iq3xxs.jns` | 36.79 | local: converted from ukisai/Swift-Qwen4-35B-A3B-GSQ-RCO-GGUF |  | `qwen4-35b-a3b` |
| `unlimited-svg/xylolabs/Unlimited-SVG-Q8_0.gguf` | 3.13 | HF `Xylolabs/Unlimited-SVG-GGUF` | a47f8708d3c2… | `svg-unlimited` |
| `unlimited-svg/xylolabs/mmproj-Unlimited-SVG-BF16.gguf` | 0.87 | HF `Xylolabs/Unlimited-SVG-GGUF` | b2dbddb377e0… | `svg-unlimited` |

## Images

| File (under `/srv/modelli/immagini`) | GB | Origin | sha256 | Used by (llama-swap entries) |
| --- | ---: | --- | --- | --- |
| `anima/anima-turbo-v1.2-Q8_0.gguf` | 2.24 | ? |  | `img-anima-turbo` |
| `anima/anima-turbo-v1.2b-Q8_0.gguf` | 2.24 | ? |  | `img-anima-turbo-12b` |
| `anima/qwen_3_06b_base.safetensors` | 1.19 | HF `circlestone-labs/Anima` |  | `img-anima-turbo`, `img-anima-turbo-12b` |
| `anima/qwen_image_vae.safetensors` | 0.25 | HF `circlestone-labs/Anima` |  | `img-anima-turbo`, `img-anima-turbo-12b` |
| `ernie-image-turbo/Ministral-3-3B-Instruct-2512-Q8_0.gguf` | 3.65 | HF `unsloth/Ministral-3-3B-Instruct-2512-GGUF` |  | `img-ernie-image-turbo` |
| `ernie-image-turbo/ernie-image-turbo-Q4_0.gguf` | 4.76 | local: converted or derived | b348c3727bc9… | `img-ernie-image-turbo` |
| `flux2-klein-4b/Qwen3-4B-Q8_0.gguf` | 4.28 | hf-owner:unsloth | eed555233267… | `img-flux2-klein-4b`, `img-flux2-klein-4b-tae` |
| `flux2-klein-4b/flux-2-klein-4b-Q4_0.gguf` | 2.46 | HF `unsloth/FLUX.2-klein-4B-GGUF` |  | `img-flux2-klein-4b`, `img-flux2-klein-4b-tae` |
| `flux2-klein-4b/flux2-vae.safetensors` | 0.34 | hf-owner:Comfy-Org | 868fe7b343cc… | `img-ernie-image-turbo`, `img-flux2-klein-4b`, `img-flux2-klein-9b`, `img-flux3-klein`, `img-ideogram-4.6`, `img-moss-image` |
| `flux2-klein-9b/Qwen3-8B-Q8_0.gguf` | 8.71 | HF `unsloth/Qwen3-8B-GGUF` | 0cfbf745760f… | `img-flux2-klein-9b`, `img-flux2-klein-9b-tae` |
| `flux2-klein-9b/flux-2-klein-9b-Q4_0.gguf` | 5.62 | local: converted or derived | a7e77afa9687… | `img-flux2-klein-9b`, `img-flux2-klein-9b-tae` |
| `flux3-klein/flux3-image-klein-Q8_0.gguf` | 6.15 | HF `leejet/flux-3-image-klein-GGUF` | 8b71ffd749bc… | `img-flux3-klein` |
| `ideogram-4.6/ideogram_4.6-Q4_K_M.gguf` | 5.81 | HF `leejet/Ideogram-4.6-dev-GGUF` | 9eab2ae11245… | `img-ideogram-4.6` |
| `iris/iris-3b-turbo-Q8_0.gguf` | 3.94 | ? |  | `img-iris-3b-turbo` |
| `lora/anima-greg-rutkowski-style.safetensors` | 0.14 | HF `circlestone-labs/Anima-Official-LoRAs` | 3251ae0bf277… | `img-anima-turbo-12b`, `img-beyond-reality`, `img-dreamshaper-xl`, `img-flux2-klein-4b`, `img-flux2-klein-9b`, `img-flux3-klein` +11 |
| `lora/anima_hiroshige.safetensors` | 0.14 | Civitai modelVersion 2969752 | 75e103e03ae2… | `img-anima-turbo-12b`, `img-beyond-reality`, `img-dreamshaper-xl`, `img-flux2-klein-4b`, `img-flux2-klein-9b`, `img-flux3-klein` +11 |
| `lora/anima_painterly_v2.safetensors` | 0.15 | Civitai modelVersion 2955844 | 4cf69120fe0a… | `img-anima-turbo-12b`, `img-beyond-reality`, `img-dreamshaper-xl`, `img-flux2-klein-4b`, `img-flux2-klein-9b`, `img-flux3-klein` +11 |
| `lora/anima_pc98.safetensors` | 0.09 | HF `Melon-Bread/anima-pc98-gal-style-v0.2` | 5d37e2a32652… | `img-anima-turbo-12b`, `img-beyond-reality`, `img-dreamshaper-xl`, `img-flux2-klein-4b`, `img-flux2-klein-9b`, `img-flux3-klein` +11 |
| `lora/anima_silbrio_risograph.safetensors` | 0.09 | Civitai modelVersion 3460733 | c3b5fb82c85b… | `img-anima-turbo-12b`, `img-beyond-reality`, `img-dreamshaper-xl`, `img-flux2-klein-4b`, `img-flux2-klein-9b`, `img-flux3-klein` +11 |
| `lora/anima_urasawa_manga.safetensors` | 0.14 | Civitai modelVersion 3445857 | b9b696306262… | `img-anima-turbo-12b`, `img-beyond-reality`, `img-dreamshaper-xl`, `img-flux2-klein-4b`, `img-flux2-klein-9b`, `img-flux3-klein` +11 |
| `lora/dmd2_sdxl_4step_lora_fp16.safetensors` | 0.39 | HF `tianweiy/DMD2` | b3d9173815a4… | `img-anima-turbo-12b`, `img-beyond-reality`, `img-dreamshaper-xl`, `img-flux2-klein-4b`, `img-flux2-klein-9b`, `img-flux3-klein` +11 |
| `lora/f3_80s_fantasy_movie.safetensors` | 0.16 | Civitai modelVersion 3411299 | b3985ead999d… | `img-anima-turbo-12b`, `img-beyond-reality`, `img-dreamshaper-xl`, `img-flux2-klein-4b`, `img-flux2-klein-9b`, `img-flux3-klein` +11 |
| `lora/f3_artgainz_storybook.safetensors` | 0.16 | Civitai modelVersion 3455793 | ab91a06aa8ad… | `img-anima-turbo-12b`, `img-beyond-reality`, `img-dreamshaper-xl`, `img-flux2-klein-4b`, `img-flux2-klein-9b`, `img-flux3-klein` +11 |
| `lora/f3_charcoal_sketch.safetensors` | 0.16 | Civitai modelVersion 3409279 | 32a0b09d6cdf… | `img-anima-turbo-12b`, `img-beyond-reality`, `img-dreamshaper-xl`, `img-flux2-klein-4b`, `img-flux2-klein-9b`, `img-flux3-klein` +11 |
| `lora/f3_dark_ghibli.safetensors` | 0.16 | Civitai modelVersion 3424366 | bdb9b705c2c4… | `img-anima-turbo-12b`, `img-beyond-reality`, `img-dreamshaper-xl`, `img-flux2-klein-4b`, `img-flux2-klein-9b`, `img-flux3-klein` +11 |
| `lora/f3_opulent_darkness.safetensors` | 0.16 | Civitai modelVersion 3428651 | cf9da7c0e16c… | `img-anima-turbo-12b`, `img-beyond-reality`, `img-dreamshaper-xl`, `img-flux2-klein-4b`, `img-flux2-klein-9b`, `img-flux3-klein` +11 |
| `lora/f3_sketchator.safetensors` | 0.16 | Civitai modelVersion 3497278 | 92c207f60e16… | `img-anima-turbo-12b`, `img-beyond-reality`, `img-dreamshaper-xl`, `img-flux2-klein-4b`, `img-flux2-klein-9b`, `img-flux3-klein` +11 |
| `lora/f3base_pastel.safetensors` | 0.32 | Civitai modelVersion 3409162 | f564cd4d3ff6… | `img-anima-turbo-12b`, `img-beyond-reality`, `img-dreamshaper-xl`, `img-flux2-klein-4b`, `img-flux2-klein-9b`, `img-flux3-klein` +11 |
| `lora/f3base_retro_film.safetensors` | 0.16 | Civitai modelVersion 3517358 | 0299cb75975c… | `img-anima-turbo-12b`, `img-beyond-reality`, `img-dreamshaper-xl`, `img-flux2-klein-4b`, `img-flux2-klein-9b`, `img-flux3-klein` +11 |
| `lora/ideogram_4_turbotime_v1.safetensors` | 0.85 | HF `ostris/ideogram_4_turbotime_lora` | e44a95e54b41… | `img-anima-turbo-12b`, `img-beyond-reality`, `img-dreamshaper-xl`, `img-flux2-klein-4b`, `img-flux2-klein-9b`, `img-flux3-klein` +11 |
| `lora/il_ep_courbet.safetensors` | 0.26 | Civitai modelVersion 1774158 | 4b96cd6e135a… | `img-anima-turbo-12b`, `img-beyond-reality`, `img-dreamshaper-xl`, `img-flux2-klein-4b`, `img-flux2-klein-9b`, `img-flux3-klein` +11 |
| `lora/il_ep_egypt.safetensors` | 0.05 | Civitai modelVersion 1881326 | 4fe9ed029cef… | `img-anima-turbo-12b`, `img-beyond-reality`, `img-dreamshaper-xl`, `img-flux2-klein-4b`, `img-flux2-klein-9b`, `img-flux3-klein` +11 |
| `lora/il_ep_mughal.safetensors` | 0.23 | Civitai modelVersion 2157017 | 6cbbfbec7aeb… | `img-anima-turbo-12b`, `img-beyond-reality`, `img-dreamshaper-xl`, `img-flux2-klein-4b`, `img-flux2-klein-9b`, `img-flux3-klein` +11 |
| `lora/il_ep_pattachitra.safetensors` | 0.05 | Civitai modelVersion 1949045 | 05e4b073f7f4… | `img-anima-turbo-12b`, `img-beyond-reality`, `img-dreamshaper-xl`, `img-flux2-klein-4b`, `img-flux2-klein-9b`, `img-flux3-klein` +11 |
| `lora/il_ep_tarot.safetensors` | 0.23 | Civitai modelVersion 1360079 | 5f835adc0e6d… | `img-anima-turbo-12b`, `img-beyond-reality`, `img-dreamshaper-xl`, `img-flux2-klein-4b`, `img-flux2-klein-9b`, `img-flux3-klein` +11 |
| `lora/il_manhwa_artstyle.safetensors` | 0.46 | Civitai modelVersion 1916902 | 3e0989ee307b… | `img-anima-turbo-12b`, `img-beyond-reality`, `img-dreamshaper-xl`, `img-flux2-klein-4b`, `img-flux2-klein-9b`, `img-flux3-klein` +11 |
| `lora/klein4b_anatomy_fixer.safetensors` | 0.01 | Civitai modelVersion 2617474 | e035a00e6679… | `img-anima-turbo-12b`, `img-beyond-reality`, `img-dreamshaper-xl`, `img-flux2-klein-4b`, `img-flux2-klein-9b`, `img-flux3-klein` +11 |
| `lora/klein4b_anime_koni.safetensors` | 0.18 | HF `Sawata97/flux2_4b_koni_animestyle` | c5f8fef8610f… | `img-anima-turbo-12b`, `img-beyond-reality`, `img-dreamshaper-xl`, `img-flux2-klein-4b`, `img-flux2-klein-9b`, `img-flux3-klein` +11 |
| `lora/klein4b_ars_art_nouveau.safetensors` | 0.09 | Civitai modelVersion 2760649 | 45fff703c79f… | `img-anima-turbo-12b`, `img-beyond-reality`, `img-dreamshaper-xl`, `img-flux2-klein-4b`, `img-flux2-klein-9b`, `img-flux3-klein` +11 |
| `lora/klein4b_ars_sumie.safetensors` | 0.09 | Civitai modelVersion 2727562 | 20f58cac2220… | `img-anima-turbo-12b`, `img-beyond-reality`, `img-dreamshaper-xl`, `img-flux2-klein-4b`, `img-flux2-klein-9b`, `img-flux3-klein` +11 |
| `lora/klein4b_ars_watercolor.safetensors` | 0.09 | Civitai modelVersion 2761149 | 59689b5e28d9… | `img-anima-turbo-12b`, `img-beyond-reality`, `img-dreamshaper-xl`, `img-flux2-klein-4b`, `img-flux2-klein-9b`, `img-flux3-klein` +11 |
| `lora/klein4b_claymation.safetensors` | 0.02 | Civitai modelVersion 2689803 | dca2517820db… | `img-anima-turbo-12b`, `img-beyond-reality`, `img-dreamshaper-xl`, `img-flux2-klein-4b`, `img-flux2-klein-9b`, `img-flux3-klein` +11 |
| `lora/klein4b_pixel_art.safetensors` | 0.33 | HF `Limbicnation/pixel-art-lora` | 24e938f510f5… | `img-anima-turbo-12b`, `img-beyond-reality`, `img-dreamshaper-xl`, `img-flux2-klein-4b`, `img-flux2-klein-9b`, `img-flux3-klein` +11 |
| `lora/klein4b_realistic_skin_face.safetensors` | 0.09 | Civitai modelVersion 3108164 | 4510bb289527… | `img-anima-turbo-12b`, `img-beyond-reality`, `img-dreamshaper-xl`, `img-flux2-klein-4b`, `img-flux2-klein-9b`, `img-flux3-klein` +11 |
| `lora/klein9b_ep_aivazovsky.safetensors` | 0.17 | Civitai modelVersion 2823548 | ed222f51c75e… | `img-anima-turbo-12b`, `img-beyond-reality`, `img-dreamshaper-xl`, `img-flux2-klein-4b`, `img-flux2-klein-9b`, `img-flux3-klein` +11 |
| `lora/klein9b_ep_art_deco_vf.safetensors` | 0.08 | Civitai modelVersion 3392126 | 4a24787b88c5… | `img-anima-turbo-12b`, `img-beyond-reality`, `img-dreamshaper-xl`, `img-flux2-klein-4b`, `img-flux2-klein-9b`, `img-flux3-klein` +11 |
| `lora/klein9b_ep_baroque.safetensors` | 0.08 | Civitai modelVersion 3387509 | 220670ee5ec9… | `img-anima-turbo-12b`, `img-beyond-reality`, `img-dreamshaper-xl`, `img-flux2-klein-4b`, `img-flux2-klein-9b`, `img-flux3-klein` +11 |
| `lora/klein9b_ep_chiaroscuro.safetensors` | 0.08 | Civitai modelVersion 2989454 | c807c0d72c5d… | `img-anima-turbo-12b`, `img-beyond-reality`, `img-dreamshaper-xl`, `img-flux2-klein-4b`, `img-flux2-klein-9b`, `img-flux3-klein` +11 |
| `lora/klein9b_ep_etching.safetensors` | 0.08 | Civitai modelVersion 3001070 | 3c3138212abc… | `img-anima-turbo-12b`, `img-beyond-reality`, `img-dreamshaper-xl`, `img-flux2-klein-4b`, `img-flux2-klein-9b`, `img-flux3-klein` +11 |
| `lora/klein9b_ep_ghibli.safetensors` | 0.17 | Civitai modelVersion 2932509 | d91b9ab57e2a… | `img-anima-turbo-12b`, `img-beyond-reality`, `img-dreamshaper-xl`, `img-flux2-klein-4b`, `img-flux2-klein-9b`, `img-flux3-klein` +11 |
| `lora/klein9b_ep_illumination.safetensors` | 0.08 | Civitai modelVersion 3406845 | 251aca449089… | `img-anima-turbo-12b`, `img-beyond-reality`, `img-dreamshaper-xl`, `img-flux2-klein-4b`, `img-flux2-klein-9b`, `img-flux3-klein` +11 |
| `lora/klein9b_ep_impressionism.safetensors` | 0.08 | Civitai modelVersion 2763568 | bd3c8b540e71… | `img-anima-turbo-12b`, `img-beyond-reality`, `img-dreamshaper-xl`, `img-flux2-klein-4b`, `img-flux2-klein-9b`, `img-flux3-klein` +11 |
| `lora/klein9b_ep_impressionism_oil.safetensors` | 0.09 | Civitai modelVersion 2710812 | f03a4d56bd7f… | `img-anima-turbo-12b`, `img-beyond-reality`, `img-dreamshaper-xl`, `img-flux2-klein-4b`, `img-flux2-klein-9b`, `img-flux3-klein` +11 |
| `lora/klein9b_ep_moebius.safetensors` | 0.33 | Civitai modelVersion 3313752 | a35abf7af621… | `img-anima-turbo-12b`, `img-beyond-reality`, `img-dreamshaper-xl`, `img-flux2-klein-4b`, `img-flux2-klein-9b`, `img-flux3-klein` +11 |
| `lora/klein9b_ep_rococo_opera.safetensors` | 0.08 | Civitai modelVersion 2859784 | d80f3a4602ec… | `img-anima-turbo-12b`, `img-beyond-reality`, `img-dreamshaper-xl`, `img-flux2-klein-4b`, `img-flux2-klein-9b`, `img-flux3-klein` +11 |
| `lora/klein9b_ep_stained_glass.safetensors` | 0.08 | Civitai modelVersion 3402831 | d69c4dd21965… | `img-anima-turbo-12b`, `img-beyond-reality`, `img-dreamshaper-xl`, `img-flux2-klein-4b`, `img-flux2-klein-9b`, `img-flux3-klein` +11 |
| `lora/klein9b_painterly_fantasy.safetensors` | 0.17 | Civitai modelVersion 2922113 | f723989d6af3… | `img-anima-turbo-12b`, `img-beyond-reality`, `img-dreamshaper-xl`, `img-flux2-klein-4b`, `img-flux2-klein-9b`, `img-flux3-klein` +11 |
| `lora/klein9b_tintin_comic.safetensors` | 0.08 | Civitai modelVersion 2826724 | af3e9113a4b6… | `img-anima-turbo-12b`, `img-beyond-reality`, `img-dreamshaper-xl`, `img-flux2-klein-4b`, `img-flux2-klein-9b`, `img-flux3-klein` +11 |
| `lora/klein9b_tuniques_bleues.safetensors` | 0.08 | Civitai modelVersion 2848288 | c9a6388eca8a… | `img-anima-turbo-12b`, `img-beyond-reality`, `img-dreamshaper-xl`, `img-flux2-klein-4b`, `img-flux2-klein-9b`, `img-flux3-klein` +11 |
| `lora/klein9bbase_ep_medieval.safetensors` | 0.17 | Civitai modelVersion 2767494 | bf680af5526a… | `img-anima-turbo-12b`, `img-beyond-reality`, `img-dreamshaper-xl`, `img-flux2-klein-4b`, `img-flux2-klein-9b`, `img-flux3-klein` +11 |
| `lora/klein9bbase_ep_pop_art.safetensors` | 0.17 | Civitai modelVersion 2973981 | fab97c113185… | `img-anima-turbo-12b`, `img-beyond-reality`, `img-dreamshaper-xl`, `img-flux2-klein-4b`, `img-flux2-klein-9b`, `img-flux3-klein` +11 |
| `lora/lcm_lora_sd15.safetensors` | 0.13 | HF `latent-consistency/lcm-lora-sdv1-5` | 8f90d840e075… | `img-anima-turbo-12b`, `img-beyond-reality`, `img-dreamshaper-xl`, `img-flux2-klein-4b`, `img-flux2-klein-9b`, `img-flux3-klein` +11 |
| `lora/lenovo_ultrareal_zit.safetensors` | 0.09 | HF `Danrisi/Lenovo_UltraReal_Z_Image` | b77465f098a6… | `img-anima-turbo-12b`, `img-beyond-reality`, `img-dreamshaper-xl`, `img-flux2-klein-4b`, `img-flux2-klein-9b`, `img-flux3-klein` +11 |
| `lora/minimax_h3_pdmd_2nfe_comfyui.safetensors` | 1.96 | HF `akhaliq/minimax-h3-image-pdmd-2step` | 5feaeef13df3… | `img-anima-turbo-12b`, `img-beyond-reality`, `img-dreamshaper-xl`, `img-flux2-klein-4b`, `img-flux2-klein-9b`, `img-flux3-klein` +11 |
| `lora/moss_gouache.safetensors` | 0.07 | HF `axiomofmind/Moss-image-gouache-lora` | 136736fd02a9… | `img-anima-turbo-12b`, `img-beyond-reality`, `img-dreamshaper-xl`, `img-flux2-klein-4b`, `img-flux2-klein-9b`, `img-flux3-klein` +11 |
| `lora/moss_pixelart16.safetensors` | 0.15 | HF `Angais/MOSS-Image-PixelArt-16x16` | 955900cd3774… | `img-anima-turbo-12b`, `img-beyond-reality`, `img-dreamshaper-xl`, `img-flux2-klein-4b`, `img-flux2-klein-9b`, `img-flux3-klein` +11 |
| `lora/moss_sft_4step_v2.safetensors` | 1.19 | HF `akhaliq/MOSS-Image-SFT-4-steps` | 154c7f1455c3… | `img-anima-turbo-12b`, `img-beyond-reality`, `img-dreamshaper-xl`, `img-flux2-klein-4b`, `img-flux2-klein-9b`, `img-flux3-klein` +11 |
| `lora/sd15_ep_anton_pieck.safetensors` | 0.15 | Civitai modelVersion 530863 | e20ad364a0b8… | `img-anima-turbo-12b`, `img-beyond-reality`, `img-dreamshaper-xl`, `img-flux2-klein-4b`, `img-flux2-klein-9b`, `img-flux3-klein` +11 |
| `lora/sd15_ep_aztec.safetensors` | 0.04 | Civitai modelVersion 118996 | 4e95c4decbea… | `img-anima-turbo-12b`, `img-beyond-reality`, `img-dreamshaper-xl`, `img-flux2-klein-4b`, `img-flux2-klein-9b`, `img-flux3-klein` +11 |
| `lora/sd15_ep_beksinski.safetensors` | 0.04 | Civitai modelVersion 122978 | 878c5765f6c1… | `img-anima-turbo-12b`, `img-beyond-reality`, `img-dreamshaper-xl`, `img-flux2-klein-4b`, `img-flux2-klein-9b`, `img-flux3-klein` +11 |
| `lora/sd15_ep_bouguereau.safetensors` | 0.15 | Civitai modelVersion 96372 | 979cc1e02fb5… | `img-anima-turbo-12b`, `img-beyond-reality`, `img-dreamshaper-xl`, `img-flux2-klein-4b`, `img-flux2-klein-9b`, `img-flux3-klein` +11 |
| `lora/sd15_ep_celtic_knotwork.safetensors` | 0.04 | Civitai modelVersion 235716 | ede2cef8465c… | `img-anima-turbo-12b`, `img-beyond-reality`, `img-dreamshaper-xl`, `img-flux2-klein-4b`, `img-flux2-klein-9b`, `img-flux3-klein` +11 |
| `lora/sd15_ep_colorwater.safetensors` | 0.15 | Civitai modelVersion 21173 | 1b175706ff31… | `img-anima-turbo-12b`, `img-beyond-reality`, `img-dreamshaper-xl`, `img-flux2-klein-4b`, `img-flux2-klein-9b`, `img-flux3-klein` +11 |
| `lora/sd15_ep_door_gods.safetensors` | 0.08 | Civitai modelVersion 99948 | ff192b863d16… | `img-anima-turbo-12b`, `img-beyond-reality`, `img-dreamshaper-xl`, `img-flux2-klein-4b`, `img-flux2-klein-9b`, `img-flux3-klein` +11 |
| `lora/sd15_ep_frazetta.safetensors` | 0.15 | Civitai modelVersion 114765 | e88a7317c89b… | `img-anima-turbo-12b`, `img-beyond-reality`, `img-dreamshaper-xl`, `img-flux2-klein-4b`, `img-flux2-klein-9b`, `img-flux3-klein` +11 |
| `lora/sd15_ep_kawase_hasui.safetensors` | 0.15 | Civitai modelVersion 100859 | 10d4101415fe… | `img-anima-turbo-12b`, `img-beyond-reality`, `img-dreamshaper-xl`, `img-flux2-klein-4b`, `img-flux2-klein-9b`, `img-flux3-klein` +11 |
| `lora/sd15_ep_madhubani.safetensors` | 0.24 | Civitai modelVersion 57503 | b5776e580128… | `img-anima-turbo-12b`, `img-beyond-reality`, `img-dreamshaper-xl`, `img-flux2-klein-4b`, `img-flux2-klein-9b`, `img-flux3-klein` +11 |
| `lora/sd15_ep_metal_hurlant.safetensors` | 0.15 | Civitai modelVersion 88524 | 4966c89216c0… | `img-anima-turbo-12b`, `img-beyond-reality`, `img-dreamshaper-xl`, `img-flux2-klein-4b`, `img-flux2-klein-9b`, `img-flux3-klein` +11 |
| `lora/sd15_ep_moxin.safetensors` | 0.15 | Civitai modelVersion 14856 | 3fd52c707c31… | `img-anima-turbo-12b`, `img-beyond-reality`, `img-dreamshaper-xl`, `img-flux2-klein-4b`, `img-flux2-klein-9b`, `img-flux3-klein` +11 |
| `lora/sd15_ep_oil_brush.safetensors` | 0.08 | Civitai modelVersion 94277 | bc79e88ff5ea… | `img-anima-turbo-12b`, `img-beyond-reality`, `img-dreamshaper-xl`, `img-flux2-klein-4b`, `img-flux2-klein-9b`, `img-flux3-klein` +11 |
| `lora/sd15_ep_shishkin.safetensors` | 0.15 | Civitai modelVersion 127407 | 3b3e973e2f10… | `img-anima-turbo-12b`, `img-beyond-reality`, `img-dreamshaper-xl`, `img-flux2-klein-4b`, `img-flux2-klein-9b`, `img-flux3-klein` +11 |
| `lora/sd15_ep_water_margin.safetensors` | 0.08 | Civitai modelVersion 90955 | 8c2a0cc17161… | `img-anima-turbo-12b`, `img-beyond-reality`, `img-dreamshaper-xl`, `img-flux2-klein-4b`, `img-flux2-klein-9b`, `img-flux3-klein` +11 |
| `lora/sd15_ep_xiaorenshu.safetensors` | 0.15 | Civitai modelVersion 25661 | 50d66bdc578e… | `img-anima-turbo-12b`, `img-beyond-reality`, `img-dreamshaper-xl`, `img-flux2-klein-4b`, `img-flux2-klein-9b`, `img-flux3-klein` +11 |
| `lora/sdxl_ep_aboriginal.safetensors` | 0.23 | Civitai modelVersion 1029508 | b3f3410d0dfe… | `img-anima-turbo-12b`, `img-beyond-reality`, `img-dreamshaper-xl`, `img-flux2-klein-4b`, `img-flux2-klein-9b`, `img-flux3-klein` +11 |
| `lora/sdxl_ep_bayeux.safetensors` | 0.34 | Civitai modelVersion 644106 | d236273ec7b6… | `img-anima-turbo-12b`, `img-beyond-reality`, `img-dreamshaper-xl`, `img-flux2-klein-4b`, `img-flux2-klein-9b`, `img-flux3-klein` +11 |
| `lora/sdxl_ep_classipeint.safetensors` | 0.13 | Civitai modelVersion 356771 | 74b377ee2785… | `img-anima-turbo-12b`, `img-beyond-reality`, `img-dreamshaper-xl`, `img-flux2-klein-4b`, `img-flux2-klein-9b`, `img-flux3-klein` +11 |
| `lora/sdxl_ep_derain.safetensors` | 0.23 | Civitai modelVersion 153693 | aaa65d4c588e… | `img-anima-turbo-12b`, `img-beyond-reality`, `img-dreamshaper-xl`, `img-flux2-klein-4b`, `img-flux2-klein-9b`, `img-flux3-klein` +11 |
| `lora/sdxl_ep_diego_rivera.safetensors` | 0.23 | Civitai modelVersion 535785 | 496c62dcc661… | `img-anima-turbo-12b`, `img-beyond-reality`, `img-dreamshaper-xl`, `img-flux2-klein-4b`, `img-flux2-klein-9b`, `img-flux3-klein` +11 |
| `lora/sdxl_ep_dripping.safetensors` | 0.23 | Civitai modelVersion 153740 | 676119464e64… | `img-anima-turbo-12b`, `img-beyond-reality`, `img-dreamshaper-xl`, `img-flux2-klein-4b`, `img-flux2-klein-9b`, `img-flux3-klein` +11 |
| `lora/sdxl_ep_german_expr.safetensors` | 0.23 | Civitai modelVersion 208564 | b06db3e224f9… | `img-anima-turbo-12b`, `img-beyond-reality`, `img-dreamshaper-xl`, `img-flux2-klein-4b`, `img-flux2-klein-9b`, `img-flux3-klein` +11 |
| `lora/sdxl_ep_giger.safetensors` | 0.91 | Civitai modelVersion 133736 | ef3fab768f22… | `img-anima-turbo-12b`, `img-beyond-reality`, `img-dreamshaper-xl`, `img-flux2-klein-4b`, `img-flux2-klein-9b`, `img-flux3-klein` +11 |
| `lora/sdxl_ep_gongbi.safetensors` | 1.02 | Civitai modelVersion 171646 | 9c8a079882fc… | `img-anima-turbo-12b`, `img-beyond-reality`, `img-dreamshaper-xl`, `img-flux2-klein-4b`, `img-flux2-klein-9b`, `img-flux3-klein` +11 |
| `lora/sdxl_ep_guofeng.safetensors` | 0.34 | Civitai modelVersion 130709 | 5bc9ce5e0767… | `img-anima-turbo-12b`, `img-beyond-reality`, `img-dreamshaper-xl`, `img-flux2-klein-4b`, `img-flux2-klein-9b`, `img-flux3-klein` +11 |
| `lora/sdxl_ep_guohua_shanshui.safetensors` | 0.17 | Civitai modelVersion 149480 | 32b6b8446883… | `img-anima-turbo-12b`, `img-beyond-reality`, `img-dreamshaper-xl`, `img-flux2-klein-4b`, `img-flux2-klein-9b`, `img-flux3-klein` +11 |
| `lora/sdxl_ep_hasui.safetensors` | 0.23 | Civitai modelVersion 153777 | ecfff84ac939… | `img-anima-turbo-12b`, `img-beyond-reality`, `img-dreamshaper-xl`, `img-flux2-klein-4b`, `img-flux2-klein-9b`, `img-flux3-klein` +11 |
| `lora/sdxl_ep_john_martin.safetensors` | 0.23 | Civitai modelVersion 153845 | 24de1494c30a… | `img-anima-turbo-12b`, `img-beyond-reality`, `img-dreamshaper-xl`, `img-flux2-klein-4b`, `img-flux2-klein-9b`, `img-flux3-klein` +11 |
| `lora/sdxl_ep_lempicka.safetensors` | 0.23 | Civitai modelVersion 154259 | f6feedc18212… | `img-anima-turbo-12b`, `img-beyond-reality`, `img-dreamshaper-xl`, `img-flux2-klein-4b`, `img-flux2-klein-9b`, `img-flux3-klein` +11 |
| `lora/sdxl_ep_lianhuanhua.safetensors` | 0.23 | Civitai modelVersion 165455 | e53fd130bf51… | `img-anima-turbo-12b`, `img-beyond-reality`, `img-dreamshaper-xl`, `img-flux2-klein-4b`, `img-flux2-klein-9b`, `img-flux3-klein` +11 |
| `lora/sdxl_ep_magritte.safetensors` | 0.23 | Civitai modelVersion 154149 | 07ced42ce56e… | `img-anima-turbo-12b`, `img-beyond-reality`, `img-dreamshaper-xl`, `img-flux2-klein-4b`, `img-flux2-klein-9b`, `img-flux3-klein` +11 |
| `lora/sdxl_ep_malevich.safetensors` | 0.23 | Civitai modelVersion 209316 | 267e745e607d… | `img-anima-turbo-12b`, `img-beyond-reality`, `img-dreamshaper-xl`, `img-flux2-klein-4b`, `img-flux2-klein-9b`, `img-flux3-klein` +11 |
| `lora/sdxl_ep_moebius.safetensors` | 0.23 | Civitai modelVersion 154071 | 905f783d8ae5… | `img-anima-turbo-12b`, `img-beyond-reality`, `img-dreamshaper-xl`, `img-flux2-klein-4b`, `img-flux2-klein-9b`, `img-flux3-klein` +11 |
| `lora/sdxl_ep_munch.safetensors` | 0.23 | Civitai modelVersion 204378 | 45e7e6952d31… | `img-anima-turbo-12b`, `img-beyond-reality`, `img-dreamshaper-xl`, `img-flux2-klein-4b`, `img-flux2-klein-9b`, `img-flux3-klein` +11 |
| `lora/sdxl_ep_op_art.safetensors` | 0.23 | Civitai modelVersion 154128 | 58046c0e7c26… | `img-anima-turbo-12b`, `img-beyond-reality`, `img-dreamshaper-xl`, `img-flux2-klein-4b`, `img-flux2-klein-9b`, `img-flux3-klein` +11 |
| `lora/sdxl_ep_picasso.safetensors` | 0.91 | Civitai modelVersion 182554 | 1bd36f18f8c2… | `img-anima-turbo-12b`, `img-beyond-reality`, `img-dreamshaper-xl`, `img-flux2-klein-4b`, `img-flux2-klein-9b`, `img-flux3-klein` +11 |
| `lora/sdxl_ep_pompeii.safetensors` | 0.20 | Civitai modelVersion 136716 | 7333bba4d2e6… | `img-anima-turbo-12b`, `img-beyond-reality`, `img-dreamshaper-xl`, `img-flux2-klein-4b`, `img-flux2-klein-9b`, `img-flux3-klein` +11 |
| `lora/sdxl_ep_simone_martini.safetensors` | 0.23 | Civitai modelVersion 154200 | f1bbdbea1a63… | `img-anima-turbo-12b`, `img-beyond-reality`, `img-dreamshaper-xl`, `img-flux2-klein-4b`, `img-flux2-klein-9b`, `img-flux3-klein` +11 |
| `lora/sdxl_ep_tapestry.safetensors` | 0.23 | Civitai modelVersion 413269 | d4d81e616b1b… | `img-anima-turbo-12b`, `img-beyond-reality`, `img-dreamshaper-xl`, `img-flux2-klein-4b`, `img-flux2-klein-9b`, `img-flux3-klein` +11 |
| `lora/sdxl_ep_van_eyck.safetensors` | 0.23 | Civitai modelVersion 153789 | ef3335b5f40d… | `img-anima-turbo-12b`, `img-beyond-reality`, `img-dreamshaper-xl`, `img-flux2-klein-4b`, `img-flux2-klein-9b`, `img-flux3-klein` +11 |
| `lora/sdxl_ep_vermeer.safetensors` | 0.23 | Civitai modelVersion 210686 | 68895f38ca80… | `img-anima-turbo-12b`, `img-beyond-reality`, `img-dreamshaper-xl`, `img-flux2-klein-4b`, `img-flux2-klein-9b`, `img-flux3-klein` +11 |
| `lora/sdxl_ep_waterhouse.safetensors` | 0.23 | Civitai modelVersion 153848 | 02e91efbd59d… | `img-anima-turbo-12b`, `img-beyond-reality`, `img-dreamshaper-xl`, `img-flux2-klein-4b`, `img-flux2-klein-9b`, `img-flux3-klein` +11 |
| `lora/sdxl_soviet_poster.safetensors` | 0.23 | Civitai modelVersion 206390 | bb1cedfcec66… | `img-anima-turbo-12b`, `img-beyond-reality`, `img-dreamshaper-xl`, `img-flux2-klein-4b`, `img-flux2-klein-9b`, `img-flux3-klein` +11 |
| `lora/technically_color_zit.safetensors` | 0.26 | HF `renderartist/Technically-Color-Z-Image-Turbo` | 650539cfed33… | `img-anima-turbo-12b`, `img-beyond-reality`, `img-dreamshaper-xl`, `img-flux2-klein-4b`, `img-flux2-klein-9b`, `img-flux3-klein` +11 |
| `lora/zit_35mm_photo.safetensors` | 0.17 | Civitai modelVersion 2466153 | 677e30c53f29… | `img-anima-turbo-12b`, `img-beyond-reality`, `img-dreamshaper-xl`, `img-flux2-klein-4b`, `img-flux2-klein-9b`, `img-flux3-klein` +11 |
| `lora/zit_cinematic_shot.safetensors` | 0.17 | Civitai modelVersion 2454927 | aad0ac36297d… | `img-anima-turbo-12b`, `img-beyond-reality`, `img-dreamshaper-xl`, `img-flux2-klein-4b`, `img-flux2-klein-9b`, `img-flux3-klein` +11 |
| `lora/zit_ep_art_deco_ce.safetensors` | 0.17 | Civitai modelVersion 2488279 | 6276e72a5319… | `img-anima-turbo-12b`, `img-beyond-reality`, `img-dreamshaper-xl`, `img-flux2-klein-4b`, `img-flux2-klein-9b`, `img-flux3-klein` +11 |
| `lora/zit_ep_avantgarde.safetensors` | 0.17 | Civitai modelVersion 3032950 | 857116a82685… | `img-anima-turbo-12b`, `img-beyond-reality`, `img-dreamshaper-xl`, `img-flux2-klein-4b`, `img-flux2-klein-9b`, `img-flux3-klein` +11 |
| `lora/zit_ep_classic_painting.safetensors` | 0.17 | HF `renderartist/Classic-Painting-Z-Image-Turbo-LoRA` | 8beebb73725e… | `img-anima-turbo-12b`, `img-beyond-reality`, `img-dreamshaper-xl`, `img-flux2-klein-4b`, `img-flux2-klein-9b`, `img-flux3-klein` +11 |
| `lora/zit_ep_dunhuang.safetensors` | 0.17 | Civitai modelVersion 2452420 | b31d882aad2f… | `img-anima-turbo-12b`, `img-beyond-reality`, `img-dreamshaper-xl`, `img-flux2-klein-4b`, `img-flux2-klein-9b`, `img-flux3-klein` +11 |
| `lora/zit_ep_geometric.safetensors` | 0.17 | Civitai modelVersion 2481243 | e826f0661d2b… | `img-anima-turbo-12b`, `img-beyond-reality`, `img-dreamshaper-xl`, `img-flux2-klein-4b`, `img-flux2-klein-9b`, `img-flux3-klein` +11 |
| `lora/zit_ep_prerafaelite.safetensors` | 0.17 | Civitai modelVersion 2967679 | 68bcf0f0ed77… | `img-anima-turbo-12b`, `img-beyond-reality`, `img-dreamshaper-xl`, `img-flux2-klein-4b`, `img-flux2-klein-9b`, `img-flux3-klein` +11 |
| `lora/zit_ep_schiele.safetensors` | 0.09 | Civitai modelVersion 2540951 | 7ae460e9c7f4… | `img-anima-turbo-12b`, `img-beyond-reality`, `img-dreamshaper-xl`, `img-flux2-klein-4b`, `img-flux2-klein-9b`, `img-flux3-klein` +11 |
| `lora/zit_ep_symbolic_surreal.safetensors` | 0.17 | Civitai modelVersion 2903381 | 09568128273e… | `img-anima-turbo-12b`, `img-beyond-reality`, `img-dreamshaper-xl`, `img-flux2-klein-4b`, `img-flux2-klein-9b`, `img-flux3-klein` +11 |
| `lora/zit_ep_v67_chiaroscuro.safetensors` | 0.17 | Civitai modelVersion 3400957 | 69c245e1a2a3… | `img-anima-turbo-12b`, `img-beyond-reality`, `img-dreamshaper-xl`, `img-flux2-klein-4b`, `img-flux2-klein-9b`, `img-flux3-klein` +11 |
| `lora/zit_hugo_pratt.safetensors` | 0.17 | Civitai modelVersion 2502684 | 6007ed3c83e1… | `img-anima-turbo-12b`, `img-beyond-reality`, `img-dreamshaper-xl`, `img-flux2-klein-4b`, `img-flux2-klein-9b`, `img-flux3-klein` +11 |
| `lustify-endgame-dmd2/lustifySDXLNSFW_endgameDMD2.safetensors` | 6.94 | Civitai modelVersion 1099200 | d65072108837… | `img-lustify-endgame`, `img-lustify-endgame-tae` |
| `mage-flow-turbo/Qwen3VL-4B-Instruct-Q8_0.gguf` | 4.28 | HF `Qwen/Qwen3-VL-4B-Instruct-GGUF` | 054721f478bc… | `img-flux3-klein`, `img-iris-3b-turbo`, `img-mage-flow-edit`, `img-mage-flow-turbo` |
| `mage-flow-turbo/mage_flow_edit_turbo-Q8_0.gguf` | 4.38 | ? |  | `img-mage-flow-edit` |
| `mage-flow-turbo/mage_flow_turbo-Q8_0.gguf` | 4.38 | ? |  | `img-mage-flow-turbo` |
| `mage-flow-turbo/mage_flow_vae_bf16.safetensors` | 0.35 | Civitai modelVersion 3172044 | 34e076dc1e8a… | `img-mage-flow-edit`, `img-mage-flow-turbo` |
| `mage-flow-turbo/mmproj-Qwen3VL-4B-Instruct-F16.gguf` | 0.84 | HF `Qwen/Qwen3-VL-4B-Instruct-GGUF` | 256f3a43bd42… | `img-mage-flow-edit` |
| `ming-image/Ming-Image-0.2-Design-Q8_0.gguf` | 7.22 | HF `realrebelai/Ming-Image-Design-0.2_GGUFs` | 5c892e08dacd… | `img-ming-image` |
| `ming-image/Ming-Image-0.2-Ling-Mini-2.0-Q3_K_M.gguf` | 9.69 | HF `Abiray/Ming-Image-0.2-Design-GGUF` | 021e02f2b967… | `img-ming-image` |
| `ming-image/ming_image_vae_bf16.safetensors` | 0.25 | HF `Comfy-Org/Ming-Image` | 7f5bed402dc8… | `img-ming-image` |
| `ming-image/tokenizer.json` | 0.01 | HF `inclusionAI/Ming-Image-0.1-Design` | e7ff01708d50… | `img-ming-image` |
| `minimax-h3-image/minimax_h3_image_pruned-UD-Q4_K_XL.gguf` | 13.61 | HF `unsloth/MiniMax-H3-Image-GGUF` |  | `img-minimax-h3-2passi`, `img-minimax-h3-image` |
| `minimax-h3-image/minimax_h3_image_vae_fp16.safetensors` | 1.17 | HF `Comfy-Org/MiniMax-H3-Image` |  | `img-minimax-h3-2passi`, `img-minimax-h3-image` |
| `moss-image/MOSS-Image-SFT-Q8_0.gguf` | 5.71 | HF `leejet/MOSS-Image-SFT-GGUF` | 740040af6492… | `img-moss-image` |
| `moss-image/Qwen3.5-9B-Q8_0.gguf` | 9.53 | HF `unsloth/Qwen3.5-9B-GGUF` | 809626574d0c… | `img-moss-image` |
| `moss-image/tokenizer.json` | 0.02 | HF `OpenMOSS-Team/MOSS-Image-Base` | 06b9509352d2… | `img-moss-image` |
| `photomaker/photomaker-v1.safetensors` | 0.93 | HF `bssrdf/PhotoMaker` |  | `img-photomaker` |
| `photomaker/photomaker-v2.safetensors` | 1.80 | HF `bssrdf/PhotoMakerV2` |  | `img-photomaker` |
| `qwen-image-2.1-turbo/Qwen3VL-8B-Instruct-Q8_0.gguf` | 8.71 | HF `Qwen/Qwen3-VL-8B-Instruct-GGUF` | 0d264b394118… | `img-ideogram-4.6`, `img-qwen-image-2.1-turbo`, `img-qwen-image-2.1-turbo-tae` |
| `qwen-image-2.1-turbo/qwen_image_2.1_turbo-Q8_0.gguf` | 7.59 | ? |  | `img-qwen-image-2.1-turbo`, `img-qwen-image-2.1-turbo-tae` |
| `qwen-image-2.1-turbo/qwen_image_2.1_vae_bf16.safetensors` | 0.68 | Civitai modelVersion 3344958 | bb21f7473051… | `img-qwen-image-2.1-turbo` |
| `realarchvis-xl/RealArchvisXL_v3_Lightning.safetensors` | 6.94 | Civitai modelVersion 1450596 | c0c402bb3af0… | `img-realarchvis` |
| `realvisxl-v5-lightning/RealVisXL_V5.0_Lightning_fp16-Q4_0.gguf` | 2.71 | local: converted or derived |  | `img-realvisxl-v5-lightning`, `img-realvisxl-v5-lightning-tae` |
| `realvisxl-v5-lightning/RealVisXL_V5.0_Lightning_fp16.safetensors` | 6.94 | Civitai modelVersion 798204 | fabcadd9330d… | `img-photomaker` |
| `realvisxl-v5-lightning/realvisxl-vae.safetensors` | 0.17 | local: extracted from the checkpoint | 4d38a7f4d402… | `img-realvisxl-v5-lightning` |
| `sd15/v1-5-pruned-emaonly.safetensors` | 4.27 | HF `stable-diffusion-v1-5/stable-diffusion-v1-5` | 6ce0161689b3… | `img-sd15` |
| `sdxl/base-1.0/sd_xl_base_1.0_0.9vae.safetensors` | 6.94 | HF `stabilityai/stable-diffusion-xl-base-1.0` | e6bb9ea85bbf… | `img-sdxl-base` |
| `sdxl/dreamshaper-xl-lightning/DreamShaperXL_Lightning-SFW.safetensors` | 6.94 | HF `Lykon/dreamshaper-xl-lightning` | 832e7bb2302c… | `img-dreamshaper-xl` |
| `sdxl/nova-comic-v2/NovaComicILV2.safetensors` | 7.14 | Civitai modelVersion 2431039 | 312ffbe08194… | `img-nova-comic` |
| `sdxl/oneObsession_v22.safetensors` | 6.94 | HF `misri/oneObsession_v22` | 42cba375d474… | `img-one-obsession` |
| `sdxl/raehoshi-illust-xl-12.safetensors` | 6.94 | Civitai modelVersion 3406798 | 7b87f6df05f8… | `img-raehoshi` |
| `sdxl/waiIllustriousSDXL_v170.safetensors` | 6.94 | HF `LyliaEngine/waiIllustriousSDXL_v170` | f116b0c78ff4… | `img-wai-illustrious` |
| `sfondo/models/birefnet-general-lite/birefnet-general-lite.onnx` | 0.22 | auto: downloaded by rembg at first use |  | `img-sfondo` |
| `sfondo/models/birefnet-general/birefnet-general.onnx` | 0.97 | auto: downloaded by rembg at first use |  | `img-sfondo` |
| `tae/taef1/diffusion_pytorch_model.safetensors` | 0.01 | ? | 47a6c2bff850… | `img-z-image-turbo-nsfw-tae`, `img-z-image-turbo-tae` |
| `tae/taef2/taef2.safetensors` | 0.01 | ? | 701d31c0ecbe… | `img-flux2-klein-4b-tae`, `img-flux2-klein-9b-tae` |
| `tae/taeqi2_1/taeqi2_1.safetensors` | 0.03 | HF `madebyollin/taeqi2_1` | 6578b31cc5e3… | `img-qwen-image-2.1-turbo-tae` |
| `tae/taesdxl/diffusion_pytorch_model.safetensors` | 0.01 | ? | ff4824aca94d… | `img-lustify-endgame-tae`, `img-realvisxl-v5-lightning-tae` |
| `upscaler/4xNomos2_hq_mosr.pth` | 0.02 | HF `Phips/4xNomos2_hq_mosr` |  | `img-upscale` |
| `upscaler/RealESRGAN_x4plus.pth` | 0.07 | Civitai modelVersion 164898 |  | `img-upscale` |
| `z-image-beyond-reality/beyond_reality_z_image_3.0_bf16.safetensors` | 12.31 | HF `Nurburgring/BEYOND_REALITY_Z_IMAGE` | 9474b16ff3af… | `img-beyond-reality` |
| `z-image-turbo-nsfw/z_image_nsfw_v2-Q4_0.gguf` | 3.47 | local: converted or derived |  | `img-z-image-turbo-nsfw`, `img-z-image-turbo-nsfw-tae` |
| `z-image-turbo/Qwen3-4B-Instruct-2507-Q8_0.gguf` | 4.28 | hf-owner:unsloth | 391c1e410fd9… | `img-beyond-reality`, `img-z-image-turbo`, `img-z-image-turbo-nsfw`, `img-z-image-turbo-nsfw-tae`, `img-z-image-turbo-tae` |
| `z-image-turbo/ae.safetensors` | 0.34 | hf-owner:Comfy-Org | afc8e28272cd… | `img-beyond-reality`, `img-z-image-turbo`, `img-z-image-turbo-nsfw` |
| `z-image-turbo/z_image_turbo-Q4_0.gguf` | 3.68 | local: converted or derived | 2bc57986874c… | `img-z-image-turbo`, `img-z-image-turbo-tae` |

## Video

| File (under `/srv/modelli/video`) | GB | Origin | sha256 | Used by (llama-swap entries) |
| --- | ---: | --- | --- | --- |
| `h3/minimax_h3_audio_vae_fp32.safetensors` | 0.61 | HF `unsloth/MiniMax-H3-GGUF` |  | `vid-h3-flash`, `vid-h3-flash-ref`, `vid-h3-pruned` |
| `h3/minimax_h3_fl2va_hyperflow_flash_14b-Q4_K_M.gguf` | 9.05 | HF `VideoRebirthAI/hyperflow-h3-flash` |  | `vid-h3-flash` |
| `h3/minimax_h3_fl2va_pruned-Q4_K.gguf` | 11.42 | HF `unsloth/MiniMax-H3-GGUF` |  | `vid-h3-pruned` |
| `h3/minimax_h3_ref2va_hyperflow_flash_14b-Q4_K_M.gguf` | 9.22 | HF `VideoRebirthAI/hyperflow-h3-flash` |  | `vid-h3-flash-ref` |
| `h3/minimax_h3_video_vae_fp16.safetensors` | 5.21 | HF `unsloth/MiniMax-H3-GGUF` |  | `vid-h3-flash`, `vid-h3-flash-ref`, `vid-h3-pruned` |
| `h3/p-h3-image_text_encoder_bf16.safetensors` | 9.14 | HF `PrunaAI/P-Image-OSS-Comfy` |  | `img-minimax-h3-2passi`, `img-minimax-h3-image`, `vid-h3-flash`, `vid-h3-flash-ref`, `vid-h3-pruned` |
| `ltx23/gemma-3-12b-it-qat-UD-Q4_K_XL.gguf` | 7.43 | HF `unsloth/gemma-3-12b-it-qat-GGUF` |  | `vid-ltx23-distilled` |
| `ltx23/ltx-2.3-22b-distilled-1.1-Q4_K_M.gguf` | 14.19 | ? |  | `vid-ltx23-distilled` |
| `ltx23/ltx-2.3-22b-distilled_audio_vae.safetensors` | 0.36 | ? |  | `vid-ltx23-distilled` |
| `ltx23/ltx-2.3-22b-distilled_embeddings_connectors.safetensors` | 2.31 | ? |  | `vid-ltx23-distilled` |
| `ltx23/ltx-2.3-22b-distilled_video_vae.safetensors` | 1.45 | ? |  | `vid-ltx23-distilled` |

## Music and sound

| File (under `/srv/modelli/musica`) | GB | Origin | sha256 | Used by (llama-swap entries) |
| --- | ---: | --- | --- | --- |
| `ace-music-v1-flash/ace-music-v1-flash-q8_0.gguf` | 6.77 | HF `audio-cpp/ACE-Music-V1-Flash-GGUF` | ba4214d5165a… | `audio-ace-music` |
| `acestep/Qwen3-Embedding-0.6B-Q8_0.gguf` | 0.78 | HF `Serveurperso/ACE-Step-1.5-GGUF` | 972f23255e46… | `(ace-server)` |
| `acestep/acestep-5Hz-lm-1.7B-Q8_0.gguf` | 1.98 | HF `Serveurperso/ACE-Step-1.5-GGUF` | 726f99a82f05… | `(ace-server)` |
| `acestep/acestep-5Hz-lm-4B-Q6_K.gguf` | 3.44 | HF `Serveurperso/ACE-Step-1.5-GGUF` |  | `(ace-server)` |
| `acestep/acestep-v15-base-Q8_0.gguf` | 2.55 | HF `Serveurperso/ACE-Step-1.5-GGUF` | 10329f321010… | `(ace-server)` |
| `acestep/acestep-v15-sft-Q8_0.gguf` | 2.55 | HF `Serveurperso/ACE-Step-1.5-GGUF` | 17f1984e48aa… | `(ace-server)` |
| `acestep/acestep-v15-sftturbo50-Q8_0.gguf` | 2.55 | HF `Serveurperso/ACE-Step-1.5-GGUF` | 3fab14cf0d8e… | `(ace-server)` |
| `acestep/acestep-v15-turbo-Q8_0.gguf` | 2.55 | HF `Serveurperso/ACE-Step-1.5-GGUF` | 288f708a61cf… | `(ace-server)` |
| `acestep/acestep-v15-xl-base-Q8_0.gguf` | 5.31 | HF `Serveurperso/ACE-Step-1.5-GGUF` | 45d05b88ccbf… | `(ace-server)` |
| `acestep/acestep-v15-xl-sft-Q8_0.gguf` | 5.31 | HF `Serveurperso/ACE-Step-1.5-GGUF` | d7b06fadab21… | `(ace-server)` |
| `acestep/acestep-v15-xl-sftturbo50-Q8_0.gguf` | 5.31 | HF `Serveurperso/ACE-Step-1.5-GGUF` | ec6bef50f2ae… | `(ace-server)` |
| `acestep/acestep-v15-xl-turbo-Q8_0.gguf` | 5.31 | HF `Serveurperso/ACE-Step-1.5-GGUF` | 4f1044fb6463… | `(ace-server)` |
| `acestep/vae-BF16.gguf` | 0.34 | HF `Serveurperso/ACE-Step-1.5-GGUF` | 0599862ac5d1… | `(ace-server)` |
| `adapters/acappella-2b/` | 0.35 | HF `TTS-AGI/acestep-vocals-lora` | 2 files | `(ace-server)` |
| `adapters/capodanno-cinese-2b/` | 0.09 | HF `ACE-Music/ACE-Step-v1.5-chinese-new-year-LoRA` | 2 files | `(ace-server)` |
| `adapters/chitarra-acustica-2b/` | 0.18 | HF `DisturbingTheField/ACE-Step-v1.5-acoustic-guitar-and-a-merge-LoRA` | 2 files | `(ace-server)` |
| `adapters/chitarra-voce-2b/` | 0.18 | HF `DisturbingTheField/ACE-Step-v1.5-acoustic-guitar-and-a-merge-LoRA` | 2 files | `(ace-server)` |
| `adapters/cursore-age.safetensors` | 0.04 | HF `Xanthius/Ace-Step-1.5-XL-Concept-Sliders` |  | `(ace-server)` |
| `adapters/cursore-aggressive-gentle.safetensors` | 0.04 | HF `Xanthius/Ace-Step-1.5-XL-Concept-Sliders` |  | `(ace-server)` |
| `adapters/cursore-bass.safetensors` | 0.04 | HF `Xanthius/Ace-Step-1.5-XL-Concept-Sliders` |  | `(ace-server)` |
| `adapters/cursore-choir-solo.safetensors` | 0.04 | HF `Xanthius/Ace-Step-1.5-XL-Concept-Sliders` |  | `(ace-server)` |
| `adapters/cursore-closeness.safetensors` | 0.04 | HF `Xanthius/Ace-Step-1.5-XL-Concept-Sliders` |  | `(ace-server)` |
| `adapters/cursore-danceability.safetensors` | 0.04 | HF `Xanthius/Ace-Step-1.5-XL-Concept-Sliders` |  | `(ace-server)` |
| `adapters/cursore-deepvoice.safetensors` | 0.04 | HF `Xanthius/Ace-Step-1.5-XL-Concept-Sliders` |  | `(ace-server)` |
| `adapters/cursore-digital-acoustic.safetensors` | 0.04 | HF `Xanthius/Ace-Step-1.5-XL-Concept-Sliders` |  | `(ace-server)` |
| `adapters/cursore-drum.safetensors` | 0.04 | HF `Xanthius/Ace-Step-1.5-XL-Concept-Sliders` |  | `(ace-server)` |
| `adapters/cursore-energetic-calm.safetensors` | 0.04 | HF `Xanthius/Ace-Step-1.5-XL-Concept-Sliders` |  | `(ace-server)` |
| `adapters/cursore-happiness.safetensors` | 0.04 | HF `Xanthius/Ace-Step-1.5-XL-Concept-Sliders` |  | `(ace-server)` |
| `adapters/cursore-male-female.safetensors` | 0.02 | HF `Xanthius/Ace-Step-1.5-XL-Concept-Sliders` |  | `(ace-server)` |
| `adapters/cursore-oldradio.safetensors` | 0.04 | HF `Xanthius/Ace-Step-1.5-XL-Concept-Sliders` |  | `(ace-server)` |
| `adapters/cursore-reverb.safetensors` | 0.04 | HF `Xanthius/Ace-Step-1.5-XL-Concept-Sliders` |  | `(ace-server)` |
| `adapters/cursore-soft-projected.safetensors` | 0.04 | HF `Xanthius/Ace-Step-1.5-XL-Concept-Sliders` |  | `(ace-server)` |
| `adapters/cursore-studio-lofi.safetensors` | 0.04 | HF `Xanthius/Ace-Step-1.5-XL-Concept-Sliders` |  | `(ace-server)` |
| `adapters/cursore-talking-singing.safetensors` | 0.04 | HF `Xanthius/Ace-Step-1.5-XL-Concept-Sliders` |  | `(ace-server)` |
| `adapters/cursore-tempo.safetensors` | 0.04 | HF `Xanthius/Ace-Step-1.5-XL-Concept-Sliders` |  | `(ace-server)` |
| `adapters/cursore-wide-narrow.safetensors` | 0.04 | HF `Xanthius/Ace-Step-1.5-XL-Concept-Sliders` |  | `(ace-server)` |
| `adapters/eurobeat-2b/` | 0.18 | HF `tarn59/super_eurobeats_ACE_STEP-1.5-lora` | 2 files | `(ace-server)` |
| `adapters/eurobeat-xl.safetensors` | 1.28 | Civitai modelVersion 3034855 | e373f059bac5… | `(ace-server)` |
| `adapters/minimal-techno-xl/` | 0.26 | Civitai modelVersion 2967308 | 2 files | `(ace-server)` |
| `adapters/naija-2b/` | 0.18 | ?, HF `David-A-Amoo/ACE-Step-1.5-Naija-Legacy-Rhythms-LoRA-v1` | 2 files | `(ace-server)` |
| `adapters/regrind-xl.safetensors` | 0.40 | HF `mdmachine/ACEStep-XL-Regrind-V1` | 251084a44ddc… | `(ace-server)` |
| `adapters/roca-instrumental-2b/` | 0.18 | HF `DisturbingTheField/ACE-Step-v1.5-raspy-vocal-and-instrumental-5-LoRAs` | 2 files | `(ace-server)` |
| `adapters/roca-male-vocals-2b/` | 0.18 | HF `DisturbingTheField/ACE-Step-v1.5-raspy-vocal-and-instrumental-5-LoRAs` | 2 files | `(ace-server)` |
| `adapters/roca-mix-2b/` | 0.18 | HF `DisturbingTheField/ACE-Step-v1.5-raspy-vocal-and-instrumental-5-LoRAs` | 2 files | `(ace-server)` |
| `adapters/roca-voc-06-inst-14-2b/` | 0.18 | HF `DisturbingTheField/ACE-Step-v1.5-raspy-vocal-and-instrumental-5-LoRAs` | 2 files | `(ace-server)` |
| `adapters/roca-voc-14-inst-06-2b/` | 0.18 | HF `DisturbingTheField/ACE-Step-v1.5-raspy-vocal-and-instrumental-5-LoRAs` | 2 files | `(ace-server)` |
| `adapters/roti-acoustic-2b/` | 0.09 | HF `ryanontheinside/acoustic-acestep1.5-v1` | 2 files | `(ace-server)` |
| `adapters/roti-acoustic-xl/` | 0.17 | HF `ryanontheinside/acoustic-acestep1.5-xl-v1` | 2 files | `(ace-server)` |
| `adapters/roti-alternative-2b/` | 0.09 | HF `ryanontheinside/alternative-acestep1.5-v1` | 2 files | `(ace-server)` |
| `adapters/roti-alternative-rock-2b/` | 0.09 | HF `ryanontheinside/alternative_rock-acestep1.5-v1` | 2 files | `(ace-server)` |
| `adapters/roti-alternative-rock-xl/` | 0.17 | HF `ryanontheinside/alternative_rock-acestep1.5-xl-v1` | 2 files | `(ace-server)` |
| `adapters/roti-alternative-xl/` | 0.17 | HF `ryanontheinside/alternative-acestep1.5-xl-v1` | 2 files | `(ace-server)` |
| `adapters/roti-ambient-2b/` | 0.09 | HF `ryanontheinside/ambient-acestep1.5-v1` | 2 files | `(ace-server)` |
| `adapters/roti-ambient-xl/` | 0.17 | HF `ryanontheinside/ambient-acestep1.5-xl-v1` | 2 files | `(ace-server)` |
| `adapters/roti-deep-house-2b/` | 0.09 | HF `ryanontheinside/deep_house-acestep1.5-v1` | 2 files | `(ace-server)` |
| `adapters/roti-deep-house-xl/` | 0.17 | HF `ryanontheinside/deep_house-acestep1.5-xl-v1` | 2 files | `(ace-server)` |
| `adapters/roti-dream-pop-2b/` | 0.09 | HF `ryanontheinside/dream_pop-acestep1.5-v1` | 2 files | `(ace-server)` |
| `adapters/roti-dream-pop-xl/` | 0.17 | HF `ryanontheinside/dream_pop-acestep1.5-xl-v1` | 2 files | `(ace-server)` |
| `adapters/roti-dubstep-2b/` | 0.09 | HF `ryanontheinside/dubstep-acestep1.5-v1` | 2 files | `(ace-server)` |
| `adapters/roti-dubstep-xl/` | 0.17 | HF `ryanontheinside/dubstep-acestep1.5-xl-v1` | 2 files | `(ace-server)` |
| `adapters/roti-edm-2b/` | 0.09 | HF `ryanontheinside/edm-acestep1.5-v1` | 2 files | `(ace-server)` |
| `adapters/roti-edm-xl/` | 0.17 | HF `ryanontheinside/edm-acestep1.5-xl-v1` | 2 files | `(ace-server)` |
| `adapters/roti-electronic-2b/` | 0.09 | HF `ryanontheinside/electronic-acestep1.5-v1` | 2 files | `(ace-server)` |
| `adapters/roti-electronic-xl/` | 0.17 | HF `ryanontheinside/electronic-acestep1.5-xl-v1` | 2 files | `(ace-server)` |
| `adapters/roti-electropop-2b/` | 0.09 | HF `ryanontheinside/electropop-acestep1.5-v1` | 2 files | `(ace-server)` |
| `adapters/roti-electropop-xl/` | 0.17 | HF `ryanontheinside/electropop-acestep1.5-xl-v1` | 2 files | `(ace-server)` |
| `adapters/roti-emo-2b/` | 0.09 | HF `ryanontheinside/emo-acestep1.5-v1` | 2 files | `(ace-server)` |
| `adapters/roti-emo-xl/` | 0.17 | HF `ryanontheinside/emo-acestep1.5-xl-v1` | 2 files | `(ace-server)` |
| `adapters/roti-experimental-2b/` | 0.09 | HF `ryanontheinside/experimental-acestep1.5-v1` | 2 files | `(ace-server)` |
| `adapters/roti-experimental-xl/` | 0.17 | HF `ryanontheinside/experimental-acestep1.5-xl-v1` | 2 files | `(ace-server)` |
| `adapters/roti-folk-2b/` | 0.09 | HF `ryanontheinside/folk-acestep1.5-v1` | 2 files | `(ace-server)` |
| `adapters/roti-folk-xl/` | 0.17 | HF `ryanontheinside/folk-acestep1.5-xl-v1` | 2 files | `(ace-server)` |
| `adapters/roti-funk-2b/` | 0.09 | HF `ryanontheinside/funk-acestep1.5-v1` | 2 files | `(ace-server)` |
| `adapters/roti-funk-xl/` | 0.17 | HF `ryanontheinside/funk-acestep1.5-xl-v1` | 2 files | `(ace-server)` |
| `adapters/roti-future-bass-2b/` | 0.09 | HF `ryanontheinside/future_bass-acestep1.5-v1` | 2 files | `(ace-server)` |
| `adapters/roti-future-bass-xl/` | 0.17 | HF `ryanontheinside/future_bass-acestep1.5-xl-v1` | 2 files | `(ace-server)` |
| `adapters/roti-grunge-2b/` | 0.09 | HF `ryanontheinside/grunge-acestep1.5-v1` | 2 files | `(ace-server)` |
| `adapters/roti-grunge-xl/` | 0.17 | HF `ryanontheinside/grunge-acestep1.5-xl-v1` | 2 files | `(ace-server)` |
| `adapters/roti-hip-hop-2b/` | 0.09 | HF `ryanontheinside/hip_hop-acestep1.5-v1` | 2 files | `(ace-server)` |
| `adapters/roti-hip-hop-xl/` | 0.17 | HF `ryanontheinside/hip_hop-acestep1.5-xl-v1` | 2 files | `(ace-server)` |
| `adapters/roti-house-2b/` | 0.09 | HF `ryanontheinside/house-acestep1.5-v1` | 2 files | `(ace-server)` |
| `adapters/roti-house-xl/` | 0.17 | HF `ryanontheinside/house-acestep1.5-xl-v1` | 2 files | `(ace-server)` |
| `adapters/roti-indie-2b/` | 0.09 | HF `ryanontheinside/indie-acestep1.5-v1` | 2 files | `(ace-server)` |
| `adapters/roti-indie-rock-2b/` | 0.09 | HF `ryanontheinside/indie_rock-acestep1.5-v1` | 2 files | `(ace-server)` |
| `adapters/roti-indie-rock-xl/` | 0.17 | HF `ryanontheinside/indie_rock-acestep1.5-xl-v1` | 2 files | `(ace-server)` |
| `adapters/roti-indie-xl/` | 0.17 | HF `ryanontheinside/indie-acestep1.5-xl-v1` | 2 files | `(ace-server)` |
| `adapters/roti-industrial-2b/` | 0.09 | HF `ryanontheinside/industrial-acestep1.5-v1` | 2 files | `(ace-server)` |
| `adapters/roti-industrial-xl/` | 0.17 | HF `ryanontheinside/industrial-acestep1.5-xl-v1` | 2 files | `(ace-server)` |
| `adapters/roti-j-pop-2b/` | 0.09 | HF `ryanontheinside/j_pop-acestep1.5-v1` | 2 files | `(ace-server)` |
| `adapters/roti-j-pop-xl/` | 0.17 | HF `ryanontheinside/j_pop-acestep1.5-xl-v1` | 2 files | `(ace-server)` |
| `adapters/roti-jazz-2b/` | 0.09 | HF `ryanontheinside/jazz-acestep1.5-v1` | 2 files | `(ace-server)` |
| `adapters/roti-jazz-xl/` | 0.17 | HF `ryanontheinside/jazz-acestep1.5-xl-v1` | 2 files | `(ace-server)` |
| `adapters/roti-lo-fi-2b/` | 0.09 | HF `ryanontheinside/lo_fi-acestep1.5-v1` | 2 files | `(ace-server)` |
| `adapters/roti-lo-fi-xl/` | 0.17 | HF `ryanontheinside/lo_fi-acestep1.5-xl-v1` | 2 files | `(ace-server)` |
| `adapters/roti-metal-2b/` | 0.09 | HF `ryanontheinside/metal-acestep1.5-v1` | 2 files | `(ace-server)` |
| `adapters/roti-metal-xl/` | 0.17 | HF `ryanontheinside/metal-acestep1.5-xl-v1` | 2 files | `(ace-server)` |
| `adapters/roti-metalcore-2b/` | 0.09 | HF `ryanontheinside/metalcore-acestep1.5-v1` | 2 files | `(ace-server)` |
| `adapters/roti-metalcore-xl/` | 0.17 | HF `ryanontheinside/metalcore-acestep1.5-xl-v1` | 2 files | `(ace-server)` |
| `adapters/roti-phonk-2b/` | 0.09 | HF `ryanontheinside/phonk-acestep1.5-v1` | 2 files | `(ace-server)` |
| `adapters/roti-phonk-xl/` | 0.17 | HF `ryanontheinside/phonk-acestep1.5-xl-v1` | 2 files | `(ace-server)` |
| `adapters/roti-pop-2b/` | 0.09 | HF `ryanontheinside/pop-acestep1.5-v1` | 2 files | `(ace-server)` |
| `adapters/roti-pop-xl/` | 0.17 | HF `ryanontheinside/pop-acestep1.5-xl-v1` | 2 files | `(ace-server)` |
| `adapters/roti-post-punk-2b/` | 0.09 | HF `ryanontheinside/post_punk-acestep1.5-v1` | 2 files | `(ace-server)` |
| `adapters/roti-post-punk-xl/` | 0.17 | HF `ryanontheinside/post_punk-acestep1.5-xl-v1` | 2 files | `(ace-server)` |
| `adapters/roti-progressive-rock-2b/` | 0.09 | HF `ryanontheinside/progressive_rock-acestep1.5-v1` | 2 files | `(ace-server)` |
| `adapters/roti-progressive-rock-xl/` | 0.17 | HF `ryanontheinside/progressive_rock-acestep1.5-xl-v1` | 2 files | `(ace-server)` |
| `adapters/roti-psychedelic-rock-2b/` | 0.09 | HF `ryanontheinside/psychedelic_rock-acestep1.5-v1` | 2 files | `(ace-server)` |
| `adapters/roti-psychedelic-rock-xl/` | 0.17 | HF `ryanontheinside/psychedelic_rock-acestep1.5-xl-v1` | 2 files | `(ace-server)` |
| `adapters/roti-punk-2b/` | 0.09 | HF `ryanontheinside/punk-acestep1.5-v1` | 2 files | `(ace-server)` |
| `adapters/roti-punk-xl/` | 0.17 | HF `ryanontheinside/punk-acestep1.5-xl-v1` | 2 files | `(ace-server)` |
| `adapters/roti-r-b-2b/` | 0.09 | HF `ryanontheinside/r_b-acestep1.5-v1` | 2 files | `(ace-server)` |
| `adapters/roti-r-b-xl/` | 0.17 | HF `ryanontheinside/r_b-acestep1.5-xl-v1` | 2 files | `(ace-server)` |
| `adapters/roti-rap-2b/` | 0.09 | HF `ryanontheinside/rap-acestep1.5-v1` | 2 files | `(ace-server)` |
| `adapters/roti-rap-xl/` | 0.17 | HF `ryanontheinside/rap-acestep1.5-xl-v1` | 2 files | `(ace-server)` |
| `adapters/roti-rock-2b/` | 0.09 | HF `ryanontheinside/rock-acestep1.5-v1` | 2 files | `(ace-server)` |
| `adapters/roti-rock-xl/` | 0.17 | HF `ryanontheinside/rock-acestep1.5-xl-v1` | 2 files | `(ace-server)` |
| `adapters/roti-shoegaze-2b/` | 0.09 | HF `ryanontheinside/shoegaze-acestep1.5-v1` | 2 files | `(ace-server)` |
| `adapters/roti-shoegaze-xl/` | 0.17 | HF `ryanontheinside/shoegaze-acestep1.5-xl-v1` | 2 files | `(ace-server)` |
| `adapters/roti-synth-pop-2b/` | 0.09 | HF `ryanontheinside/synth_pop-acestep1.5-v1` | 2 files | `(ace-server)` |
| `adapters/roti-synth-pop-xl/` | 0.17 | HF `ryanontheinside/synth_pop-acestep1.5-xl-v1` | 2 files | `(ace-server)` |
| `adapters/roti-synthwave-2b/` | 0.09 | HF `ryanontheinside/synthwave-acestep1.5-v1` | 2 files | `(ace-server)` |
| `adapters/roti-synthwave-xl/` | 0.17 | HF `ryanontheinside/synthwave-acestep1.5-xl-v1` | 2 files | `(ace-server)` |
| `adapters/roti-techno-2b/` | 0.09 | HF `ryanontheinside/techno-acestep1.5-v1` | 2 files | `(ace-server)` |
| `adapters/roti-techno-xl/` | 0.17 | HF `ryanontheinside/techno-acestep1.5-xl-v1` | 2 files | `(ace-server)` |
| `adapters/roti-trap-2b/` | 0.09 | HF `ryanontheinside/trap-acestep1.5-v1` | 2 files | `(ace-server)` |
| `adapters/roti-trap-xl/` | 0.17 | HF `ryanontheinside/trap-acestep1.5-xl-v1` | 2 files | `(ace-server)` |
| `demucs/torch/hub/checkpoints/04573f0d-f3cf25b2.th` | 0.08 | auto: downloaded by demucs at first use |  | `audio-tracce` |
| `demucs/torch/hub/checkpoints/5c90dfd2-34c22ccb.th` | 0.05 | auto: downloaded by demucs at first use |  | `audio-tracce` |
| `demucs/torch/hub/checkpoints/92cfc3b6-ef3bcb9c.th` | 0.08 | auto: downloaded by demucs at first use |  | `audio-tracce` |
| `demucs/torch/hub/checkpoints/955717e8-8726e21a.th` | 0.08 | auto: downloaded by demucs at first use |  | `audio-tracce` |
| `demucs/torch/hub/checkpoints/d12395a8-e57c48e6.th` | 0.08 | auto: downloaded by demucs at first use |  | `audio-tracce` |
| `demucs/torch/hub/checkpoints/f7e0c4bc-ba3fe64a.th` | 0.08 | auto: downloaded by demucs at first use |  | `audio-tracce` |
| `magenta-rt3/magenta-rt3-base-q8_0.gguf` | 3.59 | HF `audio-cpp/Magenta-RealTime-3-GGUF` | a2446c79d8da… | `audio-magenta-rt3` |
| `midashenglm-gen/midashenglm-gen-q8_0.gguf` | 3.38 | HF `audio-cpp/audio.cpp-gguf` |  | `audio-midasheng` |
| `moss-soundeffect-v2/moss-soundeffect-v2-q8_0.gguf` | 4.00 | HF `audio-cpp/audio.cpp-gguf` |  | `audio-moss-sfx` |
| `sa3/stable-audio-3-medium-conditioner-v1.0-F32.gguf` | 0.00 | ? |  | `audio-sa3-medium`, `audio-sa3-music`, `audio-sa3-sfx` |
| `sa3/stable-audio-3-medium-dit-1.5B-v1.0-F16.gguf` | 2.91 | ? |  | `audio-sa3-medium`, `audio-sa3-music`, `audio-sa3-sfx` |
| `sa3/stable-audio-3-medium-same-l-v1.0-F32.gguf` | 3.41 | ? |  | `audio-sa3-medium`, `audio-sa3-music`, `audio-sa3-sfx` |
| `sa3/stable-audio-3-small-music-conditioner-v1.0-F32.gguf` | 0.00 | HF `thepatch/stable-audio-3-small-music-GGUF` |  | `audio-sa3-medium`, `audio-sa3-music`, `audio-sa3-sfx` |
| `sa3/stable-audio-3-small-music-dit-0.5B-v1.0-F16.gguf` | 0.92 | HF `thepatch/stable-audio-3-small-music-GGUF` |  | `audio-sa3-medium`, `audio-sa3-music`, `audio-sa3-sfx` |
| `sa3/stable-audio-3-small-music-same-s-v1.0-F32.gguf` | 0.43 | HF `thepatch/stable-audio-3-small-music-GGUF` |  | `audio-sa3-medium`, `audio-sa3-music`, `audio-sa3-sfx` |
| `sa3/stable-audio-3-small-sfx-conditioner-v1.0-F32.gguf` | 0.00 | HF `thepatch/stable-audio-3-small-sfx-GGUF` |  | `audio-sa3-medium`, `audio-sa3-music`, `audio-sa3-sfx` |
| `sa3/stable-audio-3-small-sfx-dit-0.5B-v1.0-F16.gguf` | 0.92 | HF `thepatch/stable-audio-3-small-sfx-GGUF` |  | `audio-sa3-medium`, `audio-sa3-music`, `audio-sa3-sfx` |
| `sa3/stable-audio-3-small-sfx-same-s-v1.0-F32.gguf` | 0.43 | HF `thepatch/stable-audio-3-small-sfx-GGUF` |  | `audio-sa3-medium`, `audio-sa3-music`, `audio-sa3-sfx` |
| `sa3/t5gemma-b-b-ul2-encoder-0.3B-v1.0-F16.gguf` | 0.56 | HF `thepatch/t5gemma-b-b-ul2-GGUF` |  | `audio-sa3-medium`, `audio-sa3-music`, `audio-sa3-sfx` |
| `sa3/t5gemma-b-b-ul2-v1.0-vocab.gguf` | 0.01 | HF `thepatch/t5gemma-b-b-ul2-GGUF` |  | `audio-sa3-medium`, `audio-sa3-music`, `audio-sa3-sfx` |

## Voice (TTS)

| File (under `/srv/modelli/voce`) | GB | Origin | sha256 | Used by (llama-swap entries) |
| --- | ---: | --- | --- | --- |
| `KittenTTS-GGUF/kitten-tts-2-mini-f32.gguf` | 0.39 | ? |  | `(voice service)` |
| `Kokoro-82M-GGUF/kokoro-82m-q8_0.gguf` | 0.19 | ? |  | `(voice service)` |
| `Libra-TTS-GGUF/libra-tts-q8_0.gguf` | 0.76 | ? |  | `(voice service)` |
| `Reverb-TTS-GGUF/reverb-tts-q8_0.gguf` | 0.88 | HF `JRufer/Reverb-TTS-GGUF` |  | `(voice service)` |
| `canora-italian/canora-italian.pth` | 0.33 | ? |  | `(voice service)` |
| `canora-italian/config.json` | 0.00 | ? |  | `(voice service)` |
| `canora-italian/g2p_it.py` | 0.00 | ? |  | `(voice service)` |
| `canora-italian/voices/giulia.pt` | 0.00 | ? |  | `(voice service)` |
| `piper/it/it_IT/paola/medium/it_IT-paola-medium.onnx` | 0.06 | HF `rhasspy/piper-voices` |  | `(voice service)` |
| `piper/it/it_IT/paola/medium/it_IT-paola-medium.onnx.json` | 0.00 | HF `rhasspy/piper-voices` |  | `(voice service)` |
| `piper/it/it_IT/riccardo/x_low/it_IT-riccardo-x_low.onnx` | 0.03 | HF `rhasspy/piper-voices` |  | `(voice service)` |
| `piper/it/it_IT/riccardo/x_low/it_IT-riccardo-x_low.onnx.json` | 0.00 | HF `rhasspy/piper-voices` |  | `(voice service)` |
| `piper/it/it_IT/serena/medium/it_IT-serena-medium.onnx` | 0.06 | HF `rhasspy/piper-voices` |  | `(voice service)` |
| `piper/it/it_IT/serena/medium/it_IT-serena-medium.onnx.json` | 0.00 | HF `rhasspy/piper-voices` |  | `(voice service)` |

## Dictation (speech to text)

| File (under `/srv/modelli/trascrizione`) | GB | Origin | sha256 | Used by (llama-swap entries) |
| --- | ---: | --- | --- | --- |
| `Cohere-Transcribe-2-GGUF/cohere-transcribe-2.0-nano-q8_0.gguf` | 0.54 | ? |  | `(transcription service)` |
| `Fluid-Speech-Pro-Clean-GGUF/fluid-speech-pro-clean-q8_0.gguf` | 0.92 | ? |  | `(transcription service)` |
| `Fluid-Speech-Pro-GGUF/fluid-speech-pro-q8_0.gguf` | 0.92 | ? |  | `(transcription service)` |
