#!/usr/bin/env bash
# Converts to GGUF Q8_0 the image models published only in bf16 (Mage-Flow Turbo and Edit Turbo, Qwen-Image 2.1
# Turbo, Anima Turbo 1.2b, One obsession Anima) and fixes the metadata of the 2-step MiniMax-H3 LoRA.
# Run on the host from the bin/ folder; it works inside the `ai` container at low priority. Re-running skips the files
# already converted.
set -u
I=/srv/modelli/immagini
conv() {  # cartella sorgente nome-gguf [tipo, predefinito q8_0]
  docker exec ai bash -c "cd $I/$1 && { [ -f $3 ] && echo 'già presente $3' || { nice -n 19 ~/src/stable-diffusion.cpp/build/bin/sd-cli -M convert -m $2 -o $3.parziale --type ${4:-q8_0} > /tmp/converti-$3.log 2>&1 && mv $3.parziale $3 && echo \"\$(date '+%F %T') convertito $3 (\$(du -h $3 | cut -f1))\" || { echo 'ERRORE $3'; tail -5 /tmp/converti-$3.log; }; }; }"
}
conv mage-flow-turbo mage_flow_turbo_bf16.safetensors mage_flow_turbo-Q8_0.gguf
conv mage-flow-turbo mage_flow_edit_turbo_bf16.safetensors mage_flow_edit_turbo-Q8_0.gguf
conv qwen-image-2.1-turbo qwen_image_2.1_turbo_bf16.safetensors qwen_image_2.1_turbo-Q8_0.gguf
conv anima anima-turbo-v1.2b.safetensors anima-turbo-v1.2b-Q8_0.gguf
conv anima-finetune one-obsession-anima-v5.safetensors one-obsession-anima-v5-Q8_0.gguf
L=$(dirname "$0")/../modelli/immagini/lora/minimax_h3_pdmd_2nfe_comfyui.safetensors
[ -f "$L" ] && python3 "$(dirname "$0")/correggi-lora-metadati.py" "$L"
