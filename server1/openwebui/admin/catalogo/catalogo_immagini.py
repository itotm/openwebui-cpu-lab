"""Catalogue of the image menu: names, styles, groups, synonyms and examples, in one place. From it come the image aliases
of llama-swap (alias_voce), the valves of Images, Retouch and Lettering (strumenti_immagini.py), the image connections of
Open WebUI (connessioni.py), loader.js (genera_loader.py) and the thumbnails (miniature.py).
- IMMAGINI: entry -> (name, English description, base name with icon, use and time). Entries that are not in config.yaml
  (a copy of the llama-swap configuration beside this file) are skipped, styles without their LoRA files too.
- STILI: (base entry, icon, name, estimated time, use, LoRA, prompt words, description); more styles come from
  stili_epoche.py, stili_aggiunti.py, stili_flux3.py and stili_raccolta.py, artists' names and the styles kept on their
  LoRA from stili_scelte.py. SINONIMI_STILI: other names a style can be asked by. FAMIGLIE_STILI: models each style applies to.
- SIMBOLI: one symbol per base model. Menu names: "🌈 FLUX.3 klein - use · time" for a model, "Van Gogh · 🧱🧬 · time" for a
  style (symbol of its model, then 🧬 = LoRA or 💬 = prompt only). Symbols are single characters, because names travel in
  URLs.
- GRUPPI: the 17 groups of the menu ("!" = recommended, ✅): recommended entry first, then models from fastest to
  slowest, then styles in alphabetical order. TIPI, GENERI, SCELTE_GENERI: model for each kind of picture and entries
  offered for a generic word ("manga", "fumetto"). ESEMPI: Italian example sentence and English prompt of each thumbnail.
Times come from tempi.json; a value that is not there is an estimate marked with "?"."""
import json
import os
import re

_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "tempi.json")
_T = json.load(open(_FILE, encoding="utf-8")) if os.path.exists(_FILE) else {}


def v(voce, stima):
    """Velocità (token/s) o tempo (es. 1m50) della voce: misurato qui, altrimenti una stima con '?'."""
    return str(_T[voce]) if voce in _T else f"{stima}?"


def _img(voce, icona, corto, tempo_stima, uso, nome, descr):
    t = v(voce, tempo_stima)
    alias = f"{icona} {corto}" + (f" · {uso}" if uso else "") + f" · {t}"
    return (nome, descr.format(t=t), alias)


IMMAGINI = {
    "img-flux2-klein-4b": _img("img-flux2-klein-4b", "✏", "FLUX.2 klein 4B", "1m50", "everyday, edits", "FLUX.2 klein 4B", "Images, fast and good for edits too: ~{t} at 768 px"),
    "img-mage-flow-turbo": _img("img-mage-flow-turbo", "🔤", "Mage-Flow", "55s", "lettering, follows the prompt", "Mage-Flow Turbo", "Images with good prompt adherence and lettering: ~{t} at 768 px"),
    "img-realvisxl-v5-lightning": _img("img-realvisxl-v5-lightning", "📷", "RealVisXL", "50s", "quick photos", "RealVisXL V5 Lightning (SDXL)", "Photorealistic images, light censorship, 6 steps, always 768x768: ~{t}"),
    "img-minimax-h3-image": _img("img-minimax-h3-image", "🧷", "MiniMax-H3-Image", "2m40", "up to 16 references", "MiniMax-H3-Image", "Images and edits with up to 16 references, 20B distilled to 6 steps. MiniMax H3-Image license (excludes the EU); ~{t} at 768 px"),
    "img-z-image-turbo": _img("img-z-image-turbo", "📷", "Z-Image", "4m50", "best photos", "Z-Image Turbo", "Photorealistic images: ~{t} at 768 px"),
    "img-qwen-image-2.1-turbo": _img("img-qwen-image-2.1-turbo", "🏆", "Qwen-Image 2.1", "5m40", "top quality, text", "Qwen-Image 2.1 Turbo", "Images, the best open model (lettering, transparent background): ~{t} at 768 px (non-commercial)"),
    "img-flux2-klein-9b": _img("img-flux2-klein-9b", "🎨", "FLUX.2 klein 9B", "5m15", "high quality", "FLUX.2 klein 9B", "Images, quality on par with Z-Image: ~{t} at 768 px (non-commercial license)"),
    "img-anima-turbo": _img("img-anima-turbo", "🌸", "Anima Turbo", "20s", "anime, the best", "Anima Turbo 1.2", "Anime-style illustrations, the best of the anime models, 8 steps; CircleStone non-commercial license; ~{t} at 768 px"),
    "img-iris-3b-turbo": _img("img-iris-3b-turbo", "⭐", "Iris-3B Turbo", "4m20", "always 1024 px", "Iris-3B Turbo", "Images always at 1024x1024 (3B, no VAE), 4 steps; Apache 2.0; ~{t}"),
    "img-ernie-image-turbo": _img("img-ernie-image-turbo", "📰", "ERNIE-Image Turbo", "9m30", "long text, posters", "ERNIE-Image Turbo", "Images with long text, posters and comics (Baidu, 8B), 8 steps; Apache 2.0; ~{t} at 768 px"),
    "img-lustify-endgame": _img("img-lustify-endgame", "🔓", "LUSTIFY", "1m05", "explicit photos, quick", "LUSTIFY ENDGAME DMD2 (SDXL)", "Uncensored photorealistic images, 8 steps, always 768x768: ~{t}"),
    "img-z-image-turbo-nsfw": _img("img-z-image-turbo-nsfw", "🔓", "Z-Image NSFW", "5m", "explicit, follows the prompt", "Z-Image Turbo NSFW v2", "Uncensored images (community version by lesliemore): ~{t} at 768 px"),
    # solo modifiche: non va nell'elenco della connessione immagini di Open WebUI
    "img-mage-flow-edit": _img("img-mage-flow-edit", "🪄", "Mage-Flow Edit", "1m10", "edits", "Mage-Flow Edit Turbo", "Instruction-based edits of an image, 4 steps (MIT license); the edit companion of Mage-Flow Turbo; ~{t} at 512 px"),
}
SOLO_MODIFICHE = {"img-mage-flow-edit"}

IMMAGINI.update({
    "img-anima-turbo-12b": _img("img-anima-turbo-12b", "🌸", "Anima 1.2b", "25s", "anime, flat, base of the styles", "Anima Turbo 1.2b", "Anime-style illustrations, flatter than 1.2 and closer to the base model, works better with style LoRAs; 8 steps; non-commercial; ~{t} at 768 px"),
    "img-wai-illustrious": _img("img-wai-illustrious", "🌸", "WAI v17", "20s", "anime, popular", "WAI-Illustrious v17 + DMD2 (SDXL)", "The most used anime SDXL checkpoint, with the DMD2 LoRA at 8 steps, always 768x768; may produce NSFW; ~{t}"),
    "img-raehoshi": _img("img-raehoshi", "🌸", "Raehoshi XL", "30s", "anime, Illustrious, softer colors", "Raehoshi illust XL 1.2 + DMD2 (SDXL)", "Illustrious XL 1.1 fine-tune with less oversaturation and noise, booru-style tags, with the DMD2 LoRA at 8 steps, always 768x768; may produce NSFW; SDXL license; ~{t}"),
    "img-one-obsession-anima": _img("img-one-obsession-anima", "🌸", "One obsession Anima", "25s", "anime fine-tune", "One obsession Anima v5", "Community Anima fine-tune, already turbo; non-commercial; ~{t} at 768 px"),
    "img-moss-image": _img("img-moss-image", "🔤", "MOSS-Image", "25s", "text, layouts, styles", "MOSS-Image SFT + 4-step LoRA", "Images with correct lettering, layouts and many styles (photo, watercolor, anime, 3D), OpenMOSS 5B with the 4-step LoRA; Apache 2.0; ~{t} at 768 px"),
    "img-ming-image": _img("img-ming-image", "🪧", "Ming-Image Design", "1m15", "posters, graphic design", "Ming-Image 0.2 Design", "A top open model for graphic design: posters, ads, infographics, UI, lettering, transparency; 12 steps; MIT; ~{t} at 768 px"),
    "img-ideogram-4.6": _img("img-ideogram-4.6", "🔤", "Ideogram 4.6", "45s", "typography, logos", "Ideogram 4.6 dev + TurboTime", "Typography, logos and posters (Ideogram 4.6 dev, with the TurboTime LoRA, 4 steps); Ideogram non-commercial license; ~{t} at 768 px"),
    "img-minimax-h3-2passi": _img("img-minimax-h3-2passi", "🧩", "MiniMax-H3 2-step", "15s", "references, quick", "MiniMax-H3-Image · 2-step pDMD", "Like MiniMax-H3-Image in 2 steps with the pDMD LoRA (experimental); MiniMax H3-Image license (excludes the EU); ~{t} at 768 px"),
    "img-qwen-image-2.1-texfix": _img("img-qwen-image-2.1-texfix", "🏆", "Qwen-Image 2.1 texture-fix", "1m", "cleaner textures", "Qwen-Image 2.1 Turbo · texture-fix VAE", "Like Qwen-Image 2.1 with the community VAE that removes the grid artifacts (non-commercial); ~{t} at 768 px"),
    "img-zenith": _img("img-zenith", "📷", "Zenith", "55s", "people, portraits", "Zenith (Z-Image Turbo fine-tune)", "Photorealistic people and portraits, the most liked Z-Image Turbo fine-tune; Apache 2.0; ~{t} at 768 px"),
    "img-flux3-klein": _img("img-flux3-klein", "🎨", "FLUX.3 klein", "1m30", "FLUX, text, edits", "FLUX.3 Image Klein", "Black Forest Labs' open model (5.6B distilled; 8 steps here): prompt adherence, lettering, edits with references, boxes in the prompt; FLUX Kommunity License (non-commercial); ~{t} at 768 px"),
    # Krea 2 at 2 steps with its LoRA is the fast generator (good at watercolours, weak at night scenes); Fibo 2.0 is the default for edits
    "img-krea2": _img("img-krea2", "🏁", "Krea 2", "2m", "fast, illustrations", "Krea 2 Turbo", "Fast generator, 2 steps with its LoRA, best on illustrations: ~{t} at 768 px"),
    "img-fibo2": _img("img-fibo2", "🎀", "Fibo 2.0", "3m50", "rich, polished images, edits", "Fibo 2.0 Edit Turbo", "Polished images from a text and the default for edits, 4 steps: ~{t} at 768 px, edits ~8m"),
    "img-sdxl-base": _img("img-sdxl-base", "🧱", "SDXL 1.0 base", "30s", "classic, painting styles", "SDXL 1.0 base + DMD2", "Stability's SDXL 1.0 base with the DMD2 LoRA at 8 steps, fixed area of about 0.6 MP; base of most painting styles; OpenRAIL++; ~{t}"),
    "img-dreamshaper-xl": _img("img-dreamshaper-xl", "🧱", "DreamShaper XL", "30s", "artistic, quick", "DreamShaper XL Lightning (SDXL)", "Artistic all-round SDXL by Lykon (Lightning, SFW version), 5 steps at CFG 2, fixed area of about 0.6 MP; OpenRAIL++; ~{t}"),
    "img-sd15": _img("img-sd15", "🧱", "SD 1.5", "35s", "old classic, 2 passes", "Stable Diffusion 1.5 + LCM", "Stable Diffusion 1.5 with the LCM LoRA at 6 steps at 512 px, then always a second pass 1.5× larger: older quality, base of the SD 1.5 styles; ~{t}"),
    "img-one-obsession": _img("img-one-obsession", "🌸", "One Obsession XL", "1m10", "anime, retro", "One Obsession v2.2 + DMD2 (SDXL)", "Anime illustrations with a retro touch on SDXL, with the DMD2 LoRA at 8 steps, always 768x768; base of the 1990s anime style; ~{t}"),
    "img-nova-comic": _img("img-nova-comic", "🗯", "Nova Comic XL", "1m35", "western comics", "Nova Comic XL v2 + DMD2 (SDXL)", "Western comic-book colour illustrations on SDXL, with the DMD2 LoRA at 8 steps, always 768x768; ~{t}"),
    "img-beyond-reality": _img("img-beyond-reality", "📷", "BEYOND REALITY", "5m30", "very real photos", "BEYOND REALITY 3.0 (Z-Image Turbo)", "Photorealistic images, a Z-Image Turbo fine-tune (10 steps): more natural skin and light than Z-Image; ~{t} at 768 px"),
    "img-juggernaut": _img("img-juggernaut", "🦏", "Juggernaut", "2m55", "photos, cinema", "Juggernaut Moss Turbo", "Photos and film stills, MOSS retrained on over 20,000 photos and stills, 6 steps: ~{t} at 768 px"),
    "img-realarchvis": _img("img-realarchvis", "🏛", "RealArchvis XL", "20s", "architecture, interiors", "RealArchvis XL v3 Lightning (SDXL)", "Architecture and interiors (archviz), always 768x768; outputs not for sale; ~{t}"),
})

# ---- stili: LoRA applicate a una voce che c'è già, come alias in più della stessa voce di llama-swap ----
# (voce base, icona, nome corto = chiave per le valvole lora_modelli/prompt_modelli, tempo stimato, uso,
#  LoRA "file:forza+file:forza", parole in testa al prompt, descrizione). Le LoRA stanno in /srv/modelli/immagini/lora.
# Il nome corto deve comparire solo nel suo alias (le valvole cercano "parte del nome" nell'alias). I nomi
STILI = [
    ("img-anima-turbo-12b", "🖌", "Pittura a olio", "30s", "pennellate dense", "anima_painterly_v2.safetensors:1.0", "painterly, brushstroke, impasto, oil painting \\(medium\\)", "Pittura a olio, impressionismo e chiaroscuro su Anima 1.2b (LoRA Painterly Styles)"),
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

import stili_epoche as _ep   # noqa: E402
STILI += [t[:8] for t in _ep.STILI]
import stili_aggiunti as _n   # noqa: E402
import stili_scelte as _o   # noqa: E402
for _k in _o.ALLA_LORA:
    del _n.SPOSTATI[_k]
STILI += [t[:8] for t in _n.STILI]
STILI = [(_n.SPOSTATI[x[2]][0], x[1], x[2], _n.SPOSTATI[x[2]][1], x[4], *_n.SPOSTATI[x[2]][2:]) if x[2] in _n.SPOSTATI else x
         for x in STILI]
import stili_flux3 as _f3   # noqa: E402
STILI = [("img-flux3-klein", x[1], x[2], "35s", _f3.SPOSTATI[x[2]][0], "", x[6], _f3.SPOSTATI[x[2]][1])
         if x[2] in _f3.SPOSTATI else x for x in STILI]
STILI += [t[:8] for t in _f3.STILI]
STILI += [t[:8] for t in _o.STILI]
import stili_raccolta as _q   # noqa: E402
STILI = [x for x in STILI if x[2] not in _q.TOLTI] + [t[:8] for t in _q.STILI]
STILI = [(*x[:6], _f3.DESCRITTI[x[2]], x[7]) if x[0] == "img-flux3-klein" and not x[5] and x[2] in _f3.DESCRITTI else x
         for x in STILI]


def _file_lora(elenco):
    """I nomi dei file di un elenco di LoRA «file:forza+file:forza» (vuoto = stile col solo prompt)."""
    return [f.split(":")[0] for f in elenco.split("+") if f.strip()]

# Sinonimi degli stili: altri nomi con cui il modello di chat può chiedere lo stile nel parametro style
# (nome inglese, varianti italiane,
# riferimenti). Finiscono nel 5° campo della valvola stili; lo strumento li confronta senza maiuscole,
# accenti e punteggiatura. Un sinonimo non deve stare in due stili. Se è generico o può essere il soggetto dell'immagine
# («fumetto», «Raffaello») va anche in _GENERICI o in _SOGGETTI di owui/originali/openwebui-tool-immagini_sdcpp.py.
SINONIMI_STILI = {
    "Pittura a olio": "Oil painting, olio, dipinto a olio, quadro a olio",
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
    "Fumetto americano vintage": "Vintage American comic, American comic, fumetto americano, fumetto, comic, comics, comic book, supereroi, fumetto anni 60",
    "Fumetto alla Manara": "Manara-style Italian comic, Manara, Milo Manara, fumetto italiano",
    "Fumetto alla Pratt": "Pratt-style watercolor comic, Pratt, Hugo Pratt, Corto Maltese, fumetto ad acquerello",
    "Animazione 3D": "3D animated movie, Pixar, Disney 3D, cartone 3D, film d'animazione 3D, animazione computerizzata",
    "Cartone animato classico": "Classic 2D cartoon, cartone Disney, Disney classico, cartoon, cartone animato 2D, cartoni animati",
    "Pixel art": "pixel, 8 bit, 16 bit, videogioco retro, grafica retro",
}
SINONIMI_STILI.update({t[2]: ", ".join(t[8]) for t in _ep.STILI})
SINONIMI_STILI.update({t[2]: ", ".join(t[8]) for t in _n.STILI})
SINONIMI_STILI.update({t[2]: ", ".join(t[8]) for t in _f3.STILI})
SINONIMI_STILI.update({t[2]: ", ".join(t[8]) for t in _o.STILI})
for _k, _a in _q.TOLTI.items():
    _s = SINONIMI_STILI.pop(_k, "")
    if _a:
        SINONIMI_STILI[_a] = ", ".join(x for x in (SINONIMI_STILI[_a], _k, _s) if x)
SINONIMI_STILI.update({t[2]: ", ".join(t[8]) for t in _q.STILI})
_nomi_stili = {x[2].lower(): x[2] for x in STILI}
_visti = {}
for _k in list(SINONIMI_STILI):
    _tieni = []
    for _x in SINONIMI_STILI[_k].split(","):
        _x = _x.strip(); _l = _x.lower()
        if not _x or (_l in _nomi_stili and _nomi_stili[_l] != _k) or _visti.get(_l, _k) != _k:
            continue
        _visti[_l] = _k; _tieni.append(_x)
    SINONIMI_STILI[_k] = ", ".join(_tieni)

# Famiglia di ogni voce base degli stili: parti del nome
# dei modelli su cui le LoRA di quella voce funzionano. Se il modello scelto nella chat è della famiglia, lo strumento
# applica lo stile su quel modello; altrimenti passa alla voce dello stile e lo dice nella riga di stato.
FAMIGLIE_STILI = {
    "img-anima-turbo-12b": "Anima 1.2b, One obsession Anima",
    "img-flux2-klein-4b": "FLUX.2 klein 4B",
    "img-flux2-klein-9b": "FLUX.2 klein 9B",
    "img-z-image-turbo": "Z-Image, Zenith, BEYOND REALITY",
    "img-wai-illustrious": "WAI v17, Raehoshi XL, One Obsession XL, Nova Comic XL",
    "img-one-obsession": "One Obsession XL, WAI v17, Raehoshi XL",
    "img-sdxl-base": "SDXL 1.0 base",
    "img-dreamshaper-xl": "DreamShaper XL",
    "img-realvisxl-v5-lightning": "RealVisXL",
    "img-sd15": "SD 1.5",
    "img-flux3-klein": "FLUX.3 klein",
    "img-moss-image": "MOSS-Image",
}

# LoRA fisse delle voci nuove (chiave = parte dell'alias della voce).
LORA_VOCI = {
    "img-krea2": "krea2_turbo_2passi_comfyui.safetensors:1.0",
    "img-moss-image": "moss_sft_4step_v2.safetensors:1.0",
    "img-ideogram-4.6": "ideogram_4_turbotime_v1.safetensors:1.0",
    "img-minimax-h3-2passi": "minimax_h3_pdmd_2nfe_comfyui.safetensors:1.0",
    "img-wai-illustrious": "dmd2_sdxl_4step_lora_fp16.safetensors:1.0",
    "img-raehoshi": "dmd2_sdxl_4step_lora_fp16.safetensors:1.0",
    "img-one-obsession": "dmd2_sdxl_4step_lora_fp16.safetensors:1.0",
    "img-nova-comic": "dmd2_sdxl_4step_lora_fp16.safetensors:1.0",
    "img-sdxl-base": "dmd2_sdxl_4step_lora_fp16.safetensors:1.0",
    "img-sd15": "lcm_lora_sd15.safetensors:1.0",
}
# Parole fisse in testa al prompt delle voci nuove (chiave come LORA_VOCI): i tag di qualità consigliati dalla scheda.
PROMPT_VOCI = {
    "img-raehoshi": "masterpiece, best quality, absurdres",
}
DIMENSIONI_FISSE = "LUSTIFY=768x768, RealVisXL=768x768, Iris=1024x1024, WAI v17=768x768, Raehoshi XL=768x768, One Obsession XL=768x768, Nova Comic XL=768x768, RealArchvis=768x768"
DIMENSIONI_FISSE += ", SDXL 1.0 base=768x768, DreamShaper XL=768x768, SD 1.5=512x512, " + ", ".join(
    f"{t[2]}={'512x512' if t[0] == 'img-sd15' else '768x768'}" for t in STILI if f"{t[2]}=" not in DIMENSIONI_FISSE
    and t[0] in ("img-sdxl-base", "img-dreamshaper-xl", "img-realvisxl-v5-lightning", "img-wai-illustrious", "img-sd15",
                 "img-one-obsession", "img-nova-comic", "img-raehoshi"))


# ---- menu delle immagini di Open WebUI ----
# Gruppi per uso («cosa vuoi fare»), doppioni ammessi (ogni modello e ogni stile compare almeno una volta), il
# consigliato del gruppo segnato «!» va per primo con ✅, gli altri dal più rapido al più lento.
# Nomi del menu: «icona Nome ✅ - uso · tempo», stili «Stile ✅ · <simbolo del modello><🧬 LoRA | 💬 solo istruzioni> · tempo»:
# il tempo in fondo lo mostra in grigio loader.js. Il menu raggruppa i modelli per connessione: connessioni.py fa
# una connessione per gruppo verso lo stesso llama-swap.
PREDEFINITA = "img-flux3-klein"


SIMBOLI = {
    "img-flux2-klein-4b": "🐇", "img-flux2-klein-9b": "🎨", "img-flux3-klein": "🌈", "img-mage-flow-turbo": "🔮",
    "img-realvisxl-v5-lightning": "📸", "img-z-image-turbo": "📷", "img-beyond-reality": "🌅",
    "img-minimax-h3-image": "🧷", "img-minimax-h3-2passi": "🧩", "img-qwen-image-2.1-turbo": "🏆",
    "img-anima-turbo": "🌸", "img-anima-turbo-12b": "🌷", "img-wai-illustrious": "🍡", "img-raehoshi": "🌠",
    "img-one-obsession": "📼", "img-iris-3b-turbo": "🪻", "img-ernie-image-turbo": "📰", "img-lustify-endgame": "🔞",
    "img-z-image-turbo-nsfw": "🔓", "img-moss-image": "🌿", "img-ming-image": "🪧", "img-ideogram-4.6": "🔤",
    "img-sdxl-base": "🧱", "img-dreamshaper-xl": "💭", "img-sd15": "🦕", "img-nova-comic": "💥", "img-realarchvis": "🏢", "img-juggernaut": "🦏", "img-krea2": "🏁", "img-fibo2": "🎀",
    "img-one-obsession-anima": "🍥", "img-qwen-image-2.1-texfix": "🥇", "img-zenith": "👤", "img-mage-flow-edit": "🪄",
}
SEGNO_LORA, SEGNO_PROMPT = "🧬", "💬"
assert len(set(SIMBOLI.values())) == len(SIMBOLI), "simbolo doppio"
assert not ({SEGNO_LORA, SEGNO_PROMPT} & set(SIMBOLI.values()))
# i 10 stili FLUX.3 grafici che stavano solo nella categoria «🎨 Stili FLUX.3»
SOLO_FLUX3_GRAFICA = ["Aerografo anni 80", "Carta da parati Arts and Crafts", "Copertina jazz anni 50", "Etichetta vintage",
                      "Fanzine punk", "Insegna dipinta a mano", "Locandina dipinta", "Logo piatto", "Poster di viaggio retrò",
                      "Poster svizzero"]


MATERIALI = ['Plastilina FLUX.3', 'Giocattolo di latta', 'Diorama in miniatura', 'Carta ritagliata a strati', 'Silhouette di carta',
 'Origami', 'Quilling', 'Feltro ad ago', 'Lavoro a maglia', 'Punto croce', 'Patchwork', 'Statua di marmo', 'Bronzo',
 'Porcellana bianca e blu', 'Maiolica', 'Terracotta robbiana', 'Tarsia lignea', 'Pietre dure', 'Vetro di Murano',
 'Legno intagliato', 'Insegna al neon', 'Scultura di ghiaccio', 'Smalto di Limoges', 'Carta ritagliata cinese', 'Kantha',
 'Rangoli', 'Mandala di sabbia', 'Ceramica di Iznik', 'Tappeto persiano', 'Bronzi del Benin', 'Maschera africana',
 'Intaglio maori', 'Tessitura navajo', 'Filo huichol', 'Carretto siciliano', 'Presepe napoletano', 'Cartapesta di carnevale',
 'Merletto', 'Vetrata Tiffany', 'Pop-up', 'Pupazzi di stoffa', 'Cammeo', 'Filigrana', 'Uovo imperiale', 'Giada scolpita',
 'Scrimshaw', 'Pirografia', 'Scultura di filo metallico', 'Filo teso', 'Patch ricamata', 'Cartone riciclato', 'Meccano',
 'Palloncini', 'Cibo scolpito', 'Pasta di zucchero', 'Topiaria', 'Castello di sabbia', 'Casa delle bambole',
 'Fiori pressati', 'Monili nordici', 'Carta marmorizzata']


def _di(gruppo, primo=None):
    """Gli stili delle epoche di un gruppo (owui/stili_epoche.py), il consigliato per primo con «!»."""
    nomi = [n for n, g in {**_ep.GRUPPI_STILI, **_n.GRUPPI_STILI, **_f3.GRUPPI_STILI, **_o.GRUPPI_STILI, **_q.GRUPPI_STILI}.items()
            if gruppo in g and n not in _q.TOLTI
            and not (gruppo == "immagini-insoliti" and n in MATERIALI)]
    return ([primo + "!"] if primo else []) + [n for n in nomi if n != primo]


GRUPPI = [
    ("immagini-generali", "⭐ Consigliati", ["img-flux3-klein!", "img-krea2", "img-fibo2", "img-flux2-klein-9b", "img-qwen-image-2.1-turbo", "img-qwen-image-2.1-texfix",
        "img-flux2-klein-4b", "img-mage-flow-turbo", "img-z-image-turbo", "img-iris-3b-turbo"]),
    ("immagini-base", "🧱 Modelli base", ["img-sd15", "img-mage-flow-turbo", "img-sdxl-base", "img-dreamshaper-xl",
        "img-flux2-klein-4b", "img-flux2-klein-9b", "img-flux3-klein!", "img-krea2", "img-fibo2", "img-iris-3b-turbo", "img-juggernaut", "img-moss-image",
        "img-ernie-image-turbo", "img-z-image-turbo", "img-qwen-image-2.1-turbo"]),
] + [
        # altri gruppi; i 10 stili grafici che erano solo lì passano a «🔤 Scritte, poster, loghi»
    ("immagini-foto", "📷 Foto", ["img-z-image-turbo!", "img-juggernaut", "img-beyond-reality", "img-zenith", "img-realvisxl-v5-lightning",
        "img-realarchvis", "Ritratto in studio", "Foto realistica", "Foto su pellicola 35mm",
        "Scena da film", "Film Technicolor", "img-iris-3b-turbo"] + _di("immagini-foto")),
    ("immagini-arte", "🎨 Arte e pittura", ["Dipinto fantasy epico!", "Acquerello", "Pittura a olio", "Illustrazione fantasy",
        "Fumetto alla Pratt"] + _di("immagini-arte")),
    ("immagini-antico", "🏺 Antichità e Medioevo", _di("immagini-antico")),
    ("immagini-rinascimento", "🖼 Dal Rinascimento al Romanticismo", _di("immagini-rinascimento")),
    ("immagini-moderno", "🌻 Arte moderna", _di("immagini-moderno") + ["Art Nouveau", "Manifesto sovietico"]),
    ("immagini-mondo", "🌏 Asia e arte del mondo", ["Inchiostro cinese", "Sumi-e", "Ukiyo-e"] + _di("immagini-mondo")),
    ("immagini-materiali", "🧵 Materiali e artigianato", ["Plastilina!"] + MATERIALI),
    ("immagini-insoliti", "🧪 Stili insoliti", ["Art Nouveau", "Manifesto sovietico", "Stampa risograph",
        "Ukiyo-e"] + _di("immagini-insoliti")),
    ("immagini-anime", "🌸 Anime e manga", ["img-anima-turbo!", "img-anima-turbo-12b", "img-wai-illustrious",
        "img-raehoshi", "img-one-obsession", "img-one-obsession-anima",
        "Manga in bianco e nero", "Manhwa"] + _di("immagini-anime")),
    ("immagini-fumetti", "🗯 Fumetti", ["Fumetto americano vintage!", "Manga in bianco e nero", "Manhwa", "Fumetto belga alla Tintin",
        "Fumetto francese", "Fumetto alla Manara", "Fumetto alla Pratt", "img-nova-comic", "img-ernie-image-turbo"] + _di("immagini-fumetti")),
    ("immagini-cartoni", "🧸 Cartoni e 3D", ["Animazione 3D!", "Cartone animato classico", "Plastilina", "Studio Ghibli"] + _di("immagini-cartoni")),
    ("immagini-scritte", "🔤 Scritte, poster, loghi", ["img-moss-image!", "img-mage-flow-turbo", "img-ideogram-4.6",
        "img-ming-image", "img-ernie-image-turbo", "img-flux3-klein", "img-qwen-image-2.1-turbo"] + list(dict.fromkeys(SOLO_FLUX3_GRAFICA + _di("immagini-scritte")))),
    ("immagini-pixel", "🕹 Pixel art e icone", ["Pixel art!"] + _di("immagini-pixel")),
    ("immagini-modifiche", "✏️ Modifiche e riferimenti", ["img-fibo2!", "img-flux2-klein-4b", "img-minimax-h3-2passi", "img-minimax-h3-image"]),
    ("immagini-esplicite", "🔓 Sbloccati", ["img-z-image-turbo-nsfw!", "img-lustify-endgame"]),
]
# Scelta automatica per tipo: quando nel menu non è scelto niente e il
# messaggio non nomina un modello, il parametro kind del modello di chat sceglie il consigliato ✅ del gruppo.
# Senza kind resta il predefinito dell'amministratore (PREDEFINITA).
# Tipi per i generi che la chat descrive senza nominare uno stile
# (fumetto francese → Franco-Belgian comic, manga, architettura, adesivo con sfondo trasparente).
TIPI = {"photo": "img-z-image-turbo", "anime": "img-anima-turbo", "comics": "Fumetto americano vintage",
        "francobelgian": "Fumetto francese", "bd": "Fumetto francese", "bandedessinee": "Fumetto francese",
        "europeancomics": "Fumetto francese", "frenchcomics": "Fumetto francese",
        "manga": "Manga in bianco e nero", "architecture": "img-realarchvis", "interior": "img-realarchvis",
        "text": "img-moss-image", "sticker": "img-ming-image", "transparent": "img-ming-image",
        "pixel": "Pixel art", "cartoon": "Animazione 3D", "explicit": "img-z-image-turbo-nsfw"}
NEL_MENU_NO = {"img-mage-flow-edit"}         # voci che restano fuori dal menu (solo modifiche)

# Le miniature le fa esempi/miniature.py (stesso seme per tutti), genera_loader.py le mette nel loader.
_ANIME = "1girl, short black hair, school uniform, cherry blossoms, wind, smiling, looking at viewer"
_POSTER = 'a vintage travel poster with the big title "VISIT GENOVA" and a lighthouse by the sea, flat colors'
ESEMPI = {
    "img-qwen-image-2.1-turbo": ("es.: scena ricca e dettagliata, anche con scritte leggibili",
        'a cozy Italian cafe at dusk with a hand-painted sign reading "CAFFE ROMA", people at outdoor tables, warm light'),
    "img-krea2": ("es.: un acquerello o un disegno in due minuti",
        'a cozy Italian cafe at dusk with a hand-painted sign reading "CAFFE ROMA", people at outdoor tables, warm light'),
    "img-fibo2": ("es.: immagine ricca e ben composta",
        'a cozy Italian cafe at dusk with a hand-painted sign reading "CAFFE ROMA", people at outdoor tables, warm light'),
    "img-qwen-image-2.1-texfix": ("es.: come Qwen-Image 2.1, con superfici più pulite",
        'a cozy Italian cafe at dusk with a hand-painted sign reading "CAFFE ROMA", people at outdoor tables, warm light'),
    "img-flux2-klein-4b": ("es.: immagine rapida di tutti i giorni; il modello delle modifiche",
        "a red bicycle leaning against a colorful wall in a Mediterranean village, sunny day"),
    "img-mage-flow-turbo": ("es.: segue bene la descrizione, anche con scritte brevi",
        'a blue robot watering plants on a balcony, a small wooden sign that says "GARDEN"'),
    "img-z-image-turbo": ("es.: foto realistica di persone e luoghi",
        "photo of a young woman laughing in a sunlit market in Naples, natural light, 35mm"),
    "img-flux2-klein-9b": ("es.: illustrazione o foto di alta qualità, molto dettagliata",
        "a fox in a snowy forest at dawn, highly detailed fur, soft light"),
    "img-iris-3b-turbo": ("es.: immagine generica, sempre 1024×1024",
        "a hot air balloon over Tuscan hills at sunrise"),
    "img-zenith": ("es.: ritratto realistico di una persona",
        "portrait of an elderly fisherman with a white beard, wool cap, harbor background"),
    "img-realvisxl-v5-lightning": ("es.: foto realistica veloce, quadrata",
        "photo of a golden retriever running on a beach, splashing water"),
    "img-juggernaut": ("es.: foto e fotogrammi da film",
        "cinematic film still of a woman in her thirties driving alone at night, her face lit by the green glow of the dashboard and passing orange streetlights, seen from the passenger seat"),
    "img-realarchvis": ("es.: architettura e interni, come un rendering",
        "modern minimalist living room with large windows over the sea, wooden floor, golden hour"),
    "img-moss-image": ("es.: grafica con scritte giuste, in molti stili", _POSTER),
    "img-anima-turbo-12b": ("es.: illustrazione anime a colori, tratto pulito", _ANIME),
    "img-one-obsession-anima": ("es.: anime a colori più rifinito e lucido", _ANIME),
    "img-anima-turbo": ("es.: illustrazione anime a colori, il miglior modello anime", _ANIME),
    "img-wai-illustrious": ("es.: anime nello stile più diffuso fra gli appassionati", _ANIME),
    "img-one-obsession": ("es.: anime con un tocco retrò", _ANIME),
    "img-nova-comic": ("es.: illustrazione da fumetto americano a colori",
        "a detective in a trench coat on a rainy city street at night, comic book illustration"),
    "img-beyond-reality": ("es.: foto ancora più vere, pelle e luce naturali",
        "portrait of an elderly fisherman mending nets on a wooden pier at golden hour"),
    "img-raehoshi": ("es.: anime Illustrious dai colori più morbidi, molti personaggi noti", _ANIME),
    "img-ernie-image-turbo": ("es.: testi lunghi, poster, tavole a fumetti con i balloon",
        "a four-panel comic strip about a cat who wants pizza, with speech bubbles"),
    "img-ideogram-4.6": ("es.: tipografia e loghi",
        'a minimalist logo for a bakery called "PANE & CO", wheat icon, flat vector, white background'),
    "img-ming-image": ("es.: poster, volantini, impaginazione grafica",
        'an event poster for a jazz night titled "JAZZ AL PORTO", date "21 GIUGNO", modern layout'),
    "img-minimax-h3-2passi": ("es.: immagine con immagini di riferimento, rapida",
        "a still life of lemons in a ceramic bowl on a wooden table, morning light"),
    "img-minimax-h3-image": ("es.: immagini e modifiche con fino a 16 riferimenti",
        "a still life of lemons in a ceramic bowl on a wooden table, morning light"),
    "img-z-image-turbo-nsfw": ("es.: immagini senza censura che seguono la descrizione",
        "photo of a smiling woman in her fifties wearing a blue raincoat and a wool scarf, holding an umbrella in a rainy Madrid street, natural light"),
    "img-lustify-endgame": ("es.: foto senza censura, rapide",
        "photo of a smiling woman in her fifties wearing a blue raincoat and a wool scarf, holding an umbrella in a rainy Madrid street, natural light"),
    "Pittura a olio": ("es.: quadro a olio con pennellate visibili", "a harbor with fishing boats at sunset"),
    "Dipinto fantasy epico": ("es.: pittura fantasy epica, alla Greg Rutkowski", "a knight facing a dragon on a mountain"),
    "Manga in bianco e nero": ("es.: tavola manga in bianco e nero con retini", "a detective in a trench coat on a rainy street at night"),
    "Acquerello": ("es.: acquerello leggero", "a Tuscan village among cypress trees"),
    "Ritratto in studio": ("es.: ritratto fotografico in studio", "portrait of a middle-aged man with a beard, grey background"),
    "Illustrazione fantasy": ("es.: concept art fantasy dipinta", "a floating castle above the clouds"),
    "Fumetto belga alla Tintin": ("es.: fumetto a linea chiara, come Tintin", "a young reporter and his dog in front of an old car in a European town"),
    "Fumetto francese": ("es.: fumetto franco-belga, alla Giubbe Blu", "two cavalry soldiers riding through a desert canyon"),
    "Foto realistica": ("es.: foto di tutti i giorni, come col telefono", "an elderly couple with a small dog sitting on a park bench, green trees behind, soft bright overcast daylight, everything in sharp focus"),
    "Film Technicolor": ("es.: fotogramma di un film a colori degli anni '50", "a woman in a red dress at a train station"),
    "Foto su pellicola 35mm": ("es.: paesaggio su pellicola, con la grana", "a mountain lake with pine trees"),
    "Scena da film": ("es.: fotogramma cinematografico", "a man in a coat walking in a neon-lit city at night"),
    "Fumetto americano vintage": ("es.: fumetto americano anni '50-'60", "a superhero flying over a city"),
    "Fumetto alla Manara": ("es.: fumetto alla Milo Manara", "a woman in a long dress in a Venetian alley"),
    "Fumetto alla Pratt": ("es.: acquerello alla Hugo Pratt (Corto Maltese)", "a sailor with a cap on the deck of a ship, tropical sea"),
    "Animazione 3D": ("es.: personaggi da film d'animazione 3D (Pixar)", "a little girl and a robot in a garden"),
    "Cartone animato classico": ("es.: cartone animato Disney 2D", "a fox and a rabbit in a forest"),
    "Pixel art": ("es.: grafica da videogioco retrò", "a knight in front of a castle"),
    "img-flux3-klein": ("es.: segue bene la descrizione, anche con scritte",
        'a cozy Italian cafe at dusk with a hand-painted sign reading "CAFFE ROMA", people at outdoor tables, warm light'),
    "img-sdxl-base": ("es.: SDXL classico, la base degli stili pittorici",
        "a cozy cafe terrace on a cobbled Italian street at dusk, a ginger cat asleep on a wooden chair, warm string lights"),
    "img-dreamshaper-xl": ("es.: SDXL artistico e veloce",
        "a cozy cafe terrace on a cobbled Italian street at dusk, a ginger cat asleep on a wooden chair, warm string lights"),
    "img-sd15": ("es.: il vecchio Stable Diffusion 1.5, con la seconda passata",
        "a cozy cafe terrace on a cobbled Italian street at dusk, a ginger cat asleep on a wooden chair, warm string lights"),
}
ESEMPI.update(_ep.ESEMPI)
ESEMPI.update(_n.ESEMPI)
ESEMPI.update(_f3.ESEMPI)
ESEMPI.update(_o.ESEMPI)
ESEMPI.update(_q.ESEMPI)
for _k in _q.TOLTI:
    ESEMPI.pop(_k, None)

GENERI = {
    "manga": "manga", "anime": "manga",
    "fumetto": "fumetto", "fumetti": "fumetto", "comic": "fumetto", "comics": "fumetto", "comic book": "fumetto",
    "supereroi": "fumetto",
    "cartone": "cartone", "cartoni": "cartone", "cartone animato": "cartone", "cartoni animati": "cartone",
    "cartoon": "cartone", "animazione": "cartone",
    "pittura": "pittura", "dipinto": "pittura", "quadro": "pittura", "olio": "pittura", "painting": "pittura",
    "foto": "foto", "fotografia": "foto", "photo": "foto", "fotorealistico": "foto", "realistico": "foto",
    "ritratto": "ritratto", "portrait": "ritratto",
}
SCELTE_GENERI = {
    "manga": ["img-anima-turbo-12b", "Manga in bianco e nero", "img-one-obsession-anima", "img-wai-illustrious",
              "img-raehoshi", "Manhwa", "Studio Ghibli"],
    "fumetto": ["Fumetto americano vintage", "Fumetto francese", "Fumetto belga alla Tintin", "Fumetto alla Pratt",
                "Fumetto alla Manara", "Fumetto alla Moebius", "Manhwa"],
    "cartone": ["Animazione 3D", "Cartone animato classico", "Plastilina", "Studio Ghibli"],
    "pittura": ["Pittura a olio", "Acquerello", "Dipinto fantasy epico", "Illustrazione fantasy", "Antichi maestri",
                "Impressionismo", "Olio classico"],
    "foto": ["img-z-image-turbo", "img-juggernaut", "Foto realistica", "Foto su pellicola 35mm", "Scena da film"],
    "ritratto": ["Ritratto in studio", "img-z-image-turbo", "Foto realistica"],
}
# Parole che fanno chiedere solo con «stile» davanti («stile foto»): da sole sono la richiesta più comune («fammi una foto
# di…») e una domanda ogni volta darebbe fastidio.
SOLO_CON_STILE = ["foto", "fotografia", "photo", "fotorealistico", "realistico", "ritratto", "portrait"]
GENERI_TIPI = {"anime": "manga", "manga": "manga", "comics": "fumetto", "francobelgian": "fumetto", "bd": "fumetto",
               "bandedessinee": "fumetto", "europeancomics": "fumetto", "frenchcomics": "fumetto", "cartoon": "cartone",
               "photo": "foto"}

_r = lambda x: _o.RINOMINATI.get(x.rstrip("!"), x.rstrip("!")) + ("!" if x.endswith("!") else "")   # noqa: E731
STILI = [(*x[:2], _r(x[2]), *x[3:]) for x in STILI]
GRUPPI = [(g, n, [_r(x) for x in voci]) for g, n, voci in GRUPPI]
RITOCCHI = {'Mosaico romano': [('+', 'immagini-materiali')],
 'Mosaico bizantino': [('+', 'immagini-materiali')],
 'Arazzo medievale': [('+', 'immagini-materiali')],
 'Ricamo di Bayeux': [('+', 'immagini-materiali')],
 'Vetrata gotica': [('+', 'immagini-materiali')],
 'Vetrata gotica FLUX.3': [('+', 'immagini-materiali')],
 'Vaso greco a figure nere': [('+', 'immagini-materiali')],
 'Vaso greco a figure rosse': [('+', 'immagini-materiali')],
 'Mattoni smaltati babilonesi': [('+', 'immagini-materiali')],
 'Bronzetto nuragico': [('+', 'immagini-materiali')],
 'Oro degli Sciti': [('+', 'immagini-materiali')],
 'Ceramica Maya': [('+', 'immagini-materiali')],
 'Intaglio vichingo': [('+', 'immagini-materiali')],
 'Rilievo assiro': [('+', 'immagini-materiali')],
 'Azulejos': [('+', 'immagini-materiali')],
 'Batik': [('+', 'immagini-materiali')],
 'Tessuto wax africano': [('+', 'immagini-materiali')],
 'Mola panamense': [('+', 'immagini-materiali')],
 'Lacca di Palech': [('+', 'immagini-materiali')],
 'Lacca vietnamita': [('+', 'immagini-materiali')],
 'Kalamkari': [('+', 'immagini-materiali')],
 'Ceramica Mimbres': [('+', 'immagini-materiali')],
 'Rosemaling': [('+', 'immagini-materiali')],
 'Arte popolare messicana': [('+', 'immagini-materiali')],
 'Mattoncini': [('+', 'immagini-materiali')],
 'Giocattolo in vinile': [('+', 'immagini-materiali')],
 'Pupazzi cechi': [('+', 'immagini-materiali')],
 'Giger': [('+', 'immagini-insoliti')],
 'Beksiński': [('+', 'immagini-insoliti')],
 'Retrofuturo Art Déco': [('+', 'immagini-insoliti')],
 'Spazi liminali': [('+', 'immagini-foto')],
 'Wuxia': [('+', 'immagini-foto')],
 'Acquaforte': [('+', 'immagini-arte')],
 'Anton Pieck': [('+', 'immagini-arte')],
 'Stampa risograph': [('+', 'immagini-arte')],
 'Fantascienza retrò': [('+', 'immagini-arte')],
 'Fiaba gotica': [('+', 'immagini-arte')],
 'Aerografo anni 80': [('+', 'immagini-arte')],
 'Pochoir di moda': [('+', 'immagini-moderno')],
 'Carta da parati Arts and Crafts': [('+', 'immagini-moderno')],
 'Manifesto Art Déco': [('+', 'immagini-scritte')],
 'Carta dei tarocchi': [('+', 'immagini-scritte')],
 'Graffiti': [('+', 'immagini-scritte')],
 'Ghibli cupo': [('+', 'immagini-cartoni')],
 'Chibi': [('+', 'immagini-cartoni')],
 'Icona 3D': [('+', 'immagini-cartoni')],
 'Pixel art in scena 3D': [('+', 'immagini-cartoni')],
 'Cel shading': [('+', 'immagini-pixel')],
 'Manifesto sovietico': [('+', 'immagini-scritte'), ('-', 'immagini-insoliti')],
 'Art Nouveau': [('+', 'immagini-scritte'), ('-', 'immagini-insoliti')],
 'Art Nouveau FLUX.3': [('+', 'immagini-scritte'), ('-', 'immagini-insoliti')],
 'Ukiyo-e': [('+', 'immagini-arte'), ('-', 'immagini-insoliti')],
 'Ukiyo-e FLUX.3': [('+', 'immagini-arte'), ('-', 'immagini-insoliti')],
 'Disegno tecnico': [('+', 'immagini-arte'), ('-', 'immagini-insoliti')],
 'Mappa antica': [('+', 'immagini-arte'), ('-', 'immagini-insoliti')],
 'Geometria islamica': [('+', 'immagini-materiali')],
 'Giocattolo di latta': [('+', 'immagini-cartoni')],
 'Libri cecoslovacchi per bambini': [('+', 'immagini-cartoni')],
 'Colonie spaziali NASA': [('+', 'immagini-insoliti')],
 'Animazione nella nebbia': [('+', 'immagini-insoliti')],
 'Anaglifo 3D': [('+', 'immagini-insoliti')],
 'Microscopio elettronico': [('+', 'immagini-insoliti')]}
for _x, _l in RITOCCHI.items():
    for _s, _g in _l:
        _v = next(v for g, _, v in GRUPPI if g == _g)
        assert (_x in _v) == (_s == "-"), (_x, _g)
        _v.append(_x) if _s == "+" else _v.remove(_x)
ESEMPI = {_r(k): x for k, x in ESEMPI.items()}
SCELTE_GENERI = {g: [_r(x) for x in voci] for g, voci in SCELTE_GENERI.items()}
TIPI = {t: _r(x) for t, x in TIPI.items()}
for _a, _b in _o.RINOMINATI.items():
    DIMENSIONI_FISSE = DIMENSIONI_FISSE.replace(f", {_a}=", f", {_b}=")
_nuovi = {x.lower() for x in _o.PRIMA}
SINONIMI_STILI = {_r(k): ", ".join(([k] if k in _o.RINOMINATI else []) + [x for x in s.split(", ") if x and x.lower() not in _nuovi and x != k])
                  for k, s in SINONIMI_STILI.items()}


def scelte_generi(voce_presente, lora_presenti=None):
    """Valvola «generi» dello strumento Images (JSON): {"parole": {parola: genere}, "tipi": {kind: genere},
    "generi": {genere: [{"alias": nome del menu, "nome": nome corto, "esempio": frase, "tempo": "30s"}, ...]}}."""
    presenti = {a for _, _, alias in gruppi_immagini(voce_presente, lora_presenti) for a in alias}
    cons = _consigliati()
    generi = {}
    for g, chiavi in SCELTE_GENERI.items():
        uscita = []
        for k in chiavi:
            alias = next((a for a in (menu_alias(k, k in cons), menu_alias(k)) if a in presenti), None)
            if alias:
                corto = alias.rsplit(" · ", 1)[0].split(" - ")[0].replace("✅", "").strip()
                uscita.append({"alias": alias, "nome": corto, "esempio": ESEMPI.get(k, ("", ""))[0],
                               "tempo": alias.rsplit(" · ", 1)[-1]})
        generi[g] = uscita
    return json.dumps({"parole": GENERI, "solo_con_stile": SOLO_CON_STILE, "tipi": GENERI_TIPI, "generi": generi},
                      ensure_ascii=False)


def _parti(alias):
    """(icona, nome corto, uso, tempo) da un alias «icona nome · uso · tempo»."""
    pezzi = alias.split(" · ")
    icona, _, corto = pezzi[0].partition(" ")
    return icona, corto, " · ".join(pezzi[1:-1]), pezzi[-1]


def _stile(corto):
    return next(x for x in STILI if x[2] == corto)


USO_IT = {
    "img-flux2-klein-4b": "veloce, modifiche", "img-krea2": "veloce, illustrazioni", "img-fibo2": "immagini curate, modifiche",
    "img-mage-flow-turbo": "scritte, rapido", "img-realvisxl-v5-lightning": "foto, rapido",
    "img-minimax-h3-image": "immagini di riferimento",
    "img-z-image-turbo": "le foto migliori",
    "img-qwen-image-2.1-turbo": "qualità massima",
    "img-flux2-klein-9b": "alta qualità",
    "img-anima-turbo": "anime, il migliore", "img-iris-3b-turbo": "per tutti i giorni", "img-ernie-image-turbo": "testi lunghi",
    "img-lustify-endgame": "foto senza censura, rapido",
    "img-z-image-turbo-nsfw": "foto senza censura",
    "img-mage-flow-edit": "modifiche", "img-anima-turbo-12b": "anime, colori piatti", "img-wai-illustrious": "anime, il più diffuso",
    "img-raehoshi": "anime, colori puliti", "img-one-obsession": "anime, retrò", "img-nova-comic": "fumetto occidentale",
    "img-beyond-reality": "foto ancora più vere", "img-juggernaut": "foto, cinema", "img-one-obsession-anima": "anime, ritocco della comunità",
    "img-moss-image": "scritte, poster, stili", "img-ming-image": "poster, sfondo trasparente", "img-ideogram-4.6": "poster, titoli",
    "img-minimax-h3-2passi": "riferimenti, rapido", "img-qwen-image-2.1-texfix": "trame più pulite",
    "img-zenith": "persone, ritratti", "img-flux3-klein": "stili artistici, scritte",
    "img-sdxl-base": "classico, stili pittorici", "img-dreamshaper-xl": "artistico, rapido",
    "img-sd15": "vecchio classico, 2 passate", "img-realarchvis": "architettura, interni",
}


def menu_alias(chiave, consigliato=False, italiano=True):
    """Nome nel menu di una voce di immagini («🌈 FLUX.3 klein - uso · tempo») o di uno stile («Nome · <simbolo del
    modello><🧬 LoRA | 💬 solo istruzioni> · tempo»); consigliato=True aggiunge ✅."""
    segno = " ✅" if consigliato else ""
    if chiave in IMMAGINI:
        icona, corto, uso, t = _parti(IMMAGINI[chiave][2])
        icona = SIMBOLI.get(chiave, icona)
        if italiano:
            uso = USO_IT.get(chiave, uso)
        return f"{icona} {corto}{segno}" + (f" - {uso}" if uso else "") + f" · {t}"
    b, _, corto, tempo, _, file, *_ = _stile(chiave)
    t = v(f'{b}·{corto}', tempo)
    return f"{corto}{segno} · {SIMBOLI.get(b, '🖌')}{SEGNO_LORA if file else SEGNO_PROMPT} · {t}"


def _consigliati():
    return {x[:-1] for _, _, voci in GRUPPI for x in voci if x.endswith("!")}


def alias_voce(voce):
    """Gli alias di una voce nella config di llama-swap: il suo nome del menu e quelli dei suoi stili (anche con ✅ se sono
    consigliati in un gruppo)."""
    cons = _consigliati()
    nomi = ([voce] if voce not in NEL_MENU_NO else []) + [x[2] for x in STILI if x[0] == voce]
    return [menu_alias(k, c) for k in nomi for c in ((False, True) if k in cons else (False,))]


def _secondi(alias):
    m = re.search(r"(?:(\d+)m(\d*))|(\d+)s$", alias.rsplit(" · ", 1)[-1])
    if not m:
        return 1e9
    return int(m.group(3)) if m.group(3) else int(m.group(1)) * 60 + int(m.group(2) or 0)


def _alfabetico(alias):
    """Chiave alfabetica di un nome del menu: il nome prima di « · », senza accenti né maiuscole («Shōjo» = «shojo»)."""
    import unicodedata
    nome = alias.split(" · ")[0]
    return "".join(c for c in unicodedata.normalize("NFKD", nome) if not unicodedata.combining(c)).casefold()


def _e_modello(alias):
    """Vero per i nomi del menu dei modelli («🌈 FLUX.3 klein - …»), falso per gli stili («Van Gogh · 🌈💬 · 1m30»)."""
    return any(alias == menu_alias(k) or alias == menu_alias(k, True) for k in IMMAGINI)


def gruppi_immagini(voce_presente, lora_presenti=None):
    """[(id, nome, [nomi del menu, ...]), ...] per connessioni.py: solo voci in config e stili con i file LoRA;
    il consigliato per primo, gli altri dal più rapido al più lento."""
    def presente(x):
        if x in IMMAGINI:
            return voce_presente(x)
        b, *_, file, _, _ = _stile(x)
        return voce_presente(b) and (lora_presenti is None or all(f in lora_presenti for f in _file_lora(file)))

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
        modelli = [a for a in altri if _e_modello(a)]
        stili = [a for a in altri if not _e_modello(a)]
        alias = primo + sorted(modelli, key=_secondi) + sorted(stili, key=_alfabetico)
        if alias:
            uscita.append((gid, nome, alias))
    dimenticati = [k for k in IMMAGINI if k not in visti and k not in NEL_MENU_NO] + \
                  [x[2] for x in STILI if x[2] not in visti]
    assert not dimenticati, f"voci di immagini senza gruppo in voci_en.GRUPPI: {dimenticati}"
    return uscita


def valvole_immagini(presenti=None):
    """Valvole lora_modelli, prompt_modelli e dimensioni_fisse dello strumento Images per gli stili e le voci nuove.
    presenti: insieme dei file LoRA che ci sono (None = tutti); gli stili senza file vengono saltati."""
    lora, prompt = [], []
    for b, i, c, t, u, file, parole, _ in STILI:
        if presenti is not None and any(f not in presenti for f in _file_lora(file)):
            continue
        lora.append(f"{c}={file}")   # anche vuota: lo stile col solo prompt non prende le LoRA di un altro
        if parole:
            prompt.append(f"{c}={parole}")
        prima = _o.PRIMA.get(c)
        if prima and c.lower() not in prima.lower():
            lora.append(f"{prima}={file}")
            if parole:
                prompt.append(f"{prima}={parole}")
    lora.sort(key=lambda x: -len(x.split("=", 1)[0]))
    prompt.sort(key=lambda x: -len(x.split("=", 1)[0]))
    for voce, file in LORA_VOCI.items():
        lora.append(f"{IMMAGINI[voce][2].split(' · ')[0].split(' ', 1)[1]}={file}")
    for voce, parole in PROMPT_VOCI.items():
        prompt.append(f"{IMMAGINI[voce][2].split(' · ')[0].split(' ', 1)[1]}={parole}")
    stili = [f"{c}={menu_alias(c)}|{file}|{parole}|{FAMIGLIE_STILI.get(b, '')}{', Fibo 2.0' if b == 'img-flux3-klein' and not file else ''}|{SINONIMI_STILI.get(c, '')}"
             for b, i, c, t, u, file, parole, _ in _stili_presenti(presenti)]
    tipi = []
    for tipo, x in TIPI.items():
        if x in IMMAGINI or presenti is None or all(f in presenti for f in _file_lora(_stile(x)[5])):
            tipi.append(f"{tipo}={menu_alias(x, x in _consigliati())}")
    return {"lora_modelli": ", ".join(lora), "prompt_modelli": "; ".join(prompt), "dimensioni_fisse": DIMENSIONI_FISSE,
            "stili": "; ".join(stili), "tipi": "; ".join(tipi), "generi": scelte_generi(_voce_in_config, presenti)}


def _voce_in_config(voce):
    """Vero se la voce di immagini è nella config di llama-swap (genera-config.py salta quelle senza file)."""
    try:
        conf = open(os.path.join(os.path.dirname(_FILE), "config.yaml"), encoding="utf-8").read()
    except OSError:
        return True
    return re.search(rf"^  {re.escape(voce)}:$", conf, re.M) is not None


def _stili_presenti(presenti=None):
    return [x for x in STILI if presenti is None or all(f in presenti for f in _file_lora(x[5]))]


def opzioni_stile(presenti=None):
    """Voci del menu «🖌 Stile» dello strumento Images (UserValves): «Nome · uso», nell'ordine di STILI
    (per voce base). Le mette owui/icone.py nel file dello strumento."""
    return [f"{c} · {u}" for b, i, c, t, u, *_ in _stili_presenti(presenti)]


