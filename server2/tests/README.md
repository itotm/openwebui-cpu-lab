# server2 — tests

[← server2](../README.md)

Results on the hardware of [hardware.md](../hardware.md) with the configuration of this repository. Unless noted, speed
is generated tokens divided by the time from the first token, on the six questions of the speed set (D1–D6, seed
1234), through llama-swap with the model loaded.

Quality grades (0–10) were given **blind** by LLM graders (Claude) that did not see the model names: all the answers to
one question were graded together. Each entry has one answer per question, so differences below about 0.3 mean nothing;
where it matters the 95 % interval (bootstrap over the questions) is given.

## Contents

1. [Memory bandwidth](#memory-bandwidth)
2. [Chat models](#chat-models)
3. [Threads](#threads)
4. [Gemma 4 options](#gemma-4-options)
5. [Qwen4: files and options](#qwen4-files-and-options)
6. [Engine versions](#engine-versions)
7. [Reasoning selector](#reasoning-selector)
8. [Long document, tools and long context](#long-document-tools-and-long-context)
9. [Task model](#task-model)
10. [Translator](#translator)
11. [Images](#images)
12. [Lettering](#lettering)
13. [Image to SVG](#image-to-svg)
14. [Open WebUI prompt size and style names](#open-webui-prompt-size-and-style-names)
15. [Open WebUI timings](#open-webui-timings)

## Memory bandwidth

Measured with a small C program (pure reads and non-temporal stores; the classic STREAM benchmark undercounts because
it ignores the read that precedes every store):

| Test | Result |
| --- | --- |
| sum (pure read), 1 thread | 59 GB/s |
| sum (pure read), 2 threads and more | 63–67 GB/s |
| triad | 60 GB/s |
| one CCD only, reads | CCD0 (V-Cache) 54 GB/s, CCD1 60 GB/s |
| 4K pages against huge pages | the same (67 GB/s) |

About 67 % of the 96 GB/s theoretical peak, and the bandwidth is already full with 2 threads.

## Chat models

30 questions in Italian (technical, reasoning, writing, languages, facts) at temperature 0.7 and 1.0, one answer per
entry and temperature; all the answers to one question graded together by 8 graders, one per area. Speed and time per
answer are medians; peak memory is the peak resident size of the server.

```mermaid
%%{init: {"themeVariables": {"xyChart": {"plotColorPalette": "#3b6ea8"}}}}%%
xychart-beta horizontal
    title "Blind grade at temperature 0.7, entries of the configuration"
    x-axis ["Qwen4 35B-A3B", "Inkling 2 Mini", "Gemma 4 26B-A4B", "Qwen3.6 35B-A3B", "Qwen3.6 uncensored", "LFM2.5 8B-A1B"]
    y-axis "grade (0-10)" 0 --> 10
    bar [7.8, 7.6, 7.53, 7.4, 6.27, 2.9]
```

| Entry | Grade T 0.7 | Grade T 1.0 | Tokens/s | s per answer | Peak memory (GiB) |
| --- | --- | --- | --- | --- | --- |
| Qwen4 35B-A3B (IQ4_KS, MTP 1) | **7.80** | 7.13 | 24.0 | 62 | 30.6 |
| 💻 Inkling 2 Mini | **7.60** | 7.20 | 14.8 | 79 | 27.4 |
| 💎 Gemma 4 26B-A4B (MTP 2, no `-mtprot`) | **7.53** | 7.40 | 39.3 | 41 | 29.4 |
| Qwen3.6 35B-A3B (UD-Q4_K_XL, MTP 2) | 7.40 | **7.63** | 32.8 | 80 | 29.7 |
| 🔓 Qwen3.6 35B-A3B uncensored | 6.27 | 5.97 | 39.5 | 79 | 29.1 |
| LFM2.5 8B-A1B | 2.90 | 3.13 | 55.0 | 15 | 5.7 |

All on ik_llama.cpp. The GSQ file of the 🐉 Qwen4 entry is in [Qwen4](#qwen4-files-and-options); the 🌍 Hy-MT3
translator ([below](#translator)) and 🩺 MedGemma 2 are not graded on these questions.

Alternatives measured for the same entries in the same round:

| Entry | Grade T 0.7 | Grade T 1.0 | Tokens/s | s per answer | Peak memory (GiB) |
| --- | --- | --- | --- | --- | --- |
| Qwen4, UD-Q4_K_XL file | 6.97 | 6.80 | 24.4 | 52 | 31.1 |
| Qwen4, UD-Q4_K_XL with `reasoning_effort low` | 7.37 | 7.20 | 24.1 | 37 | 32.5 |
| Qwen4, IQ4_K file | 7.13 | 7.10 | 30.5 | 45 | 28.0 |
| Gemma 4, MTP `n_max=3,p_min=0.6` | 7.23 | 7.17 | 42.1 | 41 | 29.4 |
| Qwen3.6 without thinking | 6.17 | 6.10 | 31.7 | 24 | 28.4 |

Pairwise differences, mean of the two temperatures, with the 95 % interval:

| Comparison | Difference | Interval |
| --- | --- | --- |
| Qwen4 IQ4_KS − Qwen4 UD-Q4_K_XL | **+0.58** | +0.13 … +1.03 |
| Qwen4 IQ4_K − Qwen4 UD-Q4_K_XL | +0.23 | −0.15 … +0.62 |
| Gemma 4 MTP 3 − Gemma 4 MTP 2 | −0.27 | −0.77 … +0.22 |
| Gemma 4 − Qwen3.6 | −0.05 | −0.73 … +0.63 |

- Temperature 0.7 is better than 1.0 for every chat entry except Qwen3.6, where the two are level within the noise;
  the Qwen3.6 entries run at 0.7, and on Janas with min-p 0.05: Janas adds no min-p of its own, and without it at
  1.0 very rare tokens come out (Chinese characters inside Italian words).
- Gemma 4 grades as Qwen3.6 and Qwen4 within the noise, answers in less time and reads images: it is the default.
- Facts are the weak point of every model; Qwen4 is the one that mixes Chinese characters into Italian text
  (UD-Q4_K_XL file: 9 answers at 0.7, 19 at 1.0).
- A grade does not follow the KL divergence: IQ4_KS is further from Q5_K_XL than UD-Q4_K_XL
  ([Qwen4](#qwen4-files-and-options)) and grades better.
- Janas, another CPU engine, was measured on the same questions with Qwen3.6, without its language fix: it generates
  faster (51 tokens/s) but grades lower (−0.50, interval −0.88 … −0.12) and reads long prompts about 1.5 times as
  slowly ([tools and long context](#long-document-tools-and-long-context)). The 🐉 Qwen4 and 🐲 Qwen3.6 entries run on
  Janas with `--langfix`, which removes words in the wrong language from the answers.

**Fine-tuned variants**: the same 30 questions in a round of their own (grades of different rounds are not comparable),
ik_llama.cpp with MTP:

| Entry | Grade T 0.7 | Grade T 1.0 | Tools |
| --- | --- | --- | --- |
| Gemma 4 26B-A4B agentic (ManniX-ITA, Q4_K_M; 30 tokens/s) | 7.87 | 7.82 | 8/8 |
| 💎 Gemma 4 26B-A4B | 7.68 | 7.60 | |
| Qwen4 35B-A3B (IQ4_KS) | 7.47 | 6.95 | |
| Qwen3.6 35B-A3B (UD-Q4_K_XL) | 7.45 | 7.30 | |
| Qwen4 distilled from Claude Opus (rico03, Q4_K_M) | 5.70 (6.15 with presence penalty 1.0) | 5.63 | 8/8 |
| Qwen3.6 distilled from Claude Opus (lordx64, APEX-MTP) | 5.97 | 4.22 | 6/8 |

The agentic Gemma 4 is level with the base model (+0.18, interval −0.20 … +0.62) and slower; the distilled models lose
1.3–3.4 points, beyond the noise. None is used.

## Threads

ik_llama.cpp, speed set up to 1024 tokens, prompt reading on about 9k tokens. Generation in tokens/s, prompt reading in
brackets:

| Entry | `-t 12 -tb 12` | `-t 10` | `-t 8` | **`-t 6`** | `-t 4` | `-t 6` on CCD0 only | `-t 12 -tb 24` | `-t 6 -tb 24` |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Gemma 4 | 38.9 (499) | 40.0 | 39.8 | **39.3 (500)** | 38.9 | 37.5 (289) | 34.3 | 34.2 |
| Qwen3.6 | 33.1 (530) | 32.9 | 32.8 | **32.6 (538)** | 32.4 | 31.9 (340) | 27.5 | 27.4 |
| Qwen4 (UD-Q4_K_XL file) | 24.8 (323) | 24.7 | 25.0 | **25.1 (354)** | 24.9 | 24.0 (261) | 20.0 | 20.6 |

- From 4 to 12 threads generation changes by less than 2–3 % on every entry: it is limited by memory bandwidth. With
  equal speed, 6 threads leave half of the cores to the rest of the machine: `-t 6`.
- Prompt reading needs the 12 physical cores: `-tb 12`.
- ik_llama.cpp uses `-t` only when it decodes a single token; prompt reading and the check of the MTP drafts (2–3
  tokens per step) use `-tb`. So with MTP generation also depends on `-tb`. Drafts accepted: Gemma 4 75 %, Qwen3.6
  76 %, Qwen4 79 %.
- Fewer reading threads cost reading speed and little generation (`-t 6`, generation tokens/s, prompt reading in
  brackets):

  | Entry | `-tb 12` | `-tb 8` | `-tb 6` |
  | --- | --- | --- | --- |
  | Gemma 4 | 40.4 (501) | 39.0 (355) | 37.2 (284) |
  | Qwen3.6 | 33.5 (537) | 32.5 (400) | 31.5 (323) |
  | Qwen4 (IQ4_KS) | 24.8–25.1 (366–384) | 24.5 (291) | 23.5 (241) |

  `-tb 8` loses 22–29 % of prompt reading and `-tb 6` 36–43 %.
- Two things lose: the 24 SMT threads (`-tb 24`) cost 12–17 % even in generation, because the MTP draft check runs on
  them too; everything on the V-Cache CCD costs about 40 % of prompt reading.

## Gemma 4 options

Speed set at temperature 1.0, tokens/s:

| Variant | Tokens/s |
| --- | --- |
| MTP 2 with `-mtprot iq4_ks` | 37.1 |
| a: without `-mtprot` (**the entry of the configuration**) | **40.6** (+9 %) |
| b: + `--swa-compress` | 40.1, longer answers |
| c: `--cpu-range 0-11` (12 physical cores, `-t`/`-tb` 12) | 40.9 |
| c: 6 threads on CCD0 only / CCD1 only | 36.3 / 36.0 |
| d: `-thp` | 40.5 |
| e: MTP `n_max=3,p_min=0.6` | 42.6 (+5 %), but 40.5 s per answer against 34.5 |
| f: normal assistant Q8_0 | 32.9 |
| g: Google QAT assistant Q8_0 | 36.8 |
| h: `-ser 6,1` | 40.5 |

Variant e gives more tokens/s but longer answers, so more time per answer, and no better grade (−0.27). `--cpu-range`
works only when `-t` and `-tb` stay inside the range. The Q4_0 assistant of the entry is faster than both Q8_0 ones.

## Qwen4: files and options

Qwen4 on ik_llama.cpp (MTP `n_max=1`, `-dple`), different files; KL divergence and top-1 agreement against
UD-Q5_K_XL:

| File | Tokens/s | s per answer | Mean KLD | Same top-1 | Grade |
| --- | --- | --- | --- | --- | --- |
| IQ4_KS (ji-farthing) | 24.6 | 60 | 0.089 | 87.2 % | **7.47** |
| UD-Q4_K_XL | 25.0 | 58 | 0.074 | 88.1 % | 6.88 |
| UD-IQ4_XS | 28.0 | 50 | 0.096 | 86.5 % | – |
| IQ4_K | **31.4** | 32 | 0.130 | 84.0 % | 7.12 |
| PaxOptima | 25.7 | 50 | 0.088 | 87.5 % | – |
| UD-Q4_K_XL + Q8 n-gram table | 25.1 | 53 | 0.070 | 88.0 % | – |
| UD-Q5_K_XL (reference) | 23.0 | 55 | – | – | – |

Grades here are the means of the two temperatures. IQ4_KS is the only file better than UD-Q4_K_XL beyond the noise,
at the same speed.

Options, measured on the UD-Q4_K_XL file:

| Option | Tokens/s | s per answer |
| --- | --- | --- |
| MTP `n_max=1` | 25.0 | 58 |
| no MTP | 18.6 | 73 |
| MTP 1 + `-mtprot iq4_ks` | 24.8 | 59 |
| MTP 2, `p_min` 0.7 / 0.8 / 0 | 24.7 / 24.5 / 24.1 | 46 / 39 / 58 |
| `--spec-autotune` | 25.2 | 58 |
| `-rtr` | 25.0 | 49 |
| `-thp` | 24.9 | 59 |
| without `-dple` | 25.2 | 58 |
| `reasoning_effort low` | 25.5 | **31** (grade 7.28 against 6.88) |
| DFlash2 Q8_0 drafts | 19.7 | 46, 26 % of drafts accepted |
| code: MTP 1 / ngram-mod + MTP | 24.1 / 22.4 | 138 / 107 |

A crash on long prompts reported upstream does not reproduce up to 25k tokens with `-np 1`.

An updated MTP head published for the model, grafted into the IQ4_KS file, gives 23.7 / 25.0 / 23.2 tokens/s with
`n_max` 1 / 2 / 3 against 24.8 with the head already in the file: no gain, not used.

**Long prompts**: with the cache index of ik_llama.cpp pull request #3128 Qwen4 generates 20.2 tokens/s after a prompt of
20k tokens, against 12.2 without; perplexity 6.92 against 6.84, within the error (±0.20).

**GSQ-RCO IQ3_XXS** (3.25 bits), temperature 0.7 and thinking capped at 2048 tokens:

| Entry | Tokens/s | s per answer | Peak memory (GiB) |
| --- | --- | --- | --- |
| UD-Q4_K_XL | 24.7 | 48 | 26.5 |
| GSQ, ik_llama.cpp, MTP 1 | 30.0 | 36 | 17.1 |
| GSQ, ik_llama.cpp, MTP 3 | **30.5** | **32** | 17.4 |
| GSQ, ik_llama.cpp, no MTP | 23.6 | 49 | 16.8 |
| GSQ, llama.cpp, MTP 3 | 24.8 | 34 | 19.1 |

MTP drafts help (+29 %) and the GSQ file answers in a third less time than UD-Q4_K_XL: with AVX-512 the IQ1–IQ3 types
of ik_llama.cpp are fast. Tools 8/8 and hidden facts 4/4. But in a blind round graded again together with five
reference entries (7.03–7.50) it came last with 6.73, below three of them beyond the noise (−0.63 to −0.77): the
graders noticed garbled words mixed with other languages. With MTP 1 and a Q8_0 n-gram table: 30.6 tokens/s, 35 s
per answer, prompt reading 361 tokens/s, peak memory 21.9 GiB; with MTP 3, 29.8 tokens/s and 32 s.

The 🐉 Qwen4 entry uses the Swift version of the GSQ-RCO IQ3_XXS file on Janas, where the language fix removes the
garbled words: 18 GiB declared, 16.7 GiB resident; speed in [Engine versions](#engine-versions).

## Engine versions

Same entries on two builds; the second build is used if it is not more than 3 % slower in chat or 15 % in images.
Speed of the second build divided by the first:

| Component | Builds compared | Result |
| --- | --- | --- |
| ik_llama.cpp | 24152da2 (and pull request 3083 for Qwen4) → acb18b1da8 for every entry | 1.00–1.03 (Gemma 4 1.01, Qwen3.6 1.00, Qwen4 1.01, Inkling 1.00, LFM2.5 1.00), same answers |
| llama.cpp | b12977 → b13068 | Hy-MT2 7B 0.99 |
| stable-diffusion.cpp (leejet) | master-1187 → master-1204 | RealVisXL 0.95, MiniMax-H3 0.99; images slightly different but good; the DGL jobs used by SeedVR2 are still there |
| stable-diffusion.cpp (Unsloth) | ue027360 → uda39ff6 | Qwen-Image 0.99, Z-Image 1.01, klein 4B 1.01; identical images |

The builds in use ([software.md](../software.md)) are newer than the ones in this table.

**KV cache of the Janas entries**, generation speed with the cache in 16 and 8 bits:

| Entry | `--kv 16` (**used**) | `--kv 8` |
| --- | --- | --- |
| 🐉 Qwen4 (Swift GSQ IQ3_XXS) | **40.8** tokens/s | 35.1 |
| 🐲 Qwen3.6 (Q4_K_M, `.jns`) | **40.9** tokens/s | 36.7 |

The ik_llama.cpp and llama.cpp entries keep the KV cache in 8 bits (`q8_0`), which halves its memory.

## Reasoning selector

Thinking tokens per request with the cap sent in the request, as Open WebUI does:

| Entry | No cap | Cap 300 | Cap 1536 | -1 | Off |
| --- | --- | --- | --- | --- | --- |
| Gemma 4 | 1930 (70 s) | 300 (36 s) | 1538 (69 s) | **8192 (203 s), no answer** | 0 (25 s) |
| Qwen4 | 1112 | 270 | 1146 | 1146 | 0 |
| Qwen3.6 | 8192 (239 s) | 361 | 1667 | 8192 (241 s) | 0 |

- ik_llama.cpp honours the cap only when its command line has no `--reasoning-budget`; Janas always honours it.
- With −1 Gemma 4 thinks until the limit and gives no answer; with 32768 it thinks as long as it needs and answers
  (3557 tokens), and so does Qwen3.6 (9807). Beyond about 5000 thinking tokens the models go round in circles, so the
  selector stops at High (4096): Low 1024, Medium 2048, High 4096.
- Through Open WebUI: Off gives 0 thinking tokens and an answer in 1–2 s; Low cuts the thinking; every
  answer was right.

## Long document, tools and long context

**Long document**: about 97k tokens of technical documentation with 4 hidden facts and 3 real questions:

| Entry | Prompt tokens | Reading (tokens/s) | Generation (tokens/s) | First answer | Correct |
| --- | --- | --- | --- | --- | --- |
| 📄 Qwen3.6 documents 128k | 97,053 | **193** | 20.0 | 8.4 min (10 min in all) | 7/7 |

Peak memory 31 GiB, 21 of which are mapped model files. Gemma 4 at 128k is not offered: with the 44 GiB budget it
would not fit beside an image model.

**Tools and long context**: the right tool with the right parameters (8 cases), a second turn that uses the tool result,
4 facts hidden in prompts of 11k and 25k tokens, and the time before the answer with a 25k prompt:

| Entry | Tools | Second turn | Hidden facts 11k | Hidden facts 25k | Wait with 25k |
| --- | --- | --- | --- | --- | --- |
| Gemma 4 | 8/8 | ok | 4/4 | 4/4 | 73 s |
| Qwen4 (UD-Q4_K_XL file) | 7/8 | ok | 4/4 | 4/4 | 79 s |
| Qwen3.6 on Janas | 8/8 | ok | 4/4 | 4/4 | 110 s |

## Task model

Chat titles, tags and search queries on 30 real chats, with the Italian prompts of
[prompt_compiti.py](../openwebui/admin/prompt_compiti.py):

| Model | Valid JSON | Seconds per request |
| --- | --- | --- |
| Gemma 4 E2B Q8_0, no thinking (**the task model**) | 60/60 | 2.1 (about 1.3 warm on an idle machine) |
| LFM2.5 8B-A1B | 60/60 | 1.2 |

Gemma 4 E2B is slower but writes more precise titles, with Italian capitalisation, and search queries in Italian that
fit the question, where LFM2.5 often wrote them in English and sometimes off topic. With `--reasoning-budget 0`
Gemma 4 E2B thinks in the answer and breaks the JSON, so thinking is switched off in the chat template.

With the default Open WebUI templates, LFM2.5 8B-A1B gave 31/32 valid JSON in 37.8 s in all, and LFM3 1.7B 31/32 in
80.3 s (it thinks in English before answering).

## Translator

| Model | Engine | Tokens/s |
| --- | --- | --- |
| 🌍 Hy-MT3 30B-A3B, Q4_K_M (**the entry**) | llama.cpp | **20** |
| Hy-MT2 7B, UD-Q4_K_XL | llama.cpp | 12–13 |

Hy-MT3 is a mixture of experts with 3 billion active parameters, so it is faster than the 7B although it is four times as
large. Five trial translations were right at a reading; quality was not graded.

## Images

**Time per image through llama-swap**, 768×768, engines of [software.md](../software.md); first image including
loading, second image warm:

| Entry | First image | Warm |
| --- | --- | --- |
| Mage-Flow Turbo | 10 s | 8 s |
| MiniMax-H3-Image, 2-step | 17 s | 12 s |
| Anima Turbo 1.2b | 22 s | 20–21 s |
| One Obsession (Anima) | 22 s | 20–21 s |
| FLUX.2 klein 4B | 24 s | 22 s |
| RealVisXL V5 Lightning | 27 s | 23 s |
| MOSS-Image | 28 s | 24 s |
| Anima Turbo | 27 s | 25 s |
| LUSTIFY ENDGAME | 31 s | 28 s |
| WAI-Illustrious | 31 s | 28 s |
| MiniMax-H3-Image | 36 s | 32 s |
| FLUX.2 klein 9B | 43 s | 39 s |
| RealArchvis XL | 48 s | 44 s |
| Iris-3B Turbo | 54 s | 48 s |
| Z-Image Turbo | 53 s | 50 s |
| Z-Image Turbo NSFW | 57 s | 54 s |
| Qwen-Image 2.1 Turbo / texfix | 64 s | 60 s |
| Ideogram 4.6 | – | 61–70 s |
| ERNIE-Image Turbo | 70 s | 66 s |
| Ming-Image | 89 s | 84 s |

**FLUX.3 klein steps**: with 8 steps instead of 16 the images are nearly identical, in about 30 s instead of 54 (warm).

**FLUX.3 styles as a description**: FLUX.3 klein was trained on captions of about 200 words and gives generic images
with a short prompt, so its styles are a 60–100-word English description by attributes (medium first, then
technique, named colours, stroke, texture, light), with no negative prompt. On 10 test images the long description was
much better than a short prefix for techniques, materials and historical crafts (Fumetto francese, Miniatura
medievale, Ricamo di Bayeux, 35 mm film), and brought nothing for a painter's touch (Pennellate impressioniste and
Vermeer stay as LoRA); Futurismo, Metafisica, Linoleografia and Cianotipia came out very well.

**sd.cpp builds compared**: total time per image, warm, machine idle, same entries on the two builds:

| Entry | Unsloth (12 threads) | leejet (24 threads) | Unsloth Q4_0 | leejet Q4_0 |
| --- | --- | --- | --- | --- |
| Anima Turbo 1.2 (same architecture as the 1.2b entry) | 21 s | 49 s | | |
| WAI-Illustrious (SDXL) | 39 s | 29 s | | |
| RealArchvis XL (SDXL) | 62 s | 40 s | | |
| MOSS-Image | 37 s | 70 s | 41 s | 39 s |
| Ming-Image | 88 s | 225 s | 96 s | 104 s |
| Ideogram 4 | 54 s | 127 s | | |
| Qwen-Image 2.1 (texfix) | 63 s | 159 s | fails | fails |

The leejet build is faster for SDXL models on this machine, the Unsloth build for the others, and Q4_0 brings no gain
on the Unsloth build.

Ideogram 4.6 runs on the leejet build, the one that supports it. With support added by hand, the Unsloth build takes
49–59 s instead of 61–70: the steps cost about the same (10.8–11.1 s against 11.3), the VAE less (4.5–5 s against 11–12).
The gain is not worth a hand-made build.

**Retouch entries**:

| Entry | Result |
| --- | --- |
| Background removal (BiRefNet lite, ONNX) | 3.4 s per image, 8 s from the tool including the start of the service; 0.5 GiB |
| Fine upscale x2 (SeedVR2 3B) | 672×880 → 1344×1760 in 3 min 11 s; peak 26 GiB |
| Upscale x4 (MoSR/ESRGAN, DGL job) | a few seconds |

**Styles at a glance** (LoRA styles): the LoRA add about 15 s to the 49 s of Z-Image. Pixel art on WAI does not give real pixel art,
Animazione 3D sometimes writes "DisneyIZT" into the image, Fumetto alla Manara looks little like Manara; the other
styles are recognisable.

## Lettering

Rewriting the words of an image with 🔤 Lettering on, on a technical drawing with many labels:

| Step | Result |
| --- | --- |
| Text lines found by RapidOCR (PP-OCRv6 small, CPU) | about 1.5 s for an 880×672 image |
| 27 blocks rewritten (texts by Gemma 4 without thinking, erase, typeset) | 11–16 s in all |
| The same with Gemma 4 thinking | over 80 s and out of tokens, so thinking is off |

The texts came out in Italian and in the tone asked for when the prompt carried them in quotes; without quoted texts
Gemma 4 alone wrote correct but plain ones. Without Lettering, FLUX.3 klein fills such a drawing with made-up,
unreadable labels. The scene flow of `image_with_text` (positions, stitching, 8 fonts, 9 cases with stand-in models)
passed every offline check.

## Image to SVG

Unlimited-SVG Q8_0 with the BF16 projector on llama.cpp, called by `image_to_svg`. A logo, an icon and a diagram came out
nearly identical to the original in 16–24 s each: 13–15 s to read the image, then 80–95 tokens/s.

**Resize filter** of the 2048×2048 canvas, on 13 real icons rendered at 32–128 px and a diagram with text, temperature 0;
the error is the mean difference per pixel from the original at 512 px:

| | Bicubic (**used**) | Lanczos |
| --- | --- | --- |
| Mean error | 5.6 % | 5.8 % |
| Closer to the original | 8 of 14 | 6 of 14 |
| Text in the diagram | right | one letter lost |

The difference in the error is small; seen side by side, the bicubic drawings are clearly better.

**In a chat** with Gemma 4 (64×64 icon, three runs of three turns): the first conversion always gives the same file and
"another version" a different one. When asked to convert the same image again Gemma 4 also asks for another version (3
of 3). It sometimes makes up an external image address; the tool then uses the image of the chat.

## Open WebUI prompt size and style names

A first message ("ciao") on Gemma 4 with the Image button off is a prompt of 76 tokens, counted by ik_llama.cpp: system
prompt, message and the time note. The tool descriptions come on top of it, counted with tiktoken `o200k_base`:

| Tool | Functions | Characters | Tokens |
| --- | --- | --- | --- |
| 🎨 Images (on by default) | `generate_image`, `edit_image` | 1742 | 480 |
| 🪄 Retouch (off by default) | `remove_background`, `upscale_image`, `image_to_svg` | 1323 | 353 |

With 🔤 Lettering on, the Images and Lettering tools together take about 860 tokens, against about 440 for Images
alone; `image_with_text` alone is about 380.

Style names: 36 requests passed to the real Images code with the real `stili` valve. "fumetto francese", "un fumetto
francese", "French comic", "bande dessinée" and "BD" give Fumetto francese; "come Tintin" and "ligne claire" give
Fumetto belga alla Tintin; "acquarello" gives Acquerello; "Corto Maltese" gives Fumetto alla Pratt; "fumetto" gives
Fumetto americano vintage; "stile Raffaello" gives Pittura a olio; "qualcosa di strano" gives no style.

## Open WebUI timings

Lines written by the ⏱ Timings filter above the answer (in Italian in the interface):

| Case | Line |
| --- | --- |
| Gemma 4, not loaded | 12 s · loading 6.1 s · reading 0.3 s (103 tokens) · thinking 4.6 s · answer 0.3 s · 211 tokens, 41.9 tokens/s |
| Gemma 4, loaded | 5.3 s · reading 0.0 s (1 token) · thinking 4.9 s · answer 0.3 s · 212 tokens, 40.3 tokens/s |
| Gemma 4 with Reasoning Off, after another model | 4.9 s · loading 4.2 s · reading 0.3 s (105 tokens) · answer 0.3 s · 13 tokens, 48.6 tokens/s |
