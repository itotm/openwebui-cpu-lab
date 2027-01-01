"""Catalogo delle immagini: nomi, alias e descrizioni (in inglese, con icona) delle voci di llama-swap, stili, gruppi del menu, esempi e
parole dei messaggi. È lo stesso su ogni macchina: le voci e gli stili che mancano (nessuna voce nella configurazione, nessun file
LoRA) non compaiono nei menu. I tempi vengono da tempi.json; quelli non misurati qui hanno un «?"»."""
import json
import os
import re
import sys

_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "@@TEMPI@@")
_T = json.load(open(_FILE, encoding="utf-8")) if os.path.exists(_FILE) else {}


def v(voce, altrove):
    """Velocità (token/s) o tempo (es. 1m50) della voce: misurato qui, altrimenti quello di un'altra macchina con '?'."""
    return str(_T[voce]) if voce in _T else f"{altrove}?"


def lora_qui(dove=os.path.join(os.path.dirname(os.path.abspath(__file__)), os.path.expanduser("@@LORA_CATALOGO@@"))):
    """I file LoRA di questa macchina: dalla loro cartella, o da un file con l'elenco."""
    try:
        return set(os.listdir(dove) if os.path.isdir(dove) else [r.strip() for r in open(dove, encoding="utf-8") if r.strip()])
    except FileNotFoundError:
        print(f"attenzione: manca {dove}, gli stili con una LoRA restano fuori dal menu", file=sys.stderr)
        return set()


sys.path[:0] = [os.path.dirname(os.path.abspath(__file__)), os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")]
from voci_chat import CHAT, LIVELLI, RAGIONAMENTO, SENZA_RAGIONAMENTO, TAG, VARIANTI  # noqa: E402,F401  voci di chat, elenco comune


def _img(voce, icona, corto, tempo_altrove, uso, nome, descr):
    t = v(voce, tempo_altrove)
    alias = f"{icona} {corto}" + (f" · {uso}" if uso else "") + f" · {t}"   # uso prima del tempo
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

# ---- altre immagini ----
# Le voci con file mancanti (per esempio quelli di Civitai non ancora scaricati) si saltano.
IMMAGINI.update({
    "img-anima-turbo-12b": _img("img-anima-turbo-12b", "🌸", "Anima 1.2b", "25s", "anime, flat, base of the styles", "Anima Turbo 1.2b", "Anime-style illustrations, flatter than 1.2 and closer to the base model, works better with style LoRAs; 8 steps; non-commercial; ~{t} at 768 px"),
    "img-wai-illustrious": _img("img-wai-illustrious", "🌸", "WAI v17", "20s", "anime, popular", "WAI-Illustrious v17 + DMD2 (SDXL)", "The most used anime SDXL checkpoint, with the DMD2 LoRA at 8 steps, always 768x768; may produce NSFW; ~{t}"),
    "img-raehoshi": _img("img-raehoshi", "🌸", "Raehoshi XL", "30s", "anime, Illustrious, softer colors", "Raehoshi illust XL 1.2 + DMD2 (SDXL)", "Illustrious XL 1.1 fine-tune with less oversaturation and noise, booru-style tags, with the DMD2 LoRA at 8 steps, always 768x768; may produce NSFW; SDXL license; ~{t}"),
    "img-one-obsession-anima": _img("img-one-obsession-anima", "🌸", "One obsession Anima", "25s", "anime fine-tune", "One obsession Anima v5", "Community Anima fine-tune, already turbo; non-commercial; ~{t} at 768 px"),
    "img-moss-image": _img("img-moss-image", "🔤", "MOSS-Image", "25s", "text, layouts, styles", "MOSS-Image SFT + 4-step LoRA", "Images with correct lettering, layouts and many styles (photo, watercolor, anime, 3D), OpenMOSS 5B with the 4-step LoRA; Apache 2.0; ~{t} at 768 px"),
    "img-ming-image": _img("img-ming-image", "🪧", "Ming-Image Design", "1m15", "posters, graphic design", "Ming-Image 0.2 Design", "The top open model of December 2026 for graphic design: posters, ads, infographics, UI, lettering, transparency; 12 steps; MIT; ~{t} at 768 px"),
    "img-ideogram-4.6": _img("img-ideogram-4.6", "🔤", "Ideogram 4.6", "45s", "typography, logos, newest", "Ideogram 4.6 dev + TurboTime", "Typography, logos and posters (Ideogram 4.6 dev, December 2026, with the TurboTime LoRA, 4 steps); Ideogram non-commercial license; ~{t} at 768 px"),
    "img-minimax-h3-2passi": _img("img-minimax-h3-2passi", "🧩", "MiniMax-H3 2-step", "15s", "references, quick", "MiniMax-H3-Image · 2-step pDMD", "Like MiniMax-H3-Image in 2 steps with the pDMD LoRA (experimental); MiniMax H3-Image license (excludes the EU); ~{t} at 768 px"),
    "img-qwen-image-2.1-texfix": _img("img-qwen-image-2.1-texfix", "🏆", "Qwen-Image 2.1 texture-fix", "1m", "cleaner textures", "Qwen-Image 2.1 Turbo · texture-fix VAE", "Like Qwen-Image 2.1 with the community VAE that removes the grid artifacts (non-commercial); ~{t} at 768 px"),
    "img-zenith": _img("img-zenith", "📷", "Zenith", "55s", "people, portraits", "Zenith (Z-Image Turbo fine-tune)", "Photorealistic people and portraits, the most liked Z-Image Turbo fine-tune; Apache 2.0; ~{t} at 768 px"),
    # FLUX.3 Image Klein di Black Forest
    # Labs (ottobre 2026), 5,6B distillato (a 8 passi), encoder Qwen3-VL 4B e VAE di FLUX.2; FLUX Kommunity License (non commerciale)
    "img-flux3-klein": _img("img-flux3-klein", "🎨", "FLUX.3 klein", "1m30", "newest FLUX, text, edits", "FLUX.3 Image Klein", "Black Forest Labs' newest open model (October 2026, 5.6B distilled; 8 steps here): prompt adherence, lettering, edits with references, boxes in the prompt; FLUX Kommunity License (non-commercial); ~{t} at 768 px"),
    # modelli base degli stili delle epoche, a area fissa (gli SDXL ~0,6 MP, SD 1.5 512 px poi sempre la seconda passata 1,5× nella voce di llama-
    # swap)
    "img-krea2": _img("img-krea2", "🏁", "Krea 2", "2m", "fast, illustrations", "Krea 2 Turbo", "Fast generator, 2 steps with its LoRA, best on illustrations: ~{t} at 768 px"),
    "img-fibo2": _img("img-fibo2", "🎀", "Fibo 2.0", "2m40", "rich, polished images, edits", "Fibo 2.0 Edit Turbo", f"Polished images from a text and the default for edits, 4 steps: ~{{t}} at 768 px, edits ~{_T.get('img-fibo2-modifica', '5m50')}"),
    "img-juggernaut": _img("img-juggernaut", "🦏", "Juggernaut", "2m55", "photos, cinema", "Juggernaut Moss Turbo", "Photos and film stills, MOSS retrained on over 20,000 photos and stills, 6 steps: ~{t} at 768 px"),
    "img-sdxl-base": _img("img-sdxl-base", "🧱", "SDXL 1.0 base", "30s", "classic, painting styles", "SDXL 1.0 base + DMD2", "Stability's SDXL 1.0 base with the DMD2 LoRA at 8 steps, fixed area of about 0.6 MP; base of most painting styles; OpenRAIL++; ~{t}"),
    "img-dreamshaper-xl": _img("img-dreamshaper-xl", "🧱", "DreamShaper XL", "30s", "artistic, quick", "DreamShaper XL Lightning (SDXL)", "Artistic all-round SDXL by Lykon (Lightning, SFW version), 5 steps at CFG 2, fixed area of about 0.6 MP; OpenRAIL++; ~{t}"),
    "img-sd15": _img("img-sd15", "🧱", "SD 1.5", "35s", "old classic, 2 passes", "Stable Diffusion 1.5 + LCM", "Stable Diffusion 1.5 with the LCM LoRA at 6 steps at 512 px, then always a second pass 1.5× larger: older quality, base of the SD 1.5 styles; ~{t}"),
    # nomi corti che non sono contenuti in altri (le valvole cercano «parte del nome»: «One Obsession» starebbe in «One obsession Anima»)
    "img-one-obsession": _img("img-one-obsession", "🌸", "One Obsession XL", "1m10", "anime, retro", "One Obsession v2.2 + DMD2 (SDXL)", "Anime illustrations with a retro touch on SDXL, with the DMD2 LoRA at 8 steps, always 768x768; base of the 1990s anime style; ~{t}"),
    "img-nova-comic": _img("img-nova-comic", "🗯", "Nova Comic XL", "1m35", "western comics", "Nova Comic XL v2 + DMD2 (SDXL)", "Western comic-book colour illustrations on SDXL, with the DMD2 LoRA at 8 steps, always 768x768; ~{t}"),
    "img-beyond-reality": _img("img-beyond-reality", "📷", "BEYOND REALITY", "5m30", "very real photos", "BEYOND REALITY 3.0 (Z-Image Turbo)", "Photorealistic images, a Z-Image Turbo fine-tune (10 steps): more natural skin and light than Z-Image; ~{t} at 768 px"),
    "img-realarchvis": _img("img-realarchvis", "🏛", "RealArchvis XL", "20s", "architecture, interiors", "RealArchvis XL v3 Lightning (SDXL)", "Architecture and interiors (archviz), always 768x768; outputs not for sale; ~{t}"),
})

# ---- stili: LoRA applicate a una voce che c'è già, come alias in più della stessa voce di llama-swap: (voce base, icona, nome corto = chiave
# per le valvole lora_modelli/prompt_modelli, tempo stimato, uso, LoRA "file:forza+file:forza", parole in testa al prompt, descrizione)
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

# stili delle epoche (stili_epoche.py)
import stili_epoche as _ep   # noqa: E402
STILI += [t[:8] for t in _ep.STILI]
# altri stili e gemelli FLUX.3 (stili_aggiunti.py); 5 stili passano a FLUX.3 col solo prompt
import stili_aggiunti as _n   # noqa: E402
import stili_scelte as _o   # noqa: E402
for _k in _o.ALLA_LORA:   # 15 stili migliori con la LoRA che col solo prompt
    del _n.SPOSTATI[_k]
STILI += [t[:8] for t in _n.STILI]
STILI = [(_n.SPOSTATI[x[2]][0], x[1], x[2], _n.SPOSTATI[x[2]][1], x[4], *_n.SPOSTATI[x[2]][2:]) if x[2] in _n.SPOSTATI else x
         for x in STILI]
# 
# stili descritti (owui/stili_flux3.py). Gli stili FLUX.3 col solo prompt hanno come parole la descrizione inglese lunga;
# 4 stili passano da LoRA a FLUX.3; quasi 200 stili nuovi, tutti su FLUX.3.
import stili_flux3 as _f3   # noqa: E402
STILI = [("img-flux3-klein", x[1], x[2], "35s", _f3.SPOSTATI[x[2]][0], "", x[6], _f3.SPOSTATI[x[2]][1])
         if x[2] in _f3.SPOSTATI else x for x in STILI]
STILI += [t[:8] for t in _f3.STILI]
# nomi uniformi degli artisti (owui/stili_scelte.py)
STILI += [t[:8] for t in _o.STILI]
# stili FLUX.3 nuovi scelti dall'utente e due tolti (stili_raccolta.py)
import stili_raccolta as _q   # noqa: E402
STILI = [x for x in STILI if x[2] not in _q.TOLTI] + [t[:8] for t in _q.STILI]
# 42 stili nuovi chiesti dall'utente (stili_novita.py)
import stili_novita as _z   # noqa: E402
STILI += [t[:8] for t in _z.STILI]
STILI = [(*x[:6], _f3.DESCRITTI[x[2]], x[7]) if x[0] == "img-flux3-klein" and not x[5] and x[2] in _f3.DESCRITTI else x
         for x in STILI]


def _file_lora(elenco):
    """I nomi dei file di un elenco di LoRA «file:forza+file:forza» (vuoto = stile col solo prompt)."""
    return [f.split(":")[0] for f in elenco.split("+") if f.strip()]

# Sinonimi degli stili: altri nomi con cui il modello di chat può chiedere lo stile nel parametro style (vecchio nome inglese, varianti italiane,
# riferimenti)
SINONIMI_STILI = {
    # impressionismo, chiaroscuro, dipinto classico, Raffaello, rinascimento, rinascimentale e pittura classica passati
    # agli stili delle epoche (Impressionismo, Chiaroscuro alla Caravaggio, Antichi maestri)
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
SINONIMI_STILI.update({t[2]: ", ".join(t[8]) for t in _f3.STILI})   # stili FLUX.3 descritti
SINONIMI_STILI.update({t[2]: ", ".join(t[8]) for t in _o.STILI})
for _k, _a in _q.TOLTI.items():   # i nomi dello stile tolto passano a quello che resta
    _s = SINONIMI_STILI.pop(_k, "")
    if _a:
        SINONIMI_STILI[_a] = ", ".join(x for x in (SINONIMI_STILI[_a], _k, _s) if x)
SINONIMI_STILI.update({t[2]: ", ".join(t[8]) for t in _q.STILI})
SINONIMI_STILI.update({t[2]: ", ".join(t[8]) for t in _z.STILI})
# un sinonimo vale per un solo stile: si toglie se è il nome di un altro stile o se uno stile più vecchio lo usa già
# («postimpressionismo» era un sinonimo di Van Gogh, ora è uno stile; «8 bit» resta a Pixel art)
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
    "img-one-obsession": "One Obsession XL, WAI v17, Raehoshi XL",   # Anime anni 90
    # le LoRA SDXL delle epoche girano su tutti gli SDXL, ma qui ogni stile resta sul suo modello (con la DMD2 nella LoRA
    # dello stile, su RealVisXL o DreamShaper sarebbe di troppo)
    "img-sdxl-base": "SDXL 1.0 base",
    "img-dreamshaper-xl": "DreamShaper XL",
    "img-realvisxl-v5-lightning": "RealVisXL",
    "img-sd15": "SD 1.5",
    "img-flux3-klein": "FLUX.3 klein",
    "img-fibo2": "Fibo 2.0",
    "img-moss-image": "MOSS-Image",
}

# LoRA fisse delle voci nuove (chiave = parte dell'alias della voce).
LORA_VOCI = {
    "img-moss-image": "@@LORA_MOSS4@@:1.0",   # la LoRA a 4 passi: file diverso sulle due macchine
    # prima la 4.6: il nome della 4 è contenuto nel suo e vale la prima voce che corrisponde
    "img-ideogram-4.6": "ideogram_4_turbotime_v1.safetensors:1.0",
    "img-minimax-h3-2passi": "minimax_h3_pdmd_2nfe_comfyui.safetensors:1.0",
    "img-wai-illustrious": "dmd2_sdxl_4step_lora_fp16.safetensors:1.0",
    "img-raehoshi": "dmd2_sdxl_4step_lora_fp16.safetensors:1.0",
    "img-one-obsession": "dmd2_sdxl_4step_lora_fp16.safetensors:1.0",
    "img-nova-comic": "dmd2_sdxl_4step_lora_fp16.safetensors:1.0",
    "img-sdxl-base": "dmd2_sdxl_4step_lora_fp16.safetensors:1.0",
    "img-sd15": "lcm_lora_sd15.safetensors:1.0",
    "img-krea2": "krea2_turbo_2passi_comfyui.safetensors:1.0",
}
# Parole fisse in testa al prompt delle voci nuove (chiave come LORA_VOCI): i tag di qualità consigliati dalla scheda.
PROMPT_VOCI = {
    "img-raehoshi": "masterpiece, best quality, absurdres",
}
DIMENSIONI_FISSE = "LUSTIFY=768x768, RealVisXL=768x768, Iris=1024x1024, WAI v17=768x768, Raehoshi XL=768x768, One Obsession XL=768x768, Nova Comic XL=768x768, RealArchvis=768x768"   # Cartone animato classico e Pixel art su FLUX.3
# modelli base e stili delle epoche su SDXL (768x768 di area) e SD 1.5 (512x512, poi la seconda passata 1,5×)
DIMENSIONI_FISSE += ", SDXL 1.0 base=768x768, DreamShaper XL=768x768, SD 1.5=512x512, " + ", ".join(
    f"{t[2]}={'512x512' if t[0] == 'img-sd15' else '768x768'}" for t in STILI if f"{t[2]}=" not in DIMENSIONI_FISSE
    and t[0] in ("img-sdxl-base", "img-dreamshaper-xl", "img-realvisxl-v5-lightning", "img-wai-illustrious", "img-sd15",
                 "img-one-obsession", "img-nova-comic", "img-raehoshi"))


# ---- menu delle immagini di Open WebUI: Gruppi per uso («cosa vuoi fare»), doppioni ammessi (ogni modello e ogni stile compare almeno una
# volta), il consigliato del gruppo segnato «!» va per primo con ✅, gli altri dal più rapido al più lento
PREDEFINITA = "img-flux3-klein"


# Un simbolo per modello (carattere singolo, emoji di serie senza selettore di variante: gli alias viaggiano negli indirizzi); nei nomi
# degli stili «Nome · <simbolo del modello><🧬 LoRA | 💬 solo istruzioni> · tempo».
SIMBOLI = {
    "img-flux2-klein-4b": "🐇", "img-flux2-klein-9b": "🎨", "img-flux3-klein": "🌈", "img-mage-flow-turbo": "🔮",
    "img-realvisxl-v5-lightning": "📸", "img-z-image-turbo": "📷", "img-beyond-reality": "🌅",
    "img-minimax-h3-image": "🧷", "img-minimax-h3-2passi": "🧩", "img-qwen-image-2.1-turbo": "🏆",
    "img-anima-turbo": "🌸", "img-anima-turbo-12b": "🌷", "img-wai-illustrious": "🍡", "img-raehoshi": "🌠",
    "img-one-obsession": "📼", "img-iris-3b-turbo": "🪻", "img-ernie-image-turbo": "📰", "img-lustify-endgame": "🔞",
    "img-z-image-turbo-nsfw": "🔓", "img-moss-image": "🌿", "img-ming-image": "🪧", "img-ideogram-4.6": "🔤",
    "img-sdxl-base": "🧱", "img-dreamshaper-xl": "💭", "img-sd15": "🦕", "img-nova-comic": "💥", "img-realarchvis": "🏢", "img-juggernaut": "🦏", "img-krea2": "🏁", "img-fibo2": "🎀",
    # voci che ha una sola macchina
    "img-one-obsession-anima": "🍥", "img-qwen-image-2.1-texfix": "🥇", "img-zenith": "👤", "img-mage-flow-edit": "🪄",
}
SEGNO_LORA, SEGNO_PROMPT = "🧬", "💬"
assert len(set(SIMBOLI.values())) == len(SIMBOLI), "simbolo doppio"
assert not ({SEGNO_LORA, SEGNO_PROMPT} & set(SIMBOLI.values()))
# i 10 stili FLUX.3 grafici che stavano solo nella categoria «🎨 Stili FLUX.3»
SOLO_FLUX3_GRAFICA = ["Aerografo anni 80", "Carta da parati Arts and Crafts", "Copertina jazz anni 50", "Etichetta vintage",
                      "Fanzine punk", "Insegna dipinta a mano", "Locandina dipinta", "Logo piatto", "Poster di viaggio retrò",
                      "Poster svizzero"]


# oggetti, materiali e tecniche fatte a mano escono da «🧪 Stili insoliti» e vanno in
# «🧵 Materiali e artigianato»; gli altri gruppi di ogni stile restano
MATERIALI = ['Plastilina FLUX.3', 'Giocattolo di latta', 'Diorama in miniatura', 'Carta ritagliata a strati', 'Silhouette di carta',
 'Origami', 'Quilling', 'Feltro ad ago', 'Lavoro a maglia', 'Punto croce', 'Patchwork', 'Statua di marmo', 'Bronzo',
 'Porcellana bianca e blu', 'Maiolica', 'Terracotta robbiana', 'Tarsia lignea', 'Pietre dure', 'Vetro di Murano',
 'Legno intagliato', 'Insegna al neon', 'Scultura di ghiaccio', 'Smalto di Limoges', 'Carta ritagliata cinese', 'Kantha',
 'Rangoli', 'Mandala di sabbia', 'Ceramica di Iznik', 'Tappeto persiano', 'Bronzi del Benin', 'Maschera africana',
 'Intaglio maori', 'Tessitura navajo', 'Filo huichol', 'Carretto siciliano', 'Presepe napoletano', 'Cartapesta di carnevale',
 'Merletto', 'Vetrata Tiffany', 'Pop-up', 'Pupazzi di stoffa', 'Cammeo', 'Filigrana', 'Uovo imperiale', 'Giada scolpita',
 'Scrimshaw', 'Pirografia', 'Scultura di filo metallico', 'Filo teso', 'Patch ricamata', 'Cartone riciclato', 'Meccano',
 'Palloncini', 'Cibo scolpito', 'Pasta di zucchero', 'Topiaria', 'Castello di sabbia', 'Casa delle bambole',
 'Fiori pressati', 'Monili nordici', 'Carta marmorizzata'] + _z.MATERIALI


def _di(gruppo, primo=None):
    """Gli stili delle epoche di un gruppo (owui/stili_epoche.py), il consigliato per primo con «!»."""
    nomi = [n for n, g in {**_ep.GRUPPI_STILI, **_n.GRUPPI_STILI, **_f3.GRUPPI_STILI, **_o.GRUPPI_STILI, **_q.GRUPPI_STILI, **_z.GRUPPI_STILI}.items()
            if gruppo in g and n not in _q.TOLTI
            and not (gruppo == "immagini-insoliti" and n in MATERIALI)]
    return ([primo + "!"] if primo else []) + [n for n in nomi if n != primo]


GRUPPI = [
    ("immagini-generali", "⭐ Consigliati", ["img-flux3-klein!", "img-krea2", "img-fibo2", "img-flux2-klein-9b", "img-qwen-image-2.1-turbo", "img-qwen-image-2.1-texfix",
        "img-flux2-klein-4b", "img-mage-flow-turbo", "img-z-image-turbo", "img-iris-3b-turbo"]),
    ("immagini-base", "🧱 Modelli base", ["img-sd15", "img-mage-flow-turbo", "img-sdxl-base", "img-dreamshaper-xl",
        "img-flux2-klein-4b", "img-flux2-klein-9b", "img-flux3-klein!", "img-krea2", "img-fibo2", "img-iris-3b-turbo", "img-juggernaut", "img-moss-image",
        "img-ernie-image-turbo", "img-z-image-turbo", "img-qwen-image-2.1-turbo"]),
] + [   # via la categoria «🎨 Stili FLUX.3» (_f3.SOTTOGRUPPI), gli stili stanno già negli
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
NEL_MENU_NO = {"img-mage-flow-edit"}         # voci che restano fuori dal menu (solo modifiche)

# ---- esempi: voce o stile -> (frase in italiano per il menu, prompt inglese per la miniatura; "" = nessuna miniatura) ----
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
        'an event poster for a jazz night titled "JAZZ AL PORTO", date "21 DICEMBRE", modern layout'),
    "img-minimax-h3-2passi": ("es.: immagine con immagini di riferimento, rapida",
        "a still life of lemons in a ceramic bowl on a wooden table, morning light"),
    "img-minimax-h3-image": ("es.: immagini e modifiche con fino a 16 riferimenti",
        "a still life of lemons in a ceramic bowl on a wooden table, morning light"),
    "img-z-image-turbo-nsfw": ("es.: immagini senza censura che seguono la descrizione",
        "photo of a smiling woman in her fifties wearing a blue raincoat and a wool scarf, holding an umbrella in a rainy Prague street, natural light"),   # soggetto neutro
    "img-lustify-endgame": ("es.: foto senza censura, rapide",
        "photo of a smiling woman in her fifties wearing a blue raincoat and a wool scarf, holding an umbrella in a rainy Prague street, natural light"),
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
    "img-flux3-klein": ("es.: il FLUX più nuovo: segue bene la descrizione, anche con scritte",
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
ESEMPI.update(_z.ESEMPI)
for _k in _q.TOLTI:
    ESEMPI.pop(_k, None)

# Generi. Una parola generica scritta dall'utente («stile manga», «un fumetto», «cartone animato») non basta a scegliere: lo strumento Images apre la
# finestra di scelta di Open WebUI con le voci del genere (la prima è la consigliata)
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
# artisti col solo nome («Chiaroscuro alla Caravaggio» → «Caravaggio», _o.RINOMINATI). Il nome di
# prima diventa il primo sinonimo e resta negli alias (alias_voce). Qui si rinomina tutto quello che i moduli hanno definito.
_r = lambda x: _o.RINOMINATI.get(x.rstrip("!"), x.rstrip("!")) + ("!" if x.endswith("!") else "")   # noqa: E731
STILI = [(*x[:2], _r(x[2]), *x[3:]) for x in STILI]
# descrizioni nuove di tutti gli stili di FLUX.3 fatti col solo prompt,
# solo tecnica, linea, colori, luce e superficie; valgono anche su Fibo 2.0. Quelle di prima restano nei moduli da cui arrivano.
import stili_riscritti as _rs   # noqa: E402
_ignoti = set(_rs.DESCRIZIONI) - {x[2] for x in STILI}
assert not _ignoti, f"stili_riscritti: nomi sconosciuti {sorted(_ignoti)}"
STILI = [(*x[:6], _rs.DESCRIZIONI[x[2]], _rs.ITALIANO.get(x[2], x[7])) if x[0] == "img-flux3-klein" and not x[5] and x[2] in _rs.DESCRIZIONI else x for x in STILI]
GRUPPI = [(g, n, [_r(x) for x in voci]) for g, n, voci in GRUPPI]
# gruppi in più o cambiati di alcune voci, rivisti con l'utente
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
for _a, _b in _o.RINOMINATI.items():
    DIMENSIONI_FISSE = DIMENSIONI_FISSE.replace(f", {_a}=", f", {_b}=")
_nuovi = {x.lower() for x in _o.PRIMA}
SINONIMI_STILI = {_r(k): ", ".join(([k] if k in _o.RINOMINATI else []) + [x for x in s.split(", ") if x and x.lower() not in _nuovi and x != k])
                  for k, s in SINONIMI_STILI.items()}

# il modello scelto dall'utente per ogni stile, con gli stili tolti e i nomi nuovi (stili_definitivi.py): vale su tutto quello che precede
import stili_definitivi as _d   # noqa: E402
_FINALE = {**{x: None for x in _d.TOLTI}, **{b: a for a, b in _d.GEMELLI.items()}, **_d.RINOMINATI, **{b: b for b in _d.RINOMINATI.values()}}


def _finali(voci):
    """L'elenco coi nomi finali: via i tolti, un gemello solo, il «!» del consigliato resta."""
    uscita = {}
    for x in voci:
        nome = _FINALE.get(x.rstrip("!"), x.rstrip("!"))
        if nome:
            uscita[nome] = uscita.get(nome, False) or x.endswith("!")
    return [x + ("!" if c else "") for x, c in uscita.items()]


def _definitivo(x):
    b, i, c, t, u, file, parole, descr = x
    c = _d.RINOMINATI.get(c, c)
    base = "img-fibo2" if c in _d.FIBO else "img-flux3-klein" if c in _d.FLUX3 else b
    descr = _d.ITALIANO.get(c, descr)
    if c in _d.FIBO or c in _d.FLUX3:
        file, descr = "", re.sub(r"(?:;\s*su [^;]*| su (?:FLUX|Z-Image|One|Anima|WAI|SDXL|Stable|SD|Real|MOSS|klein|Nova|Dream)[^;]*)$", "", descr)
        descr += f"; su {'Fibo 2.0' if base == 'img-fibo2' else 'FLUX.3 klein'}, solo prompt"
    return base, i, c, "2m40" if base != b else t, u, file, _d.DESCRIZIONI.get(c, parole), descr


STILI = [_definitivo(x) for x in STILI if x[2] not in _d.TOLTI]
assert len({x[2] for x in STILI}) == len(STILI), "stile doppio"
_ignoti = ({*_d.FIBO, *_d.FLUX3, *_d.DESCRIZIONI, *_d.ESEMPI, *_d.GEMELLI} - {x[2] for x in STILI})
assert not _ignoti, f"stili_definitivi: nomi sconosciuti {sorted(_ignoti)}"
GRUPPI = [(g, n, _finali(voci)) for g, n, voci in GRUPPI]
SCELTE_GENERI = {g: _finali(voci) for g, voci in SCELTE_GENERI.items()}
ESEMPI = {**{n: x for k, x in ESEMPI.items() if (n := _d.RINOMINATI.get(k, k)) and k not in _d.TOLTI}, **_d.ESEMPI}
_sin = {}
for _k, _l in [*SINONIMI_STILI.items(), *((k, k) for k in _d.RINOMINATI), *((b, b) for b in _d.GEMELLI.values())]:
    if (_n1 := _FINALE.get(_k, _k)):
        _sin.setdefault(_n1, []).extend(x for x in _l.split(", ") if x and x != _n1)
SINONIMI_STILI = {k: ", ".join(dict.fromkeys(x)) for k, x in _sin.items()}
_area = {x[2]: x[0] for x in STILI}   # area fissa solo agli stili rimasti su SDXL e SD 1.5
DIMENSIONI_FISSE = ", ".join(x for x in DIMENSIONI_FISSE.split(", ") if _FINALE.get(x.split("=")[0], "") is not None
                             and _area.get(x.split("=")[0]) not in ("img-fibo2", "img-flux3-klein"))


def scelte_generi(voce_presente, lora_presenti=None):
    """Valvola «generi» dello strumento Images (JSON): {"parole": {parola: genere},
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
    return json.dumps({"parole": GENERI, "solo_con_stile": SOLO_CON_STILE, "generi": generi},
                      ensure_ascii=False)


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


# nel menu D2 l'uso delle voci in italiano, come nomi_it.py di
# l'altra macchina (dove c'è la stessa voce); gli alias inglesi di IMMAGINI[...][2] restano validi (alias_voce).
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


def menu_alias(chiave, consigliato=False, italiano=True, vecchio=False):
    """Nome nel menu D2 di una voce di immagini o di uno stile (nome corto). voci col simbolo del modello
    (SIMBOLI), stili «Nome · <simbolo del modello><🧬|💬> · tempo»; vecchio=True = il nome di una versione precedente (icona di
    prima, stili «🖌 Nome · tempo»), che resta come alias per le chat salvate."""
    segno = " ✅" if consigliato else ""
    if chiave in IMMAGINI:
        icona, corto, uso, t = _parti(IMMAGINI[chiave][2])
        if not vecchio:
            icona = SIMBOLI.get(chiave, icona)
        if italiano:
            uso = USO_IT.get(chiave, uso)
        return f"{icona} {corto}{segno}" + (f" - {uso}" if uso else "") + f" · {t}"
    b, _, corto, tempo, _, file, *_ = _stile(chiave)
    t = v(f'{b}·{corto}', tempo)
    if vecchio:
        return f"🖌 {corto}{segno} · {t}"
    return f"{corto}{segno} · {SIMBOLI.get(b, '🖌')}{SEGNO_LORA if file else SEGNO_PROMPT} · {t}"


def _consigliati():
    return {x[:-1] for _, _, voci in GRUPPI for x in voci if x.endswith("!")}


# altri id validi per la stessa voce (chiamate dall'API o chat copiate da un'altra macchina)
ALIAS_IN_PIU = {"img-raehoshi": ["img-raehoshi-illust"]}
# icona di prima delle voci cambiate, per gli alias delle chat salvate
ICONE_DI_PRIMA = {"img-flux2-klein-4b": "⭐", "img-minimax-h3-image": "🧩", "img-iris-3b-turbo": "🔬",
                  "img-lustify-endgame": "🔞", "img-z-image-turbo-nsfw": "🔞"}


def alias_voce(voce):
    """Tutti gli alias di una voce di immagini: quello di prima, quelli degli stili e i nomi del menu D2 (con ✅ se serve)."""
    cons = _consigliati()
    stili = [x for x in STILI if x[0] == voce]
    alias = [IMMAGINI[voce][2]] + [alias_stile(b, i, c, t, u) for b, i, c, t, u, *_ in stili]
    if voce not in NEL_MENU_NO:
        alias.append(menu_alias(voce))
        if voce in cons:
            alias.append(menu_alias(voce, True))
        for c in ((False, True) if voce in cons else (False,)):  # i nomi inglesi di prima
            if menu_alias(voce, c, False) not in alias:
                alias.append(menu_alias(voce, c, False))
    alias += ALIAS_IN_PIU.get(voce, [])
    if voce in ICONE_DI_PRIMA:
        icona = IMMAGINI[voce][2].split(" ", 1)[0]
        alias += [ICONE_DI_PRIMA[voce] + a[len(icona):] for a in list(alias) if a.startswith(icona + " ")]
    for x in stili:
        alias.append(menu_alias(x[2]))
        if x[2] in cons:
            alias.append(menu_alias(x[2], True))
    # i nomi di prima (icona di prima, «🖌 Nome») restano validi per le chat salvate
    for k in ([voce] if voce not in NEL_MENU_NO else []) + [x[2] for x in stili]:
        for c in (False, True):
            a = menu_alias(k, c, vecchio=True)
            if a not in alias:
                alias.append(a)
    # gli stessi nomi degli stili rinominati con il nome di prima (tempo compreso)
    for x in stili:
        prima = _o.PRIMA.get(x[2])
        if prima:
            alias += [a.replace(x[2], prima, 1) for a in (alias_stile(*x[:5]), *(menu_alias(x[2], c, vecchio=w)
                      for c in (False, True) for w in (False, True)))]
    # gli stili tornati alla LoRA tengono i nomi che avevano su FLUX.3 («Van Gogh · 🌈💬 · 1m30»)
    for x in stili:
        prima = _o.PRIMA.get(x[2], x[2])
        if prima in _o.ALLA_LORA:
            b = "img-flux3-klein"
            t = v(f"{b}·{x[2]}", "40s")
            for nome in dict.fromkeys((x[2], prima)):
                alias += [f"{x[1]} {nome} · {x[4]} · {t}"] + [f"{p}{nome}{c} · {m}{t}" for c in ("", " ✅")
                          for p, m in (("", f"{SIMBOLI[b]}{SEGNO_PROMPT} · "), ("🖌 ", ""))]
    return list(dict.fromkeys(alias))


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
    """[(id, nome, [nomi del menu, ...]), ...] per immagini_conn.py: solo voci in config e stili con i file LoRA;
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
        # il consigliato per
        # primo, poi i modelli dal più rapido al più lento, poi gli stili in ordine alfabetico (senza accenti e maiuscole)
        modelli = [a for a in altri if _e_modello(a)]
        stili = [a for a in altri if not _e_modello(a)]
        alias = primo + sorted(modelli, key=_secondi) + sorted(stili, key=_alfabetico)
        if alias:
            uscita.append((gid, nome, alias))
    dimenticati = [k for k in IMMAGINI if k not in visti and k not in NEL_MENU_NO] + \
                  [x[2] for x in STILI if x[2] not in visti]
    assert not dimenticati, f"voci di immagini senza gruppo in voci_en.GRUPPI: {dimenticati}"
    return uscita


def passi_fissi():
    """Valvola passi_fissi: le voci con una LoRA fatta per pochi passi, per nome e per simbolo (così valgono anche i loro stili)."""
    return ", ".join(x for k in LORA_VOCI if k in IMMAGINI for x in (IMMAGINI[k][2].split(" · ")[0].split(" ", 1)[1], "· " + SIMBOLI[k]))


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
        prima = _o.PRIMA.get(c)   # alias di prima che non contengono il nome nuovo («Distopia alla Beksinski»)
        if prima and c.lower() not in prima.lower():
            lora.append(f"{prima}={file}")
            if parole:
                prompt.append(f"{prima}={parole}")
    # lo strumento usa la prima chiave contenuta nell'alias: le più lunghe prima («Acquerello FLUX.3» prima di «Acquerello»)
    lora.sort(key=lambda x: -len(x.split("=", 1)[0]))
    prompt.sort(key=lambda x: -len(x.split("=", 1)[0]))
    for voce, file in LORA_VOCI.items():
        lora.append(f"{IMMAGINI[voce][2].split(' · ')[0].split(' ', 1)[1]}={file}")
    for voce, parole in PROMPT_VOCI.items():
        prompt.append(f"{IMMAGINI[voce][2].split(' · ')[0].split(' ', 1)[1]}={parole}")
    stili = [f"{c}={menu_alias(c)}|{file}|{parole}|{FAMIGLIE_STILI.get(b, '')}{'' if file else {'img-flux3-klein': ', Fibo 2.0', 'img-fibo2': ', FLUX.3 klein'}.get(b, '')}|{SINONIMI_STILI.get(c, '')}"
             for b, i, c, t, u, file, parole, _ in _stili_presenti(presenti)]
    return {"lora_modelli": ", ".join(lora), "prompt_modelli": "; ".join(prompt), "dimensioni_fisse": DIMENSIONI_FISSE,
            "stili": "; ".join(stili), "generi": scelte_generi(_voce_in_config, presenti)}


def _voce_in_config(voce):
    """Vero se la voce di immagini è nella config di llama-swap (genera-config.py salta quelle senza file)."""
    try:
        conf = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "@@CONFIG_CATALOGO@@"), encoding="utf-8").read()
    except OSError:
        return True
    return re.search(rf"^  {re.escape(voce)}:$", conf, re.M) is not None


def _stili_presenti(presenti=None):
    return [x for x in STILI if presenti is None or all(f in presenti for f in _file_lora(x[5]))]


def opzioni_stile(presenti=None):
    """Voci del menu «🖌 Stile» dello strumento Images (UserValves): «Nome · uso», nell'ordine di STILI
    (per voce base). Le mette owui/icone.py nel file dello strumento."""
    return [f"{c} · {u}" for b, i, c, t, u, *_ in _stili_presenti(presenti)]

# ---- Music: LoRA del menu «🎸 Stile»: Adapter di ace-server in modelli/musica/adapters, uno per cartella PEFT (adapter_model.safetensors +
# adapter_config.json: senza il config ace-server prende alpha = rango e la LoRA suona a metà forza)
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
    # gli altri 28 generi di ryanontheinside (nomi
    # italiani; forza 1, tranne sei 2B a quella consigliata nei loro metadata, come Ambient) e i 4 generi in più
    # Eurobeat (2B tarn59 convertito, XL s_toast), Minimal techno (XL, 0.85), Naija (2B base), Capodanno cinese.
    ("Acustico", "genere", {"2b": ("acoustic-2b", 1), "xl": ("acoustic-xl", 1)}, "roti-4custic"),
    ("Alternative", "genere", {"2b": ("alternative-2b", 1), "xl": ("alternative-xl", 1)}, "roti-4ltrntv"),
    ("Alternative rock", "genere", {"2b": ("alternative_rock-2b", 1), "xl": ("alternative_rock-xl", 1)}, "roti-4lt-r0kk"),
    ("Deep house", "genere", {"2b": ("deep_house-2b", 1), "xl": ("deep_house-xl", 1)}, "roti-d33ph0us"),
    ("Dream pop", "genere", {"2b": ("dream_pop-2b", 1), "xl": ("dream_pop-xl", 1)}, "roti-drmp0p"),
    ("Dubstep", "genere", {"2b": ("dubstep-2b", 0.7), "xl": ("dubstep-xl", 1)}, "roti-dubst3pp"),
    ("Elettronica", "genere", {"2b": ("electronic-2b", 1), "xl": ("electronic-xl", 1)}, "roti-3l3ktr0n"),
    ("Electropop", "genere", {"2b": ("electropop-2b", 1), "xl": ("electropop-xl", 1)}, "roti-3l3ktrp0p"),
    ("Emo", "genere", {"2b": ("emo-2b", 0.5), "xl": ("emo-xl", 1)}, "roti-em00"),
    ("Sperimentale", "genere", {"2b": ("experimental-2b", 1), "xl": ("experimental-xl", 1)}, "roti-3xpr1mtl"),
    ("Future bass", "genere", {"2b": ("future_bass-2b", 0.7), "xl": ("future_bass-xl", 1)}, "roti-fbass"),
    ("Grunge", "genere", {"2b": ("grunge-2b", 1), "xl": ("grunge-xl", 1)}, "roti-grungg"),
    ("House", "genere", {"2b": ("house-2b", 1), "xl": ("house-xl", 1)}, "roti-h0us3"),
    ("Indie", "genere", {"2b": ("indie-2b", 1), "xl": ("indie-xl", 1)}, "roti-1nd33"),
    ("Indie rock", "genere", {"2b": ("indie_rock-2b", 0.7), "xl": ("indie_rock-xl", 1)}, "roti-1ndr0k"),
    ("Industrial", "genere", {"2b": ("industrial-2b", 1), "xl": ("industrial-xl", 1)}, "roti-1ndstrl"),
    ("J-pop", "genere", {"2b": ("j_pop-2b", 1), "xl": ("j_pop-xl", 1)}, "roti-jp0pp"),
    ("Metalcore", "genere", {"2b": ("metalcore-2b", 1), "xl": ("metalcore-xl", 1)}, "roti-mtcrr"),
    ("Phonk", "genere", {"2b": ("phonk-2b", 1), "xl": ("phonk-xl", 1)}, "roti-ph0nkk"),
    ("Post-punk", "genere", {"2b": ("post_punk-2b", 1), "xl": ("post_punk-xl", 1)}, "roti-p0stpnk"),
    ("Prog rock", "genere", {"2b": ("progressive_rock-2b", 1), "xl": ("progressive_rock-xl", 1)}, "roti-prgr0k"),
    ("Rock psichedelico", "genere", {"2b": ("psychedelic_rock-2b", 1), "xl": ("psychedelic_rock-xl", 1)}, "roti-psych-r0kk"),
    ("Punk", "genere", {"2b": ("punk-2b", 0.5), "xl": ("punk-xl", 1)}, "roti-punkkk"),
    ("Rap", "genere", {"2b": ("rap-2b", 1), "xl": ("rap-xl", 1)}, "roti-r4pz"),
    ("Shoegaze", "genere", {"2b": ("shoegaze-2b", 1), "xl": ("shoegaze-xl", 1)}, "roti-sh0gz"),
    ("Synth pop", "genere", {"2b": ("synth_pop-2b", 0.3), "xl": ("synth_pop-xl", 1)}, "roti-s1nthp0p"),
    ("Techno", "genere", {"2b": ("techno-2b", 1), "xl": ("techno-xl", 1)}, "roti-t3kn0"),
    ("Trap", "genere", {"2b": ("trap-2b", 1), "xl": ("trap-xl", 1)}, "roti-tr4ph0p"),
    ("Eurobeat", "genere, 2B", {"2b": ("eurobeat-2b", 1)}, "Eurobeats"),
    ("Eurobeat XL", "genere, XL", {"xl": ("eurobeat-xl.safetensors", 0.8)}, "in1tial_dl0r4"),
    ("Minimal techno", "genere, XL", {"xl": ("minimal-techno-xl", 0.85)}, ""),
    ("Naija", "afrobeat anni 70, 2B base", {"2b-base": ("naija-2b", 1)}, "afroNaijaOldaStyle,"),
    ("Capodanno cinese", "voce folk cinese, 2B", {"2b": ("capodanno-cinese-2b", 1)}, ""),
    # 
    # Blues e Reggae = DoRA di ryanontheinside convertite in LoKr (file singoli, variante base 2B); Country SENZA LoRA (né con
    # la LoRA né senza suonava country): solo una descrizione tradizionale in testa al prompt
    ("Blues", "genere, 2B base", {"2b-base": ("blues-2b-base.safetensors", 1.1)}, "blues"),
    ("Reggae", "genere, 2B base", {"2b-base": ("reggae-2b-base.safetensors", 1.0)}, "reggae"),
    ("Country", "genere, senza LoRA", {}, "Traditional Nashville country song, 1970s honky-tonk style, banjo picking, crying pedal "
     "steel guitar, fiddle fills, acoustic guitar boom-chicka strumming, upright bass, brushed train-beat drums, Southern twang, storytelling"),
    # Si applica uno stile solo, quindi non ci sono i modificatori: fuori dal menu i 28 cursori di concetto di Xanthius (Più aggressivo/delicato, energico/calmo, voce
    # maschile/femminile, coro/solista, morbida/proiettata, parlato/cantato, digitale/acustico, studio/lo-fi, stereo largo/stretto,
    # più allegro, ballabile, veloce, batteria, bassi, voce profonda, matura, vicina, più riverbero, vecchia radio). Restano i generi.
]


def _stili_musica_presenti(presenti=None):
    uscita = []
    for nome, uso, versioni, parole in STILI_MUSICA:
        tenute = {f: x for f, x in versioni.items() if presenti is None or x[0] in presenti}
        if tenute or not versioni:   # uno stile senza LoRA (Country) c'è sempre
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
    # aiutanti piccoli degli strumenti di immagini e di 🧰 Auto tools
    "gemma-4-e4b": ("💧 Gemma 4 E4B", "Small helper of the image tools and Auto tools (Google, 4B effective, reads images): picks the menu entries to offer, switches tools on, checks the text written in images.", None),
    "qwen3-vl-4b": ("👁 Qwen3-VL 4B", "Small helper of the image tools (Qwen3-VL 4B Instruct, the same file as the FLUX.3 text encoder, plus its projector): finds the parts to label in Lettering.", None),
    "gemma-4-e2b": ("💧 Gemma 4 E2B · tasks", "Writes chat titles, tags, follow-ups and search queries for Open WebUI, in Italian, without thinking (not a chat model)", None),
    "embeddinggemma-2": ("🧮 EmbeddingGemma 2", "Embeddings for Open WebUI's Knowledge and document search (llama.cpp, not a chat model)", None),
    "img-ritocco": ("🩹 Fix faces and hands (YOLOv8 + RealVisXL)", "Repairs faces and hands in photos with an SDXL inpaint of each detected area; called by fix_faces of the Retouch tool", None),
    "img-upscale": ("🔍 Upscale x4 (MoSR/ESRGAN)", "Enlarges an image without redrawing it; called by upscale_image of the Retouch tool", None),
    "img-sfondo": ("✂️ Remove background (BiRefNet lite)", "Cuts out the subject and makes the background transparent; called by remove_background of the Retouch tool", None),
    "svg-unlimited": ("📐 Unlimited-SVG", "Turns an image (logo, icon, diagram, chart) into SVG code (Baidu, MIT); called by image_to_svg of the Retouch tool", None),
    "img-seedvr2": ("🔬 Fine upscale x2 and x4 (Kandinsky ImageSR 2.0)", "Upscales x2 or x4 redrawing fine detail (skin, hair, textures), several minutes; called by upscale_image (quality fine) of the Retouch tool", None),
    "audio-sa3-music": ("🎹 Stable Audio 3 small · music", "Instrumental tracks and loops without vocals, up to 120 s (Sounds tool)", None),
    "audio-sa3-sfx": ("💥 Stable Audio 3 small · effects", "Sound effects and ambiences, up to 120 s (Sounds tool)", None),
    "audio-sa3-medium": ("🎹 Stable Audio 3 medium · music", "Instrumental music (1.5B, better than small, slower), up to 120 s (Sounds tool)", None),
    "audio-magenta-rt3": ("🎷 Magenta RealTime 3 · music", "Instrumental music 48 kHz stereo from a style description (Google DeepMind, CC-BY 4.0) (Sounds tool)", None),
    "audio-moss-sfx": ("💥 MOSS-SoundEffect v2 · effects", "Sound effects 48 kHz mono, up to 30 s, English prompts (OpenMOSS, Apache 2.0) (Sounds tool)", None),
    "audio-tracce": ("🎚 Demucs · separate tracks", "Vocals and instruments of a song (htdemucs, htdemucs_6s, htdemucs_ft); called by separa_tracce of the Remix tool", None),
    "audio-ace-music": ("🎤 ACE-Music V1 Flash · songs", "Songs with vocals from a style and lyrics (ACE-Music V1 Flash, audio.cpp) (Music tool, variant ace-music)", None),
}
