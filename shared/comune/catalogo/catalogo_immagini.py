"""Catalogo delle immagini: nomi, alias e descrizioni (in inglese, con icona) delle voci di llama-swap, stili, gruppi del menu, esempi e
parole dei messaggi. È lo stesso su ogni macchina: le voci e gli stili che mancano (nessuna voce nella configurazione, nessun file
LoRA) non compaiono nei menu. Gli stili sono in stili.json (modello, prompt, LoRA, gruppi) e stili_testi.json (nome, uso, descrizione,
esempio e sinonimi, nella lingua della macchina), legati dall'id. I tempi vengono da tempi.json; quelli non misurati qui hanno un «?"»."""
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
        print(f"⟦messaggi.attenzione_manca_gli_stili_con|dove=dove⟧", file=sys.stderr)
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


def _leggi(nome):
    return json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), nome), encoding="utf-8"))


_DATI, _TESTI = _leggi("stili.json"), _leggi("stili_testi.json")
assert [x["id"] for x in _DATI["stili"]] == list(_TESTI), "⟦messaggi.stili_json_e_stili_testi⟧"
NOME = {k: x["nome"] for k, x in _TESTI.items()}   # id -> nome nel menu
assert len({x.lower() for x in NOME.values()}) == len(NOME), "⟦messaggi.due_stili_con_lo_stesso⟧"

# stili: alias in più di una voce di llama-swap che c'è già: (voce, icona, nome nel menu = chiave per le valvole lora_modelli e
# prompt_modelli, tempo stimato, uso, LoRA "file:forza+file:forza", parole in testa al prompt, descrizione)
STILI = [(x["voce"], x["icona"], NOME[x["id"]], x["tempo"], _TESTI[x["id"]]["uso"], x["lora"], x["prompt"], _TESTI[x["id"]]["descrizione"])
         for x in _DATI["stili"]]
SINONIMI_STILI = {NOME[k]: ", ".join(x["sinonimi"]) for k, x in _TESTI.items()}   # altri nomi con cui chiederlo nel messaggio
PRIMA = {NOME[k]: x["nome_di_prima"] for k, x in _TESTI.items() if "nome_di_prima" in x}   # resta come alias, per le chat salvate
TORNATI_ALLA_LORA = {NOME[x["id"]] for x in _DATI["stili"] if x.get("tornato_alla_lora")}   # tengono anche l'alias che avevano su FLUX.3
CARATTERI_STILI = {NOME[x["id"]]: x["caratteri"] for x in _DATI["stili"]}   # tag per i caratteri di Lettering


def _voci(elenco):
    """Id di stili o voci di llama-swap -> nomi; il «!» in fondo segna il consigliato."""
    return [NOME.get(x.rstrip("!"), x.rstrip("!")) + ("!" if x.endswith("!") else "") for x in elenco]


def _file_lora(elenco):
    """I nomi dei file di un elenco di LoRA «file:forza+file:forza» (vuoto = stile col solo prompt)."""
    return [f.split(":")[0] for f in elenco.split("+") if f.strip()]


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
# area fissa dei modelli SDXL (768×768), SD 1.5 e Iris, e degli stili che li usano
DIMENSIONI_FISSE = ", ".join([
    "LUSTIFY=768x768", "RealVisXL=768x768", "Iris=1024x1024", "WAI v17=768x768", "Raehoshi XL=768x768", "One Obsession XL=768x768",
    "Nova Comic XL=768x768", "RealArchvis=768x768", "SDXL 1.0 base=768x768", "DreamShaper XL=768x768", "SD 1.5=512x512"] + [
    f"{NOME[x['id']]}={x['area']}" for x in _DATI["stili"] if "area" in x])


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
assert len(set(SIMBOLI.values())) == len(SIMBOLI), "⟦messaggi.simbolo_doppio⟧"
assert not ({SEGNO_LORA, SEGNO_PROMPT} & set(SIMBOLI.values()))

# gruppi del menu: id e voci in stili.json
_NOMI_GRUPPI = {
    "immagini-generali": "⟦gruppi.generali⟧",
    "immagini-base": "⟦gruppi.base⟧",
    "immagini-foto": "⟦gruppi.foto⟧",
    "immagini-arte": "⟦gruppi.arte⟧",
    "immagini-antico": "⟦gruppi.antico⟧",
    "immagini-rinascimento": "⟦gruppi.rinascimento⟧",
    "immagini-moderno": "⟦gruppi.moderno⟧",
    "immagini-mondo": "⟦gruppi.mondo⟧",
    "immagini-materiali": "⟦gruppi.materiali⟧",
    "immagini-insoliti": "⟦gruppi.insoliti⟧",
    "immagini-anime": "⟦gruppi.anime⟧",
    "immagini-fumetti": "⟦gruppi.fumetti⟧",
    "immagini-cartoni": "⟦gruppi.cartoni⟧",
    "immagini-scritte": "⟦gruppi.scritte⟧",
    "immagini-pixel": "⟦gruppi.pixel⟧",
    "immagini-modifiche": "⟦gruppi.modifiche⟧",
    "immagini-esplicite": "⟦gruppi.esplicite⟧",
}
GRUPPI = [(g["id"], _NOMI_GRUPPI[g["id"]], _voci(g["voci"])) for g in _DATI["gruppi"]]
NEL_MENU_NO = {"img-mage-flow-edit"}         # voci che restano fuori dal menu (solo modifiche)

# esempi: voce o stile -> (frase per il menu, prompt inglese per la miniatura; "" = nessuna miniatura)
_ANIME = "1girl, short black hair, school uniform, cherry blossoms, wind, smiling, looking at viewer"
_POSTER = 'a vintage travel poster with the big title "VISIT GENOVA" and a lighthouse by the sea, flat colors'
ESEMPI = {
    "img-qwen-image-2.1-turbo": ("⟦esempi.img_qwen_image_2_1_turbo⟧",
        'a cozy Italian cafe at dusk with a hand-painted sign reading "CAFFE ROMA", people at outdoor tables, warm light'),
    "img-krea2": ("⟦esempi.img_krea2⟧",
        'a cozy Italian cafe at dusk with a hand-painted sign reading "CAFFE ROMA", people at outdoor tables, warm light'),
    "img-fibo2": ("⟦esempi.img_fibo2⟧",
        'a cozy Italian cafe at dusk with a hand-painted sign reading "CAFFE ROMA", people at outdoor tables, warm light'),
    "img-qwen-image-2.1-texfix": ("⟦esempi.img_qwen_image_2_1_texfix⟧",
        'a cozy Italian cafe at dusk with a hand-painted sign reading "CAFFE ROMA", people at outdoor tables, warm light'),
    "img-flux2-klein-4b": ("⟦esempi.img_flux2_klein_4b⟧",
        "a red bicycle leaning against a colorful wall in a Mediterranean village, sunny day"),
    "img-mage-flow-turbo": ("⟦esempi.img_mage_flow_turbo⟧",
        'a blue robot watering plants on a balcony, a small wooden sign that says "GARDEN"'),
    "img-z-image-turbo": ("⟦esempi.img_z_image_turbo⟧",
        "photo of a young woman laughing in a sunlit market in Naples, natural light, 35mm"),
    "img-flux2-klein-9b": ("⟦esempi.img_flux2_klein_9b⟧",
        "a fox in a snowy forest at dawn, highly detailed fur, soft light"),
    "img-iris-3b-turbo": ("⟦esempi.img_iris_3b_turbo⟧",
        "a hot air balloon over Tuscan hills at sunrise"),
    "img-zenith": ("⟦esempi.img_zenith⟧",
        "portrait of an elderly fisherman with a white beard, wool cap, harbor background"),
    "img-realvisxl-v5-lightning": ("⟦esempi.img_realvisxl_v5_lightning⟧",
        "photo of a golden retriever running on a beach, splashing water"),
    "img-juggernaut": ("⟦esempi.img_juggernaut⟧",
        "cinematic film still of a woman in her thirties driving alone at night, her face lit by the green glow of the dashboard and passing orange streetlights, seen from the passenger seat"),
    "img-realarchvis": ("⟦esempi.img_realarchvis⟧",
        "modern minimalist living room with large windows over the sea, wooden floor, golden hour"),
    "img-moss-image": ("⟦esempi.img_moss_image⟧",
        _POSTER),
    "img-anima-turbo-12b": ("⟦esempi.img_anima_turbo_12b⟧",
        _ANIME),
    "img-one-obsession-anima": ("⟦esempi.img_one_obsession_anima⟧",
        _ANIME),
    "img-anima-turbo": ("⟦esempi.img_anima_turbo⟧",
        _ANIME),
    "img-wai-illustrious": ("⟦esempi.img_wai_illustrious⟧",
        _ANIME),
    "img-one-obsession": ("⟦esempi.img_one_obsession⟧",
        _ANIME),
    "img-nova-comic": ("⟦esempi.img_nova_comic⟧",
        "a detective in a trench coat on a rainy city street at night, comic book illustration"),
    "img-beyond-reality": ("⟦esempi.img_beyond_reality⟧",
        "portrait of an elderly fisherman mending nets on a wooden pier at golden hour"),
    "img-raehoshi": ("⟦esempi.img_raehoshi⟧",
        _ANIME),
    "img-ernie-image-turbo": ("⟦esempi.img_ernie_image_turbo⟧",
        "a four-panel comic strip about a cat who wants pizza, with speech bubbles"),
    "img-ideogram-4.6": ("⟦esempi.img_ideogram_4_6⟧",
        'a minimalist logo for a bakery called "PANE & CO", wheat icon, flat vector, white background'),
    "img-ming-image": ("⟦esempi.img_ming_image⟧",
        'an event poster for a jazz night titled "JAZZ AL PORTO", date "21 DICEMBRE", modern layout'),
    "img-minimax-h3-2passi": ("⟦esempi.img_minimax_h3_2passi⟧",
        "a still life of lemons in a ceramic bowl on a wooden table, morning light"),
    "img-minimax-h3-image": ("⟦esempi.img_minimax_h3_image⟧",
        "a still life of lemons in a ceramic bowl on a wooden table, morning light"),
    "img-z-image-turbo-nsfw": ("⟦esempi.img_z_image_turbo_nsfw⟧",
        "photo of a smiling woman in her fifties wearing a blue raincoat and a wool scarf, holding an umbrella in a rainy Prague street, natural light"),
    "img-lustify-endgame": ("⟦esempi.img_lustify_endgame⟧",
        "photo of a smiling woman in her fifties wearing a blue raincoat and a wool scarf, holding an umbrella in a rainy Prague street, natural light"),
    "img-flux3-klein": ("⟦esempi.img_flux3_klein⟧",
        'a cozy Italian cafe at dusk with a hand-painted sign reading "CAFFE ROMA", people at outdoor tables, warm light'),
    "img-sdxl-base": ("⟦esempi.img_sdxl_base⟧",
        "a cozy cafe terrace on a cobbled Italian street at dusk, a ginger cat asleep on a wooden chair, warm string lights"),
    "img-dreamshaper-xl": ("⟦esempi.img_dreamshaper_xl⟧",
        "a cozy cafe terrace on a cobbled Italian street at dusk, a ginger cat asleep on a wooden chair, warm string lights"),
    "img-sd15": ("⟦esempi.img_sd15⟧",
        "a cozy cafe terrace on a cobbled Italian street at dusk, a ginger cat asleep on a wooden chair, warm string lights"),
    **{NOME[x["id"]]: (_TESTI[x["id"]]["esempio"], x["soggetto"]) for x in _DATI["stili"]},
}


# Generi. Una parola generica scritta dall'utente («stile manga», «un fumetto», «cartone animato») non basta a scegliere: lo strumento Images apre la
# finestra di scelta di Open WebUI con le voci del genere (la prima è la consigliata)
GENERI = dict(x.split("=") for x in "⟦generi.parole⟧".split(";"))   # parola -> genere
SCELTE_GENERI = {g: _voci(x) for g, x in _DATI["generi"].items()}
# Parole che fanno chiedere solo con «stile» davanti («stile foto»): da sole sono la richiesta più comune («fammi una foto
# di…») e una domanda ogni volta darebbe fastidio.
SOLO_CON_STILE = "⟦generi.solo_con_stile⟧".split(";")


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


# uso delle voci nel menu; gli alias inglesi di IMMAGINI[...][2] restano validi (alias_voce)
USO = {
    "img-flux2-klein-4b": "⟦usi.img_flux2_klein_4b⟧",
    "img-krea2": "⟦usi.img_krea2⟧",
    "img-fibo2": "⟦usi.img_fibo2⟧",
    "img-mage-flow-turbo": "⟦usi.img_mage_flow_turbo⟧",
    "img-realvisxl-v5-lightning": "⟦usi.img_realvisxl_v5_lightning⟧",
    "img-minimax-h3-image": "⟦usi.img_minimax_h3_image⟧",
    "img-z-image-turbo": "⟦usi.img_z_image_turbo⟧",
    "img-qwen-image-2.1-turbo": "⟦usi.img_qwen_image_2_1_turbo⟧",
    "img-flux2-klein-9b": "⟦usi.img_flux2_klein_9b⟧",
    "img-anima-turbo": "⟦usi.img_anima_turbo⟧",
    "img-iris-3b-turbo": "⟦usi.img_iris_3b_turbo⟧",
    "img-ernie-image-turbo": "⟦usi.img_ernie_image_turbo⟧",
    "img-lustify-endgame": "⟦usi.img_lustify_endgame⟧",
    "img-z-image-turbo-nsfw": "⟦usi.img_z_image_turbo_nsfw⟧",
    "img-mage-flow-edit": "⟦usi.img_mage_flow_edit⟧",
    "img-anima-turbo-12b": "⟦usi.img_anima_turbo_12b⟧",
    "img-wai-illustrious": "⟦usi.img_wai_illustrious⟧",
    "img-raehoshi": "⟦usi.img_raehoshi⟧",
    "img-one-obsession": "⟦usi.img_one_obsession⟧",
    "img-nova-comic": "⟦usi.img_nova_comic⟧",
    "img-beyond-reality": "⟦usi.img_beyond_reality⟧",
    "img-juggernaut": "⟦usi.img_juggernaut⟧",
    "img-one-obsession-anima": "⟦usi.img_one_obsession_anima⟧",
    "img-moss-image": "⟦usi.img_moss_image⟧",
    "img-ming-image": "⟦usi.img_ming_image⟧",
    "img-ideogram-4.6": "⟦usi.img_ideogram_4_6⟧",
    "img-minimax-h3-2passi": "⟦usi.img_minimax_h3_2passi⟧",
    "img-qwen-image-2.1-texfix": "⟦usi.img_qwen_image_2_1_texfix⟧",
    "img-zenith": "⟦usi.img_zenith⟧",
    "img-flux3-klein": "⟦usi.img_flux3_klein⟧",
    "img-sdxl-base": "⟦usi.img_sdxl_base⟧",
    "img-dreamshaper-xl": "⟦usi.img_dreamshaper_xl⟧",
    "img-sd15": "⟦usi.img_sd15⟧",
    "img-realarchvis": "⟦usi.img_realarchvis⟧",
}


def menu_alias(chiave, consigliato=False, tradotto=True, vecchio=False):
    """Nome nel menu D2 di una voce di immagini o di uno stile (nome corto). voci col simbolo del modello
    (SIMBOLI), stili «Nome · <simbolo del modello><🧬|💬> · tempo»; vecchio=True = il nome di una versione precedente (icona di
    prima, stili «🖌 Nome · tempo»), che resta come alias per le chat salvate."""
    segno = " ✅" if consigliato else ""
    if chiave in IMMAGINI:
        icona, corto, uso, t = _parti(IMMAGINI[chiave][2])
        if not vecchio:
            icona = SIMBOLI.get(chiave, icona)
        if tradotto:
            uso = USO.get(chiave, uso)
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
        prima = PRIMA.get(x[2])
        if prima:
            alias += [a.replace(x[2], prima, 1) for a in (alias_stile(*x[:5]), *(menu_alias(x[2], c, vecchio=w)
                      for c in (False, True) for w in (False, True)))]
    # gli stili tornati alla LoRA tengono i nomi che avevano su FLUX.3 («Van Gogh · 🌈💬 · 1m30»)
    for x in stili:
        prima = PRIMA.get(x[2], x[2])
        if x[2] in TORNATI_ALLA_LORA:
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
            assert x in IMMAGINI or any(s[2] == x for s in STILI), f"⟦messaggi.voce_o_stile_sconosciuto_in|x=x⟧"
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
    assert not dimenticati, f"⟦messaggi.voci_di_immagini_senza_gruppo|dimenticati=dimenticati⟧"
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
        prima = PRIMA.get(c)   # alias di prima che non contengono il nome nuovo («Distopia alla Beksinski»)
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
    ("⟦stili_musica.pop⟧", "⟦stili_musica.pop_uso⟧", {"2b": ("pop-2b", 1), "xl": ("pop-xl", 1)}, "roti-p0pp4"),
    ("⟦stili_musica.rock⟧", "⟦stili_musica.rock_uso⟧", {"2b": ("rock-2b", 1), "xl": ("rock-xl", 1)}, "roti-r0kkk"),
    ("⟦stili_musica.jazz⟧", "⟦stili_musica.jazz_uso⟧", {"2b": ("jazz-2b", 1), "xl": ("jazz-xl", 1)}, "roti-j4zzz"),
    ("⟦stili_musica.hip_hop⟧", "⟦stili_musica.hip_hop_uso⟧", {"2b": ("hip_hop-2b", 1), "xl": ("hip_hop-xl", 1)}, "roti-h1php0p"),
    ("⟦stili_musica.edm⟧", "⟦stili_musica.edm_uso⟧", {"2b": ("edm-2b", 1), "xl": ("edm-xl", 1)}, "roti-3dmm"),
    ("⟦stili_musica.lo_fi⟧", "⟦stili_musica.lo_fi_uso⟧", {"2b": ("lo_fi-2b", 1), "xl": ("lo_fi-xl", 1)}, "roti-l0f1y"),
    ("⟦stili_musica.metal⟧", "⟦stili_musica.metal_uso⟧", {"2b": ("metal-2b", 1), "xl": ("metal-xl", 1)}, "roti-m3t4al"),
    ("⟦stili_musica.folk⟧", "⟦stili_musica.folk_uso⟧", {"2b": ("folk-2b", 1), "xl": ("folk-xl", 1)}, "roti-f0lkk"),
    ("⟦stili_musica.funk⟧", "⟦stili_musica.funk_uso⟧", {"2b": ("funk-2b", 1), "xl": ("funk-xl", 1)}, "roti-funkk"),
    ("⟦stili_musica.synthwave⟧", "⟦stili_musica.synthwave_uso⟧", {"2b": ("synthwave-2b", 1), "xl": ("synthwave-xl", 1)}, "roti-s1nthwv"),
    ("⟦stili_musica.ambient⟧", "⟦stili_musica.ambient_uso⟧", {"2b": ("ambient-2b", 0.7), "xl": ("ambient-xl", 1)}, "roti-4mbnt"),
    ("⟦stili_musica.r_b⟧", "⟦stili_musica.r_b_uso⟧", {"2b": ("r_b-2b", 1), "xl": ("r_b-xl", 1)}, "roti-rrnbb"),
    # gli altri 28 generi di ryanontheinside (nomi
    # italiani; forza 1, tranne sei 2B a quella consigliata nei loro metadata, come Ambient) e i 4 generi in più
    # Eurobeat (2B tarn59 convertito, XL s_toast), Minimal techno (XL, 0.85), Naija (2B base), Capodanno cinese.
    ("⟦stili_musica.acustico⟧", "⟦stili_musica.acustico_uso⟧", {"2b": ("acoustic-2b", 1), "xl": ("acoustic-xl", 1)}, "roti-4custic"),
    ("⟦stili_musica.alternative⟧", "⟦stili_musica.alternative_uso⟧", {"2b": ("alternative-2b", 1), "xl": ("alternative-xl", 1)}, "roti-4ltrntv"),
    ("⟦stili_musica.alternative_rock⟧", "⟦stili_musica.alternative_rock_uso⟧", {"2b": ("alternative_rock-2b", 1), "xl": ("alternative_rock-xl", 1)}, "roti-4lt-r0kk"),
    ("⟦stili_musica.deep_house⟧", "⟦stili_musica.deep_house_uso⟧", {"2b": ("deep_house-2b", 1), "xl": ("deep_house-xl", 1)}, "roti-d33ph0us"),
    ("⟦stili_musica.dream_pop⟧", "⟦stili_musica.dream_pop_uso⟧", {"2b": ("dream_pop-2b", 1), "xl": ("dream_pop-xl", 1)}, "roti-drmp0p"),
    ("⟦stili_musica.dubstep⟧", "⟦stili_musica.dubstep_uso⟧", {"2b": ("dubstep-2b", 0.7), "xl": ("dubstep-xl", 1)}, "roti-dubst3pp"),
    ("⟦stili_musica.elettronica⟧", "⟦stili_musica.elettronica_uso⟧", {"2b": ("electronic-2b", 1), "xl": ("electronic-xl", 1)}, "roti-3l3ktr0n"),
    ("⟦stili_musica.electropop⟧", "⟦stili_musica.electropop_uso⟧", {"2b": ("electropop-2b", 1), "xl": ("electropop-xl", 1)}, "roti-3l3ktrp0p"),
    ("⟦stili_musica.emo⟧", "⟦stili_musica.emo_uso⟧", {"2b": ("emo-2b", 0.5), "xl": ("emo-xl", 1)}, "roti-em00"),
    ("⟦stili_musica.sperimentale⟧", "⟦stili_musica.sperimentale_uso⟧", {"2b": ("experimental-2b", 1), "xl": ("experimental-xl", 1)}, "roti-3xpr1mtl"),
    ("⟦stili_musica.future_bass⟧", "⟦stili_musica.future_bass_uso⟧", {"2b": ("future_bass-2b", 0.7), "xl": ("future_bass-xl", 1)}, "roti-fbass"),
    ("⟦stili_musica.grunge⟧", "⟦stili_musica.grunge_uso⟧", {"2b": ("grunge-2b", 1), "xl": ("grunge-xl", 1)}, "roti-grungg"),
    ("⟦stili_musica.house⟧", "⟦stili_musica.house_uso⟧", {"2b": ("house-2b", 1), "xl": ("house-xl", 1)}, "roti-h0us3"),
    ("⟦stili_musica.indie⟧", "⟦stili_musica.indie_uso⟧", {"2b": ("indie-2b", 1), "xl": ("indie-xl", 1)}, "roti-1nd33"),
    ("⟦stili_musica.indie_rock⟧", "⟦stili_musica.indie_rock_uso⟧", {"2b": ("indie_rock-2b", 0.7), "xl": ("indie_rock-xl", 1)}, "roti-1ndr0k"),
    ("⟦stili_musica.industrial⟧", "⟦stili_musica.industrial_uso⟧", {"2b": ("industrial-2b", 1), "xl": ("industrial-xl", 1)}, "roti-1ndstrl"),
    ("⟦stili_musica.j_pop⟧", "⟦stili_musica.j_pop_uso⟧", {"2b": ("j_pop-2b", 1), "xl": ("j_pop-xl", 1)}, "roti-jp0pp"),
    ("⟦stili_musica.metalcore⟧", "⟦stili_musica.metalcore_uso⟧", {"2b": ("metalcore-2b", 1), "xl": ("metalcore-xl", 1)}, "roti-mtcrr"),
    ("⟦stili_musica.phonk⟧", "⟦stili_musica.phonk_uso⟧", {"2b": ("phonk-2b", 1), "xl": ("phonk-xl", 1)}, "roti-ph0nkk"),
    ("⟦stili_musica.post_punk⟧", "⟦stili_musica.post_punk_uso⟧", {"2b": ("post_punk-2b", 1), "xl": ("post_punk-xl", 1)}, "roti-p0stpnk"),
    ("⟦stili_musica.prog_rock⟧", "⟦stili_musica.prog_rock_uso⟧", {"2b": ("progressive_rock-2b", 1), "xl": ("progressive_rock-xl", 1)}, "roti-prgr0k"),
    ("⟦stili_musica.rock_psichedelico⟧", "⟦stili_musica.rock_psichedelico_uso⟧", {"2b": ("psychedelic_rock-2b", 1), "xl": ("psychedelic_rock-xl", 1)}, "roti-psych-r0kk"),
    ("⟦stili_musica.punk⟧", "⟦stili_musica.punk_uso⟧", {"2b": ("punk-2b", 0.5), "xl": ("punk-xl", 1)}, "roti-punkkk"),
    ("⟦stili_musica.rap⟧", "⟦stili_musica.rap_uso⟧", {"2b": ("rap-2b", 1), "xl": ("rap-xl", 1)}, "roti-r4pz"),
    ("⟦stili_musica.shoegaze⟧", "⟦stili_musica.shoegaze_uso⟧", {"2b": ("shoegaze-2b", 1), "xl": ("shoegaze-xl", 1)}, "roti-sh0gz"),
    ("⟦stili_musica.synth_pop⟧", "⟦stili_musica.synth_pop_uso⟧", {"2b": ("synth_pop-2b", 0.3), "xl": ("synth_pop-xl", 1)}, "roti-s1nthp0p"),
    ("⟦stili_musica.techno⟧", "⟦stili_musica.techno_uso⟧", {"2b": ("techno-2b", 1), "xl": ("techno-xl", 1)}, "roti-t3kn0"),
    ("⟦stili_musica.trap⟧", "⟦stili_musica.trap_uso⟧", {"2b": ("trap-2b", 1), "xl": ("trap-xl", 1)}, "roti-tr4ph0p"),
    ("⟦stili_musica.eurobeat⟧", "⟦stili_musica.eurobeat_uso⟧", {"2b": ("eurobeat-2b", 1)}, "Eurobeats"),
    ("⟦stili_musica.eurobeat_xl⟧", "⟦stili_musica.eurobeat_xl_uso⟧", {"xl": ("eurobeat-xl.safetensors", 0.8)}, "in1tial_dl0r4"),
    ("⟦stili_musica.minimal_techno⟧", "⟦stili_musica.minimal_techno_uso⟧", {"xl": ("minimal-techno-xl", 0.85)}, ""),
    ("⟦stili_musica.naija⟧", "⟦stili_musica.naija_uso⟧", {"2b-base": ("naija-2b", 1)}, "afroNaijaOldaStyle,"),
    ("⟦stili_musica.capodanno_cinese⟧", "⟦stili_musica.capodanno_cinese_uso⟧", {"2b": ("capodanno-cinese-2b", 1)}, ""),
    # 
    # Blues e Reggae = DoRA di ryanontheinside convertite in LoKr (file singoli, variante base 2B); Country SENZA LoRA (né con
    # la LoRA né senza suonava country): solo una descrizione tradizionale in testa al prompt
    ("⟦stili_musica.blues⟧", "⟦stili_musica.blues_uso⟧", {"2b-base": ("blues-2b-base.safetensors", 1.1)}, "blues"),
    ("⟦stili_musica.reggae⟧", "⟦stili_musica.reggae_uso⟧", {"2b-base": ("reggae-2b-base.safetensors", 1.0)}, "reggae"),
    ("⟦stili_musica.country⟧", "⟦stili_musica.country_uso⟧", {}, "Traditional Nashville country song, 1970s honky-tonk style, banjo picking, crying pedal "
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
