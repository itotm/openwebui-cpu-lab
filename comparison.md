# server1 and server2 compared

[← README](README.md)

The two servers run the same stack with different hardware: [server1](server1/README.md) has a 10-core Comet Lake CPU
with AVX2 and dual-channel DDR4-3333, [server2](server2/README.md) a 12-core Zen 5 CPU with AVX-512 and dual-channel
DDR5-6000. Each server's own pages hold only its own data; this page puts the two side by side.

## Contents

1. [Speed](#speed)
2. [Memory bandwidth](#memory-bandwidth)
3. [Threads](#threads)
4. [Gemma 4 options](#gemma-4-options)
5. [Qwen4 GSQ IQ3_XXS](#qwen4-gsq-iq3_xxs)
6. [Long document](#long-document)
7. [Janas versions](#janas-versions)
8. [Chat quality](#chat-quality)
9. [Open WebUI](#open-webui)
10. [Settings that differ](#settings-that-differ)

## Speed

Same entries and options on both machines, speed set (six questions, seed 1234), tokens/s:

| Entry | server2 | server1 | Ratio |
| --- | --- | --- | --- |
| Gemma 4 on ik_llama.cpp (MTP 2, no `-mtprot`) | 39.5 | 19.6 | 2.0 |
| Gemma 4 on ik_llama.cpp, MTP `n_max=3,p_min=0.6` | 42.6 | 20.9 | 2.0 |
| Gemma 4 on Janas, Q4_0 assistant | 42.8–44.8 | 23.1 | 1.9 |
| Qwen3.6 on Janas | 51.0 | 26.1–28.3 | 1.9 |
| Qwen3.6 on ik_llama.cpp (MTP 2) | 33.0 | 17.4 | 1.9 |
| Qwen4 UD-Q4_K_XL on ik_llama.cpp | 24.9 | 13.2 | 1.9 |
| Qwen4 on Janas | 26.8 | 16 | 1.7 |
| Ornith 1.5 on ik_llama.cpp, MTP 3 | 37.6 | 19.1 | 2.0 |
| Ornith 1.5 on Janas | 44.2–45.6 | 23.0 | 1.9 |

```mermaid
%%{init: {"themeVariables": {"xyChart": {"plotColorPalette": "#3b6ea8"}}}}%%
xychart-beta horizontal
    title "server2 / server1, generation speed"
    x-axis ["Gemma 4 ik", "Gemma 4 ik MTP 3", "Ornith ik MTP 3", "Gemma 4 Janas", "Qwen3.6 Janas", "Qwen3.6 ik", "Qwen4 ik", "Ornith Janas", "Qwen4 Janas"]
    y-axis "ratio" 0 --> 2.5
    bar [2.0, 2.0, 2.0, 1.9, 1.9, 1.9, 1.9, 1.9, 1.7]
```

- Chat: server2 is 1.7–2 times faster, more than the bandwidth ratio (about 1.6): AVX-512 adds its share.
- Images: server2 generates an image about 3 times faster.
- Long prompts: server2 reads a 97k-token document about 4 times faster ([below](#long-document)).

## Memory bandwidth

| | server1 | server2 |
| --- | --- | --- |
| Memory | DDR4-3333, dual channel | DDR5-6000, dual channel |
| Theoretical peak | 53 GB/s | 96 GB/s |
| Pure read, measured | see [server1 tests](server1/tests/README.md#memory-bandwidth) | 63–67 GB/s |

Both were measured with the same small C program (pure reads and non-temporal stores).

## Threads

Generation is limited by memory bandwidth on both machines, but not in the same way:

- server2: from 4 to 12 threads generation changes by less than 2–3 % on every entry, Qwen4 included; every
  ik_llama.cpp entry uses `-t 6`.
- server1: Qwen4 on ik_llama.cpp is faster with more threads (`-t 10` or `-t 20`); the other entries use 6.

## Gemma 4 options

Speed set at temperature 1.0, tokens/s:

| Variant | server2 | server1 |
| --- | --- | --- |
| MTP 2 with `-mtprot iq4_ks` | 37.1 | 19.4 |
| without `-mtprot` | **40.6** (+9 %) | 19.6 (+1 %) |
| + `--swa-compress` | 40.1, longer answers | 19.3, prompt reading −14 % |
| `-thp` | 40.5 | 19.1 |
| MTP `n_max=3,p_min=0.6` | 42.6 (+5 %), but 40.5 s per answer against 34.5 | 20.9 (+8 %), 74 s against 82 |
| normal assistant Q8_0 | 32.9 | 16.0 |
| Google QAT assistant Q8_0 | 36.8 | 18.2 |
| `-ser 6,1` | 40.5 | 19.8 |
| Janas: Q4_0 assistant / normal Q8 / QAT Q8 / none | 42.8 / 35.8 / 37.7 / 27.0 | 23.1 / 18.9 / 21.4 / – |

Dropping `-mtprot` gains 9 % on server2 and nothing on server1. MTP 3 shortens the time per answer on server1 and
lengthens it on server2: each server keeps the variant that is faster per answer on it (server1 MTP 3, server2 MTP 2).

## Qwen4 GSQ IQ3_XXS

GSQ-RCO IQ3_XXS (3.25 bits), temperature 0.7, thinking capped at 2048 tokens:

| Entry | server2 tokens/s | server2 s per answer | server1 tokens/s | server1 s per answer |
| --- | --- | --- | --- | --- |
| UD-Q4_K_XL | 24.7 | 48 | 11.75 | 150 |
| GSQ, ik_llama.cpp, MTP 1 | 30.0 | 36 | 12.27 | 166 |
| GSQ, ik_llama.cpp, MTP 3 | **30.5** | **32** | 12.22 | 190 |
| GSQ, ik_llama.cpp, no MTP | 23.6 | 49 | 12.28 | 160 |
| GSQ, llama.cpp, MTP 3 | 24.8 | 34 | 11.15 | 164 |

On server2 MTP drafts help (+29 %) and the GSQ file answers in a third less time than UD-Q4_K_XL: with AVX-512 the
IQ1–IQ3 types of ik_llama.cpp are fast. On server1 MTP does not help and the GSQ file is slower per answer. On both, the
graders found garbled words mixed with other languages. Both servers use the same quantization of the Swift fine-tune
on Janas instead (server2 32 tokens/s, server1 22.4 tokens/s in chat), with `langfix` against the characters of other
languages.

## Long document

About 97k tokens of technical documentation with 4 hidden facts and 3 questions, 📄 Qwen3.6 documents 128k entry on
ik_llama.cpp:

| | server2 | server1 |
| --- | --- | --- |
| Prompt reading | 193 tokens/s | 44.5 tokens/s |
| Time in all | 10 min | 43 min |

## Janas versions

Janas v2026.12.01 → v2026.12.07: on server1 the newer version is 5 % slower on Qwen3.6; on server2 it is on average 2.3 %
faster (Qwen3.6 −1 %, Gemma 4 +4 %, Ornith +3 %). On server1 v2026.12.09 is within 3 % of v2026.12.01, as much as one run
varies. Both use v2026.12.16.

## Chat quality

Grades from the two servers are not comparable in absolute terms: different graders, and different answers graded
together. The order and the differences within one machine can be compared:

- On both: temperature 0.7 is better than 1.0 for almost every entry; Gemma 4 on ik_llama.cpp is among the best and
  MTP 3 does not improve it; facts are the weak point of every model; Qwen4 is the one that mixes in Chinese
  characters.
- Different: on server2 the Qwen4 UD-Q4_K_XL file is near the bottom while IQ4_KS, at the same speed, is first; on
  server2 Qwen4 and Ornith grade higher on Janas than on ik_llama.cpp and Qwen3.6 lower. Janas against ik_llama.cpp
  depends on the model and the machine.
- Task model: both use Gemma 4 E2B without thinking (about 2 s per task).

## Open WebUI

The image catalogue and the tools Images, Retouch and Lettering have the same source, in different versions:

| | server2 | server1 |
| --- | --- | --- |
| Images, Retouch, Lettering | 1.3.0 | 1.6.1 |
| Image styles (Italian names and synonyms) | 319 | 522 |
| Image entries | 30 | 28 (no One Obsession Anima and Qwen-Image texfix) |
| Styles on FLUX.3 klein | 287 | 475; 15 of those of server2 run here on their LoRA for another model |
| Names in the menu | one icon for all the styles | a symbol per model, then 🧬 LoRA or 💬 prompt only |
| Image menu | 16 groups plus 12 FLUX.3 submenus | 17 groups |
| Default image model | FLUX.2 klein 9B | FLUX.3 klein |
| Nothing named in the request | multiple choice | Gemma 4 E4B reads the catalogue and proposes 6–8 fitting entries |
| Lettering | the words of every image are read by OCR and written again by Gemma 4 26B | the scene is made without words in one of 12 project styles or in an invented one, asked for in a window; labels, explanations and arrows placed by the tool on the parts found by Qwen3-VL 4B; title drawn by MOSS-Image and read back |
| Tools switched on by | hand; Images on by default | 🧰 Auto tools (Gemma 4 E4B reads the message), Images included |
| Music | 45 genres | 47 genres (Blues and Reggae converted from DoRA, Country from a description alone) |

## Settings that differ

| Setting | server2 | server1 |
| --- | --- | --- |
| Containers | Docker, everything in containers (supervisord in the `ai` container) | engines and services as systemd units on the host, Open WebUI stack in containers |
| ik_llama.cpp threads and batch | `-t 6 -tb 12 -b 2048 -ub 2048` for every ik entry | `-t 6 -tb 20`, default batch |
| llama.cpp threads | 12 | 10 generate, 20 read the prompt |
| llama-swap router | `capacity` router with a 44 GiB memory budget and per-kind pools | `group` router |
| Preloaded model | none (chat models load in 3–5 s from the PCIe 5.0 SSD), unload after 15 minutes | Gemma 4 26B, the helpers Gemma 4 E4B and Qwen3-VL 4B and the task model, never unloaded; the other chat models unload after 30 minutes |
| MedGemma 2 | offered | not offered |
| Gemma 4 26B engine | ik_llama.cpp, MTP `n_max=2,p_min=0` | Janas with the same GGUF, its MTP file and a `.vision.jns` for images |
| Qwen4 file on Janas (Swift GSQ-RCO IQ3_XXS) | the GGUF opened directly | converted to `.jns` |
| Inkling 2 Mini file | IQ4_NL, reads images | UD-Q4_K_XL, reads images |
| Janas KV cache | `--kv 16` (8 bits was slower here) | `--kv 8`, Gemma 4 26B `--kv 16` |
| Reasoning selector default (levels Off, Low 1024, Medium 2048, High 4096 on both) | Medium, High for the Qwen3.6 entries | Medium for every entry |
| sd.cpp threads | Unsloth build 12, leejet build 24 | Unsloth build 20, leejet build 10 |
| Video, faces | not offered | offered |
