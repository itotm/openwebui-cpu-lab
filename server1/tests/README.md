# server1 — tests

[← server1](../README.md)

Results on the hardware of [hardware.md](../hardware.md) with the configuration of this repository: for each kind of
test only the most recent measurement of the models that are in the configuration. Times are wall-clock times through
llama-swap, the way Open WebUI calls the models, with the model already loaded unless noted.

Quality grades (0–10) were given **blind** by an LLM (Claude): all the answers or images for one question were graded
together, without the model names. Differences below about 0.3 are within the noise of one answer per question.

How these numbers compare with the first measurements: [progress.md](../progress.md).

## Contents

1. [Chat models](#chat-models)
2. [Inference engines on the CPU](#inference-engines-on-the-cpu)
3. [Images](#images)
4. [Video](#video)
5. [Songs (ACE-Step)](#songs-ace-step)
6. [Sounds](#sounds)
7. [Voices](#voices)
8. [Dictation](#dictation)
9. [Faces](#faces)
10. [Open WebUI](#open-webui)

## Chat models

30 questions in Italian (technical, reasoning, writing, languages, facts), one answer per model, temperature 0.7 as in
the configuration. Speed and time per answer are medians over the same 30 answers; the time includes thinking, which
was not capped. NemoChonk Nano, the entry for code, has [a test of its own](#programming-nemochonk-nano); Inkling 2 Mini, which it
replaced, stays in the tables of this page for comparison. "Qwen3.6 abliterated" is the uncensored version used before
[the heretic one](#uncensored-qwen36-abliterated-and-heretic). Speeds were measured with the memory at 3200 MT/s: at the 3333 MT/s
of [hardware.md](../hardware.md) chat generation is 2–4 % faster ([memory bandwidth](#memory-bandwidth)). The Qwen4
file of the configuration was graded in a separate test: see [Qwen4 on Janas](#qwen4-on-janas).

```mermaid
%%{init: {"themeVariables": {"xyChart": {"plotColorPalette": "#3b6ea8"}}}}%%
xychart-beta horizontal
    title "Blind grade, 30 questions"
    x-axis ["Gemma 4 26B-A4B", "Qwen3.6 35B-A3B Janas", "Qwen3.6 UD-Q4_K_XL", "Qwen3-VL 30B-A3B Thinking", "Qwen3.6 abliterated"]
    y-axis "grade (0-10)" 0 --> 10
    bar [8.15, 7.77, 7.18, 6.53, 6.2]
```

```mermaid
%%{init: {"themeVariables": {"xyChart": {"plotColorPalette": "#3b6ea8"}}}}%%
xychart-beta horizontal
    title "Generation speed"
    x-axis ["Qwen3.6 35B-A3B Janas", "Qwen3.6 abliterated", "Gemma 4 26B-A4B", "Qwen3.6 UD-Q4_K_XL", "Qwen3-VL 30B-A3B Thinking"]
    y-axis "tokens/s" 0 --> 30
    bar [28.3, 21, 20.4, 18, 15.6]
```

```mermaid
%%{init: {"themeVariables": {"xyChart": {"plotColorPalette": "#3b6ea8"}}}}%%
xychart-beta horizontal
    title "Time per answer (median, thinking included)"
    x-axis ["Qwen3.6 35B-A3B Janas", "Gemma 4 26B-A4B", "Qwen3.6 UD-Q4_K_XL", "Qwen3.6 abliterated", "Qwen3-VL 30B-A3B Thinking"]
    y-axis "seconds" 0 --> 250
    bar [75, 88, 149, 164, 213]
```

```mermaid
%%{init: {"themeVariables": {"quadrant1Fill": "#e3f0e3", "quadrant2Fill": "#eef2f8", "quadrant3Fill": "#f7eeee", "quadrant4Fill": "#f8f4e6", "quadrantPointFill": "#3b6ea8", "quadrantPointTextFill": "#1f2328"}}}%%
quadrantChart
    title Grade and speed
    x-axis Slower --> Faster
    y-axis Lower grade --> Higher grade
    Gemma 4: [0.52, 0.88]
    Qwen3.6 Janas: [0.90, 0.76]
    Qwen3.6 UD-Q4_K_XL: [0.40, 0.56]
    Qwen3-VL Thinking: [0.28, 0.34]
    Qwen3.6 abliterated: [0.55, 0.23]
```

Speed axis: 10 to 30 tokens/s; grade axis: 5.5 to 8.5.

| Model | Engine | Grade | Technical | Reasoning | Writing | Languages | Facts | Answers < 6 | Non-Latin characters | Tokens/s | s per answer |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Gemma 4 26B-A4B | ik_llama.cpp, MTP | **8.15** | 8.07 | 9.75 | 8.0 | 8.2 | 6.12 | 2 | 0 | 20.4 | 88 |
| Qwen3.6 35B-A3B Janas | Janas | **7.77** | 7.5 | 8.58 | 8.5 | 7.8 | 5.5 | 5 | 0 | 28.3 | 75 |
| Qwen3.6 UD-Q4_K_XL | ik_llama.cpp, MTP | **7.18** | 7.43 | 7.75 | 8.38 | 7.5 | 3.12 | 7 | 0 | 18.0 | 149 |
| Qwen3-VL 30B-A3B Thinking | ik_llama.cpp | **6.53** | 6.07 | 8.67 | 6.62 | 6.8 | 3.62 | 11 | 0 | 15.6 | 213 |
| Qwen3.6 abliterated | ik_llama.cpp | **6.20** | 5.36 | 6.75 | 7.75 | 7.9 | 1.62 | 10 | 0 | 21.0 | 164 |

- Areas: technical (Linux, Python, debugging, SQL, Bash, JSON), reasoning (logic, arithmetic, probability, clock angles),
  writing (e-mails, stories, summaries, explanations), languages (translations it↔en, it→cs, Italian grammar), facts
  (literary prizes, a book that does not exist).
- Facts are the weak point of every model: the best average in that area is 6.12. For facts the Web
  tool is needed.
- Gemma 4 was measured on ik_llama.cpp with MTP `n_max=2`; the configuration runs the same file on Janas, 23.1 tokens/s on
  the speed set ([comparison](#ik_llamacpp-and-janas)).
- Qwen3.6 UD-Q4_K_XL on ik_llama.cpp is the file and engine of the 📄 documents entry (there with a 128k context).

**Conversation** (5 turns, planning a school trip, blind grade): Gemma 4 7.5, Qwen4 (UD-Q4_K_XL file) 6, Qwen3.6
on Janas 5.

**Images in the chat**: Gemma 4, NemoChonk Nano and the other ik_llama.cpp entries with a projector read images; Qwen4
does not (Janas loads no projector for it). One picture and one question, thinking on: Gemma 4 45 s (290 prompt tokens),
Inkling 2 Mini 61 s (433 prompt tokens), both correct.

**Tools and long context**: Gemma 4 and Qwen3.6 on Janas call the right tool with the right parameters 8 times out of 8
and use the tool result in the next turn; both find 4 out of 4 facts hidden in documents of 11k and 25k tokens.

### Speed of the entries in use

The chat entries as they are in the configuration, all with the same script: three answers each, then the reading of a text of about 2,000
tokens, model already in memory, only the time of the engine. One round; Qwen4 measured again a few
minutes after loading, because it is slower while its file is still coming into memory. The same on the other server: [comparison](../../comparison.md#speed).

| Entry | Engine | Generation (tokens/s) | Prompt reading (tokens/s) |
| --- | --- | --- | --- |
| 💎 Gemma 4 26B-A4B | Janas | **23.2** | 148 |
| 🐉 Qwen3.6 35B-A3B | Janas, 1-bit output head | **29.9** | 159 |
| 🔓 Qwen3.6 35B-A3B uncensored | Janas | **30.1** | 150 |
| 🐲 Qwen4 35B-A3B (Swift GSQ) | Janas, 1-bit output head | **26.0** | 101 |
| 📄 Qwen3.6 35B-A3B documents 128k | ik_llama.cpp, MTP | **16.7** | 164 |
| 💻 NemoChonk Nano 95B-A7B | ik_llama.cpp | **7.6** | 82 |
| 🌍 Hy-MT3 30B | llama.cpp | **14.3** | 92 |
| Gemma 4 E2B (tasks) | llama.cpp | **22.6** | 705 |

### Speed, memory and loading

Earlier and longer test, before the 1-bit output head and the move of Gemma 4 to Janas.

Every chat entry of the configuration on its own server with the command line of its llama-swap entry, one at a time,
machine otherwise idle: P1 an explanation and P2 Python code, up to 1,500 tokens each (thinking included), P3 a summary
of a document of about 10k tokens; temperature of the entry, fixed seed, prompt cache off. Speeds are the engines' own
timings. The three Qwen entries on Janas and the translator were measured on the builds of the configuration, the others on
ik_llama.cpp 3fb19c50: the build of the configuration gives the same or a little more (see
[engine versions](#engine-versions)). The cold starts were measured with the previous files.

```mermaid
%%{init: {"themeVariables": {"xyChart": {"plotColorPalette": "#3b6ea8"}}}}%%
xychart-beta horizontal
    title "Generation speed, mean of P1 and P2"
    x-axis ["Qwen3.6 35B-A3B uncensored", "Qwen3.6 35B-A3B", "Qwen4 35B-A3B (Swift GSQ)", "Gemma 4 26B-A4B", "Qwen3-VL 30B-A3B Thinking", "Qwen3.6 35B-A3B · documents 128k", "Hy-MT3 30B (translator)", "Inkling 2 Mini 26B-A5B"]
    y-axis "tokens/s" 0 --> 35
    bar [31.8, 25.8, 22.6, 21.7, 18.3, 17.8, 13.8, 7.6]
```

| Entry | Engine | P1 tokens/s | P2 tokens/s | Mean | Prompt reading P3 (tokens/s) | Generation after P3 | First token P1 (s) | Drafts accepted |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Qwen3.6 35B-A3B uncensored | Janas | 29.9 | 33.6 | **31.8** | 129.0 | 28.2 | 0.6 | – |
| Qwen3.6 35B-A3B | Janas | 22.3 | 29.4 | **25.8** | 136.6 | 23.9 | 0.9 | – |
| Qwen4 35B-A3B (Swift GSQ) | Janas | 18.6 | 26.6 | **22.6** | 92.8 | 20.9 | 1.0 | – |
| Gemma 4 26B-A4B | ik_llama.cpp, MTP | 20.8 | 22.5 | **21.7** | 122.5 | 16.8 | 0.7 | 72 % |
| Qwen3-VL 30B-A3B Thinking | ik_llama.cpp | 18.4 | 18.3 | **18.3** | 93.2 | 11.7 | 0.6 | – |
| Qwen3.6 35B-A3B · documents 128k | ik_llama.cpp, MTP | 17.0 | 18.6 | **17.8** | 128.3 | 15.0 | 0.7 | 71 % |
| Hy-MT3 30B (translator) | llama.cpp | 13.8 | – | **13.8** | 84.5 | 8.3 | 2.2 | – |
| Inkling 2 Mini 26B-A5B | ik_llama.cpp | 7.6 | 7.6 | **7.6** | 75.7 | 6.9 | 1.5 | – |

Hy-MT3 got a paragraph and a text of about 2.5k tokens (3,419 prompt tokens) instead of P1–P3. The 📄 documents entry with
about 30k tokens (P4): reading 88.9 tokens/s (426 s before the first token), then 11.3 tokens/s.

Memory: resident size of the server process (anonymous = cache, buffers, experts copied in; file = weights mapped from the
page cache) and the KV cache size from the server log. Janas reads the experts through the page cache, so most of the model
does not show in its resident size.

| Entry | File (GB) | Resident max (GiB) | of which anonymous | of which mapped files | KV cache (MiB) |
| --- | --- | --- | --- | --- | --- |
| Qwen4 35B-A3B (Swift GSQ) | 36.8 | 39.4 | 39.4 | 0.0 | – |
| Qwen3.6 35B-A3B | 22.3 | 21.8 | 21.8 | 0.0 | – |
| Qwen3.6 35B-A3B uncensored | 20.4 | 20.0 | 20.0 | 0.0 | – |
| Gemma 4 26B-A4B | 15.7 | 19.0 | 5.5 | 13.5 | 3740 |
| Qwen3-VL 30B-A3B Thinking | 18.8 | 19.4 | 2.9 | 16.5 | 1632 |
| Qwen3.6 35B-A3B · documents 128k | 23.8 | 28.4 | 7.1 | 21.3 | 1632 |
| Inkling 2 Mini 26B-A5B | 18.3 | 20.9 | 20.9 | 0.0 | 3264 |
| Hy-MT3 30B (translator) | 18.8 | 30.5 | 13.0 | 17.5 | – |

Loading: "start" is the time until the server answers `/health`; Janas answers at once and reads the experts during the
first answers, so the first short answer counts too. Cold = first read after a boot (file not in the page cache), warm =
right after, with the file in memory.

| Entry | Cold start (s) | First short answer from the start (s) | Warm start (s) |
| --- | --- | --- | --- |
| Qwen4 35B-A3B (Swift GSQ) | 10.0 | 19.1 | 10.0 |
| Qwen3.6 35B-A3B | 1.5 | 25.5 | 1.0 |
| Qwen3.6 35B-A3B uncensored | 1.0 | 32.8 | 1.0 |
| Gemma 4 26B-A4B | 14.2 | 16.7 | 4.1 |
| Qwen3-VL 30B-A3B Thinking | 14.4 | 18.1 | 2.5 |
| Qwen3.6 35B-A3B · documents 128k | 28.0 | 31.5 | 11.6 |
| Inkling 2 Mini 26B-A5B | 11.5 | 20.4 | 11.5 |
| Hy-MT3 30B (translator) | 23.0 | 24.6 | 8.8 |

**KV cache q8_0 against f16** (`-ctk q8_0 -ctv q8_0`, as in the configuration for every text model), same tests:

| Entry | KV cache f16 → q8_0 (MiB) | Resident max (GiB) | Prompt reading P3 | Generation P1 | Generation after P3 |
| --- | --- | --- | --- | --- | --- |
| Gemma 4 26B-A4B | 7040 → 3740 | 22.2 → 19.0 | 111.4 → 122.5 (+10 %) | 20.7 → 20.8 | 16.6 → 16.8 |
| Qwen3-VL 30B-A3B Thinking | 3072 → 1632 | 20.8 → 19.4 | 80.1 → 93.2 (+16 %) | 17.9 → 18.4 | 9.8 → 11.7 (+19 %) |
| Qwen3.6 35B-A3B · documents 128k | 3072 → 1632 | 29.7 → 28.4 | 123.6 → 128.3 (+4 %) | 17.0 → 17.0 | 14.2 → 15.0 (+5 %) |
| Inkling 2 Mini 26B-A5B | 6144 → 3264 | 23.7 → 20.9 | 72.6 → 75.7 (+4 %) | 7.5 → 7.6 | 6.8 → 6.9 |

The q8_0 cache halves the cache memory; on the CPU speed stays the same or improves a little, most with long contexts
(the cache read at every token is half the size). With about 30k tokens the documents entry reads 79.3 → 88.9 tokens/s
and generates 9.8 → 11.3 tokens/s.

### Qwen4 on Janas

10 questions in Italian (code, reasoning, writing, translation, facts), temperature 0.7, thinking capped at 2048 tokens,
one answer per model, graded blind by two LLM graders (Claude) working separately; the grade is their mean. Each run
graded its own answers together, so grades of different runs are not comparable.

Swift is a fine-tune of Qwen4 35B-A3B that thinks less. Against the base model, both Q4 `.jns` files, with Gemma 4 as an
anchor (8.00 on the same questions):

| Qwen4 35B-A3B on Janas | Blind grade | s for 10 answers | Thinking |
| --- | --- | --- | --- |
| **Swift, Q4_K_M** | **7.85** | **792** | −31 % tokens |
| base, gq4km | 6.55 | 1093 | – |

Speed per token is the same on the two files: Swift answers sooner because it writes 26 % fewer tokens. Then Swift in
two quantizations, with the language corrector (`--langfix`) as in the configuration:

| Swift Qwen4 on Janas | Blind grade | Questions won | Chat tokens/s | s for 10 answers | Thinking tokens | Memory (GiB) | Tools |
| --- | --- | --- | --- | --- | --- | --- | --- |
| **GSQ-RCO IQ3_XXS** (the configuration) | **7.65** | **5** | **22.4** | **736** | ~9045 | 39.2 | 1/1 |
| Q4_K_M | 7.17 | 3 | 18.4 | 807 | ~7184 | 33.9 | 1/1 |

```mermaid
%%{init: {"themeVariables": {"xyChart": {"plotColorPalette": "#3b6ea8"}}}}%%
xychart-beta horizontal
    title "Swift Qwen4 on Janas, chat speed"
    x-axis ["GSQ-RCO IQ3_XXS", "Q4_K_M"]
    y-axis "tokens/s" 0 --> 25
    bar [22.4, 18.4]
```

- Two questions were a tie. GSQ thinks about a quarter more, so 22 % more tokens per second give 9 % less time.
- `janas-bench`: prompt reading 105.1 against 99.8 tokens/s, generation 13.4 against 10.5 without MTP drafts and 23.9
  against 18.7 with them.
- 6 more questions in Italian on topics that draw Chinese and Japanese words (Kyoto, Taipei, Chinese and Japanese tea,
  the Ming dynasty, plus a language model and a Debian backup): no character of other alphabets in the answers of the
  Q4_K_M file; the GSQ file wrote 35 Chinese characters, all in the answer on tea, as the original names of teas and
  processing steps.
- The memory is the resident size of `janas-server`: the GSQ `.jns` holds the Q8_0 n-gram table.
- In the configuration Qwen4 starts with the reasoning selector on Medium (2048 tokens), the cap of this test; High
  (4096) lets the hardest answers think longer.

The same repository has an IQ3_S file, 1.1 GB larger and closer to the full model (KL divergence about 20 % lower by its
author's figures). Both files converted with the same Janas v2026.12.16, a fresh calibration, runs in alternating order
and the command of the configuration:

| Swift Qwen4 GSQ-RCO on Janas | Blind grade | Questions won | Prompt reading | Generation, no drafts | with MTP, greedy | with MTP, sampled | Chat tokens/s | s for 10 answers | Memory (GiB) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| **IQ3_XXS** (the configuration) | **7.20** | **6** | 104.9 | **13.45** | **22.8** | **23.5** | **23.1** | 767 | 39.4 |
| IQ3_S | 6.83 | 3 | 104.9 | 13.1 (−2.6 %) | 21.9 (−3.9 %) | 21.65 (−7.9 %) | 22.4 (−3.1 %) | 763 | 40.4 |

- One question was a tie. The gap comes from a single question, where the Python program written by IQ3_S does not start;
  without it the grades are 7.28 and 7.03: equal quality within the noise, at a slightly lower speed. IQ3_XXS is used.
- On the 6 questions that draw Chinese and Japanese words IQ3_XXS wrote 26 characters of other scripts, all original
  names of teas and processing steps; IQ3_S none. Both call the image tool correctly.

**Long document**: a document of about 95k tokens with 4 hidden facts and 3 real questions, one request per entry, machine
otherwise idle:

| Entry | Prompt tokens | Reading (tokens/s) | Generation (tokens/s) | Minutes in all | Correct |
| --- | --- | --- | --- | --- | --- |
| 📄 Qwen3.6 · documents 128k (ik_llama.cpp) | 93,336 | 44.5 | 7.65 | 43 | **7/7** |
| Gemma 4 26B-A4B with a 128k context | 96,585 | 38.9 | 8.45 | 46 | 6/7 |

Both find the 4 hidden facts; Gemma 4 gets one real question wrong. With a 128k context Gemma 4 takes about 20 GiB more
memory, also for short chats, at the same speed: the documents entry stays on Qwen3.6.

### Translation

24 texts in 7 languages, half into Italian and half from Italian, graded blind by one LLM (Claude), so with a wider margin
than the chat grades; Hy-MT3 gets its official prompt, the chat models think before answering:

| Model | Grade | Into Italian | From Italian | s per text | Tokens/s | Grades < 7 |
| --- | --- | --- | --- | --- | --- | --- |
| Gemma 4 26B-A4B | **8.50** | 8.54 | 8.46 | 62 | 25.8 | 1 |
| Hy-MT3 30B-A3B (translator entry) | **8.33** | 8.21 | 8.46 | 11 | 11.8 | 3 |
| Qwen3.6 35B-A3B Janas | **8.29** | 8.54 | 8.04 | 67 | 32.4 | 1 |
| Hy-MT3 7B | **7.94** | 8.00 | 7.88 | 15 | 7.4 | 5 |
| Hy-MT2 7B | **7.48** | 7.17 | 7.79 | 15 | 7.8 | 6 |

```mermaid
%%{init: {"themeVariables": {"xyChart": {"plotColorPalette": "#3b6ea8"}}}}%%
xychart-beta horizontal
    title "Seconds per translated text"
    x-axis ["Hy-MT3 30B-A3B", "Hy-MT3 7B", "Hy-MT2 7B", "Gemma 4 26B-A4B", "Qwen3.6 35B-A3B Janas"]
    y-axis "seconds" 0 --> 80
    bar [11, 15, 15, 62, 67]
```

Hy-MT3 30B translates as well as the chat models in a sixth of the time. It runs on llama.cpp: on ik_llama.cpp the
speed is the same (11.6 tokens/s).

### Translating a novel

One real chapter (10,417 words, 196 paragraphs, English to Italian) through the code of a calibre plugin that translates
chapter by chapter with a glossary, forms of address, the author's style and a running summary. The versions were shuffled
at every paragraph and graded blind by one LLM (Claude): with one chapter and one judge this is an indication, not a precise
measurement. Hours and cost are estimates for a book of 145,043 words, from the power read at the wall socket and 0.35 €/kWh.
Index-Translate is on the server for this use only and is not in the configuration of this repository.

| Version | Errors of meaning | Errors of grammar | Literal renderings | Paragraphs without errors | Chapter | Book | Cost per book |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Reference: an earlier translation made with the plugin | 3 | 1 | 9 | 183 / 196 | | | |
| Hy-MT3 30B-A3B, 24k context | **5** | 29 | 19 | **146** / 196 | 91 min | 21 h | 1.37 € |
| Index-Translate 35B-A3B, 50 paragraphs per request | 17 | **11** | 29 | 144 / 196 | **26 min** | **6.0 h** | **0.33 €** |
| Gemma 4 26B-A4B | 18 | 36 | 36 | 116 / 196 | 27 min | 6.2 h | 0.42 € |
| Qwen3.6 35B-A3B | 23 | 55 | 89 | 73 / 196 | 29 min | 6.8 h | 0.43 € |

With 50 paragraphs per request Index-Translate loses two of them and the plugin does not notice; with 20 it loses none.

**In the producer's format.** The plugin sends a long system prompt and asks for JSON; Hy-MT3 and Index-Translate are made
for a short request of their own. Here Gemma 4 first writes the summary, the glossary and the forms of address (6 minutes per
chapter, included in the book), then the translator works on small pieces in its own format. 120 paragraphs, three versions
shuffled, graded more severely than the table above: the two tables do not compare with each other.

| Version | Errors of meaning | Errors of grammar | Literal renderings | Paragraphs without errors | Chapter | Book | Cost per book |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Hy-MT3, producer's format | **10** | 21 | **17** | **81** / 120 | 39 + 6 min | 10.5 h | 0.68 € |
| Index-Translate, plugin, 20 paragraphs per request | 18 | 16 | 21 | 69 / 120 | 25 min | 5.8 h | **0.31 €** |
| Index-Translate, producer's format | 23 | **13** | 24 | 69 / 120 | 18 + 6 min | **5.5 h** | 0.32 € |

```mermaid
%%{init: {"themeVariables": {"xyChart": {"plotColorPalette": "#3b6ea8"}}}}%%
xychart-beta horizontal
    title "Hours to translate a book"
    x-axis ["Index-Translate, producer's format", "Index-Translate, 20 paragraphs", "Index-Translate, 50 paragraphs", "Gemma 4 26B-A4B", "Qwen3.6 35B-A3B", "Hy-MT3, producer's format", "Hy-MT3, plugin"]
    y-axis "hours" 0 --> 24
    bar [5.5, 5.8, 6, 6.2, 6.8, 10.5, 21]
```

- Index-Translate at 20 paragraphs per request is the best compromise with the plugin as it is; Hy-MT3 makes fewer errors of
  meaning in both readings, and in its own format takes half the time.
- No model follows the given forms of address (*tu*, *Lei*, *voi*) reliably.
- **Automatic corrections are not worth it.** Gemma 4 or Qwen3.6 reread the draft and propose single changes, judged blind
  (228 in all). The bar was a third of the known errors removed and at most one new error every five removed: only Qwen3.6 on
  Index-Translate passes, barely, and mostly on words left in English.

| Draft and corrector | Changes | Remove an error | Add an error | Time per chapter |
| --- | --- | --- | --- | --- |
| Hy-MT3, Gemma 4, prompt aimed at the errors | 28 | 5 | 2 | 8 min |
| Hy-MT3, Gemma 4, generic prompt | 57 | 10 | 8 | 11 min |
| Hy-MT3, Qwen3.6, prompt aimed at the errors | 32 | 4 | 3 | 26 min |
| Hy-MT3, Qwen3.6, generic prompt | 69 | 10 | 4 | 16 min |
| Index-Translate, Gemma 4, prompt aimed at the errors | 15 | 3 | 1 | 7 min |
| Index-Translate, Qwen3.6, prompt aimed at the errors | 43 | 11 | 2 | 12 min |

**One model reads, another translates, a third judges.** The plugin can now send the producer's request to Hy-MT3 and give
each step to a model of its own. Three configurations, on the same 120 paragraphs in new shuffled versions; the judge was
the same, but the counts compare within this table only.

| Configuration | Errors of meaning | Errors of grammar | Literal renderings | Wrong form of address | Paragraphs with an error of meaning or grammar | Book | Cost per book |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Fast: Index-Translate alone, 20 paragraphs per request | 16 | **7** | **23** | 30 | 22 / 120 | **5.8 h** | **0.31 €** |
| Recommended: Gemma 4 reads the whole book, Hy-MT3 translates | 9 | 12 | 30 | 5 | 20 / 120 | 12.2 h | 0.73 € |
| Most accurate: Qwen3.6 also marks the doubtful paragraphs, Index-Translate redoes them, the better version stays | **7** | 9 | 26 | **4** | **15** / 120 | 15.6 h | 0.94 € |

```mermaid
%%{init: {"themeVariables": {"xyChart": {"plotColorPalette": "#3b6ea8"}}}}%%
xychart-beta horizontal
    title "Paragraphs with an error of meaning or grammar, out of 120"
    x-axis ["Most accurate", "Recommended", "Fast"]
    y-axis "paragraphs" 0 --> 25
    bar [15, 20, 22]
```

- The second opinion redid 42 paragraphs of the 196 of the chapter and replaced 22; it adds about three and a half hours to
  a book.
- Qwen3.6 finds 12 errors of meaning out of 18 among the 30 paragraphs it doubts most, Gemma 4 finds 6: the model that reads
  and the one that judges are separate settings.
- Reading the whole book first takes Gemma 4 74 minutes (measured) and settles 139 pairs of characters, one of them wrong.
  Hy-MT3 does not always follow the form it is given.
- The hours are estimated from one chapter, except the reading of the book.

### Reasoning levels

The levels of the reasoning selector (`thinking_budget_tokens`, as Open WebUI sends it), on 7 questions with a checkable
answer (17×23, a trick question, timetables, logic, a 12-step staircase, counting 1–1000, the digits of 2^50), fixed
seed, temperature of the entry. "Server" = no selector, only the `--reasoning-budget` of the entry's command line. Each
cell: mean thinking tokens · mean seconds per question.

| Entry | Off | Low (1024) | Medium (2048) | High (4096) | Server |
| --- | --- | --- | --- | --- | --- |
| Gemma 4 26B-A4B | 0 · 17 s | 699 · 50 s | 1123 · 60 s | 1732 · 85 s | 2156 · 102 s |
| Qwen4 35B-A3B (Swift GSQ) | 0 · 14 s (**6/7**) | 172 · 12 s | 172 · 12 s | 172 · 12 s | 172 · 14 s |
| Qwen3.6 35B-A3B (Janas) | 0 · 16 s | 1065 · 42 s | 1830 · 68 s | 2981 · 107 s | 1724 · 64 s |
| Qwen3.6 35B-A3B uncensored | 0 · 19 s | 1030 · 41 s | 1797 · 63 s | 2420 · 81 s | 1845 · 63 s |

Every level answers 7 out of 7 except Qwen4 without thinking (6 out of 7): these questions are too easy to separate the
levels, and show where the cap cuts. The cap is honoured by every engine; Qwen3.6 on Janas fills it almost every time
(at Low 7 answers out of 7 reach the cap), Gemma 4 about half the time, while Swift Qwen4 stops on its own after about
170 tokens. The configuration starts every entry on Medium.

### Task model

Gemma 4 E2B writes chat titles, tags, follow-up questions and search queries. With the real prompts of Open WebUI on 8
short conversations (car, recipe, a question in English, a Bash script, blood pressure, an image request, a trip,
"hello"), 4 tasks each, on ik_llama.cpp with a 16k context and no thinking:

| Model | File (GB) | Resident max (GiB) | Seconds per task | Generation (tokens/s) | Prompt reading (tokens/s) | Valid JSON |
| --- | --- | --- | --- | --- | --- | --- |
| Gemma 4 E2B UD-Q4_K_XL | 3.2 | 3.53 | 1.91 | 24.0 | 835.7 | 32/32 |

Titles are short ("Ricetta pasta alla Norma", "Script backup /etc"), follow-up questions are natural and in the
language of the chat.

### Small helper models

Two small models serve the tools, not the chat. **Choosing the tools** (🧰 Auto tools filter): the helper reads the message
and names the tools to switch on, with the instructions of
[auto_strumenti.py.modello](../../shared/comune/owui/auto_strumenti.py.modello). 90 messages in Italian with a known answer: 60
used while writing the instructions, 30 new; plain image requests count as "no other tool":

| Model | First 60 | 30 new ones | Median (s) | Slowest (s) |
| --- | --- | --- | --- | --- |
| Gemma 4 E4B Q8_0 | **58/60** | **28/30** | 1.3 | 3.4 |
| Gemma 4 E2B UD-Q4_K_XL | 46/60 | 22/30 | **0.35** | 0.7 |

The instructions decide as much as the model. Gemma 4 E4B with three versions of them, on the same 90 messages, on 15 real or
likely requests (stickers, covers, cards, corrections) and on 12 for charts and geometry:

| Instructions | 90 messages | 15 requests | 12 figures | Total of 117 |
| --- | --- | --- | --- | --- |
| first version (figures not named) | 86 | 12 | 3 | 101 |
| charts, diagrams and geometry to Documents | 84 | 14 | 10 | 108 |
| **the configuration**: the same, with clearer borders between tools and a rule in the code for figures | **88** | **14** | **11** | **113** |

The rule in the code: when the helper picks an image tool for geometry or a chart, Documents is used. Mistakes left: two
requests for instrumental music (Music and Sounds are switched on together, so they do no harm), "the project of a
machine that squeezes lentils" and "block diagram of a power supply", both taken for plain questions.

In a real chat the filter adds 1.5–1.7 s to a message, 3.7 s when the chat model has just been loaded. It switches on
nothing for a plain question; it keeps the tools of the earlier turns and adds the new one; if the helper does not answer
within 20 s the chat goes on without extra tools.

**The configuration uses the QAT version of Gemma 4 E4B** (UD-Q4_K_XL, trained to be quantized) instead of Q8_0. The same 117
messages one after the other, then a set of 199 messages with and without the checks that the code makes after the
helper (words to draw only when they are asked for, figures to Documents, cut-outs to Retouch):

| Gemma 4 E4B | File (GB) | RAM (GiB) | Generation (tokens/s) | Prompt reading (tokens/s) | 90 / 15 / 12 right | 117 messages (s) | 199 messages, helper alone | 199 messages, with the checks |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Q8_0 | 8.2 | 9.1 | 7.5 | 142 | 87 / 14 / 11 | 159 | 187 | 195 |
| **QAT UD-Q4_K_XL** (the configuration) | 4.2 | **7.8** | **13.5** | **173** | 86 / 13 / 11 | **97** | 182 | 193 |

Alone the QAT version is slightly less accurate; with the checks two messages out of 199 separate them, and every message
of the chat waits less.

**Choosing the image styles** (Images tool): 20 requests in Italian with known right entries, the catalogue of 346 lines in
the prompt. "Clear" = the model says whether one entry was plainly asked for. **Seeing** (Lettering tool): pointing at a
part of a picture, on sheets of thumbnails (24 cells) and on two labelled drawings (15 parts):

| Model (Q8_0, projector F16) | Right entries | "Clear" right | Median (s) | Sheets | Drawings | s per picture |
| --- | --- | --- | --- | --- | --- | --- |
| **Gemma 4 E4B** (chooses) | 19/20 | **20/20** | 8.3 | 24/24 | 9/15 | 29 |
| **Qwen3-VL 4B** (sees) | 20/20 | 19/20 | 16.7 | 24/24 | **15/15** | 28 |
| Qwen3.5 4B | 20/20 | 19/20 | 15.3 | 24/24 | 13/15 | 29 |
| Ministral 3 3B | 18/20 | 19/20 | 11.5 | 6/24 | 3/15 | 31 |
| Gemma 4 E2B UD-Q4_K_XL | 20/20 | 18/20 | 3.8 | – | – | – |

Gemma 4 E4B chooses the tools and the image entries, reads drawn words back and invents styles for Lettering; Qwen3-VL 4B
finds the parts of the drawings. Both stay loaded.

## Inference engines on the CPU

### ik_llama.cpp and llama.cpp

Same model files, 500-token answer at temperature 0 without thinking, after a 4,500-token prompt:

| Model | Engine | Generation (tokens/s) | Prompt reading (tokens/s) |
| --- | --- | --- | --- |
| Qwen3.6 35B-A3B UD-Q4_K_XL | ik_llama.cpp | 12.7 | 164 |
| Qwen3.6 35B-A3B UD-Q4_K_XL | ik_llama.cpp + MTP | **18.2** | 135 |
| Qwen3.6 35B-A3B UD-Q4_K_XL | llama.cpp | 9.6 | 80 |
| Qwen3.6 35B-A3B UD-Q4_K_XL | llama.cpp + MTP | 7.5 | 77 |
| Gemma 4 26B-A4B | ik_llama.cpp | 15.2 | 125 |
| Gemma 4 26B-A4B | ik_llama.cpp + MTP | **20.9** | 127 |
| Gemma 4 26B-A4B | llama.cpp + MTP | 16.0 | 88 |

```mermaid
%%{init: {"themeVariables": {"xyChart": {"plotColorPalette": "#3b6ea8"}}}}%%
xychart-beta horizontal
    title "Qwen3.6 35B-A3B, generation by engine"
    x-axis ["ik_llama.cpp + MTP", "ik_llama.cpp", "llama.cpp", "llama.cpp + MTP"]
    y-axis "tokens/s" 0 --> 20
    bar [18.2, 12.7, 9.6, 7.5]
```

On this CPU ik_llama.cpp reads prompts about twice as fast as llama.cpp and generates faster; speculative decoding with
the model's MTP head adds 37–43 % on ik_llama.cpp and slows llama.cpp down on Qwen3.6.

### ik_llama.cpp and Janas

Six questions with thinking (the speed set), median generation speed and time per answer:

| Model | Engine | Tokens/s | s per answer |
| --- | --- | --- | --- |
| Gemma 4 26B-A4B QAT | ik_llama.cpp + MTP (n_max 3, p_min 0.6) | 20.9 | 74 |
| Gemma 4 26B-A4B QAT | Janas (Q4_0 .jns + MTP) | 23.1 | 64 |
| Ornith 1.5 35B-A3B | ik_llama.cpp + MTP (n_max 3) | 19.1 | 98 |
| Ornith 1.5 35B-A3B | Janas + MTP | 23.0 | 92 |
| Ornith 1.5 35B-A3B | Janas without MTP | 18.0 | – |
| Qwen3.6 35B-A3B Q4_K_M | Janas | 26.1 | 81 |
| Qwen3.6 35B-A3B Q4_K_M | Janas, thinking off | 21.6 | 33 |

```mermaid
%%{init: {"themeVariables": {"xyChart": {"plotColorPalette": "#3b6ea8"}}}}%%
xychart-beta horizontal
    title "Generation speed, speed set"
    x-axis ["Qwen3.6 Janas", "Gemma 4 Janas", "Ornith Janas", "Gemma 4 ik", "Ornith ik"]
    y-axis "tokens/s" 0 --> 30
    bar [26.1, 23.1, 23, 20.9, 19.1]
```

Janas is 10–20 % faster than ik_llama.cpp on the same model. In the blind test the Janas conversions graded lower than
the ik_llama.cpp versions: 7.72 against 8.15 for Gemma 4, 6.37 against 6.60 for Ornith (temperature 1.0). Qwen4 grades the
same on both engines, 7.55 on Janas and 7.52 on ik_llama.cpp in the same blind run, and Janas is 21 % faster with a shorter
wait:

| Qwen4 35B-A3B | Tokens/s | s per answer | Available RAM (GiB) | Reads images |
| --- | --- | --- | --- | --- |
| Janas v2026.12.09, base gq4km `.jns` + MTP | **17.5** | **101** | 73.0 | no |
| ik_llama.cpp 0af42f7cc, UD-Q3_K_XL + MTP, `-t 20` | 14.4 | 161 | 97.7 | yes |
| the same with DFlash2 drafts, `n_max` 2 | 10.1 | 241 | 96.2 | yes |
| the same with DFlash2 drafts, `n_max` 4 | 9.2 | 266 | 96.1 | yes |

Available RAM is what is left with the model loaded; ik_llama.cpp maps the file, and the disk cache counts as available.

The abliterated Qwen3.6 (uncensored entry) on the two engines, same Q4_K weights, two questions of the speed set (mean).
Part of the shorter wait comes from the thinking cap, which the ik_llama.cpp run did not have:

| Entry | Tokens/s | s per answer | Tokens per answer | Reads images |
| --- | --- | --- | --- | --- |
| Qwen3.6 abliterated, Janas v2026.12.10, thinking capped at 2048 | **31.5** | **72** | 2220 | no |
| Qwen3.6 abliterated, ik_llama.cpp 0af42f7cc, no cap | 22.9 | 173 | 3940 | yes |
| Qwen3.6 35B-A3B, Janas, same two questions | 30.8 | 60 | 1816 | no |

**Gemma 4 26B on the two engines, same GGUF.** Janas opens the GGUF of ik_llama.cpp directly; for images it needs a
`.vision.jns` beside it, made from the projector. 28 answers on three tasks with a checkable result (a book that does not
exist, a backup script run for 20 simulated nights, a systemd unit with a time limit), then reading of pictures with known
content (a receipt, a chart, a dense page):

| Test | ik_llama.cpp + MTP | Janas + MTP |
| --- | --- | --- |
| Right answers (book, script, unit) | 10 of 28 (1/10, 4/8, 5/10) | 9 of 28 (2/10, 6/8, 1/10) |
| Speed in those answers (tokens/s) | 20.7 | **22.2** |
| Distance from the F16 weights on 9 texts | same | same |
| Pictures at 280 tokens: receipt, chart, dense page | 6/6, 8/8, 11/12 | 6/6, 8/8, 11/12 |
| Dense page at 1120 tokens | 12/12 in 70 s | 12/12 in **47 s** |
| First question on the receipt / second question | **10.9 s / 1.8 s** | 22.1 s / 19.5 s |

The two engines make the same mistakes and the totals are equal, so the lower blind grade above is within chance. Janas
generates a little faster, but takes twice as long for the first answer on a picture and reads the picture again at every
further question.

In the configuration Gemma 4, Qwen4 and Qwen3.6 run on Janas; ik_llama.cpp runs the 128k documents entry of Qwen3.6,
Inkling 2 Mini, Qwen3-VL 30B and the task model.

### Output head at 4 bits (Janas)

`JANAS_HEAD_BITS=4` makes Janas use a 4-bit copy of the output head, the last matrix, read in full for every token. The
same 10 questions in Italian with the two heads; answers graded blind by two independent judges, in shuffled pairs:

| Entry | Speed, normal → 4 bits (tokens/s) | 10 questions (s) | Grade, normal → 4 bits |
| --- | --- | --- | --- |
| Qwen3.6 35B-A3B | 26.9 → **28.9** (+7 %) | 692 → 693 | 7.62 → 7.45 |
| Qwen3.6 35B-A3B uncensored (heretic) | 30.9 → **31.4** (+2 %) | 621 → 654 | 7.38 → 7.55 |
| Swift Qwen4 35B-A3B | 21.1 → 21.3 (+1 %) | 764 → 631 | **7.03** → 5.95 |

The times also depend on the length of the answers. On the two Qwen3.6 entries the grades move by 0.17 in opposite
directions, which is within chance. Four launches of Qwen3.6 in alternating order (normal, 4 bits, 4 bits, normal), with
the same requests and 9,140 tokens each, confirm the gain: 25.6 → 27.1 tokens/s (+5.8 %). On 8 programming tasks with 87
automatic checks Qwen3.6 passes 60 with the normal head and 75 with the 4-bit one.

Swift Qwen4 gets worse in 9 questions out of 10 and passes 69 checks instead of 72: it keeps the normal head. Both
Qwen3.6 entries use the 4-bit one.

### Output head at 1 bit (Janas)

A change of ours to Janas: a 1-bit copy of the output head picks 1024 candidate words, and only those rows are then computed with the
real head. While a model writes a tool call, with grammars and with token probabilities, the whole head is used. Greedy and sampled
text, helper machines stopped, model already in memory:

| Entry | In use before → 1-bit head (tokens/s) | With tools on | Blind grade, before → 1-bit head |
| --- | --- | --- | --- |
| Swift Qwen4 35B-A3B | 20.4 → **23.7** (+16 %) | 21.3 → 24.3 (+14 %) | 6.77 → 6.90 |
| Qwen3.6 35B-A3B (4-bit head before) | 25.3 → **27.0** (+6 %) | 29.7 → 31.5 (+6 %) | 6.93 → 7.04 |

- Grades: 24 questions in Italian, two runs, two judges. Differences +0.13 (from −0.06 to +0.33) and +0.11 (from −0.15 to +0.33): equal
  quality. They were given on v2026.12.16; the speeds are those of v2026.12.28, in use now.
- Tool calls 16 out of 16; same scores in the programming tasks. Prompt reading does not change.
- Not used on Gemma 4, where the candidates miss too many of the right words.

### Gemma 4 with 7 experts

`JANAS_EXPERTS=7` uses 7 experts per token instead of 8: 21.7 → 22.7 tokens/s (+5 %), same memory. Blind grade on 24 questions, two runs,
two judges: 7.58 with 8, 7.56 with 7 (difference −0.02, from −0.31 to +0.30). The rule, written before the grades, was to accept a loss of
at most 0.2: 7 experts are in use. An IQ4_XS file was tried too and not used.

### Uncensored Qwen3.6: abliterated and heretic

Two versions without refusals, both on Janas with the MTP block, on the same 10 questions, graded blind:

| Version | File (GB) | Grade | 10 questions (s) |
| --- | --- | --- | --- |
| **heretic**, i1-Q4_K_S (the configuration) | 20.4 | **7.47** | **609** |
| abliterated by huihui-ai, Q4_K | 21.7 | 6.22 | 788 |

Heretic against the Qwen3.6 of the configuration, reasoning capped at 2,048 tokens: 24 general questions asked twice and graded
blind by three judges, 8 programming tasks run three times:

| Model | Grade | Seconds per answer | Checks passed | Tasks fully passed | Seconds per task |
| --- | --- | --- | --- | --- | --- |
| Qwen3.6 35B-A3B (the configuration) | **7.32** | 78 | **230 / 261** | **16 / 24** | 94 |
| Qwen3.6 uncensored, heretic | 7.14 | **70** | 222 / 261 | 12 / 24 | **80** |

On general questions the difference is within chance (−0.19, 95 % interval from −0.53 to +0.15); on code the uncensored one does a
little worse. It is 10–15 % faster.

### Programming: NemoChonk Nano

8 tasks in Python and SQL with 87 automatic checks that the model does not see, requests in Italian, temperature 0.7. NemoChonk
Nano 95B-A7B (GSQ-RCO IQ3_XXS) takes the place of Inkling 2 Mini as the entry for code:

| Model | Checks passed | Tasks fully passed | Runs | Tokens/s | Memory (GiB) |
| --- | --- | --- | --- | --- | --- |
| **NemoChonk Nano 95B-A7B** (the configuration) | **87 and 86 / 87** | **8 / 8** in the first run | 2 | 7.5 | 35 |
| Qwen3.6 35B-A3B (Janas) | 77 / 87 | 5.3 / 8 | 3, mean | **28.9** | 22 |
| Qwen4 35B-A3B (Swift GSQ) | 72 / 87 | – | 1 | 21.1 | 38 |
| Agent-Venus | 67 / 87 | 4 / 8 | 1 | 18.6 | 29 |
| Inkling 2 Mini | 64 / 87 | 6 / 8 | 1 | 8.8 | 20 |
| Nemotron Cascade 3 30B-A3B | 49 / 87 | 2 / 8 | 1 | 16.7 | – |

```mermaid
%%{init: {"themeVariables": {"xyChart": {"plotColorPalette": "#3b6ea8"}}}}%%
xychart-beta horizontal
    title "Programming checks passed, out of 87"
    x-axis ["NemoChonk Nano, 2 runs", "Qwen3.6, 3 runs", "Qwen4 Swift", "Agent-Venus", "Inkling 2 Mini", "Cascade 3"]
    y-axis "checks" 0 --> 87
    bar [86.5, 77, 72, 67, 64, 49]
```

- One run can mislead: the same model has gone from 54 to 81 checks between two runs. Only NemoChonk and Qwen3.6 have more than one.
- The only check NemoChonk missed in two runs is an empty CSV file, for which it does not return an empty list.
- With the requests in English Cascade 3 passes 57 checks and 5 tasks, Inkling 2 Mini 65 checks and 5 tasks. In Italian Cascade
  translates the names of the functions it is asked to write.
- Agent-Venus calls tools as well as Qwen4 (12 out of 12); it was tried for that and not kept.
- Pictures: a screenshot of an error, a table to copy as JSON, a shop sign. NemoChonk and Inkling are right on all three;
  NemoChonk takes 182, 81 and 36 s and up to 37.9 GiB, Inkling 202, 148 and 18 s and 21.1 GiB.

### Speed with the model fully in memory

`/health` answers before Janas has read all the experts, and an answer written meanwhile is slower. Measured after waiting for
the loading to end (300 s for the two Janas models):

| Model | Explanation | Story | Document | Memory (GiB) |
| --- | --- | --- | --- | --- |
| Qwen4 35B-A3B (Swift GSQ) | 19.7 | 16.8 | 19.3 | 38 |
| Agent-Venus | 17.5 | 15.1 | 16.3 | 29 |
| Inkling 2 Mini | 8.8 | 8.8 | 7.6 | 20 |
| NemoChonk Nano | 7.8 | 7.8 | 7.6 | 35 |

Qwen4 had shown 13–16 tokens/s in a night of tests and seemed to have slowed down: it was being measured while it loaded. With
the long questions of [the speed table](#speed-memory-and-loading) it gives 19.4 and 27.7 tokens/s, as before.

The same with the three questions of [the entries in use](#speed-of-the-entries-in-use), Qwen4 on v2026.12.28:

| When | Generation (tokens/s) | Prompt reading (tokens/s) |
| --- | --- | --- |
| just loaded, after another chat model had been measured | 17.4 | 46 |
| just loaded again, 20 minutes later | 20.7 | 98 |
| after four minutes without requests | **26.0** | **101** |

Janas fills its expert cache in the background one expert at a time, and only while no request is being answered: with questions one
after the other the experts are read during the answers instead. The `warming` state of `/health` does not help: when the answers fill
the cache first, it stays `warming` for good.

### Swift Inkling 2 Mini, tried and not used

Swift Inkling 2 Mini (GSQ-RCO IQ3_S, 11.4 GB) thinks less than Inkling 2 Mini and is a third smaller. Both on ik_llama.cpp with
the same cap on the thinking (1,536 tokens); answers in Italian graded blind by two judges:

| Model | Generation (tokens/s) | Checks passed | Tasks fully passed | 8 programming tasks (s) | Grade, 10 questions | 10 questions (s) |
| --- | --- | --- | --- | --- | --- | --- |
| **Inkling 2 Mini** (then in the configuration) | 7.5 | **64 / 87** | **6 / 8** | 2483 | **7.33** | 1835 |
| Swift Inkling 2 Mini | **9.1–9.4** | 61 / 87 | 4 / 8 | **1600** | 6.40 | **768** |

The entry was there for code, where the original completes more tasks.

### Picture cache in Janas

A client sends the whole conversation at every message, pictures included, and Janas encodes every picture again each
time. The configuration runs Janas v2026.12.28 with one change of our own: the encoded pictures stay in memory (64 MB, key: the
SHA-256 of the file and the token limit). Gemma 4 26B-A4B, 880×672 pictures, temperature 0, seconds before the first token:

| Request | Original | With the cache |
| --- | --- | --- |
| New picture | 21.4 | 21.3 |
| Second question about the same picture | 17.3 | **2.1** |
| New picture in a chat that already has one | 34.2 | **19.0** |
| The same two pictures in the other order | 34.1 | **3.6** |
| Known picture in another chat | 17.0 | **1.9** |
| Text only | 0.4 | 0.4 |

The answers are identical word for word in every step, and the server takes the same memory (17.3 GiB).

### Picture detail in Gemma 4

Gemma 4 on Janas reads a picture as at most 280 tokens by default (`vision.max_soft_tokens` in the `.vision.jns` file). With 560:

| Picture | 280 tokens | **560 tokens** (in use) |
| --- | --- | --- |
| dense page of text, words read | 85 % | **97.5 %** |
| dark screenshot, words read | 93 % | **99 %** |
| first answer on a new picture starts after | 18 s | 40 s |

### Qwen3.6 35B at 4 bits throughout, tried and not used

A Q4_K_S made here with `llama-quantize` from the Q8_0 with the MTP block and the importance matrix of
`unsloth/Qwen3.6-35B-A3B-MTP-GGUF`, on Janas against the Q4_K_M of the configuration, both with the 4-bit output head. Answers in
Italian graded blind by two judges; the 8 programming tasks run with three seeds:

| Qwen3.6 35B-A3B | File (GB) | Generation (tokens/s) | Grade, 10 questions | 10 questions (s) | Checks passed | Tasks fully passed | 24 programming tasks (s) |
| --- | --- | --- | --- | --- | --- | --- | --- |
| **Q4_K_M** (the configuration) | 22.3 | 27.3 | 7.10 | 693 | **230 / 261** | **16 / 24** | 2262 |
| Q4_K_S made here | 20.4 | **31.3** | 7.30 | **645** | 206 / 261 | 11 / 24 | 2223 |

It writes 15 % faster and the grades are equal within chance, but it does worse at code with two seeds out of three, and on
code it does not even save time.

### Other draft models for Gemma 4 26B, tried and not used

Three alternatives to the MTP assistant of the configuration, on Janas with the same prompts:

| Draft | Generation against the configuration |
| --- | --- |
| the same, with a draft vocabulary of 65,536 tokens (`JANAS_DRAFT_VOCAB=65536`) | +0.1 % |
| D-PACE (`Scientist42/gemma-4-26B-A4B-it-mtp-dpace-Q4_0-GGUF`) | −0.3 % |
| fresh-astra (`oneiron-dev/gemma-4-26B-A4B-it-MTP-GGUF`), its F16 tensors rewritten as Q8_0 so that Janas opens it | −11.9 % |

### Hy-MT3 30B with Q8_0 in place of BF16

The published Q4_K_M keeps 146 tensors in BF16. Rewritten as Q8_0 with [bf16_q8.py](../scripts/bf16_q8.py), the model
translates at 14.3 tokens/s instead of 12.0 and takes 30.5 GiB instead of 31.2. Of four translations one is identical and the
others differ in small details.

### Engine versions

Same entries and parameters on two builds of each engine: chat with 6 questions at temperature 0.7 and a fixed seed
(median), images with the same prompt and seed.

| Entry | Builds compared | Generation P1 (tokens/s) | Prompt reading P3 (tokens/s) | Generation after P3 |
| --- | --- | --- | --- | --- |
| Gemma 4 26B-A4B | ik_llama.cpp 3fb19c50 → 30df28a3f | 20.8 → **22.3** | 122.5 → 122.3 | 16.8 → 17.3 |
| Qwen3-VL 30B-A3B Thinking | ik_llama.cpp 3fb19c50 → 30df28a3f | 18.4 → 18.3 | 93.2 → 93.5 | 11.7 → 11.7 |
| Qwen3.6 · documents 128k | ik_llama.cpp 3fb19c50 → 30df28a3f | 17.0 → 17.3 | 128.3 → 129.4 | 15.0 → 15.3 |
| Inkling 2 Mini 26B-A5B | ik_llama.cpp 3fb19c50 → 30df28a3f | 7.6 → 7.5 | 75.7 → 73.2 | 6.9 → 6.9 |
| Qwen4 35B-A3B (Swift GSQ) | Janas v2026.12.11 → v2026.12.15 | 19.0 → 18.9 | 92.7 → 92.8 | 21.5 → 22.3 |
| Qwen4, KV cache k8v4 | Janas v2026.12.11 → v2026.12.15 | 19.0 → 19.1 | 92.7 → 83.0 | 21.5 → 21.8 |
| Qwen3.6 35B-A3B | Janas v2026.12.11 → v2026.12.15 | 25.5 → 25.6 | 138.6 → 138.4 | 23.2 → 22.3 |
| Qwen3.6 uncensored | Janas v2026.12.11 → v2026.12.15 | 26.9 → 26.6 | 129.8 → 133.5 | 26.9 → 25.7 |

Same tests as [speed, memory and loading](#speed-memory-and-loading). Only Gemma 4 gains clearly (+7 % in generation);
the rest moves by a few percent, within the noise of one run. Janas' `k8v4` cache (4-bit values) reads the prompt 10 %
slower on Qwen4 and is not used. The configuration runs ik_llama.cpp 8de58eeb9 and Janas v2026.12.28 with `--kv 8`.

llama.cpp v1.1.1 → v1.2.0 (Hy-MT3 30B and EmbeddingGemma 2): the same translation of a paragraph, 12.1 tokens/s on v1.2.0,
and identical embedding vectors (768 dimensions, cosine 1.0).

Images and sounds are identical byte for byte on the two builds of each engine:

| Engine | Builds compared | Entry: seconds |
| --- | --- | --- |
| stable-diffusion.cpp | master-1203 → master-1213 | MiniMax-H3 162 → 164, RealArchvis 118 → 118 |
| stable-diffusion.cpp, Unsloth | ucfeb012 → u1cffa3d | Z-Image Turbo 90 → 90, FLUX.2 klein 4B 46 → 46 |
| audio.cpp | v0.9.7 → main efef6322 | MOSS-SoundEffect 181 → **162**, MiDashengLM-Gen 26 → 26 |

The configuration runs later builds, taken without measuring them against the previous ones: ik_llama.cpp 8de58eeb9,
stable-diffusion.cpp master-1350 and Unsloth ua1f8282, sa3.cpp 5e04b64, audio.cpp cc24933d, llama-swap v286. Every kind of
entry was tried once through the real tools: six chat models, voice, dictation, every image entry, upscaling, face repair,
faces, sounds, songs, video. What came out:

- MiniMax-H3 video does not start on the Unsloth build, which takes it for P-H3-Image and asks for another VAE: it stays on
  the leejet build. LTX works on Unsloth: 576×320, 8 steps in 6 min 5 s with the model already loaded.
- MiniMax-H3 images from master-1248 and master-1350 are identical, with the same times.
- Faces had stopped working at master-1248, which moved the job status from `/sdcpp/v1/dgl/jobs/<id>` to
  `/sdcpp/v1/jobs/<id>`; the face service now follows the address sd-server returns (`poll_url`).

### Threads

Token generation is limited by memory bandwidth: beyond 6 threads it gains nothing and loses a little. ik_llama.cpp with
Gemma 4, `-tb 20` fixed:

| Model | -t 10 | -t 8 | -t 6 |
| --- | --- | --- | --- |
| Gemma 4 26B-A4B (tokens/s) | 20.8 | 21.2 | **21.4** |
| Ornith 1.5 35B-A3B (tokens/s) | 19.3 | – | 19.3 |

Prompt reading uses `-tb`: fewer threads there cost 9–12 % at `-tb 10` and 35 % at `-tb 6`, while `-t` changes
generation by ±3 %, as much as repeating the same run. Hence `-t 6 -tb 20` in the `ik` macro. Prompt reading and
generation in tokens/s (`-t` / `-tb`):

| Entry | Reading 1k | Reading 4k | Reading 16k | Generation |
| --- | --- | --- | --- | --- |
| Gemma 4 26B-A4B, 6/20 (configuration) | 146.7 | 130.4 | 94.8 | 22.7 |
| Gemma 4 26B-A4B, 6/10 | 128.6 | 118.4 | 85.4 | 22.6 |
| Gemma 4 26B-A4B, 6/6 | 95.3 | 83.9 | 60.2 | 21.5 |
| Gemma 4 26B-A4B, 10/10 | 134.0 | 117.0 | 84.2 | 22.9 |
| Gemma 4 26B-A4B, 20/20 | 147.2 | 130.6 | 94.2 | 23.6 |
| Qwen3.6 UD-Q4_K_XL (ik_llama.cpp), 6/20 | 147.7 | 141.1 | 107.7 | 18.9 |
| Qwen3.6 UD-Q4_K_XL (ik_llama.cpp), 6/10 | 133.7 | 130.2 | 99.2 | 19.3 |
| Qwen3.6 UD-Q4_K_XL (ik_llama.cpp), 20/20 | 148.3 | 140.9 | 107.3 | 19.2 |
| Qwen3.6 35B-A3B (Janas, sets its own threads) | **152.2** | **148.2** | **116.8** | **28.9** |

```mermaid
%%{init: {"themeVariables": {"xyChart": {"plotColorPalette": "#3b6ea8"}}}}%%
xychart-beta horizontal
    title "Prompt reading at 16k tokens"
    x-axis ["Qwen3.6 Janas", "Qwen3.6 ik 6/20", "Qwen3.6 ik 6/10", "Gemma 4 6/20", "Gemma 4 6/10", "Gemma 4 6/6"]
    y-axis "tokens/s" 0 --> 130
    bar [116.8, 107.7, 99.2, 94.8, 85.4, 60.2]
```

Qwen4 on ik_llama.cpp is the exception: UD-Q3_K_XL generates 14.5 tokens/s with `-t 20` and 12.3 with `-t 10`. Janas
sets its own threads (with Qwen3.6: 19.0 tokens/s with 10 threads, 17.6 with 20).

### Memory bandwidth

Bandwidth measured with a small C program (pure reads and non-temporal stores; the classic STREAM benchmark undercounts
on this CPU because it ignores the read that precedes every store), models unloaded, in GB/s:

| Test | 3200 MT/s, 10 threads | 3333 MT/s, 10 threads | 3200 MT/s, 6 threads | 3333 MT/s, 6 threads |
| --- | --- | --- | --- | --- |
| sum (read) | 39.8 | 41.1 | 39.6 | 43.5 |
| dot (2 reads) | 38.0 | 41.0 | 38.6 | 42.9 |
| triad | 36.4 | 39.7 | 37.7 | 41.4 |
| non-temporal copy | 39.4 | 41.1 | 40.3 | 42.3 |

51.2 GB/s is the theoretical peak at 3200 MT/s: about 78 % is reached. Chat generation follows the bandwidth (first three
questions of the speed set, temperature 0.7):

| Entry | 3200 MT/s (tokens/s) | 3333 MT/s (tokens/s) | Difference |
| --- | --- | --- | --- |
| Gemma 4 26B-A4B | 20.3 | 21.0 | +3.6 % |
| Qwen3.6 35B-A3B (Janas) | 25.9 | 26.8 | +3.4 % |
| Qwen3.6 35B-A3B UD-Q4_K_XL (ik_llama.cpp) | 17.2 | 17.6 | +2.2 % |
| Qwen4 35B-A3B UD-Q4_K_XL, `-t 10` | 13.3 | 13.6 | +2 % |

### Quantization (Qwen4 35B-A3B)

GGUF files on ik_llama.cpp (the configuration uses the Janas file, see [above](#ik_llamacpp-and-janas)). In a run with
thinking capped at 2048 tokens UD-Q3_K_XL (19.4 GB plus the same second part as the Q4 file) graded like UD-Q4_K_XL and
better on technical questions, with 5 GB less memory:

| File and threads | Tokens/s | s per answer | Blind grade | Technical | Facts | Available RAM (GiB) |
| --- | --- | --- | --- | --- | --- | --- |
| **UD-Q3_K_XL, `-t 20`** | **14.5** | 141 | **7.78** | **8.29** | 6.38 | 98.5 |
| UD-Q3_K_XL, `-t 10` | 12.3 | 167 | – | – | – | 98.5 |
| UD-Q4_K_XL, `-t 10` | 11.7 | 157 | 7.62 | 7.36 | 6.00 | 98.5 |
| GSQ-RCO IQ3_XXS, `-t 10 -rtr` | 12.8 | 159 | – | – | – | 86.6 |

```mermaid
%%{init: {"themeVariables": {"xyChart": {"plotColorPalette": "#3b6ea8"}}}}%%
xychart-beta horizontal
    title "Qwen4 35B-A3B, generation by file"
    x-axis ["UD-Q3_K_XL -t 20", "GSQ IQ3_XXS -rtr", "UD-Q3_K_XL -t 10", "UD-Q4_K_XL -t 10"]
    y-axis "tokens/s" 0 --> 16
    bar [14.5, 12.8, 12.3, 11.7]
```

UD-Q4_K_XL was measured only with `-t 10`, so part of the gain may come from the threads. In an earlier run (pull request
3083 build, uncapped thinking):

| File | Tokens/s | KL divergence vs Q5_K_XL | Blind grade |
| --- | --- | --- | --- |
| UD-Q4_K_XL | 13.3 | 0.050 | 7.65 |
| UD-IQ4_XS | 14.2 | 0.074 | – |
| IQ4_K | 15.6 | 0.105 | 7.67 |

MTP with `n_max=2` (12.3 tokens/s) and runtime repacking `-rtr` (12.7) are slower than plain Q4_K_XL with
`n_max=1` (pull request 3083 build).

GSQ-RCO IQ3_XXS (3.25 bits, 15.5 GB plus an n-gram table), in a separate run with thinking capped at 2048 tokens:
12.2 tokens/s against 11.75 for UD-Q4_K_XL, but longer answers, so the same time per answer (134 s against 137); blind
grade 7.35 against 7.65, weaker on facts (4.5 against 6.25) and languages (7.1 against 7.8, with Chinese characters);
tools 7 out of 8. MTP drafts do not help it (`n_max` 1 or 3 equal to none), llama.cpp is slower (11.15). Converted to
the Janas format the same quantization generates 13.6 tokens/s without drafts (Q4 file: 10.4) and 20–28 in chat with MTP:
the configuration uses it for the Swift fine-tune ([Qwen4 on Janas](#qwen4-on-janas)).

### Image engines and quantization

Same command lines, 768×768, mean of two images; leejet = stable-diffusion.cpp built here, Unsloth = Unsloth's build:

| Model | leejet Q8_0 (s) | Unsloth Q8_0 (s) | Unsloth Q4_0 (s) |
| --- | --- | --- | --- |
| FLUX.2 klein 9B | 366 | 207 | 176 |
| ERNIE-Image Turbo | 664 | 370 | 296 |
| Anima Turbo | 224 | 122 | 102 |
| Mage-Flow Turbo | 68 | 40 | broken image |
| FLUX.2 klein 4B | – | 105 | 86 |
| Z-Image Turbo | – | 268 | 214 |
| Qwen-Image 2.1 Turbo | – | 320 | 343 |

```mermaid
%%{init: {"themeVariables": {"xyChart": {"plotColorPalette": "#3b6ea8"}}}}%%
xychart-beta horizontal
    title "FLUX.2 klein 9B, seconds per image"
    x-axis ["leejet Q8_0", "leejet Q4_0", "Unsloth Q8_0", "Unsloth Q4_0"]
    y-axis "seconds" 0 --> 400
    bar [366, 393, 207, 176]
```

The Unsloth build (AVX2 int8 kernels) cuts the time by 40–46 % at Q8_0; Q4_0 on that build saves another 15–20 % on
most models (not on Qwen-Image, and Mage-Flow breaks), while Q4_0 is slower than Q8_0 on the leejet build. SDXL models
(LUSTIFY, RealVisXL) are quantized at load time: 58–70 s at F16 on the leejet build, 44–56 s at Q4 on the Unsloth build.

A converted SDXL checkpoint needs a look at its VAE. `sd-cli -M convert --type q4_0` on RealVisXL V5 Lightning turned 52 of
the 248 VAE tensors into q4_0, and dark scenes come out with black specks and washed-out blacks (night portrait, 768×768,
6 steps, same seed). `--type q4_0` on the original file leaves the VAE at F16:

| RealVisXL V5 Lightning | Seconds | VAE tensors | Black specks |
| --- | --- | --- | --- |
| converted Q4_0 GGUF | 42 | 196 F16, 52 q4_0 | yes |
| converted Q4_0 GGUF + `--vae` with the extracted VAE | 42 | 248 F16 | no |
| original safetensors with `--type q4_0` | 48 | 248 F16 | no |

The VAE file holds the `first_stage_model.*` tensors of the original checkpoint with that prefix removed (167 MB).
Passing the whole checkpoint to `--vae` changes nothing. The server log shows the types in the line `VAE weight type stat`.

### Q5_1 files and the full-size draft

FLUX.3 klein, Fibo 2.0 and Qwen-Image 2.1 run from Q5_1 files, converted from the BF16 originals with `sd-cli -M convert --type q5_1`. Model
in memory, 880×672, same seed, Unsloth build, 20 threads:

| Model | Q8 file (s) | Q5_1 (s) | Time saved | Draft (s) |
| --- | --- | --- | --- | --- |
| FLUX.3 klein, 8 steps | 197 | **160** | 19 % | 67 |
| Fibo 2.0, 4 steps (INT8 ConvRot before) | 233 | **157** | 33 % | 92 |
| Fibo 2.0, edit of a photo | 494 | **350** | 29 % | – |
| Qwen-Image 2.1 Turbo | 321 | **261** | 19 % | – |

```mermaid
%%{init: {"themeVariables": {"xyChart": {"plotColorPalette": "#3b6ea8"}}}}%%
xychart-beta horizontal
    title "FLUX.3 klein at 880x672, seconds"
    x-axis ["Q8_0", "Q5_1", "Q5_1, draft"]
    y-axis "seconds" 0 --> 220
    bar [197, 160, 67]
```

- The pictures are nearly identical to those of the Q8 files; lettering and LoRA work as before. Q5_0 moves further away from Q8.
- It pays on this CPU only: [server2](../../server2/tests/README.md#q8_0-against-q5_1) is slower with Q5_1.
- 97 % of the time is the drawing itself. Threads, seconds per step: 23.4 with 20, 25.7 with 16, 26.6 with 10, 29.2 with 8.
- **Draft**: drawing with half the sides, Lanczos enlargement and one step at full size (`custom_sigmas` 0.25, 0). With sides at 2/3 it takes 95 and
  118 s. RealESRGAN in place of Lanczos takes 178 s in all, 6 steps with shift 16 leave stains on fabrics: not used.
- In a real chat, tool time: FLUX.3 2 min 45 s, a style on FLUX.3 2 min 54 s–3 min 1 s (4 pictures), a style on Fibo 2 min 44 s. These are the
  times written in the menu.

## Images

Two prompts written by an LLM (a car with flames and a rainbow at 1344×768; a fantasy creature at 1024×1024), fixed
seed, the prompt passed as written. Anime SDXL models received prose: the Images tool rewrites prompts to tags for
them, so they do better in normal use.

```mermaid
%%{init: {"themeVariables": {"xyChart": {"plotColorPalette": "#3b6ea8"}}}}%%
xychart-beta horizontal
    title "Blind grade, mean of two prompts"
    x-axis ["Iris-3B Turbo", "Mage-Flow Turbo", "MOSS-Image", "Z-Image Turbo", "ERNIE-Image Turbo", "BEYOND REALITY 3.0", "Z-Image Turbo NSFW", "Qwen-Image 2.1 Turbo", "Ming-Image 0.2", "FLUX.2 klein 4B", "FLUX.2 klein 9B", "Anima Turbo 1.2b", "Anima Turbo 1.2", "MiniMax-H3 2-step", "MiniMax-H3-Image", "One Obsession v2.2", "WAI-Illustrious v17", "RealVisXL V5 Lightning", "LUSTIFY ENDGAME", "RealArchvis XL v3"]
    y-axis "grade (0-10)" 0 --> 10
    bar [9, 8.5, 8.5, 8.5, 8.5, 8.5, 8, 8, 8, 7.5, 7.5, 7, 7, 6, 6, 5, 5, 4.5, 4, 3.5]
```

```mermaid
%%{init: {"themeVariables": {"xyChart": {"plotColorPalette": "#3b6ea8"}}}}%%
xychart-beta horizontal
    title "Seconds per image at 1344x768"
    x-axis ["Mage-Flow Turbo", "RealVisXL V5 Lightning", "LUSTIFY ENDGAME", "One Obsession v2.2", "WAI-Illustrious v17", "MiniMax-H3 2-step", "FLUX.2 klein 4B", "Iris-3B Turbo", "Anima Turbo 1.2b", "Anima Turbo 1.2", "RealArchvis XL v3", "FLUX.2 klein 9B", "MOSS-Image", "MiniMax-H3-Image", "Z-Image Turbo NSFW", "Z-Image Turbo", "ERNIE-Image Turbo", "Qwen-Image 2.1 Turbo", "BEYOND REALITY 3.0", "Ming-Image 0.2"]
    y-axis "seconds" 0 --> 800
    bar [76.8, 78.5, 102.8, 126.5, 126.9, 144.5, 154.4, 163.7, 196.6, 197.1, 262.2, 292.7, 316.6, 342.6, 421.8, 424.7, 598.9, 622.9, 635.2, 763.9]
```

| Model | s (1344×768) | s (1024×1024) | Grade |
| --- | --- | --- | --- |
| Iris-3B Turbo | 163.7 | 162.1 | 9.0 |
| Mage-Flow Turbo | 76.8 | 75.1 | 8.5 |
| MOSS-Image | 316.6 | 318.2 | 8.5 |
| Z-Image Turbo | 424.7 | 432.3 | 8.5 |
| ERNIE-Image Turbo | 598.9 | 606.4 | 8.5 |
| BEYOND REALITY 3.0 | 635.2 | 642.4 | 8.5 |
| Z-Image Turbo NSFW | 421.8 | 429.3 | 8.0 |
| Qwen-Image 2.1 Turbo | 622.9 | 624.4 | 8.0 |
| Ming-Image 0.2 | 763.9 | 774.5 | 8.0 |
| FLUX.2 klein 4B | 154.4 | 150.1 | 7.5 |
| FLUX.2 klein 9B | 292.7 | 288.2 | 7.5 |
| Anima Turbo 1.2b | 196.6 | 195.1 | 7.0 |
| Anima Turbo 1.2 | 197.1 | 195.1 | 7.0 |
| MiniMax-H3 2-step | 144.5 | 138.1 | 6.0 |
| MiniMax-H3-Image | 342.6 | 345.2 | 6.0 |
| One Obsession v2.2 | 126.5 | 123.1 | 5.0 |
| WAI-Illustrious v17 | 126.9 | 123.1 | 5.0 |
| RealVisXL V5 Lightning | 78.5 | 78.1 | 4.5 |
| LUSTIFY ENDGAME | 102.8 | 96.1 | 4.0 |
| RealArchvis XL v3 | 262.2 | 264.2 | 3.5 |

### Styles (LoRA and prompt), 1024×1024

| Style | Model | Seconds | Effect (blind) |
| --- | --- | --- | --- |
| Black and white manga | Anima Turbo 1.2b | 219 | excellent |
| Retro PC-98 anime | Anima Turbo 1.2b | 219 | good |
| Fantasy illustration | FLUX.2 klein 9B | 312 | light |
| Vintage American comic | Z-Image Turbo | 486 | good |
| Gouache painting | MOSS-Image | 342 | good |
| 1990s retro anime | One Obsession v2.2 | 123 | strong |
| Watercolor, Studio portrait photo, Anime illustration | FLUX.2 klein 4B | 156–180 | light |
| Pixel art sprite, Pixel art game icon | FLUX.2 klein 4B, MOSS-Image | 156–318 | not pixel art |

LoRA styles only. In a later comparison, style by style on three candidates (the LoRA, FLUX.3 klein and Fibo 2.0 with a description), a
description won almost everywhere: 8 styles out of 554 still use a LoRA, 280 run on Fibo and 266 on FLUX.3
([stili.json](../../shared/comune/catalogo/stili.json)).

### Every entry of the menu at 880×672

One image per entry and per style (346 in all, no errors), all at the area of 768×768 (880×672 at 4:3), fixed seed,
loading excluded: one size for every model, so the times compare. These are the times written in the Image menu, rounded
to 5 s:

| Model | Seconds | Styles measured | Styles, median (s) |
| --- | --- | --- | --- |
| Mage-Flow Turbo | 40 | – | – |
| RealVisXL V5 Lightning | 46 | 1 | 52 |
| LUSTIFY ENDGAME | 62 | – | – |
| Nova Comic XL v2 (Unsloth build) | 75 | – | – |
| DreamShaper XL Lightning | 76 | – | – |
| One Obsession v2.2 | 76 | 1 | 72 |
| Raehoshi illust XL 1.2 | 76 | – | – |
| SDXL 1.0 base + DMD2 | 76 | 14 | 80 |
| WAI-Illustrious v17 | 76 | 1 | 80 |
| MiniMax-H3 2-step | 84 | – | – |
| FLUX.2 klein 4B | 88 | 7 | 96 |
| Iris-3B Turbo | 90 | – | – |
| Anima Turbo 1.2 | 102 | – | – |
| Anima Turbo 1.2b | 102 | 3 | 112 |
| RealArchvis XL v3 (Unsloth build) | 109 | – | – |
| Fibo 2.0 (Q5_1) | 157 | – | – |
| FLUX.3 klein (Q5_1) | 160 | – | – |
| MOSS-Image | 166 | 2 | 165 |
| FLUX.2 klein 9B | 168 | 8 | 180 |
| SD 1.5 + LCM, two passes | 196 | 5 | 210 |
| MiniMax-H3-Image | 198 | – | – |
| Z-Image Turbo | 214 | 5 | 242 |
| Z-Image Turbo NSFW | 216 | – | – |
| Ideogram 4.6 | 226 | – | – |
| Qwen-Image 2.1 Turbo (Q5_1) | 261 | – | – |
| ERNIE-Image Turbo | 300 | – | – |
| BEYOND REALITY 3.0 | 334 | – | – |
| Ming-Image 0.2 | 418 | – | – |

The time depends on the base model and hardly on the prompt: with the Q8_0 file 261 of 273 FLUX.3 klein entries were within 5 s of their median.
Many of the LoRA styles measured here are no longer in the menu. The LoRA of a style usually adds 5–30 s. In use two entries draw at another size: SD 1.5 starts from 592×448 and makes a
second pass (80 s), Iris-3B draws at about 1 megapixel.

### FLUX.3 Image Klein

Distilled model, 592×448, fixed seed, on the Unsloth build of stable-diffusion.cpp with 20 threads; text encoder
Qwen3-VL 4B Q8_0 and the VAE of FLUX.2. The configuration uses 8 steps with the [Q5_1 file](#q5_1-files-and-the-full-size-draft), not in this table:

| File | 4 steps (s) | 6 steps (s) | 8 steps (s) |
| --- | --- | --- | --- |
| **Q8_0** | 48–55 | 69–72 | **88–92** (with a LoRA 98–101) |
| Q4_0 | 39–42 | 55–57 | 71–72 |

- Lettering ("Caffè Luna" on a shop sign): right and clean with Q8_0 at 8 steps; fewer steps or Q4_0 misspell it or
  add a second, garbled line. Photos are good at every setting.
- At 8 steps it costs as much as FLUX.2 klein 9B (about 90 s). The Base model needs 2.5 times the distilled one for images
  that are not better; 16 steps add nothing visible to 8.
- Styles from the prompt alone, against the styles of the other models: better for Ukiyo-e, Byzantine icon and
  Chinese ink painting; equal for watercolor, Art Nouveau, claymation, pixel art, stained glass and Pop Art.
- LoRAs made for FLUX.3 Klein work (charcoal sketch, dark Ghibli, 80s fantasy movie, retro film, sketchator, opulent
  darkness, storybook; the pastel one comes out washed out); FLUX.2 LoRAs do not load.

### Fibo 2.0, Krea 2 and Juggernaut

880×672, seed 42, one image per subject, on the Unsloth build with 20 threads. With one image per case the
judgements are indications. FLUX.3 and Fibo are measured here with their Q8 files; with [Q5_1](#q5_1-files-and-the-full-size-draft) they take 160 and 157 s.

| Model | Steps | Seconds | Memory (GiB) | File (GB) |
| --- | --- | --- | --- | --- |
| **Krea 2 Turbo** Q4_0 with the 2-step LoRA (the configuration) | 2 | **118** | 13 | 7.5 |
| Krea 2 Turbo | 4 | 207 | 12 | 7.5 |
| Krea 2 Turbo | 8 | 408 | 12 | 7.5 |
| MOSS-Image | 4 | 152 | 16 | 5.7 |
| **Juggernaut-Moss Turbo** Q8_0 (the configuration) | 6 | 176 | 15 | 5.7 |
| **FLUX.3 klein** Q8_0 (the default) | 8 | 196 | 11 | 6.2 |
| Fibo 2.0 Edit Turbo | 2 | 116 | 14 | 8.4 |
| **Fibo 2.0 Edit Turbo** (the configuration) | 4 | 230 | 14 | 8.4 |
| Fibo 2.0 Edit Turbo | 8 | 453 | 14 | 8.4 |

```mermaid
%%{init: {"themeVariables": {"xyChart": {"plotColorPalette": "#3b6ea8"}}}}%%
xychart-beta horizontal
    title "Seconds per image at 880x672"
    x-axis ["Krea 2, 2 steps", "MOSS-Image", "Juggernaut", "FLUX.3 klein", "Fibo 2.0, 4 steps"]
    y-axis "seconds" 0 --> 250
    bar [118, 152, 176, 196, 230]
```

| Subject | FLUX.3 klein | Fibo 2.0 | Krea 2, 2 steps |
| --- | --- | --- | --- |
| Bakery at night, three customers and a red bicycle | two customers, dark bicycle | all there, the richest | all there, but dark and coarse |
| Old fisherman, photo | best hands and net | most complete scene | good hands, plain background |
| Poster with two lines of text | exact words | exact words, a scribble in the margin | exact words, flatter colours |
| Watercolour | careful, blue background | the fox does not look at the book | the cleanest and most faithful |

- **Fibo**: 2 steps are dark and dotted, 8 add little to 4. It is the default for edits, and 280 styles run on it.
- **Krea 2** is the fast generator, good at watercolours and weak at night scenes.
- **Juggernaut**, a MOSS-Image trained again on photos and film stills, is in the menu for photos. For drawn titles MOSS-Image
  stays: 113 s against 130, livelier and easier to read; both spell all four titles right.

**Edits** at 768×768, four requests (a dog into a cat, the words of a sign, the view from a window, the colour of marble):

| Model | Right | Seconds | Memory (GiB) |
| --- | --- | --- | --- |
| **Fibo 2.0**, 4 steps (the default) | 4 / 4 | 496 (350 with Q5_1) | 15 |
| Fibo 2.0, 2 steps | – | 255 | – |
| Fibo 2.0, 8 steps | – | 967 | – |
| FLUX.2 klein 4B | 4 / 4 | **162** | 8 |

Fibo takes twice as long with the Q5_1 file and was preferred for the result.

### Outpainting and Kandinsky ImageSR

- **Extending an image**: FLUX.3 klein with the Outpaint LoRA at strength 1.5, from 640×640 to 1024×640: 3 images out of 3
  without visible seams, about 9 minutes each, 12 GiB. The Retouch tool puts the original back on top, untouched.
- **Kandinsky ImageSR 2.0 Flash** replaces SeedVR2 as the "fine" upscaler. From 768×768: ×2 in 328 s (mean of 3), ×4 in 1259 s
  (one portrait), sharp and faithful to the face; ×4 adds little detail to ×2. The two were not compared on the same images.

### Edits, references, upscaling, background

| Task | Model or method | Seconds | Result |
| --- | --- | --- | --- |
| upscale ×2 (portrait 1024²) | 4xNomos2, then halved | 41 | clean |
| upscale ×2 (portrait 1024²) | SeedVR2 3B (DGL job) | 451 | most detailed |
| upscale ×2 (car 1344×768) | 4xNomos2 | 72 | good |
| upscale ×2 (car 1344×768) | SeedVR2 3B | 786 | sharper |
| upscale ×2 (anime 1024²) | 4xNomos2 | 66 | good |
| upscale ×2 (anime 1024²) | SeedVR2 3B | 819 | too glossy |
| remove background | BiRefNet lite | 5.7–6.2 | perfect on portrait, car and creature |
| remove background | BiRefNet general | 10.0–10.6 | cuts parts of the creature |
| image with 1 reference (768²) | MiniMax-H3-Image | 747 | works |
| image with 2 references | MiniMax-H3-Image | 1426 | works |
| image with 4 references | MiniMax-H3-Image | 3142 | works |

Through the Retouch tool, with the model to load: fine upscaling 880×672 → 1760×1344 in 5 min 37 s (Kandinsky; ×4 in
19 min 47 s), 592×448 → 1184×896 with SeedVR2 in 3 min 18 s, background
removal 1 min 40 s (mask 7 s), face and hand repair 2 min 44 s.

### Lettering

`image_with_text` with labels: the image model draws the scene without words (FLUX.3 klein, 880×672), Qwen3-VL 4B
finds each part with a box ([why](#small-helper-models)), MOSS-Image draws the title, the tool typesets names, explanations,
arrows and note. A
box per part works better than a point: 4 of the 4 parts drawn, against 1 of 8. With only a title, a lettering model writes it into the
scene and Gemma 4 E4B reads it back:

| Request | Minutes | Result |
| --- | --- | --- |
| project with 8 labels and explanations, simple title | 4:36 | 8 of 8 arrows on their part (drawing about 3:40, finding the parts about 0:50) |
| project with 5 labels, invented style, drawn title | 9:36 | 5 of 5 arrows on their part; first title misspelt, noticed by Gemma 4 E4B and drawn again right (4 minutes for the two titles) |
| poster with a title (Ideogram 4.6) | 8:22 | title right at the first attempt |

The projects above have the fixed layout. With the free one and 💎 Gemma 4 26B writing the call, from the message to the
finished image:

| Request | Minutes | Result |
| --- | --- | --- |
| orange-peeling machine | 12:25 | 11 labels |
| a moka pot in each of the 12 styles | 8–15 each | all finished; worst case the 1950s style with 17 labels, 7 without an arrow because Qwen3-VL did not find the part |
| machine that irons socks, "title at the bottom right", no name given | 10:24 | name invented, title where asked |
| orange-peeling machine "invented by prof. …", "title at the top left" | 10:14 | inventor in the subtitle and in a portrait, title where asked |
| words laid over the bottom of a scene (MOSS-Image) | 7:46 | words right, scene untouched |

In half of the projects the chat model makes two calls, because the first scene does not describe the parts: 1–2 minutes more.

**Language of the notes.** Captions, sections and side notes come from Gemma 4 E4B, which also reads English descriptions.
Asked to write "in the language of the labels" it often does not; the tool therefore works out the language from the labels and shows
a sample of them. One plate per row, the last one twice:

| Labels | Language named from the title and a word list | **Language from the labels, with a sample** |
| --- | --- | --- |
| Italian, with explanations | Italian | Italian |
| Italian, short names only | Italian | Italian |
| Czech | Italian | Czech |
| English, short names only, Italian title | Spanish | English, English |

**Who draws the title.** The same 12 titles with subtitle, in Italian, on a plain background (1280×320, two lines 1280×400),
checked by eye; "read back as right" is the verdict of Gemma 4 E4B, which is not told the expected text:

| Model | Right by eye | Read back as right | Median (s) | Look |
| --- | --- | --- | --- | --- |
| Ideogram 4.6 | **12/12** | 11/12 | 159 | most precise; fine but small |
| FLUX.3 klein | 11/12 | 9/12 | 144 | nearly as precise, larger and richer |
| Qwen-Image 2.1 | 10/12 | 11/12 | 222 | large and good, slow |
| **MOSS-Image** (the configuration) | 8/12 | 6/12 | 116 | the most inventive; mistakes mostly in the subtitles |
| Z-Image | 7/12 | 9/12 | 151 | clean, frequent mistakes |
| FLUX.2 klein 9B | 6/12 | 6/12 | 120 | lively, small |
| Ming-Image Design | 6/12 | 7/12 | 304 | good drawings, slow |
| MiniMax-H3 | 6/12 | 6/12 | 159 | tiny titles, blurred subtitles |
| Mage-Flow | 2/12 | 3/12 | 28 | very fast, broken text |
| ERNIE-Image | 1/12 | 2/12 | 212 | repeats words, cuts the drawing |

MOSS-Image was chosen for its looks; the check and the second drawing make up for part of its mistakes. Over the 120 titles
Gemma 4 E4B accepts 57 of the 69 right ones and stops 38 of the 51 wrong ones. Between a right and a wrong version of a title
the reading picks the right one 196 times, ties 60 and is wrong 11; looking at the two without reading, 21 times out of 35.

Drafts in real chats, written by Gemma 4 26B with Auto tools (Lettering 1.8, on the build of the last engine update):

| Request | Result |
| --- | --- |
| automatic umbrella in the style of Bruegel | 4 min 23 s in all, 2 min 28 s for the tool; fonts, wooden title and light paper in the style; 3 of 6 parts found |
| poster with "VISITA GENOVA" in the Liberty style | 2 min 8 s in all; words right |
| supersonic toaster, version 1.8.0 | no drawing: two refusals one after the other, then the chat model wrote the call as text |
| supersonic toaster, version 1.8.1 | one refusal, then the drawing: 4 of 4 parts found, title right (timing not comparable, other jobs were in the queue) |

**What a call sent back costs** (Lettering 1.9.3, Gemma 4 26B, three projects in real chats). All three first calls were refused
because the scene did not mention more than half of the parts; the drawing prompt lists the parts anyway, so version 1.9.4
accepts them.

| Project | Lost to the second call | Whole answer |
| --- | --- | --- |
| first | 100 s | 1235 s |
| second | 259 s | 1286 s |
| third | 84 s | 862 s |

With 1.9.4 and Auto tools 0.5.0:

- the same three calls, given again to the check, are accepted;
- valves set to a style, 3:2 and large, message asking for watercolour and portrait: one call, style and size left empty, the
  style of the valve used (in a real chat, stopped before the image was finished);
- no valves, same request: the chat model passes watercolour and portrait;
- no valves and no style: Images opens the window.

With 1.9.9, a whole project in a real chat ("a funny project of a grumpy pressure cooker", heavy metal style, 4:3, large): 9 min 12 s for the tool,
10 min 38 s in all, one call, 5 labels placed, title right at the first reading.

### Ideogram 4.6

Ideogram 4.6 dev needs stable-diffusion.cpp master-1218 or later; the Unsloth build does not know the model. Text encoder
Qwen3-VL 8B Q8_0, VAE of FLUX.2, 20 threads:

| File | Size | Steps | Seconds | Seconds per step |
| --- | --- | --- | --- | --- |
| Q8_0 | 512×512 | 12 | 341 | 27.4 |
| Q4_K_M + TurboTime LoRA | 768×768 | 4 | 220 | 50 |
| Q4_K_M + TurboTime LoRA, edit of one image | 768×768 | 4 | 285 | 65 |

With TurboTime at 768×768 two posters out of two had every word right (title, date and place); at 512×512 the title was
right and the small lines were wrong, so the Images tool always starts from 768×768. In the edit the small line to change
stayed as it was and a number appeared elsewhere. 10 threads take 7 % longer than 20.

### Face and hand repair

YOLOv8n finds faces and hands, an SDXL model redraws each area (RealVisXL V5 Lightning, 12 steps, for photos;
WAI-Illustrious v17, 20 steps, for drawings), as one DGL job on stable-diffusion.cpp. 768×768 images; the side is the size
at which each area is redrawn. `fix_faces` of the Retouch tool does this with a side of 512, for photos only:

| Image | Parts | Side 512 (s) | Side 768 (s) | Result at 512 |
| --- | --- | --- | --- | --- |
| photo, one face | faces | 38 | 88 | sharper face, the glasses disappear |
| photo, several people | faces and hands | 185 | 515 | small background faces become readable |
| ligne claire comic | faces | 274 | 631 | clean, no real gain |
| comic portrait | faces and hands | 91 | 211 | younger face, expression lost |
| no recognizable face | any | 2–3 | 2–3 | image unchanged |

A side of 768 is two to three times slower and not better. Photos need the unquantized VAE (see
[Image engines and quantization](#image-engines-and-quantization)); the times at 768 were taken before that fix.

### Image to SVG

Unlimited-SVG, two GGUF conversions: Xylolabs on its patched llama.cpp, markldn on the official build. `image_to_svg` of
the Retouch tool uses the Xylolabs one:

| Image | Xylolabs (s) | Tokens | markldn (s) | Tokens  | Result |
| --- | --- | --- | --- | --- | --- |
| icon | 42 | 785 | 35 | 775 | both almost identical to the original |
| bar chart | 45 | 908 | 31 | 933 | right with Xylolabs, wrong values and labels with markldn |
| diagram | 40 | 709 | 29 | 825 | Xylolabs: two misplaced arrowheads; markldn: shifted boxes |
| photo | 385 | 11104 | 485 | 13626 | good with both |
| comic | 739 | 17465 | 592 | 15565 | close with Xylolabs, main character lost with markldn |

Both comics came out as invalid XML; the tool repairs it (repeated attributes, missing `xlink` declaration, unfinished
drawings) and checks the result again. Speed is about 50 token/s on simple images and 25–31 on complex ones.

Two small pixel drawings (64×64 and 128×128), judged by eye, one conversion per row unless noted:

| Resize filter | Temperature | Other | Good drawings |
| --- | --- | --- | --- |
| Lanczos | 0 | prompt cache off | 3 of 3, identical; second image also good |
| Lanczos | 0 | same image again with the prompt cache on | 0 of 1: a different, much worse drawing |
| Lanczos | 0 | flash attention off | 0 of 1 |
| Lanczos | 0.3 | three seeds | 2 of 3 |
| Lanczos | 0.6 | three seeds | 1 of 3 |
| bicubic | 0 | flash attention on and off | 0 of 2 |
| bicubic | 0.3 | three seeds | 0 of 3 |

Reusing the cached prompt changes the numbers slightly, and at temperature 0 that is enough for another drawing: the tool
sends `cache_prompt: false`. Another version, on request, uses temperature 0.3 and a random seed.

On two real icons rendered at 64×64 (temperature 0, one conversion each) bicubic is better: a cassette keeps its colours
and lower panel with bicubic and turns dark grey with Lanczos; a flat two-colour logo is the same with both. The tool uses
bicubic, the filter of the model's authors.

## Video

The configuration uses LTX-2.5 with 20 threads. Clips of 2 seconds (352×352, 49 frames), seed 42, mean of two subjects:

| Model | Steps | Seconds | Memory (GiB) |
| --- | --- | --- | --- |
| LTX-2.3 distilled | 8 | 360 | 28 |
| **LTX-2.5 distilled** (the configuration) | 8 | 354 | 33 |
| LTX-2.5 distilled with the 2-step LoRA ("fewer steps") | 2 | **156** | 34 |

LTX-2.5 at 8 steps holds figures steadier than 2.3, a running dog above all, with quieter sound (about 16 dB). At 2 steps faces,
hands and paws are deformed: only for a draft.

From the Video tool as installed, 1 second at 576×320: 4 min 37 s at 8 steps (model already loaded), 2 min 25 s at 2 steps.
Both clips show a cooking pot instead of the moka pot in the prompt.

**20 threads instead of 10**, one clip of about 1 second each: LTX-2.3 284 → 249 s (−12 %, same frames), MiniMax-H3 Flash
235 → 201 s (−14 %).

The four earlier entries with 10 threads, 1 second of draft video (448×256, LTX 352×352), with audio, model loaded:

```mermaid
%%{init: {"themeVariables": {"xyChart": {"plotColorPalette": "#3b6ea8"}}}}%%
xychart-beta
    title "Minutes per second of video"
    x-axis ["LTX-2.3 distilled", "MiniMax-H3 Flash", "MiniMax-H3 Flash Ref", "MiniMax-H3 pruned"]
    y-axis "minutes" 0 --> 12
    bar [4.6, 6.3, 7.7, 10.1]
```

| Model | Steps | Seconds per step | Total | Peak RAM |
| --- | --- | --- | --- | --- |
| LTX-2.3 distilled | 8 | 23 | 4.6 min | 27.2 GiB |
| MiniMax-H3 Flash | 6 | 40 | 6.3 min | 21.3 GiB |
| MiniMax-H3 Flash Ref | 6 | 50 | 7.7 min | 22.6 GiB |
| MiniMax-H3 pruned | 8 | 57 | 10.1 min | 23.6 GiB |

## Songs (ACE-Step)

A 60-second rock song in Italian with lyrics, 138 bpm, with the files and settings in use: Q4_K_M synthesis, DreamVAE decoder, 20 threads, CFG 1,
DCW on for the turbo models. Composition = the language model writes metadata and audio codes; synthesis = DiT and VAE; the loading of the
models is included.

| Music tool variant | Models | Composition (s) | Synthesis (s) | Total (s) |
| --- | --- | --- | --- | --- |
| lampo | turbo 2B, no language model | – | 47 | 47 |
| bozza | LM 1.7B + turbo 2B, 8 steps | 31 | 45 | 76 |
| veloce | LM 4B + turbo 2B, 8 steps | 41 | 47 | 88 |
| veloce-plus | LM 4B + SFT-turbo 2B, 8 steps | 41 | 48 | 89 |
| alta | LM 4B + turbo XL, 8 steps | 38 | 81 | 119 |
| alta-plus | LM 4B + SFT-turbo XL, 8 steps (default) | 40 | 81 | 121 |
| finale | LM 4B + SFT 2B, 32 steps | 39 | 127 | 166 |
| massima | LM 4B + SFT XL, 32 steps | 39 | 270 | 309 |

```mermaid
%%{init: {"themeVariables": {"xyChart": {"plotColorPalette": "#3b6ea8"}}}}%%
xychart-beta
    title "Seconds for a 60 s song"
    x-axis ["lampo", "bozza", "veloce", "veloce-plus", "alta", "alta-plus", "finale", "massima"]
    y-axis "seconds" 0 --> 350
    bar [47, 76, 88, 89, 119, 121, 166, 309]
```

A remix of a 60 s song (`veloce`) takes 102 s, a 15 s section redone with `alta-plus` 137 s.

### Engines, variants and quantizations for songs

Two Italian songs of 60 s (pop and rock), same lyrics and seed. Seconds of computing for one minute of music, composition included; the
ACE-Step rows were measured before DreamVAE and 20 threads (now 121 s for `alta-plus`, table above). Wrong
words: an automatic transcription compared with the lyrics; two to four songs each, so a hint and not a ranking.

| Engine | Model | Seconds | Wrong words | Used |
| --- | --- | ---: | --- | --- |
| acestep.cpp | ACE-Step `alta-plus`, Q4_K_M | 131 | 10 of 111 | **yes** |
| acestep.cpp | ACE-Step `alta-plus`, 16 steps, CFG 3 | 315 | 5 of 111 | no |
| acemusic.cpp | ACE-Music V1 Flash, Q8_0 | 691 | 12 of 111 | no: five times slower, not better by ear |
| audio.cpp | ACE-Music V1 Flash, Q8_0, songs of 24–30 s | 614 | 1 of 50 | no |
| audio.cpp | YuE2 3B, Q8_0, one song | 608 | 23 of 26 | no: does not sing in Italian |
| audio.cpp | GroovaMusic, Q8_0, songs of 24–30 s | 1399 | 41 of 50 | no: does not sing in Italian |

Synthesis only, rock song of 60 s, `alta` (10 threads, standard decoder):

| DiT file | Seconds | Memory (GiB) |
| --- | ---: | ---: |
| **Q4_K_M** | 92 | 7.1 |
| Q8_0 | 115 | 9.8 |
| Q4_0 | 121 | 6.9 |
| Q5_0 | 137 | 7.5 |
| Q5_1 | 190 | 7.8 |

The files of the language model are close: Q5_K_M 34 s, Q6_K (used) 36, Q5_0 36, Q5_1 40.

| `alta-plus`, synthesis of 60 s | 10 threads | 20 threads |
| --- | ---: | ---: |
| standard decoder | 92 s | 83 s |
| DreamVAE | 85 s | **75 s** |

- **CFG** above 1 follows the lyrics more closely and doubles the computing: `finale` goes from 16 % and 96 % of wrong words (pop and rock) to
  4 % and 11 % with CFG 4, from 124 to 216 s.
- **DCW** (wavelet correction of each step) costs no time; in 8 songs the wrong words never grew and fell in two.

| Language model | Composition of 30 s (s) |
| --- | --- |
| 4B Q8_0 | 24 |
| 4B Q6_K | 18 |
| 1.7B Q8_0 | 12 |

| Other Music tasks (60 s song) | Seconds |
| --- | --- |
| separate vocals and accompaniment, or 4 or 6 stems (htdemucs) | 22 |
| 4 stems, best model (htdemucs_ft) | 76 |
| remix (turbo XL) | 232 |
| cover (turbo 2B) | 114 |
| redo a 15 s section (turbo 2B) | 112 |
| extend by 30 s (turbo 2B) | 168 |

**Q4 against Q8**, songs of 3 minutes, times in minutes. Q4_K_M takes 14–27 % less; the owner listened to the pairs and chose Q4, now used
by every variant that has a Q4 file:

| Song, variant | Q4_K_M | Q8_0 |
| --- | --- | --- |
| rock, alta | **7:00** | 8:09 |
| rock, finale | **8:27** | 11:15 |
| rock, massima | **19:15** | 26:33 |
| pop, massima | **19:42** | 26:57 |

## Sounds

| Model | Request | Output | Seconds |
| --- | --- | --- | --- |
| Stable Audio 3 small · effects | effect of 5 s / 10 s | 5 s / 10 s | 2 / 4 |
| Stable Audio 3 small · music | instrumental of 30 s | 30 s | 8 |
| Stable Audio 3 small · music | drum loop, 8 bars at 90 bpm | 21.3 s | 6 |
| Stable Audio 3 medium · music | instrumental of 20 s | 20 s | 28 |
| Magenta RealTime 3 | instrumental of 20 s | 20 s | 77 |
| MiDashengLM-Gen | audio scene of 10 s | 3.7 s | 61 |
| MOSS-SoundEffect v2 | effect of 5 s, 10 steps | 5 s | 162 |

```mermaid
%%{init: {"themeVariables": {"xyChart": {"plotColorPalette": "#3b6ea8"}}}}%%
xychart-beta horizontal
    title "Seconds of compute per second of audio"
    x-axis ["SA3 small effects", "SA3 small music", "SA3 medium", "Magenta RT3", "MiDashengLM-Gen", "MOSS-SoundEffect 10 steps"]
    y-axis "s per s of audio" 0 --> 55
    bar [0.4, 0.27, 1.4, 3.85, 16.5, 32.4]
```

### Sound models in Q4

Same request, same seed, model already in memory; the best of three runs for Stable Audio, one run for the others. The files were
compared by ear on a private page.

| Model | Request | Before (s) | Q4 (s) | Memory before → Q4 (GB) | Used |
| --- | --- | ---: | ---: | --- | --- |
| Stable Audio 3 small · music, model and decoder | 30 s | 7.2 | 6.7 | 2.3 → 1.9 | **Q4_K_M** |
| Stable Audio 3 small · effects, model and decoder | 8 s / 12 s | 3.0 / 3.6 | 3.1 / 3.9 | 2.1 → 1.5 | **Q4_K_M** |
| Stable Audio 3 medium, model and decoder | 30 s | 32.3 | 28.4 | 7.4 → 5.6 | **Q4_K_M** |
| MOSS-SoundEffect v2 | 8 s / 12 s, 10 steps | 204 / 200 | 193 / 194 | 5.2 → 3.9 | Q8_0: the Q4 sounds worse |
| Magenta RealTime 3 | 20 s | 79 | 61 | 3.3 → 2.3 | **Q4_K** |
| ACE-Step `veloce-plus` | song | 259 | 212 | 3.7 → 3.8 | **Q4_K_M** |
| ACE-Music V1 Flash | song | 336 | 322 | 20.7 → 18.9 | removed: ACE-Step is faster |

MiDashengLM-Gen was removed: its scenes were not convincing in Q8_0 nor in Q4. A request for a scene now goes to the effects.

## Voices

16 of the 27 voices of the voice service, same sentence of 11–16 s; real-time factor = compute time / audio length (below 1 = faster than real time).

```mermaid
%%{init: {"themeVariables": {"xyChart": {"plotColorPalette": "#3b6ea8"}}}}%%
xychart-beta horizontal
    title "Real-time factor (lower is faster)"
    x-axis ["kokoro-if_sara", "kokoro-im_nicola", "kokoro-af_heart-it", "kokoro-bf_emma-it", "kokoro-ff_siwis-it", "kokoro-am_michael-it", "kokoro-sara+heart", "kokoro-sara+emma", "kitten-giulia", "kitten-chiara", "kitten-marco", "kitten-luca", "canora-giulia", "piper-paola", "piper-serena", "piper-riccardo"]
    y-axis "factor" 0 --> 0.8
    bar [0.32, 0.31, 0.29, 0.3, 0.3, 0.31, 0.32, 0.32, 0.74, 0.29, 0.29, 0.29, 0.41, 0.06, 0.07, 0.06]
```

| Voice | Engine | Compute (s) | Audio (s) | Real-time factor |
| --- | --- | --- | --- | --- |
| kokoro-if_sara | Kokoro | 3.7 | 11.5 | 0.32 |
| kokoro-im_nicola | Kokoro | 4.0 | 13.1 | 0.31 |
| kokoro-af_heart-it | Kokoro | 4.3 | 14.6 | 0.29 |
| kokoro-bf_emma-it | Kokoro | 4.0 | 13.3 | 0.3 |
| kokoro-ff_siwis-it | Kokoro | 4.2 | 13.8 | 0.3 |
| kokoro-am_michael-it | Kokoro | 4.9 | 15.9 | 0.31 |
| kokoro-sara+heart | Kokoro | 4.1 | 13.0 | 0.32 |
| kokoro-sara+emma | Kokoro | 3.8 | 12.0 | 0.32 |
| kitten-giulia | Kitten | 8.9 | 12.1 | 0.74 |
| kitten-chiara | Kitten | 3.2 | 11.2 | 0.29 |
| kitten-marco | Kitten | 3.1 | 10.6 | 0.29 |
| kitten-luca | Kitten | 3.2 | 11.2 | 0.29 |
| canora-giulia | Canora | 6.5 | 15.7 | 0.41 |
| piper-paola | Piper | 0.6 | 10.9 | 0.06 |
| piper-serena | Piper | 0.8 | 11.0 | 0.07 |
| piper-riccardo | Piper | 0.7 | 12.2 | 0.06 |

The other 11 voices, Reverb (Italian male voices and a French female voice reading Italian) and Libra (multilingual
voices reading Italian), on a longer sentence with audio.cpp 990bb95e; a transcription of every clip understood all the
words but 3–5 % for libra-jon, libra-sam and reverb-fr_female-it. Reverb takes 1.4–1.5 GB of memory, Libra 2.0–2.5 GB.
The e6f39a4e build of the configuration starts them 3 times faster from cold (Reverb 4 s, Libra 7 s for a 5 s
sentence, model loading included):

| Voice | Engine | Compute (s) | Audio (s) | Real-time factor |
| --- | --- | --- | --- | --- |
| reverb-it_male_standard | Reverb | 9.9 | 14.3 | 0.69 |
| reverb-it_male_expressive | Reverb | 10.7 | 14.6 | 0.73 |
| reverb-fr_female-it | Reverb | 8.4 | 11.9 | 0.71 |
| libra-nina | Libra | 12.3 | 13.9 | 0.88 |
| libra-sofia | Libra | 13.2 | 14.9 | 0.89 |
| libra-aliya | Libra | 12.1 | 13.8 | 0.88 |
| libra-maya | Libra | 13.1 | 14.9 | 0.88 |
| libra-omar | Libra | 12.8 | 14.6 | 0.88 |
| libra-jon | Libra | 12.0 | 13.3 | 0.9 |
| libra-bob | Libra | 12.4 | 14.1 | 0.88 |
| libra-sam | Libra | 12.1 | 13.6 | 0.89 |

## Dictation

Two Italian sentences of 5.9 and 7.3 s, through the transcription service (model already loaded):

| Model | Real-time factor | Errors |
| --- | --- | --- |
| Fluid Speech Pro (fluid) | 0.05 | 1 ("Scrivemi" for "Scrivimi") |
| Cohere Transcribe 2.0 Nano | 0.05–0.07 | 0 |

A sentence takes 0.3–0.4 s of compute; the first one after loading 1–2 s. The default is `fluid-clean`, which drops
fillers and repeated words.

## Faces

PhotoMaker v1 and v2 on RealVisXL Lightning, from one synthetic face photo: 2–3.5 minutes per portrait (v2 needs the InsightFace embedding, computed on the CPU in a few seconds).

**Stable Audio 3 in Q4_K_M**, model and decoder, in use now. Mean of two requests, model already loaded:

| Model | Before (F16, F32 decoder): s, GiB | Q4_K_M: s, GiB |
| --- | --- | --- |
| small · music | 7.3, 2.2 | **6.7, 1.7** |
| small · effects | **3.3**, 2.0 | 3.5, **1.5** |
| medium · music | 32.5, 7.3 | **28.4, 5.5** |

## Open WebUI

- **Prompt size**: with nothing switched on, a message carries only the system prompt with the date and the line with the
  time. 🧰 Auto tools adds the description of a tool only in the chats that need it; built-in tools are off.
- **Tool descriptions** (approximate tokens added to the prompt when the tool is on, Gemma 4 tokenizer and chat format; with
  the Qwen format the same tools cost about 20–60 % more; 🔤 Lettering not measured). They sit at the head of the prompt and
  stay in the engine's cache:

| Tool | Functions | Tokens |
| --- | --- | --- |
| 🎨 Images | 2 | ~345 |
| 🪄 Retouch | 4 | 416 |
| 🎵 Music | 1 | 390 |
| 🎛️ Remix | 2 | 545 |
| 🔊 Sounds | 1 | 346 |
| 🎬 Video | 1 | 306 |
| 👤 Faces | 1 | 224 |
| 📄 Documents | 4 | 462 |
| 🌐 Web | 2 | 145 |
| 💻 Machine (Open Terminal) | 7 | 1138 (about 163 of them system prompt) |
| **All of these** | 25 | **~4317** |

  Open Terminal shows the model 7 of its functions (searches go through `run_command` with grep and find) with shorter
  descriptions, both patched in its image ([Dockerfile](../config/open-webui/open-terminal/Dockerfile)).
- **Reasoning selector**: the per-request cap (`thinking_budget_tokens`) is honoured by Janas, and by ik_llama.cpp when
  the command line has no `--reasoning-budget`; see [reasoning levels](#reasoning-levels). With Off there is no reasoning
  and no extra process.
- **Image prompts in English**: image models understand English best. The parameter is described as "ENGLISH ONLY, also
  when the user writes Italian: translate it yourself, other languages are rejected", and a prompt in another language
  comes back as an error that asks for it in English. The check is right on 30 hand-written cases out of 30 and on 81 real
  prompts out of 81 (quoted words do not count). Qwen4 and Qwen3.6 write the prompt in English at the first call 12 times
  out of 12; after a rejected call Qwen4 and Gemma 4 call again in English 18 times out of 18.
- **Shape and size of an image** (Images 1.9.12): with one parameter for both, the chat models passed one and dropped the other ("large image in 16:9" →
  `16:9`, "vertical draft" → `draft`). With `aspect_ratio` and `size` apart, on the same 22 Italian requests without reasoning, calls with every value
  right: Gemma 4 26B 17 → 21, Qwen4 14 → 20, Qwen3.6 12 → 19. On 35 requests, 13 of them new: 31, 33 and 27. What is left is mostly the shape of a thing in
  the scene taken for that of the picture ("a vertical painting on the wall"). Gemma 4 E4B asked apart gets 32: not worth one more call per image.
- **Choice of the image model**: 27 cases (entry picked in the menu, name in the message, ambiguous name, unknown style,
  edits, …) without the helper: no error. With the helper 4 out of 4: it takes 45–57 s the first time, when it reads the
  catalogue, then 5–16 s.
- **Timings**: the ⏱ Timings filter shows a line like "9.6 s · reading 0.1 s (1 new, 778 cached) · thinking 8.8 s ·
  answer 0.6 s · 194 tokens, 20.4 tokens/s" above an answer of Gemma 4; a cold start of a small model adds "loading 3.3 s".
- **Tool calls**: see [chat models](#chat-models): 8 out of 8 for the main chat models.
