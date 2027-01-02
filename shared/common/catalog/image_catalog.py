"""Catalogo delle immagini: nomi, alias e descrizioni (in inglese, con icona) delle voci di llama-swap, stili, gruppi del menu, esempi e
parole dei messaggi. È lo stesso su ogni macchina: le voci e gli stili che mancano (nessuna voce nella configurazione, nessun file
LoRA) non compaiono nei menu. Gli stili sono in styles.json (modello, prompt, LoRA, gruppi) e style_texts.json (nome, uso, descrizione,
esempio e sinonimi, nella lingua della macchina), legati dall'id. I tempi vengono da times.json; quelli non misurati qui hanno un «?"»."""
import json
import os
import re
import sys

_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "@@TIMES@@")
_T = json.load(open(_FILE, encoding="utf-8")) if os.path.exists(_FILE) else {}


def v(entry, elsewhere):
    """Velocità (token/s) o tempo (es. 1m50) della voce: misurato qui, altrimenti quello di un'altra macchina con '?'."""
    return str(_T[entry]) if entry in _T else f"{elsewhere}?"


def lora_here(where=os.path.join(os.path.dirname(os.path.abspath(__file__)), os.path.expanduser("@@CATALOG_LORA@@"))):
    """I file LoRA di questa macchina: dalla loro cartella, o da un file con l'elenco."""
    try:
        return set(os.listdir(where) if os.path.isdir(where) else [r.strip() for r in open(where, encoding="utf-8") if r.strip()])
    except FileNotFoundError:
        print(f"⟦messages.warning_missing_styles_lora_stay_out|where=where⟧", file=sys.stderr)
        return set()


sys.path[:0] = [os.path.dirname(os.path.abspath(__file__)), os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")]
from chat_voices import CHAT, LEVELS, REASONING, NO_REASONING, TAG, VARIANTS  # noqa: E402,F401  voci di chat, elenco comune


def _img(entry, icon, short, time_elsewhere, use, name, descr):
    t = v(entry, time_elsewhere)
    alias = f"{icon} {short}" + (f" · {use}" if use else "") + f" · {t}"   # uso prima del tempo
    return (name, descr.format(t=t), alias)


IMAGES = {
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
ONLY_EDITS = {"img-mage-flow-edit"}

# ---- altre immagini ----
# Le voci con file mancanti (per esempio quelli di Civitai non ancora scaricati) si saltano.
IMAGES.update({
    "img-anima-turbo-12b": _img("img-anima-turbo-12b", "🌸", "Anima 1.2b", "25s", "anime, flat, base of the styles", "Anima Turbo 1.2b", "Anime-style illustrations, flatter than 1.2 and closer to the base model, works better with style LoRAs; 8 steps; non-commercial; ~{t} at 768 px"),
    "img-wai-illustrious": _img("img-wai-illustrious", "🌸", "WAI v17", "20s", "anime, popular", "WAI-Illustrious v17 + DMD2 (SDXL)", "The most used anime SDXL checkpoint, with the DMD2 LoRA at 8 steps, always 768x768; may produce NSFW; ~{t}"),
    "img-raehoshi": _img("img-raehoshi", "🌸", "Raehoshi XL", "30s", "anime, Illustrious, softer colors", "Raehoshi illust XL 1.2 + DMD2 (SDXL)", "Illustrious XL 1.1 fine-tune with less oversaturation and noise, booru-style tags, with the DMD2 LoRA at 8 steps, always 768x768; may produce NSFW; SDXL license; ~{t}"),
    "img-one-obsession-anima": _img("img-one-obsession-anima", "🌸", "One obsession Anima", "25s", "anime fine-tune", "One obsession Anima v5", "Community Anima fine-tune, already turbo; non-commercial; ~{t} at 768 px"),
    "img-moss-image": _img("img-moss-image", "🔤", "MOSS-Image", "25s", "text, layouts, styles", "MOSS-Image SFT + 4-step LoRA", "Images with correct lettering, layouts and many styles (photo, watercolor, anime, 3D), OpenMOSS 5B with the 4-step LoRA; Apache 2.0; ~{t} at 768 px"),
    "img-ming-image": _img("img-ming-image", "🪧", "Ming-Image Design", "1m15", "posters, graphic design", "Ming-Image 0.2 Design", "The top open model of December 2026 for graphic design: posters, ads, infographics, UI, lettering, transparency; 12 steps; MIT; ~{t} at 768 px"),
    "img-ideogram-4.6": _img("img-ideogram-4.6", "🔤", "Ideogram 4.6", "45s", "typography, logos, newest", "Ideogram 4.6 dev + TurboTime", "Typography, logos and posters (Ideogram 4.6 dev, December 2026, with the TurboTime LoRA, 4 steps); Ideogram non-commercial license; ~{t} at 768 px"),
    "img-minimax-h3-2steps": _img("img-minimax-h3-2steps", "🧩", "MiniMax-H3 2-step", "15s", "references, quick", "MiniMax-H3-Image · 2-step pDMD", "Like MiniMax-H3-Image in 2 steps with the pDMD LoRA (experimental); MiniMax H3-Image license (excludes the EU); ~{t} at 768 px"),
    "img-qwen-image-2.1-texfix": _img("img-qwen-image-2.1-texfix", "🏆", "Qwen-Image 2.1 texture-fix", "1m", "cleaner textures", "Qwen-Image 2.1 Turbo · texture-fix VAE", "Like Qwen-Image 2.1 with the community VAE that removes the grid artifacts (non-commercial); ~{t} at 768 px"),
    "img-zenith": _img("img-zenith", "📷", "Zenith", "55s", "people, portraits", "Zenith (Z-Image Turbo fine-tune)", "Photorealistic people and portraits, the most liked Z-Image Turbo fine-tune; Apache 2.0; ~{t} at 768 px"),
    # FLUX.3 Image Klein di Black Forest
    # Labs (ottobre 2026), 5,6B distillato (a 8 passi), encoder Qwen3-VL 4B e VAE di FLUX.2; FLUX Kommunity License (non commerciale)
    "img-flux3-klein": _img("img-flux3-klein", "🎨", "FLUX.3 klein", "1m30", "newest FLUX, text, edits", "FLUX.3 Image Klein", "Black Forest Labs' newest open model (October 2026, 5.6B distilled; 8 steps here): prompt adherence, lettering, edits with references, boxes in the prompt; FLUX Kommunity License (non-commercial); ~{t} at 768 px"),
    # modelli base degli stili delle epoche, a area fissa (gli SDXL ~0,6 MP, SD 1.5 512 px poi sempre la seconda passata 1,5× nella voce di llama-
    # swap)
    "img-krea2": _img("img-krea2", "🏁", "Krea 2", "2m", "fast, illustrations", "Krea 2 Turbo", "Fast generator, 2 steps with its LoRA, best on illustrations: ~{t} at 768 px"),
    "img-fibo2": _img("img-fibo2", "🎀", "Fibo 2.0", "2m40", "rich, polished images, edits", "Fibo 2.0 Edit Turbo", f"Polished images from a text and the default for edits, 4 steps: ~{{t}} at 768 px, edits ~{_T.get('img-fibo2-edit', '5m50')}"),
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


def _read(name):
    return json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), name), encoding="utf-8"))


_DATA, _TEXTS = _read("styles.json"), _read("style_texts.json")
assert [x["id"] for x in _DATA["styles"]] == list(_TEXTS), "⟦messages.styles_json_styles_texts_json_do⟧"
NAME = {k: x["name"] for k, x in _TEXTS.items()}   # id -> nome nel menu
assert len({x.lower() for x in NAME.values()}) == len(NAME), "⟦messages.two_styles_same_name⟧"

# stili: alias in più di una voce di llama-swap che c'è già: (voce, icona, nome nel menu = chiave per le valvole model_lora e
# model_prompt, tempo stimato, uso, LoRA "file:forza+file:forza", parole in testa al prompt, descrizione)
STYLES = [(x["entry"], x["icon"], NAME[x["id"]], x["time"], _TEXTS[x["id"]]["use"], x["lora"], x["prompt"], _TEXTS[x["id"]]["description"])
         for x in _DATA["styles"]]
STYLE_SYNONYMS = {NAME[k]: ", ".join(x["synonyms"]) for k, x in _TEXTS.items()}   # altri nomi con cui chiederlo nel messaggio
BEFORE = {NAME[k]: x["earlier_name"] for k, x in _TEXTS.items() if "earlier_name" in x}   # resta come alias, per le chat salvate
BACK_TO_LORA = {NAME[x["id"]] for x in _DATA["styles"] if x.get("back_to_lora")}   # tengono anche l'alias che avevano su FLUX.3
STYLE_FONTS = {NAME[x["id"]]: x["fonts"] for x in _DATA["styles"]}   # tag per i caratteri di Lettering


def _voices(list_):
    """Id di stili o voci di llama-swap -> nomi; il «!» in fondo segna il consigliato."""
    return [NAME.get(x.rstrip("!"), x.rstrip("!")) + ("!" if x.endswith("!") else "") for x in list_]


def _file_lora(list_):
    """I nomi dei file di un elenco di LoRA «file:forza+file:forza» (vuoto = stile col solo prompt)."""
    return [f.split(":")[0] for f in list_.split("+") if f.strip()]


# Famiglia di ogni voce base degli stili: parti del nome
# dei modelli su cui le LoRA di quella voce funzionano. Se il modello scelto nella chat è della famiglia, lo strumento
# applica lo stile su quel modello; altrimenti passa alla voce dello stile e lo dice nella riga di stato.
STYLE_FAMILIES = {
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
ENTRY_LORA = {
    "img-moss-image": "@@LORA_MOSS4@@:1.0",   # la LoRA a 4 passi: file diverso sulle due macchine
    # prima la 4.6: il nome della 4 è contenuto nel suo e vale la prima voce che corrisponde
    "img-ideogram-4.6": "ideogram_4_turbotime_v1.safetensors:1.0",
    "img-minimax-h3-2steps": "minimax_h3_pdmd_2nfe_comfyui.safetensors:1.0",
    "img-wai-illustrious": "dmd2_sdxl_4step_lora_fp16.safetensors:1.0",
    "img-raehoshi": "dmd2_sdxl_4step_lora_fp16.safetensors:1.0",
    "img-one-obsession": "dmd2_sdxl_4step_lora_fp16.safetensors:1.0",
    "img-nova-comic": "dmd2_sdxl_4step_lora_fp16.safetensors:1.0",
    "img-sdxl-base": "dmd2_sdxl_4step_lora_fp16.safetensors:1.0",
    "img-sd15": "lcm_lora_sd15.safetensors:1.0",
    "img-krea2": "krea2_turbo_2passi_comfyui.safetensors:1.0",
}
# Parole fisse in testa al prompt delle voci nuove (chiave come LORA_VOCI): i tag di qualità consigliati dalla scheda.
VOICE_PROMPT = {
    "img-raehoshi": "masterpiece, best quality, absurdres",
}
# area fissa dei modelli SDXL (768×768), SD 1.5 e Iris, e degli stili che li usano
FIXED_SIZES = ", ".join([
    "LUSTIFY=768x768", "RealVisXL=768x768", "Iris=1024x1024", "WAI v17=768x768", "Raehoshi XL=768x768", "One Obsession XL=768x768",
    "Nova Comic XL=768x768", "RealArchvis=768x768", "SDXL 1.0 base=768x768", "DreamShaper XL=768x768", "SD 1.5=512x512"] + [
    f"{NAME[x['id']]}={x['area']}" for x in _DATA["styles"] if "area" in x])


# ---- menu delle immagini di Open WebUI: Gruppi per uso («cosa vuoi fare»), doppioni ammessi (ogni modello e ogni stile compare almeno una
# volta), il consigliato del gruppo segnato «!» va per primo con ✅, gli altri dal più rapido al più lento
DEFAULT = "img-flux3-klein"


# Un simbolo per modello (carattere singolo, emoji di serie senza selettore di variante: gli alias viaggiano negli indirizzi); nei nomi
# degli stili «Nome · <simbolo del modello><🧬 LoRA | 💬 solo istruzioni> · tempo».
SYMBOLS = {
    "img-flux2-klein-4b": "🐇", "img-flux2-klein-9b": "🎨", "img-flux3-klein": "🌈", "img-mage-flow-turbo": "🔮",
    "img-realvisxl-v5-lightning": "📸", "img-z-image-turbo": "📷", "img-beyond-reality": "🌅",
    "img-minimax-h3-image": "🧷", "img-minimax-h3-2steps": "🧩", "img-qwen-image-2.1-turbo": "🏆",
    "img-anima-turbo": "🌸", "img-anima-turbo-12b": "🌷", "img-wai-illustrious": "🍡", "img-raehoshi": "🌠",
    "img-one-obsession": "📼", "img-iris-3b-turbo": "🪻", "img-ernie-image-turbo": "📰", "img-lustify-endgame": "🔞",
    "img-z-image-turbo-nsfw": "🔓", "img-moss-image": "🌿", "img-ming-image": "🪧", "img-ideogram-4.6": "🔤",
    "img-sdxl-base": "🧱", "img-dreamshaper-xl": "💭", "img-sd15": "🦕", "img-nova-comic": "💥", "img-realarchvis": "🏢", "img-juggernaut": "🦏", "img-krea2": "🏁", "img-fibo2": "🎀",
    # voci che ha una sola macchina
    "img-one-obsession-anima": "🍥", "img-qwen-image-2.1-texfix": "🥇", "img-zenith": "👤", "img-mage-flow-edit": "🪄",
}
LORA_MARK, PROMPT_MARK = "🧬", "💬"
assert len(set(SYMBOLS.values())) == len(SYMBOLS), "⟦messages.duplicate_symbol⟧"
assert not ({LORA_MARK, PROMPT_MARK} & set(SYMBOLS.values()))

# gruppi del menu: id e voci in styles.json
_GROUP_NAMES = {
    "images-general": "⟦groups.general⟧",
    "images-base": "⟦groups.base⟧",
    "images-photo": "⟦groups.photo⟧",
    "images-art": "⟦groups.art⟧",
    "images-ancient": "⟦groups.ancient⟧",
    "images-renaissance": "⟦groups.renaissance⟧",
    "images-modern": "⟦groups.modern⟧",
    "images-world": "⟦groups.world⟧",
    "images-materials": "⟦groups.materials⟧",
    "images-unusual": "⟦groups.unusual⟧",
    "images-anime": "⟦groups.anime⟧",
    "images-comics": "⟦groups.comics⟧",
    "images-cartoons": "⟦groups.cartoons⟧",
    "images-lettering": "⟦groups.letterings⟧",
    "images-pixel": "⟦groups.pixel⟧",
    "images-edits": "⟦groups.edits⟧",
    "images-explicit": "⟦groups.explicit⟧",
}
GROUPS = [(g["id"], _GROUP_NAMES[g["id"]], _voices(g["entries"])) for g in _DATA["groups"]]
NOT_IN_MENU = {"img-mage-flow-edit"}         # voci che restano fuori dal menu (solo modifiche)

# esempi: voce o stile -> (frase per il menu, prompt inglese per la miniatura; "" = nessuna miniatura)
_ANIME = "1girl, short black hair, school uniform, cherry blossoms, wind, smiling, looking at viewer"
_POSTER = 'a vintage travel poster with the big title "VISIT GENOVA" and a lighthouse by the sea, flat colors'
EXAMPLES = {
    "img-qwen-image-2.1-turbo": ("⟦examples.img_qwen_image_2_1_turbo⟧",
        'a cozy Italian cafe at dusk with a hand-painted sign reading "CAFFE ROMA", people at outdoor tables, warm light'),
    "img-krea2": ("⟦examples.img_krea2⟧",
        'a cozy Italian cafe at dusk with a hand-painted sign reading "CAFFE ROMA", people at outdoor tables, warm light'),
    "img-fibo2": ("⟦examples.img_fibo2⟧",
        'a cozy Italian cafe at dusk with a hand-painted sign reading "CAFFE ROMA", people at outdoor tables, warm light'),
    "img-qwen-image-2.1-texfix": ("⟦examples.img_qwen_image_2_1_texfix⟧",
        'a cozy Italian cafe at dusk with a hand-painted sign reading "CAFFE ROMA", people at outdoor tables, warm light'),
    "img-flux2-klein-4b": ("⟦examples.img_flux2_klein_4b⟧",
        "a red bicycle leaning against a colorful wall in a Mediterranean village, sunny day"),
    "img-mage-flow-turbo": ("⟦examples.img_mage_flow_turbo⟧",
        'a blue robot watering plants on a balcony, a small wooden sign that says "GARDEN"'),
    "img-z-image-turbo": ("⟦examples.img_z_image_turbo⟧",
        "photo of a young woman laughing in a sunlit market in Naples, natural light, 35mm"),
    "img-flux2-klein-9b": ("⟦examples.img_flux2_klein_9b⟧",
        "a fox in a snowy forest at dawn, highly detailed fur, soft light"),
    "img-iris-3b-turbo": ("⟦examples.img_iris_3b_turbo⟧",
        "a hot air balloon over Tuscan hills at sunrise"),
    "img-zenith": ("⟦examples.img_zenith⟧",
        "portrait of an elderly fisherman with a white beard, wool cap, harbor background"),
    "img-realvisxl-v5-lightning": ("⟦examples.img_realvisxl_v5_lightning⟧",
        "photo of a golden retriever running on a beach, splashing water"),
    "img-juggernaut": ("⟦examples.img_juggernaut⟧",
        "cinematic film still of a woman in her thirties driving alone at night, her face lit by the green glow of the dashboard and passing orange streetlights, seen from the passenger seat"),
    "img-realarchvis": ("⟦examples.img_realarchvis⟧",
        "modern minimalist living room with large windows over the sea, wooden floor, golden hour"),
    "img-moss-image": ("⟦examples.img_moss_image⟧",
        _POSTER),
    "img-anima-turbo-12b": ("⟦examples.img_anima_turbo_12b⟧",
        _ANIME),
    "img-one-obsession-anima": ("⟦examples.img_one_obsession_anima⟧",
        _ANIME),
    "img-anima-turbo": ("⟦examples.img_anima_turbo⟧",
        _ANIME),
    "img-wai-illustrious": ("⟦examples.img_wai_illustrious⟧",
        _ANIME),
    "img-one-obsession": ("⟦examples.img_one_obsession⟧",
        _ANIME),
    "img-nova-comic": ("⟦examples.img_nova_comic⟧",
        "a detective in a trench coat on a rainy city street at night, comic book illustration"),
    "img-beyond-reality": ("⟦examples.img_beyond_reality⟧",
        "portrait of an elderly fisherman mending nets on a wooden pier at golden hour"),
    "img-raehoshi": ("⟦examples.img_raehoshi⟧",
        _ANIME),
    "img-ernie-image-turbo": ("⟦examples.img_ernie_image_turbo⟧",
        "a four-panel comic strip about a cat who wants pizza, with speech bubbles"),
    "img-ideogram-4.6": ("⟦examples.img_ideogram_4_6⟧",
        'a minimalist logo for a bakery called "PANE & CO", wheat icon, flat vector, white background'),
    "img-ming-image": ("⟦examples.img_ming_image⟧",
        'an event poster for a jazz night titled "JAZZ AL PORTO", date "21 DICEMBRE", modern layout'),
    "img-minimax-h3-2steps": ("⟦examples.img_minimax_h3_2passi⟧",
        "a still life of lemons in a ceramic bowl on a wooden table, morning light"),
    "img-minimax-h3-image": ("⟦examples.img_minimax_h3_image⟧",
        "a still life of lemons in a ceramic bowl on a wooden table, morning light"),
    "img-z-image-turbo-nsfw": ("⟦examples.img_z_image_turbo_nsfw⟧",
        "photo of a smiling woman in her fifties wearing a blue raincoat and a wool scarf, holding an umbrella in a rainy Prague street, natural light"),
    "img-lustify-endgame": ("⟦examples.img_lustify_endgame⟧",
        "photo of a smiling woman in her fifties wearing a blue raincoat and a wool scarf, holding an umbrella in a rainy Prague street, natural light"),
    "img-flux3-klein": ("⟦examples.img_flux3_klein⟧",
        'a cozy Italian cafe at dusk with a hand-painted sign reading "CAFFE ROMA", people at outdoor tables, warm light'),
    "img-sdxl-base": ("⟦examples.img_sdxl_base⟧",
        "a cozy cafe terrace on a cobbled Italian street at dusk, a ginger cat asleep on a wooden chair, warm string lights"),
    "img-dreamshaper-xl": ("⟦examples.img_dreamshaper_xl⟧",
        "a cozy cafe terrace on a cobbled Italian street at dusk, a ginger cat asleep on a wooden chair, warm string lights"),
    "img-sd15": ("⟦examples.img_sd15⟧",
        "a cozy cafe terrace on a cobbled Italian street at dusk, a ginger cat asleep on a wooden chair, warm string lights"),
    **{NAME[x["id"]]: (_TEXTS[x["id"]]["example"], x["subject"]) for x in _DATA["styles"]},
}


# Generi. Una parola generica scritta dall'utente («stile manga», «un fumetto», «cartone animato») non basta a scegliere: lo strumento Images apre la
# finestra di scelta di Open WebUI con le voci del genere (la prima è la consigliata)
GENRES = dict(x.split("=") for x in "⟦genres.words⟧".split(";"))   # parola -> genere
GENRE_CHOICES = {g: _voices(x) for g, x in _DATA["genres"].items()}
# Parole che fanno chiedere solo con «stile» davanti («stile foto»): da sole sono la richiesta più comune («fammi una foto
# di…») e una domanda ogni volta darebbe fastidio.
ONLY_WITH_STYLE = "⟦genres.only_with_style⟧".split(";")


def genre_choices(present_entry, present_lora=None):
    """Valvola «generi» dello strumento Images (JSON): {"words": {parola: genere},
    "genres": {genere: [{"alias": nome del menu, "name": nome corto, "example": frase, "time": "30s"}, ...]}}."""
    present = {a for _, _, alias in image_groups(present_entry, present_lora) for a in alias}
    cons = _suggested()
    genres = {}
    for g, keys in GENRE_CHOICES.items():
        output = []
        for k in keys:
            alias = next((a for a in (menu_alias(k, k in cons), menu_alias(k)) if a in present), None)
            if alias:
                short = alias.rsplit(" · ", 1)[0].split(" - ")[0].replace("✅", "").strip()
                output.append({"alias": alias, "name": short, "example": EXAMPLES.get(k, ("", ""))[0],
                               "time": alias.rsplit(" · ", 1)[-1]})
        genres[g] = output
    return json.dumps({"words": GENRES, "only_with_style": ONLY_WITH_STYLE, "genres": genres},
                      ensure_ascii=False)


def _parts(alias):
    """(icona, nome corto, uso, tempo) da un alias «icona nome · uso · tempo»."""
    pieces = alias.split(" · ")
    icon, _, short = pieces[0].partition(" ")
    return icon, short, " · ".join(pieces[1:-1]), pieces[-1]


def style_alias(base, icon, short, time_, use):
    t = v(f"{base}·{short}", time_)
    return f"{icon} {short}" + (f" · {use}" if use else "") + f" · {t}"


def _style(short):
    return next(x for x in STYLES if x[2] == short)


# uso delle voci nel menu; gli alias inglesi di IMMAGINI[...][2] restano validi (entry_alias)
USE = {
    "img-flux2-klein-4b": "⟦uses.img_flux2_klein_4b⟧",
    "img-krea2": "⟦uses.img_krea2⟧",
    "img-fibo2": "⟦uses.img_fibo2⟧",
    "img-mage-flow-turbo": "⟦uses.img_mage_flow_turbo⟧",
    "img-realvisxl-v5-lightning": "⟦uses.img_realvisxl_v5_lightning⟧",
    "img-minimax-h3-image": "⟦uses.img_minimax_h3_image⟧",
    "img-z-image-turbo": "⟦uses.img_z_image_turbo⟧",
    "img-qwen-image-2.1-turbo": "⟦uses.img_qwen_image_2_1_turbo⟧",
    "img-flux2-klein-9b": "⟦uses.img_flux2_klein_9b⟧",
    "img-anima-turbo": "⟦uses.img_anima_turbo⟧",
    "img-iris-3b-turbo": "⟦uses.img_iris_3b_turbo⟧",
    "img-ernie-image-turbo": "⟦uses.img_ernie_image_turbo⟧",
    "img-lustify-endgame": "⟦uses.img_lustify_endgame⟧",
    "img-z-image-turbo-nsfw": "⟦uses.img_z_image_turbo_nsfw⟧",
    "img-mage-flow-edit": "⟦uses.img_mage_flow_edit⟧",
    "img-anima-turbo-12b": "⟦uses.img_anima_turbo_12b⟧",
    "img-wai-illustrious": "⟦uses.img_wai_illustrious⟧",
    "img-raehoshi": "⟦uses.img_raehoshi⟧",
    "img-one-obsession": "⟦uses.img_one_obsession⟧",
    "img-nova-comic": "⟦uses.img_nova_comic⟧",
    "img-beyond-reality": "⟦uses.img_beyond_reality⟧",
    "img-juggernaut": "⟦uses.img_juggernaut⟧",
    "img-one-obsession-anima": "⟦uses.img_one_obsession_anima⟧",
    "img-moss-image": "⟦uses.img_moss_image⟧",
    "img-ming-image": "⟦uses.img_ming_image⟧",
    "img-ideogram-4.6": "⟦uses.img_ideogram_4_6⟧",
    "img-minimax-h3-2steps": "⟦uses.img_minimax_h3_2passi⟧",
    "img-qwen-image-2.1-texfix": "⟦uses.img_qwen_image_2_1_texfix⟧",
    "img-zenith": "⟦uses.img_zenith⟧",
    "img-flux3-klein": "⟦uses.img_flux3_klein⟧",
    "img-sdxl-base": "⟦uses.img_sdxl_base⟧",
    "img-dreamshaper-xl": "⟦uses.img_dreamshaper_xl⟧",
    "img-sd15": "⟦uses.img_sd15⟧",
    "img-realarchvis": "⟦uses.img_realarchvis⟧",
}


def menu_alias(key, suggested=False, translated=True, old=False):
    """Nome nel menu D2 di una voce di immagini o di uno stile (nome corto). voci col simbolo del modello
    (SIMBOLI), stili «Nome · <simbolo del modello><🧬|💬> · tempo»; vecchio=True = il nome di una versione precedente (icona di
    prima, stili «🖌 Nome · tempo»), che resta come alias per le chat salvate."""
    mark = " ✅" if suggested else ""
    if key in IMAGES:
        icon, short, use, t = _parts(IMAGES[key][2])
        if not old:
            icon = SYMBOLS.get(key, icon)
        if translated:
            use = USE.get(key, use)
        return f"{icon} {short}{mark}" + (f" - {use}" if use else "") + f" · {t}"
    b, _, short, time_, _, file, *_ = _style(key)
    t = v(f'{b}·{short}', time_)
    if old:
        return f"🖌 {short}{mark} · {t}"
    return f"{short}{mark} · {SYMBOLS.get(b, '🖌')}{LORA_MARK if file else PROMPT_MARK} · {t}"


def _suggested():
    return {x[:-1] for _, _, entries in GROUPS for x in entries if x.endswith("!")}


# altri id validi per la stessa voce (chiamate dall'API o chat copiate da un'altra macchina)
EXTRA_ALIASES = {"img-raehoshi": ["img-raehoshi-illust"]}
# icona di prima delle voci cambiate, per gli alias delle chat salvate
EARLIER_ICONS = {"img-flux2-klein-4b": "⭐", "img-minimax-h3-image": "🧩", "img-iris-3b-turbo": "🔬",
                  "img-lustify-endgame": "🔞", "img-z-image-turbo-nsfw": "🔞"}


def entry_alias(entry):
    """Tutti gli alias di una voce di immagini: quello di prima, quelli degli stili e i nomi del menu D2 (con ✅ se serve)."""
    cons = _suggested()
    styles = [x for x in STYLES if x[0] == entry]
    alias = [IMAGES[entry][2]] + [style_alias(b, i, c, t, u) for b, i, c, t, u, *_ in styles]
    if entry not in NOT_IN_MENU:
        alias.append(menu_alias(entry))
        if entry in cons:
            alias.append(menu_alias(entry, True))
        for c in ((False, True) if entry in cons else (False,)):  # i nomi inglesi di prima
            if menu_alias(entry, c, False) not in alias:
                alias.append(menu_alias(entry, c, False))
    alias += EXTRA_ALIASES.get(entry, [])
    if entry in EARLIER_ICONS:
        icon = IMAGES[entry][2].split(" ", 1)[0]
        alias += [EARLIER_ICONS[entry] + a[len(icon):] for a in list(alias) if a.startswith(icon + " ")]
    for x in styles:
        alias.append(menu_alias(x[2]))
        if x[2] in cons:
            alias.append(menu_alias(x[2], True))
    # i nomi di prima (icona di prima, «🖌 Nome») restano validi per le chat salvate
    for k in ([entry] if entry not in NOT_IN_MENU else []) + [x[2] for x in styles]:
        for c in (False, True):
            a = menu_alias(k, c, old=True)
            if a not in alias:
                alias.append(a)
    # gli stessi nomi degli stili rinominati con il nome di prima (tempo compreso)
    for x in styles:
        before = BEFORE.get(x[2])
        if before:
            alias += [a.replace(x[2], before, 1) for a in (style_alias(*x[:5]), *(menu_alias(x[2], c, old=w)
                      for c in (False, True) for w in (False, True)))]
    # gli stili tornati alla LoRA tengono i nomi che avevano su FLUX.3 («Van Gogh · 🌈💬 · 1m30»)
    for x in styles:
        before = BEFORE.get(x[2], x[2])
        if x[2] in BACK_TO_LORA:
            b = "img-flux3-klein"
            t = v(f"{b}·{x[2]}", "40s")
            for name in dict.fromkeys((x[2], before)):
                alias += [f"{x[1]} {name} · {x[4]} · {t}"] + [f"{p}{name}{c} · {m}{t}" for c in ("", " ✅")
                          for p, m in (("", f"{SYMBOLS[b]}{PROMPT_MARK} · "), ("🖌 ", ""))]
    return list(dict.fromkeys(alias))


def _seconds(alias):
    m = re.search(r"(?:(\d+)m(\d*))|(\d+)s$", alias.rsplit(" · ", 1)[-1])
    if not m:
        return 1e9
    return int(m.group(3)) if m.group(3) else int(m.group(1)) * 60 + int(m.group(2) or 0)


def _alphabetic(alias):
    """Chiave alfabetica di un nome del menu: il nome prima di « · », senza accenti né maiuscole («Shōjo» = «shojo»)."""
    import unicodedata
    name = alias.split(" · ")[0]
    return "".join(c for c in unicodedata.normalize("NFKD", name) if not unicodedata.combining(c)).casefold()


def _is_model(alias):
    """Vero per i nomi del menu dei modelli («🌈 FLUX.3 klein - …»), falso per gli stili («Van Gogh · 🌈💬 · 1m30»)."""
    return any(alias == menu_alias(k) or alias == menu_alias(k, True) for k in IMAGES)


def image_groups(present_entry, present_lora=None):
    """[(id, nome, [nomi del menu, ...]), ...] per connections.py: solo voci in config e stili con i file LoRA;
    il consigliato per primo, gli altri dal più rapido al più lento."""
    def present(x):
        if x in IMAGES:
            return present_entry(x)
        b, *_, file, _, _ = _style(x)
        return present_entry(b) and (present_lora is None or all(f in present_lora for f in _file_lora(file)))

    output, seen = [], set()
    for gid, name, entries in GROUPS:
        first, others = [], []
        for x in entries:
            cons = x.endswith("!")
            x = x.rstrip("!")
            assert x in IMAGES or any(s[2] == x for s in STYLES), f"⟦messages.unknown_entry_style_gruppi|x=x⟧"
            seen.add(x)
            if present(x):
                (first if cons else others).append(menu_alias(x, cons))
        # il consigliato per
        # primo, poi i modelli dal più rapido al più lento, poi gli stili in ordine alfabetico (senza accenti e maiuscole)
        models = [a for a in others if _is_model(a)]
        styles = [a for a in others if not _is_model(a)]
        alias = first + sorted(models, key=_seconds) + sorted(styles, key=_alphabetic)
        if alias:
            output.append((gid, name, alias))
    forgotten = [k for k in IMAGES if k not in seen and k not in NOT_IN_MENU] + \
                  [x[2] for x in STYLES if x[2] not in seen]
    assert not forgotten, f"⟦messages.image_entries_without_group_gruppi|forgotten=forgotten⟧"
    return output


def fixed_steps():
    """Valvola fixed_steps: le voci con una LoRA fatta per pochi passi, per nome e per simbolo (così valgono anche i loro stili)."""
    return ", ".join(x for k in ENTRY_LORA if k in IMAGES for x in (IMAGES[k][2].split(" · ")[0].split(" ", 1)[1], "· " + SYMBOLS[k]))


def image_valves(present=None):
    """Valvole model_lora, model_prompt e fixed_sizes dello strumento Images per gli stili e le voci nuove.
    presenti: insieme dei file LoRA che ci sono (None = tutti); gli stili senza file vengono saltati."""
    lora, prompt = [], []
    for b, i, c, t, u, file, words, _ in STYLES:
        if present is not None and any(f not in present for f in _file_lora(file)):
            continue
        lora.append(f"{c}={file}")   # anche vuota: lo stile col solo prompt non prende le LoRA di un altro
        if words:
            prompt.append(f"{c}={words}")
        before = BEFORE.get(c)   # alias di prima che non contengono il nome nuovo («Distopia alla Beksinski»)
        if before and c.lower() not in before.lower():
            lora.append(f"{before}={file}")
            if words:
                prompt.append(f"{before}={words}")
    # lo strumento usa la prima chiave contenuta nell'alias: le più lunghe prima («Acquerello FLUX.3» prima di «Acquerello»)
    lora.sort(key=lambda x: -len(x.split("=", 1)[0]))
    prompt.sort(key=lambda x: -len(x.split("=", 1)[0]))
    for entry, file in ENTRY_LORA.items():
        lora.append(f"{IMAGES[entry][2].split(' · ')[0].split(' ', 1)[1]}={file}")
    for entry, words in VOICE_PROMPT.items():
        prompt.append(f"{IMAGES[entry][2].split(' · ')[0].split(' ', 1)[1]}={words}")
    styles = [f"{c}={menu_alias(c)}|{file}|{words}|{STYLE_FAMILIES.get(b, '')}{'' if file else {'img-flux3-klein': ', Fibo 2.0', 'img-fibo2': ', FLUX.3 klein'}.get(b, '')}|{STYLE_SYNONYMS.get(c, '')}"
             for b, i, c, t, u, file, words, _ in _present_styles(present)]
    return {"model_lora": ", ".join(lora), "model_prompt": "; ".join(prompt), "fixed_sizes": FIXED_SIZES,
            "styles": "; ".join(styles), "genres": genre_choices(_entry_in_config, present)}


def _entry_in_config(entry):
    """Vero se la voce di immagini è nella config di llama-swap (genera-config.py salta quelle senza file)."""
    try:
        conf = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "@@CATALOG_CONFIG@@"), encoding="utf-8").read()
    except OSError:
        return True
    return re.search(rf"^  {re.escape(entry)}:$", conf, re.M) is not None


def _present_styles(present=None):
    return [x for x in STYLES if present is None or all(f in present for f in _file_lora(x[5]))]


def style_options(present=None):
    """Voci del menu «🖌 Stile» dello strumento Images (UserValves): «Nome · uso», nell'ordine di STILI
    (per voce base). Le mette owui/icons.py nel file dello strumento."""
    return [f"{c} · {u}" for b, i, c, t, u, *_ in _present_styles(present)]

# ---- Music: LoRA del menu «🎸 Stile»: Adapter di ace-server in models/music/adapters, uno per cartella PEFT (adapter_model.safetensors +
# adapter_config.json: senza il config ace-server prende alpha = rango e la LoRA suona a metà forza)
MUSIC_STYLES = [
    ("⟦music_styles.pop⟧", "⟦music_styles.pop_use⟧", {"2b": ("pop-2b", 1), "xl": ("pop-xl", 1)}, "roti-p0pp4"),
    ("⟦music_styles.rock⟧", "⟦music_styles.rock_use⟧", {"2b": ("rock-2b", 1), "xl": ("rock-xl", 1)}, "roti-r0kkk"),
    ("⟦music_styles.jazz⟧", "⟦music_styles.jazz_use⟧", {"2b": ("jazz-2b", 1), "xl": ("jazz-xl", 1)}, "roti-j4zzz"),
    ("⟦music_styles.hip_hop⟧", "⟦music_styles.hip_hop_use⟧", {"2b": ("hip_hop-2b", 1), "xl": ("hip_hop-xl", 1)}, "roti-h1php0p"),
    ("⟦music_styles.edm⟧", "⟦music_styles.edm_use⟧", {"2b": ("edm-2b", 1), "xl": ("edm-xl", 1)}, "roti-3dmm"),
    ("⟦music_styles.lo_fi⟧", "⟦music_styles.lo_fi_use⟧", {"2b": ("lo_fi-2b", 1), "xl": ("lo_fi-xl", 1)}, "roti-l0f1y"),
    ("⟦music_styles.metal⟧", "⟦music_styles.metal_use⟧", {"2b": ("metal-2b", 1), "xl": ("metal-xl", 1)}, "roti-m3t4al"),
    ("⟦music_styles.folk⟧", "⟦music_styles.folk_use⟧", {"2b": ("folk-2b", 1), "xl": ("folk-xl", 1)}, "roti-f0lkk"),
    ("⟦music_styles.funk⟧", "⟦music_styles.funk_use⟧", {"2b": ("funk-2b", 1), "xl": ("funk-xl", 1)}, "roti-funkk"),
    ("⟦music_styles.synthwave⟧", "⟦music_styles.synthwave_use⟧", {"2b": ("synthwave-2b", 1), "xl": ("synthwave-xl", 1)}, "roti-s1nthwv"),
    ("⟦music_styles.ambient⟧", "⟦music_styles.ambient_use⟧", {"2b": ("ambient-2b", 0.7), "xl": ("ambient-xl", 1)}, "roti-4mbnt"),
    ("⟦music_styles.r_b⟧", "⟦music_styles.r_b_use⟧", {"2b": ("r_b-2b", 1), "xl": ("r_b-xl", 1)}, "roti-rrnbb"),
    # gli altri 28 generi di ryanontheinside (nomi
    # italiani; forza 1, tranne sei 2B a quella consigliata nei loro metadata, come Ambient) e i 4 generi in più
    # Eurobeat (2B tarn59 convertito, XL s_toast), Minimal techno (XL, 0.85), Naija (2B base), Capodanno cinese.
    ("⟦music_styles.acoustic⟧", "⟦music_styles.acoustic_use⟧", {"2b": ("acoustic-2b", 1), "xl": ("acoustic-xl", 1)}, "roti-4custic"),
    ("⟦music_styles.alternative⟧", "⟦music_styles.alternative_use⟧", {"2b": ("alternative-2b", 1), "xl": ("alternative-xl", 1)}, "roti-4ltrntv"),
    ("⟦music_styles.alternative_rock⟧", "⟦music_styles.alternative_rock_use⟧", {"2b": ("alternative_rock-2b", 1), "xl": ("alternative_rock-xl", 1)}, "roti-4lt-r0kk"),
    ("⟦music_styles.deep_house⟧", "⟦music_styles.deep_house_use⟧", {"2b": ("deep_house-2b", 1), "xl": ("deep_house-xl", 1)}, "roti-d33ph0us"),
    ("⟦music_styles.dream_pop⟧", "⟦music_styles.dream_pop_use⟧", {"2b": ("dream_pop-2b", 1), "xl": ("dream_pop-xl", 1)}, "roti-drmp0p"),
    ("⟦music_styles.dubstep⟧", "⟦music_styles.dubstep_use⟧", {"2b": ("dubstep-2b", 0.7), "xl": ("dubstep-xl", 1)}, "roti-dubst3pp"),
    ("⟦music_styles.electronic⟧", "⟦music_styles.electronic_use⟧", {"2b": ("electronic-2b", 1), "xl": ("electronic-xl", 1)}, "roti-3l3ktr0n"),
    ("⟦music_styles.electropop⟧", "⟦music_styles.electropop_use⟧", {"2b": ("electropop-2b", 1), "xl": ("electropop-xl", 1)}, "roti-3l3ktrp0p"),
    ("⟦music_styles.emo⟧", "⟦music_styles.emo_use⟧", {"2b": ("emo-2b", 0.5), "xl": ("emo-xl", 1)}, "roti-em00"),
    ("⟦music_styles.experimental⟧", "⟦music_styles.experimental_use⟧", {"2b": ("experimental-2b", 1), "xl": ("experimental-xl", 1)}, "roti-3xpr1mtl"),
    ("⟦music_styles.future_bass⟧", "⟦music_styles.future_bass_use⟧", {"2b": ("future_bass-2b", 0.7), "xl": ("future_bass-xl", 1)}, "roti-fbass"),
    ("⟦music_styles.grunge⟧", "⟦music_styles.grunge_use⟧", {"2b": ("grunge-2b", 1), "xl": ("grunge-xl", 1)}, "roti-grungg"),
    ("⟦music_styles.house⟧", "⟦music_styles.house_use⟧", {"2b": ("house-2b", 1), "xl": ("house-xl", 1)}, "roti-h0us3"),
    ("⟦music_styles.indie⟧", "⟦music_styles.indie_use⟧", {"2b": ("indie-2b", 1), "xl": ("indie-xl", 1)}, "roti-1nd33"),
    ("⟦music_styles.indie_rock⟧", "⟦music_styles.indie_rock_use⟧", {"2b": ("indie_rock-2b", 0.7), "xl": ("indie_rock-xl", 1)}, "roti-1ndr0k"),
    ("⟦music_styles.industrial⟧", "⟦music_styles.industrial_use⟧", {"2b": ("industrial-2b", 1), "xl": ("industrial-xl", 1)}, "roti-1ndstrl"),
    ("⟦music_styles.j_pop⟧", "⟦music_styles.j_pop_use⟧", {"2b": ("j_pop-2b", 1), "xl": ("j_pop-xl", 1)}, "roti-jp0pp"),
    ("⟦music_styles.metalcore⟧", "⟦music_styles.metalcore_use⟧", {"2b": ("metalcore-2b", 1), "xl": ("metalcore-xl", 1)}, "roti-mtcrr"),
    ("⟦music_styles.phonk⟧", "⟦music_styles.phonk_use⟧", {"2b": ("phonk-2b", 1), "xl": ("phonk-xl", 1)}, "roti-ph0nkk"),
    ("⟦music_styles.post_punk⟧", "⟦music_styles.post_punk_use⟧", {"2b": ("post_punk-2b", 1), "xl": ("post_punk-xl", 1)}, "roti-p0stpnk"),
    ("⟦music_styles.prog_rock⟧", "⟦music_styles.prog_rock_use⟧", {"2b": ("progressive_rock-2b", 1), "xl": ("progressive_rock-xl", 1)}, "roti-prgr0k"),
    ("⟦music_styles.rock_psychedelic⟧", "⟦music_styles.rock_psychedelic_use⟧", {"2b": ("psychedelic_rock-2b", 1), "xl": ("psychedelic_rock-xl", 1)}, "roti-psych-r0kk"),
    ("⟦music_styles.punk⟧", "⟦music_styles.punk_use⟧", {"2b": ("punk-2b", 0.5), "xl": ("punk-xl", 1)}, "roti-punkkk"),
    ("⟦music_styles.rap⟧", "⟦music_styles.rap_use⟧", {"2b": ("rap-2b", 1), "xl": ("rap-xl", 1)}, "roti-r4pz"),
    ("⟦music_styles.shoegaze⟧", "⟦music_styles.shoegaze_use⟧", {"2b": ("shoegaze-2b", 1), "xl": ("shoegaze-xl", 1)}, "roti-sh0gz"),
    ("⟦music_styles.synth_pop⟧", "⟦music_styles.synth_pop_use⟧", {"2b": ("synth_pop-2b", 0.3), "xl": ("synth_pop-xl", 1)}, "roti-s1nthp0p"),
    ("⟦music_styles.techno⟧", "⟦music_styles.techno_use⟧", {"2b": ("techno-2b", 1), "xl": ("techno-xl", 1)}, "roti-t3kn0"),
    ("⟦music_styles.trap⟧", "⟦music_styles.trap_use⟧", {"2b": ("trap-2b", 1), "xl": ("trap-xl", 1)}, "roti-tr4ph0p"),
    ("⟦music_styles.eurobeat⟧", "⟦music_styles.eurobeat_use⟧", {"2b": ("eurobeat-2b", 1)}, "Eurobeats"),
    ("⟦music_styles.eurobeat_xl⟧", "⟦music_styles.eurobeat_xl_use⟧", {"xl": ("eurobeat-xl.safetensors", 0.8)}, "in1tial_dl0r4"),
    ("⟦music_styles.minimal_techno⟧", "⟦music_styles.minimal_techno_use⟧", {"xl": ("minimal-techno-xl", 0.85)}, ""),
    ("⟦music_styles.naija⟧", "⟦music_styles.naija_use⟧", {"2b-base": ("naija-2b", 1)}, "afroNaijaOldaStyle,"),
    ("⟦music_styles.new_year_chinese⟧", "⟦music_styles.new_year_chinese_use⟧", {"2b": ("capodanno-cinese-2b", 1)}, ""),
    # 
    # Blues e Reggae = DoRA di ryanontheinside convertite in LoKr (file singoli, variante base 2B); Country SENZA LoRA (né con
    # la LoRA né senza suonava country): solo una descrizione tradizionale in testa al prompt
    ("⟦music_styles.blues⟧", "⟦music_styles.blues_use⟧", {"2b-base": ("blues-2b-base.safetensors", 1.1)}, "blues"),
    ("⟦music_styles.reggae⟧", "⟦music_styles.reggae_use⟧", {"2b-base": ("reggae-2b-base.safetensors", 1.0)}, "reggae"),
    ("⟦music_styles.country⟧", "⟦music_styles.country_use⟧", {}, "Traditional Nashville country song, 1970s honky-tonk style, banjo picking, crying pedal "
     "steel guitar, fiddle fills, acoustic guitar boom-chicka strumming, upright bass, brushed train-beat drums, Southern twang, storytelling"),
    # Si applica uno stile solo, quindi non ci sono i modificatori: fuori dal menu i 28 cursori di concetto di Xanthius (Più aggressivo/delicato, energico/calmo, voce
    # maschile/femminile, coro/solista, morbida/proiettata, parlato/cantato, digitale/acustico, studio/lo-fi, stereo largo/stretto,
    # più allegro, ballabile, veloce, batteria, bassi, voce profonda, matura, vicina, più riverbero, vecchia radio). Restano i generi.
]


def _present_music_styles(present=None):
    output = []
    for name, use, versions, words in MUSIC_STYLES:
        kept = {f: x for f, x in versions.items() if present is None or x[0] in present}
        if kept or not versions:   # uno stile senza LoRA (Country) c'è sempre
            output.append((name, use, kept, words))
    return output


def music_style_valve(present=None):
    """Valvola stili_musica dello strumento Music: 'Nome=famiglia:adapter:scala+…|parole; …' (solo adapter presenti)."""
    return "; ".join(f"{name}=" + "+".join(f"{f}:{a}:{s:g}" for f, (a, s) in versions.items()) + f"|{words}"
                     for name, use, versions, words in _present_music_styles(present))


def music_style_options(present=None):
    """Voci del menu «🎸 Stile» (UserValves di Music), «Nome · uso»: le mette owui/icons.py nel file dello strumento."""
    return [f"{name} · {use}" for name, use, _, _ in _present_music_styles(present)]


OTHERS = {
    # aiutanti piccoli degli strumenti di immagini e di 🧰 Auto tools
    "gemma-4-e4b": ("💧 Gemma 4 E4B", "Small helper of the image tools and Auto tools (Google, 4B effective, reads images): picks the menu entries to offer, switches tools on, checks the text written in images.", None),
    "qwen3-vl-4b": ("👁 Qwen3-VL 4B", "Small helper of the image tools (Qwen3-VL 4B Instruct, the same file as the FLUX.3 text encoder, plus its projector): finds the parts to label in Lettering.", None),
    "gemma-4-e2b": ("💧 Gemma 4 E2B · tasks", "Writes chat titles, tags, follow-ups and search queries for Open WebUI, in Italian, without thinking (not a chat model)", None),
    "embeddinggemma-2": ("🧮 EmbeddingGemma 2", "Embeddings for Open WebUI's Knowledge and document search (llama.cpp, not a chat model)", None),
    "img-retouch": ("🩹 Fix faces and hands (YOLOv8 + RealVisXL)", "Repairs faces and hands in photos with an SDXL inpaint of each detected area; called by fix_faces of the Retouch tool", None),
    "img-upscale": ("🔍 Upscale x4 (MoSR/ESRGAN)", "Enlarges an image without redrawing it; called by upscale_image of the Retouch tool", None),
    "img-background": ("✂️ Remove background (BiRefNet lite)", "Cuts out the subject and makes the background transparent; called by remove_background of the Retouch tool", None),
    "svg-unlimited": ("📐 Unlimited-SVG", "Turns an image (logo, icon, diagram, chart) into SVG code (Baidu, MIT); called by image_to_svg of the Retouch tool", None),
    "img-seedvr2": ("🔬 Fine upscale x2 and x4 (Kandinsky ImageSR 2.0)", "Upscales x2 or x4 redrawing fine detail (skin, hair, textures), several minutes; called by upscale_image (quality fine) of the Retouch tool", None),
    "audio-sa3-music": ("🎹 Stable Audio 3 small · music", "Instrumental tracks and loops without vocals, up to 120 s (Sounds tool)", None),
    "audio-sa3-sfx": ("💥 Stable Audio 3 small · effects", "Sound effects and ambiences, up to 120 s (Sounds tool)", None),
    "audio-sa3-medium": ("🎹 Stable Audio 3 medium · music", "Instrumental music (1.5B, better than small, slower), up to 120 s (Sounds tool)", None),
    "audio-magenta-rt3": ("🎷 Magenta RealTime 3 · music", "Instrumental music 48 kHz stereo from a style description (Google DeepMind, CC-BY 4.0) (Sounds tool)", None),
    "audio-moss-sfx": ("💥 MOSS-SoundEffect v2 · effects", "Sound effects 48 kHz mono, up to 30 s, English prompts (OpenMOSS, Apache 2.0) (Sounds tool)", None),
    "audio-tracks": ("🎚 Demucs · separate tracks", "Vocals and instruments of a song (htdemucs, htdemucs_6s, htdemucs_ft); called by separate_tracks of the Remix tool", None),
    "audio-ace-music": ("🎤 ACE-Music V1 Flash · songs", "Songs with vocals from a style and lyrics (ACE-Music V1 Flash, audio.cpp) (Music tool, variant ace-music)", None),
}
