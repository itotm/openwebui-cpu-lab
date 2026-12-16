"""Image-model menu of Open WebUI: groups by use (photos, art and painting by period, comics, anime, base models,
edits, unusual styles, unlocked), duplicates allowed, the recommended entry of each group marked, Italian names from the
aliases of the configuration (nomi_it.py): "icon Name - use (time)", styles "🖌 Style (time)", no TAE variants.
Order inside a group: recommended first, then fastest to slowest (computed by immagini_gruppi.py from the times).
Keys: llama-swap entry (img-*) or "s:<style>"; a trailing "!" marks the recommended entry. Used by immagini_gruppi.py."""
import re

GRUPPI = [
    # (id della connessione, titolo del gruppo, voci). Il primo gruppo tiene la connessione originale (il predefinito).
    ("immagini-generali", "⭐ Consigliati", ["img-flux2-klein-9b!", "img-flux3-klein", "img-qwen-image-2.1-turbo", "img-iris-3b-turbo",
        "img-mage-flow-turbo", "img-z-image-turbo"]),
    ("immagini-base", "🧱 Modelli di base", ["img-sd15", "img-mage-flow-turbo", "img-sdxl-base", "img-dreamshaper-xl", "img-flux2-klein-4b",
        "img-flux2-klein-9b", "img-flux3-klein", "img-iris-3b-turbo", "img-moss-image", "img-ernie-image-turbo", "img-z-image-turbo", "img-qwen-image-2.1-turbo"]),
    ("immagini-foto", "📷 Foto", ["img-z-image-turbo!", "img-beyond-reality", "img-realvisxl-v5-lightning",
        "s:Studio portrait photo", "s:Everyday realistic photo", "s:35mm film photo", "s:Cinematic movie still",
        "s:Technicolor film look", "img-realarchvis", "img-iris-3b-turbo", "s:80s fantasy movie", "s:Retro film photo"]),
    ("immagini-arte", "🎨 Arte e pittura", ["s:Epic fantasy painting!", "s:Watercolor", "s:Watercolor FLUX.3", "s:Fantasy illustration", "s:Oil painting",
        "s:Gouache painting", "s:Pratt-style watercolor comic", "s:Frazetta fantasy painting", "s:Charcoal sketch", "s:Ink sketch", "s:Storybook illustration"]),
    ("immagini-antico", "🏺 Antichità e Medioevo", ["s:Ancient Egyptian mural", "s:Pompeian fresco", "s:Byzantine icon", "s:Illuminated manuscript", "s:Medieval painting", "s:Sienese gold-ground painting", "s:Stained glass", "s:Stained glass FLUX.3", "s:Medieval tapestry", "s:Bayeux tapestry embroidery", "s:Celtic knotwork"]),
    ("immagini-rinascimento", "🖼 Dal Rinascimento al Romanticismo", ["s:Van Eyck Flemish painting", "s:Old masters painting", "s:Classical oil painting", "s:Etching", "s:Baroque painting", "s:Chiaroscuro fantasy", "s:Tenebrism", "s:Vermeer", "s:Rococo opera", "s:Bouguereau academic painting", "s:John Martin apocalyptic", "s:Aivazovsky seascape", "s:Courbet realism", "s:Shishkin forest landscape", "s:Pre-Raphaelite", "s:Waterhouse"]),
    ("immagini-moderno", "🌻 Arte moderna", ["s:Impressionism", "s:Impressionist oil painting", "s:Impressionist brushwork", "s:Van Gogh", "s:Klimt gold", "s:Anton Pieck illustration", "s:Egon Schiele", "s:Munch", "s:German Expressionism", "s:Fauvism", "s:Cubism", "s:Picasso", "s:Magritte surrealism", "s:Symbolic surrealism", "s:Beksinski dystopian", "s:Giger biomechanical", "s:Art Deco retro-future", "s:Art Deco poster", "s:Tamara de Lempicka", "s:Suprematism", "s:Bauhaus and De Stijl", "s:Drip painting", "s:Pop Art", "s:Pop Art FLUX.3", "s:Op Art", "s:Mexican muralism", "s:Art Nouveau", "s:Art Nouveau FLUX.3", "s:Soviet propaganda poster"]),
    ("immagini-mondo", "🌏 Asia e arte del mondo", ["s:Chinese ink painting", "s:Sumi-e ink wash", "s:Ukiyo-e woodblock print", "s:Ukiyo-e woodblock print FLUX.3",
        "s:MoXin ink painting", "s:Chinese landscape painting", "s:Chinese watercolor", "s:Gongbi painting", "s:Guofeng illustration", "s:Dunhuang mural", "s:Xiaorenshu line comic", "s:Chinese ink comic", "s:Water Margin figure painting", "s:Chinese door gods", "s:Kawase Hasui print", "s:Shin-hanga print", "s:Mughal miniature", "s:Pattachitra", "s:Madhubani painting", "s:Aztec codex", "s:Aboriginal dot painting"]),
    ("immagini-insoliti", "🧪 Stili insoliti", ["s:Claymation!", "s:Claymation FLUX.3", "s:Art Nouveau", "s:Art Nouveau FLUX.3", "s:Soviet propaganda poster", "s:Risograph print", "s:Ukiyo-e woodblock print", "s:Ukiyo-e woodblock print FLUX.3", "s:Tarot card", "s:Opulent darkness"]),
    ("immagini-anime", "🌸 Anime e manga", ["img-anima-turbo!", "img-anima-turbo-12b", "img-wai-illustrious",
        "img-raehoshi", "img-one-obsession", "s:1990s retro anime", "s:Retro PC-98 anime", "s:Black and white manga", "s:Manhwa webtoon", "s:Anime illustration", "s:Studio Ghibli", "s:Dark Ghibli fairytale", "s:Pastel"]),
    ("immagini-fumetti", "🗯 Fumetti", ["s:Vintage American comic!", "img-nova-comic", "s:Franco-Belgian comic",
        "s:Ligne claire comic", "s:Pratt-style watercolor comic", "s:Black and white manga", "s:Manhwa webtoon", "img-ernie-image-turbo",
        "s:Xiaorenshu line comic", "s:Chinese ink comic", "s:Metal Hurlant comic", "s:Moebius comic", "s:Moebius sci-fi illustration"]),
    ("immagini-scritte", "🔤 Scritte, poster, loghi", ["img-moss-image!", "img-mage-flow-turbo", "img-ernie-image-turbo",
        "img-ideogram-4.6", "img-ming-image", "img-qwen-image-2.1-turbo"]),
    ("immagini-pixel", "🕹 Pixel art e icone", ["s:Pixel art game icon!", "s:Pixel art sprite", "s:Pixel art sprite FLUX.3"]),
    ("immagini-modifiche", "✏️ Modifiche e riferimenti", ["img-flux2-klein-4b!", "img-minimax-h3-image",
        "img-minimax-h3-2passi"]),
    ("immagini-esplicite", "🔓 Sbloccati", ["img-z-image-turbo-nsfw!", "img-lustify-endgame"]),
]
PREDEFINITA = "img-flux2-klein-9b"   # il suo nome con ✅, nel primo gruppo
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
