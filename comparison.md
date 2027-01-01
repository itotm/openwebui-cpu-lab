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

The chat entries of the two configurations as they are now, measured with the same script: three answers of each model, then the reading of a
text of about 2,000 tokens, model already in memory, only the time of the engine, tokens/s. server2: three rounds; server1: one,
with Qwen4 measured four minutes after its first answers (see [warm-up](server1/tests/README.md#speed-with-the-model-fully-in-memory)).

| Entry | Engine | server2 | server1 | Ratio | Prompt reading, server2 | Prompt reading, server1 |
| --- | --- | --- | --- | --- | --- | --- |
| 💎 Gemma 4 26B-A4B | Janas | 46.1 | 23.2 | 2.0 | 444 | 148 |
| 🐉 Qwen3.6 35B-A3B | Janas, 1-bit output head | 55.6 | 29.9 | 1.9 | 376 | 159 |
| 🔓 Qwen3.6 35B-A3B uncensored | Janas | 58.1 | 30.1 | 1.9 | 390 | 150 |
| 🐲 Qwen4 35B-A3B (Swift GSQ) | Janas, 1-bit output head | 42.8 | 26.0 | 1.6 | 242 | 101 |
| 📄 Qwen3.6 35B-A3B documents 128k | ik_llama.cpp, MTP | 32.4 | 16.7 | 1.9 | 739 | 164 |
| 💻 NemoChonk Nano 95B-A7B | ik_llama.cpp | 14.7 | 7.6 | 1.9 | 373 | 82 |
| 🌍 Hy-MT3 30B | llama.cpp | 24.7 | 14.3 | 1.7 | 255 | 92 |
| Gemma 4 E2B (tasks) | llama.cpp | 24.6 | 22.6 | 1.1 | 1344 | 705 |

```mermaid
%%{init: {"themeVariables": {"xyChart": {"plotColorPalette": "#3b6ea8"}}}}%%
xychart-beta horizontal
    title "server2 / server1, generation speed"
    x-axis ["Gemma 4", "Qwen3.6 documents", "NemoChonk Nano", "Qwen3.6 uncensored", "Qwen3.6", "Hy-MT3", "Qwen4", "Gemma 4 E2B"]
    y-axis "ratio" 0 --> 2.5
    bar [2.0, 1.9, 1.9, 1.9, 1.9, 1.7, 1.6, 1.1]
```

Two rounds of the same entry can differ by up to 15 %.

Other engines and files, tried on both machines with the speed set (six questions, seed 1234), tokens/s:

| Model and engine | server2 | server1 | Ratio |
| --- | --- | --- | --- |
| Gemma 4 on ik_llama.cpp (MTP 2, no `-mtprot`) | 39.5 | 19.6 | 2.0 |
| Gemma 4 on ik_llama.cpp, MTP `n_max=3,p_min=0.6` | 42.6 | 20.9 | 2.0 |
| Qwen3.6 on ik_llama.cpp (MTP 2) | 33.0 | 17.4 | 1.9 |
| Qwen4 UD-Q4_K_XL on ik_llama.cpp | 24.9 | 13.2 | 1.9 |
| Ornith 1.5 on ik_llama.cpp, MTP 3 | 37.6 | 19.1 | 2.0 |
| Ornith 1.5 on Janas | 44.2–45.6 | 23.0 | 1.9 |

- Chat: server2 is 1.6–2.0 times faster, for most entries more than the bandwidth ratio (about 1.6): AVX-512 adds its share. The small task
  model gains only 1.1 times.
- Short prompts: server2 reads them 2 to 5 times faster.
- Images: server2 generates an image 3 to 6 times faster: FLUX.3 klein 5 (32 s against 160), Fibo 2.0 4.5 (35 against 157), Qwen-Image 2.1 4.8
  (54 against 261), Krea 2 4.4, Juggernaut 5.7 times. Kandinsky x2 is
  1.9 times faster, an extended image about 4.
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

- server2, on ik_llama.cpp: from 4 to 12 threads generation changes by less than 2–3 % on every entry, Qwen4 included; every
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
lengthens it on server2. Both servers run Gemma 4 on Janas with the Q4_0 assistant.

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
on Janas instead (server2 42.8 tokens/s, server1 26.0), with `langfix` against the characters of other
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
varies. Both servers now use v2026.12.28 with a [1-bit output head](server1/tests/README.md#output-head-at-1-bit-janas) on
Qwen3.6 and Qwen4.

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

The interface, the image catalogue and the tools come from [one copy of the code](shared/README.md) and have the same versions on both servers (the guide to Lettering
is in [server1/lettering.md](server1/lettering.md)): 554 styles, each on the same model and with the same description, 17 groups in the image menu, a symbol per model,
FLUX.3 klein as the default, Gemma 4 E4B that proposes image entries and switches the tools on, the status bar. What
differs:

| | server2 | server1 |
| --- | --- | --- |
| A picture with FLUX.3 / Fibo 2.0, model in memory | 32 / 35 s | 160 / 157 s |
| The same as a draft | 15 / 21 s | 67 / 92 s |
| Edits with Fibo 2.0 at 0.59 megapixels | 1 min 21 s | 5 min 50 s |
| Image entries | 33 | 31 (no One Obsession Anima and Qwen-Image texfix) |
| 🧰 Auto tools 0.5.0 | without faces and video | faces and video too |
| 📚 Books | one quality, `recommended` | more qualities |
| Music | 48 genres | 47 genres |

## Settings that differ

| Setting | server2 | server1 |
| --- | --- | --- |
| Containers | Docker, everything in containers (supervisord in the `ai` container) | engines and services as systemd units on the host, Open WebUI stack in containers |
| ik_llama.cpp threads and batch | `-t 6 -tb 12 -b 2048 -ub 2048` for every ik entry | `-t 6 -tb 20`, default batch |
| llama.cpp threads | 12 | 10 generate, 20 read the prompt |
| llama-swap router | `capacity` router with a 44 GiB memory budget and per-kind pools: one chat model, one image model and two helpers at a time | `capacity` router with 84 GiB: up to 3 chat and 2 image models in memory together |
| Jobs at the same time | the same [queue](server2/architecture.md#one-heavy-job-at-a-time); to make room for a helper it also stops the other idle helper | a [queue](server1/architecture.md#one-heavy-job-at-a-time): one heavy job at a time, helpers always free |
| Preloaded model | none (chat models and helpers load in 3–5 s from the PCIe 5.0 SSD), unload after 15 minutes | Gemma 4 26B, the helpers Gemma 4 E4B and Qwen3-VL 4B and the task model; no model has a time limit, each stays until its memory is needed |
| Two Janas models at once | not possible (one chat slot) | possible, with `--no-store` in the common command |
| Qwen4 file on Janas (Swift GSQ-RCO IQ3_XXS) | the GGUF opened directly | converted to `.jns` |
| Entry for code | NemoChonk Nano GSQ-RCO IQ3_XXS, 14.7 tokens/s | the same, 7.6 tokens/s ([test](server1/tests/README.md#programming-nemochonk-nano)) |
| FLUX.3 klein, Fibo 2.0 and Qwen-Image 2.1 files | Q8_0: Q5_1 takes [39–53 % longer](server2/tests/README.md#q8_0-against-q5_1) | Q5_1: [19–33 % faster](server1/tests/README.md#q5_1-files-and-the-full-size-draft) than Q8 |
| Juggernaut text encoder | Qwen3.5-9B Q4_K_M, the file of MOSS-Image | Qwen3.5-9B Q8_0 |
| Janas KV cache | `--kv 16` for every entry (8 bits was slower here) | `--kv 8`, Gemma 4 26B `--kv 16` |
| Reasoning selector default (levels Off, Low 1024, Medium 2048, High 4096 on both) | Medium, High for the Qwen3.6 entries | Medium for every entry |
| sd.cpp threads | Unsloth build 12, leejet build 24 | Unsloth build 20, leejet build 10 |
| Video, faces | not offered | offered |
