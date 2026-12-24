# server1/scripts

<!-- generated: file list of this folder -->

[← up](../README.md)

Download and conversion scripts.

| Name | Content |
| --- | --- |
| [bf16_q8.py](bf16_q8.py) | Rewrites the BF16 tensors of a GGUF file as Q8_0 in a new file and checks that everything else is identical; used on Hy-MT3 30B |
| [converti_dora.py](converti_dora.py) | Converts a PEFT DoRA of ACE-Step 1.5 (lora_A, lora_B, lora_magnitude_vector, BF16) into a LyCORIS LoKr file that acestep.cpp (src/adapter-merge.h) applies with the DoRA scaling; ace-server does not read the PEFT DoRA format |
| [estrai_visione.py](estrai_visione.py) | Downloads only the tensors of the image encoder from Google's original QAT model (1.1 GB instead of 50) and writes them as a small safetensors file in ../hf-gemma, with the configuration files that hf2jns_vision of Janas needs |
| [router_f32.py](router_f32.py) | Rewrites one tensor of a GGUF file from F16 to F32, on a copy of the file, so that Janas accepts the model |
