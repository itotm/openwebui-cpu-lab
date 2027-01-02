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
4. [Threads and engine of the chat entries](#threads-and-engine-of-the-chat-entries)
5. [Gemma 4 options](#gemma-4-options)
6. [Qwen4: files and options](#qwen4-files-and-options)
7. [Engine versions](#engine-versions)
8. [Janas in a container](#janas-in-a-container)
9. [Memory of the entries](#memory-of-the-entries)
10. [Reasoning selector](#reasoning-selector)
11. [Long document, tools and long context](#long-document-tools-and-long-context)
12. [Task model](#task-model)
13. [Helpers and Auto tools](#helpers-and-auto-tools)
14. [Queue](#queue)
15. [Translator](#translator)
16. [Books](#books)
17. [Images](#images)
18. [Lettering](#lettering)
19. [Image to SVG](#image-to-svg)
20. [Songs](#songs)
21. [Open WebUI prompt size and style names](#open-webui-prompt-size-and-style-names)
22. [Open WebUI timings](#open-webui-timings)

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
    title "Blind grade at temperature 0.7, on ik_llama.cpp"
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

All on ik_llama.cpp. The configuration runs Gemma 4, Qwen4 and Qwen3.6 on Janas; the speed there is
[below](#threads-and-engine-of-the-chat-entries). The GSQ file of the 🐲 Qwen4 entry is in
[Qwen4](#qwen4-files-and-options); the 🌍 Hy-MT3 translator ([below](#translator)) is not graded on these questions.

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
  slowly ([tools and long context](#long-document-tools-and-long-context)). The 🐲 Qwen4 and 🐉 Qwen3.6 entries run on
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

### Speed of the entries in use

The chat entries as they are in the configuration, all with the same script: three answers each, then the reading of a text of about 2,000
tokens, model already in memory, only the time of the engine, mean of three rounds. The same on the other server: [comparison](../../comparison.md#speed).

| Entry | Engine | Generation (tokens/s) | Prompt reading (tokens/s) |
| --- | --- | --- | --- |
| 💎 Gemma 4 26B-A4B | Janas | **46.1** | 444 |
| 🐉 Qwen3.6 35B-A3B | Janas, 1-bit output head | **55.6** | 376 |
| 🔓 Qwen3.6 35B-A3B uncensored | Janas | **58.1** | 390 |
| 🐲 Qwen4 35B-A3B (Swift GSQ) | Janas, 1-bit output head | **42.8** | 242 |
| 📄 Qwen3.6 35B-A3B documents 128k | ik_llama.cpp, MTP | **32.4** | 739 |
| 💻 NemoChonk Nano 95B-A7B | ik_llama.cpp | **14.7** | 373 |
| 🌍 Hy-MT3 30B | llama.cpp | **24.7** | 255 |
| Gemma 4 E2B (tasks) | llama.cpp | **24.6** | 1344 |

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

## Threads and engine of the chat entries

Same questions on an idle machine, medians. "CPUs" are the ones the server may use: "cores" are physical cores without
their second thread, and Janas chooses its own threads among them. The prompt has about 6000 tokens; the photo column is
the whole answer to a question about a photo.

**Gemma 4**, same GGUF and MTP file on both engines:

| Engine and CPUs | No thinking (tokens/s) | Thinking (tokens/s) | Prompt reading (tokens/s) | Photo |
| --- | --- | --- | --- | --- |
| ik_llama.cpp, `-t 6 -tb 12` | 32.8 | 47.2 | **624** | **3.4 s** |
| ik_llama.cpp, `-t 12 -tb 12` | 34.3 | 47.5 | 620 | 3.4 s |
| ik_llama.cpp, `-t 6 -tb 6`, 6 cores | 33.5 | 46.7 | 354 | 5.6 s |
| Janas, all CPUs (**the entry**) | **34.6** | **61.3** | 360 | 7.0 s |
| Janas, 12 cores | 34.0 | 60.1 | 353 | 6.8 s |
| Janas, 8 cores | 33.5 | 58.0 | 274 | 8.3 s |
| Janas, 6 cores | 32.8 | 55.6 | 216 | 9.2 s |
| Janas, 6 cores of CCD0 | 30.0 | 53.8 | 220 | 8.9 s |
| Janas, CCD0 with SMT (12 CPUs) | 30.6 | 54.0 | 233 | 8.8 s |

**The two Qwen on Janas**:

| Entry | CPUs | No thinking (tokens/s) | Thinking (tokens/s) | Prompt reading (tokens/s) |
| --- | --- | --- | --- | --- |
| 🐉 Qwen3.6 | all (**the entry**) | **34.9** | **59.2** | **357** |
| | 12 cores | 33.5 | 55.2 | 342 |
| | 6 cores | 33.2 | 53.5 | 231 |
| 🐲 Qwen4 | all (**the entry**) | **30.2** | **58.5** | **225** |
| | 12 cores | 29.9 | 54.7 | 222 |
| | 6 cores | 24.7 | 45.4 | 143 |

- Gemma 4 writes at the same speed on both engines without thinking and 30 % faster on Janas while thinking;
  ik_llama.cpp reads the prompt 1.7 times as fast and answers about a photo in half the time. The answers were right on
  both (7 of 7).
- In real chats, with the machine in use, Janas gives 38–44 tokens/s and ik_llama.cpp 40–43. In this test
  Janas had no picture cache ([now it has](#janas-in-a-container)).
- Fewer cores cost Janas mostly prompt reading (−40 % with 6), so the entries have no CPU limit.
- Peak memory: Gemma 4 20.6 GiB on ik_llama.cpp and 18.8 on Janas; Qwen3.6 22.6; Qwen4 36.6, of which a large part is
  the memory-mapped n-gram table (a file of 21.8 GB).

## Gemma 4 options

On ik_llama.cpp, except where the engine is named. Speed set at temperature 1.0, tokens/s:

| Variant | Tokens/s |
| --- | --- |
| MTP 2 with `-mtprot iq4_ks` | 37.1 |
| a: without `-mtprot` (the best on this engine) | **40.6** (+9 %) |
| b: + `--swa-compress` | 40.1, longer answers |
| c: `--cpu-range 0-11` (12 physical cores, `-t`/`-tb` 12) | 40.9 |
| c: 6 threads on CCD0 only / CCD1 only | 36.3 / 36.0 |
| d: `-thp` | 40.5 |
| e: MTP `n_max=3,p_min=0.6` | 42.6 (+5 %), but 40.5 s per answer against 34.5 |
| f: normal assistant Q8_0 | 32.9 |
| g: Google QAT assistant Q8_0 | 36.8 |
| h: `-ser 6,1` | 40.5 |

Variant e gives more tokens/s but longer answers, so more time per answer, and no better grade (−0.27). `--cpu-range`
works only when `-t` and `-tb` stay inside the range. The Q4_0 assistant, used on
Janas too, is faster than both Q8_0 ones.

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

The 🐲 Qwen4 entry uses the Swift version of the GSQ-RCO IQ3_XXS file on Janas, where the language fix removes the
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

**The builds in use** ([software.md](../software.md)) against the ones before them (ik_llama.cpp 30df28a3fa, the same Janas without
the local patches). Two answers of about 600 tokens per entry at temperature 0.7 through llama-swap, one prompt of about 6000 tokens,
idle machine; tokens/s, before → after:

| Entry | Generation | Prompt reading | What changed |
| --- | --- | --- | --- |
| 💎 Gemma 4 26B | 37.1 → 38.1–42.6 | 342 → 347 | picture cache, container memory (21.7 before, once other models had been used) |
| 🐉 Qwen3.6 | 47.1 → 43.5–54.6 | 332 → 328–337 | 4-bit output head; the lower value is the first answer after loading |
| 🐲 Qwen4 | 31.7 → 29.8–32.1 | 216 → 183–186 | |
| 🔓 Qwen3.6 uncensored | 35.8 → **53.9–59.3** | 553 → 346 | another model on another engine: abliterated on ik_llama.cpp → heretic on Janas |
| 📄 Qwen3.6 documents | 30.7 → 30.4 | 591 → **716** | ik_llama.cpp |
| 💻 Inkling 2 Mini, then replaced | 13.7 → 13.7 | 295 → 304 | ik_llama.cpp |
| 💻 NemoChonk Nano, the entry for code | 15.2 | 354 | in the place of Inkling 2 Mini |
| 🌍 Hy-MT3 | 17.5 → **20.0** on 880 tokens | 203 → 199 | bf16 tensors in Q8_0 |
| 💧 Gemma 4 E4B | 11.8 → **22.1** | 388 → **605** | Q8_0 → QAT UD-Q4_K_XL |
| Gemma 4 E2B | 23.8 → 23.7 | 1257 → 1248 | |
| 👁 Qwen3-VL 4B | 14.1 → 14.1 | 209 → 200 | |

Two runs of the same entry differ by up to 10 %. A Janas model is slower in the first answer after loading, while it brings its
experts into memory.

**KV cache of the Janas entries**, generation speed with the cache in 16 and 8 bits:

| Entry | `--kv 16` (**used**) | `--kv 8` |
| --- | --- | --- |
| 🐲 Qwen4 (Swift GSQ IQ3_XXS) | **40.8** tokens/s | 35.1 |
| 🐉 Qwen3.6 (Q4_K_M, `.jns`) | **40.9** tokens/s | 36.7 |

The ik_llama.cpp and llama.cpp entries keep the KV cache in 8 bits (`q8_0`), which halves its memory.

## Janas in a container

At the start Janas gives the experts the memory that is free. In a container with a limit it computes it from the cgroup:
`memory.max` − `memory.current` + the file cache, but of the cache it counted only `inactive_file`. The files of the models used
before stay in the *active* part, so after a few model changes the server believed that little memory was left, and kept most of the
experts on disk until the container was restarted:

| Gemma 4 26B, container limit 50 GiB | Free memory seen | Expert cache | Generation |
| --- | --- | --- | --- |
| just after the start of the container | 48 GiB | 13.1 GiB | 37.1 tokens/s |
| after using the other models | 14.7 GiB | 3.2 GiB | **21.7 tokens/s** |
| after using the other models, with the [patch](../config/ai-image/patch/janas-v2026.12.28-container-memory.patch) | 48.2 GiB | 13.1 GiB | **39.2 tokens/s** |

The patch adds `active_file`, as `MemAvailable` does outside containers (one line in `src/common/sysinfo_linux.c`). On a host without
containers the original is right. To check it, the log of the entry must say `expert cache 13.1 GiB` (Qwen3.6 20.4, Qwen4 13.0).

**Picture cache**: the second [local patch](../config/ai-image/patch/README.md) keeps the encoded pictures in memory. Three questions in
a row about the same photo, whole answers at temperature 0:

| Question | Original | With the cache |
| --- | --- | --- |
| first (the photo is new) | 11.7 s | 16.0 s |
| second | 9.3 s | **3.2 s** |
| third | 9.9 s | **2.1 s** |

The answers are identical. The first question depends on the state of the machine more than on the patch: the photo is encoded once in
both cases.

## Memory of the entries

Resident memory after reading 12,000 characters (and a photo, where the model reads images) and writing 80 tokens, against the size
declared to llama-swap, in GiB. The memory-mapped file can be dropped by the kernel; Janas maps nothing.

| Entry | Declared | Own memory | Memory-mapped file |
| --- | --- | --- | --- |
| 💎 Gemma 4 26B | 22 | 17.7 | 0 |
| 🐉 Qwen3.6 | 21 | 21.1 | 0 |
| 🔓 Qwen3.6 uncensored | 20 | 19.4 | 0 |
| 🐲 Qwen4 | 18 | 16.3 | 0 |
| 🌍 Hy-MT3 | 23 | 13.8 | 17.2 |
| 💻 NemoChonk Nano | 37 | 3.7 | 34.4 |
| 📄 Qwen3.6 documents | 35 | 4.2 | 21.2 |
| 💧 Gemma 4 E4B | 6 | 4.0 | 3.9 |
| 👁 Qwen3-VL 4B | 7 | 2.4 | 4.0 |
| Gemma 4 E2B | 7 | 0.3 | 4.7 |

Gemma 4 E4B takes 2 GiB more than it declares, on purpose: with 6 GiB it stays in memory beside Gemma 4 26B and FLUX.3 klein (22 + 6 + 15
of 44), and Gemma 4 26B leaves 4 of its GiB free.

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
[shared/comune/owui](../../shared/common/owui) (`titolo.txt`, `domande.txt`, `tag.txt`):

| Model | Valid JSON | Seconds per request |
| --- | --- | --- |
| Gemma 4 E2B Q8_0, no thinking (**the task model**) | 60/60 | 2.1 (about 1.3 warm on an idle machine) |
| LFM2.5 8B-A1B | 60/60 | 1.2 |

Gemma 4 E2B is slower but writes more precise titles, with Italian capitalisation, and search queries in Italian that
fit the question, where LFM2.5 often wrote them in English and sometimes off topic. With `--reasoning-budget 0`
Gemma 4 E2B thinks in the answer and breaks the JSON, so thinking is switched off in the chat template.

With the default Open WebUI templates, LFM2.5 8B-A1B gave 31/32 valid JSON in 37.8 s in all, and LFM3 1.7B 31/32 in
80.3 s (it thinks in English before answering).

## Helpers and Auto tools

The two small models the tools call, on llama.cpp:

| Helper | Loading | Warm | Resident memory |
| --- | --- | --- | --- |
| Gemma 4 E4B QAT UD-Q4_K_XL (choice of tools and image entries, notes, reading words back) | about 4 s with the first choice | 0.4 s per choice, 22 tokens/s | 7.9 GiB |
| Qwen3-VL 4B Q8_0 (parts of a drawing, titles read back) | 3.6 s | 32–38 s per drawing | 6.4 GiB |

🧰 Auto tools with Gemma 4 E4B, tools expected against tools chosen: 51 of 54 and 28 of 28 on the two sets of test
messages, 9 of 10 on new geometry cases (measured with the Q8_0 file and shorter instructions).

**One real chat for each kind of work**, through the API of Open WebUI with only 🧰 Auto tools on, version 0.4.9, Gemma 4 26B:

| Request | Tools switched on | Result | Whole answer | Generation |
| --- | --- | --- | --- | --- |
| a question in two lines | none | right | 38 s | |
| describe this photo | none | right | 21 s | |
| draw a fox at the bar, draft | Images | picture in 5 s | 27 s | 45.5 tokens/s |
| a bakery with the sign "Da Gino" | Lettering | sign spelled right, set into the scene | 2:37 | 42.6 |
| project of a sock-ironing machine, art déco, draft | Lettering | title and 9 of 12 labels with an arrow | 2:09 | 44.9 |
| remove the background of this photo | Retouch | failed, then fixed: see [queue](#queue) | 31 s | |
| upscale this photo | Retouch | done | 35 s | 40.5 |
| bar chart of three values | Documents | HTML, SVG, PNG | 11 s | 50.2 |
| 3-4-5 triangle with the squares on its sides | Documents | exact SVG and PNG | 1:41 | 48.2 |
| latest stable Debian, searching the web | Web | right | 21 s | 41.5 |
| sound of a squeaking door | Music, Sounds | done in 2.5 s | 14 s | 41.9 |
| 30-second pop song | Music, Sounds | done in 12 s | 49 s | 47.0 |
| one sentence for the translator | none (no tools) | right | 13 s | 21.3 |
| a question to the uncensored model | none | right | 21 s | 46.1 |

**The entries and functions of Images and Retouch 1.9.1**, same way, Auto tools 0.4.10:

| Request | Tools switched on | Result | Whole answer |
| --- | --- | --- | --- |
| put a red hat on the man of this photo | Images | done on Fibo 2.0 | 1:53 |
| the same, "with FLUX.2 klein 4B" | Images | done on FLUX.2 klein 4B | 1:05 |
| extend this photo at the sides | Retouch | done, no visible seams | 2:31 |
| upscale this photo with the best quality | Retouch | x2 with Kandinsky ImageSR | 2:37 |
| a scene in oil painting style, with Fibo | Images | painted on Fibo 2.0 | 57 s |
| a fox reading under a tree, with Krea 2 | Images | picture in 31 s | 44 s |
| film still of a taxi driver at night, with Juggernaut | Images | picture in 33 s | 1:03 |
| a lighthouse at sunset, "with 4 steps" | Images | 4 steps, 21 s | 55 s |

**Faults found and fixed** with these chats:

- Auto tools sent "put a red hat on the man of this photo" to Retouch, which cannot do it. Requests to put, remove or change something in a photo now go
  to Images.
- `edit_image` did not read the model named in the message, and used Fibo 2.0 all the same.
- With "con Juggernaut" Gemma 4 put the comic character of that name behind the taxi driver. Sending the prompt back was not enough: it took the name
  out and kept the figure. With the line Auto tools now adds for the chat model the driver was alone 2 times out of 2.

**Known limit**: Gemma 4 26B sometimes writes the call of the image tool in its answer instead of making it, so no image
comes. With "fammi un adesivo per…" (make me a sticker for…) it called the tool 1 time out of 4, with "disegna una volpe…"
(draw a fox…) 4 out of 4. ik_llama.cpp does the same, so it does not depend on the engine. Asking to *draw* the
sticker is the wording to try first.

## Queue

[ai_queue.py](../../shared/common/services/ai_queue.py) with the real models: while an image is drawn, a request to the task model passes in 3 s, and a chat sent
after the image waits for its end, in order of arrival.

**A fault found and fixed**: a request body passed on as it arrives lost its `Content-Length`, because the HTTP client sends a stream in
chunks. The background removal service reads `Content-Length`, saw 0 bytes and answered with an error. With
the length passed on, the same request takes 4.1 s. Servers that understand chunked bodies (sd-server, sa3-server) are not affected.

## Translator

| Model | Engine | Tokens/s |
| --- | --- | --- |
| 🌍 Hy-MT3 30B-A3B, Q4_K_M with the bf16 tensors in Q8_0 (**the entry**) | llama.cpp | **22.9** on short sentences, **20.0** on 880 tokens |
| Hy-MT3 30B-A3B, Q4_K_M as published | llama.cpp | 19.5 on short sentences, 17.5 on 880 tokens |
| Hy-MT2 7B, UD-Q4_K_XL | llama.cpp | 12–13 |

Hy-MT3 is a mixture of experts with 3 billion active parameters, so it is faster than the 7B although it is four times as
large. Five trial translations were right at a reading; quality was not graded.

## Books

"The Gift of the Magi" by O. Henry (public domain, 2061 words in 2 chapters), English to Italian, `recommended` quality:

| Step | Model | Time |
| --- | --- | --- |
| the book is read: author, characters, terms | Gemma 4 26B | 5:54 |
| summary of a chapter, who speaks to whom | Gemma 4 26B | 0:28 |
| translation, 4 blocks | Hy-MT3 | 4:09 |
| **whole book**, loading included | | **10:29** |

No paragraph was left untranslated, and the EPUB opens with its structure unchanged. The pace in
[config.json](../config/books/config.json) comes from this test (0.1 hours, plus 0.041 for every 1000 words): a novel of 100,000 words should take a
little more than 4 hours, not measured.

**A fault found and fixed**: with the reasoning off, as the filter sets it for Books, Gemma 4 did not call the tool in 4 chats out of 4: it
asked for the file, or said it had started. The text of the book reaches it as context, without a word about an attached file. With the
name of the file written before the question (`[attached: name.epub]`) it called the tool in 2 chats out of 2 and in 2 direct requests out
of 2, in half a second.

## Images

**Time per image through llama-swap**, 768×768, engines of [software.md](../software.md); first image including
loading, second image warm:

| Entry | First image | Warm |
| --- | --- | --- |
| Mage-Flow Turbo | 8 s | 7 s |
| RealVisXL V5 Lightning (SDXL) | 15 s | 14 s |
| MiniMax-H3-Image · 2-step pDMD | 19 s | 14 s |
| FLUX.2 klein 4B | 18 s | 17 s |
| Anima Turbo 1.2 | 19 s | 18 s |
| LUSTIFY ENDGAME DMD2 (SDXL) | 20 s | 18 s |
| Anima Turbo 1.2b | 18 s | 18 s |
| One obsession Anima v5 | 18 s | 18 s |
| DreamShaper XL Lightning (SDXL) | 23 s | 21 s |
| Stable Diffusion 1.5 + LCM | 22 s | 21 s |
| WAI-Illustrious v17 + DMD2 (SDXL) | 25 s | 22 s |
| Raehoshi illust XL 1.2 + DMD2 (SDXL) | 24 s | 22 s |
| SDXL 1.0 base + DMD2 | 24 s | 23 s |
| One Obsession v2.2 + DMD2 (SDXL) | 24 s | 23 s |
| Nova Comic XL v2 + DMD2 (SDXL) | 24 s | 23 s |
| MiniMax-H3-Image | 34 s | 30 s |
| Krea 2 Turbo + 2-step LoRA | 29 s | 27 s |
| MOSS-Image SFT + 4-step LoRA | 33 s | 31 s |
| FLUX.3 Image Klein | 34 s | 32 s |
| FLUX.2 klein 9B | 36 s | 33 s |
| RealArchvis XL v3 Lightning (SDXL) | 34 s | 33 s |
| Juggernaut-Moss Turbo | 33 s | 31 s |
| Fibo 2.0 Edit Turbo | 37 s | 39 s |
| Z-Image Turbo | 46 s | 43 s |
| Iris-3B Turbo | 51 s | 46 s |
| Z-Image Turbo NSFW v2 | 50 s | 48 s |
| Ideogram 4.6 dev + TurboTime | 55 s | 50 s |
| Qwen-Image 2.1 Turbo · texture-fix VAE | 55 s | 53 s |
| BEYOND REALITY 3.0 (Z-Image Turbo) | 59 s | 54 s |
| Qwen-Image 2.1 Turbo | 56 s | 55 s |
| ERNIE-Image Turbo | 62 s | 59 s |
| Ming-Image 0.2 Design | 78 s | 74 s |

**FLUX.3 klein steps**: with 8 steps instead of 16 the images are nearly identical, in about 30 s instead of 54 (warm).

**FLUX.3 styles as a description**: FLUX.3 klein was trained on captions of about 200 words and gives generic images
with a short prompt, so its styles are a 60–100-word English description by attributes (medium first, then
technique, named colours, stroke, texture, light), with no negative prompt. On 10 test images the long description was
much better than a short prefix for techniques, materials and historical crafts (Fumetto francese, Miniatura
medievale, Ricamo di Bayeux, 35 mm film); Futurismo, Metafisica, Linoleografia and Cianotipia came out very well.

**sd.cpp builds compared**: total time of `sd-cli` for one image, model loading included, machine idle, same entries on the two
builds of [software.md](../software.md). A build that was more than 1.5 times slower than the best one in the round before, or whose Q4 file is no
longer on the disk, was not measured again: its value is the one of the previous builds.

| Entry | Unsloth (12 threads) | leejet (24 threads) | Unsloth Q4_0 | leejet Q4_0 |
| --- | --- | --- | --- | --- |
| Anima Turbo 1.2 | 18 s | 57 s |  |  |
| Anima Turbo 1.2b | 18 s | 48 s |  |  |
| BEYOND REALITY 3.0 (Z-Image Turbo) | 61 s | 164 s |  |  |
| DreamShaper XL Lightning (SDXL) | 23 s | 27 s |  |  |
| ERNIE-Image Turbo | 61 s | 175 s |  |  |
| FLUX.2 klein 4B | 24 s | 53 s | 18 s | 54 s |
| FLUX.2 klein 9B | 36 s | 108 s | 41 s | 118 s |
| FLUX.3 Image Klein | 35 s | 185 s | 79 s | 84 s |
| Ideogram 4.6 dev + TurboTime | 51 s | 52 s |  |  |
| Iris-3B Turbo | 54 s | 49 s |  |  |
| Juggernaut-Moss Turbo | 33 s | 88 s |  |  |
| Krea 2 Turbo + 2-step LoRA (Q4_0 file) |  |  | 28 s | 84 s |
| LUSTIFY ENDGAME DMD2 (SDXL) | 19 s | 23 s |  |  |
| Mage-Flow Turbo | 9 s | 18 s |  |  |
| Ming-Image 0.2 Design | 77 s | 225 s | 96 s | 104 s |
| MiniMax-H3-Image · 2-step pDMD | fails | 19 s |  |  |
| MiniMax-H3-Image | fails | 35 s |  |  |
| MOSS-Image SFT + 4-step LoRA | 33 s | 70 s | 41 s | 39 s |
| Nova Comic XL v2 + DMD2 (SDXL) | 24 s | 28 s |  |  |
| One Obsession v2.2 + DMD2 (SDXL) | 24 s | 28 s |  |  |
| One obsession Anima v5 | 18 s | 48 s |  |  |
| Qwen-Image 2.1 Turbo · texture-fix VAE | 56 s | 159 s |  |  |
| Qwen-Image 2.1 Turbo | 55 s | 160 s | 61 s | 180 s |
| Raehoshi illust XL 1.2 + DMD2 (SDXL) | 24 s | 29 s |  |  |
| RealArchvis XL v3 Lightning (SDXL) | 34 s | 39 s |  |  |
| RealVisXL V5 Lightning (SDXL) | 15 s | 18 s |  |  |
| Stable Diffusion 1.5 + LCM | 52 s | 75 s |  |  |
| SDXL 1.0 base + DMD2 | 24 s | 29 s |  |  |
| WAI-Illustrious v17 + DMD2 (SDXL) | 24 s | 29 s |  |  |
| Z-Image Turbo | 46 s | 133 s | 60 s | 179 s |
| Z-Image Turbo NSFW v2 | 51 s | 133 s | 50 s | 148 s |

With ua1f8282 the Unsloth build is now the faster one for SDXL and SD 1.5 too (15-30 % less time, images practically identical to
leejet): those entries moved to it. leejet stays for MiniMax-H3 (the Unsloth build fails), Iris-3B (49 s against 54) and Ideogram 4.6, where
the Unsloth build takes the same time but gives a darker image with more contrast. Q4_0 brings no gain on the Unsloth build.

**Retouch entries**:

| Entry | Result |
| --- | --- |
| Background removal (BiRefNet lite, ONNX) | 3.4 s per image, 8 s from the tool including the start of the service; 0.5 GiB |
| Fine upscale x2 (Kandinsky ImageSR 2.0 Flash, the default) | 880×672 → 1760×1344 in 2 min 53 s; peak 9 GiB |
| Fine upscale x4 (Kandinsky) | 880×672 → 3520×2688 in 8 min 3 s; peak 9.8 GiB |
| Fine upscale x2 (SeedVR2 3B) | the same portrait in 2 min 32 s; peak 26 GiB |
| Extend an image (FLUX.3 klein + Outpaint LoRA at 1.5) | 880×672 → 1408×672 in 2 min 17 s, 880×672 → 16:9 with "a tall bookshelf" in 2 min 10 s; peak 12 GiB; no visible seams |
| Fix faces and hands (YOLOv8 + SDXL) | one portrait in 19 s |
| Upscale x4 (MoSR/ESRGAN, DGL job) | a few seconds |

On the same portrait Kandinsky keeps the colours and the skin of the original, where SeedVR2 raises contrast and saturation. It takes 14 % longer
and a third of the memory.

**Fibo 2.0, file formats**, `sd-cli`, 768×768, 4 steps, same seed, loading included:

| File | Unsloth (12 threads) | leejet (24 threads) |
| --- | --- | --- |
| INT8 ConvRot | 107 s | 351 s |
| **Q8_0 GGUF** (used) | **37 s** | – |
| Q4_K_M GGUF | 40 s | – |

The pictures of the three files are practically identical.

**Edits** of the portrait ("put a red hat on the man"), in real chats: 1 min 28 s with Fibo 2.0 (four steps of 20 s, peak 15.2 GiB), 40 s with FLUX.2 klein 4B. Face, clothes and background stay the same in both.

**A fault found and fixed**: the first background removal after the start of its service waited 90 s. The service answers one
connection at a time, and llama-swap (seen with v286) keeps the connection of its start check open for 90 s. Now the service closes the connection
after each answer (`HTTP/1.0`): the first removal takes 5 s.

### Q8_0 against Q5_1

Same engine and options as the entries, 880×672, seed 42, 12 threads, model in memory, two runs of each file in the order Q8_0, Q5_1, Q8_0, Q5_1
(they differ by 3.5 s at most):

| Model | Q8_0 (used) | Q5_1 | Q5_1 against Q8_0 | Peak memory Q8_0 → Q5_1 |
| --- | --- | --- | --- | --- |
| FLUX.3 klein | **32 s** | 49 s | +52 % | 10.6 → 9.1 GiB |
| Fibo 2.0 | **35 s** | 52 s | +47 % | 14.7 → 11.7 GiB |
| Fibo 2.0, edit of a photo | **83 s** | 115 s | +39 % | 15.8 → 12.9 GiB |
| Qwen-Image 2.1 Turbo | **54 s** | 83 s | +53 % | 18.3 → 16.2 GiB |

The pictures are equivalent. The likely reason: the engine picks its `zen4` library here, which has dedicated fast paths for Q8_0 and not for
Q5_1. On [server1](../../server1/tests/README.md#q5_1-files-and-the-full-size-draft) it is the other way round.

### Drafts and styles

| | Normal | With a style | Draft, full size | Edit of a photo |
| --- | --- | --- | --- | --- |
| FLUX.3 klein | 32 s | 33 s | 15 s | – |
| Fibo 2.0 | 35 s | 35 s | 21 s | 81 s |

880×672, model in memory. The draft is drawn with half the sides, enlarged and finished with one step at full size.

### Styles without a subject

Each style was asked to draw a red bicycle, on the model chosen for it. 150 styles of 554 (100 on Fibo 2.0, 50 on FLUX.3) added people, animals or
objects nobody asked for, or lost the bicycle: their description named a subject, a place or a typical scene. They were rewritten with technique,
line, colours, light and surface only, between "Art style:" and "Subject, shown alone and in full:", and drawn again: 134 were clean at the first try,
the other 16 at the second. In an edit the tool leaves that last sentence out.

## Lettering

🔤 Lettering in real chats, with Gemma 4 26B as the chat model and the scene on FLUX.3 klein:

| Request | Result | Time |
| --- | --- | --- |
| 9 projects in 7 styles | all drawn, 6–8 of 8 parts found | 2:10–2:51 each |
| 7 projects, one per style | all drawn, notes and captions in Italian | 171–237 s each |
| 20 projects, one per style added with 1.8 | all drawn | 142–215 s each, median 171 |
| a sock-ironing machine | title in the bottom right corner, 7 of 7 parts | project 2:17, whole answer 3:18 at 43.4 tokens/s |
| a grumpy pressure cooker | the name given by the chat model kept ("La Pentola Scorbutica"), right at the first reading; 5 of 6 parts found | project 1:54, whole answer 2:38 at 48.2 tokens/s |
| a cat with the caption "CIAO" | caption laid under the scene, spelled right | 1:27 |

Where the time of a project goes: the scene and the title take most of it; Gemma 4 E4B writes captions and side notes in
16–20 s, Qwen3-VL finds the parts in 32–38 s, and placing 2, 5, 14 or 20 labels takes 0.2–3.3 s. The models run one after
the other on purpose: with other models at work Qwen3-VL needs 3 minutes instead of 43 s.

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

## Songs

30 seconds of song in the genres added last, from the Music tool: Blues 44 s and Reggae 46 s (their adapters run on the
base variant, 50 steps), Country 28 s (a description without an adapter).

## Open WebUI prompt size and style names

A first message ("ciao") on Gemma 4 with no tools is a prompt of 75 tokens. The descriptions of the tools come on top of it
when they are on, counted with the chat template and the tokenizer of Gemma 4:

| Tool | Tokens |
| --- | --- |
| 🎨 Images | 394 |
| 🪄 Retouch | 302 |
| 🎵 Music | 418 |
| 🎛️ Remix | 331 |
| 🔊 Sounds | 414 |
| 📄 Documents | 462 |
| 🌐 Web | 145 |
| 💻 Machine (Open Terminal) | 1457 |
| all of these | 3923 |

Measured on slightly older versions of the tools; 🔤 Lettering was not in this count. This is why the chats start with no
tools and Auto tools adds only the ones a message needs.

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
