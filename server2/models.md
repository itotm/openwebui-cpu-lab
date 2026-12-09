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
  `(voice service)` for text-to-speech; `(source of a local conversion)` = downloaded only to be converted.
- LoRA adapters of the songs are shown as one row per kind.

## Download

```sh
cd ~/.local/share/ai
python3 bin/scarica-manifest.py --anche-incerti bin/manifest-modelli.tsv     # resumes, checks sha256, skips what is there
bin/converti-q8.sh                                                           # the local conversions below
```

## Converted or modified locally

| Result | Made from | How |
| --- | --- | --- |
| `immagini/mage-flow-turbo/mage_flow_turbo-Q8_0.gguf`, `mage_flow_edit_turbo-Q8_0.gguf`, `immagini/qwen-image-2.1-turbo/qwen_image_2.1_turbo-Q8_0.gguf`, `immagini/anima/anima-turbo-v1.2b-Q8_0.gguf`, `immagini/anima-finetune/one-obsession-anima-v5-Q8_0.gguf` | the published bf16 safetensors (rows marked "source of a local conversion") | `sd-cli -M convert --type q8_0`, run by [converti-q8.sh](scripts/converti-q8.sh); the source can be deleted afterwards |
| `immagini/lora/minimax_h3_pdmd_2nfe_comfyui.safetensors` | the published MiniMax-H3 2-step LoRA | the text `alpha` in the safetensors metadata is moved to `alpha_nota` by [correggi-lora-metadati.py](scripts/correggi-lora-metadati.py) (sd.cpp rejects the published header); size and sha256 change |
| `immagini/iris/iris-3b-turbo.safetensors` | the file published by speridlabs | renamed only |
| LUSTIFY, RealVisXL, WAI-Illustrious, RealArchvis (SDXL) | the published safetensors | no file: used as published (16 bit) |

<!-- generated; files: 233, total 406 GB -->

## Chat and language models

| File (under `/srv/modelli/llm`) | GB | Origin | sha256 | Used by (llama-swap entries) |
| --- | ---: | --- | --- | --- |
| `embeddinggemma-2/embeddinggemma-2-Q8_0.gguf` | 0.31 | HF `unsloth/embeddinggemma-2-GGUF` | 6f1bd4ac6c5d… | `embeddinggemma-2` |
| `gemma-4-26b-a4b-qat/gemma-4-26B-A4B-it-qat-UD-Q4_K_XL.gguf` | 14.25 | HF `unsloth/gemma-4-26B-A4B-it-qat-GGUF` | a7c5bc715f5f… | `gemma-4-26b-a4b` |
| `gemma-4-26b-a4b-qat/mmproj-F16.gguf` | 1.19 | HF `unsloth/gemma-4-26B-A4B-it-qat-GGUF` | d00f211a7d4f… | `gemma-4-26b-a4b` |
| `gemma-4-26b-a4b-qat/mtp-gemma-4-26B-A4B-it-Q4_0.gguf` | 0.25 | HF `unsloth/gemma-4-26B-A4B-it-qat-GGUF` | 7272d97595f0… | `gemma-4-26b-a4b` |
| `hy-mt2/Hy-MT2-7B-UD-Q4_K_XL.gguf` | 4.78 | HF `unsloth/Hy-MT2-7B-GGUF` | 623ad21017d4… | `hy-mt2-7b` |
| `inkling-2-mini/Inkling-2-Mini-IQ4_NL.gguf` | 17.63 | HF `ggml-org/Inkling-2-Mini-GGUF` | cbdf3fa9dc50… | `inkling-2-mini` |
| `inkling-2-mini/mmproj-Inkling-2-Mini-Q8_0.gguf` | 0.35 | HF `ggml-org/Inkling-2-Mini-GGUF` | 233287272ec5… | `inkling-2-mini` |
| `lfm2.5-8b-a1b/LFM2.5-8B-A1B-UD-Q4_K_XL.gguf` | 5.35 | HF `unsloth/LFM2.5-8B-A1B-GGUF` | ee7c5e925a04… | `lfm2.5-8b-a1b-compiti` |
| `qwen3.6-35b-a3b-abliterated-mtp/Huihui-Qwen3.6-35B-A3B-abliterated-ggml-model-Q4_K.gguf` | 21.71 | HF `huihui-ai/Huihui-Qwen3.6-35B-A3B-abliterated-MTP-GGUF` | 63b75afb4b68… | `qwen3.6-35b-a3b-abliterated` |
| `qwen3.6-35b-a3b-abliterated-mtp/Huihui-Qwen3.6-35B-A3B-abliterated.mmproj-f16.gguf` | 0.90 | HF `mradermacher/Huihui-Qwen3.6-35B-A3B-abliterated-GGUF` | 284a01871fea… | `qwen3.6-35b-a3b-abliterated` |
| `qwen3.6-35b-a3b-mtp/Qwen3.6-35B-A3B-UD-Q4_K_XL.gguf` | 22.85 | HF `unsloth/Qwen3.6-35B-A3B-MTP-GGUF` | 55983c5a75a1… | `qwen3.6-35b-a3b`, `qwen3.6-35b-a3b-documenti` |
| `qwen3.6-35b-a3b-mtp/mmproj-F16.gguf` | 0.90 | HF `unsloth/Qwen3.6-35B-A3B-MTP-GGUF` | 71f3cbc1f7cc… | `qwen3.6-35b-a3b`, `qwen3.6-35b-a3b-documenti` |
| `qwen4-35b-a3b/Qwen4-35B-A3B-ik_llama-IQ4_KS.gguf` | 43.01 | HF `ji-farthing/Qwen4-35B-A3B-ik-llama-GGUF` | bec987b852e3… | `qwen4-35b-a3b` |
| `qwen4-35b-a3b/mmproj-F16.gguf` | 0.90 | HF `unsloth/Qwen4-35B-A3B-GGUF` | 3805de49141d… | `qwen4-35b-a3b` |

## Images

| File (under `/srv/modelli/immagini`) | GB | Origin | sha256 | Used by (llama-swap entries) |
| --- | ---: | --- | --- | --- |
| `anima-finetune/one-obsession-anima-v5-Q8_0.gguf` |  | local: converted or derived |  | `img-one-obsession-anima` |
| `anima-finetune/one-obsession-anima-v5.safetensors` |  | Civitai modelVersion 3443487 | fa070a789383… | `(source of a local conversion)` |
| `anima/anima-turbo-v1.1-Q8_0.gguf` | 2.24 | HF `vanes430/Anima-Turbo-V1.1-GGUF` | 74d6c9251f34… | `img-anima-turbo` |
| `anima/anima-turbo-v1.2b-Q8_0.gguf` |  | local: converted or derived |  | `img-anima-turbo-12b` |
| `anima/anima-turbo-v1.2b.safetensors` | 4.18 | HF `circlestone-labs/Anima` | 15e47432107d… | `(source of a local conversion)` |
| `anima/qwen_3_06b_base.safetensors` | 1.19 | HF `circlestone-labs/Anima` | cd2a512003e2… | `img-anima-turbo`, `img-anima-turbo-12b`, `img-one-obsession-anima` |
| `anima/qwen_image_vae.safetensors` | 0.25 | HF `circlestone-labs/Anima` | a70580f0213e… | `img-anima-turbo`, `img-anima-turbo-12b`, `img-one-obsession-anima` |
| `ernie-image-turbo/Ministral-3-3B-Instruct-2512-Q8_0.gguf` | 3.65 | HF `unsloth/Ministral-3-3B-Instruct-2512-GGUF` | 920163471715… | `img-ernie-image-turbo` |
| `ernie-image-turbo/ernie-image-turbo-Q8_0.gguf` | 8.69 | HF `unsloth/ERNIE-Image-Turbo-GGUF` | c90af9c9a2cf… | `img-ernie-image-turbo` |
| `flux2-klein-4b/Qwen3-4B-Q8_0.gguf` | 4.28 | HF `unsloth/Qwen3-4B-GGUF` | eed555233267… | `img-flux2-klein-4b`, `img-flux2-klein-4b-tae` |
| `flux2-klein-4b/flux-2-klein-4b-Q4_0.gguf` | 2.46 | HF `unsloth/FLUX.2-klein-4B-GGUF` | d7d4c306c1ad… | `img-flux2-klein-4b`, `img-flux2-klein-4b-tae` |
| `flux2-klein-4b/flux2-vae.safetensors` | 0.34 | HF `Comfy-Org/Flux-2-Klein-4B` | 868fe7b343cc… | `img-ernie-image-turbo`, `img-flux2-klein-4b`, `img-flux2-klein-9b`, `img-ideogram-4` |
| `flux2-klein-9b/Qwen3-8B-Q8_0.gguf` | 8.71 | HF `unsloth/Qwen3-8B-GGUF` | 0cfbf745760f… | `img-flux2-klein-9b`, `img-flux2-klein-9b-tae` |
| `flux2-klein-9b/flux-2-klein-9b-Q8_0.gguf` | 9.98 | HF `leejet/FLUX.2-klein-9B-GGUF` | 67ca777c7aa2… | `img-flux2-klein-9b`, `img-flux2-klein-9b-tae` |
| `ideogram-4/ideogram4-Q4_0.gguf` | 5.64 | HF `leejet/ideogram-4-GGUF` | 08431d93824e… | `img-ideogram-4` |
| `iris/iris-3b-turbo.safetensors` | 5.98 | HF `speridlabs/iris-3b` | 7148dbba3117… | `img-iris-3b-turbo` |
| `lora/anima-greg-rutkowski-style.safetensors` | 0.14 | HF `circlestone-labs/Anima-Official-LoRAs` | 3251ae0bf277… | `img-anima-turbo-12b` (Dipinto fantasy epico) |
| `lora/anima_painterly_v2.safetensors` |  | Civitai modelVersion 2955844 | 4cf69120fe0a… | `img-anima-turbo-12b` (Pittura a olio) |
| `lora/anima_urasawa_manga.safetensors` |  | Civitai modelVersion 3445857 | b9b696306262… | `img-anima-turbo-12b` (Manga in bianco e nero) |
| `lora/dmd2_sdxl_4step_lora_fp16.safetensors` | 0.39 | HF `tianweiy/DMD2` | b3d9173815a4… | `img-wai-illustrious`, `img-wai-illustrious` (Cartone animato classico), `img-wai-illustrious` (Pixel art) |
| `lora/ideogram_4_turbotime_v1.safetensors` | 0.85 | HF `ostris/ideogram_4_turbotime_lora` | e44a95e54b41… | `img-ideogram-4` |
| `lora/il_disney_animation.safetensors` |  | Civitai modelVersion 1416874 | 2764b11c4e03… | `img-wai-illustrious` (Cartone animato classico) |
| `lora/il_pixel_art.safetensors` |  | Civitai modelVersion 1352325 | b568a22e427b… | `img-wai-illustrious` (Pixel art) |
| `lora/klein4b_anatomy_fixer.safetensors` |  | Civitai modelVersion 2617474 | e035a00e6679… | `img-flux2-klein-4b` (Ritratto in studio) |
| `lora/klein4b_ars_watercolor.safetensors` |  | Civitai modelVersion 2761149 | 59689b5e28d9… | `img-flux2-klein-4b` (Acquerello) |
| `lora/klein4b_realistic_skin_face.safetensors` |  | Civitai modelVersion 3108164 | 4510bb289527… | `img-flux2-klein-4b` (Ritratto in studio) |
| `lora/klein9b_painterly_fantasy.safetensors` |  | Civitai modelVersion 2922113 | f723989d6af3… | `img-flux2-klein-9b` (Illustrazione fantasy) |
| `lora/klein9b_tintin_comic.safetensors` |  | Civitai modelVersion 2826724 | af3e9113a4b6… | `img-flux2-klein-9b` (Fumetto belga alla Tintin) |
| `lora/klein9b_tuniques_bleues.safetensors` |  | Civitai modelVersion 2848288 | c9a6388eca8a… | `img-flux2-klein-9b` (Fumetto francese) |
| `lora/lenovo_ultrareal_zit.safetensors` | 0.09 | HF `Danrisi/Lenovo_UltraReal_Z_Image` | b77465f098a6… | `img-z-image-turbo` (Foto realistica) |
| `lora/minimax_h3_pdmd_2nfe_comfyui.safetensors` | 1.96 | HF `akhaliq/minimax-h3-image-pdmd-2step` | 5feaeef13df3… | `img-minimax-h3-2passi` |
| `lora/moss_sft_4step_rank_64_lora.safetensors` | 0.59 | HF `lvladikov/MOSS-SFT-Distill-4step-LoRA` | 34fc05f0add5… | `img-moss-image` |
| `lora/technically_color_zit.safetensors` | 0.26 | HF `renderartist/Technically-Color-Z-Image-Turbo` | 650539cfed33… | `img-z-image-turbo` (Film Technicolor) |
| `lora/zit_35mm_photo.safetensors` |  | Civitai modelVersion 2466153 | 677e30c53f29… | `img-z-image-turbo` (Foto su pellicola 35mm) |
| `lora/zit_cinematic_shot.safetensors` |  | Civitai modelVersion 2454927 | aad0ac36297d… | `img-z-image-turbo` (Scena da film) |
| `lora/zit_definitive_disney.safetensors` |  | Civitai modelVersion 2494747 | 21ecc12dcd18… | `img-z-image-turbo` (Animazione 3D) |
| `lora/zit_hugo_pratt.safetensors` |  | Civitai modelVersion 2502684 | 6007ed3c83e1… | `img-z-image-turbo` (Fumetto alla Pratt) |
| `lora/zit_milo_manara.safetensors` |  | Civitai modelVersion 2587122 | 7945d479f26f… | `img-z-image-turbo` (Fumetto alla Manara) |
| `lora/zit_retro_vintage_comics.safetensors` |  | Civitai modelVersion 2550274 | 10556fae3427… | `img-z-image-turbo` (Fumetto americano vintage) |
| `lustify-endgame-dmd2/lustifySDXLNSFW_endgameDMD2.safetensors` | 6.94 | HF `vvv111/lustifySDXLNSFW_endgameDMD2` | d65072108837… | `img-lustify-endgame`, `img-lustify-endgame-tae` |
| `mage-flow-turbo/Qwen3VL-4B-Instruct-Q8_0.gguf` | 4.28 | HF `Qwen/Qwen3-VL-4B-Instruct-GGUF` | 054721f478bc… | `img-iris-3b-turbo`, `img-mage-flow-edit`, `img-mage-flow-turbo` |
| `mage-flow-turbo/mage_flow_edit_turbo-Q8_0.gguf` |  | local: converted or derived |  | `img-mage-flow-edit` |
| `mage-flow-turbo/mage_flow_edit_turbo_bf16.safetensors` | 8.23 | HF `Comfy-Org/Mage-Flow` | 29c3726ecd64… | `(source of a local conversion)` |
| `mage-flow-turbo/mage_flow_turbo-Q8_0.gguf` |  | local: converted or derived |  | `img-mage-flow-turbo` |
| `mage-flow-turbo/mage_flow_turbo_bf16.safetensors` | 8.23 | HF `Comfy-Org/Mage-Flow` | 6df47df3d7ef… | `(source of a local conversion)` |
| `mage-flow-turbo/mage_flow_vae_bf16.safetensors` | 0.35 | HF `Comfy-Org/Mage-Flow` | 34e076dc1e8a… | `img-mage-flow-edit`, `img-mage-flow-turbo` |
| `mage-flow-turbo/mmproj-Qwen3VL-4B-Instruct-F16.gguf` | 0.84 | HF `Qwen/Qwen3-VL-4B-Instruct-GGUF` | 256f3a43bd42… | `img-mage-flow-edit` |
| `ming-image/Ming-Image-0.2-Design-Q8_0.gguf` | 7.22 | HF `realrebelai/Ming-Image-Design-0.2_GGUFs` | 5c892e08dacd… | `img-ming-image` |
| `ming-image/Ming-Image-0.2-Ling-Mini-2.0-Q3_K_M.gguf` | 9.69 | HF `Abiray/Ming-Image-0.2-Design-GGUF` | 021e02f2b967… | `img-ming-image` |
| `ming-image/ming_image_vae_bf16.safetensors` | 0.25 | HF `Comfy-Org/Ming-Image` | 7f5bed402dc8… | `img-ming-image` |
| `ming-image/tokenizer.json` | 0.01 | HF `inclusionAI/Ming-Image-0.1-Design` | e7ff01708d50… | `img-ming-image` |
| `minimax-h3-image/minimax_h3_image_pruned-UD-Q4_K_XL.gguf` | 13.61 | HF `unsloth/MiniMax-H3-Image-GGUF` | 90616d8cef7d… | `img-minimax-h3-2passi`, `img-minimax-h3-image` |
| `minimax-h3-image/minimax_h3_image_vae_fp16.safetensors` | 1.17 | HF `Comfy-Org/MiniMax-H3-Image` | d80e9c2e5cfc… | `img-minimax-h3-2passi`, `img-minimax-h3-image` |
| `moss-image/MOSS-Image-SFT-Q8_0.gguf` | 5.48 | HF `unsloth/MOSS-Image-SFT-GGUF` | f18beeb8c610… | `img-moss-image` |
| `moss-image/Qwen3.5-9B-Q4_K_M.gguf` | 5.68 | HF `unsloth/Qwen3.5-9B-GGUF` | 03b74727a860… | `img-moss-image` |
| `moss-image/flux2-vae-small.safetensors` | 0.25 | HF `unsloth/MOSS-Image-SFT-FP8` | c3bdf94dc67e… | `img-moss-image` |
| `moss-image/tokenizer.json` | 0.02 | HF `unsloth/MOSS-Image-SFT-FP8` | 06b9509352d2… | `img-moss-image` |
| `qwen-image-2.1-turbo/Qwen3VL-8B-Instruct-Q8_0.gguf` | 8.71 | HF `Qwen/Qwen3-VL-8B-Instruct-GGUF` | 0d264b394118… | `img-ideogram-4`, `img-qwen-image-2.1-texfix`, `img-qwen-image-2.1-turbo`, `img-qwen-image-2.1-turbo-tae` |
| `qwen-image-2.1-turbo/qwen_image_2.1_turbo-Q8_0.gguf` |  | local: converted or derived |  | `img-qwen-image-2.1-texfix`, `img-qwen-image-2.1-turbo`, `img-qwen-image-2.1-turbo-tae` |
| `qwen-image-2.1-turbo/qwen_image_2.1_turbo_bf16.safetensors` | 14.23 | HF `Comfy-Org/Qwen-Image-2.1` | 8b74237a7f50… | `(source of a local conversion)` |
| `qwen-image-2.1-turbo/qwen_image_2.1_vae_bf16.safetensors` | 0.68 | HF `Comfy-Org/Qwen-Image-2.1` | bb21f7473051… | `img-qwen-image-2.1-turbo` |
| `qwen-image-2.1-turbo/texture_fix_vae_for_qwen_image_2.1_bf16.safetensors` | 0.68 | HF `madebyollin/texture-fix-vae-for-qwen-image-2.1` | 36f56608b020… | `img-qwen-image-2.1-texfix` |
| `realarchvis-xl/RealArchvisXL_v3_Lightning.safetensors` |  | Civitai modelVersion 1450596 | c0c402bb3af0… | `img-realarchvis` |
| `realvisxl-v5-lightning/RealVisXL_V5.0_Lightning_fp16.safetensors` | 6.94 | HF `SG161222/RealVisXL_V5.0_Lightning` | fabcadd9330d… | `img-realvisxl-v5-lightning`, `img-realvisxl-v5-lightning-tae` |
| `seedvr2/seedvr2_3b_int8_convrot.safetensors` | 3.46 | HF `Comfy-Org/SeedVR2` | c3dec8bcc591… | `img-seedvr2` |
| `seedvr2/seedvr2_ema_vae_fp16.safetensors` | 0.50 | HF `Comfy-Org/SeedVR2` | 20678548f420… | `img-seedvr2` |
| `sfondo/BiRefNet_lite.onnx` | 0.22 | HF `onnx-community/BiRefNet_lite-ONNX` | 5600024376f5… | `img-sfondo` |
| `tae/taef1/diffusion_pytorch_model.safetensors` | 0.01 | HF `madebyollin/taef1` | 47a6c2bff850… | `img-z-image-turbo-nsfw-tae`, `img-z-image-turbo-tae` |
| `tae/taef2/taef2.safetensors` | 0.01 | HF `madebyollin/taef2` | 701d31c0ecbe… | `img-flux2-klein-4b-tae`, `img-flux2-klein-9b-tae` |
| `tae/taeqi2_1/taeqi2_1.safetensors` | 0.03 | HF `madebyollin/taeqi2_1` | 6578b31cc5e3… | `img-qwen-image-2.1-turbo-tae` |
| `tae/taesdxl/diffusion_pytorch_model.safetensors` | 0.01 | HF `madebyollin/taesdxl` | ff4824aca94d… | `img-lustify-endgame-tae`, `img-realvisxl-v5-lightning-tae` |
| `upscaler/4xNomos2_hq_mosr.pth` | 0.02 | HF `Phips/4xNomos2_hq_mosr` | c60dbfc7e6f7… | `img-upscale` |
| `upscaler/RealESRGAN_x4plus.pth` | 0.07 | [download](https://github.com/xinntao/Real-ESRGAN/releases/download/v0.1.0/RealESRGAN_x4plus.pth) | 4fa0d38905f7… | `img-upscale` |
| `wai-illustrious/waiIllustriousSDXL_v170.safetensors` |  | Civitai modelVersion 2883731 | f116b0c78ff4… | `img-wai-illustrious` |
| `z-image-turbo-nsfw/z_image_nsfw_v2-Q8_0.gguf` | 7.22 | HF `lesliemore/z-image-turbo-nsfw-v2-GGUF` | e5924b423618… | `img-z-image-turbo-nsfw`, `img-z-image-turbo-nsfw-tae` |
| `z-image-turbo/Qwen3-4B-Instruct-2507-Q8_0.gguf` | 4.28 | HF `unsloth/Qwen3-4B-Instruct-2507-GGUF` | 391c1e410fd9… | `img-z-image-turbo`, `img-z-image-turbo-nsfw`, `img-z-image-turbo-nsfw-tae`, `img-z-image-turbo-tae` |
| `z-image-turbo/ae.safetensors` | 0.34 | HF `Comfy-Org/Z-Image-Turbo` | afc8e28272cd… | `img-z-image-turbo`, `img-z-image-turbo-nsfw` |
| `z-image-turbo/z_image_turbo-Q8_0.gguf` | 6.58 | HF `leejet/Z-Image-Turbo-GGUF` | df1c5baa86d1… | `img-z-image-turbo`, `img-z-image-turbo-tae` |

## Images: shared encoders

| File (under `/srv/modelli/video`) | GB | Origin | sha256 | Used by (llama-swap entries) |
| --- | ---: | --- | --- | --- |
| `h3/p-h3-image_text_encoder_bf16.safetensors` | 9.14 | HF `PrunaAI/P-Image-OSS-Comfy` | ae0c83cb3520… | `img-minimax-h3-2passi`, `img-minimax-h3-image` |

## Music and sound

| File (under `/srv/modelli/musica`) | GB | Origin | sha256 | Used by (llama-swap entries) |
| --- | ---: | --- | --- | --- |
| `acestep/Qwen3-Embedding-0.6B-Q8_0.gguf` | 0.78 | HF `Serveurperso/ACE-Step-1.5-GGUF` | 972f23255e46… | `(ace-server)` |
| `acestep/acestep-5Hz-lm-1.7B-Q8_0.gguf` | 1.98 | HF `Serveurperso/ACE-Step-1.5-GGUF` | 726f99a82f05… | `(ace-server)` |
| `acestep/acestep-5Hz-lm-4B-Q6_K.gguf` | 3.44 | HF `Serveurperso/ACE-Step-1.5-GGUF` | d39b8b5070fa… | `(ace-server)` |
| `acestep/acestep-v15-base-Q4_K_M.gguf` | 1.45 | HF `Serveurperso/ACE-Step-1.5-GGUF` | 942ec6a7bc11… | `(ace-server)` |
| `acestep/acestep-v15-sft-Q4_K_M.gguf` | 1.45 | HF `Serveurperso/ACE-Step-1.5-GGUF` | 2531bb61b9e5… | `(ace-server)` |
| `acestep/acestep-v15-sft-Q8_0.gguf` | 2.55 | HF `Serveurperso/ACE-Step-1.5-GGUF` | 17f1984e48aa… | `(ace-server)` |
| `acestep/acestep-v15-sftturbo50-Q8_0.gguf` | 2.55 | HF `Serveurperso/ACE-Step-1.5-GGUF` | 3fab14cf0d8e… | `(ace-server)` |
| `acestep/acestep-v15-turbo-Q4_K_M.gguf` | 1.45 | HF `Serveurperso/ACE-Step-1.5-GGUF` | 55b4d8514850… | `(ace-server)` |
| `acestep/acestep-v15-turbo-Q8_0.gguf` | 2.55 | HF `Serveurperso/ACE-Step-1.5-GGUF` | 288f708a61cf… | `(ace-server)` |
| `acestep/acestep-v15-xl-base-Q4_K_M.gguf` | 2.99 | HF `Serveurperso/ACE-Step-1.5-GGUF` | 13b08ac84e0c… | `(ace-server)` |
| `acestep/acestep-v15-xl-sft-Q4_K_M.gguf` | 2.99 | HF `Serveurperso/ACE-Step-1.5-GGUF` | fa144d3ea8a8… | `(ace-server)` |
| `acestep/acestep-v15-xl-sft-Q8_0.gguf` | 5.31 | HF `Serveurperso/ACE-Step-1.5-GGUF` | d7b06fadab21… | `(ace-server)` |
| `acestep/acestep-v15-xl-sftturbo50-Q4_K_M.gguf` | 2.99 | HF `Serveurperso/ACE-Step-1.5-GGUF` | 7f7619d78037… | `(ace-server)` |
| `acestep/acestep-v15-xl-sftturbo50-Q8_0.gguf` | 5.31 | HF `Serveurperso/ACE-Step-1.5-GGUF` | ec6bef50f2ae… | `(ace-server)` |
| `acestep/acestep-v15-xl-turbo-Q4_K_M.gguf` | 2.99 | HF `Serveurperso/ACE-Step-1.5-GGUF` | 475e60e8644b… | `(ace-server)` |
| `acestep/acestep-v15-xl-turbo-Q8_0.gguf` | 5.31 | HF `Serveurperso/ACE-Step-1.5-GGUF` | 4f1044fb6463… | `(ace-server)` |
| `acestep/vae-BF16.gguf` | 0.34 | HF `Serveurperso/ACE-Step-1.5-GGUF` | 0599862ac5d1… | `(ace-server)` |
| `adapters/` (XL concept sliders) | 0.74 | HF `Xanthius/Ace-Step-1.5-XL-Concept-Sliders` | 19 files | `(ace-server)` |
| `adapters/` (genre LoRA) | 3.07 | 24 HF repositories (see models.tsv) | 72 files | `(ace-server)` |
| `magenta-rt2/magenta-rt2-base-q8_0.gguf` | 3.67 | HF `audio-cpp/Magenta-RealTime-2-GGUF` | 4b4068b02a2c… | `audio-magenta-rt2` |
| `midashenglm-gen/midashenglm-gen-q8_0.gguf` | 3.38 | HF `audio-cpp/audio.cpp-gguf` | 1b0ec63a3e1c… | `audio-midasheng` |
| `moss-soundeffect-v2/moss-soundeffect-v2-q8_0.gguf` | 4.00 | HF `audio-cpp/audio.cpp-gguf` | 99feab80176e… | `audio-moss-sfx` |
| `sa3/stable-audio-3-medium-conditioner-v1.0-F32.gguf` | <0.01 | HF `thepatch/stable-audio-3-medium-GGUF` | 8482cc42559f… | `audio-sa3-medium`, `audio-sa3-music`, `audio-sa3-sfx` |
| `sa3/stable-audio-3-medium-dit-1.5B-v1.0-F16.gguf` | 2.91 | HF `thepatch/stable-audio-3-medium-GGUF` | 3f49edcbc724… | `audio-sa3-medium`, `audio-sa3-music`, `audio-sa3-sfx` |
| `sa3/stable-audio-3-medium-dit-1.5B-v1.0-Q4_K_M.gguf` | 1.01 | HF `thepatch/stable-audio-3-medium-GGUF` | eb91cce41996… | `audio-sa3-medium`, `audio-sa3-music`, `audio-sa3-sfx` |
| `sa3/stable-audio-3-medium-same-l-v1.0-F32.gguf` | 3.41 | HF `thepatch/stable-audio-3-medium-GGUF` | b539b988d722… | `audio-sa3-medium`, `audio-sa3-music`, `audio-sa3-sfx` |
| `sa3/stable-audio-3-medium-same-l-v1.0-Q4_K_M.gguf` | 0.60 | HF `thepatch/stable-audio-3-medium-GGUF` | b2a39c6113ae… | `audio-sa3-medium`, `audio-sa3-music`, `audio-sa3-sfx` |
| `sa3/stable-audio-3-small-music-conditioner-v1.0-F32.gguf` | <0.01 | HF `thepatch/stable-audio-3-small-music-GGUF` | b9c24f2617a9… | `audio-sa3-medium`, `audio-sa3-music`, `audio-sa3-sfx` |
| `sa3/stable-audio-3-small-music-dit-0.5B-v1.0-F16.gguf` | 0.92 | HF `thepatch/stable-audio-3-small-music-GGUF` | d00baebc5ed8… | `audio-sa3-medium`, `audio-sa3-music`, `audio-sa3-sfx` |
| `sa3/stable-audio-3-small-music-dit-0.5B-v1.0-Q4_K_M.gguf` | 0.33 | HF `thepatch/stable-audio-3-small-music-GGUF` | 0efe300deccc… | `audio-sa3-medium`, `audio-sa3-music`, `audio-sa3-sfx` |
| `sa3/stable-audio-3-small-music-same-s-v1.0-F32.gguf` | 0.43 | HF `thepatch/stable-audio-3-small-music-GGUF` | 1a770d1648ab… | `audio-sa3-medium`, `audio-sa3-music`, `audio-sa3-sfx` |
| `sa3/stable-audio-3-small-music-same-s-v1.0-Q4_K_M.gguf` | 0.08 | HF `thepatch/stable-audio-3-small-music-GGUF` | 9f4a9da93c0c… | `audio-sa3-medium`, `audio-sa3-music`, `audio-sa3-sfx` |
| `sa3/stable-audio-3-small-sfx-conditioner-v1.0-F32.gguf` | <0.01 | HF `thepatch/stable-audio-3-small-sfx-GGUF` | c4f253c47d8f… | `audio-sa3-medium`, `audio-sa3-music`, `audio-sa3-sfx` |
| `sa3/stable-audio-3-small-sfx-dit-0.5B-v1.0-F16.gguf` | 0.92 | HF `thepatch/stable-audio-3-small-sfx-GGUF` | 5927385381d7… | `audio-sa3-medium`, `audio-sa3-music`, `audio-sa3-sfx` |
| `sa3/stable-audio-3-small-sfx-dit-0.5B-v1.0-Q4_K_M.gguf` | 0.32 | HF `thepatch/stable-audio-3-small-sfx-GGUF` | 09eaa89a98d2… | `audio-sa3-medium`, `audio-sa3-music`, `audio-sa3-sfx` |
| `sa3/stable-audio-3-small-sfx-same-s-v1.0-F32.gguf` | 0.43 | HF `thepatch/stable-audio-3-small-sfx-GGUF` | 6868bc2b7c4e… | `audio-sa3-medium`, `audio-sa3-music`, `audio-sa3-sfx` |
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
