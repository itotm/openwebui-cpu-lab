"""Image-model menu of Open WebUI: groups by use, duplicates allowed, the recommended entry of each group marked,
names "icon Name - use (time)", styles "🖌 Style (time)", no TAE variants.
Order inside a group: recommended first, then fastest to slowest (computed by immagini_gruppi.py from the times).
Keys: llama-swap entry (img-*) or "s:<style>"; a trailing "!" marks the recommended entry. Used by immagini_gruppi.py."""
import re

GRUPPI = [
    # (id della connessione, titolo del gruppo, voci). Il primo gruppo tiene la connessione originale (il predefinito).
    ("immagini-generali", "⭐ Recommended", ["img-qwen-image-2.1-turbo!", "img-iris-3b-turbo", "img-mage-flow-turbo",
        "img-z-image-turbo", "img-flux2-klein-9b"]),
    ("immagini-foto", "📷 Photos", ["img-z-image-turbo!", "img-beyond-reality", "img-realvisxl-v5-lightning",
        "s:Studio portrait photo", "s:Everyday realistic photo", "s:35mm film photo", "s:Cinematic movie still",
        "s:Technicolor film look", "img-realarchvis", "img-iris-3b-turbo"]),
    ("immagini-arte", "🎨 Art & painting", ["s:Epic fantasy painting!", "img-flux2-klein-9b", "s:Watercolor",
        "s:Fantasy illustration", "s:Oil painting", "s:Gouache painting", "s:Pratt-style watercolor comic", "img-iris-3b-turbo"]),
    ("immagini-anime", "🌸 Anime & manga", ["img-anima-turbo!", "img-anima-turbo-12b", "img-wai-illustrious",
        "img-one-obsession", "s:1990s retro anime", "s:Retro PC-98 anime", "s:Black and white manga", "s:Anime illustration"]),
    ("immagini-fumetti", "🗯 Comics", ["s:Vintage American comic!", "img-nova-comic", "s:Franco-Belgian comic",
        "s:Ligne claire comic", "s:Pratt-style watercolor comic", "s:Black and white manga", "img-ernie-image-turbo"]),
    ("immagini-scritte", "🔤 Text, posters, logos", ["img-moss-image!", "img-mage-flow-turbo", "img-ernie-image-turbo",
        "img-ideogram-4.6", "img-ming-image", "img-qwen-image-2.1-turbo"]),
    ("immagini-pixel", "🕹 Pixel art & icons", ["s:Pixel art game icon!", "s:Pixel art sprite"]),
    ("immagini-modifiche", "✏️ Edits & references", ["img-flux2-klein-4b!", "img-minimax-h3-image",
        "img-minimax-h3-2passi", "img-qwen-image-2.1-turbo"]),
    ("immagini-esplicite", "🔞 Explicit", ["img-z-image-turbo-nsfw!", "img-lustify-endgame"]),
]
PREDEFINITA = "img-qwen-image-2.1-turbo"   # il suo nome con ✅, nel primo gruppo
# connessioni dei menu di prima: tolte se non servono più
VECCHIE = {"immagini-generali", "immagini-foto", "immagini-anime", "immagini-scritte", "immagini-esplicite", "immagini-stili"}

CONSIGLIATE = {k.rstrip("!") for _, _, v in GRUPPI for k in v if k.endswith("!")}


def parti(alias):
    """('icona Nome', 'uso', 'tempo') da un alias «icona Nome · uso · tempo»."""
    p = str(alias).split(" · ")
    return (p[0], p[1], p[2]) if len(p) == 3 and re.fullmatch(r"\d+m\d*|\d+s", p[2]) else None


def nome(alias_vecchio, consigliato=False):
    n, u, t = parti(alias_vecchio)
    return f"{n}{' ✅' if consigliato else ''} - {u} ({t})"


def nome_stile(stile, tempo, consigliato=False):
    return f"🖌 {stile}{' ✅' if consigliato else ''} ({tempo})"


def secondi(nome_menu):
    m = re.search(r"\((?:(\d+)m)?(\d+)?s?\)$", str(nome_menu))
    return int(m.group(1) or 0) * 60 + int(m.group(2) or 0) if m else 10 ** 6
