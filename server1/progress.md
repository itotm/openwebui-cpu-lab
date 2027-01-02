# server1 — from the first tests to today

[← server1](README.md)

The first measurements (19 November 2026, stock engines, 65 W power limit) against the configuration of this repository
(25 December 2026). Same machine, no GPU, same work on both sides: same model, same image area, same song, same clip.
For the current results in detail see the [tests](tests/README.md).

**In short:** almost everything runs about **twice as fast**, songs three and a half times. Most of it comes from engines and
models: **1.4 to 2.1 times at equal power**. Going from 65 to 150 W gives about 1.3 times on images and songs, and almost
nothing in chat.

## Engines and models, at equal power

Same work and same power limit before and after, so only the software changes.

```mermaid
%%{init: {"themeVariables": {"xyChart": {"plotColorPalette": "#3b6ea8"}}}}%%
xychart-beta horizontal
    title "Engines and models only, times faster"
    x-axis ["60 s song (ACE-Step)", "Prompt reading, Gemma 4", "Image, Z-Image Turbo", "Image, ERNIE-Image Turbo", "Image, FLUX.2 klein 9B", "Image, FLUX.2 klein 4B", "Chat, Qwen3.6 35B-A3B", "Prompt reading, Qwen3.6", "Chat, Gemma 4 26B-A4B"]
    y-axis "times faster" 0 --> 4
    bar [2.1, 2, 1.9, 1.9, 1.9, 1.7, 1.7, 1.6, 1.4]
```

| Work | Before | After | Times faster | What changed | Power limit |
| --- | --- | --- | --- | --- | --- |
| 60 s song (ACE-Step) | 310 s | 148 s | **2.1×** | LLAMAFILE in acestep.cpp, metadata given in advance | 65 W |
| Prompt reading, Gemma 4 | 57 tokens/s | 113 tokens/s | **2.0×** | ik_llama.cpp in place of llama.cpp | 65 W |
| Image, Z-Image Turbo | 415 s | 214 s | **1.9×** | Unsloth build and 4-bit weights | 150 W |
| Image, ERNIE-Image Turbo | 574 s | 300 s | **1.9×** | Unsloth build | 150 W |
| Image, FLUX.2 klein 9B | 316 s | 168 s | **1.9×** | Unsloth build | 150 W |
| Image, FLUX.2 klein 4B | 147 s | 86 s | **1.7×** | Unsloth build and 4-bit weights | 150 W |
| Chat, Qwen3.6 35B-A3B | 11.3 tokens/s | 18.8 tokens/s | **1.7×** | MTP drafts on ik_llama.cpp, then Janas | 65 W |
| Prompt reading, Qwen3.6 | 80 tokens/s | 129 tokens/s | **1.6×** | ik_llama.cpp in place of llama.cpp | 65 W |
| Chat, Gemma 4 26B-A4B | 15.2 tokens/s | 20.9 tokens/s | **1.4×** | MTP drafts on ik_llama.cpp | 150 W |

## Power and memory, on their own

Same engine and same model, only the hardware changes. Chat is limited by memory bandwidth, not by the processor.

```mermaid
%%{init: {"themeVariables": {"xyChart": {"plotColorPalette": "#3b6ea8"}}}}%%
xychart-beta horizontal
    title "Hardware only, times faster"
    x-axis ["Image, FLUX.2 klein 4B", "60 s song (ACE-Step)", "Chat, Qwen3.6: memory", "Chat, Qwen3.6: power"]
    y-axis "times faster" 0 --> 3
    bar [1.3, 1.3, 1.03, 1.01]
```

| Work | Before | After | Times faster | What changed |
| --- | --- | --- | --- | --- |
| Image, FLUX.2 klein 4B | 193 s | 147 s | **1.3×** | 65 to 150 W, new cooler |
| 60 s song (ACE-Step) | 148 s | 115 s | **1.3×** | 65 to 150 W |
| Chat, Qwen3.6: memory | 25.9 tokens/s | 26.8 tokens/s | **1.03×** | memory from 3200 to 3333 MT/s |
| Chat, Qwen3.6: power | 18.8 tokens/s | 19 tokens/s | **1.01×** | 65 to 150 W, on Janas |

## In total, power included

```mermaid
%%{init: {"themeVariables": {"xyChart": {"plotColorPalette": "#3b6ea8"}}}}%%
xychart-beta horizontal
    title "Times faster than the first measurement"
    x-axis ["60 s song (ACE-Step)", "Chat, Qwen3.6 35B-A3B", "Chat, Gemma 4 26B-A4B", "Image, FLUX.2 klein 4B", "Prompt reading, Gemma 4", "1 s video, LTX-2.3", "1 s video, MiniMax-H3 Flash", "Prompt reading, Qwen3.6", "Image, Fibo 2.0", "Image, FLUX.3 klein"]
    y-axis "times faster" 0 --> 3
    bar [3.5, 2.6, 2.3, 2.2, 2.1, 2, 1.8, 1.7, 1.5, 1.3]
```

| Work | First measurement | Now | Times faster |
| --- | --- | --- | --- |
| 60 s song (ACE-Step) | 310 s (19 Nov) | 88 s (2 Jan) | **3.5×** |
| Chat, Gemma 4 26B-A4B | 10.3 tokens/s (19 Nov) | 23.2 tokens/s (1 Jan) | **2.3×** |
| Chat, Qwen3.6 35B-A3B | 11.3 tokens/s (19 Nov) | 29.9 tokens/s (1 Jan) | **2.6×** |
| Image, FLUX.2 klein 4B | 193 s (27 Nov, 65 W) | 88 s (19 Dec) | **2.2×** |
| Prompt reading, Gemma 4 | 57 tokens/s (19 Nov) | 122 tokens/s (16 Dec) | **2.1×** |
| 1 s video, LTX-2.3 | 9.3 min (24 Nov) | 4.6 min (28 Nov) | **2.0×** |
| 1 s video, MiniMax-H3 Flash | 11.3 min (24 Nov) | 6.3 min (28 Nov) | **1.8×** |
| Prompt reading, Qwen3.6 | 80 tokens/s (19 Nov) | 137 tokens/s (24 Dec) | **1.7×** |
| Image, Fibo 2.0 | 230 s (28 Dec) | 157 s (31 Dec), draft 92 s | **1.5×** |
| Image, FLUX.3 klein | 202 s (19 Dec) | 160 s (31 Dec), draft 67 s | **1.3×** |

## Chat

```mermaid
%%{init: {"themeVariables": {"xyChart": {"plotColorPalette": "#3b6ea8"}}}}%%
xychart-beta
    title "Qwen3.6 35B-A3B, generation speed"
    x-axis ["19 Nov", "20 Nov", "24 Nov", "7 Dec", "16 Dec", "24 Dec", "29 Dec", "1 Jan"]
    y-axis "tokens/s" 0 --> 35
    bar [11.3, 16.3, 18.8, 26.8, 27.9, 25.8, 27, 29.9]
```

```mermaid
%%{init: {"themeVariables": {"xyChart": {"plotColorPalette": "#3b6ea8"}}}}%%
xychart-beta
    title "Gemma 4 26B-A4B, generation speed"
    x-axis ["19 Nov", "27 Nov", "10 Dec", "24 Dec", "29 Dec", "1 Jan"]
    y-axis "tokens/s" 0 --> 30
    bar [10.3, 20.9, 22.3, 24, 22.7, 23.2]
```

| Model | Date | Tokens/s | What changed |
| --- | --- | --- | --- |
| Qwen3.6 35B-A3B | 19 Nov | 11.3 | stock llama.cpp |
| Qwen3.6 35B-A3B | 20 Nov | 16.3 | ik_llama.cpp with MTP drafts |
| Qwen3.6 35B-A3B | 24 Nov | 18.8 | Janas, still at 65 W |
| Qwen3.6 35B-A3B | 7 Dec | 26.8 | from here real answers instead of the short test; memory at 3333 MT/s |
| Qwen3.6 35B-A3B | 16 Dec | 27.9 | newer Janas |
| Qwen3.6 35B-A3B | 24 Dec | 25.8 | 4-bit output head (+5.8 % in the direct comparison) |
| Qwen3.6 35B-A3B | 29 Dec | 27.0 | 1-bit output head (25.3 → 27.0 in the direct comparison) |
| Qwen3.6 35B-A3B | 1 Jan | 29.9 | nothing: other questions, the ones of the [comparison](../comparison.md#speed) |
| Gemma 4 26B-A4B | 19 Nov | 10.3 | stock llama.cpp |
| Gemma 4 26B-A4B | 27 Nov | 20.9 | ik_llama.cpp with MTP drafts, 150 W, QAT file |
| Gemma 4 26B-A4B | 10 Dec | 22.3 | newer ik_llama.cpp |
| Gemma 4 26B-A4B | 24 Dec | 24 | Janas, since 20 Dec |
| Gemma 4 26B-A4B | 29 Dec | 22.7 | 7 experts instead of 8 (21.7 → 22.7 in the direct comparison; other questions than on 24 Dec) |
| Gemma 4 26B-A4B | 1 Jan | 23.2 | nothing: the questions of the comparison |

## Images

Same model, same steps, same area (768×768 or 880×672), both at 150 W: stock stable-diffusion.cpp on 27 November
against today.

```mermaid
%%{init: {"themeVariables": {"xyChart": {"plotColorPalette": "#3b6ea8"}}}}%%
xychart-beta horizontal
    title "Time saved per image"
    x-axis ["Z-Image Turbo", "ERNIE-Image Turbo", "Z-Image Turbo NSFW v2", "FLUX.2 klein 9B", "Qwen-Image 2.1 Turbo", "Anima Turbo", "FLUX.2 klein 4B", "Mage-Flow Turbo", "RealVisXL V5 Lightning", "LUSTIFY Endgame"]
    y-axis "% of the time" 0 --> 60
    bar [48, 48, 48, 47, 47, 45, 42, 26, 10, 2]
```

| Model | 27 Nov (s) | Now (s) | Time saved |
| --- | --- | --- | --- |
| Z-Image Turbo | 415 | 214 | 48 % |
| ERNIE-Image Turbo | 574 | 300 | 48 % |
| Z-Image Turbo NSFW v2 | 412 | 216 | 48 % |
| FLUX.2 klein 9B | 316 | 168 | 47 % |
| Qwen-Image 2.1 Turbo | 490 | 261 | 47 % |
| Anima Turbo | 186 | 102 | 45 % |
| FLUX.2 klein 4B | 153 | 88 | 42 % |
| Mage-Flow Turbo | 54 | 40 | 26 % |
| RealVisXL V5 Lightning | 51 | 46 | 10 % |
| LUSTIFY Endgame | 63 | 62 | 2 % |

FLUX.2 klein 4B step by step, 768×768:

```mermaid
%%{init: {"themeVariables": {"xyChart": {"plotColorPalette": "#3b6ea8"}}}}%%
xychart-beta
    title "FLUX.2 klein 4B, seconds per image"
    x-axis ["Start: 65 W, stock cooler", "New cooler, 150 W", "Unsloth engine", "4-bit weights"]
    y-axis "seconds" 0 --> 200
    bar [193, 147, 105, 86]
```

## Songs

A 60-second song with ACE-Step, 8 steps:

```mermaid
%%{init: {"themeVariables": {"xyChart": {"plotColorPalette": "#3b6ea8"}}}}%%
xychart-beta
    title "Seconds for a 60 s song"
    x-axis ["19 Nov", "22 Nov", "28 Nov", "2 Jan"]
    y-axis "seconds" 0 --> 350
    bar [310, 148, 115, 88]
```

| Step | Seconds |
| --- | --- |
| Start (19 Nov) | 310 |
| LLAMAFILE and metadata, 65 W (22 Nov) | 148 |
| 150 W (28 Nov) | 115 |
| DreamVAE, 20 threads, Q4_K_M (2 Jan) | 88 |

## Video

Minutes for one second of draft video. The gain is mostly hardware and cannot be split: power limit, cooler and the disk
holding the models (hard disk, then NVMe) changed together.

```mermaid
%%{init: {"themeVariables": {"xyChart": {"plotColorPalette": "#3b6ea8"}}}}%%
xychart-beta horizontal
    title "Time saved per second of video"
    x-axis ["LTX-2.3", "MiniMax-H3 Flash", "MiniMax-H3 Flash Ref", "MiniMax-H3 pruned"]
    y-axis "% of the time" 0 --> 60
    bar [51, 44, 41, 40]
```

| Model | 24 Nov, 65 W | 28 Nov, 150 W | Time saved |
| --- | --- | --- | --- |
| LTX-2.3 | 9.3 min | 4.6 min | 51 % |
| MiniMax-H3 Flash | 11.3 min | 6.3 min | 44 % |
| MiniMax-H3 Flash Ref | 13.1 min | 7.7 min | 41 % |
| MiniMax-H3 pruned | 16.9 min | 10.1 min | 40 % |

## Where the gain comes from

| Change | Measured | Effect |
| --- | --- | --- |
| MTP drafts in chat | Gemma 4 15.2 → 20.9 tokens/s, Qwen3.6 12.4 → 16.3 | +31…+38 % |
| Unsloth build of stable-diffusion.cpp | Z-Image, klein, Qwen-Image, ERNIE, Anima, klein 9B | 28–46 % less time |
| 4-bit image weights (only on that build) | klein 105 → 86 s, Z-Image 268 → 214 s | 15–20 % less time |
| Q5_1 in place of Q8 for three image models | FLUX.3 197 → 160 s, Fibo 233 → 157, Qwen-Image 321 → 261 | 19–33 % less time |
| Draft at full size (half the sides, enlarged, one full step) | FLUX.3 160 → 67 s, Fibo 157 → 92 | 41–58 % less time |
| New cooler and 150 W limit | klein 193 → 147 s, song 148 → 115 s, Qwen3.6 in chat 18.8 → 19.0 tokens/s | 22–24 % less time on images and songs, almost nothing in chat |
| ik_llama.cpp in place of llama.cpp | prompt reading: Qwen3.6 80 → 129 tokens/s, Gemma 4 57 → 113 | 1.6–2 times |
| Janas in place of ik_llama.cpp | Qwen3.6 17.6 → 26.8 tokens/s, Gemma 4 20.7 → 22.2 | +52 % and +7 % |
| LLAMAFILE in stable-diffusion.cpp and acestep.cpp | klein at 512×512 136 → 111 s, 30 s of music 131 → 85 s | 18–35 % less time |
| 1-bit output head in Janas | Qwen4 20.4 → 23.7 tokens/s, Qwen3.6 25.3 → 27.0 | +16 % and +6 % |
| Q4 in place of Q8 for songs of 3 minutes | massima 26:33 → 19:15, alta 8:09 → 7:00 | 14–27 % less time |
| Memory from 3200 to 3333 MT/s | bandwidth +4–10 % | +2…+4 % in chat |

## How to read the numbers

- **Different methods in chat.** The first figures come from `llama-bench` (128 tokens), today's from real answers of up
  to 1,500 tokens. MTP drafts help more on code than on prose: today's figure is a mean of the two.
- **Noise between days.** The same model moves by a few tokens/s: Qwen3.6 shows 27.9 on 16 December and 25.8 on the 24th,
  although the change of the 24th made it 5.8 % faster in alternating launches.
- **Video** was last measured on 28 November.
- **No gain** for LUSTIFY (63 → 62 s), and MiniMax-H3-Image does not start on the Unsloth build (159 s on 27 November,
  198 s on 19 December).
