"""English names, descriptions and tags of the llama-swap entries, used by modelli.py (Open WebUI model menu).
CHAT: id -> (name, description, reads images, alias or None). IMMAGINI and ALTRE: id -> (name, description, alias or None).
TAG: what each chat entry is for, then how it behaves. VARIANTI: Open WebUI cards based on a chat entry without thinking
(⚡ fast; empty here). LIVELLI and RAGIONAMENTO: levels of the reasoning selector and the default level of each entry that
offers it. The names of the image menu are in catalogo/catalogo_immagini.py."""

CHAT = {
    "gemma-4-26b-a4b": ("💎 Gemma 4 26B-A4B", "The default: reads images (photos, screenshots, scanned documents). Janas engine; thinks before answering. ~24 tokens/s, 32k context.", True, None),
    "qwen4-35b-a3b": ("🐲 Qwen4 35B-A3B", "Qwen4 in the Swift version, which thinks less and answers sooner: code, analysis, tools, translations, long texts. Janas engine; thinks before answering. Text only. ~23 tokens/s, 32k context.", False, None),
    "janas-qwen3.6-35b-a3b": ("🐉 Qwen3.6 35B-A3B", "Code, analysis, tools, translations, long texts. Janas engine; thinks before answering. Text only. ~27 tokens/s, 32k context.", False, None),
    "qwen3.6-35b-a3b-abliterated": ("🔓 Qwen3.6 35B-A3B uncensored", "No refusals (heretic version): for explicit images and topics the others avoid. Janas engine; thinks before answering. Text only: it calls the image tools but does not read pictures. ~32 tokens/s, 32k context.", False, None),
    "qwen3.6-35b-a3b-documenti": ("📄 Qwen3.6 35B-A3B · documents 128k", "For long documents, up to about 100 pages (128k context): reading takes minutes (about 7 min for 30k tokens), then ~11 tokens/s (~18 with short texts). Thinks, reads images.", True, None),
    "nemochonk-nano": ("💻 NemoChonk Nano 95B-A7B", "For code, the most accurate one here. Thinks before answering, reads images. ~7.5 tokens/s, 32k context.", True, None),
    "qwen3-vl-30b-a3b-thinking": ("👁️ Qwen3-VL 30B-A3B Thinking", "Reads images in detail: text in photos and scanned pages (receipts, letters, forms), screenshots, charts and tables, handwriting; describes and compares pictures. Thinks step by step before answering. ~18 tokens/s, 32k context.", True, None),
    "hy-mt3-30b": ("🌍 Hy-MT3 30B translator", "Tencent translator (102 languages): write or paste the text; it goes to Italian, or to English if it is Italian, or to the language named at the start (\"in French: ...\"). One message at a time, no chat. ~14 tokens/s, 8k context.", False, None),
}

TAG = {
    "gemma-4-26b-a4b": ["everyday", "writing", "analysis", "reasoning"],
    "qwen4-35b-a3b": ["newest", "code", "analysis", "translation", "long texts", "reasoning"],
    "janas-qwen3.6-35b-a3b": ["fast", "code", "analysis", "translation", "long texts", "reasoning"],
    "qwen3.6-35b-a3b-abliterated": ["uncensored", "fast", "reasoning"],
    "qwen3.6-35b-a3b-documenti": ["documents", "128k", "reasoning", "slow"],
    "nemochonk-nano": ["code", "reasoning", "slow"],
    "qwen3-vl-30b-a3b-thinking": ["text in photos", "handwriting", "charts", "reasoning"],
    "hy-mt3-30b": ["translation", "102 languages"],
}

IMMAGINI = {
    "img-flux2-klein-4b": ("FLUX.2 klein 4B", "Images, fast and good for edits too: ~1 min 30 s at 768 px", "✏️ FLUX.2 klein 4B · fast, edits · 1m30"),
    "img-flux2-klein-4b-tae": ("FLUX.2 klein 4B · fast decode (TAE)", "Like klein 4B with fast decoding: ~1 min 20 s at 768 px", "⏩ FLUX.2 klein 4B TAE · fast decode · 1m20"),
    "img-mage-flow-turbo": ("Mage-Flow Turbo", "Images with good prompt adherence and lettering: ~35 s at 768 px", "🔤 Mage-Flow · lettering, quick · 35s"),
    "img-realvisxl-v5-lightning": ("RealVisXL V5 Lightning (SDXL)", "Photorealistic images, light censorship, 6 steps, always 768x768: ~35 s", "📷 RealVisXL · photos, quick · 35s"),
    "img-realvisxl-v5-lightning-tae": ("RealVisXL V5 Lightning (SDXL) · fast decode (TAE)", "Like RealVisXL with fast decoding, always 768x768: ~30 s (estimate)", "⏩ RealVisXL TAE · fast decode · 30s"),
    "img-minimax-h3-image": ("MiniMax-H3-Image", "Images and edits with up to 16 references, 20B distilled to 6 steps. MiniMax H3-Image license (excludes the EU); ~2 min 40 s at 768 px", "🧷 MiniMax-H3-Image · references · 2m40"),
    "img-z-image-turbo": ("Z-Image Turbo", "Photorealistic images: ~3 min 50 s at 768 px", "📷 Z-Image · best photos · 3m50"),
    "img-z-image-turbo-tae": ("Z-Image Turbo · fast decode (TAE)", "Like Z-Image Turbo with fast decoding: ~3 min 40 s at 768 px", "⏩ Z-Image TAE · fast decode · 3m40"),
    "img-qwen-image-2.1-turbo": ("Qwen-Image 2.1 Turbo", "Images, the best open model (lettering, transparent background): ~5 min 40 s at 768 px (non-commercial)", "🏆 Qwen-Image 2.1 · top quality · 5m40"),
    "img-qwen-image-2.1-turbo-tae": ("Qwen-Image 2.1 Turbo · fast decode (TAE)", "Like Qwen-Image 2.1 with fast decoding: ~5 min 15 s at 768 px (non-commercial)", "⏩ Qwen-Image 2.1 TAE · fast decode · 5m15"),
    "img-flux2-klein-9b": ("FLUX.2 klein 9B", "Images, quality on par with Z-Image: ~2 min 30 s at 768 px (non-commercial license)", "🎨 FLUX.2 klein 9B · high quality · 2m30"),
    "img-flux2-klein-9b-tae": ("FLUX.2 klein 9B · fast decode (TAE)", "Like klein 9B with fast decoding: ~2 min 25 s at 768 px (estimate)", "⏩ FLUX.2 klein 9B TAE · fast decode · 2m25"),
    "img-anima-turbo": ("Anima Turbo 1.2", "Anime-style illustrations, Anima Turbo 1.2 (Q8_0), 8 steps; CircleStone non-commercial license; ~1 min 30 s at 768 px (estimate)", "🌸 Anima Turbo 1.2 · anime, best · 1m30"),
    "img-iris-3b-turbo": ("Iris-3B Turbo", "Images always at 1024x1024 (3B, no VAE), 4 steps; Apache 2.0; ~2 min 35 s", "⭐ Iris-3B Turbo · everyday · 2m40"),
    "img-ernie-image-turbo": ("ERNIE-Image Turbo", "Images with long text, posters and comics (Baidu, 8B), 8 steps; Apache 2.0; ~4 min 15 s at 768 px", "📰 ERNIE-Image Turbo · long text · 4m15"),
    "img-lustify-endgame": ("LUSTIFY ENDGAME DMD2 (SDXL)", "Uncensored photorealistic images, 8 steps, always 768x768: ~50 s", "🔞 LUSTIFY · explicit photos, quick · 50s"),
    "img-lustify-endgame-tae": ("LUSTIFY ENDGAME DMD2 (SDXL) · fast decode (TAE)", "Like LUSTIFY with fast decoding, always 768x768: ~40 s (estimate)", "🔞 LUSTIFY TAE · explicit, fast decode · 40s"),
    "img-z-image-turbo-nsfw": ("Z-Image Turbo NSFW v2", "Uncensored images (community version by lesliemore): ~3 min 50 s at 768 px", "🔞 Z-Image NSFW · explicit photos · 3m50"),
    "img-z-image-turbo-nsfw-tae": ("Z-Image Turbo NSFW v2 · fast decode (TAE)", "Like Z-Image NSFW with fast decoding: ~3 min 35 s at 768 px", "🔞 Z-Image NSFW TAE · explicit, fast decode · 3m35"),
    "img-anima-turbo-12b": ("Anima Turbo 1.2b", "Anime illustrations, Anima Turbo 1.2b (Q8_0), 8 steps; base of the Anima styles; CircleStone non-commercial license; ~1 min 30 s at 768 px (estimate)", "🌸 Anima 1.2b · anime, flat · 1m30"),
    "img-moss-image": ("MOSS-Image SFT + 4-step LoRA", "Images with excellent lettering and layouts (posters), also photos, anime and 3D; 4-step distilled LoRA (added by the Images tool); ~2 min 45 s at 768 px", "🔤 MOSS-Image · text, posters, styles · 2m45"),
    "img-wai-illustrious": ("WAI-Illustrious v17 + DMD2 (SDXL)", "Anime illustrations on SDXL (the most popular Illustrious fine-tune) with the DMD2 LoRA at 8 steps, always 768x768; ~1 min 10 s", "🌸 WAI v17 · anime, popular · 1m10"),
    "img-one-obsession": ("One Obsession v2.2 + DMD2 (SDXL)", "Anime illustrations on SDXL with the DMD2 LoRA at 8 steps, always 768x768; base of the One Obsession Retro style (1990s anime); ~1 min 10 s", "🌸 One Obsession · anime, retro · 1m10"),
    "img-raehoshi": ("Raehoshi-illust-XL 12 + DMD2 (SDXL)", "Anime illustrations on SDXL (Raelina's Illustrious XL 1.1 fine-tune, less oversaturation and noise) with the DMD2 LoRA at 8 steps, always 768x768; ~1 min 10 s", "🌸 Raehoshi XL · anime, clean colours · 1m10"),
    "img-nova-comic": ("Nova Comic XL v2 + DMD2 (SDXL)", "Western comic-book illustrations on SDXL with the DMD2 LoRA at 8 steps, always 768x768; ~1 min 35 s", "🗯 Nova Comic XL · western comics · 1m35"),
    "img-minimax-h3-2passi": ("MiniMax-H3-Image · 2-step pDMD", "MiniMax-H3-Image with the pDMD LoRA at 2 steps (added by the Images tool): about 3 times faster than the 6-step entry. MiniMax H3-Image license (excludes the EU); ~45 s at 768 px (estimate)", "🧩 MiniMax-H3 2-step · references, quick · 45s"),
    "img-realarchvis": ("RealArchvis XL v3 Lightning (SDXL)", "Architecture and interiors, photorealistic, SDXL Lightning 8 steps, always 768x768; images not for sale (license); ~2 min (estimate)", "🏛 RealArchvis XL · architecture, interiors · 2m"),
    "img-ming-image": ("Ming-Image 0.2 Design", "Graphic design: posters, logos, stickers, also with transparent background (Ant Group, Q8_0 + Ling-Mini Q3_K_M), 12 steps; ~4 min 30 s at 768 px (estimate)", "🪧 Ming-Image Design · posters, transparent bg · 4m30"),
    "img-ideogram-4.6": ("Ideogram 4.6 dev + TurboTime", "Posters, titles and logos with large lettering (Ideogram 4.6 dev), 4 steps with the TurboTime LoRA (added by the Images tool); Ideogram non-commercial license; ~3 min 40 s at 768 px", "🔤 Ideogram 4.6 · posters, titles · 3m40"),
    "img-beyond-reality": ("BEYOND REALITY 3.0 (Z-Image Turbo)", "Photorealistic images, a Z-Image Turbo fine-tune (10 steps): more natural skin and light than Z-Image; ~5 min 30 s at 768 px", "📷 BEYOND REALITY · very real photos · 5m30"),
    # solo modifiche: non va nell'elenco della connessione immagini di Open WebUI
    "img-mage-flow-edit": ("Mage-Flow Edit Turbo", "Instruction-based edits of an image, 4 steps (MIT license); the edit companion of Mage-Flow Turbo; ~40 s at 512 px", "🪄 Mage-Flow Edit · edits · 40s"),
}
SOLO_MODIFICHE = {"img-mage-flow-edit"}

ALTRE = {
    "img-upscale": ("Upscale x4 (MoSR/ESRGAN)", "Enlarges an image without redrawing it; called by upscale_image of the Images tool", None),
    "audio-sa3-music": ("Stable Audio 3 small · music", "Instrumental tracks and loops without vocals, up to 120 s (Sounds tool)", None),
    "audio-sa3-sfx": ("Stable Audio 3 small · effects", "Sound effects and ambiences, up to 120 s (Sounds tool)", None),
    "vid-h3-flash": ("Video · MiniMax-H3 HyperFlow Flash", "Video with audio, 14B distilled to 6 steps; from text, a start image or start+end images. MiniMax H3 license (excludes the EU). ~6 min per 1 s of draft video (448×256)", None),
    "vid-h3-flash-ref": ("Video · MiniMax-H3 HyperFlow Flash Ref", "Video with audio that keeps the people and objects of the reference images (<Picture 1>...). ~8 min per 1 s of draft video (448×256)", None),
    "vid-h3-pruned": ("Video · MiniMax-H3 pruned", "Base MiniMax-H3 (20B, pruned), 8 steps: slower than Flash, for comparison. ~10 min per 1 s of draft video (448×256)", None),
    "vid-ltx25-distilled": ("Video · LTX-2.5 distilled", "Video with audio, 22B distilled: 8 steps, or 2 with its LoRA; from text, a start image or start+end images. ~6 min per 2 s of draft video (352×352)", None),
    "img-photomaker": ("PhotoMaker (face service)", "Face service: starts its own sd-server and builds the PhotoMaker v1/v2 DGL programs on RealVisXL Lightning", None),
}

# id -> (nome, descrizione, voce di base, legge immagini, parametri aggiunti alla richiesta)
SENZA_RAGIONAMENTO = {"chat_template_kwargs": {"enable_thinking": False}}
VARIANTI = {
}

# Selettore del ragionamento nella chat (model_controls di Open WebUI 0.13.5): voce -> opzione predefinita.
# Off = enable_thinking false; Low/Medium = tetto in token (thinking_budget_tokens: ik lo rispetta solo se il comando non
LIVELLI = {
    "off": ("Off", SENZA_RAGIONAMENTO),
    "low": ("Low", {"thinking_budget_tokens": 1024}),
    "medium": ("Medium", {"thinking_budget_tokens": 2048}),
    "high": ("High", {"thinking_budget_tokens": 4096}),
}
RAGIONAMENTO = {
    "gemma-4-26b-a4b": "medium",
    "janas-qwen3.6-35b-a3b": "medium",
    "qwen4-35b-a3b": "medium",
    "qwen3.6-35b-a3b-documenti": "medium",
    "qwen3.6-35b-a3b-abliterated": "medium",
}
