"""English names, aliases and descriptions (with an icon) of the llama-swap entries, used by modelli.py and
immagini_conn.py (Open WebUI menus) and to write names and aliases in the llama-swap configuration.
CHAT: id -> (name, description, reads images, alias or None). IMMAGINI and ALTRE: id -> (name, description, alias or None).
VARIANTI: optional Open WebUI cards based on a chat entry with fixed parameters (none). LIVELLI and RAGIONAMENTO: levels of the
reasoning selector and the default level of each entry that offers it. STILI, SINONIMI_STILI, FAMIGLIE_STILI, GRUPPI,
TIPI: image styles (LoRA + prompt words, named in Italian), the other names a style can be asked by, the models each
style applies to, the image-menu groups and the model for each kind of image. STILI_MUSICA: the LoRA of the Music tool.
Speeds and times come from config/tempi.json (measured on this server); a value not measured yet is an estimate
marked with "?".
Image aliases must contain the parts the Images tool looks for: LUSTIFY, RealVisXL, Illustrious, Iris,
Mage-Flow Edit, MiniMax-H3-Image and "TAE" for the TAE entries. Alias icons are single characters (no variation
selector), because aliases travel in URLs."""
import json
import os
import re

_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "config", "tempi.json")
_T = json.load(open(_FILE, encoding="utf-8")) if os.path.exists(_FILE) else {}


def v(voce, stima):
    """Velocità (token/s) o tempo (es. 1m50) della voce: misurato qui, altrimenti una stima con '?'."""
    return str(_T[voce]) if voce in _T else f"{stima}?"


CHAT = {
    "gemma-4-26b-a4b": ("💎 Gemma 4 26B-A4B",
        f"The default: general purpose, writing, analysis, everyday questions. Reads images (photos, screenshots, scanned pages). Thinks before answering (Reasoning selector). ~{v('gemma-4-26b-a4b', '21')} tokens/s, 32k context.", True, None),
    "qwen4-35b-a3b": ("🐉 Qwen4 35B-A3B",
        f"Qwen4 (35B with 3B active): code, agents, analysis, long texts. Reads images. Thinks before answering (Reasoning selector). ~{v('qwen4-35b-a3b', '?')} tokens/s, 32k context.", True, None),
    "qwen4-35b-a3b-gsq": ("🐲 Qwen4 35B-A3B GSQ",
        f"The same Qwen4 in a smaller quantization (GSQ, 3 bits): faster and lighter, slightly less accurate. Reads images. Thinks before answering (Reasoning selector). ~{v('qwen4-35b-a3b-gsq', '?')} tokens/s, 32k context.", True, None),
    "qwen3.6-35b-a3b": ("🦉 Qwen3.6 35B-A3B",
        f"The most thorough: code, analysis, tools, long texts. Thinks at length before answering (no limit by default, Reasoning selector), reads images. ~{v('qwen3.6-35b-a3b', '18')} tokens/s, 32k context.", True, None),
    "inkling-2-mini": ("🦑 Inkling 2 Mini",
        f"Thinking Machines' model, strong at code and agents. Thinks (at most ~1500 tokens), reads images; less polished in Italian. ~{v('inkling-2-mini', '13')} tokens/s, 32k context.", True, None),
    "hy-mt3-30b-a3b": ("🌍 Hy-MT3 30B-A3B translator",
        f"Translations only (Tencent, 102 languages): paste a text, it answers with the translation into Italian, or into English if the text is Italian; to choose, start with the language, e.g. 'in French:'. Each message is translated on its own. ~{v('hy-mt3-30b-a3b', '?')} tokens/s.", False, None),
    "qwen3.6-35b-a3b-abliterated": ("🔓 Qwen3.6 35B-A3B uncensored",
        f"No refusals (abliterated by huihui-ai): for explicit images and topics the others avoid. Thinks, reads images. ~{v('qwen3.6-35b-a3b-abliterated', '18')} tokens/s, 32k context.", True, None),
    "qwen3.6-35b-a3b-documenti": ("📄 Qwen3.6 35B-A3B documents 128k",
        f"For long documents, up to about 100 pages: reading them takes minutes, then ~{v('qwen3.6-35b-a3b', '18')} tokens/s. Reads images.", True, "📄 Qwen3.6 35B-A3B · documents 128k"),
}

# ---- schede con parametri fissi e selettore del ragionamento ----
# Schede di Open WebUI sopra una voce di llama-swap (base_model_id, stesso processo), con parametri fissi nella
# richiesta. id -> (nome, descrizione, voce di base, legge le immagini, parametri della richiesta)
SENZA_RAGIONAMENTO = {"chat_template_kwargs": {"enable_thinking": False}}
VARIANTI = {}   # nessuna: una risposta senza ragionamento si ha con Reasoning su Off
# Selettore «Reasoning» nella chat (params.model_controls di Open WebUI): Off = enable_thinking false; Low/Medium/High =
# tetto in token (thinking_budget_tokens: ik_llama lo rispetta solo se il comando non ha --reasoning-budget, Janas
# sempre); Max = 32768 token, più del contesto: in pratica senza tetto.
LIVELLI = {
    "off": ("Off", SENZA_RAGIONAMENTO),
    "low": ("Low", {"thinking_budget_tokens": 768}),
    "medium": ("Medium", {"thinking_budget_tokens": 1536}),
    "high": ("High", {"thinking_budget_tokens": 4096}),
    "max": ("Max", {"thinking_budget_tokens": 32768}),   # non -1: con -1 Gemma su ik ragiona fino al limite senza rispondere
}
# voce -> livello predefinito: Medium per Gemma 4 e Qwen4; Max per le voci Qwen3.6 su ik, che senza tetto sono le più accurate.
RAGIONAMENTO = {
    "gemma-4-26b-a4b": "medium",
    "qwen4-35b-a3b": "medium",
    "qwen4-35b-a3b-gsq": "medium",
    "qwen3.6-35b-a3b": "max",
    "qwen3.6-35b-a3b-documenti": "max",
    "qwen3.6-35b-a3b-abliterated": "max",
}


def _img(voce, icona, corto, tempo_stima, uso, nome, descr):
    t = v(voce, tempo_stima)
    alias = f"{icona} {corto}" + (f" · {uso}" if uso else "") + f" · {t}"
    return (nome, descr.format(t=t), alias)


IMMAGINI = {
    "img-flux2-klein-4b": _img("img-flux2-klein-4b", "⭐", "FLUX.2 klein 4B", "1m50", "everyday, edits", "FLUX.2 klein 4B", "Images, fast and good for edits too: ~{t} at 768 px"),
    "img-flux2-klein-4b-tae": _img("img-flux2-klein-4b-tae", "⭐", "FLUX.2 klein 4B TAE", "1m40", "fast decode", "FLUX.2 klein 4B · fast decode (TAE)", "Like klein 4B with fast decoding: ~{t} at 768 px"),
    "img-mage-flow-turbo": _img("img-mage-flow-turbo", "🔤", "Mage-Flow", "55s", "lettering, follows the prompt", "Mage-Flow Turbo", "Images with good prompt adherence and lettering: ~{t} at 768 px"),
    "img-realvisxl-v5-lightning": _img("img-realvisxl-v5-lightning", "📷", "RealVisXL", "50s", "quick photos", "RealVisXL V5 Lightning (SDXL)", "Photorealistic images, light censorship, 6 steps, always 768x768: ~{t}"),
    "img-realvisxl-v5-lightning-tae": _img("img-realvisxl-v5-lightning-tae", "📷", "RealVisXL TAE", "40s", "fast decode", "RealVisXL V5 Lightning (SDXL) · fast decode (TAE)", "Like RealVisXL with fast decoding, always 768x768: ~{t}"),
    "img-minimax-h3-image": _img("img-minimax-h3-image", "🧩", "MiniMax-H3-Image", "2m40", "up to 16 references", "MiniMax-H3-Image", "Images and edits with up to 16 references, 20B distilled to 6 steps. MiniMax H3-Image license (excludes the EU); ~{t} at 768 px"),
    "img-z-image-turbo": _img("img-z-image-turbo", "📷", "Z-Image", "4m50", "best photos", "Z-Image Turbo", "Photorealistic images: ~{t} at 768 px"),
    "img-z-image-turbo-tae": _img("img-z-image-turbo-tae", "📷", "Z-Image TAE", "4m35", "fast decode", "Z-Image Turbo · fast decode (TAE)", "Like Z-Image Turbo with fast decoding: ~{t} at 768 px"),
    "img-qwen-image-2.1-turbo": _img("img-qwen-image-2.1-turbo", "🏆", "Qwen-Image 2.1", "5m40", "top quality, text", "Qwen-Image 2.1 Turbo", "Images, the best open model (lettering, transparent background): ~{t} at 768 px (non-commercial)"),
    "img-qwen-image-2.1-turbo-tae": _img("img-qwen-image-2.1-turbo-tae", "🏆", "Qwen-Image 2.1 TAE", "5m15", "fast decode", "Qwen-Image 2.1 Turbo · fast decode (TAE)", "Like Qwen-Image 2.1 with fast decoding: ~{t} at 768 px (non-commercial)"),
    "img-flux2-klein-9b": _img("img-flux2-klein-9b", "🎨", "FLUX.2 klein 9B", "5m15", "high quality", "FLUX.2 klein 9B", "Images, quality on par with Z-Image: ~{t} at 768 px (non-commercial license)"),
    "img-flux2-klein-9b-tae": _img("img-flux2-klein-9b-tae", "🎨", "FLUX.2 klein 9B TAE", "5m", "fast decode", "FLUX.2 klein 9B · fast decode (TAE)", "Like klein 9B with fast decoding: ~{t} at 768 px"),
    "img-anima-turbo": _img("img-anima-turbo", "🌸", "Anima Turbo", "3m05", "anime, older", "Anima Turbo 1.1", "Anime-style illustrations, 10 steps; CircleStone non-commercial license; ~{t} at 768 px"),
    "img-iris-3b-turbo": _img("img-iris-3b-turbo", "🔬", "Iris-3B Turbo", "4m20", "always 1024 px", "Iris-3B Turbo", "Images always at 1024x1024 (3B, no VAE), 4 steps; Apache 2.0; ~{t}"),
    "img-ernie-image-turbo": _img("img-ernie-image-turbo", "📰", "ERNIE-Image Turbo", "9m30", "long text, posters", "ERNIE-Image Turbo", "Images with long text, posters and comics (Baidu, 8B), 8 steps; Apache 2.0; ~{t} at 768 px"),
    "img-lustify-endgame": _img("img-lustify-endgame", "🔞", "LUSTIFY", "1m05", "explicit photos, quick", "LUSTIFY ENDGAME DMD2 (SDXL)", "Uncensored photorealistic images, 8 steps, always 768x768: ~{t}"),
    "img-lustify-endgame-tae": _img("img-lustify-endgame-tae", "🔞", "LUSTIFY TAE", "50s", "fast decode", "LUSTIFY ENDGAME DMD2 (SDXL) · fast decode (TAE)", "Like LUSTIFY with fast decoding, always 768x768: ~{t}"),
    "img-z-image-turbo-nsfw": _img("img-z-image-turbo-nsfw", "🔞", "Z-Image NSFW", "5m", "explicit, follows the prompt", "Z-Image Turbo NSFW v2", "Uncensored images (community version by lesliemore): ~{t} at 768 px"),
    "img-z-image-turbo-nsfw-tae": _img("img-z-image-turbo-nsfw-tae", "🔞", "Z-Image NSFW TAE", "4m45", "fast decode", "Z-Image Turbo NSFW v2 · fast decode (TAE)", "Like Z-Image NSFW with fast decoding: ~{t} at 768 px"),
    # solo modifiche: non va nell'elenco della connessione immagini di Open WebUI
    "img-mage-flow-edit": _img("img-mage-flow-edit", "🪄", "Mage-Flow Edit", "1m10", "edits", "Mage-Flow Edit Turbo", "Instruction-based edits of an image, 4 steps (MIT license); the edit companion of Mage-Flow Turbo; ~{t} at 512 px"),
}
SOLO_MODIFICHE = {"img-mage-flow-edit"}

# ---- altre voci di immagini ----
IMMAGINI.update({
    "img-anima-turbo-12b": _img("img-anima-turbo-12b", "🌸", "Anima 1.2b", "25s", "anime, flat, base of the styles", "Anima Turbo 1.2b", "Anime-style illustrations, flatter than 1.2 and closer to the base model, works better with style LoRAs; 8 steps; non-commercial; ~{t} at 768 px"),
    "img-wai-illustrious": _img("img-wai-illustrious", "🌸", "WAI v17", "20s", "anime, popular", "WAI-Illustrious v17 + DMD2 (SDXL)", "The most used anime SDXL checkpoint, with the DMD2 LoRA at 8 steps, always 768x768; may produce NSFW; ~{t}"),
    "img-one-obsession-anima": _img("img-one-obsession-anima", "🌸", "One obsession Anima", "25s", "anime fine-tune", "One obsession Anima v5", "Community Anima fine-tune, already turbo; non-commercial; ~{t} at 768 px"),
    "img-moss-image": _img("img-moss-image", "🔤", "MOSS-Image", "25s", "text, layouts, styles", "MOSS-Image SFT + 4-step LoRA", "Images with correct lettering, layouts and many styles (photo, watercolor, anime, 3D), OpenMOSS 5B with the 4-step LoRA; Apache 2.0; ~{t} at 768 px"),
    "img-ming-image": _img("img-ming-image", "🪧", "Ming-Image Design", "1m15", "posters, graphic design", "Ming-Image 0.2 Design", "A top open model for graphic design: posters, ads, infographics, UI, lettering, transparency; 12 steps; MIT; ~{t} at 768 px"),
    "img-ideogram-4.6": _img("img-ideogram-4.6", "🔤", "Ideogram 4.6", "45s", "typography, logos, newest", "Ideogram 4.6 dev + TurboTime", "Typography, logos and posters (Ideogram 4.6 dev, with the TurboTime LoRA, 4 steps); Ideogram non-commercial license; ~{t} at 768 px"),
    "img-minimax-h3-2passi": _img("img-minimax-h3-2passi", "🧩", "MiniMax-H3 2-step", "15s", "references, quick", "MiniMax-H3-Image · 2-step pDMD", "Like MiniMax-H3-Image in 2 steps with the pDMD LoRA (experimental); MiniMax H3-Image license (excludes the EU); ~{t} at 768 px"),
    "img-qwen-image-2.1-texfix": _img("img-qwen-image-2.1-texfix", "🏆", "Qwen-Image 2.1 texture-fix", "1m", "cleaner textures", "Qwen-Image 2.1 Turbo · texture-fix VAE", "Like Qwen-Image 2.1 with the community VAE that removes the grid artifacts (non-commercial); ~{t} at 768 px"),
    "img-zenith": _img("img-zenith", "📷", "Zenith", "55s", "people, portraits", "Zenith (Z-Image Turbo fine-tune)", "Photorealistic people and portraits, the most liked Z-Image Turbo fine-tune; Apache 2.0; ~{t} at 768 px"),
    "img-realarchvis": _img("img-realarchvis", "🏛", "RealArchvis XL", "20s", "architecture, interiors", "RealArchvis XL v3 Lightning (SDXL)", "Architecture and interiors (archviz), always 768x768; outputs not for sale; ~{t}"),
})

# ---- stili: LoRA applicate a una voce che c'è già, come alias in più della stessa voce di llama-swap ----
# (voce base, icona, nome corto = chiave per le valvole lora_modelli/prompt_modelli, tempo stimato, uso,
#  LoRA "file:forza+file:forza", parole in testa al prompt, descrizione). Le LoRA stanno in /srv/modelli/immagini/lora.
# Il nome corto deve comparire solo nel suo alias (le valvole cercano "parte del nome" nell'alias). I nomi
# sono quelli del genere, in italiano come li scrive l'utente («Fumetto francese», «Acquerello»), senza « · » né
# parentesi; i nomi inglesi stanno fra i sinonimi (SINONIMI_STILI, sotto).
STILI = [
    ("img-anima-turbo-12b", "🖌", "Pittura a olio", "30s", "impressionismo", "anima_painterly_v2.safetensors:1.0", "painterly, brushstroke, impasto, oil painting \\(medium\\)", "Pittura a olio, impressionismo e chiaroscuro su Anima 1.2b (LoRA Painterly Styles)"),
    ("img-anima-turbo-12b", "🖌", "Dipinto fantasy epico", "30s", "pittura fantasy", "anima-greg-rutkowski-style.safetensors:1.0", "@greg rutkowski", "Pittura digitale fantasy alla Greg Rutkowski su Anima 1.2b (LoRA ufficiale)"),
    ("img-anima-turbo-12b", "🗯", "Manga in bianco e nero", "30s", "retini, Urasawa", "anima_urasawa_manga.safetensors:1.0", "monochrome, greyscale, manga", "Manga in bianco e nero con retini, alla Naoki Urasawa, su Anima 1.2b"),
    ("img-flux2-klein-4b", "🖌", "Acquerello", "22s", "dipinto leggero", "klein4b_ars_watercolor.safetensors:1.3", "ArsMJStyle, Watercolor", "Acquerello naturale su FLUX.2 klein 4B (LoRA Ars Watercolor)"),
    ("img-flux2-klein-4b", "📷", "Ritratto in studio", "22s", "pelle realistica", "klein4b_realistic_skin_face.safetensors:1.3+klein4b_anatomy_fixer.safetensors:0.6", "professional photography, studio portrait", "Ritratti in studio con pelle realistica, rapidi, su FLUX.2 klein 4B"),
    ("img-flux2-klein-9b", "🐉", "Illustrazione fantasy", "40s", "fantasy, concept art", "klein9b_painterly_fantasy.safetensors:0.9", "in the style of ckpf", "Illustrazione fantasy pittorica e concept art su FLUX.2 klein 9B (non commerciale)"),
    ("img-flux2-klein-9b", "🗯", "Fumetto belga alla Tintin", "40s", "linea chiara", "klein9b_tintin_comic.safetensors:1.0", "comic style", "Fumetto franco-belga a linea chiara (alla Tintin) su FLUX.2 klein 9B (non commerciale)"),
    ("img-flux2-klein-9b", "🗯", "Fumetto francese", "40s", "alla Giubbe Blu", "klein9b_tuniques_bleues.safetensors:1.0", "comic style", "Fumetto franco-belga alla Giubbe Blu (Tuniques Bleues) su FLUX.2 klein 9B (non commerciale)"),
    ("img-z-image-turbo", "📷", "Foto realistica", "55s", "foto di tutti i giorni", "lenovo_ultrareal_zit.safetensors:1.0", "", "Realismo da fotocamera di tutti i giorni su Z-Image Turbo (LoRA Lenovo UltraReal)"),
    ("img-z-image-turbo", "🎞", "Film Technicolor", "55s", "film d'epoca a colori", "technically_color_zit.safetensors:1.0", "t3chnic4lly", "Aspetto da vecchio film Technicolor su Z-Image Turbo"),
    ("img-z-image-turbo", "🏞", "Foto su pellicola 35mm", "55s", "paesaggi, natura", "zit_35mm_photo.safetensors:1.0", "35mm Photo, film grain", "Foto su pellicola 35 mm di paesaggi, natura, oggetti ed edifici su Z-Image Turbo"),
    ("img-z-image-turbo", "🎬", "Scena da film", "55s", "fotogramma", "zit_cinematic_shot.safetensors:1.0", "cinematic still image", "Fotogrammi cinematografici su Z-Image Turbo (LoRA Cinematic Shot)"),
    ("img-z-image-turbo", "🗯", "Fumetto americano vintage", "55s", "anni 50-60", "zit_retro_vintage_comics.safetensors:1.0", "", "Fumetto americano d'epoca su Z-Image Turbo"),
    ("img-z-image-turbo", "🗯", "Fumetto alla Manara", "55s", "Milo Manara", "zit_milo_manara.safetensors:0.55", "Milonara style", "Lo stile a fumetti di Milo Manara su Z-Image Turbo"),
    ("img-z-image-turbo", "🖌", "Fumetto alla Pratt", "55s", "Corto Maltese", "zit_hugo_pratt.safetensors:1.0", "z_pratt_watercolor", "Lo stile ad acquerello dei fumetti di Hugo Pratt su Z-Image Turbo"),
    ("img-z-image-turbo", "🧸", "Animazione 3D", "55s", "stile Pixar", "zit_definitive_disney.safetensors:1.0", "DisneyIZT, This image is a Disney-Pixar 3D animation style", "Aspetto da film d'animazione 3D (Disney/Pixar) su Z-Image Turbo"),
    ("img-wai-illustrious", "🧸", "Cartone animato classico", "22s", "Disney 2D", "dmd2_sdxl_4step_lora_fp16.safetensors:1.0+il_disney_animation.safetensors:0.8", "DISNEY_ANIMATION", "Animazione Disney 2D classica su WAI v17 (SDXL)"),
    ("img-wai-illustrious", "👾", "Pixel art", "22s", "videogioco retrò", "dmd2_sdxl_4step_lora_fp16.safetensors:1.0+il_pixel_art.safetensors:1.0", "pixel", "Pixel art su WAI v17 (SDXL)"),
]

# Sinonimi degli stili: altri nomi con cui il modello di chat può chiedere lo stile nel parametro style
# (nome inglese, varianti italiane,
# riferimenti). Finiscono nel 5° campo della valvola stili; lo strumento (Images 0.8.3) li confronta senza maiuscole,
# accenti e punteggiatura. Un sinonimo non deve stare in due stili. Se è generico o può essere il soggetto dell'immagine
# («fumetto», «Raffaello») va anche in _GENERICI di owui/originali/openwebui-tool-immagini_sdcpp.py.
SINONIMI_STILI = {
    "Pittura a olio": "Oil painting, olio, dipinto a olio, quadro a olio, impressionismo, chiaroscuro, dipinto classico, Raffaello, rinascimento, rinascimentale, pittura classica",
    "Dipinto fantasy epico": "Epic fantasy painting, Greg Rutkowski, Rutkowski, pittura fantasy, fantasy epico",
    "Manga in bianco e nero": "Black and white manga, manga, manga bianco e nero, b/n manga, retinato, Urasawa",
    "Acquerello": "Watercolor painting, watercolor, watercolour, acquarello, acquerelli, dipinto ad acquerello",
    "Ritratto in studio": "Studio portrait photo, portrait, ritratto fotografico, foto ritratto, ritratto professionale",
    "Illustrazione fantasy": "Fantasy illustration, concept art, illustrazione fantastica",
    "Fumetto belga alla Tintin": "Ligne claire comic, ligne claire, linea chiara, Tintin, Herge, fumetto belga",
    "Fumetto francese": "Franco-Belgian comic, fumetto franco-belga, franco-belga, francobelga, bande dessinee, BD, French comic, fumetto francese classico, Giubbe Blu, Tuniques Bleues, European comic, fumetto europeo",
    "Foto realistica": "Everyday realistic photo, realistic photo, foto vera, foto amatoriale, foto del telefono",
    "Film Technicolor": "Technicolor film look, Technicolor, film anni 50, film d'epoca a colori",
    "Foto su pellicola 35mm": "35mm film photo, 35mm, pellicola, foto analogica, grana della pellicola, film grain",
    "Scena da film": "Cinematic movie still, cinematic, cinematografico, fotogramma, still da film",
    "Fumetto americano vintage": "Vintage American comic, American comic, fumetto americano, fumetto, comic, comics, comic book, supereroi, fumetto anni 60, pop art",
    "Fumetto alla Manara": "Manara-style Italian comic, Manara, Milo Manara, fumetto italiano",
    "Fumetto alla Pratt": "Pratt-style watercolor comic, Pratt, Hugo Pratt, Corto Maltese, fumetto ad acquerello",
    "Animazione 3D": "3D animated movie, Pixar, Disney 3D, cartone 3D, film d'animazione 3D, animazione computerizzata",
    "Cartone animato classico": "Classic 2D cartoon, cartone Disney, Disney classico, cartoon, cartone animato 2D, cartoni animati",
    "Pixel art": "pixel, 8 bit, 16 bit, videogioco retro, grafica retro",
}

# Famiglia di ogni voce base degli stili: parti del nome
# dei modelli su cui le LoRA di quella voce funzionano. Se il modello scelto nella chat è della famiglia, lo strumento
# applica lo stile su quel modello; altrimenti passa alla voce dello stile e lo dice nella riga di stato.
FAMIGLIE_STILI = {
    "img-anima-turbo-12b": "Anima 1.2b, One obsession Anima",
    "img-flux2-klein-4b": "FLUX.2 klein 4B",
    "img-flux2-klein-9b": "FLUX.2 klein 9B",
    "img-z-image-turbo": "Z-Image, Zenith",
    "img-wai-illustrious": "WAI v17",
}

# LoRA fisse delle voci nuove (chiave = parte dell'alias della voce).
LORA_VOCI = {
    "img-moss-image": "moss_sft_4step_rank_64_lora.safetensors:1.0",
    "img-ideogram-4.6": "ideogram_4_turbotime_v1.safetensors:1.0",
    "img-minimax-h3-2passi": "minimax_h3_pdmd_2nfe_comfyui.safetensors:1.0",
    "img-wai-illustrious": "dmd2_sdxl_4step_lora_fp16.safetensors:1.0",
}
DIMENSIONI_FISSE = "LUSTIFY=768x768, RealVisXL=768x768, Iris=1024x1024, WAI v17=768x768, Cartone animato classico=768x768, Pixel art=768x768, RealArchvis=768x768"


# ---- menu delle immagini di Open WebUI ----
# Gruppi per uso («cosa vuoi fare»), doppioni ammessi (ogni modello e ogni stile compare almeno una volta), il
# consigliato del gruppo segnato «!» va per primo con ✅, gli altri dal più rapido al più lento; niente voci TAE nel
# menu (restano in config per le chat salvate). Nomi del menu: «icona Nome ✅ - uso · tempo», stili «🖌 Stile ✅ · tempo»:
# il tempo in fondo lo mostra in grigio owui/loader.js. Il menu raggruppa i modelli per connessione: immagini_conn.py fa
# una connessione per gruppo verso lo stesso llama-swap.
# Gli alias di prima («icona nome · uso · tempo») restano tutti in llama-swap, così le chat salvate funzionano ancora.
PREDEFINITA = "img-qwen-image-2.1-turbo"     # le modifiche restano a klein 4B
GRUPPI = [
    ("immagini-generali", "⭐ Recommended", ["img-qwen-image-2.1-turbo!", "img-qwen-image-2.1-texfix", "img-flux2-klein-4b",
        "img-mage-flow-turbo", "img-z-image-turbo", "img-flux2-klein-9b", "img-iris-3b-turbo"]),
    ("immagini-foto", "📷 Photos", ["img-z-image-turbo!", "img-zenith", "img-realvisxl-v5-lightning",
        "img-realarchvis", "Ritratto in studio", "Foto realistica", "Foto su pellicola 35mm",
        "Scena da film", "Film Technicolor", "img-iris-3b-turbo"]),
    ("immagini-arte", "🎨 Art & painting", ["Dipinto fantasy epico!", "Acquerello", "Pittura a olio", "Illustrazione fantasy",
        "Fumetto alla Pratt", "img-flux2-klein-9b", "img-moss-image"]),
    ("immagini-anime", "🌸 Anime & manga", ["img-anima-turbo-12b!", "img-one-obsession-anima",
        "img-anima-turbo", "img-wai-illustrious",
        "Manga in bianco e nero"]),
    ("immagini-fumetti", "🗯 Comics", ["Fumetto americano vintage!", "Manga in bianco e nero", "Fumetto belga alla Tintin",
        "Fumetto francese", "Fumetto alla Manara", "Fumetto alla Pratt", "img-ernie-image-turbo"]),
    ("immagini-cartoni", "🧸 Cartoons & 3D", ["Animazione 3D!", "Cartone animato classico"]),
    ("immagini-scritte", "🔤 Text, posters, logos", ["img-moss-image!", "img-mage-flow-turbo", "img-ideogram-4.6",
        "img-ming-image", "img-ernie-image-turbo", "img-qwen-image-2.1-turbo"]),
    ("immagini-pixel", "🕹 Pixel art & icons", ["Pixel art!"]),
    ("immagini-modifiche", "✏️ Edits & references", ["img-flux2-klein-4b!", "img-minimax-h3-2passi", "img-minimax-h3-image",
        "img-qwen-image-2.1-turbo"]),
    ("immagini-esplicite", "🔞 Explicit", ["img-z-image-turbo-nsfw!", "img-lustify-endgame"]),
]
# Scelta automatica per tipo: quando nel menu non è scelto niente e il
# messaggio non nomina un modello, il parametro kind del modello di chat sceglie il consigliato ✅ del gruppo.
# Senza kind resta il predefinito dell'amministratore (PREDEFINITA).
# Tipi per i generi che la chat descrive senza nominare uno stile
# (fumetto francese → Franco-Belgian comic, manga, architettura, adesivo con sfondo trasparente).
TIPI = {"photo": "img-z-image-turbo", "anime": "img-anima-turbo-12b", "comics": "Fumetto americano vintage",
        "francobelgian": "Fumetto francese", "bd": "Fumetto francese", "bandedessinee": "Fumetto francese",
        "europeancomics": "Fumetto francese", "frenchcomics": "Fumetto francese",
        "manga": "Manga in bianco e nero", "architecture": "img-realarchvis", "interior": "img-realarchvis",
        "text": "img-moss-image", "sticker": "img-ming-image", "transparent": "img-ming-image",
        "pixel": "Pixel art", "cartoon": "Animazione 3D", "explicit": "img-z-image-turbo-nsfw"}
NEL_MENU_NO = {"img-mage-flow-edit"}         # voci che restano fuori dal menu oltre alle TAE (solo modifiche)


def _parti(alias):
    """(icona, nome corto, uso, tempo) da un alias «icona nome · uso · tempo»."""
    pezzi = alias.split(" · ")
    icona, _, corto = pezzi[0].partition(" ")
    return icona, corto, " · ".join(pezzi[1:-1]), pezzi[-1]


def alias_stile(base, icona, corto, tempo, uso):
    t = v(f"{base}·{corto}", tempo)
    return f"{icona} {corto}" + (f" · {uso}" if uso else "") + f" · {t}"


def _stile(corto):
    return next(x for x in STILI if x[2] == corto)


def menu_alias(chiave, consigliato=False):
    """Nome nel menu D2 di una voce di immagini o di uno stile (nome corto)."""
    segno = " ✅" if consigliato else ""
    if chiave in IMMAGINI:
        icona, corto, uso, t = _parti(IMMAGINI[chiave][2])
        return f"{icona} {corto}{segno}" + (f" - {uso}" if uso else "") + f" · {t}"
    b, _, corto, tempo, *_ = _stile(chiave)
    return f"🖌 {corto}{segno} · {v(f'{b}·{corto}', tempo)}"


def _consigliati():
    return {x[:-1] for _, _, voci in GRUPPI for x in voci if x.endswith("!")}


def alias_voce(voce):
    """Tutti gli alias di una voce di immagini: quello di prima, quelli degli stili e i nomi del menu D2 (con ✅ se serve)."""
    cons = _consigliati()
    stili = [x for x in STILI if x[0] == voce]
    alias = [IMMAGINI[voce][2]] + [alias_stile(b, i, c, t, u) for b, i, c, t, u, *_ in stili]
    if voce not in NEL_MENU_NO and not voce.endswith("-tae"):
        alias.append(menu_alias(voce))
        if voce in cons:
            alias.append(menu_alias(voce, True))
    for x in stili:
        alias.append(menu_alias(x[2]))
        if x[2] in cons:
            alias.append(menu_alias(x[2], True))
    return alias


def _secondi(alias):
    m = re.search(r"(?:(\d+)m(\d*))|(\d+)s$", alias.rsplit(" · ", 1)[-1])
    if not m:
        return 1e9
    return int(m.group(3)) if m.group(3) else int(m.group(1)) * 60 + int(m.group(2) or 0)


def gruppi_immagini(voce_presente, lora_presenti=None):
    """[(id, nome, [nomi del menu, ...]), ...] per immagini_conn.py: solo voci in config e stili con i file LoRA;
    il consigliato per primo, gli altri dal più rapido al più lento."""
    def presente(x):
        if x in IMMAGINI:
            return voce_presente(x)
        b, *_, file, _, _ = _stile(x)
        return voce_presente(b) and (lora_presenti is None or all(f.split(":")[0] in lora_presenti for f in file.split("+")))

    uscita, visti = [], set()
    for gid, nome, voci in GRUPPI:
        primo, altri = [], []
        for x in voci:
            cons = x.endswith("!")
            x = x.rstrip("!")
            assert x in IMMAGINI or any(s[2] == x for s in STILI), f"voce o stile sconosciuto in GRUPPI: {x}"
            visti.add(x)
            if presente(x):
                (primo if cons else altri).append(menu_alias(x, cons))
        alias = primo + sorted(altri, key=_secondi)
        if alias:
            uscita.append((gid, nome, alias))
    dimenticati = [k for k in IMMAGINI if k not in visti and k not in NEL_MENU_NO and not k.endswith("-tae")] + \
                  [x[2] for x in STILI if x[2] not in visti]
    assert not dimenticati, f"voci di immagini senza gruppo in voci_en.GRUPPI: {dimenticati}"
    return uscita


def valvole_immagini(presenti=None):
    """Valvole lora_modelli, prompt_modelli e dimensioni_fisse dello strumento Images per gli stili e le voci nuove.
    presenti: insieme dei file LoRA che ci sono (None = tutti); gli stili senza file vengono saltati."""
    lora, prompt = [], []
    for b, i, c, t, u, file, parole, _ in STILI:
        if presenti is not None and any(f.split(":")[0] not in presenti for f in file.split("+")):
            continue
        lora.append(f"{c}={file}")
        if parole:
            prompt.append(f"{c}={parole}")
    for voce, file in LORA_VOCI.items():
        lora.append(f"{IMMAGINI[voce][2].split(' · ')[0].split(' ', 1)[1]}={file}")
    stili = [f"{c}={menu_alias(c)}|{file}|{parole}|{FAMIGLIE_STILI.get(b, '')}|{SINONIMI_STILI.get(c, '')}"
             for b, i, c, t, u, file, parole, _ in _stili_presenti(presenti)]
    tipi = []
    for tipo, x in TIPI.items():
        if x in IMMAGINI or any(f.split(":")[0] in (presenti if presenti is not None else {f.split(":")[0]}) for f in _stile(x)[5].split("+")):
            tipi.append(f"{tipo}={menu_alias(x, x in _consigliati())}")
    return {"lora_modelli": ", ".join(lora), "prompt_modelli": "; ".join(prompt), "dimensioni_fisse": DIMENSIONI_FISSE,
            "stili": "; ".join(stili), "tipi": "; ".join(tipi)}


def _stili_presenti(presenti=None):
    return [x for x in STILI if presenti is None or all(f.split(":")[0] in presenti for f in x[5].split("+"))]


def opzioni_stile(presenti=None):
    """Voci del menu «🖌 Stile» dello strumento Images (UserValves): «Nome · uso», nell'ordine di STILI
    (per voce base). Le mette owui/icone.py nel file dello strumento."""
    return [f"{c} · {u}" for b, i, c, t, u, *_ in _stili_presenti(presenti)]

# ---- Music: LoRA del menu «🎸 Stile» ----
# Adapter di ace-server in modelli/musica/adapters, uno per cartella PEFT (adapter_model.safetensors + adapter_config.json:
# senza il config ace-server prende alpha = rango e la LoRA suona a metà forza). Nome dell'adapter = nome della cartella.
# (nome nel menu, uso, {famiglia: (cartella, scala)}, parole chiave da mettere in testa allo stile). Famiglie: 2b, xl,
# 2b-sft, xl-sft, 2b-base, xl-base (vedi _FAMIGLIA nello strumento). I cursori sono file singoli (alpha = rango, come
# vuole il loro formato ComfyUI).
# 12 generi di ryanontheinside (DiT turbo 2B e XL, parola chiave dal loro metadata.json; Ambient 2B a 0,7 come
# consigliato) e i cursori di concetto di Xanthius per XL base (file singoli, scala con segno: + la prima parola del
# nome del file, − la seconda; il menu ha una voce per verso). Il nome nel menu non deve contenere « · ».
STILI_MUSICA = [
    ("Pop", "genere", {"2b": ("pop-2b", 1), "xl": ("pop-xl", 1)}, "roti-p0pp4"),
    ("Rock", "genere", {"2b": ("rock-2b", 1), "xl": ("rock-xl", 1)}, "roti-r0kkk"),
    ("Jazz", "genere", {"2b": ("jazz-2b", 1), "xl": ("jazz-xl", 1)}, "roti-j4zzz"),
    ("Hip Hop", "genere", {"2b": ("hip_hop-2b", 1), "xl": ("hip_hop-xl", 1)}, "roti-h1php0p"),
    ("EDM", "genere", {"2b": ("edm-2b", 1), "xl": ("edm-xl", 1)}, "roti-3dmm"),
    ("Lo-Fi", "genere", {"2b": ("lo_fi-2b", 1), "xl": ("lo_fi-xl", 1)}, "roti-l0f1y"),
    ("Metal", "genere", {"2b": ("metal-2b", 1), "xl": ("metal-xl", 1)}, "roti-m3t4al"),
    ("Folk", "genere", {"2b": ("folk-2b", 1), "xl": ("folk-xl", 1)}, "roti-f0lkk"),
    ("Funk", "genere", {"2b": ("funk-2b", 1), "xl": ("funk-xl", 1)}, "roti-funkk"),
    ("Synthwave", "genere", {"2b": ("synthwave-2b", 1), "xl": ("synthwave-xl", 1)}, "roti-s1nthwv"),
    ("Ambient", "genere", {"2b": ("ambient-2b", 0.7), "xl": ("ambient-xl", 1)}, "roti-4mbnt"),
    ("R&B", "genere", {"2b": ("r_b-2b", 1), "xl": ("r_b-xl", 1)}, "roti-rrnbb"),
    ("Più aggressivo", "cursore, XL base", {"xl-base": ("ace-step_1-5_xl_aggressive-gentle_slider.safetensors", 1)}, ""),
    ("Più delicato", "cursore, XL base", {"xl-base": ("ace-step_1-5_xl_aggressive-gentle_slider.safetensors", -1)}, ""),
    ("Più energico", "cursore, XL base", {"xl-base": ("ace-step_1-5_xl_energetic-calm_slider.safetensors", 1)}, ""),
    ("Più calmo", "cursore, XL base", {"xl-base": ("ace-step_1-5_xl_energetic-calm_slider.safetensors", -1)}, ""),
    ("Voce maschile", "cursore, XL base", {"xl-base": ("ace-step_1-5_xl_male-female_slider.safetensors", 1)}, ""),
    ("Voce femminile", "cursore, XL base", {"xl-base": ("ace-step_1-5_xl_male-female_slider.safetensors", -1)}, ""),
    ("Coro", "cursore, XL base", {"xl-base": ("ace-step_1-5_xl_choir-solo_slider.safetensors", 1)}, ""),
    ("Voce solista", "cursore, XL base", {"xl-base": ("ace-step_1-5_xl_choir-solo_slider.safetensors", -1)}, ""),
    ("Voce morbida", "cursore, XL base", {"xl-base": ("ace-step_1-5_xl_soft-projected_slider.safetensors", 1)}, ""),
    ("Voce proiettata", "cursore, XL base", {"xl-base": ("ace-step_1-5_xl_soft-projected_slider.safetensors", -1)}, ""),
    ("Parlato", "cursore, XL base", {"xl-base": ("ace-step_1-5_xl_talking-singing_slider.safetensors", 1)}, ""),
    ("Cantato", "cursore, XL base", {"xl-base": ("ace-step_1-5_xl_talking-singing_slider.safetensors", -1)}, ""),
    ("Suono digitale", "cursore, XL base", {"xl-base": ("ace-step_1-5_xl_digital-acoustic_slider.safetensors", 1)}, ""),
    ("Suono acustico", "cursore, XL base", {"xl-base": ("ace-step_1-5_xl_digital-acoustic_slider.safetensors", -1)}, ""),
    ("Suono da studio", "cursore, XL base", {"xl-base": ("ace-step_1-5_xl_studio-lofi_slider.safetensors", 1)}, ""),
    ("Suono lo-fi", "cursore, XL base", {"xl-base": ("ace-step_1-5_xl_studio-lofi_slider.safetensors", -1)}, ""),
    ("Stereo largo", "cursore, XL base", {"xl-base": ("ace-step_1-5_xl_wide-narrow_slider.safetensors", 1)}, ""),
    ("Stereo stretto", "cursore, XL base", {"xl-base": ("ace-step_1-5_xl_wide-narrow_slider.safetensors", -1)}, ""),
    ("Più allegro", "cursore, XL base", {"xl-base": ("ace-step_1-5_xl_happiness_slider.safetensors", 1)}, ""),
    ("Più ballabile", "cursore, XL base", {"xl-base": ("ace-step_1-5_xl_danceability_slider.safetensors", 1)}, ""),
    ("Più veloce", "cursore, XL base", {"xl-base": ("ace-step_1-5_xl_tempo_slider.safetensors", 1)}, ""),
    ("Più batteria", "cursore, XL base", {"xl-base": ("ace-step_1-5_xl_drum_slider.safetensors", 1)}, ""),
    ("Più bassi", "cursore, XL base", {"xl-base": ("ace-step_1-5_xl_bass_slider.safetensors", 1)}, ""),
    ("Voce profonda", "cursore, XL base", {"xl-base": ("ace-step_1-5_xl_deepvoice_slider.safetensors", 1)}, ""),
    ("Voce più matura", "cursore, XL base", {"xl-base": ("ace-step_1-5_xl_age_slider.safetensors", 1)}, ""),
    ("Voce vicina", "cursore, XL base", {"xl-base": ("ace-step_1-5_xl_closeness_slider.safetensors", 1)}, ""),
    ("Più riverbero", "cursore, XL base", {"xl-base": ("ace-step_1-5_xl_reverb_slider.safetensors", 1)}, ""),
    ("Vecchia radio", "cursore, XL base", {"xl-base": ("ace-step_1-5_xl_oldradio_slider.safetensors", 1)}, ""),
]


def _stili_musica_presenti(presenti=None):
    uscita = []
    for nome, uso, versioni, parole in STILI_MUSICA:
        tenute = {f: x for f, x in versioni.items() if presenti is None or x[0] in presenti}
        if tenute:
            uscita.append((nome, uso, tenute, parole))
    return uscita


def valvola_stili_musica(presenti=None):
    """Valvola stili_musica dello strumento Music: 'Nome=famiglia:adapter:scala+…|parole; …' (solo adapter presenti)."""
    return "; ".join(f"{nome}=" + "+".join(f"{f}:{a}:{s:g}" for f, (a, s) in versioni.items()) + f"|{parole}"
                     for nome, uso, versioni, parole in _stili_musica_presenti(presenti))


def opzioni_stile_musica(presenti=None):
    """Voci del menu «🎸 Stile» (UserValves di Music), «Nome · uso»: le mette owui/icone.py nel file dello strumento."""
    return [f"{nome} · {uso}" for nome, uso, _, _ in _stili_musica_presenti(presenti)]


ALTRE = {
    "lfm2.5-8b-a1b-compiti": ("💧 LFM2.5 8B-A1B · tasks", "Writes chat titles, tags, follow-ups and search queries for Open WebUI, without thinking (not a chat model)", None),
    "embeddinggemma-2": ("🧮 EmbeddingGemma 2", "Embeddings for Open WebUI's Knowledge and document search (llama.cpp, not a chat model)", None),
    "img-upscale": ("🔍 Upscale x4 (MoSR/ESRGAN)", "Enlarges an image without redrawing it; called by upscale_image of the Retouch tool", None),
    "img-sfondo": ("✂️ Remove background (BiRefNet lite)", "Cuts out the subject and makes the background transparent; called by remove_background of the Retouch tool", None),
    "svg-unlimited": ("📐 Unlimited-SVG", "Turns an image (logo, icon, diagram, chart) into SVG code (Baidu, MIT); called by image_to_svg of the Retouch tool", None),
    "img-seedvr2": ("🔬 Fine upscale x2 (SeedVR2 3B)", "Upscales x2 redrawing fine detail (skin, hair, textures), several minutes; called by upscale_image (quality fine) of the Retouch tool", None),
    "audio-sa3-music": ("🎹 Stable Audio 3 small · music", "Instrumental tracks and loops without vocals, up to 120 s (Sounds tool)", None),
    "audio-sa3-sfx": ("💥 Stable Audio 3 small · effects", "Sound effects and ambiences, up to 120 s (Sounds tool)", None),
    "audio-sa3-medium": ("🎹 Stable Audio 3 medium · music", "Instrumental music (1.5B, better than small, slower), up to 120 s (Sounds tool)", None),
    "audio-magenta-rt2": ("🎷 Magenta RealTime 2 · music", "Instrumental music 48 kHz stereo from a style description (Google DeepMind, CC-BY 4.0) (Sounds tool)", None),
    "audio-moss-sfx": ("💥 MOSS-SoundEffect v2 · effects", "Sound effects 48 kHz mono, up to 30 s, English prompts (OpenMOSS, Apache 2.0) (Sounds tool)", None),
    "audio-midasheng": ("🎬 MiDashengLM-Gen · audio scenes", "Audio scenes that mix speech, music, effects and ambience, 16 kHz mono (Xiaomi, Apache 2.0) (Sounds tool)", None),
}
