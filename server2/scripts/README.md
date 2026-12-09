# server2/scripts

<!-- generated: file list of this folder -->

[← up](../README.md)

Download and conversion scripts.

| Name | Content |
| --- | --- |
| [converti-q8.sh](converti-q8.sh) | Converts to GGUF Q8_0 the image models published only in bf16 (Mage-Flow Turbo and Edit Turbo, Qwen-Image 2.1 Turbo, Anima Turbo 1.2b, One obsession Anima) and fixes the metadata of the 2-step MiniMax-H3 LoRA |
| [correggi-lora-metadati.py](correggi-lora-metadati.py) | Removes the "alpha" entry from the metadata of a LoRA .safetensors file when it is descriptive text instead of a number |
| [manifest-modelli.tsv](manifest-modelli.tsv) | model download manifest: group, local path, repository, file, size, sha256, licence |
| [scarica-gruppo-parallelo.sh](scarica-gruppo-parallelo.sh) | Downloads the downloadable rows of one manifest group with scarica-parallelo.sh (N connections per file), then checks the sha256 like scarica-manifest.py, renames the file and adds it to .sha256-verificati |
| [scarica-manifest.py](scarica-manifest.py) | Downloads the models listed in a TSV manifest into ~/.local/share/ai/modelli (= /srv/modelli in the container) |
| [scarica-parallelo.sh](scarica-parallelo.sh) | Completes a .parziale file by downloading the rest in N parallel pieces (curl with Range), then appends them in order |
