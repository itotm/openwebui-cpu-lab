#!/usr/bin/env python3
"""Rewrites the DreamVAE decoder for ACE-Step 1.5 from F32 to BF16, the only type acestep.cpp reads for the VAE.

The result works only with acestep.cpp built with acestep-dreamvae-threads.patch, and must be the only VAE in the models folder.
Needs gguf, numpy and torch. Usage: python3 converti_dreamvae.py vae-DreamVAE-F32.gguf vae-DreamVAE-BF16.gguf"""
import os
import sys

import gguf
import numpy as np
import torch

source, target = sys.argv[1:3]
reader = gguf.GGUFReader(source)
writer = gguf.GGUFWriter(target + ".part", "acestep-vae")
writer.add_name("DreamVAE")
writer.add_string("acestep.config_json", reader.get_field("acestep.config_json").contents())
for tensor in reader.tensors:
    data = np.array(tensor.data)
    if tensor.tensor_type == gguf.GGMLQuantizationType.F32:
        data = torch.from_numpy(data).to(torch.bfloat16).contiguous().view(torch.uint8).numpy()
    writer.add_tensor(tensor.name, data, raw_dtype=gguf.GGMLQuantizationType.BF16)
writer.write_header_to_file()
writer.write_kv_data_to_file()
writer.write_tensors_to_file()
writer.close()
os.replace(target + ".part", target)
print(f"{len(reader.tensors)} tensors written to {target}")
