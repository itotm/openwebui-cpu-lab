# server2/scripts

<!-- generated: file list of this folder -->

[← up](../README.md)

Download and conversion scripts.

| Name | Content |
| --- | --- |
| [bf16_q8.py](bf16_q8.py) | Rewrites the BF16 tensors of a GGUF file as Q8_0 in a new file and checks that everything else is identical (used on Hy-MT3 30B) |
| [convert-q8.sh](convert-q8.sh) | Converts to GGUF Q8_0 the image models published only in bf16 (Mage-Flow Turbo and Edit Turbo, Qwen-Image 2.1 Turbo, Anima Turbo 1.2b, One obsession Anima) and fixes the metadata of the 2-step MiniMax-H3 LoRA |
| [convert_dora.py](convert_dora.py) | Converts a PEFT DoRA of ACE-Step 1.5 (lora_A, lora_B, lora_magnitude_vector, BF16) into a LyCORIS LoKr file that acestep.cpp (src/adapter-merge.h) applies with the DoRA scaling; ace-server does not read the PEFT DoRA format |
| [fix-lora-metadata.py](fix-lora-metadata.py) | Removes the "alpha" entry from the metadata of a LoRA .safetensors file when it is descriptive text instead of a number |
| [models-manifest.tsv](models-manifest.tsv) | model download manifest: group, local path, repository, file, size, sha256, licence |
| [download-group-parallel.sh](download-group-parallel.sh) | Downloads the downloadable rows of one manifest group with download-parallel.sh (N connections per file), then checks the sha256 like download-manifest.py, renames the file and adds it to .sha256-verified |
| [download-manifest.py](download-manifest.py) | Downloads the models listed in a TSV manifest into ~/.local/share/ai/models (= /srv/models in the container) |
| [download-parallel.sh](download-parallel.sh) | Completes a .part file by downloading the rest in N parallel pieces (curl with Range), then appends them in order |
