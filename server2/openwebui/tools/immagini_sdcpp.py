"""
title: 🎨 Images (sd.cpp)
description: Creates and edits images with stable-diffusion.cpp sd-server via llama-swap, with progress, preview and timings in the chat. Replaces the built-in generate_image and edit_image (upscale and background removal: Retouch tool).
version: 1.3.0
"""




# Tool per Open WebUI (scritto sulla 0.13.4, chiamata degli strumenti "Native").
#
# I metodi generate_image ed edit_image si chiamano come gli strumenti di serie: in Open WebUI gli
# strumenti installati hanno la precedenza su quelli di serie con lo stesso nome
# (utils/middleware.py: "if name not in tools_dict"), quindi sui modelli che hanno
# questo tool il modello della chat usa questi, con gli stessi parametri. upscale_image è in più.
#
# Il modello di immagini si sceglie in quest'ordine:
#   1. il nome scritto nel messaggio (parametro model, cercato fra i nomi del menu e nella valvola `nomi`);
#   2. la voce scelta nel menu «Image» della chat (una voce 🖌 è uno stile sul suo modello);
#   3. il tipo di immagine (parametro kind, valvola `tipi`: photo, anime, architecture, text, sticker, explicit, e i
#      generi che sono anche stili: comics, francobelgian, manga, pixel, cartoon);
#   4. altrimenti il predefinito dell'amministratore (Admin → Images), risolto da Open WebUI.
# kind e model il modello di chat li passa solo se l'utente li chiede: un parametro messo a sproposito
# (es. kind photo per una casa sull'albero) sposterebbe l'immagine su un altro modello.
# Lo stile: parametro style, con i nomi del genere («Franco-Belgian
# comic»), che la chat sceglie anche quando l'utente lo descrive («un fumetto francese»); uno stile sconosciuto non dà
# errore (immagine senza stile). Senza style restano «stile Nome» nel prompt e il menu «🖌 Stile» dell'utente.
# Per le modifiche e gli ingrandimenti il modello è invece quello delle valvole (vedi sotto).
#
# Generazione e modifica (API asincrona di sd-server, vista attraverso llama-swap /upstream/<alias>):
#   1. GET  /sdcpp/v1/capabilities  -> fa caricare il modello a llama-swap (se serve); intanto
#      si legge il log di llama-swap per mostrare la percentuale di caricamento
#   2. POST /sdcpp/v1/img_gen       -> {"id": ...}; per una modifica il corpo ha in più "ref_images":
#      le immagini di partenza come PNG in base64 (examples/server/api.md, "Image Encoding Rules")
#   3. GET  /sdcpp/v1/jobs/{id}     -> progress.stage / completed / total + anteprima, fino a "completed"
#   4. il PNG viene salvato nei file di Open WebUI e allegato al messaggio come fa lo strumento di serie
#
# Ingrandimento x4: lavoro DGL (POST /sdcpp/v1/dgl/jobs, load_upscaler + upscale) seguito come una
# generazione, con i tasselli nella riga di stato e l'annullamento; il percorso del modello viene da
# /sdapi/v1/upscalers.
#
# Le immagini di partenza si trovano come fa edit_image di serie (tools/builtin.py e
# routers/images.py load_url_image): URL "/api/v1/files/<id>/content", id di un file, data URL,
# URL web, percorso nel terminale. In più, se il modello della chat non ne indica o ne indica una
# che non si legge, si usa l'immagine più recente della conversazione.
#
#
# Nota sull'intestazione: la riga "requirements" manca di proposito (aiohttp, pydantic e
# Pillow sono già nell'immagine di Open WebUI).

import asyncio
import base64
import hashlib
import io
import json
import math
import re
import time
import unicodedata
from urllib.parse import quote

import aiohttp
from pydantic import BaseModel, Field

# Nomi italiani delle fasi di sd-server (progress.stage)
_FASI = {
    "queued": "in coda",
    "waiting": "in attesa che finisca un'altra immagine",
    "preparing": "preparazione",
    "conditioning": "lettura del prompt",
    "sampling": "disegno",
    "vae_encode": "codifica",
    "vae_decode": "decodifica dell'immagine",
    "upscaling": "ingrandimento",
    "loading": "caricamento del modello",
    "tiling": "tasselli",
    "adetailer": "ritocco",
    "encoding": "salvataggio del PNG",
}
# Fasi riportate nel riepilogo finale, in quest'ordine (le altre finiscono in "altro")
_RIEPILOGO = [
    ("conditioning", "prompt"),
    ("vae_encode", "codifica delle immagini di partenza"),
    ("sampling", "disegno"),
    ("vae_decode", "decodifica"),
    ("encoding", "PNG"),
]
_TERMINALI = ("completed", "failed", "cancelled")
_SCELTE = {}   # chat_id -> {genere: alias scelto dall'utente nella finestra di scelta}
# Barra di caricamento di sd-server nel log di llama-swap: "|#####     | 208/386 - 110.5MB/s"
# (stessa forma per i tasselli dell'ingrandimento: "|=====>    | 3/25 - 1.20s/it")
_BARRA = re.compile(r"\|[#=> .-]*\|\s*(\d+)/(\d+)")
_MAX_ERRORI_POLLING = 5
# Menu «🖌 Stile» dell'utente: l'elenco lo scrive owui/icone.py dagli stili di voci_en.py (solo quelli con i file LoRA).
_NESSUNO_STILE = "nessuno · lo stile del modello scelto"
_OPZIONI_STILE = [_NESSUNO_STILE] + ['Pittura a olio · pennellate dense', 'Dipinto fantasy epico · pittura fantasy', 'Manga in bianco e nero · retini, Urasawa', 'Acquerello · dipinto leggero', 'Ritratto in studio · pelle realistica', 'Illustrazione fantasy · fantasy, concept art', 'Fumetto belga alla Tintin · linea chiara', 'Fumetto francese · bande dessinée', 'Foto realistica · foto di tutti i giorni', "Film Technicolor · film d'epoca a colori", 'Foto su pellicola 35mm · grana, colori morbidi', 'Scena da film · fotogramma', 'Fumetto americano vintage · anni 50-60', 'Fumetto alla Manara · Milo Manara', 'Fumetto alla Pratt · Corto Maltese', 'Animazione 3D · stile Pixar', 'Cartone animato classico · Disney 2D', 'Pixel art · videogioco retrò', 'Manhwa · webtoon coreano', 'Inchiostro cinese · shuimo', 'Sumi-e · inchiostro giapponese', 'Ukiyo-e · Hiroshige, Hokusai', 'Art Nouveau · Liberty, Mucha', 'Plastilina · stop motion', 'Manifesto sovietico · propaganda, costruttivismo', 'Stampa risograph · risografia', 'Pittura egizia · tombe e papiri', 'Affresco pompeiano · pittura romana', 'Icona bizantina · fondo oro', 'Miniatura medievale · pagina miniata', 'Pittura medievale · prospettiva piatta', 'Fondo oro senese · Simone Martini', 'Vetrata gotica · vetro colorato', 'Arazzo medievale · fondi millefiori', 'Ricamo di Bayeux · ricamo su lino', 'Nodi celtici · Book of Kells', 'Pittura fiamminga · van Eyck', 'Antichi maestri · dal Rinascimento al Settecento', 'Olio classico · ritratti e nature morte', 'Acquaforte · incisione a tratteggio', 'Pittura barocca · luce teatrale', 'Chiaroscuro alla Caravaggio · luce dal buio', 'Tenebrismo · fondi quasi neri', 'Vermeer · interni olandesi', 'Rococò · pastelli e parrucche', 'Pittura accademica · Bouguereau', 'Apocalisse alla John Martin · il sublime', 'Marina alla Aivazovsky · mare in tempesta', 'Realismo alla Courbet · vita di campagna', 'Bosco alla Shishkin · paesaggio russo', 'Preraffaelliti · Rossetti, Millais', 'Waterhouse · romanticismo vittoriano', 'Impressionismo · Monet, Renoir', 'Olio impressionista · pennellate dense', 'Pennellate impressioniste · colpi di pennello', 'Van Gogh · cieli a spirale', 'Klimt · oro e mosaici', 'Illustrazione alla Anton Pieck · vecchia Olanda', 'Egon Schiele · linee nervose', "Munch · l'Urlo", 'Espressionismo tedesco · Die Brücke', 'Fauvismo · colori puri', 'Cubismo · forme geometriche', 'Picasso · volti scomposti', 'Surrealismo alla Magritte · Magritte', 'Surrealismo simbolico · Dalí, metamorfosi', 'Distopia alla Beksinski · incubi dipinti', 'Biomeccanico alla Giger · Alien', 'Retrofuturo Art Déco · fantascienza anni 30', 'Manifesto Art Déco · anni Venti e Trenta', 'Tamara de Lempicka · ritratti déco', 'Suprematismo · Malevič', 'Bauhaus e De Stijl · Mondrian', 'Dripping alla Pollock · colature e schizzi', 'Pop Art · Warhol, Lichtenstein', 'Arte ottica · Op Art, Vasarely', 'Inchiostro MoXin · delicato, leggero', 'Paesaggio cinese · shanshui', 'Colorwater cinese · colori trasparenti', 'Gongbi · pittura cinese minuziosa', 'Guofeng · illustrazione cinese moderna', 'Affresco di Dunhuang · arte buddista', 'Xiaorenshu · fumetto cinese a linee', 'Lianhuanhua · fumetto cinese a inchiostro', 'Pittura di figure cinese · Water Margin', 'Dei delle porte · stampa popolare cinese', 'Kawase Hasui · stampe giapponesi', 'Shin-hanga · stampa giapponese moderna', 'Miniatura moghul · India', 'Pattachitra · Orissa', 'Madhubani · Bihar', 'Codice azteco · Mesoamerica', 'Muralismo messicano · Diego Rivera', 'Pittura aborigena · a puntini', 'Metal Hurlant · fantascienza anni 70', 'Fumetto alla Moebius · Arzach', 'Fantascienza alla Moebius · illustrazione', 'Fantasy alla Frazetta · sword and sorcery', 'Studio Ghibli · Miyazaki', 'Carta dei tarocchi · bordo decorato', 'Anime retrò PC-98 · visual novel anni 90', 'Anime anni 90 · cel anime', 'Illustrazione anime · anime moderno', 'Guazzo · tempera opaca', 'Pixel art da videogioco · sprite', 'Icona pixel art · icone di gioco 16×16', 'Carboncino · schizzo a carboncino', 'Ghibli cupo · fiaba oscura', 'Film fantasy anni 80 · fotogramma', 'Pellicola retrò · foto anni 70', 'Schizzo a china · penna e inchiostro', 'Opulenza oscura · gotico sontuoso', 'Libro illustrato · per bambini', 'Pastello · colori pastello', 'Ukiyo-e FLUX.3 · Hiroshige', 'Art Nouveau FLUX.3 · Mucha', 'Plastilina FLUX.3 · stop motion', 'Vetrata gotica FLUX.3 · vetro colorato', 'Pop Art FLUX.3 · Lichtenstein', 'Acquerello FLUX.3 · carta ruvida', 'Pixel art da videogioco FLUX.3 · sprite 16 bit', 'Bianco e nero da strada · strada, grana, istante', 'Film noir · ombre nette, notte', 'Polaroid · istantanea, bordo bianco', 'Foto con flash anni 2000 · flash diretto, digitale', 'Foto anni 80 · stampa lucida, colori caldi', "Dagherrotipo · lastra d'argento, 1840", 'Ferrotipo al collodio · collodio, lastra scura', 'Autocromia · primo colore, puntinato', 'Cianotipia · blu di Prussia, sole', 'Infrarosso · falsi colori, foglie bianche', 'Lunga esposizione · scie di luce, acqua setosa', 'Macrofotografia · dettaglio minuscolo, sfocato', 'Diorama in miniatura · plastico, tilt-shift', 'Foto di moda · editoriale, luce da studio', 'Foto di cibo · luce laterale, appetitoso', 'Foto di prodotto · studio, sfondo pulito', 'Documentario naturalistico · teleobiettivo, animali', 'Reportage anni 60 · fotogiornalismo, diapositiva', 'Neon notturno · luci al neon, asfalto bagnato', 'Doppia esposizione · sovrapposizione, silhouette', 'Luce bassa drammatica · low key, ombra profonda', 'Luce alta e chiara · high key, luminoso', "Foto aerea · dall'alto, geometrie", "Foto subacquea · sott'acqua, raggi di luce", 'Lomografia · vignettatura, colori acidi', 'Foto di architettura · linee dritte, geometria', 'Spaghetti western · deserto, primissimi piani', 'Neorealismo · dopoguerra, vita vera', "Giallo all'italiana · luci colorate, suspense", 'Disegno a matita · grafite, sfumato a matita', 'Sanguigna · gesso rosso, carta avorio', 'Pittura a spatola · impasto, colore a spatola', 'Pastelli a cera · cera, segno infantile', 'Penna a sfera · biro blu, tratteggio', 'Gessetti su lavagna · gesso, lavagna verde', 'Taccuino di viaggio · schizzo e acquerello', 'Pastelli morbidi · pastello secco, sfumato', 'Matite colorate · matite colorate, strati', 'Acrilico · acrilico, colori piatti vivaci', 'Encausto · cera calda, strati traslucidi', 'Grisaille · monocromo grigio, finto rilievo', 'Disegno a linea continua · una sola linea', 'Pittura su vetro · vetro dipinto, contorni neri', 'Linoleografia · intaglio, nero pieno', 'Xilografia · legno, tratteggio', 'Incisione a bulino · rame, linee incise', 'Serigrafia · colori piatti, fuori registro', 'Litografia ottocentesca · matita grassa, pietra', 'Monotipo · stampa unica, sbavature', 'Mezzatinta · neri vellutati, sfumato', 'Incisione vittoriana · legno di testa, giornale', 'Pittura rupestre · ocra su roccia, preistoria', 'Vaso greco a figure nere · figure nere, terracotta', 'Vaso greco a figure rosse · figure rosse, fondo nero', 'Mosaico romano · tessere di pietra', "Mosaico bizantino · tessere d'oro, ieratico", 'Affresco etrusco · tomba dipinta, figure vivaci', 'Affresco romanico · affresco, figure ieratiche', 'Rilievo assiro · bassorilievo in pietra', 'Affresco minoico · palazzo cretese, colori vivi', 'Intaglio vichingo · legno intagliato, nodi animali', 'Bestiario medievale · animali fantastici, codice', 'Ritratto del Fayyum · ritratto funebre, encausto', 'Affresco giottesco · affresco trecentesco, cielo blu', 'Tempera fiorentina · tempera su tavola, Quattrocento', 'Colore veneziano · velature calde, colore tonale', 'Manierismo · figure allungate, colori acidi', 'Vedutismo veneziano · veduta, prospettiva luminosa', 'Paesaggio arcadico · paesaggio ideale classico', 'Natura morta olandese · natura morta, fondo scuro', 'Romanticismo nordico · nebbia, sublime, contemplazione', 'Luce alla Turner · luce vorticosa, foschia dorata', "Scuola dell'Hudson River · natura grandiosa, luce dorata", 'Pittura di storia · grande scena storica', 'Macchiaioli · macchie di colore, luce toscana', 'Divisionismo · filamenti di colore puro', 'Futurismo · linee di forza, movimento', 'Metafisica · piazze vuote, ombre lunghe', 'Puntinismo · puntini di colore puro', 'Postimpressionismo · volumi solidi, contorni scuri', 'Nabis · interni intimi, motivi decorativi', 'Simbolismo · sogno, allegoria, mistero', 'Fotomontaggio dada · ritagli, collage satirico', 'Espressionismo astratto · gesto violento, pennellate larghe', 'Pittura a campi di colore · grandi campi di colore', 'Astrattismo lirico · gesti leggeri, musica visiva', 'Arte naïf · ingenuo, dettagli minuti', 'Realismo americano · solitudine, luce radente', 'Iperrealismo · precisione estrema, riflessi', 'Nuova oggettività · realismo freddo, Weimar', 'Realismo magico · nitido, quiete strana', 'Minimalismo · essenziale, spazio vuoto', 'Spazialismo · tagli e buchi, monocromo', 'Informale materico · materia, sacchi, combustioni', 'Art brut · ossessivo, fuori dalle regole', 'Street art a stencil · stencil spray, ironia urbana', 'Graffiti · lettering wildstyle, spray', 'Pop surrealismo · dolce e inquietante, lucido', 'Thangka tibetano · simmetria sacra, oro', 'Miniatura persiana · giardini, colori gioiello', 'Miniatura ottomana · cronaca di corte, file ordinate', 'Minhwa coreano · pittura popolare, simboli augurali', "Emaki giapponese · rotolo narrativo, nuvole d'oro", 'Azulejos · piastrelle blu, cornici barocche', 'Batik · cera e tintura, motivi fitti', 'Arte popolare messicana · colori festosi, motivi fitti', 'Lacca di Palech · lacca nera, oro fiabesco', 'Lubok russo · stampa popolare colorata', 'Pittura etiope · occhi grandi, colori pieni', 'Pittura Warli · bianco su terra, figure a triangoli', 'Tessuto wax africano · motivi grandi, colori accesi', 'Pittura haitiana · giungla fitta, colori tropicali', 'Mola panamense · applicazione inversa, stoffe a strati', 'Stampa inuit · sagome nette, fondo bianco', 'Murale thailandese · tempio, oro e linee a zigzag', 'Wuxia · arti marziali, volo e nebbia', 'Fumetto bonelliano · bianco e nero, tratteggio', 'Horror a fumetti anni 50 · macabro, colori acidi', 'Graphic novel noir · bianco e nero estremo, rosso', 'Striscia da quotidiano · vignette in fila, battuta', 'Fumetto underground · tratteggio ossessivo, satira', 'Fumetto di supereroi · pose dinamiche, colori saturi', 'Copertina pulp · colori sgargianti, sensazionale', 'Fumetto umoristico italiano · caricatura, caos allegro', 'Shōjo manga · occhi scintillanti, romantico', 'Gekiga · realistico, crudo, inchiostro', 'Chibi · testoni, proporzioni buffe', 'Tavola botanica · precisione scientifica, acquerello', 'Tavola anatomica · spaccato, incisione', 'Tavola ornitologica · piumaggio, storia naturale', 'Figurino di moda · figure allungate, tessuti', 'Illustrazione editoriale · metafora visiva, colori piatti', 'Fiaba nordica · boschi muschiosi, folklore', 'Cartone anni 30 · arti di gomma, bianco e nero', 'Animazione anni 50 · forme geometriche, colori sfalsati', 'Animazione a ritagli · carta ritagliata, snodi', 'Render in argilla · grigio opaco, solo forme', 'Giocattolo in vinile · figura da collezione, lucido', 'Low poly · sfaccettature, triangoli', 'Voxel · cubetti, blocchi', 'Isometrico · proiezione isometrica, ordinato', 'Cel shading · ombre nette, contorni neri', '3D anni 90 · texture sgranate, poligoni', 'Grafica 8 bit · pochi colori, sprite', 'Icona 3D · forme morbide, lucido', 'Kawaii · faccine, colori tenui, dolce', 'Mattoncini · mattoncini a incastro', 'Carta ritagliata a strati · strati, profondità, ombre', 'Silhouette di carta · nero pieno, profilo', 'Origami · pieghe, sfaccettature', 'Quilling · strisce arrotolate, spirali', 'Feltro ad ago · lana, morbido, peloso', 'Lavoro a maglia · maglia, filato, punti', 'Punto croce · crocette, griglia, ricamo', 'Patchwork · toppe, stoffe, cuciture', 'Statua di marmo · marmo bianco, scultura classica', 'Bronzo · metallo fuso, patina', 'Porcellana bianca e blu · blu cobalto, smalto', 'Maiolica · ceramica dipinta, colori vivi', 'Terracotta robbiana · bianco su azzurro, ghirlande', 'Tarsia lignea · legni intarsiati, prospettiva', 'Pietre dure · pietre intarsiate, lucido', 'Vetro di Murano · vetro soffiato, trasparenze', 'Legno intagliato · intaglio, venature, sgorbia', 'Insegna al neon · tubi luminosi, linee', 'Scultura di ghiaccio · ghiaccio, trasparenza, gelo', 'Manifesto liberty italiano · linee floreali, litografia', 'Poster svizzero · griglia, tipografia, rigore', 'Poster di viaggio retrò · turismo, forme piatte', 'Insegna dipinta a mano · lettering, smalto, pennello', 'Etichetta vintage · cornici ornate, cromolitografia', 'Grafica vettoriale piatta · forme piatte, colori pieni', 'Adesivo · bordo bianco, vinile lucido', 'Memphis design · forme pop, motivi a contrasto', 'Aerografo anni 80 · sfumature, cromature', 'Disegno tecnico · proiezioni, quote, china', 'Mappa antica · cartografia, pergamena', 'Tatuaggio old school · contorni spessi, colori pieni', 'Copertina jazz anni 50 · foto virata, tipografia', 'Poster psichedelico · colori vibranti, scritte fuse', 'Fanzine punk · fotocopia, collage, caos', 'Locandina dipinta · pittura, titolo, cinema', 'Logo piatto · simbolo, spazio negativo', 'Carta da parati Arts and Crafts · motivo ripetuto, foglie', 'Cyberpunk · neon, distopia hi-tech', 'Steampunk · ottone, ingranaggi, vapore', 'Solarpunk · futuro verde, ottimista', 'Dieselpunk · acciaio, motori, guerra', 'Vaporwave · nostalgia digitale, pastello', 'Synthwave · neon anni 80, griglia', 'Fantasy oscuro · cupo, minaccioso', 'Horror gotico · candele, castelli, inquietudine', 'Orrore cosmico · immensità, terrore', 'Fantascienza retrò · razzi, età atomica', 'Afrofuturismo · tradizioni africane, futuro', 'Spazi liminali · luoghi vuoti, inquietudine', 'Post-apocalittico · rovine, polvere, ruggine', 'Fiaba gotica · macabro tenero, fiaba']
# Ingrandimento x4: programma DGL per i modelli ESRGAN e MoSR (dgl-templates/esrgan). L'immagine arriva in "upload".
_DGL_INGRANDIMENTO = """# version: 0.0.0
fn main(upload) {
    out = upscale(load_upscaler(@MODELLO@), image::decode(upload, channels = 3))
    return image::encode(out, format = "png", metadata = "")
}
"""

_DGL_RITOCCO = """var {
    weights = @PESI@
    negative_prompt = @NEGATIVO@
    seed = 42
    settings = {
        size = [@LATO@, @LATO@],
        steps = @PASSI@,
        strength = @FORZA@,
        cfg_scale = @CFG@,
        method = @METODO@,
        scheduler = @SCHEDULER@,
        mask_blur = 4
    }
}

fn latent_mask(mask, like) {
    shape = tensor::shape(like)
    w = shape[0]
    h = shape[1]
    batch = shape[3]
    resized = tensor::interpolate(image::to_f32(mask), size = [w, h], mode = "nearest")
    return tensor::broadcast_to(resized, [w, h, 1, batch])
}

fn slice_sigmas_by_strength(sigmas, strength) {
    steps = tensor::numel(sigmas) - 1
    retained = math::floor(steps * strength)
    return sigmas[steps - retained:]
}

fn dilate(mask) {
    return tensor::max_pool2d(mask, kernel = [4, 4], axes = [1, 2], padding_before = [2, 2], padding_after = [1, 1], pad_value = 0)
}

fn inpaint_patch(image, mask, unet, text, vae, prompt, negative_prompt, seed, settings) {
    pixels = image::to_f32(image)
    encode_rng = make_rng("cuda", seed = seed)
    base = vae_to_unet_latents(vae, vae_encode(vae, pixels, rng = encode_rng))
    latent_region = latent_mask(mask, like = base)
    rng = make_rng("cuda", seed = seed)
    pos = predictor(unet, encode_prompt(text, prompt), prediction = "eps")
    neg = predictor(unet, encode_prompt(text, negative_prompt), prediction = "eps")
    guided = cfg(pos, neg, scale = settings.cfg_scale)
    sigmas = slice_sigmas_by_strength(make_sigmas(guided, latent = base, scheduler = settings.scheduler, steps = settings.steps), strength = settings.strength)
    start = add_noise(guided, base, tensor::randn_like(base, rng = rng), sigma = sigmas[0])
    denoise_mask = tensor::max_pool2d(latent_region, kernel = [3, 3], padding_before = [1, 1])
    latent = sample(start, sigmas, predict = guided, method = settings.method, base = base, denoise_mask = denoise_mask, rng = rng)
    return vae_decode(vae, unet_to_vae_latents(vae, latent))
}

fn paste_region(canvas, patch, feather, origin, extent) {
    background = tensor::crop(canvas, axes = [1, 2], start = origin, size = extent)
    foreground = tensor::interpolate(patch, size = extent, axes = [1, 2], mode = "bilinear")
    mask = tensor::crop(feather, axes = [1, 2], start = origin, size = extent)
    weight = tensor::affine(tensor::cast(mask, "f32"), scale = 0.00392156862745098)
    blended = tensor::lerp(background, foreground, weight)
    y = origin[1]
    rows = tensor::crop(canvas, axes = [2], start = [y], size = [extent[1]])
    band = tensor::replace_slice(rows, blended, axis = 1, start = origin[0])
    return tensor::replace_slice(canvas, band, axis = 2, start = y)
}

fn refine_region(canvas, region, unet, text, vae, prompt, negative_prompt, seed, settings) {
    origin = region.box[:2]
    extent = region.box[2:4]
    channels = tensor::shape(canvas)[0]
    last = channels - 1
    rgb = tensor::index_select(canvas, axis = 0, indices = [0, math::min(1, last), math::min(2, last)])
    image_crop = tensor::crop(rgb, axes = [1, 2], start = origin, size = extent)
    mask_crop = tensor::crop(region.mask, axes = [1, 2], start = origin, size = extent)
    image = tensor::interpolate(image_crop, size = settings.size, axes = [1, 2], mode = "bilinear")
    mask = tensor::interpolate(mask_crop, size = settings.size, axes = [1, 2], mode = "nearest_exact")
    patch = inpaint_patch(image, mask, unet, text, vae, prompt, negative_prompt, seed + region.index, settings)
    radius = math::ceil(settings.mask_blur * 2.5)
    feather = tensor::gaussian_blur(region.mask, sigma = settings.mask_blur, radius = radius, axes = [1, 2])
    refined = paste_region(rgb, patch, feather, origin, extent)
    alpha = canvas[math::min(3, channels):]
    return tensor::concat([refined, alpha], axis = 0)
}

fn repair(image, detector, prompt, unet, text, vae, negative_prompt, seed, settings) {
    detections = detections::detect(detector, image, confidence = 0.3)
    selected = detections::filter(image, detections, top_k = 6)
    masks = map(detections::box_masks(image, selected), process = dilate)
    regions = regions::plan_mask_crops(masks, aspect = settings.size, padding = 32)
    return fold(regions, image, process = refine_region, unet = unet, text = text, vae = vae,
                prompt = prompt, negative_prompt = negative_prompt, seed = seed, settings = settings)
}

fn main(upload) {
    unet = load_unet(weights)
    text = load_text_encoder(weights)
    vae = load_vae(@VAE@)
    image0 = image::decode(upload, channels = 3)
@PASSAGGI@
    return image::encode(image@N@, format = "png", metadata = "")
}
"""

# Ingrandimento fine: programma DGL di SeedVR2 3B per sd-server (docs/dgl/seedvr2/seedvr2-3b-image-upscale.dgl ridotto a
# un fotogramma senza finestre; controllato con sd-cli -M dgl --check). L'immagine arriva come PNG in "upload"
# (input con nome, PR #2508); l'uscita è un PNG senza metadati (altrimenti dentro ci finirebbe tutto il programma).
_DGL_SEEDVR2 = """# version: 0.0.0
fn seedvr2_x(image, dit, vae, factor, rng) {
    frames = tensor::unsqueeze(image, axis = 3)
    shape = tensor::shape(frames)
    width = shape[1] * factor
    height = shape[2] * factor
    aligned_width = math::ceil_div(width, 16) * 16
    aligned_height = math::ceil_div(height, 16) * 16
    planar = tensor::permute(tensor::cast(frames, "f32"), axes = [1, 2, 3, 0])
    scaled = tensor::clamp(tensor::interpolate(tensor::div(planar, 255.0), [width, height], mode = "bicubic"), min = 0, max = 1)
    padded = tensor::pad(scaled, [0, aligned_width - width, 0, aligned_height - height])
    pixels = tensor::reshape(padded, [aligned_width, aligned_height, 1, 3, 1])
    encoded = vae_encode(vae, pixels, rng = rng, posterior = "mode")
    condition_latent = vae_to_dit_latents(vae, encoded)
    es = tensor::shape(encoded)
    mask = tensor::full([es[0], es[1], es[2], 1, es[4]], 1)
    condition = { crossattn = seedvr2::positive_embedding(dit), concat = tensor::concat([condition_latent, mask], axis = 3) }
    noise = tensor::randn_like(condition_latent, rng = rng)
    latent = sample(noise, tensor::vector([1.0, 0.0]), predict = predictor(dit, condition), method = "euler", rng = rng)
    decoded = vae_decode(vae, dit_to_vae_latents(vae, latent), dtype = "f32")
    cropped = tensor::crop(decoded, axes = [0, 1, 2], start = [0, 0, 0], size = [width, height, 1])
    planar_out = tensor::reshape(cropped, [width, height, 3])
    return tensor::cast(tensor::mul(tensor::permute(planar_out, axes = [2, 0, 1]), 255.0), "u8")
}
fn main(upload) {
    dit = load_dit("@DIT@")
    vae = load_vae("@VAE@")
    out = seedvr2_x(image::decode(upload, channels = 3), dit, vae, 2, make_rng("cuda", seed = @SEME@))
    return image::encode(out, format = "png", metadata = "")
}
"""
_PAROLE_FINE = ("fine", "detail", "detailed", "high", "best", "ai", "seedvr2", "seedvr", "dettagli", "alta", "massima")
# Testi che cambiano fra generazione e modifica
_TESTI = {
    False: {
        "titolo": "Immagine",
        "manca": "Manca la descrizione dell'immagine (prompt).",
        "non_inglese": "Prompt non in inglese: il modello della chat lo riscrive",
        "pronta": "Immagine pronta",
        "interrotta": "Immagine interrotta",
        "fallita": "Immagine non generata",
        "messaggio": (
            "The image is already visible in chat, with the generation times in the status line above it. "
            "Request complete: do not call again unless the user asked for several images. "
            "Reply briefly; do not create links or markdown images."
        ),
    },
    True: {
        "titolo": "Modifica",
        "manca": "Manca la descrizione della modifica (prompt).",
        "non_inglese": "Prompt non in inglese: il modello della chat lo riscrive",
        "pronta": "Modifica pronta",
        "interrotta": "Modifica interrotta",
        "fallita": "Immagine non modificata",
        "messaggio": (
            "The edited image is already visible in chat, with the editing times in the status line above it. "
            "Request complete: do not call again unless the user asked for several images. "
            "Reply briefly; do not create links or markdown images."
        ),
    },
}



# parole che in un prompt dicono «italiano» o «inglese». Si contano le occorrenze fuori dalle virgolette
# (le scritte da mettere nell'immagine restano nella loro lingua); niente «a», «in», «come», «dove», ambigue.
_PAROLE_ITALIANE = frozenset("""il lo la le gli un una uno e ed di da del dello della dei degli delle al allo alla ai agli
    alle dal dallo dalla dai dagli dalle nel nello nella nei negli nelle sul sullo sulla sui sugli sulle col coi per tra fra
    che chi cui con senza sopra sotto dentro fuori davanti dietro accanto vicino lontano intorno attorno mentre durante
    dopo anche molto poco tanto tutto tutti tutte questo questa questi queste quello quella quelli quelle suo sua
    suoi sue loro non ma oppure però si ci mi ti ne è sono ha hanno fa fanno essere stato stata mangia beve vola corre
    cammina guarda tiene indossa porta seduto seduta sdraiato sdraiata stile foto fotografia immagine disegno dipinto
    ritratto colori colore sfondo piccolo piccola piccoli grande grandi vecchio vecchia nuovo nuova bello bella brutto
    bianco bianca nero nera rosso rossa verde azzurro azzurra giallo gialla blu scuro scura chiaro chiara bambino bambina
    bambini ragazzo ragazza donna uomo persone gatto cane cavallo uccello drago casa castello cielo spiaggia montagna
    bosco foresta albero alberi fiori prato città strada notte giorno sera tramonto alba luna stelle pioggia neve
    nuvole acqua fuoco luce ombra""".split())
_PAROLE_INGLESI = frozenset("""the an of with and on at to from by for into onto over under behind near between while
    is are was its his her their this that these those wearing holding sitting standing very""".split())
# elisioni italiane: dell'albero, l'acqua, un'isola, c'è, quest'uomo
_ELISIONE = re.compile(r"(?<![^\W\d_])(?:l|un|dell|dall|nell|sull|all|coll|quest|quell|c|d|anch|dov|com)['’](?=[^\W\d_])", re.I)
# testo tra virgolette: "…", “…”, «…», ‘…’ e '…' (non gli apostrofi: prima e dopo non ci sono lettere)
_CITAZIONI = re.compile(r'"[^"\n]*"|“[^”\n]*”|«[^»\n]*»|‘[^’\n]*’|(?<![^\W\d_])\'[^\'\n]{1,120}\'(?![^\W\d_])')


def _non_inglese(testo: str) -> bool:
    """Vero se il prompt sembra in un'altra lingua: lettere ceche, un terzo delle lettere non latine, oppure almeno due
    segni d'italiano (parole comuni, elisioni, finali in à è ì ò ù) e più di quelli d'inglese. Il testo tra virgolette
    non conta. Nomi italiani in un prompt inglese («Piazza della Signoria», «Ponte Vecchio») non bastano: le parole
    inglesi intorno sono di più."""
    t = _CITAZIONI.sub(" ", str(testo or ""))
    if re.search(r"[ěščřžůňťďĚŠČŘŽŮŇŤĎ]", t):
        return True
    lettere = [c for c in t if c.isalpha()]
    if lettere and sum(1 for c in lettere if "LATIN" not in unicodedata.name(c, "")) / len(lettere) > 0.3:
        return True
    parole = re.findall(r"[^\W\d_]+", t.lower())
    italiano = sum(1 for p in parole if p in _PAROLE_ITALIANE or (len(p) > 1 and p[-1] in "àèìòù") or p == "è")
    italiano += len(_ELISIONE.findall(t))
    inglese = sum(1 for p in parole if p in _PAROLE_INGLESI)
    return italiano >= 2 and italiano > inglese

class _Segnaposto:
    """Tiene occupato il modello in llama-swap per tutta la durata di un lavoro, così le richieste che lo
    chiuderebbero (un altro modello dello stesso tipo, una chat che non ci sta in memoria) aspettano in coda.

    llama-swap non chiude un modello che ha richieste HTTP in corso: le richieste che lo dovrebbero sfrattare
    restano in coda (scheduler FIFO, verificato nel sorgente di llama-swap e provato). I lavori di
    sd-server, sa3-server e del servizio volti però sono asincroni (si avvia il lavoro e se ne chiede lo stato),
    quindi fra un controllo e l'altro llama-swap non vede niente in corso. Qui si tiene aperta per tutto il
    lavoro una POST con il corpo mandato un byte ogni 2 secondi (senza Content-Length: a pezzi): il server
    aspetta il resto del corpo e non fa niente, llama-swap la conta come richiesta in corso. Alla fine si
    chiude la connessione. Il percorso deve essere uno che legge il corpo prima di rispondere: per i server
    in cpp-httplib (sd-server, sa3-server) va bene qualsiasi percorso, per il servizio volti (aiohttp) serve
    una POST che legge il JSON.
    """

    def __init__(self, sessione, base: str, radice: str, percorso: str = "/llama-swap-segnaposto"):
        self._sessione = sessione
        self._base = base
        self._url = f"{radice}{percorso}"
        self._fine = asyncio.Event()
        self._compito = None

    async def __aenter__(self):
        self._compito = asyncio.ensure_future(self._tieni())
        await asyncio.sleep(0.3)  # arriva a llama-swap prima delle richieste del lavoro (stessa coda)
        return self

    async def __aexit__(self, *eccezione):
        await self.chiudi()
        return False

    async def chiudi(self):
        self._fine.set()
        if self._compito is not None and not self._compito.done():
            self._compito.cancel()
            await asyncio.gather(self._compito, return_exceptions=True)

    async def _corpo(self):
        while not self._fine.is_set():
            yield b" "
            try:
                await asyncio.wait_for(self._fine.wait(), 2)
            except asyncio.TimeoutError:
                pass

    async def _tieni(self):
        try:
            async with self._sessione.post(
                self._url,
                data=self._corpo(),
                headers={"Content-Type": "application/octet-stream"},
                timeout=aiohttp.ClientTimeout(total=None, sock_connect=10, sock_read=None),
            ) as risposta:
                await risposta.read()
        except (asyncio.CancelledError, Exception):
            return

    async def in_coda(self) -> bool:
        """True se llama-swap non sta caricando niente e tutti i modelli sono pronti: la richiesta aspetta che
        finisca un lavoro di un altro modello (mentre carica, il modello nuovo è "starting" e il vecchio "stopping")."""
        try:
            async with self._sessione.get(f"{self._base}/running", timeout=aiohttp.ClientTimeout(total=5)) as risposta:
                dati = await risposta.json(content_type=None)
            stati = [str(m.get("state") or "") for m in (dati.get("running") or [])]
            return bool(stati) and all(s == "ready" for s in stati)
        except Exception:
            return False


class ErroreImmagine(Exception):
    pass


class _Annullata(Exception):
    """l'utente non ha scelto il modello (Annulla, nessuna risposta): non si fa niente."""


def _durata(secondi: float) -> str:
    """'45 s', '1:05', '12:30'."""
    secondi = max(0, int(round(secondi)))
    if secondi < 60:
        return f"{secondi} s"
    return f"{secondi // 60}:{secondi % 60:02d}"


def _dimensioni(testo: str):
    m = re.match(r"^\s*(\d{2,5})\s*[x×*]\s*(\d{2,5})\s*$", str(testo or ""))
    return (int(m.group(1)), int(m.group(2))) if m else None


# Proporzioni e dimensione senza scrivere i pixel. Il modello della chat può
# passare aspect_ratio ("16:9", "verticale"...) e resolution ("small"/"medium"/"large"); in più due menu a
# tendina personali (UserValves, Chat Controls → Valves) valgono quando la richiesta non dice niente.
# Ordine: size esplicita > parametri della chiamata > menu dell'utente > dimensione predefinita della connessione.
_PREDEFINITO = "predefinito · dimensione della connessione (Admin → Images)"
_OPZIONI_FORMATO = [
    _PREDEFINITO,
    "quadrato · 1:1",
    "verticale · 2:3, ritratto",
    "verticale · 3:4",
    "verticale · 9:16, schermo del telefono",
    "orizzontale · 3:2, foto",
    "orizzontale · 4:3",
    "orizzontale · 16:9, schermo",
    "panoramico · 21:9",
]
_OPZIONI_DIMENSIONE = [
    _PREDEFINITO,
    "piccola · circa 512×512, la più rapida",
    "media · circa 768×768, circa 2 volte il tempo",
    "grande · circa 1024×1024, circa 4 volte il tempo",
]
_AREE = {"piccola": 512 * 512, "media": 768 * 768, "grande": 1024 * 1024}
_PAROLE_DIMENSIONE = {
    "small": "piccola", "piccola": "piccola", "piccolo": "piccola", "s": "piccola", "low": "piccola", "fast": "piccola",
    "medium": "media", "media": "media", "medio": "media", "m": "media", "normal": "media",
    "large": "grande", "grande": "grande", "big": "grande", "l": "grande", "high": "grande", "hd": "grande",
}  # fmt: skip
_PAROLE_FORMATO = {
    "square": (1, 1), "quadrato": (1, 1), "quadrata": (1, 1),
    "portrait": (2, 3), "verticale": (2, 3), "vertical": (2, 3), "ritratto": (2, 3),
    "phone": (9, 16), "story": (9, 16), "telefono": (9, 16),
    "landscape": (3, 2), "orizzontale": (3, 2), "horizontal": (3, 2), "foto": (3, 2), "photo": (3, 2),
    "wide": (16, 9), "widescreen": (16, 9), "schermo": (16, 9),
    "panoramic": (21, 9), "panorama": (21, 9), "panoramico": (21, 9), "panoramica": (21, 9), "cinema": (21, 9),
}  # fmt: skip


def _valvola_utente(__user__, nome: str) -> str:
    """Una preferenza dell'utente: Open WebUI passa le UserValves come oggetto o come dizionario."""
    valvole = (__user__ or {}).get("valves") if isinstance(__user__, dict) else None
    if isinstance(valvole, dict):
        return str(valvole.get(nome) or "")
    return str(getattr(valvole, nome, "") or "")


def _proporzione(testo: str):
    """(larghezza, altezza) relative da "16:9", "16x9", "1.78", "verticale", "orizzontale · 3:2"...; None se non si capisce."""
    testo = str(testo or "").strip().lower()
    if not testo or testo.startswith("predefinit"):
        return None
    m = re.search(r"(\d+(?:[.,]\d+)?)\s*[:/x×]\s*(\d+(?:[.,]\d+)?)", testo)
    if m:
        a, b = float(m.group(1).replace(",", ".")), float(m.group(2).replace(",", "."))
        if a > 0 and b > 0:
            return (a, b)
    m = re.fullmatch(r"(\d+(?:[.,]\d+)?)", testo)
    if m and float(m.group(1).replace(",", ".")) > 0:
        return (float(m.group(1).replace(",", ".")), 1.0)
    for parola in re.findall(r"[a-zà-ù]+", testo):
        if parola in _PAROLE_FORMATO:
            return _PAROLE_FORMATO[parola]
    return None


def _livello_dimensione(testo: str):
    """'piccola' / 'media' / 'grande' da "small", "media · circa 768×768", "L"...; None se non si capisce."""
    testo = str(testo or "").strip().lower()
    if not testo or testo.startswith("predefinit"):
        return None
    for parola in re.findall(r"[a-zà-ù]+", testo):
        if parola in _PAROLE_DIMENSIONE:
            return _PAROLE_DIMENSIONE[parola]
    return None


def _da_area(area: float, proporzione) -> tuple:
    """Larghezza e altezza (non arrotondate) con quell'area e quelle proporzioni; rapporto limitato fra 1:3 e 3:1."""
    a, b = proporzione
    rapporto = min(3.0, max(1 / 3, a / b))
    larghezza = math.sqrt(area * rapporto)
    return larghezza, larghezza / rapporto


def _arrotonda(valore: int, multiplo: int) -> int:
    multiplo = max(1, int(multiplo or 1))
    return max(multiplo, int(round(valore / multiplo)) * multiplo)


def _numero(valore) -> float:
    """Numero da quello che scrive il modello della chat: 4, "4", "4x", "x2", None -> 4.0, 4.0, 4.0, 2.0, 0.0."""
    m = re.search(r"\d+(?:[.,]\d+)?", str(valore if valore is not None else ""))
    return float(m.group(0).replace(",", ".")) if m else 0.0


def _lista_url(valore) -> list:
    """image_urls come arriva dal modello della chat: lista, stringa singola o lista scritta come testo JSON."""
    if valore is None:
        return []
    if isinstance(valore, str):
        testo = valore.strip()
        if testo.startswith("["):
            try:
                valore = json.loads(testo)
            except ValueError:
                valore = [testo]
        else:
            valore = [testo]
    if not isinstance(valore, (list, tuple)):
        valore = [valore]
    return [str(voce).strip() for voce in valore if isinstance(voce, (str, int)) and str(voce).strip()]


def _apri_immagine(dati: bytes):
    """Immagine Pillow in RGB (o RGBA se ha trasparenza), già raddrizzata secondo l'EXIF come fa Open WebUI prima di una modifica."""
    from PIL import Image, ImageOps

    immagine = Image.open(io.BytesIO(dati))
    immagine.seek(0)  # delle immagini animate si usa il primo fotogramma
    immagine = ImageOps.exif_transpose(immagine)
    trasparente = immagine.mode in ("RGBA", "LA", "PA") or "transparency" in immagine.info
    return immagine.convert("RGBA" if trasparente else "RGB")


def _dimensioni_riferimento(larghezza: int, altezza: int, area_risultato: int):
    """Le dimensioni a cui sd-server porta un'immagine di partenza prima di codificarla: l'area del risultato
    (al massimo 1024x1024) con le proporzioni dell'immagine, a multipli di 16 (src/pipeline/image.cpp, resize_before_vae)."""
    area = min(1024 * 1024, area_risultato)
    lato = math.sqrt(area * larghezza / altezza)
    return (max(16, math.floor(lato / 16 + 0.5) * 16), max(16, math.floor(lato * altezza / larghezza / 16 + 0.5) * 16))


def _png(immagine, esatte=None, senza_alfa: bool = False):
    """(PNG, larghezza, altezza); con 'esatte' l'immagine viene prima portata a quelle dimensioni (filtro Lanczos)."""
    from PIL import Image

    if senza_alfa and immagine.mode != "RGB":
        sfondo = Image.new("RGB", immagine.size, (255, 255, 255))
        sfondo.paste(immagine, mask=immagine.getchannel("A"))
        immagine = sfondo
    if esatte and immagine.size != tuple(esatte):
        immagine = immagine.resize(tuple(esatte), Image.LANCZOS)
    uscita = io.BytesIO()
    immagine.save(uscita, format="PNG")
    return uscita.getvalue(), immagine.width, immagine.height


def _pixel_1024(immagine) -> bytes:
    """I pixel RGB dell'immagine portata a 1024×1024 (bilineare), come li vuole BiRefNet; la trasparenza diventa nero."""
    from PIL import Image

    return immagine.convert("RGB").resize((1024, 1024), Image.BILINEAR).tobytes()


def _ritaglia(immagine, maschera: bytes):
    """(PNG RGBA con la maschera di BiRefNet come trasparenza, % di pixel tenuti). Se l'immagine era già trasparente
    vale la più restrittiva delle due."""
    from PIL import Image, ImageChops

    alfa = Image.frombytes("L", (1024, 1024), maschera).resize(immagine.size, Image.BILINEAR)
    rgba = immagine.convert("RGBA")
    if immagine.mode == "RGBA":
        alfa = ImageChops.darker(alfa, immagine.getchannel("A"))
    rgba.putalpha(alfa)
    istogramma = alfa.histogram()
    quota = 100.0 * sum(istogramma[128:]) / max(1, immagine.width * immagine.height)
    uscita = io.BytesIO()
    rgba.save(uscita, format="PNG")
    return uscita.getvalue(), quota


def _tela_svg(immagine) -> bytes:
    """PNG 2048×2048 come lo vuole Unlimited-SVG: trasparenza su bianco, proporzioni tenute, bordi grigi (127)."""
    from PIL import Image, ImageOps

    rgba = immagine.convert("RGBA")
    bianca = Image.new("RGB", rgba.size, (255, 255, 255))
    bianca.paste(rgba, mask=rgba.getchannel("A"))
    uscita = io.BytesIO()
    ImageOps.pad(bianca, (2048, 2048), method=Image.Resampling.BICUBIC, color=(127, 127, 127)).save(uscita, format="PNG")
    return uscita.getvalue()


def _in_ciclo(testo: str) -> bool:
    """Vero se il modello sta ripetendo lo stesso pezzo di codice (gli ultimi 160 caratteri 12 volte negli ultimi 8000)."""
    return len(testo) > 8000 and testo[-8000:].count(testo[-160:]) >= 12


_SVG_FATTI = {}  # id della risposta -> impronte delle immagini già convertite: una conversione per immagine a ogni richiesta


def _attributi_unici(codice: str) -> str:
    """Tiene solo il primo di ogni attributo ripetuto nello stesso elemento: in XML è un errore che annulla tutto il disegno."""
    def elemento(m):
        visti = set()

        def attributo(a):
            doppio = a.group(1) in visti
            visti.add(a.group(1))
            return "" if doppio else a.group(0)

        return re.sub(r"""\s+([\w:.-]+)\s*=\s*("[^"]*"|'[^']*')""", attributo, m.group(0))

    return re.sub(r"""<[A-Za-z][^\s<>/]*(?:\s+[\w:.-]+\s*=\s*(?:"[^"]*"|'[^']*'))+""", elemento, codice)


def _svg_pulito(testo: str, larghezza: int, altezza: int):
    """(codice SVG, completo, numero di elementi) dalla risposta di Unlimited-SVG, ritagliato sulle proporzioni dell'immagine.
    Un codice interrotto si chiude all'ultimo elemento finito. Niente script, HTML dentro l'SVG né collegamenti esterni."""
    import xml.etree.ElementTree as ET

    inizio = testo.find("<svg")
    if inizio < 0:
        raise ErroreImmagine("il modello non ha scritto codice SVG per questa immagine.")
    fine = testo.rfind("</svg>")
    completo = fine > inizio
    codice = testo[inizio : fine + 6] if completo else testo[inizio : testo.rfind(">") + 1]
    codice = re.sub(r"&(?!#?\w+;)", "&amp;", codice)
    if re.search(r"<!(DOCTYPE|ENTITY)", codice, re.I):
        raise ErroreImmagine("il codice SVG contiene dichiarazioni non ammesse.")
    apertura = codice[: codice.find(">") + 1]
    if "xmlns=" not in apertura:
        codice = codice.replace("<svg", '<svg xmlns="http://www.w3.org/2000/svg"', 1)
    if "xlink:" in codice and "xmlns:xlink" not in apertura:
        codice = codice.replace("<svg", '<svg xmlns:xlink="http://www.w3.org/1999/xlink"', 1)
    if not completo:
        aperti = []
        for chiude, nome, vuoto in re.findall(r"<(/?)([A-Za-z][\w:.-]*)[^<>]*?(/?)>", codice):
            if chiude:
                while aperti and aperti.pop() != nome:
                    pass
            elif not vuoto:
                aperti.append(nome)
        codice += "".join(f"</{nome}>" for nome in reversed(aperti))
    try:
        radice = ET.fromstring(_attributi_unici(codice))
    except ET.ParseError as errore:
        raise ErroreImmagine(f"il codice SVG scritto dal modello non è valido ({errore}).") from None
    vietati = {"script", "foreignObject", "iframe", "object", "embed"}
    for padre in list(radice.iter()):
        for figlio in list(padre):
            if str(figlio.tag).rsplit("}", 1)[-1] in vietati:
                padre.remove(figlio)
        for attributo in list(padre.attrib):
            nome, valore = attributo.rsplit("}", 1)[-1].lower(), padre.attrib[attributo].strip().lower()
            if nome.startswith("on") or (nome == "href" and not valore.startswith(("#", "data:image/"))):
                del padre.attrib[attributo]
    # la tela è quadrata: si tiene solo la fascia con l'immagine
    numeri = [float(x) for x in re.findall(r"-?\d+(?:\.\d+)?", radice.get("viewBox") or "")]
    if len(numeri) != 4:
        lati = [float(m.group(0)) if (m := re.match(r"\d+(?:\.\d+)?", radice.get(k) or "")) else 1024.0 for k in ("width", "height")]
        numeri = [0.0, 0.0, *lati]
    x, y, w, h = numeri
    if w > 0 and abs(w - h) < 0.01 * w:
        nuova_w, nuova_h = (w, w * altezza / larghezza) if larghezza >= altezza else (h * larghezza / altezza, h)
        x, y, w, h = x + (w - nuova_w) / 2, y + (h - nuova_h) / 2, nuova_w, nuova_h
    radice.set("viewBox", " ".join(f"{n:g}" for n in (round(x, 2), round(y, 2), round(w, 2), round(h, 2))))
    radice.set("width", f"{w:.0f}")
    radice.set("height", f"{h:.0f}")
    ET.register_namespace("", "http://www.w3.org/2000/svg")
    ET.register_namespace("xlink", "http://www.w3.org/1999/xlink")
    elementi = sum(1 for _ in radice.iter()) - 1
    if elementi < 1:
        raise ErroreImmagine("il modello ha scritto un SVG vuoto.")
    return ET.tostring(radice, encoding="unicode"), completo, elementi


def _pannello_svg(codice: str, nome: str) -> str:
    """Pagina dell'embed: anteprima (come immagine, quindi senza script) e pulsante per scaricare il file."""
    dati = base64.b64encode(codice.encode("utf-8")).decode("ascii")
    peso = max(1, round(len(codice.encode("utf-8")) / 1024))
    return f"""<!DOCTYPE html><html><head><meta charset="utf-8"><style>
:root{{color-scheme:light dark}}body{{margin:0;padding:10px;font:14px system-ui,sans-serif;background:transparent}}
img{{display:block;max-width:100%;max-height:520px;margin:0 0 10px;border-radius:8px;background:
repeating-conic-gradient(#8883 0 25%,#fff3 0 50%) 0 0/16px 16px}}
a{{display:inline-block;padding:6px 12px;border:1px solid #8886;border-radius:8px;text-decoration:none;color:inherit}}
small{{opacity:.65}}</style></head><body><img alt="{nome}" src="data:image/svg+xml;base64,{dati}">
<a download="{nome}" href="data:image/svg+xml;base64,{dati}">🖼️ {nome} <small>{peso} KB</small></a>
<script>const m=()=>parent.postMessage({{type:"iframe:height",height:Math.ceil(document.body.getBoundingClientRect().height)+4}},"*");
addEventListener("load",m);new ResizeObserver(m).observe(document.body)</script></body></html>"""



# ----------------------------------------------------------------------
# scritte (image_with_text, solo nello strumento 🔤 Lettering)
# ----------------------------------------------------------------------
# Posizione della scritta: parole (inglesi e italiane) -> chiave. Senza posizione: in alto.
_POSIZIONI = (
    ("top", ("top", "upper", "above", "header", "sky", "alto", "sopra", "cima", "testa")),
    ("bottom", ("bottom", "lower", "below", "footer", "basso", "sotto", "fondo", "piede")),
    ("center", ("center", "centre", "middle", "centro", "mezzo", "centrale")),
    ("left", ("left", "sinistra")),
    ("right", ("right", "destra")),
)
_FRASI_POSIZIONE = {
    "top": "at the top of the image", "bottom": "at the bottom of the image", "center": "in the center of the image",
    "left": "on the left side of the image", "right": "on the right side of the image",
}


def _chiave_posizione(posizione: str):
    """'top', 'bottom', 'center', 'left', 'right' oppure None (posizione descritta, es. «on the shop sign»)."""
    p = str(posizione or "").strip().lower()
    if not p:
        return "top"
    parole = set(re.findall(r"[^\W\d_]+", p))
    for chiave, sinonimi in _POSIZIONI:
        if parole & set(sinonimi):
            # «on the sign at the top»: se c'è anche altro che una posizione, la descrizione resta per il prompt
            return chiave
    return None


def _posizione_semplice(posizione: str):
    """La chiave se la posizione è solo una posizione («top», «at the bottom», «in alto»), None se descrive un posto
    («on the shop sign above the door»): lì la scritta può stare ovunque nell'immagine."""
    p = str(posizione or "").strip()
    parole = re.findall(r"[^\W\d_]+", p.lower())
    semplici = {"at", "the", "in", "on", "a", "of", "image", "picture", "side", "part", "area"}
    chiave = _chiave_posizione(p)
    return chiave if chiave and len([x for x in parole if x not in semplici]) <= 1 else None


def _frase_posizione(posizione: str) -> str:
    """La posizione per il prompt: una posizione semplice («top», «in alto») diventa la frase inglese, il resto resta com'è."""
    p = str(posizione or "").strip()
    parole = re.findall(r"[^\W\d_]+", p.lower())
    chiave = _posizione_semplice(p)
    if chiave:
        return _FRASI_POSIZIONE[chiave]
    if p and parole and parole[0] not in ("at", "in", "on", "over", "under", "above", "below", "across", "along", "inside", "near", "around", "between", "behind"):
        return f"at the {p}"
    return p


def _zona_scritta(posizione: str, larghezza: int, altezza: int):
    """Il riquadro (x0, y0, x1, y1) in cui una scritta può cambiare l'immagine; None = tutta l'immagine."""
    chiave = _posizione_semplice(posizione)
    w, h = larghezza, altezza
    return {
        "top": (0, 0, w, int(h * 0.5)), "bottom": (0, int(h * 0.5), w, h), "center": (0, int(h * 0.15), w, int(h * 0.85)),
        "left": (0, 0, int(w * 0.6), h), "right": (int(w * 0.4), 0, w, h),
    }.get(chiave)


def _normale_scritta(testo: str) -> str:
    """Per confrontare scritte: lettere (accenti compresi) e cifre, minuscole, senza spazi né punteggiatura."""
    t = unicodedata.normalize("NFC", str(testo or "")).casefold()
    return "".join(c for c in t if c.isalnum())


def _scritta_giusta(attesa: str, letta: str):
    """(giusta, somiglianza 0-1): giusta se la scritta chiesta compare intera in quella letta (maiuscole, spazi e
    punteggiatura non contano; gli accenti sì). La somiglianza è sul pezzo letto più simile."""
    import difflib

    a, l = _normale_scritta(attesa), _normale_scritta(letta)
    if not a:
        return True, 1.0
    if a in l:
        return True, 1.0
    if not l:
        return False, 0.0
    migliore = difflib.SequenceMatcher(None, a, l).ratio()
    if len(l) > len(a):
        for i in range(0, len(l) - len(a) + 1):
            migliore = max(migliore, difflib.SequenceMatcher(None, a, l[i:i + len(a)]).ratio())
    return False, round(migliore, 3)


def _ricuci(base, modificata, zona, soglia: float):
    """Rimette sulla scena di partenza solo la parte che la modifica ha cambiato (la scritta), con bordi sfumati.
    Restituisce (immagine, frazione dell'immagine presa dalla modifica)."""
    import numpy as np
    from PIL import Image, ImageFilter

    a = base.convert("RGB")
    b = modificata.convert("RGB")
    if b.size != a.size:
        b = b.resize(a.size, Image.LANCZOS)
    lato = min(a.size)
    diff = np.abs(np.asarray(a, dtype=np.int16) - np.asarray(b, dtype=np.int16)).max(axis=2).astype(np.uint8)
    diff = np.asarray(Image.fromarray(diff).filter(ImageFilter.GaussianBlur(max(1.0, lato / 400))))
    maschera = diff > max(1.0, float(soglia))
    if zona:
        x0, y0, x1, y1 = zona
        fuori = np.ones_like(maschera)
        fuori[y0:y1, x0:x1] = False
        maschera[fuori] = False
    m = Image.fromarray((maschera * 255).astype(np.uint8))
    dilata = max(3, int(lato * 0.012)) | 1
    m = m.filter(ImageFilter.MaxFilter(dilata)).filter(ImageFilter.GaussianBlur(max(1.5, lato / 250)))
    frazione = float(np.asarray(m, dtype=np.float32).mean() / 255.0)
    risultato = Image.composite(b, a, m)
    if base.mode == "RGBA":
        risultato.putalpha(base.getchannel("A"))
    return risultato, frazione


def _caratteri(valvola: str):
    """[(parole chiave, file, peso o None)] dalla valvola caratteri ('parola,parola=file[:peso]; ...'); il primo è quello di norma."""
    voci = []
    for voce in str(valvola or "").split(";"):
        if "=" not in voce:
            continue
        parole, file = voce.split("=", 1)
        file, _, peso = file.strip().partition(":")
        voci.append(([p.strip().lower() for p in parole.split(",") if p.strip()], file.strip(), int(peso) if peso.strip().isdigit() else None))
    return voci


def _scegli_carattere(aspetto: str, cartella: str, valvola: str):
    """(percorso, peso, nome) del carattere per l'aspetto chiesto («bold serif», «handwritten»...). Senza file: DejaVu."""
    import os

    voci = _caratteri(valvola)
    testo = f" {str(aspetto or '').lower()} "
    scelta = None
    for parole, file, peso in voci:
        if any(re.search(r"(?<![a-z])" + re.escape(p) + r"(?![a-z])", testo) for p in parole):
            scelta = (file, peso)
            break
    if scelta is None and voci:
        scelta = (voci[0][1], voci[0][2])
    if scelta:
        percorso = os.path.join(str(cartella or ""), scelta[0])
        if os.path.isfile(percorso):
            return percorso, scelta[1], os.path.splitext(scelta[0])[0].replace("-VF", "").replace("-Regular", "")
    return "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", None, "DejaVu Sans Bold"


def _colore_scritta(aspetto: str):
    """Il primo nome di colore CSS nell'aspetto chiesto («red», «gold»...), o None."""
    from PIL import ImageColor

    for parola in re.findall(r"[a-z]+", str(aspetto or "").lower()):
        if parola in ImageColor.colormap:
            return ImageColor.getrgb(parola)
    return None


def _sovrapponi_scritta(immagine, testo: str, posizione: str, aspetto: str, cartella: str, valvola: str):
    """La strada sicura: la scritta composta con un carattere vero, centrata nella zona chiesta, con contorno e ombra.
    Restituisce (immagine, nome del carattere)."""
    from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageStat

    img = immagine.convert("RGB")
    w, h = img.size
    chiave = _chiave_posizione(posizione) or "top"
    riquadro = {
        "top": (0.06, 0.04, 0.94, 0.32), "bottom": (0.06, 0.68, 0.94, 0.96), "center": (0.08, 0.3, 0.92, 0.7),
        "left": (0.05, 0.1, 0.5, 0.9), "right": (0.5, 0.1, 0.95, 0.9),
    }[chiave]
    x0, y0, x1, y1 = int(riquadro[0] * w), int(riquadro[1] * h), int(riquadro[2] * w), int(riquadro[3] * h)
    percorso, peso, nome = _scegli_carattere(aspetto, cartella, valvola)

    def carattere(dimensione):
        f = ImageFont.truetype(percorso, dimensione)
        if peso:
            try:
                f.set_variation_by_axes([peso])
            except Exception:
                pass
        return f

    def a_capo(f, larghezza_max):
        righe = []
        for paragrafo in str(testo).split("\n"):
            parole, riga = paragrafo.split(), ""
            for parola in parole:
                prova = f"{riga} {parola}".strip()
                if not riga or f.getlength(prova) <= larghezza_max:
                    riga = prova
                else:
                    righe.append(riga)
                    riga = parola
            righe.append(riga)
        return righe

    larghezza_max, altezza_max = x1 - x0, y1 - y0
    dimensione = max(12, int(altezza_max * 0.9))
    while True:
        f = carattere(dimensione)
        righe = a_capo(f, larghezza_max)
        interlinea = int(dimensione * 1.15)
        larga = max(f.getlength(r) for r in righe) if righe else 0
        if (larga <= larghezza_max and interlinea * len(righe) <= altezza_max) or dimensione <= 12:
            break
        dimensione = max(12, int(dimensione * 0.93))
    if len(righe) > 1:
        # righe bilanciate: la larghezza più stretta che dà lo stesso numero di righe («è arrivata / la neve»)
        basso, alto = 1.0, float(larghezza_max)
        for _ in range(12):
            mezzo = (basso + alto) / 2
            if len(a_capo(f, mezzo)) <= len(righe):
                alto = mezzo
            else:
                basso = mezzo
        righe = a_capo(f, alto)

    zona = img.crop((x0, y0, x1, y1)).convert("L")
    chiaro = ImageStat.Stat(zona).mean[0] > 150
    colore = _colore_scritta(aspetto) or ((20, 20, 20) if chiaro else (255, 255, 255))
    luce = 0.299 * colore[0] + 0.587 * colore[1] + 0.114 * colore[2]
    contorno = (0, 0, 0) if luce > 128 else (255, 255, 255)
    spessore = max(1, dimensione // 18)

    altezza_testo = interlinea * len(righe)
    y = y0 + (altezza_max - altezza_testo) // 2
    posti = []
    for r in righe:
        larga = f.getlength(r)
        x = x0 + (larghezza_max - larga) / 2 if chiave in ("top", "bottom", "center") else (x0 if chiave == "left" else x1 - larga)
        posti.append((x, y, r))
        y += interlinea

    ombra = Image.new("RGBA", img.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(ombra)
    scarto = max(1, dimensione // 22)
    for x, y, r in posti:
        d.text((x + scarto, y + scarto), r, font=f, fill=contorno + (150,), stroke_width=spessore, stroke_fill=contorno + (150,))
    ombra = ombra.filter(ImageFilter.GaussianBlur(max(1, dimensione // 14)))
    risultato = Image.alpha_composite(img.convert("RGBA"), ombra)
    d = ImageDraw.Draw(risultato)
    for x, y, r in posti:
        d.text((x, y), r, font=f, fill=colore + (255,), stroke_width=spessore, stroke_fill=contorno + (255,))
    risultato = risultato.convert("RGB")
    if immagine.mode == "RGBA":
        risultato.putalpha(immagine.getchannel("A"))
    return risultato, nome


# Richiesta di lettura per la verifica: il modello non sa che cosa dovrebbe esserci scritto.
_PROMPT_LETTURA = ("Transcribe all the text written in this image exactly as it appears: same letters, accents, punctuation "
                   "and line breaks. Do not correct spelling, do not translate, do not add anything. Reply with the "
                   "transcription only; if there is no text, reply NONE.")


# riscrittura delle scritte (🔤 Lettering acceso). Segno nel prompt di sistema che dice che l'interruttore è acceso
# (la riga di owui/sito.py comincia così), per quando __metadata__ non porta interruttori_attivi.
_SEGNO_LETTERING = "Lettering is on"
_OCR = None


def _motore_ocr():
    """RapidOCR del container di Open WebUI (PP-OCR con onnxruntime), creato una volta sola."""
    global _OCR
    if _OCR is None:
        from rapidocr import RapidOCR

        _OCR = RapidOCR(params={"Global.log_level": "warning", "Global.text_score": 0.0,
                                "Det.box_thresh": 0.4, "Det.limit_side_len": 960})
    return _OCR


def _righe_di_testo(immagine):
    """[(x0, y0, x1, y1, letto, punteggio)] delle righe di testo trovate, in pixel dell'immagine."""
    import numpy as np

    img = np.array(immagine.convert("RGB"))[:, :, ::-1]
    r = _motore_ocr()(img, use_det=True, use_cls=False, use_rec=True)
    righe = []
    for scatola, testo, punteggio in zip(r.boxes if r.boxes is not None else [], r.txts or [], r.scores or []):
        xs, ys = [p[0] for p in scatola], [p[1] for p in scatola]
        x0, y0, x1, y1 = int(min(xs)), int(min(ys)), int(max(xs)) + 1, int(max(ys)) + 1
        if x1 - x0 >= 6 and y1 - y0 >= 6:
            righe.append((x0, y0, x1, y1, str(testo), float(punteggio)))
    return righe


def _unisci_sulla_riga(righe):
    """Pezzi della stessa riga (stessa altezza, poco spazio in mezzo) in una riga sola; le righe verticali (quote
    ruotate, lettere alte e strette) si tolgono: restano come sono."""
    unite = []
    for r in sorted(righe, key=lambda r: (r[0], r[1])):
        x0, y0, x1, y1, testo, punteggio = r
        h = y1 - y0
        for i, u in enumerate(unite):
            ux0, uy0, ux1, uy1, ut, up = u
            uh = uy1 - uy0
            if min(y1, uy1) - max(y0, uy0) > 0.6 * min(h, uh) and x0 <= ux1 + 1.2 * max(h, uh) and x1 >= ux0:
                unite[i] = (ux0, min(y0, uy0), max(x1, ux1), max(y1, uy1), f"{ut} {testo}", min(up, punteggio))
                break
        else:
            unite.append(r)
    return [r for r in unite if (r[3] - r[1]) <= 1.3 * (r[2] - r[0])]


def _blocchi_di_testo(righe):
    """Righe una sotto l'altra, allineate e alte uguali in blocchi: [{"box": (x0, y0, x1, y1), "righe": [...]}]."""
    blocchi = []
    for riga in sorted(righe, key=lambda r: (r[1], r[0])):
        x0, y0, x1, y1 = riga[:4]
        h = y1 - y0
        for b in blocchi:
            ultima = b["righe"][-1]
            bx0, by0, bx1, by1 = b["box"]
            uh = ultima[3] - ultima[1]
            if (-0.5 * h <= y0 - ultima[3] <= 0.9 * max(h, uh)
                    and (min(x1, bx1) - max(x0, bx0) > 0 or abs(x0 - bx0) < 2 * h)
                    and max(h, uh) / max(1, min(h, uh)) < 1.7):
                b["righe"].append(riga)
                b["box"] = (min(bx0, x0), min(by0, y0), max(bx1, x1), max(by1, y1))
                break
        else:
            blocchi.append({"box": (x0, y0, x1, y1), "righe": [riga]})
    return blocchi


def _foglio_numerato(immagine, blocchi, lato_max: int = 1280) -> bytes:
    """PNG dell'immagine con i blocchi in riquadri rossi numerati, per il modello che scrive i testi."""
    from PIL import Image, ImageDraw, ImageFont

    img = immagine.convert("RGB").copy()
    scala = min(1.0, lato_max / max(img.size))
    if scala < 1.0:
        img = img.resize((round(img.width * scala), round(img.height * scala)), Image.LANCZOS)
    d = ImageDraw.Draw(img)
    try:
        f = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 13)
    except Exception:
        f = ImageFont.load_default()
    for i, b in enumerate(blocchi, 1):
        x0, y0, x1, y1 = (round(c * scala) for c in b["box"])
        d.rectangle((x0 - 2, y0 - 2, x1 + 2, y1 + 2), outline=(255, 0, 0), width=2)
        lx, ly = x0 - 2, max(0, y0 - 17)
        d.rectangle((lx, ly, lx + f.getlength(str(i)) + 4, ly + 15), fill=(255, 0, 0))
        d.text((lx + 2, ly), str(i), font=f, fill=(255, 255, 255))
    uscita = io.BytesIO()
    img.save(uscita, format="PNG")
    return uscita.getvalue()


def _lingua_richiesta(testo: str) -> str:
    t = _CITAZIONI.sub(" ", str(testo or ""))
    parole = re.findall(r"[^\W\d_]+", t.lower())
    italiano = sum(1 for p in parole if p in _PAROLE_ITALIANE or (len(p) > 1 and p[-1] in "àèìòù")) + len(_ELISIONE.findall(t))
    inglese = sum(1 for p in parole if p in _PAROLE_INGLESI)
    if italiano > inglese:
        return "Italian"
    return "English" if inglese > italiano else "the language of the user's request"


def _richiesta_testi(blocchi, messaggio: str, prompt: str, aspetti: list) -> str:
    elenco = []
    for i, b in enumerate(blocchi, 1):
        n = len(b["righe"])
        caratteri = max(max(1, round((r[2] - r[0]) / max(1.0, (r[3] - r[1]) * 0.55))) for r in b["righe"])
        letto = " / ".join(r[4] for r in b["righe"])[:80]
        elenco.append(f'{i}: {n} line{"s" if n > 1 else ""}, at most ~{caratteri} characters per line; now reads "{letto}"')
    return (
        "An image model made this picture, but it cannot spell: the text inside the numbered red boxes is garbled. "
        "Write the right text for every box.\n\n"
        f"The user asked: «{messaggio}»\n"
        f"(Prompt given to the image model, only to understand the picture: «{prompt}»)\n\n"
        f"Write every text in {_lingua_richiesta(messaggio)}, never in another language, and do exactly what the user asked "
        "about the texts (if they want them funny, surreal or in a certain tone, every single label must be like that: "
        "clever and coherent with the part it labels, never random words). Texts in quotes in the user's message or in "
        "the prompt were written for this picture: use them exactly, each on the box of the part it names (shorten only "
        "if it cannot fit), and write the other boxes in the same tone.\n\n"
        "Boxes:\n" + "\n".join(elenco) + "\n\n"
        "Rules:\n"
        "- Look at what each box labels (its place, the line or arrow next to it, the nearby part) and write a fitting "
        "text: a title for a big heading, a short name for a part, a note for a note.\n"
        "- A box with room for only 1-4 characters is a dimension or a reference mark: write a number (with its unit if "
        "there is room), never a random letter; vary the numbers.\n"
        "- Respect the line count and characters per line of each box (fewer is fine). Separate lines with \\n.\n"
        "- \"=\" keeps a box unchanged: use it when its text is already right and meaningful in that language, or when "
        "the box holds no text at all (a drawing detail, a texture).\n"
        "- \"\" (empty) erases a box whose text should not be there.\n"
        f"- Choose the lettering that suits the image, one of: {'; '.join(aspetti)}.\n\n"
        'Reply with JSON only: {"font": "...", "boxes": {"1": "...", "2": "..."}}'
    )


def _json_risposta(testo: str) -> dict:
    testo = re.sub(r"^```(?:json)?|```$", "", str(testo or "").strip(), flags=re.M).strip()
    inizio, fine = testo.find("{"), testo.rfind("}")
    if inizio < 0 or fine <= inizio:
        return {}
    try:
        dati = json.loads(testo[inizio:fine + 1])
    except json.JSONDecodeError:
        return {}
    return dati if isinstance(dati, dict) else {}


def _cancella_scritte(immagine, righe):
    """Cancella i pixel del testo delle righe (lontani dal colore dello sfondo intorno; inpaint Telea di OpenCV).
    Restituisce (immagine, [(colore del testo, colore dello sfondo)] nell'ordine delle righe)."""
    import cv2
    import numpy as np
    from PIL import Image

    rgb = np.array(immagine.convert("RGB"))
    alto, largo = rgb.shape[:2]
    maschera = np.zeros((alto, largo), np.uint8)
    colori = []
    for x0, y0, x1, y1, *_resto in righe:
        x0, y0, x1, y1 = max(0, x0), max(0, y0), min(largo, x1), min(alto, y1)
        a0, b0, a1, b1 = max(0, x0 - 3), max(0, y0 - 3), min(largo, x1 + 3), min(alto, y1 + 3)
        dentro = np.zeros((b1 - b0, a1 - a0), bool)
        dentro[y0 - b0:y1 - b0, x0 - a0:x1 - a0] = True
        zona = rgb[b0:b1, a0:a1].reshape(-1, 3).astype(np.int32)
        anello = zona[~dentro.reshape(-1)]
        sfondo = np.median(anello if len(anello) else zona, axis=0)
        pezzo = rgb[y0:y1, x0:x1].astype(np.int32)
        distanza = np.sqrt(((pezzo - sfondo) ** 2).sum(axis=2)).astype(np.float32)
        soglia, _ = cv2.threshold(np.clip(distanza, 0, 255).astype(np.uint8), 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
        testo = distanza > max(30.0, float(soglia) * 0.6)
        if testo.any():
            forti = pezzo[distanza >= np.percentile(distanza[testo], 70)]
            colore = tuple(int(c) for c in np.median(forti, axis=0))
        else:
            colore = (255, 255, 255)
        colori.append((colore, tuple(int(c) for c in sfondo)))
        maschera[y0:y1, x0:x1] |= testo.astype(np.uint8) * 255
    maschera = cv2.dilate(maschera, np.ones((3, 3), np.uint8), iterations=2)
    risultato = Image.fromarray(cv2.inpaint(rgb, maschera, 4, cv2.INPAINT_TELEA))
    if immagine.mode == "RGBA":
        risultato.putalpha(immagine.getchannel("A"))
    return risultato, colori


def _componi_blocco(img, blocco, testo: str, percorso: str, peso, colore, sfondo):
    """Il testo nuovo al posto delle righe del blocco: altezza delle righe trovate, stesso allineamento."""
    from PIL import ImageDraw, ImageFont

    righe = blocco["righe"]
    nuove = [r.strip() for r in str(testo).replace("\\n", "\n").split("\n") if r.strip()]
    if not nuove:
        return
    h = sorted(r[3] - r[1] for r in righe)[len(righe) // 2]
    x0, y0, x1, y1 = blocco["box"]
    largo_img = img.width

    def carattere(dimensione):
        f = ImageFont.truetype(percorso, max(6, int(dimensione)))
        if peso:
            try:
                f.set_variation_by_axes([peso])
            except Exception:
                pass
        return f

    # l'altezza di «Hg» circa 0,85 della riga trovata (le scatole dell'OCR sono un po' più alte del testo)
    f = carattere(h)
    riquadro = f.getbbox("Hg")
    dimensione = max(7.0, h * (0.85 * h) / max(1, riquadro[3] - riquadro[1]))
    larghezza_max = max(x1 - x0, 1) * 1.15
    if x0 > largo_img * 0.5:
        larghezza_max = min(larghezza_max, largo_img - x0 - 2)
    f = carattere(dimensione)
    while dimensione > 7 and max(f.getlength(r) for r in nuove) > larghezza_max:
        dimensione *= 0.94
        f = carattere(dimensione)
    sinistre = [r[0] for r in righe]
    centri = [(r[0] + r[2]) / 2 for r in righe]
    centrato = len(righe) > 1 and (max(centri) - min(centri)) < (max(sinistre) - min(sinistre)) * 0.6
    if len(nuove) == len(righe):
        posti = [(r[1] + r[3]) / 2 for r in righe]
    else:
        passo = (y1 - y0) / len(nuove)
        posti = [y0 + passo * (i + 0.5) for i in range(len(nuove))]
    d = ImageDraw.Draw(img)
    spessore = max(1, round(dimensione / 16))
    for riga, yc in zip(nuove, posti):
        larga = f.getlength(riga)
        if centrato:
            x = (x0 + x1) / 2 - larga / 2
        elif x1 > largo_img * 0.97 and len(righe) == 1:
            x = x1 - larga                     # attaccato al bordo destro: allineato a destra
        else:
            x = x0
        x = max(1, min(x, largo_img - larga - 1))
        d.text((x, yc), riga, font=f, fill=colore, anchor="lm", stroke_width=spessore, stroke_fill=sfondo)


class Tools:
    class Valves(BaseModel):
        anteprima: str = Field(title="👀 Anteprima", 
            default="proj",
            description="Anteprima durante il disegno: 'proj' (quasi gratis, sfocata) o 'none' (nessuna).",
        )
        larghezza_anteprima: int = Field(title="📏 Larghezza dell'anteprima", 
            default=512,
            description="Larghezza in pixel a cui ingrandire l'anteprima mostrata nella chat (0 = come arriva da sd-server).",
        )
        formato_predefinito: str = Field(title="🖼️ Proporzioni predefinite", 
            default="4:3, Pixel art=1:1",
            description="proporzioni delle immagini nuove quando né il messaggio né il menu 📐 Formato dell'utente le dicono: una generale ('4:3', '1:1'...) e, dopo una virgola, eccezioni 'parte del nome dello stile o del modello=proporzioni'. L'area resta quella del modello.",
        )
        dimensioni_fisse: str = Field(title="📐 Modelli a dimensione fissa", 
            default="LUSTIFY=768x768, RealVisXL=768x768, Iris=1024x1024",
            description="Modelli con area fissa (gli SDXL rendono male sotto i 768 px, Iris è distillato intorno a 1 megapixel): 'parte del nome=LARGxALT', separati da virgole. Senza proporzioni chieste si usa quella dimensione; con proporzioni chieste si tiene la sua area.",
        )
        avviso_megapixel: float = Field(title="🚧 Avviso oltre questi megapixel", 
            default=1.0,
            description="Oltre questa dimensione (in megapixel) la riga di stato avvisa che l'immagine richiederà molto tempo; la dimensione non viene toccata (0 = nessun avviso).",
        )
        # Modelli che sanno modificare un'immagine in sd.cpp (docs/guides/edit.md): la famiglia FLUX.2
        # (klein 4B e 9B, dev) con la stessa riga di avvio della generazione, senza opzioni in più.
        # Qui si potrebbe elencare anche img-flux2-klein-9b (più lento, non commerciale). Servirebbero invece voci nuove in llama-swap per FLUX.1 Kontext, Qwen Image Edit,
        # Mage-Flow-Edit (con --llm_vision), LongCat Edit, Boogu Edit. Non sanno modificare: Z-Image Turbo,
        # Qwen-Image 2.1 Turbo, Mage-Flow Turbo e gli SDXL (LUSTIFY, RealVisXL).
        modelli_modifica: str = Field(title="🪄 Modelli che sanno modificare", 
            default="img-flux2-klein-4b, FLUX.2 klein 4B, Mage-Flow Edit, img-mage-flow-edit, MiniMax-H3-Image, img-minimax-h3-image, MiniMax-H3 2-step, img-minimax-h3-2passi",
            description="Modelli di llama-swap (ID o alias) che sanno modificare un'immagine, separati da virgole. Di norma si usa il primo; se il nome del modello di immagini scelto nella chat contiene una delle voci, si usa quello. Vuoto = sempre il modello scelto nella chat.",
        )
        # sd-server applica una LoRA solo se la richiesta la nomina (campo "lora"): non c'è un'opzione di avvio.
        # Il file va nella cartella data alla voce con --lora-model-dir (qui /srv/modelli/immagini/lora).
        lora_modelli: str = Field(title="🧬 LoRA per modello", 
            default="",
            description="LoRA da applicare a certi modelli: 'parte del nome=file[:forza]', più LoRA dello stesso modello unite da '+', voci separate da virgole. Vale anche per le modifiche.",
        )
        # Parole chiave delle LoRA di stile (trigger word): le aggiunge lo strumento, il modello di chat non le conosce.
        prompt_modelli: str = Field(title="💬 Parole in testa al prompt per modello", 
            default="",
            description="Testo da mettere in testa al prompt per certi modelli (per esempio le parole chiave di una LoRA di stile): 'parte del nome=testo', voci separate da punto e virgola. Vale la prima voce che corrisponde. Vale anche per le modifiche.",
        )
        megapixel_modifica: float = Field(title="📐 Megapixel massimi di una modifica", 
            default=0.27,
            description="Area massima (in megapixel) del risultato di una modifica quando non viene chiesta una dimensione: si tengono le proporzioni dell'immagine di partenza, riducendola se è più grande. 0.27 = circa 512x512; il tempo cresce con l'area (1.0 = circa 4 volte). 0 = l'area della dimensione predefinita.",
        )
        max_immagini_modifica: int = Field(title="🔢 Immagini di partenza, massimo", 
            default=3,
            description="Numero massimo di immagini di partenza per una modifica (ognuna allunga il lavoro all'incirca quanto un'immagine in più da disegnare); quelle in eccesso vengono ignorate.",
        )
        max_immagini_per_modello: str = Field(title="🔢 Immagini di partenza, eccezioni per modello", 
            default="MiniMax-H3-Image=16, img-minimax-h3-image=16",
            description="Eccezioni a max_immagini_modifica per modello: parte del nome (alias o ID)=numero, separate da virgole. MiniMax-H3-Image accetta fino a 16 riferimenti.",
        )
        modello_ingrandimento: str = Field(title="🔍 Voce che ingrandisce", 
            default="img-upscale",
            description="Modello di llama-swap (ID o alias) a cui chiedere gli ingrandimenti: un sd-server avviato con --hires-upscalers-dir, anche senza modello di immagini. Vuoto = il modello di immagini scelto nella chat (allora tutti gli sd-server devono avere --hires-upscalers-dir).",
        )
        upscaler: str = Field(title="🔍 Modello di ingrandimento", 
            default="",
            description="Nome del modello di ingrandimento (il file ESRGAN o MoSR senza estensione, es. 4xNomos2_hq_mosr). Vuoto = il primo che sd-server trova nella cartella.",
        )
        megapixel_ingrandimento: float = Field(title="📐 Megapixel massimi da ingrandire", 
            default=1.1,
            description="Oltre questa dimensione (in megapixel) un'immagine non viene ingrandita: il lavoro cresce con l'area (1.1 lascia passare 1024x1024, che a x4 diventa 4096x4096). 0 = nessun limite.",
        )
        stili: str = Field(title="🖌 Stili per nome e famiglia", 
            default="",
            description="Stili LoRA che si possono chiedere per nome (menu «🖌 Stile» o «stile Nome» nel messaggio): 'Nome=alias della voce|file:forza+file:forza|parole in testa al prompt|famiglia', voci separate da punto e virgola. Famiglia = parti del nome dei modelli su cui lo stile funziona, separate da virgole: se il modello scelto nella chat ne fa parte lo stile si applica lì, altrimenti si usa l'alias dello stile. Un quinto campo facoltativo: sinonimi separati da virgole (altri nomi con cui il modello di chat può chiedere lo stile, anche in inglese).",
        )
        tipi: str = Field(title="🗂 Modello per tipo di immagine (scelta automatica)", 
            default="",
            description="Modello per tipo di immagine (parametro kind), usato quando nel menu Image non è scelto niente e il messaggio non nomina un modello: 'tipo=nome del menu o alias di llama-swap', voci separate da punto e virgola. Tipi: photo, anime, architecture, text, sticker, explicit, comics, francobelgian, manga, pixel, cartoon.",
        )
        generi: str = Field(title="🧭 Scelta dell'utente per gli stili generici", 
            default="",
            description="Scelta dell'utente quando lo stile chiesto è generico, JSON: {\"parole\": {parola: genere}, \"tipi\": {kind: genere}, \"generi\": {genere: [{\"alias\": nome del menu, \"nome\", \"esempio\", \"tempo\"}, ...]}} (il primo è il consigliato). Vuoto = nessuna domanda.",
        )
        nomi: str = Field(title="🏷 Nomi in più dei modelli", 
            default="",
            description="Nomi in più con cui l'utente può chiedere un modello nel messaggio (parametro model): 'nome=nome del menu o alias', separati da punto e virgola. Senza voce si cerca il nome fra i nomi del menu Image.",
        )
        modello_sfondo: str = Field(title="✂️ Voce che toglie lo sfondo", 
            default="img-sfondo",
            description="Voce di llama-swap che toglie lo sfondo (BiRefNet: POST /rimuovi con i pixel RGB 1024×1024, risponde la maschera).",
        )
        modello_fine: str = Field(title="🔬 Voce dell'ingrandimento fine", 
            default="img-seedvr2",
            description="Voce di llama-swap per l'ingrandimento fine (quality=\"fine\"): un sd-server con i lavori DGL (build master-1187 o successivo).",
        )
        file_seedvr2: str = Field(title="📦 File di SeedVR2", 
            default="/srv/modelli/immagini/seedvr2/seedvr2_3b_int8_convrot.safetensors, /srv/modelli/immagini/seedvr2/seedvr2_ema_vae_fp16.safetensors",
            description="DiT e VAE di SeedVR2 3B come li vede sd-server (dentro una sua --model-dir), separati da una virgola.",
        )
        megapixel_seedvr2: float = Field(title="📐 Megapixel massimi dell'ingrandimento fine", 
            default=0.6,
            description="Area massima (in megapixel) dell'immagine da ingrandire con SeedVR2: oltre, prima la si riduce. SeedVR2 lavora all'area d'uscita (×2 per lato, 4 volte i pixel): 0.6 ≈ 775×775 → 1550×1550. 0 = nessun limite.",
        )
        modello_ritocco: str = Field(title="🩹 Voce del ritocco di visi e mani", 
            default="img-ritocco",
            description="Voce di llama-swap per fix_faces: un sd-server senza modello con --model-dir (build con i lavori DGL); carica il checkpoint di ritocco_foto nel lavoro.",
        )
        ritocco_foto: str = Field(title="🩹 Ritocco: modello per le foto", 
            default="/srv/modelli/immagini/realvisxl-v5-lightning/RealVisXL_V5.0_Lightning_fp16.safetensors",
            description="Checkpoint SDXL (percorso visto dallo sd-server del ritocco) per fix_faces.",
        )
        ritocco_vae_foto: str = Field(title="🩹 Ritocco: VAE per le foto", 
            default="/srv/modelli/immagini/realvisxl-v5-lightning/realvisxl-vae.safetensors",
            description="VAE SDXL a parte per il ritocco (lo stesso della voce RealVisXL). Vuoto = quello del checkpoint.",
        )
        ritocco_rilevatori: str = Field(title="🩹 Ritocco: cartella dei rilevatori", 
            default="/srv/modelli/immagini/detectors",
            description="Cartella con face_yolov8n.safetensors e hand_yolov8n.safetensors (YOLOv8 convertiti per sd.cpp).",
        )
        ritocco_lato: int = Field(title="🩹 Ritocco: lato della zona ridisegnata", 
            default=512,
            description="Ogni viso o mano trovato viene ridisegnato a questo lato (pixel) e rimesso al suo posto: 768 è due o tre volte più lento e nelle prove non è migliore.",
        )
        ritocco_megapixel: float = Field(title="🩹 Ritocco: megapixel massimi", 
            default=2.5,
            description="Oltre questa dimensione (in megapixel) un'immagine non viene ritoccata. 0 = nessun limite.",
        )
        modello_svg: str = Field(title="📐 Voce che crea gli SVG", 
            default="svg-unlimited",
            description="Voce di llama-swap che trasforma un'immagine in SVG (Unlimited-SVG: llama-server, immagine e testo ' SVG:').",
        )
        token_svg: int = Field(title="📏 Lunghezza massima di un SVG (token)", 
            default=12000,
            description="Lunghezza massima del codice SVG in token (al massimo circa 30000): oltre, il disegno si chiude all'ultimo elemento finito. I disegni complessi ne usano molti e il tempo cresce con i token.",
        )
        # scritte (image_with_text, strumento 🔤 Lettering)
        modelli_scritte: str = Field(title="🔤 Scritte: modelli che scrivono", 
            default="Ideogram 4.6, FLUX.3 klein",
            description="Modelli che aggiungono la scritta alla scena (modifica con l'immagine come riferimento), col nome del menu Image senza icona (così valgono le loro LoRA, per esempio TurboTime di Ideogram) o l'ID di llama-swap, separati da virgole: il primo al primo tentativo, il secondo al secondo, e così via.",
        )
        modello_verifica: str = Field(title="🔎 Scritte: modello che rilegge", 
            default="gemma-4-26b-a4b",
            description="Modello di chat che legge le immagini e rilegge la scritta per controllarla (llama-swap, /v1/chat/completions). Vuoto = nessuna verifica.",
        )
        tentativi_scritta: int = Field(title="🔁 Scritte: tentativi del modello", 
            default=2,
            description="Quante volte un modello prova a scrivere prima di passare al carattere tipografico (ogni tentativo è una modifica in più).",
        )
        max_caratteri_scritta: int = Field(title="📏 Scritte: lunghezza massima per il modello", 
            default=80,
            description="Oltre questa lunghezza la scritta si compone subito con il carattere tipografico: i modelli sbagliano i testi lunghi.",
        )
        megapixel_scritta: float = Field(title="📐 Scritte: megapixel massimi", 
            default=1.0,
            description="Area massima (megapixel) a cui il modello aggiunge la scritta; un'immagine più grande si scrive ridotta e la scritta si rimette sull'originale.",
        )
        soglia_ricucitura: float = Field(title="🧵 Scritte: soglia della ricucitura", 
            default=24,
            description="Differenza minima (0-255) fra scena e modifica perché un punto venga preso dalla modifica: sotto, resta la scena di partenza. 0 = si prende tutta la modifica.",
        )
        riscrivi_scritte: bool = Field(title="✍️ Scritte: riscrivi quelle delle immagini", 
            default=True,
            description="Con 🔤 Lettering acceso le scritte delle immagini di generate_image e edit_image si rileggono (RapidOCR), il modello di modello_verifica scrive quelle giuste e si ricompongono con un carattere vero. Spento = le immagini restano come le fa il modello.",
        )
        max_blocchi_scritte: int = Field(title="🔢 Scritte: gruppi di testo al massimo", 
            default=40,
            description="Quanti gruppi di testo al massimo si riscrivono in un'immagine (i primi dall'alto).",
        )
        temperatura_scritte: float = Field(title="🌡️ Scritte: temperatura dei testi", 
            default=0.8,
            description="Temperatura del modello che scrive i testi delle scritte riscritte (più alta = testi più vari).",
        )
        cartella_caratteri: str = Field(title="📁 Scritte: cartella dei caratteri", 
            default="/app/backend/data/caratteri",
            description="Cartella dei caratteri tipografici (TTF) vista da Open WebUI. Senza file si usa DejaVu Sans Bold.",
        )
        caratteri: str = Field(title="🔠 Scritte: caratteri per aspetto", 
            default=("sans,poster,modern,clean=Montserrat-VF.ttf:800; "
                     "blueprint,technical drawing,schematic,plan,architect=ArchitectsDaughter-Regular.ttf; "
                     "technical,tech,sci-fi,hud,screen,data,terminal=ShareTechMono-Regular.ttf; condensed,impact,headline,news,newspaper=Anton-Regular.ttf; "
                     "tall,minimal,minimalist,bebas=BebasNeue-Regular.ttf; serif,elegant,classic,book,luxury=PlayfairDisplay-VF.ttf:700; "
                     "roman,ancient,engraved,epic,cinematic,movie,trailer=Cinzel-VF.ttf:700; "
                     "calligraphy,wedding,invitation,romantic=GreatVibes-Regular.ttf; script,cursive,handwritten,brush=Pacifico-Regular.ttf; "
                     "retro,vintage,diner,fifties=Lobster-Regular.ttf; marker,graffiti,comic,hand-drawn,chalk,kids=PermanentMarker-Regular.ttf; "
                     "typewriter,mono,monospace,typed=SpecialElite-Regular.ttf; gothic,medieval,blackletter,metal=UnifrakturMaguntia-Book.ttf; "
                     "pixel,8-bit,arcade,videogame=PressStart2P-Regular.ttf"),
            description="Caratteri per aspetto: 'parole,dell,aspetto=file.ttf[:peso]', voci separate da punto e virgola; il primo è quello di norma.",
        )
        poll_interval: float = Field(title="🔁 Intervallo di controllo", default=1.0, description="Ogni quanti secondi chiedere a sd-server lo stato del lavoro.")
        status_interval: float = Field(title="📣 Intervallo della riga di stato", default=5.0, description="Ogni quanti secondi aggiornare la riga di stato anche se la fase non cambia.")
        timeout: int = Field(title="⏳ Tempo massimo", default=3600, description="Tempo massimo in secondi per un'immagine (caricamento compreso); oltre, il lavoro viene annullato.")
        timeout_caricamento: int = Field(title="⏳ Tempo massimo di caricamento", default=900, description="Tempo massimo in secondi per il caricamento del modello di immagini.")

    class UserValves(BaseModel):
        # str con "enum" nello schema (non Literal): Open WebUI mostra il menu a tendina, e un valore
        # salvato che non è fra le scelte non fa fallire la validazione (si ricade sul predefinito).
        formato: str = Field(title="📐 Formato", 
            default=_PREDEFINITO,
            description="Proporzioni delle immagini nuove, se nel messaggio non le indichi (le modifiche tengono quelle dell'immagine di partenza).",
            json_schema_extra={"enum": _OPZIONI_FORMATO},
        )
        dimensione: str = Field(title="📏 Dimensione", 
            default=_PREDEFINITO,
            description="Dimensione delle immagini, se nel messaggio non la indichi: più è grande, più tempo serve. Alcuni modelli hanno un'area fissa (SDXL 768×768, Iris 1024×1024).",
            json_schema_extra={"enum": _OPZIONI_DIMENSIONE},
        )
        stile: str = Field(title="🖌 Stile", 
            default=_NESSUNO_STILE,
            description="Stile LoRA delle immagini nuove, se nel messaggio non ne chiedi uno: si applica al modello scelto se è della famiglia giusta, altrimenti l'immagine si fa con il modello dello stile.",
            json_schema_extra={"enum": _OPZIONI_STILE},
        )

    def __init__(self):
        self.valves = self.Valves()

    # ------------------------------------------------------------------
    # Metodi esposti al modello della chat
    # ------------------------------------------------------------------
    async def generate_image(
        self,
        prompt: str,
        size: str = "",
        kind: str = "",
        style: str = "",
        model: str = "",
        __request__=None,
        __user__=None,
        __event_emitter__=None,
        __event_call__=None,
        __chat_id__=None,
        __message_id__=None,
        __metadata__=None,
        __messages__=None,
    ) -> str:
        """Create an image (about a minute; call once per image). The tool takes model and style from the chat's Image menu or asks the user: never choose them yourself.

        :param prompt: ENGLISH ONLY, also when the user writes Italian: translate it yourself, other languages are rejected. Detailed image description, without model or style names.
        :param size: Only if asked: "16:9", "portrait", "large", "1536x1024"...
        :param kind: Only if the user asks: photo, anime, architecture, text (posters), sticker, explicit.
        :param style: Only a style, painter or art movement named in the user's message, in their words ("stile Van Gogh" -> "Van Gogh"); else empty.
        :param model: Only an image model named in the user's message, in their words; else empty.
        """
        if _non_inglese(prompt):   # prima di scegliere modello e stile
            return await self._rifiuta_lingua(False, __event_emitter__)
        ultimo = self._ultimo_messaggio(__messages__)
        try:
            alias, stile, nota = await self._scegli(model, style, kind, ultimo, __user__, __event_call__, __event_emitter__,
                                                   __chat_id__, __message_id__, __metadata__, __request__)
        except _Annullata as errore:
            stato, _ = self._emettitori(__event_emitter__)
            await stato(f"Immagine non creata: {errore}", finito=True)
            return json.dumps({"status": "cancelled", "message": f"No image was made: {errore}. Tell the user in one short "
                               "sentence, in their language; do not call again unless they ask."}, ensure_ascii=False)
        riscrivi = ultimo if self._lettering_acceso(__metadata__, __messages__) else None
        if alias is None:
            # lo stile lo sceglie _crea (stile chiesto, preferenza 🖌 Stile, famiglia del modello); con la
            # preferenza il messaggio serve a _stile_chiesto per non sovrapporle uno stile non scritto
            return await self._crea(
                False, prompt, size, None, __request__, __user__, __event_emitter__, __chat_id__, __message_id__, __metadata__,
                size, size, kind, "", stile or "", ultimo if self._stile_preferito(__user__) else None, riscrivi=riscrivi,
            )
        return await self._crea(
            False, prompt, size, None, __request__, __user__, __event_emitter__, __chat_id__, __message_id__, __metadata__,
            size, size, kind, "", "", None, alias, nota, stile, riscrivi=riscrivi,
        )

    async def edit_image(
        self,
        prompt: str,
        image_urls: list[str],
        size: str = "",
        __request__=None,
        __user__=None,
        __event_emitter__=None,
        __chat_id__=None,
        __message_id__=None,
        __metadata__=None,
        __event_call__=None,
        __messages__=None,
    ) -> str:
        """Edit images of the chat with a text prompt: add, remove, combine (call once per edit). To redo a generated image in another style use generate_image.

        :param prompt: The change, ENGLISH ONLY (translate it yourself; other languages are rejected).
        :param image_urls: Image "url"s exactly as in the chat; [] = the latest image.
        :param size: Only if asked: other proportions, "large" or pixels.
        """
        if _non_inglese(prompt):
            return await self._rifiuta_lingua(True, __event_emitter__)
        scelta = ""
        menu = self._modello_chiesto(__metadata__)
        if menu and not self._sa_modificare(menu):
            # il modello del menu non sa modificare: si chiede quale usare
            voci = sorted((m for m in await self._nomi_del_menu() if "🖌" not in m and self._sa_modificare(m)),
                          key=self._posto_modifica)   # per prima quella di norma (la prima della valvola)
            try:
                scelta = await self._chiedi_modello(__event_call__, __event_emitter__, f"{self._etichetta(menu)} (chosen in the Image "
                                                    "menu) can't edit images. Which model should make this edit?", voci, "✏️ Edit model")
            except _Annullata as errore:
                stato, _ = self._emettitori(__event_emitter__)
                await stato(f"Modifica non fatta: {errore}", finito=True)
                return json.dumps({"status": "cancelled", "message": f"No edit was made: {errore}. Tell the user in one short "
                                   "sentence, in their language; do not call again unless they ask."}, ensure_ascii=False)
        riscrivi = self._ultimo_messaggio(__messages__) if self._lettering_acceso(__metadata__, __messages__) else None
        return await self._crea(
            True, prompt, size, image_urls, __request__, __user__, __event_emitter__, __chat_id__, __message_id__, __metadata__,
            size, size, scelta=scelta, riscrivi=riscrivi,
        )

    async def _upscale_image(
        self,
        image_url: str = "",
        scale: float = 0,
        quality: str = "",
        __request__=None,
        __user__=None,
        __event_emitter__=None,
        __chat_id__=None,
        __message_id__=None,
        __metadata__=None,
    ) -> str:
        """Upscale an image of the chat (sharper, same content).

        :param image_url: Image "url" from the chat; empty = the latest.
        :param scale: 2-4; 0 = default (4).
        :param quality: "fine" only if a detailed x2 upscale is asked (slow).
        """
        if str(quality or "").strip().lower() in _PAROLE_FINE:
            return await self._ingrandimento_fine(
                image_url, scale, __request__, __user__, __event_emitter__, __chat_id__, __message_id__, __metadata__
            )
        v = self.valves
        inizio = time.monotonic()
        nome_modello = "ingrandimento"
        stato, mostra_file = self._emettitori(__event_emitter__)

        try:
            utente = self._utente(__user__)
            base, chiave, alias, _ = await self._risolvi_modello(__request__, utente, __metadata__)
            dalla_valvola = bool(str(v.modello_ingrandimento or "").strip())
            alias = str(v.modello_ingrandimento or "").strip() or alias
            nome_modello = alias
            intestazioni = {"Authorization": f"Bearer {chiave}"} if chiave else {}
            radice = f"{base}/upstream/{quote(alias, safe='')}"

            sorgenti, nota_immagini = await self._immagini_di_partenza(
                image_url, __request__, utente, __metadata__, __chat_id__, __message_id__, 1, "ingrandire"
            )
            sorgente = sorgenti[0]
            larghezza0, altezza0 = sorgente.size
            limite = float(v.megapixel_ingrandimento or 0) * 1_000_000
            if limite > 0 and larghezza0 * altezza0 > limite:
                raise ErroreImmagine(
                    f"l'immagine è già {larghezza0}×{altezza0}: ingrandirla ancora richiederebbe troppo tempo su questo server "
                    f"(limite {v.megapixel_ingrandimento:g} megapixel, valvola megapixel_ingrandimento)"
                )
            # sd-server ingrandisce in RGB e scarta la trasparenza: meglio uno sfondo bianco che uno casuale
            png_partenza, _, _ = await asyncio.to_thread(_png, sorgente, None, True)

            scadenza = inizio + max(60, int(v.timeout))
            tempi_http = aiohttp.ClientTimeout(total=None, sock_connect=10, sock_read=60)
            async with aiohttp.ClientSession(timeout=tempi_http, headers=intestazioni) as sessione, _Segnaposto(sessione, base, radice) as segnaposto:
                # 1. Avvio di sd-server (llama-swap lo avvia alla prima richiesta)
                try:
                    _, caricamento = await self._carica(sessione, base, radice, alias, inizio, stato, "Ingrandimento", segnaposto)
                except ErroreImmagine as errore:
                    if dalla_valvola:
                        raise ErroreImmagine(
                            f"{errore} — in llama-swap c'è la voce «{alias}»? (valvola modello_ingrandimento)"
                        ) from None
                    raise
                upscaler, percorso = self._scegli_upscaler(await self._json(sessione, "GET", f"{radice}/sdapi/v1/upscalers"), alias)

                # 2. Ingrandimento (lavoro DGL)
                corpo = {
                    "source": _DGL_INGRANDIMENTO.replace("@MODELLO@", json.dumps(percorso, ensure_ascii=False)),
                    "inputs": {"upload": {"type": "bytes", "value": base64.b64encode(png_partenza).decode("ascii")}},
                }
                png, fasi = await self._lavoro_dgl(
                    sessione, radice, corpo, alias, f"{larghezza0}×{altezza0}", inizio, scadenza, stato, "Ingrandimento"
                )
                secondi = sum(fasi.values())

            ingrandita = await asyncio.to_thread(_apri_immagine, png)
            larghezza, altezza = ingrandita.size
            fattore = round(larghezza / larghezza0, 2)
            nota_fattore = ""

            # 3. Fattore chiesto più piccolo di quello del modello: si riduce il risultato
            voluto = _numero(scale)
            if 1 < voluto < fattore:
                esatte = (max(1, round(larghezza0 * voluto)), max(1, round(altezza0 * voluto)))
                png, larghezza, altezza = await asyncio.to_thread(_png, ingrandita, esatte)
                nota_fattore = f"upscaled x{fattore:g} by the model, then reduced to the requested x{voluto:g}"
                fattore = voluto
            elif voluto > fattore:
                nota_fattore = f"the upscaler works at x{fattore:g}; x{voluto:g} is not available"

            # 4. Salvataggio come lo strumento di serie
            descrizione = f"ingrandimento ×{fattore:g} di un'immagine {larghezza0}×{altezza0}" + (f" ({upscaler})" if upscaler else "")
            immagini, files = await self._salva(
                __request__, utente, png, {"prompt": descrizione, "width": larghezza, "height": altezza}, alias, __chat_id__, __message_id__
            )
            await mostra_file(files)

            totale = time.monotonic() - inizio
            parti = [
                f"da {larghezza0}×{altezza0} a {larghezza}×{altezza} (×{fattore:g}" + (f", {upscaler})" if upscaler else ")"),
                "sd-server già avviato" if caricamento is None else f"avvio di sd-server {_durata(caricamento)}",
                f"calcolo {_durata(secondi)}",
            ]
            await stato(f"Immagine ingrandita in {_durata(totale)} · " + " · ".join(parti), finito=True)

            note = [nota for nota in (nota_immagini, nota_fattore) if nota]
            return json.dumps(
                {
                    "status": "success",
                    "message": (
                        "The upscaled image is already visible in chat, with sizes and times in the status line above it. "
                        "Reply briefly; do not create links or markdown images."
                    ),
                    "images": immagini,
                    "model": alias,
                    "upscaler": upscaler,
                    "scale": fattore,
                    "source_size": f"{larghezza0}x{altezza0}",
                    "size": f"{larghezza}x{altezza}",
                    **({"note": "; ".join(note)} if note else {}),
                    "times_seconds": {
                        "total": round(totale, 1),
                        "model_load": round(caricamento, 1) if caricamento is not None else 0.0,
                        "upscale": round(secondi, 1),
                    },
                },
                ensure_ascii=False,
            )

        except ErroreImmagine as errore:
            messaggio = str(errore)
        except asyncio.CancelledError:
            await stato(f"Ingrandimento interrotto dopo {_durata(time.monotonic() - inizio)}", finito=True)
            raise
        except Exception as errore:  # imprevisto: all'utente un messaggio, non un traceback
            messaggio = f"Errore imprevisto ({type(errore).__name__}: {errore})"

        await stato(f"Immagine non ingrandita ({nome_modello}): {messaggio}", finito=True)
        return json.dumps({"error": messaggio, "instructions": "Tell the user in their language; do not retry on your own."}, ensure_ascii=False)

    async def _remove_background(
        self,
        image_url: str = "",
        __request__=None,
        __user__=None,
        __event_emitter__=None,
        __chat_id__=None,
        __message_id__=None,
        __metadata__=None,
    ) -> str:
        """Make the background transparent, keeping only the subject.

        :param image_url: Image "url" from the chat; empty = the latest.
        """
        v = self.valves
        inizio = time.monotonic()
        alias = str(v.modello_sfondo or "").strip() or "img-sfondo"
        stato, mostra_file = self._emettitori(__event_emitter__)
        try:
            utente = self._utente(__user__)
            base, chiave, _, _ = await self._risolvi_modello(__request__, utente, __metadata__)
            intestazioni = {"Authorization": f"Bearer {chiave}"} if chiave else {}
            radice = f"{base}/upstream/{quote(alias, safe='')}"
            sorgenti, nota_immagini = await self._immagini_di_partenza(
                image_url, __request__, utente, __metadata__, __chat_id__, __message_id__, 1, "scontornare"
            )
            sorgente = sorgenti[0]
            larghezza, altezza = sorgente.size
            pixel = await asyncio.to_thread(_pixel_1024, sorgente)

            tempi_http = aiohttp.ClientTimeout(total=None, sock_connect=10, sock_read=max(60, int(v.timeout_caricamento)))
            async with aiohttp.ClientSession(timeout=tempi_http, headers=intestazioni) as sessione:
                # 1. Avvio del servizio (llama-swap lo avvia alla prima richiesta; /health risponde a modello caricato)
                avvio = time.monotonic()
                richiesta = asyncio.ensure_future(self._json(sessione, "GET", f"{radice}/health"))
                caricamento = None
                done, _ = await asyncio.wait({richiesta}, timeout=1.5)
                while richiesta not in done:
                    await stato(f"Sfondo ({alias}) · avvio del servizio · {_durata(time.monotonic() - avvio)}")
                    done, _ = await asyncio.wait({richiesta}, timeout=2)
                    caricamento = time.monotonic() - avvio
                try:
                    richiesta.result()
                except ErroreImmagine as errore:
                    raise ErroreImmagine(f"{errore} — in llama-swap c'è la voce «{alias}»? (valvola modello_sfondo)") from None
                # 2. Maschera (richiesta sincrona: llama-swap non chiude il servizio mentre risponde)
                await stato(f"Sfondo ({alias}, {larghezza}×{altezza}) · calcolo della maschera · {_durata(time.monotonic() - inizio)}")
                calcolo = time.monotonic()
                try:
                    async with sessione.post(f"{radice}/rimuovi", data=pixel, headers={"Content-Type": "application/octet-stream"}) as risposta:
                        maschera = await risposta.read()
                        if risposta.status >= 400:
                            raise ErroreImmagine(f"il servizio ha risposto HTTP {risposta.status}: {maschera[:200].decode('utf-8', 'replace')}")
                except aiohttp.ClientError as errore:
                    raise ErroreImmagine(f"llama-swap non raggiungibile ({type(errore).__name__}: {errore})") from None
                secondi = time.monotonic() - calcolo
            if len(maschera) != 1024 * 1024:
                raise ErroreImmagine(f"maschera di {len(maschera)} byte invece di {1024 * 1024}")
            png, quota = await asyncio.to_thread(_ritaglia, sorgente, maschera)

            immagini, files = await self._salva(
                __request__, utente, png, {"prompt": "sfondo tolto (BiRefNet)", "width": larghezza, "height": altezza},
                alias, __chat_id__, __message_id__,
            )
            await mostra_file(files)
            totale = time.monotonic() - inizio
            parti = [
                f"{larghezza}×{altezza}, soggetto {quota:.0f}% dell'immagine",
                "servizio già avviato" if caricamento is None else f"avvio {_durata(caricamento)}",
                f"maschera {_durata(secondi)}",
            ]
            await stato(f"Sfondo tolto in {_durata(totale)} · " + " · ".join(parti), finito=True)
            note = [nota_immagini] if nota_immagini else []
            if quota < 1:
                note.append("almost nothing was kept: the model found no clear subject")
            return json.dumps(
                {
                    "status": "success",
                    "message": "The image without background (transparent PNG) is already visible in chat. Reply briefly; do not create links or markdown images.",
                    "images": immagini,
                    "model": alias,
                    "size": f"{larghezza}x{altezza}",
                    "subject_percent": round(quota, 1),
                    **({"note": "; ".join(note)} if note else {}),
                    "times_seconds": {"total": round(totale, 1), "model_load": round(caricamento or 0.0, 1), "mask": round(secondi, 1)},
                },
                ensure_ascii=False,
            )
        except ErroreImmagine as errore:
            messaggio = str(errore)
        except asyncio.CancelledError:
            await stato(f"Sfondo: interrotto dopo {_durata(time.monotonic() - inizio)}", finito=True)
            raise
        except Exception as errore:  # imprevisto: all'utente un messaggio, non un traceback
            messaggio = f"Errore imprevisto ({type(errore).__name__}: {errore})"
        await stato(f"Sfondo non tolto ({alias}): {messaggio}", finito=True)
        return json.dumps({"error": messaggio, "instructions": "Tell the user in their language; do not retry on your own."}, ensure_ascii=False)

    async def _image_to_svg(
        self,
        image_url: str = "",
        photo: bool = False,
        other_version: bool = False,
        __request__=None,
        __user__=None,
        __event_emitter__=None,
        __chat_id__=None,
        __message_id__=None,
        __metadata__=None,
    ):
        """Convert an image (logo, icon, diagram, chart) into an SVG vector file.

        :param image_url: Image "url" from the chat; empty = the latest.
        :param photo: true only for photos and paintings.
        :param other_version: true only if the user wants a different drawing of an image already converted.
        """
        v = self.valves
        inizio = time.monotonic()
        alias = str(v.modello_svg or "").strip() or "svg-unlimited"
        stato, _ = self._emettitori(__event_emitter__)
        try:
            utente = self._utente(__user__)
            base, chiave, _, _ = await self._risolvi_modello(__request__, utente, __metadata__)
            intestazioni = {"Authorization": f"Bearer {chiave}"} if chiave else {}
            radice = f"{base}/upstream/{quote(alias, safe='')}"
            sorgenti, nota_immagini = await self._immagini_di_partenza(
                image_url, __request__, utente, __metadata__, __chat_id__, __message_id__, 1, "trasformare in SVG"
            )
            larghezza, altezza = sorgenti[0].size
            impronta = hashlib.sha256(sorgenti[0].tobytes()).hexdigest()
            fatte = _SVG_FATTI.setdefault(__message_id__, set()) if __message_id__ else set()
            if impronta in fatte:
                return json.dumps({"status": "already_done", "message": "The requested drawing is now in the chat. Say so in one short sentence; call no more tools."})
            tela = await asyncio.to_thread(_tela_svg, sorgenti[0])
            corpo = {
                "messages": [{"role": "user", "content": [
                    {"type": "image_url", "image_url": {"url": "data:image/png;base64," + base64.b64encode(tela).decode("ascii")}},
                    {"type": "text", "text": " SVG:"},
                ]}],
                "temperature": 0.6 if photo else 0.3 if other_version else 0.0,
                "cache_prompt": False,
                "max_tokens": max(500, min(30000, int(v.token_svg))),
                "stream": True,
            }
            codice, token, lettura, fermato = "", 0, None, ""
            tempi_http = aiohttp.ClientTimeout(total=None, sock_connect=10, sock_read=max(60, int(v.timeout_caricamento)))
            async with aiohttp.ClientSession(timeout=tempi_http, headers=intestazioni) as sessione:
                avvio = time.monotonic()
                richiesta = asyncio.ensure_future(self._json(sessione, "GET", f"{radice}/health"))
                caricamento = None
                done, _ = await asyncio.wait({richiesta}, timeout=1.5)
                while richiesta not in done:
                    await stato(f"SVG ({alias}) · caricamento del modello · {_durata(time.monotonic() - avvio)}")
                    done, _ = await asyncio.wait({richiesta}, timeout=2)
                    caricamento = time.monotonic() - avvio
                try:
                    richiesta.result()
                except ErroreImmagine as errore:
                    raise ErroreImmagine(f"{errore} — in llama-swap c'è la voce «{alias}»? (valvola modello_svg)") from None
                calcolo = time.monotonic()

                async def attesa():
                    while True:
                        if not token:
                            await stato(f"SVG ({larghezza}×{altezza}) · lettura dell'immagine · {_durata(time.monotonic() - calcolo)}")
                        else:
                            await stato(f"SVG ({larghezza}×{altezza}) · scrittura del codice · {token} token · {_durata(time.monotonic() - calcolo)}")
                        await asyncio.sleep(max(1.0, float(v.status_interval) / 2))

                avviso = asyncio.ensure_future(attesa())
                try:
                    async with sessione.post(f"{radice}/v1/chat/completions", json=corpo) as risposta:
                        if risposta.status >= 400:
                            raise ErroreImmagine(f"llama-server ha risposto HTTP {risposta.status}: {(await risposta.text())[:200]}")
                        async for riga in risposta.content:
                            riga = riga.decode("utf-8", "replace").strip()
                            if not riga.startswith("data:") or riga == "data: [DONE]":
                                continue
                            dati = json.loads(riga[5:])
                            if dati.get("error"):
                                raise ErroreImmagine(f"llama-server: {str(dati['error'])[:200]}")
                            pezzo = (((dati.get("choices") or [{}])[0].get("delta")) or {}).get("content") or ""
                            if not pezzo:
                                continue
                            if lettura is None:
                                lettura = time.monotonic() - calcolo
                            codice += pezzo
                            token += 1
                            if "</svg>" in codice[-60:]:
                                break
                            if token % 50 == 0 and _in_ciclo(codice):
                                fermato = "the model started repeating itself, the drawing was closed there"
                                break
                            if time.monotonic() - inizio > max(60, int(v.timeout)):
                                fermato = "time limit reached, the drawing was closed there"
                                break
                except aiohttp.ClientError as errore:
                    raise ErroreImmagine(f"llama-swap non raggiungibile ({type(errore).__name__}: {errore})") from None
                finally:
                    avviso.cancel()
                secondi = time.monotonic() - calcolo
            svg, completo, elementi = await asyncio.to_thread(_svg_pulito, codice, larghezza, altezza)
            if not completo and not fermato:
                fermato = f"the code reached the limit of {corpo['max_tokens']} tokens, the drawing was closed there"
            nome = time.strftime("disegno-%Y%m%d-%H%M%S.svg")
            totale = time.monotonic() - inizio
            parti = [
                f"{elementi} elementi, {token} token",
                "modello già caricato" if caricamento is None else f"caricamento {_durata(caricamento)}",
                f"lettura dell'immagine {_durata(lettura or 0)}",
                f"scrittura {_durata(secondi - (lettura or 0))}",
            ]
            await stato(f"SVG pronto in {_durata(totale)} · " + " · ".join(parti) + ("" if completo else " · ⚠ incompleto"), finito=True)
            fatte.add(impronta)
            while len(_SVG_FATTI) > 200:
                _SVG_FATTI.pop(next(iter(_SVG_FATTI)))
            note = [n for n in (nota_immagini, fermato) if n]
            contesto = {
                "status": "success",
                "message": "The SVG preview with its download button is already visible in chat. Request complete: do not call again. Reply briefly; do not write the SVG code.",
                "file": nome,
                "elements": elementi,
                **({"note": "; ".join(note)} if note else {}),
                "times_seconds": {"total": round(totale, 1), "model_load": round(caricamento or 0.0, 1)},
            }
            from fastapi.responses import HTMLResponse

            return HTMLResponse(content=_pannello_svg(svg, nome), headers={"Content-Disposition": "inline"}), json.dumps(contesto, ensure_ascii=False)
        except ErroreImmagine as errore:
            messaggio = str(errore)
        except asyncio.CancelledError:
            await stato(f"SVG interrotto dopo {_durata(time.monotonic() - inizio)}", finito=True)
            raise
        except Exception as errore:  # imprevisto: all'utente un messaggio, non un traceback
            messaggio = f"Errore imprevisto ({type(errore).__name__}: {errore})"
        await stato(f"SVG non creato ({alias}): {messaggio}", finito=True)
        return json.dumps({"error": messaggio, "instructions": "Tell the user in their language; do not retry on your own."}, ensure_ascii=False)

    async def _fix_faces(
        self,
        image_url: str = "",
        parts: str = "faces",
        prompt: str = "",
        __request__=None,
        __user__=None,
        __event_emitter__=None,
        __chat_id__=None,
        __message_id__=None,
        __metadata__=None,
    ) -> str:
        """Repair faces and/or hands in a photo of the chat (not drawings). Only when the user explicitly asks for it.

        :param image_url: Image url from the chat; empty = the latest.
        :param parts: "faces", "hands" or "both".
        :param prompt: Optional short English description of the person.
        """
        v = self.valves
        inizio = time.monotonic()
        alias = str(v.modello_ritocco or "").strip() or "img-ritocco"
        stato, mostra_file = self._emettitori(__event_emitter__)
        try:
            utente = self._utente(__user__)
            base, chiave, _, _ = await self._risolvi_modello(__request__, utente, __metadata__)
            intestazioni = {"Authorization": f"Bearer {chiave}"} if chiave else {}
            radice = f"{base}/upstream/{quote(alias, safe='')}"

            p = str(parts or "").strip().lower()
            mani = any(x in p for x in ("hand", "man", "dit", "finger"))
            visi = any(x in p for x in ("fac", "vis", "volt")) or not mani
            if any(x in p for x in ("both", "entramb", "tutt", "all")):
                visi = mani = True
            descrizione = str(prompt or "").strip()
            pesi, vae = str(v.ritocco_foto), str(v.ritocco_vae_foto or "").strip()
            impost = {"PASSI": 12, "FORZA": 0.45, "CFG": 1.5, "METODO": "dpm++2m", "SCHEDULER": "karras"}
            negativo = "deformed, blurry, bad anatomy, extra fingers, missing fingers, cartoon, painting"
            frasi = {"face": "detailed photo of a face, natural skin texture, sharp eyes",
                     "hand": "detailed photo of a hand, five fingers, natural pose"}
            cartella = str(v.ritocco_rilevatori).rstrip("/")
            passaggi = []
            for parte, attiva in (("face", visi), ("hand", mani)):
                if attiva:
                    testo = f"{descrizione}, {frasi[parte]}" if descrizione else frasi[parte]
                    passaggi.append(f"    {parte}_detector = load_detector({json.dumps(f'{cartella}/{parte}_yolov8n.safetensors')})\n"
                                    f"    image{len(passaggi) + 1} = repair(image{len(passaggi)}, {parte}_detector, "
                                    f"{json.dumps(testo)}, unet, text, vae, negative_prompt, seed, settings)")
            programma = _DGL_RITOCCO.replace("@PESI@", json.dumps(pesi)).replace("@VAE@", json.dumps(vae or pesi)) \
                .replace("@NEGATIVO@", json.dumps(negativo)).replace("@LATO@", str(max(256, int(v.ritocco_lato) // 64 * 64))) \
                .replace("@PASSAGGI@", "\n".join(passaggi)).replace("@N@", str(len(passaggi)))
            for k, valore in impost.items():
                programma = programma.replace(f"@{k}@", json.dumps(valore))
            cosa = " e ".join(n for n, a in (("visi", visi), ("mani", mani)) if a)

            sorgenti, nota_immagini = await self._immagini_di_partenza(
                image_url, __request__, utente, __metadata__, __chat_id__, __message_id__, 1, "ritoccare"
            )
            sorgente = sorgenti[0]
            larghezza0, altezza0 = sorgente.size
            limite = float(v.ritocco_megapixel or 0) * 1_000_000
            if limite > 0 and larghezza0 * altezza0 > limite:
                raise ErroreImmagine(f"l'immagine è {larghezza0}×{altezza0}: troppo grande per il ritocco "
                                     f"(limite {v.ritocco_megapixel:g} megapixel, valvola ritocco_megapixel)")
            png_partenza, _, _ = await asyncio.to_thread(_png, sorgente, None, True)
            corpo = {"source": programma, "inputs": {"upload": {"type": "bytes", "value": base64.b64encode(png_partenza).decode("ascii")}}}

            scadenza = inizio + max(60, int(v.timeout))
            tempi_http = aiohttp.ClientTimeout(total=None, sock_connect=10, sock_read=60)
            async with aiohttp.ClientSession(timeout=tempi_http, headers=intestazioni) as sessione, _Segnaposto(sessione, base, radice) as segnaposto:
                try:
                    _, caricamento = await self._carica(sessione, base, radice, alias, inizio, stato, "Ritocco", segnaposto)
                except ErroreImmagine as errore:
                    raise ErroreImmagine(f"{errore} — in llama-swap c'è la voce «{alias}»? (valvola modello_ritocco)") from None
                png, fasi = await self._lavoro_dgl(sessione, radice, corpo, alias, f"{larghezza0}×{altezza0}", inizio, scadenza, stato, f"Ritocco di {cosa}")
            # nessuna zona trovata: l'immagine torna identica, inutile mostrarla di nuovo
            if await asyncio.to_thread(lambda: _apri_immagine(png).convert("RGB").tobytes() == _apri_immagine(png_partenza).convert("RGB").tobytes()):
                await stato(f"Ritocco: nessun viso o mano da ritoccare ({cosa}) · {_durata(time.monotonic() - inizio)}", finito=True)
                return json.dumps({"status": "nothing_found", "message": f"No {'faces or hands' if visi and mani else 'faces' if visi else 'hands'} "
                                   "detected: image unchanged. Tell the user in one short sentence."}, ensure_ascii=False)
            immagini, files = await self._salva(
                __request__, utente, png, {"prompt": f"ritocco di {cosa} di un'immagine {larghezza0}×{altezza0}",
                                           "width": larghezza0, "height": altezza0}, alias, __chat_id__, __message_id__
            )
            await mostra_file(files)
            totale = time.monotonic() - inizio
            calcolo = sum(fasi.values())
            parti = [cosa, "sd-server già avviato" if caricamento is None else f"avvio di sd-server {_durata(caricamento)}",
                     f"calcolo {_durata(calcolo)}"]
            await stato(f"Immagine ritoccata in {_durata(totale)} · " + " · ".join(parti), finito=True)
            return json.dumps(
                {
                    "status": "success",
                    "message": "Retouched image shown in chat. Reply in one short sentence, no links or markdown images.",
                    "images": immagini,
                    "parts": cosa,
                    **({"note": nota_immagini} if nota_immagini else {}),
                    "times_seconds": {"total": round(totale, 1), "model_load": round(caricamento or 0.0, 1), "retouch": round(calcolo, 1)},
                },
                ensure_ascii=False,
            )
        except ErroreImmagine as errore:
            messaggio = str(errore)
        except asyncio.CancelledError:
            await stato(f"Ritocco interrotto dopo {_durata(time.monotonic() - inizio)}", finito=True)
            raise
        except Exception as errore:  # imprevisto: all'utente un messaggio, non un traceback
            messaggio = f"Errore imprevisto ({type(errore).__name__}: {errore})"
        await stato(f"Immagine non ritoccata ({alias}): {messaggio}", finito=True)
        return json.dumps({"error": messaggio, "instructions": "Tell the user in their language; do not retry on your own."}, ensure_ascii=False)

    async def _image_with_text(
        self,
        text: str,
        prompt: str = "",
        placement: str = "",
        lettering: str = "",
        method: str = "",
        image_url: str = "",
        size: str = "",
        style: str = "",
        model: str = "",
        __request__=None,
        __user__=None,
        __event_emitter__=None,
        __event_call__=None,
        __chat_id__=None,
        __message_id__=None,
        __metadata__=None,
        __messages__=None,
    ) -> str:
        """Put exact words (title, caption, sign, poster or card text) on an image: a new one from prompt, or a chat image. The scene comes from the chosen image model, the words from a lettering model, then they are read back (a typeset font if wrong). Use it instead of generate_image whenever the image should show words; if the user gave none, write short fitting ones yourself.

        :param text: The words: exactly as the user wrote them (never translate), or short ones you write in the user's language.
        :param prompt: ENGLISH ONLY: the scene without the words (translate it yourself). Empty = write on the latest chat image.
        :param placement: Where, in English: top, bottom, center, or e.g. "on the shop sign". Empty = top.
        :param lettering: Only if asked: look of the letters in English ("red bold serif", "neon", "handwritten").
        :param method: Only if asked: "font" = typeset font (exact, flat look), "ai" = drawn by the model only.
        :param image_url: Only to write on a specific older chat image: its "url" exactly as in the chat.
        :param size: Only if asked: "16:9", "portrait", "large"...
        :param style: Only a style named in the user's message, in their words.
        :param model: Only an image model named in the user's message, in their words.
        """
        v = self.valves
        stato, mostra_file = self._emettitori(__event_emitter__)
        inizio = time.monotonic()
        scritta = str(text or "").strip().strip('"“”«»').strip()
        if not scritta:
            await stato("Immagine con scritta non fatta: manca il testo da scrivere", finito=True)
            return json.dumps({"error": "text is empty: nothing was made.", "instructions": "Ask the user which words to write."})
        if str(prompt or "").strip() and _non_inglese(prompt):
            await stato(_TESTI[False]["non_inglese"], finito=True)
            return json.dumps({
                "error": "The prompt is not in English: nothing was made.",
                "instructions": "Translate prompt into English yourself (text stays exactly as the user wrote it) and call "
                "image_with_text again now with the other arguments unchanged. Do not ask the user and do not mention this.",
            }, ensure_ascii=False)
        metodo = str(method or "").strip().lower()
        metodo = ("font" if metodo in ("font", "overlay", "typeset", "typography", "carattere", "tipografico")
                  else "ai" if metodo in ("ai", "model", "modello", "drawn") else "auto")
        note = []
        if metodo == "auto" and len(scritta) > max(1, int(v.max_caratteri_scritta or 1)):
            metodo = "font"
            note.append(f"the text is longer than {v.max_caratteri_scritta} characters, so it was typeset with a font")
        file_esistenti, anteprima = [], False
        salvata = self._chat_salvata(__chat_id__) and bool(__message_id__)
        try:
            utente = self._utente(__user__)
            if salvata:
                file_esistenti = await self._file_del_messaggio(__chat_id__, __message_id__)

            async def mostra_intermedia(immagine, nome: str):
                nonlocal anteprima
                if not salvata:
                    return
                png_i, _, _ = await asyncio.to_thread(_png, immagine.convert("RGB"))
                anteprima = True
                await mostra_file(file_esistenti + [{"type": "image", "content_type": "image/png", "name": nome,
                                                     "url": self._anteprima_data_url(base64.b64encode(png_i).decode("ascii"))}])

            # 1. La scena: modello e stile come generate_image (menu Image, stile scritto, scelta), con lo spazio per le parole
            alias_scena = ""
            if str(prompt or "").strip():
                frase = _frase_posizione(placement)
                if _posizione_semplice(placement):
                    spazio = f" Leave a clean, plain, uncluttered area {frase}, empty and free of objects."
                else:
                    spazio = f" The surface meant for the words ({frase}) is plain and blank."
                # nessun'altra scritta nella scena (FLUX.3 klein metterebbe etichette inventate e illeggibili)
                spazio += " No text, letters, numbers or labels anywhere in the image."
                prompt_scena = str(prompt).strip().rstrip(".") + "." + spazio
                ultimo = self._ultimo_messaggio(__messages__)
                try:
                    alias, stile, nota = await self._scegli(model, style, "", ultimo, __user__, __event_call__, __event_emitter__,
                                                           __chat_id__, __message_id__, __metadata__, __request__)
                except _Annullata as errore:
                    await stato(f"Immagine non creata: {errore}", finito=True)
                    return json.dumps({"status": "cancelled", "message": f"No image was made: {errore}. Tell the user in one short "
                                       "sentence, in their language; do not call again unless they ask."}, ensure_ascii=False)
                raccolta = {}
                if alias is None:
                    risposta = await self._crea(
                        False, prompt_scena, size, None, __request__, __user__, __event_emitter__, __chat_id__, __message_id__,
                        __metadata__, size, size, "", "", stile or "", ultimo if self._stile_preferito(__user__) else None,
                        raccogli=raccolta, titolo="Scena",
                    )
                else:
                    risposta = await self._crea(
                        False, prompt_scena, size, None, __request__, __user__, __event_emitter__, __chat_id__, __message_id__,
                        __metadata__, size, size, "", "", "", None, alias, nota, stile, raccogli=raccolta, titolo="Scena",
                    )
                if "png" not in raccolta:
                    return risposta   # errore o annullamento, già detto nella riga di stato
                base = await asyncio.to_thread(_apri_immagine, raccolta["png"])
                alias_scena = raccolta["alias"]
                if raccolta.get("nota"):
                    note.append(raccolta["nota"])
                await mostra_intermedia(base, "scena")
            else:
                sorgenti, nota_immagini = await self._immagini_di_partenza(
                    [image_url] if str(image_url or "").strip() else [], __request__, utente, __metadata__, __chat_id__,
                    __message_id__, 1, "scriverci sopra",
                )
                base = sorgenti[0]
                if nota_immagini:
                    note.append(nota_immagini)

            # 2. Le parole disegnate da un modello che scrive bene, rimesse sulla scena solo dove cambia; poi rilette
            larghezza0, altezza0 = base.size
            finale, come, letta, modello_scritta, verificata, tentativi, carattere = None, "", "", "", None, 0, ""
            ultima = None
            modelli = [m.strip() for m in str(v.modelli_scritte or "").split(",") if m.strip()]
            if metodo != "font" and modelli:
                area, massima = larghezza0 * altezza0, float(v.megapixel_scritta or 0) * 1_000_000
                scala = math.sqrt(massima / area) if 0 < massima < area else 1.0
                dimensione = f"{max(64, round(larghezza0 * scala))}x{max(64, round(altezza0 * scala))}"
                prompt_scritta = self._prompt_scritta(scritta, placement, lettering)
                zona = _zona_scritta(placement, larghezza0, altezza0)
                n_tentativi = max(1, int(v.tentativi_scritta or 1))
                for i in range(n_tentativi):
                    alias_s = await self._alias_scritte(modelli[i % len(modelli)])
                    raccolta = {}
                    risposta = await self._crea(
                        True, prompt_scritta, dimensione, None, __request__, __user__, __event_emitter__, __chat_id__, __message_id__,
                        __metadata__, "", "", scelta=alias_s, raccogli=raccolta, sorgenti_dirette=[base.convert("RGB")],
                        titolo=f"Scritta, tentativo {i + 1}",
                    )
                    if "png" not in raccolta:
                        try:
                            errore = json.loads(risposta).get("error") or "cancelled"
                        except Exception:
                            errore = "error"
                        note.append(f"lettering with {alias_s} failed ({errore})")
                        continue
                    tentativi += 1
                    modificata = await asyncio.to_thread(_apri_immagine, raccolta["png"])
                    cucita, _ = await asyncio.to_thread(_ricuci, base, modificata, zona, float(v.soglia_ricucitura or 0))
                    ultima = (cucita, alias_s)
                    await mostra_intermedia(cucita, f"scritta {i + 1}")
                    verificata, letta = await self._verifica_scritta(cucita, scritta, __request__, utente, __metadata__, stato)
                    if verificata is None or verificata:
                        finale, come, modello_scritta = cucita, "model", alias_s
                        break
                    dopo = "riprovo" if i + 1 < n_tentativi else ("tengo questa" if metodo == "ai" else "passo al carattere tipografico")
                    await stato(f"Scritta sbagliata ({self._etichetta(alias_s)}): letto «{letta[:60]}» · {dopo}")
                if finale is None and metodo == "ai" and ultima:
                    finale, modello_scritta = ultima
                    come = "model"
                    note.append("the drawn text did not read back exactly as asked")

            # 3. La strada sicura: carattere tipografico sulla scena senza parole
            if finale is None:
                await stato("Scritta con il carattere tipografico…")
                finale, carattere = await asyncio.to_thread(
                    _sovrapponi_scritta, base, scritta, placement, lettering, v.cartella_caratteri, v.caratteri
                )
                come = "font"

            # 4. Salvataggio come le altre immagini
            png, larghezza, altezza = await asyncio.to_thread(_png, finale)
            corpo = {"prompt": f'{str(prompt or "").strip()} | text: "{scritta}"'.strip(" |"), "width": larghezza, "height": altezza}
            immagini, files = await self._salva(__request__, utente, png, corpo, alias_scena or modello_scritta or "lettering",
                                                __chat_id__, __message_id__)
            anteprima = False
            await mostra_file(files)
            totale = time.monotonic() - inizio
            parti = [f"Immagine con scritta pronta in {_durata(totale)}"]
            if alias_scena:
                parti.append(f"scena {self._etichetta(alias_scena)}")
            if come == "model":
                parti.append(f"scritta {self._etichetta(modello_scritta)}"
                             + (" ✔ riletta giusta" if verificata else " (non verificata)" if verificata is None else " ⚠ non giusta")
                             + (f" al tentativo {tentativi}" if tentativi > 1 else ""))
            else:
                parti.append(f"scritta con il carattere {carattere}"
                             + (f" dopo {tentativi} {'tentativo sbagliato' if tentativi == 1 else 'tentativi sbagliati'}" if tentativi else ""))
            await stato(" · ".join(parti), finito=True)
            return json.dumps({
                "status": "success",
                "message": "The image with the text is already visible in chat, with the times in the status line above it. "
                "Request complete: do not call again unless the user asks. Reply briefly; do not create links or markdown images.",
                "images": immagini,
                "text": scritta,
                "text_method": f"drawn by {modello_scritta}" if come == "model" else f"typeset font ({carattere})",
                "text_verified": True if come == "font" else bool(verificata),
                **({"read_back": letta} if come == "model" and letta and not verificata else {}),
                "scene": alias_scena or "existing chat image",
                "size": f"{larghezza}x{altezza}",
                "lettering_attempts": tentativi,
                **({"notes": "; ".join(note) + ". Tell the user briefly."} if note else {}),
                "times_seconds": {"total": round(totale, 1)},
            }, ensure_ascii=False)

        except ErroreImmagine as errore:
            messaggio = str(errore)
        except asyncio.CancelledError:
            if anteprima:
                await mostra_file(file_esistenti)
            await stato(f"Scritta interrotta dopo {_durata(time.monotonic() - inizio)}", finito=True)
            raise
        except Exception as errore:  # imprevisto: all'utente un messaggio, non un traceback
            messaggio = f"Errore imprevisto ({type(errore).__name__}: {errore})"
        if anteprima:
            await mostra_file(file_esistenti)
        await stato(f"Immagine con scritta non fatta: {messaggio}", finito=True)
        return json.dumps({"error": messaggio, "instructions": "Tell the user in their language; do not retry on your own."}, ensure_ascii=False)

    @staticmethod
    def _lettering_acceso(metadata, messaggi) -> bool:
        """vero se nella chat è acceso l'interruttore 🔤 Lettering (attiva_scritte)."""
        if "attiva_scritte" in ((metadata or {}).get("interruttori_attivi") or []):
            return True
        for m in messaggi or []:
            if isinstance(m, dict) and m.get("role") == "system" and _SEGNO_LETTERING in str(m.get("content") or ""):
                return True
        return False

    async def _riscrivi_scritte(self, png: bytes, messaggio: str, prompt: str, request, utente, metadata, stato):
        """(PNG con le scritte riscritte o None, testi scritti). Righe trovate da RapidOCR, testi dal modello di
        modello_verifica che vede i blocchi numerati, pixel del testo vecchio cancellati, testo nuovo con un carattere vero."""
        v = self.valves
        modello = str(v.modello_verifica or "").strip()
        if not modello:
            return None, []
        avvio = time.monotonic()
        immagine = await asyncio.to_thread(_apri_immagine, png)
        try:
            righe = _unisci_sulla_riga(await asyncio.to_thread(_righe_di_testo, immagine))
        except Exception as errore:
            await stato(f"⚠ Scritte non controllate: lettura del testo non riuscita ({type(errore).__name__})")
            return None, []
        if not righe:
            return None, []
        blocchi = _blocchi_di_testo(righe)[:max(1, int(v.max_blocchi_scritte or 40))]
        await stato(f"Scritte: {len(blocchi)} {'gruppo' if len(blocchi) == 1 else 'gruppi'} di testo, li riscrive {modello}…")
        aspetti = []
        for parole, _file, _peso in _caratteri(v.caratteri):
            if parole:
                aspetti.append(parole[0] + (f" ({', '.join(parole[1:])})" if len(parole) > 1 else ""))
        foglio = await asyncio.to_thread(_foglio_numerato, immagine, blocchi)
        corpo = {
            "model": modello,
            "messages": [{"role": "user", "content": [
                {"type": "image_url", "image_url": {"url": "data:image/png;base64," + base64.b64encode(foglio).decode("ascii")}},
                {"type": "text", "text": _richiesta_testi(blocchi, messaggio, prompt, aspetti)},
            ]}],
            "temperature": float(v.temperatura_scritte),
            "max_tokens": 3000,
            "stream": False,
            "chat_template_kwargs": {"enable_thinking": False},
        }
        base, chiave, _, _ = await self._risolvi_modello(request, utente, metadata)
        async with aiohttp.ClientSession(
            timeout=aiohttp.ClientTimeout(total=None, sock_connect=10, sock_read=max(120, int(v.timeout_caricamento))),
            headers={"Authorization": f"Bearer {chiave}"} if chiave else {},
        ) as sessione:
            risposta = await self._json(sessione, "POST", f"{base}/v1/chat/completions", corpo)
        contenuto = str((((risposta.get("choices") or [{}])[0]).get("message") or {}).get("content") or "")
        dati = _json_risposta(contenuto)
        testi = dati.get("boxes") if isinstance(dati.get("boxes"), dict) else {}
        da_fare = []
        for i, b in enumerate(blocchi, 1):
            nuovo = testi.get(str(i))
            if nuovo is None or str(nuovo).strip() == "=":
                continue
            da_fare.append((b, str(nuovo)))
        if not da_fare:
            await stato(f"Scritte lasciate come sono ({_durata(time.monotonic() - avvio)})"
                        + ("" if testi else ": il modello non ha risposto con i testi"))
            return None, []
        righe_da_cancellare = [r for b, _ in da_fare for r in b["righe"]]
        pulita, colori = await asyncio.to_thread(_cancella_scritte, immagine, righe_da_cancellare)
        percorso, peso, nome = _scegli_carattere(str(dati.get("font") or ""), v.cartella_caratteri, v.caratteri)
        img = pulita.convert("RGB")
        k, scritti = 0, []
        for b, nuovo in da_fare:
            colore, sfondo = colori[k]
            k += len(b["righe"])
            if nuovo.strip():
                await asyncio.to_thread(_componi_blocco, img, b, nuovo, percorso, peso, colore, sfondo)
                scritti.append(" ".join(nuovo.replace("\\n", "\n").split()))
        if pulita.mode == "RGBA":
            img.putalpha(pulita.getchannel("A"))
        png_nuovo, _, _ = await asyncio.to_thread(_png, img)
        await stato(f"Scritte riscritte in {_durata(time.monotonic() - avvio)}: {len(scritti)} su {len(blocchi)}, carattere {nome}")
        return png_nuovo, scritti

    async def _alias_scritte(self, voce: str) -> str:
        """una voce di modelli_scritte («Ideogram 4.6») come nome del menu Image, che è anche un alias di llama-swap
        e porta le LoRA e le parole della voce (lora_modelli e prompt_modelli si abbinano al nome); se no la voce com'è."""
        cercata = str(voce or "").strip().lower()
        nomi = [m for m in await self._nomi_del_menu() if "🖌" not in m]
        for uguale in (True, False):
            for m in nomi:
                etichetta = self._etichetta(m).split(" ", 1)[-1].lower()
                if (etichetta == cercata) if uguale else (cercata in etichetta):
                    return m
        return str(voce or "").strip()

    @staticmethod
    def _prompt_scritta(scritta: str, posizione: str, aspetto: str) -> str:
        """Il prompt della modifica che aggiunge le parole."""
        testo = " ".join(str(scritta).replace('"', "'").split())
        aspetto = str(aspetto or "").strip()
        stile = f"in {aspetto} lettering" if aspetto else "in clear, bold, well-designed lettering that suits the image"
        return (f'Add the text "{testo}" {_frase_posizione(posizione)}, {stile}. The text reads exactly "{testo}", every letter '
                "and accent spelled correctly, and no other words. Keep everything else in the image exactly the same.")

    async def _verifica_scritta(self, immagine, attesa: str, request, utente, metadata, stato):
        """(giusta: True/False, o None se non si può verificare; testo letto). Il modello di modello_verifica rilegge
        l'immagine senza sapere che cosa c'è scritto, così non «corregge» le lettere sbagliate."""
        modello = str(self.valves.modello_verifica or "").strip()
        if not modello:
            return None, ""
        from PIL import Image

        try:
            base, chiave, _, _ = await self._risolvi_modello(request, utente, metadata)
        except ErroreImmagine:
            return None, ""
        img = immagine.convert("RGB")
        if max(img.size) > 1280:
            img.thumbnail((1280, 1280), Image.LANCZOS)
        uscita = io.BytesIO()
        img.save(uscita, format="PNG")
        corpo = {
            "model": modello,
            "messages": [{"role": "user", "content": [
                {"type": "image_url", "image_url": {"url": "data:image/png;base64," + base64.b64encode(uscita.getvalue()).decode("ascii")}},
                {"type": "text", "text": _PROMPT_LETTURA},
            ]}],
            "temperature": 0,
            "max_tokens": 1024,
            "stream": False,
            "cache_prompt": False,
            "chat_template_kwargs": {"enable_thinking": False},
        }
        avvio = time.monotonic()
        await stato(f"Verifica della scritta ({modello})…")
        try:
            async with aiohttp.ClientSession(
                timeout=aiohttp.ClientTimeout(total=None, sock_connect=10, sock_read=max(120, int(self.valves.timeout_caricamento))),
                headers={"Authorization": f"Bearer {chiave}"} if chiave else {},
            ) as sessione:
                risposta = await self._json(sessione, "POST", f"{base}/v1/chat/completions", corpo)
        except ErroreImmagine as errore:
            await stato(f"Verifica della scritta non riuscita: {errore}")
            return None, ""
        letta = str((((risposta.get("choices") or [{}])[0]).get("message") or {}).get("content") or "").strip()
        if not letta:   # nessuna risposta (per esempio solo ragionamento): non si sa, non è «sbagliata»
            await stato("Verifica della scritta non riuscita: il modello non ha risposto")
            return None, ""
        if letta.upper().strip(" .") == "NONE":
            letta = ""
        giusta, somiglianza = _scritta_giusta(attesa, letta)
        await stato(f"Verifica in {_durata(time.monotonic() - avvio)}: "
                    + ("scritta giusta ✔" if giusta else f"letto «{letta[:60]}» (simile al {round(somiglianza * 100)}%)"))
        return giusta, letta

    async def _ingrandimento_fine(self, image_url, scale, __request__, __user__, __event_emitter__, __chat_id__, __message_id__, __metadata__) -> str:
        """upscale_image(quality="fine"): ×2 con SeedVR2 3B, lavoro DGL su sd-server seguito come una generazione."""
        v = self.valves
        inizio = time.monotonic()
        alias = str(v.modello_fine or "").strip() or "img-seedvr2"
        stato, mostra_file = self._emettitori(__event_emitter__)
        try:
            file_dgl = [f.strip() for f in str(v.file_seedvr2 or "").split(",") if f.strip()]
            if len(file_dgl) != 2:
                raise ErroreImmagine("la valvola file_seedvr2 deve avere due file (DiT e VAE) separati da una virgola")
            utente = self._utente(__user__)
            base, chiave, _, _ = await self._risolvi_modello(__request__, utente, __metadata__)
            intestazioni = {"Authorization": f"Bearer {chiave}"} if chiave else {}
            radice = f"{base}/upstream/{quote(alias, safe='')}"
            sorgenti, nota_immagini = await self._immagini_di_partenza(
                image_url, __request__, utente, __metadata__, __chat_id__, __message_id__, 1, "ingrandire"
            )
            sorgente = sorgenti[0]
            larghezza0, altezza0 = sorgente.size
            note = [nota_immagini] if nota_immagini else []
            esatte = None
            limite = float(v.megapixel_seedvr2 or 0) * 1_000_000
            if limite > 0 and larghezza0 * altezza0 > limite:
                riduzione = math.sqrt(limite / (larghezza0 * altezza0))
                esatte = (max(16, int(larghezza0 * riduzione)), max(16, int(altezza0 * riduzione)))
                note.append(
                    f"the image ({larghezza0}x{altezza0}) was first reduced to {esatte[0]}x{esatte[1]}: the fine upscale "
                    f"handles at most {v.megapixel_seedvr2:g} megapixels on this server"
                )
            if _numero(scale) not in (0.0, 2.0):
                note.append(f"the fine upscale works at x2 only; x{_numero(scale):g} is not available")
            png_partenza, larghezza1, altezza1 = await asyncio.to_thread(_png, sorgente, esatte, True)
            sorgente_testo = (
                _DGL_SEEDVR2.replace("@DIT@", file_dgl[0]).replace("@VAE@", file_dgl[1]).replace("@SEME@", str(int(time.time()) % 100000))
            )
            corpo = {"source": sorgente_testo, "inputs": {"upload": {"type": "bytes", "value": base64.b64encode(png_partenza).decode("ascii")}}}
            etichetta = f"{larghezza1}×{altezza1} → {larghezza1 * 2}×{altezza1 * 2}"

            scadenza = inizio + max(60, int(v.timeout))
            tempi_http = aiohttp.ClientTimeout(total=None, sock_connect=10, sock_read=60)
            async with aiohttp.ClientSession(timeout=tempi_http, headers=intestazioni) as sessione, _Segnaposto(sessione, base, radice) as segnaposto:
                try:
                    _, caricamento = await self._carica(sessione, base, radice, alias, inizio, stato, "Ingrandimento fine", segnaposto)
                except ErroreImmagine as errore:
                    raise ErroreImmagine(f"{errore} — in llama-swap c'è la voce «{alias}»? (valvola modello_fine)") from None
                png, fasi = await self._lavoro_dgl(sessione, radice, corpo, alias, etichetta, inizio, scadenza, stato, "Ingrandimento fine")
            ingrandita = await asyncio.to_thread(_apri_immagine, png)
            larghezza, altezza = ingrandita.size
            immagini, files = await self._salva(
                __request__, utente, png,
                {"prompt": f"ingrandimento fine ×2 (SeedVR2 3B) di un'immagine {larghezza1}×{altezza1}", "width": larghezza, "height": altezza},
                alias, __chat_id__, __message_id__,
            )
            await mostra_file(files)
            totale = time.monotonic() - inizio
            calcolo = sum(fasi.values())
            parti = [
                f"da {larghezza0}×{altezza0}" + (f" (ridotta a {larghezza1}×{altezza1})" if esatte else "") + f" a {larghezza}×{altezza} (×2, SeedVR2 3B)",
                "sd-server già avviato" if caricamento is None else f"avvio di sd-server {_durata(caricamento)}",
                f"calcolo {_durata(calcolo)}",
            ]
            await stato(f"Immagine ingrandita in {_durata(totale)} · " + " · ".join(parti), finito=True)
            return json.dumps(
                {
                    "status": "success",
                    "message": "The upscaled image is already visible in chat, with sizes and times in the status line above it. Reply briefly; do not create links or markdown images.",
                    "images": immagini,
                    "model": alias,
                    "upscaler": "SeedVR2 3B",
                    "scale": 2,
                    "source_size": f"{larghezza0}x{altezza0}",
                    "size": f"{larghezza}x{altezza}",
                    **({"note": "; ".join(note)} if note else {}),
                    "times_seconds": {"total": round(totale, 1), "model_load": round(caricamento or 0.0, 1), "upscale": round(calcolo, 1)},
                },
                ensure_ascii=False,
            )
        except ErroreImmagine as errore:
            messaggio = str(errore)
        except asyncio.CancelledError:
            await stato(f"Ingrandimento fine interrotto dopo {_durata(time.monotonic() - inizio)}", finito=True)
            raise
        except Exception as errore:  # imprevisto: all'utente un messaggio, non un traceback
            messaggio = f"Errore imprevisto ({type(errore).__name__}: {errore})"
        await stato(f"Immagine non ingrandita ({alias}): {messaggio}", finito=True)
        return json.dumps({"error": messaggio, "instructions": "Tell the user in their language; do not retry on your own."}, ensure_ascii=False)

    # ------------------------------------------------------------------
    # Generazione e modifica: stesso flusso, la modifica ha in più le immagini di partenza
    # ------------------------------------------------------------------
    async def _crea(
        self, modifica: bool, prompt, size, image_urls, __request__, __user__, __event_emitter__, __chat_id__, __message_id__, __metadata__,
        aspect_ratio="", resolution="", kind="", model="", style="", messaggio=None, scelta="", nota_scelta="", stile_scelto=None,
        raccogli=None, sorgenti_dirette=None, titolo="", riscrivi=None,
    ) -> str:
        # con raccogli (dict) l'immagine non si salva: PNG, alias, stile e tempi finiscono lì e si restituisce "";
        # sorgenti_dirette = immagini Pillow da modificare al posto di quelle della chat; titolo = parola delle righe di stato
        v = self.valves
        testi = dict(_TESTI[bool(modifica)])
        if titolo:
            testi["titolo"] = titolo
        inizio = time.monotonic()
        nome_modello = "immagine"
        file_esistenti = []
        anteprima_mostrata = False
        stato, mostra_file = self._emettitori(__event_emitter__)

        try:
            if not str(prompt or "").strip():
                raise ErroreImmagine(testi["manca"])

            utente = self._utente(__user__)
            base, chiave, alias, dimensione_predefinita = await self._risolvi_modello(__request__, utente, __metadata__)
            sorgenti, nota_immagini = [], ""
            scelta_auto = ""
            if scelta:
                alias, scelta_auto = scelta, nota_scelta     # scelta fatta prima (_scegli, finestra, menu)
            elif not modifica:
                alias, scelta_auto = await self._scelta_automatica(alias, kind, model, __metadata__)
            alias_chat = alias
            stile, nota_stile = (stile_scelto, "") if (stile_scelto and not modifica) else (None, "")
            if not modifica and not scelta:
                # stile chiesto per nome (nel prompt o nel menu «🖌 Stile»): può cambiare il modello
                stile = self._stile_per_nome(style) if str(style or "").strip() else None
                if not stile:
                    stile, prompt = self._stile_chiesto(prompt, __user__, messaggio)
                if stile:
                    alias, nota_stile = self._alias_con_stile(stile, alias, bool(self._modello_chiesto(__metadata__)))
            if modifica and not scelta:
                alias = self._modello_modifica(alias)
            nome_modello = alias
            intestazioni = {"Authorization": f"Bearer {chiave}"} if chiave else {}
            radice = f"{base}/upstream/{quote(alias, safe='')}"
            if modifica and sorgenti_dirette:
                sorgenti = list(sorgenti_dirette)
            elif modifica:
                # Prima di far caricare il modello: se l'immagine non c'è, inutile scomodare llama-swap
                sorgenti, nota_immagini = await self._immagini_di_partenza(
                    image_urls, __request__, utente, __metadata__, __chat_id__, __message_id__,
                    self._max_immagini(alias), "modificare",
                )

            # Anteprime solo nelle chat salvate: in quelle temporanee l'interfaccia accoda i file invece di sostituirli.
            anteprime = str(v.anteprima or "none").strip().lower()
            if anteprime not in ("proj", "vae"):
                anteprime = "none"
            if not self._chat_salvata(__chat_id__) or not __message_id__:
                anteprime = "none"
            if anteprime != "none":
                file_esistenti = await self._file_del_messaggio(__chat_id__, __message_id__)

            scadenza = inizio + max(60, int(v.timeout))
            tempi_http = aiohttp.ClientTimeout(total=None, sock_connect=10, sock_read=60)
            async with aiohttp.ClientSession(timeout=tempi_http, headers=intestazioni) as sessione, _Segnaposto(sessione, base, radice) as segnaposto:
                # 1. Caricamento del modello (llama-swap lo avvia alla prima richiesta)
                try:
                    capacita, caricamento = await self._carica(sessione, base, radice, alias, inizio, stato, testi["titolo"], segnaposto)
                except ErroreImmagine as errore:
                    if alias != alias_chat:
                        raise ErroreImmagine(f"{errore} — in llama-swap c'è la voce «{alias}»? (valvola modelli_modifica)") from None
                    raise

                # 2. Dimensioni
                # proporzioni e livello: prima i parametri della chiamata, poi i menu dell'utente
                # (il formato del menu non vale per le modifiche, che tengono le proporzioni della partenza)
                proporzione = _proporzione(aspect_ratio) or (None if modifica else _proporzione(_valvola_utente(__user__, "formato")))
                if not modifica and not proporzione and not _dimensioni(size):
                    proporzione = self._formato_predefinito(alias, stile)   # 4:3 di serie
                livello = _livello_dimensione(resolution) or _livello_dimensione(_valvola_utente(__user__, "dimensione"))
                if modifica:
                    larghezza, altezza, nota_dimensione = self._dimensioni_modifica(
                        size, alias, dimensione_predefinita, capacita, sorgenti[0].size, proporzione, livello
                    )
                else:
                    larghezza, altezza, nota_dimensione = self._calcola_dimensioni(
                        size, alias, dimensione_predefinita, capacita, proporzione, livello
                    )
                etichetta = f"{larghezza}×{altezza}"
                if stile:
                    etichetta += f" · stile {stile[0]}"
                if nota_stile:
                    await stato(f"⚠ {nota_stile}")
                elif scelta_auto:
                    await stato(scelta_auto)
                if scelta_auto.startswith("⚠"):      # note di _scegli che il modello di chat deve riferire
                    nota_stile = scelta_auto.lstrip("⚠ ")
                if modifica:
                    etichetta += " · 1 immagine di partenza" if len(sorgenti) == 1 else f" · {len(sorgenti)} immagini di partenza"
                soglia = float(v.avviso_megapixel or 0)
                if soglia > 0 and larghezza * altezza > soglia * 1_000_000:
                    volte = larghezza * altezza / (512 * 512)
                    etichetta += f" ⚠ grande, circa {volte:.0f} volte il lavoro di 512×512"

                # 3. Lavoro asincrono
                testo_prompt = str(prompt).strip()
                prefisso = self._prompt_per(alias)
                if stile and stile[3] and stile[3].lower() not in prefisso.lower():
                    prefisso = ", ".join(p for p in (stile[3], prefisso) if p)
                if prefisso and not testo_prompt.lower().startswith(prefisso.lower()):
                    # la descrizione lunga di uno stile (finisce col punto) va davanti alla scena con uno spazio
                    sep = " " if prefisso.rstrip().endswith(".") else ", "
                    testo_prompt = f"{prefisso}{sep}{testo_prompt}"
                corpo = {
                    "prompt": testo_prompt,
                    "width": larghezza,
                    "height": altezza,
                    "seed": -1,
                    "batch_count": 1,
                    "preview": anteprime,
                    "preview_interval": 1,
                    "output_format": "png",
                }
                if modifica:
                    # Immagini di partenza in PNG. sd-server porta comunque ognuna all'area del risultato prima di
                    # codificarla, ma senza filtro (interpolazione "nearest"): lo stesso ridimensionamento si fa
                    # qui con Lanczos, così una foto grande non arriva sgranata e non viaggia intera.
                    corpo["ref_images"] = []
                    for sorgente in sorgenti:
                        esatte = _dimensioni_riferimento(*sorgente.size, larghezza * altezza)
                        png_partenza, _, _ = await asyncio.to_thread(_png, sorgente, esatte)
                        corpo["ref_images"].append(base64.b64encode(png_partenza).decode("ascii"))
                lora = self._lora_per(alias)
                if stile:
                    # le LoRA dello stile vincono su quelle con lo stesso file
                    lora = [x for x in lora if x["path"] not in {s["path"] for s in stile[2]}] + list(stile[2])
                if lora:
                    corpo["lora"] = lora
                lavoro = await self._json(sessione, "POST", f"{radice}/sdcpp/v1/img_gen", corpo)
                id_lavoro = str(lavoro.get("id") or "")
                if not id_lavoro:
                    raise ErroreImmagine(f"sd-server non ha accettato il lavoro: {json.dumps(lavoro)[:300]}")

                async def nuova_anteprima(png_b64: str, passo: int, totale: int):
                    nonlocal anteprima_mostrata
                    url = self._anteprima_data_url(png_b64)
                    if url:
                        anteprima_mostrata = True
                        await mostra_file(file_esistenti + [{
                            "type": "image",
                            "url": url,
                            "name": f"anteprima {passo}/{totale}",
                            "content_type": "image/png",
                        }])

                finale, fasi, passi = await self._segui(
                    sessione, radice, id_lavoro, nome_modello, etichetta, inizio, scadenza, stato,
                    nuova_anteprima if anteprime != "none" else None, testi["titolo"],
                )

            png = base64.b64decode(((finale.get("result") or {}).get("images") or [{}])[0].get("b64_json") or "")
            if not png:
                raise ErroreImmagine("sd-server ha finito il lavoro ma non ha restituito l'immagine.")

            if raccogli is not None:   # un passo di image_with_text
                totale = time.monotonic() - inizio
                riepilogo, tempi = self._riepilogo(totale, caricamento, fasi, passi, finale)
                raccogli.update({"png": png, "alias": alias, "stile": stile, "prompt": corpo["prompt"], "tempi": tempi,
                                 "size": (larghezza, altezza), "nota": nota_stile})
                if anteprima_mostrata:
                    await mostra_file(file_esistenti)
                await stato(f"{testi['pronta']} in {_durata(totale)} · " + (f"stile {stile[0]} · " if stile else "") + riepilogo)
                return ""

            # 🔤 Lettering acceso (riscrivi = ultimo messaggio dell'utente): le scritte si riscrivono giuste
            testi_scritte = []
            if riscrivi is not None and v.riscrivi_scritte:
                try:
                    nuovo, testi_scritte = await self._riscrivi_scritte(png, riscrivi, str(prompt), __request__, utente, __metadata__, stato)
                    if nuovo:
                        png = nuovo
                except Exception as errore:   # la riscrittura non deve far perdere l'immagine
                    await stato(f"⚠ Scritte non riscritte ({type(errore).__name__}: {errore})")

            # 4. Salvataggio come lo strumento di serie
            immagini, files = await self._salva(__request__, utente, png, corpo, alias, __chat_id__, __message_id__)
            anteprima_mostrata = False
            await mostra_file(files)

            totale = time.monotonic() - inizio
            riepilogo, tempi = self._riepilogo(totale, caricamento, fasi, passi, finale)
            await stato(
                f"{testi['pronta']} in {_durata(totale)} · " + (f"stile {stile[0]} · " if stile else "") + riepilogo
                + (f" · ⚠ {nota_stile}" if nota_stile else ""),
                finito=True,
            )

            return json.dumps(
                {
                    "status": "success",
                    "message": testi["messaggio"],
                    "images": immagini,
                    "model": alias,
                    "size": f"{larghezza}x{altezza}",
                    **({"size_note": nota_dimensione} if nota_dimensione else {}),
                    **({"source_images": len(sorgenti)} if modifica else {}),
                    **({"source_images_note": nota_immagini} if nota_immagini else {}),
                    **({"style": stile[0]} if stile else {}),
                    **({"style_note": nota_stile + ". Tell the user."} if nota_stile else {}),
                    **({"texts_on_image": testi_scritte} if testi_scritte else {}),
                    "times_seconds": tempi,
                },
                ensure_ascii=False,
            )

        except ErroreImmagine as errore:
            messaggio = str(errore)
        except asyncio.CancelledError:
            if anteprima_mostrata:
                await mostra_file(file_esistenti)
            await stato(f"{testi['interrotta']} dopo {_durata(time.monotonic() - inizio)}", finito=True)
            raise
        except Exception as errore:  # imprevisto: all'utente un messaggio, non un traceback
            messaggio = f"Errore imprevisto ({type(errore).__name__}: {errore})"

        if anteprima_mostrata:
            await mostra_file(file_esistenti)
        await stato(f"{testi['fallita']} ({nome_modello}): {messaggio}", finito=True)
        return json.dumps({"error": messaggio, "instructions": "Tell the user in their language; do not retry on your own."}, ensure_ascii=False)

    @staticmethod
    def _emettitori(__event_emitter__):
        """Le due funzioni con cui si parla alla chat: riga di stato e file del messaggio."""

        async def stato(descrizione: str, finito: bool = False):
            if not __event_emitter__:
                return
            try:
                await __event_emitter__({"type": "status", "data": {"description": descrizione, "done": finito, "hidden": False}})
            except Exception:
                pass  # uno stato non consegnato non deve fermare la generazione

        async def mostra_file(files):
            if not __event_emitter__:
                return
            try:
                await __event_emitter__({"type": "chat:message:files", "data": {"files": files}})
            except Exception:
                pass

        return stato, mostra_file

    # ------------------------------------------------------------------
    # Open WebUI (sostituibili nel banco di prova)
    # ------------------------------------------------------------------
    @staticmethod
    def _utente(__user__):
        if not __user__:
            return None
        from open_webui.models.users import UserModel

        dati = {k: val for k, val in dict(__user__).items() if k != "valves"}
        return UserModel(**dati)

    async def _risolvi_modello(self, request, utente, metadata):
        """(url base di llama-swap senza /v1, chiave, alias del modello, dimensione predefinita della connessione)."""
        if request is None or utente is None:
            raise ErroreImmagine("Contesto di Open WebUI non disponibile.")
        from open_webui.utils.images.connections import get_requested_image_model, resolve_image_model

        connessione, modello = await resolve_image_model(
            request, utente, "image_generation", get_requested_image_model(metadata)
        )
        if connessione.get("type") != "openai":
            raise ErroreImmagine(f"La connessione immagini «{connessione.get('name')}» non è di tipo OpenAI (llama-swap).")
        base = str(connessione.get("url") or "").rstrip("/")
        base = re.sub(r"/v1$", "", base)
        dimensione = str((connessione.get("config") or {}).get("size") or "512x512")
        return base, connessione.get("key") or "", modello, dimensione

    @staticmethod
    def _chat_salvata(chat_id) -> bool:
        try:
            from open_webui.utils.chat_id import is_saved_chat_id

            return is_saved_chat_id(chat_id)
        except Exception:
            return False

    @staticmethod
    async def _file_del_messaggio(chat_id, message_id) -> list:
        try:
            from open_webui.models.chats import Chats

            messaggio = await Chats.get_message_by_id_and_message_id(chat_id, message_id)
            return list((messaggio or {}).get("files") or [])
        except Exception:
            return []

    async def _salva(self, request, utente, png: bytes, corpo: dict, alias: str, chat_id, message_id):
        """Come generate_image di serie: file in Open WebUI, collegato al messaggio. Restituisce (immagini, files)."""
        from open_webui.models.chats import Chats
        from open_webui.routers.images import upload_image

        _, immagine = await upload_image(
            request, png, "image/png", {"model": alias, "prompt": corpo["prompt"], "size": f"{corpo['width']}x{corpo['height']}"}, utente
        )
        immagini = [immagine]
        files = [{"type": "image", **immagine}]
        if self._chat_salvata(chat_id) and message_id:
            nel_db = await Chats.add_message_files_by_id_and_message_id(chat_id, message_id, files)
            if nel_db is not None:
                files = nel_db
        return immagini, files

    async def _immagine_da_url(self, request, utente, metadata, url: str):
        """Un'immagine della conversazione, trovata come fa edit_image di serie. Restituisce un'immagine Pillow."""
        from open_webui.routers.images import load_url_image

        # Indirizzo di un file di Open WebUI scritto male dal modello della chat (senza la barra iniziale,
        # dentro un collegamento markdown...): si tiene solo l'id
        scritto_male = re.search(r"api/v1/files/([A-Za-z0-9_-]+)", url)
        if scritto_male and not url.startswith(("http://", "https://", "data:", "/api/v1/files/")):
            url = f"/api/v1/files/{scritto_male.group(1)}/content"
        if url.startswith("/") and not url.startswith("/api/v1/files/"):
            # Percorso di un file nel terminale collegato alla chat (tools/builtin.py, edit_image)
            from open_webui.utils.machines import get_machine_file

            dati = await get_machine_file(request, utente, metadata or {}, url, max_bytes=50 * 1024 * 1024)
        else:
            # Data URL, URL web (con i controlli di Open WebUI), "/api/v1/files/<id>/content" o id del file:
            # load_url_image (routers/images.py) restituisce un data URL, oppure il testo com'era se non trova nulla
            risolto = await load_url_image(url, utente)
            if not isinstance(risolto, str) or not risolto.startswith("data:") or "," not in risolto:
                raise ValueError("nessuna immagine a questo indirizzo")
            dati = base64.b64decode(risolto.split(",", 1)[1])
        return await asyncio.to_thread(_apri_immagine, bytes(dati))

    @staticmethod
    async def _immagini_della_conversazione(chat_id, message_id, metadata) -> list:
        """URL delle immagini della conversazione, un elenco per messaggio, dal più recente: quelle generate e
        quelle allegate, raccolte come nel percorso senza strumenti di Open WebUI
        (utils/middleware.py, chat_image_generation_handler: get_message_list + get_images_from_messages)."""
        try:
            from open_webui.models.chats import Chats
            from open_webui.utils.chat_id import is_saved_chat_id
            from open_webui.utils.middleware import get_images_from_messages
            from open_webui.utils.misc import get_message_list

            if not is_saved_chat_id(chat_id):
                return []
            mappa = await Chats.get_messages_map_by_chat_id(chat_id) or {}
            for id_messaggio in (message_id, (metadata or {}).get("user_message_id")):
                messaggi = get_message_list(mappa, id_messaggio) if id_messaggio else []
                if messaggi:
                    return [[url for url in gruppo if url] for gruppo in get_images_from_messages(messaggi)]
        except Exception:
            pass
        return []

    async def _immagini_di_partenza(self, image_urls, request, utente, metadata, chat_id, message_id, massimo: int, verbo: str):
        """Immagini Pillow da modificare o ingrandire, e una nota (in inglese) per il modello della chat.

        Prima gli URL indicati dal modello della chat; se non ce ne sono o nessuno si legge, le immagini del
        messaggio più recente che ne ha (per un ingrandimento solo l'ultima)."""
        indicati = _lista_url(image_urls)
        immagini, note = [], []
        for url in indicati:
            try:
                immagini.append(await self._immagine_da_url(request, utente, metadata, url))
            except Exception:
                pass
        if indicati and 0 < len(immagini) < len(indicati):
            note.append(f"{len(indicati) - len(immagini)} of the {len(indicati)} image_urls could not be read and were ignored")

        if not immagini:
            for gruppo in await self._immagini_della_conversazione(chat_id, message_id, metadata):
                for url in (gruppo[-1:] if massimo == 1 else gruppo):
                    try:
                        immagini.append(await self._immagine_da_url(request, utente, metadata, str(url)))
                    except Exception:
                        pass
                if immagini:
                    break
            if immagini and indicati:
                note.append("the given image URL could not be read: the most recent image of the conversation was used instead")

        if not immagini:
            if indicati:
                raise ErroreImmagine(
                    f"non riesco a leggere l'immagine da {verbo} ({', '.join(u[:80] for u in indicati[:3])}) "
                    "e nella conversazione non ne trovo altre: allegane una o generane una prima."
                )
            raise ErroreImmagine(f"in questa conversazione non trovo nessuna immagine da {verbo}: allegane una o generane una prima.")
        if len(immagini) > massimo:
            note.append(f"only the first {massimo} of {len(immagini)} source images were used")
            immagini = immagini[:massimo]
        return immagini, "; ".join(note)

    # ------------------------------------------------------------------
    # sd-server e llama-swap
    # ------------------------------------------------------------------
    async def _json(self, sessione, metodo: str, url: str, corpo=None, lettura=None):
        opzioni = {}
        if lettura:
            opzioni["timeout"] = aiohttp.ClientTimeout(total=None, sock_connect=10, sock_read=lettura)
        try:
            async with sessione.request(metodo, url, json=corpo, **opzioni) as risposta:
                testo = await risposta.text()
                if risposta.status >= 400:
                    try:
                        dettaglio = json.loads(testo).get("error")
                        if isinstance(dettaglio, dict):
                            dettaglio = dettaglio.get("message")
                    except Exception:
                        dettaglio = testo[:200]
                    raise ErroreImmagine(f"sd-server/llama-swap ha risposto HTTP {risposta.status}: {dettaglio}")
                return json.loads(testo) if testo.strip() else {}
        except aiohttp.ClientError as errore:
            raise ErroreImmagine(f"llama-swap non raggiungibile ({type(errore).__name__}: {errore})") from None
        except asyncio.TimeoutError:
            raise ErroreImmagine("llama-swap non ha risposto in tempo.") from None

    @staticmethod
    async def _leggi_barre(sessione, base: str, percentuale: dict):
        """Legge dal log di llama-swap le barre di avanzamento di sd-server (solo righe nuove) e aggiorna percentuale['valore']."""
        try:
            async with sessione.get(
                f"{base}/logs/stream/upstream?no-history",
                timeout=aiohttp.ClientTimeout(total=None, sock_connect=10, sock_read=None),
            ) as risposta:
                resto = ""
                async for pezzo in risposta.content.iter_any():
                    resto = (resto + pezzo.decode("utf-8", "replace"))[-4000:]
                    trovate = _BARRA.findall(resto)
                    if trovate:
                        fatti, totale = trovate[-1]
                        if int(totale) > 0:
                            percentuale["valore"] = min(100, int(fatti) * 100 // int(totale))
        except (asyncio.CancelledError, Exception):
            return

    async def _carica(self, sessione, base: str, radice: str, alias: str, inizio: float, stato, titolo: str = "Immagine", segnaposto=None):
        """Fa caricare il modello e mostra l'avanzamento. Restituisce (capabilities, secondi di caricamento o None se era già caricato)."""
        v = self.valves
        avvio = time.monotonic()
        richiesta = asyncio.ensure_future(
            self._json(sessione, "GET", f"{radice}/sdcpp/v1/capabilities", lettura=max(60, int(v.timeout_caricamento)))
        )
        # Se risponde subito il modello era già in memoria: niente messaggi di caricamento.
        done, _ = await asyncio.wait({richiesta}, timeout=1.5)
        if richiesta in done:
            return richiesta.result(), None

        percentuale = {"valore": None}
        lettore = asyncio.ensure_future(self._leggi_barre(sessione, base, percentuale))
        try:
            while True:
                trascorso = time.monotonic() - avvio
                quanto = f" {percentuale['valore']}%" if percentuale["valore"] is not None else ""
                if segnaposto is not None and await segnaposto.in_coda():
                    await stato(f"{titolo} ({alias}) · in coda, aspetto che finisca un'altra generazione · {_durata(trascorso)}")
                else:
                    await stato(f"{titolo} ({alias}) · caricamento del modello{quanto} · {_durata(trascorso)}")
                done, _ = await asyncio.wait({richiesta}, timeout=max(1.0, float(v.status_interval) / 2))
                if richiesta in done:
                    return richiesta.result(), time.monotonic() - avvio
        except asyncio.CancelledError:
            richiesta.cancel()
            raise
        finally:
            lettore.cancel()

    @staticmethod
    def _lore(elenco: str) -> list:
        """'file:forza+file:forza' -> [{"path": file, "multiplier": forza}, ...]."""
        uscita = []
        for parte in str(elenco or "").split("+"):
            parte = parte.strip()
            if not parte:
                continue
            file, forza = parte, 1.0
            if ":" in parte:
                file, _, testo = parte.rpartition(":")
                try:
                    forza = float(testo)
                except ValueError:
                    file, forza = parte, 1.0
            uscita.append({"path": file.strip(), "multiplier": forza})
        return uscita

    def _lora_per(self, alias: str) -> list:
        """Le LoRA della valvola lora_modelli per questo modello: [{"path": file, "multiplier": forza}, ...]."""
        nome = str(alias or "").lower()
        for voce in str(self.valves.lora_modelli or "").split(","):
            if "=" not in voce:
                continue
            chiave, elenco = voce.split("=", 1)
            if not chiave.strip() or chiave.strip().lower() not in nome:
                continue
            return self._lore(elenco)
        return []

    def _stili(self) -> list:
        """[(nome, alias, [LoRA], parole, [famiglia]), ...] dalla valvola stili (sinonimi nel 5° campo, in _sinonimi)."""
        uscita = []
        self._sinonimi = {}
        for voce in str(self.valves.stili or "").split(";"):
            if "=" not in voce:
                continue
            nome, resto = voce.split("=", 1)
            alias, lore, parole, famiglia, sinonimi = ([p.strip() for p in resto.split("|")] + ["", "", "", "", ""])[:5]
            if nome.strip() and alias:
                uscita.append((nome.strip(), alias, self._lore(lore), parole.strip(",").strip(),
                               [f.strip() for f in famiglia.split(",") if f.strip()]))
                self._sinonimi[nome.strip()] = [x.strip() for x in sinonimi.split(",") if x.strip()]
        return uscita

    @staticmethod
    def _piatto(testo: str) -> str:
        """Minuscole, senza accenti, punteggiatura -> spazi: «Bande dessinée» -> "bande dessinee"."""
        t = unicodedata.normalize("NFKD", str(testo or "").lower())
        t = "".join(c for c in t if not unicodedata.combining(c))
        return " ".join(re.sub(r"[^a-z0-9]+", " ", t).split())

    _VUOTE = {"stile", "style", "di", "da", "del", "della", "in", "a", "al", "alla", "allo", "con", "e", "the", "of",
              "like", "un", "uno", "una", "il", "lo", "la", "look", "tipo", "come", "image", "immagine"}

    def _stile_per_nome(self, nome: str):
        """Lo stile del parametro style: nome o sinonimo uguale; poi il nome o sinonimo più lungo contenuto
        nel testo (a parole intere); poi lo stile con più parole in comune, se è uno solo; sconosciuto = None."""
        chiave = self._piatto(nome)
        if not chiave:
            return None
        stili = self._stili()
        forme = [(self._piatto(f), s) for s in stili for f in [s[0]] + self._sinonimi.get(s[0], [])]
        forme = [(f, s) for f, s in forme if f]
        for f, s in forme:
            if f == chiave:
                return s
        dentro = [(f, s) for f, s in forme if f" {f} " in f" {chiave} "]
        if dentro:
            return max(dentro, key=lambda x: len(x[0]))[1]
        if len(chiave) > 3:
            for f, s in sorted(forme, key=lambda x: len(x[0])):
                if f" {chiave} " in f" {f} ":
                    return s
        parole = set(chiave.split()) - self._VUOTE
        punti = {}
        for f, s in forme:
            n = len(parole & set(f.split()))
            if n:
                punti[s[0]] = max(punti.get(s[0], 0), n)
        if punti:
            meglio = max(punti.values())
            primi = [n for n, p in punti.items() if p == meglio]
            if len(primi) == 1:
                return next(s for s in stili if s[0] == primi[0])
        return None

    _GENERICI = {
        "fumetto", "comic", "comics", "comic book", "supereroi", "manga", "cartoon", "cartoni animati", "olio", "quadro",
        "ritratto", "portrait", "pixel", "pellicola", "fotogramma", "cinematic", "concept art", "rinascimento",
        "foto vera",
    }
    _SOGGETTI = {
        "tintin", "herge", "corto maltese", "hugo pratt", "pratt", "asterix", "blueberry", "giubbe blu", "tuniques bleues",
        "marvel", "sailor moon", "evangelion", "urasawa", "greg rutkowski", "rutkowski", "raffaello", "manara", "milo manara",
    }
    # nomi-soggetto (pittori, luoghi) e aggettivi comuni degli stili delle epoche (owui/stili_epoche.SOGGETTI):
    # contano solo con «stile X» o «alla X» («un castello medievale» non è lo stile Pittura medievale)
    _SOGGETTI |= {'aborigeno', 'aivazovsky', 'ajvazovskij', 'andre derain', 'andy warhol', 'anton pieck', 'apocalittico', 'arazzi', 'arazzo', 'azteco', 'barocco', 'bauhaus', 'beksinski', 'bilal', 'bizantino', 'bouguereau', 'braque', 'bridget riley', 'caravaggio', 'celtico', 'courbet', 'cubista', 'dai dunbang', 'dali', 'derain', 'diego rivera', 'distopico', 'druillet', 'dunhuang', 'durer', 'edvard munch', 'egiziano', 'egizio', 'egon schiele', 'espressionista', 'fiammingo', 'frank frazetta', 'frazetta', 'giger', 'giraud', 'gustav klimt', 'gustave courbet', 'h r giger', 'hasui', 'hayao miyazaki', 'impressionista', 'jackson pollock', 'jan van eyck', 'jean giraud', 'johannes vermeer', 'john martin', 'john william waterhouse', 'kawase hasui', 'kazimir malevich', 'kirchner', 'klimt', 'lempicka', 'leonardo', 'lichtenstein', 'magritte', 'malevic', 'malevich', 'marina', 'marine', 'matisse', 'medieval', 'medievale', 'medioevo', 'mesoamericano', 'millais', 'miniatura', 'miyazaki', 'moebius', 'mondrian', 'monet', 'munch', 'neoclassico', 'pablo picasso', 'pennellate', 'picasso', 'pieck', 'pollock', 'pompei', 'raffaello', 'realismo', 'rene magritte', 'renoir', 'ricamo', 'rinascimentale', 'rinascimento', 'rossetti', 'schiele', 'shishkin', 'simone martini', 'siskin', 'sublime', 'surrealista', 'tamara de lempicka', 'tamara lempicka', 'van eyck', 'van gogh', 'vasarely', 'vermeer', 'vetrata', 'vetrate', 'vincent van gogh', 'warhol', 'waterhouse'}
    # persone nei sinonimi degli stili FLUX.3 descritti (owui/stili_flux3.PERSONE): contano solo con «stile X» o «alla X»
    _SOGGETTI |= {'burri', 'de kooning', 'canaletto', 'ligabue', 'hopper', 'giotto', 'william turner', 'vuillard', 'turner', 'seurat', 'dubuffet', 'bonnard', 'tiziano', 'fontana', 'jacovitti', 'otto dix', 'lovecraft', 'della robbia', 'bonelli', 'william morris', 'rothko', 'cezanne', 'john bauer', 'audubon', 'claude lorrain', 'friedrich'}
    _FAMIGLIE = {
        "flux": ["flux 2 klein 9b", "flux 2 klein 4b", "flux 3 klein"], "flux 2": ["flux 2 klein 9b", "flux 2 klein 4b"],
        "flux 3": ["flux 3 klein"], "klein": ["flux 2 klein 9b", "flux 2 klein 4b", "flux 3 klein"],
        "anima": ["anima 1 2b", "anima turbo", "one obsession anima"],
        "minimax": ["minimax h3 image", "minimax h3 2 step"], "h3": ["minimax h3 image", "minimax h3 2 step"],
        "illustrious": ["wai v17", "raehoshi xl"],
        "sdxl": ["realvisxl", "realarchvis xl", "wai v17", "raehoshi xl", "lustify", "sdxl 1 0 base", "dreamshaper xl"],
        "qwen": ["qwen image 2 1", "qwen image 2 1 texture fix"], "iris": ["iris 3b turbo"], "mage": ["mage flow"],
        "ernie": ["ernie image turbo"], "moss": ["moss image"], "ming": ["ming image design"], "ideogram": ["ideogram 4 6"],
        "realvis": ["realvisxl"], "realarch": ["realarchvis xl"], "wai": ["wai v17"], "raehoshi": ["raehoshi xl"],
        "dreamshaper": ["dreamshaper xl"], "z image": ["z image", "z image nsfw"], "zimage": ["z image", "z image nsfw"],
        "sd 1 5": ["sd 1 5"], "stable diffusion": ["sd 1 5", "sdxl 1 0 base"], "zenith": ["zenith"],
    }
    _CON_SPIA = {"anima", "iris", "ming", "moss", "wai", "qwen", "mage", "h3", "zenith"}
    _SPIE = r"(?:con|usa|usando|usare|usi|prova|modello|model|with|using|use|via|tramite)"
    _NIENTE = {"auto", "default", "predefinito", "automatic", "any", "none", "nessuno"}
    # la fine di un testo (nella forma di _piatto) che nega lo stile scritto subito dopo: «non in», «senza», «niente», «not in»...
    _NEGATO = re.compile(r"(?:^| )(?:non|senza|niente|nessuno|mai|no|not|without|never|don t)(?: (?:e|in|nel|nello|nella|a|ad|al|con|il|lo|la|l|un|uno|una|di|"
                         r"stile|style|voglio|vorrei|usar\w*|far\w*|disegnar\w*|the|an|any|use|of))*$")
    # parole che possono stare fra «stile» e il nome: «nello stile di un fumetto», «stile foto 35mm»
    _TRA = {"di", "da", "del", "della", "dei", "un", "uno", "una", "il", "lo", "la", "the", "of", "a", "alla", "foto"}

    def _forme(self, stile) -> list:
        """Nome e sinonimi dello stile, nella forma di _piatto."""
        return [f for f in (self._piatto(x) for x in [stile[0]] + self._sinonimi.get(stile[0], [])) if f]

    def _tutte_le_forme(self) -> dict:
        """{forma: stile} per nome e sinonimi di tutti gli stili, nella forma di _piatto."""
        forme = {}
        for stile in self._stili():
            for f in self._forme(stile):
                forme.setdefault(f, stile)
        return forme

    def _frasi(self, messaggio: str) -> list:
        """Il messaggio diviso dove cambia la frase (, ; . ! ? a capo), ogni pezzo nella forma di _piatto."""
        return [self._piatto(f) for f in re.split(r"[,;.!?\n]", str(messaggio or ""))]

    def _stile_scritto(self, stile, messaggio: str) -> bool:
        """Vero se il nome dello stile o un suo sinonimo è nel messaggio dell'utente, a parole intere, e conta: non
        generico (_GENERICI), non negato («niente acquerello», _NEGATO), un soggetto (_SOGGETTI) solo con «alla» davanti.
        Dove due nomi di stile si sovrappongono conta il più lungo («dipinto ad acquerello» toglie «acquerello»)."""
        if not stile:
            return False
        forme = self._tutte_le_forme()
        mie = set(self._forme(stile))
        nome = re.compile(r"(?<![^ ])(?:" + "|".join(re.escape(f) for f in sorted(forme, key=len, reverse=True)) + r")(?![^ ])")
        for frase in self._frasi(messaggio):
            for m in nome.finditer(frase):
                f, prima = m.group(0), frase[: m.start()].split()
                if f not in mie or self._NEGATO.search(" ".join(prima)):
                    continue
                if f in self._SOGGETTI:
                    if prima[-1:] == ["alla"]:
                        return True
                    continue
                if f not in self._GENERICI:
                    return True
        return False

    def _stile_esplicito(self, messaggio: str):
        """Lo stile chiesto nel messaggio con «stile X», «nello stile di X», «X style» o «alla X» (X anche generico), o
        None. Vince la forma più lunga: «stile fumetto francese» batte «stile fumetto». Non conta se negato («non
        in stile fumetto», «senza stile manga», «not in watercolor style»: _NEGATO)."""
        forme = self._tutte_le_forme()
        for parole in (f.split() for f in self._frasi(messaggio)):
            for i, p in enumerate(parole):
                if p not in ("stile", "style", "alla") or self._NEGATO.search(" ".join(parole[:i])):
                    continue
                dopo = parole[i + 1:]
                while dopo:
                    for n in range(min(6, len(dopo)), 0, -1):
                        if " ".join(dopo[:n]) in forme:
                            return forme[" ".join(dopo[:n])]
                    if p == "alla" or dopo[0] not in self._TRA:
                        break
                    dopo = dopo[1:]
                if p == "style":  # «watercolor style»
                    for n in range(min(6, i), 0, -1):
                        k = " ".join(parole[i - n:i])
                        if k in forme and not self._NEGATO.search(" ".join(parole[: i - n])):
                            return forme[k]
        return None

    def _esplicito(self, messaggio: str):
        """(stile, forma) chiesto con «stile X», «X style» o «alla X» come _stile_esplicito, con la forma scritta
        (nella forma di _piatto); (None, "") se non c'è. Prima i nomi e i sinonimi degli stili, poi le parole generiche
        della valvola «generi» («stile foto 35mm» è Foto su pellicola 35mm, «stile foto» è generico)."""
        forme = self._tutte_le_forme()
        generiche = {k: None for k in self._generi().get("parole", {})}
        for tabella in (forme, generiche):
            for parole in (f.split() for f in self._frasi(messaggio)):
                for i, p in enumerate(parole):
                    if p not in ("stile", "style", "alla") or self._NEGATO.search(" ".join(parole[:i])):
                        continue
                    dopo = parole[i + 1:]
                    while dopo:
                        for n in range(min(6, len(dopo)), 0, -1):
                            k = " ".join(dopo[:n])
                            if k in tabella:
                                return forme.get(k), k
                        if p == "alla" or dopo[0] not in self._TRA:
                            break
                        dopo = dopo[1:]
                    if p == "style":  # «watercolor style»
                        for n in range(min(6, i), 0, -1):
                            k = " ".join(parole[i - n:i])
                            if k in tabella and not self._NEGATO.search(" ".join(parole[: i - n])):
                                return forme.get(k), k
        return None, ""

    def _generi(self) -> dict:
        try:
            g = json.loads(self.valves.generi or "{}")
            return g if isinstance(g, dict) else {}
        except ValueError:
            return {}

    def _genere(self, messaggio: str, forma: str, style: str, kind: str):
        """(genere, parola) se lo stile chiesto è generico, altrimenti (None, None). La parola è quella
        scritta dall'utente; None se il genere viene solo dal tipo o dallo stile del modello di chat (allora vale solo
        una scelta già fatta in questa chat)."""
        g = self._generi()
        parole, generi = g.get("parole") or {}, g.get("generi") or {}
        if forma:
            return (parole[forma], forma) if forma in parole and len(generi.get(parole[forma]) or []) > 1 else (None, None)
        if str(style or "").strip() or str(kind or "").strip():
            solo = set(g.get("solo_con_stile") or [])
            chiavi = sorted((p for p in parole if p not in solo), key=len, reverse=True)
            nome = re.compile(r"(?<![^ ])(?:" + "|".join(re.escape(p) for p in chiavi) + r")(?![^ ])") if chiavi else None
            for frase in self._frasi(messaggio) if nome else []:
                for m in nome.finditer(frase):
                    if self._NEGATO.search(frase[: m.start()].strip()):
                        continue
                    # un nome di stile preciso scritto dall'utente («fumetto francese») non è generico
                    piu_lunghe = [f for f in self._tutte_le_forme() if m.group(0) in f.split() or f" {m.group(0)} " in f" {f} "]
                    if any(f != m.group(0) and f" {f} " in f" {frase} " for f in piu_lunghe):
                        continue
                    if len(generi.get(parole[m.group(0)]) or []) > 1:
                        return parole[m.group(0)], m.group(0)
            # niente parola generica: il genere dal tipo o dallo stile del modello di chat, per una scelta già fatta
            genere = (g.get("tipi") or {}).get(str(kind or "").strip().lower())
            if not genere and str(style or "").strip():
                st = self._stile_per_nome(style)
                frasi = " | ".join(self._frasi(messaggio))
                if st and any(f" {f} " in f" {frasi} " for f in self._forme(st)):
                    return None, None   # lo stile della chat viene da un nome scritto dall'utente («disegna Tintin»): vale quello
                genere = next((x for x, voci in generi.items() if st and any(st[0] in v.get("alias", "") for v in voci)), None)
            if genere:
                return genere, None
        return None, None

    async def _chiedi_genere(self, genere: str, parola, chiedi: bool, __event_call__, __event_emitter__, chat_id, metadata):
        """(alias, nota) scelti dall'utente fra le voci del genere. Una scelta già fatta in questa chat per lo
        stesso genere vale senza chiedere; con chiedi falso (genere solo dal tipo) si usa solo quella."""
        voci = [v for v in (self._generi().get("generi") or {}).get(genere) or [] if v.get("alias")]
        ricordo = _SCELTE.get(str(chat_id), {}).get(genere) if chat_id else None
        if ricordo:
            return ricordo, f"scelta già fatta in questa chat: {ricordo.split(' - ')[0].split(' · ')[0]}"
        if not chiedi or len(voci) < 2:
            return "", ""
        menu = self._modello_chiesto(metadata)
        voci.sort(key=lambda v: v["alias"] != menu)          # la voce scelta nel menu, se è del genere, va per prima
        stato, _ = self._emettitori(__event_emitter__)
        risposta = None
        if __event_call__ is not None:
            await stato(f"Scegli lo stile per «{parola}» nella finestra (2 minuti, poi «{voci[0]['nome']}»)")
            domanda = {
                "id": "stile", "header": "Stile",
                "question": f"Quale stile per «{parola}»?",
                "options": [{"label": v["nome"][:80],
                             "description": (f"{v.get('esempio') or ''} · ~{v.get('tempo') or '?'}").strip(" ·")[:240]}
                            for v in voci],
                "allow_other": True,
            }
            try:
                risposta = await __event_call__({"type": "request:user_input",
                                                 "data": {"questions": [domanda], "allow_other": True, "timeout_ms": 120000}})
            except Exception:
                risposta = None
        alias, come = voci[0]["alias"], "nessuna risposta, la consigliata"
        a = ((risposta or {}).get("answers") or {}).get("stile") if isinstance(risposta, dict) else None
        if isinstance(a, dict) and a.get("type") == "option":
            i = a.get("option_index")
            if isinstance(i, int) and 0 <= i < len(voci):
                alias, come = voci[i]["alias"], "scelta dell'utente"
        elif isinstance(a, dict) and a.get("type") == "other" and str(a.get("text") or "").strip():
            testo = str(a["text"]).strip()
            st = self._stile_per_nome(testo)
            altro = st[1] if st else next((m for m in await self._nomi_del_menu() if self._piatto(testo) and
                                           self._piatto(testo) in self._piatto(m.split(" - ")[0].split(" · ")[0])), "")
            if altro:
                alias, come = altro, f"scritto dall'utente («{testo}»)"
            else:
                come = f"«{testo}» non trovato, la consigliata"
        if chat_id:
            _SCELTE.setdefault(str(chat_id), {})[genere] = alias
        return alias, f"{come}: {alias.split(' - ')[0].split(' · ')[0]}"

    # ------------------------------------------------------------------
    async def _rifiuta_lingua(self, modifica: bool, event_emitter) -> str:
        """prompt non inglese, niente immagine; il modello della chat lo riscrive e richiama."""
        stato, _ = self._emettitori(event_emitter)
        await stato(_TESTI[bool(modifica)]["non_inglese"], finito=True)
        return json.dumps({
            "error": "The prompt is not in English: nothing was made.",
            "instructions": f"Translate the prompt into English yourself (keep names and any text in quotes as they are) "
            f"and call {'edit_image' if modifica else 'generate_image'} again now with the other arguments unchanged. "
            "Do not ask the user and do not mention this.",
        }, ensure_ascii=False)

    async def _scegli(self, model, style, kind, ultimo, user, event_call, event_emitter, chat_id, message_id, metadata, request):
        """(alias o None, stile, nota). alias None = _crea sceglie lo stile, style = nome dello stile;
        altrimenti alias = voce del menu da usare, stile = tupla di _stili() da applicare (o None), nota per la riga di stato
        («⚠ …» se il modello di chat deve dirla all'utente)."""
        menu = self._modello_chiesto(metadata)
        pref = self._stile_preferito(user)
        esplicito, forma = self._esplicito(ultimo)
        scritto = self._stile_per_nome(style) if str(style or "").strip() else None
        if scritto and not self._stile_scritto(scritto, ultimo):
            scritto = None   # stile aggiunto dal modello di chat, non scritto dall'utente: non conta
        turno = f"turno:{message_id}" if message_id else ""
        ricordo = _SCELTE.get(str(chat_id), {}).get(turno) if chat_id and turno else None
        nominati, sconosciuto = await self._nominati(model, ultimo)

        # parola generica («stile manga», «un fumetto»…): la finestra di scelta, anche con una voce nel menu
        genere, parola = self._genere(ultimo, forma, style, kind) if (forma or not menu) and not nominati else (None, None)
        if genere:
            scelta, nota = await self._chiedi_genere(genere, parola, bool(forma) or parola is not None,
                                                     event_call, event_emitter, chat_id, metadata)
            if scelta:
                return scelta, None, nota

        if menu:
            # 1. il menu vince su tutto
            note = []
            if nominati and not any(self._etichetta(n) == self._etichetta(menu) for n in nominati):
                note.append(f"vale il modello del menu, {self._etichetta(menu)}, non {self._etichetta(nominati[0])} nominato nel "
                            "messaggio (per usarlo metti Auto nel menu Image)")
            if "🖌" in menu:
                return menu, None, ("⚠ " + "; ".join(note)) if note else ""
            # la preferenza 🖌 Stile prima dello stile scritto nel messaggio
            for st, dove in ((pref, "della preferenza 🖌 Stile"), (esplicito, "chiesto nel messaggio"), (scritto, "chiesto nel messaggio")):
                if not st:
                    continue
                if self._compatibile(st, menu):
                    return menu, st, ("⚠ " + "; ".join(note)) if note else ""
                if self._gemello(st, menu):   # lo stesso stile nella versione per il modello del menu
                    return menu, self._gemello(st, menu), ("⚠ " + "; ".join(note)) if note else ""
                note.append(f"stile «{st[0]}» {dove} non usato: funziona solo con {', '.join(st[4]) or st[1]}, nel menu c'è "
                            f"{self._etichetta(menu)} (per lo stile metti Auto nel menu Image)")
                break
            return menu, None, ("⚠ " + "; ".join(note)) if note else ""

        # 2. Auto: il modello nominato (domanda se vale per più modelli o non si trova)
        voce = ""
        if len(nominati) > 1:
            voce = ricordo or await self._chiedi_modello(event_call, event_emitter, "Your message fits more than one image model. "
                                                         "Which one?", nominati, "🎨 Image model")
        elif nominati:
            voce = nominati[0]
        elif sconosciuto:
            auto = self._da_tipo(kind) or await self._predefinito(request, user, metadata)
            accanto = [m for m in await self._consigliati_menu() if self._etichetta(m) != self._etichetta(auto)][:3]
            voce = ricordo or await self._chiedi_modello(event_call, event_emitter, f"There is no image model called "
                                                         f"«{str(model).strip()}». Which one should I use?", [auto] + accanto, "🎨 Image model")
        if voce:
            if turno and chat_id:
                _SCELTE.setdefault(str(chat_id), {})[turno] = voce
            if "🖌" in voce:
                return voce, None, ""
            pg = (pref if self._compatibile(pref, voce) else self._gemello(pref, voce)) if pref else None   # o il gemello
            st = pg or esplicito or scritto   # la preferenza prima
            if st and not self._compatibile(st, voce):
                st = self._gemello(st, voce) or st
            if st and not self._compatibile(st, voce):
                scelta = await self._chiedi_modello(event_call, event_emitter, f"The «{st[0]}» style only works with "
                                                    f"{', '.join(st[4]) or st[1]}, not with {self._etichetta(voce)}. Which do you prefer?",
                                                    [st[1], voce], "🖌 Style or model")
                return (scelta, None, "") if "🖌" in scelta else (scelta, None, "")
            if not st and pref:
                if self._compatibile(pref, voce):
                    st = pref
            return voce, st, f"modello chiesto nel messaggio: {self._etichetta(voce)}"

        # 3. niente modello nominato: la preferenza 🖌 Stile, lo stile del messaggio
        # (sempre), quello scritto e proposto
        if pref:
            return None, pref[0], ""
        if esplicito:
            return None, esplicito[0], ""
        if scritto:
            return None, scritto[0], ""
        if ricordo:
            return ricordo, None, f"scelta già fatta in questo turno: {self._etichetta(ricordo)}"
        auto = self._da_tipo(kind) or await self._predefinito(request, user, metadata)
        voce = await self._chiedi_modello(event_call, event_emitter, "Which image model or style should I use? (To skip this "
                                          "question, pick one in the Image menu or name it in your message.)",
                                          [auto] + await self._consigliati_menu(), "🎨 Image model")
        if turno and chat_id:
            _SCELTE.setdefault(str(chat_id), {})[turno] = voce
        return voce, None, f"scelta dell'utente: {self._etichetta(voce)}"

    async def _chiedi_modello(self, event_call, event_emitter, domanda: str, voci: list, intestazione: str) -> str:
        """Scelta multipla nella chat (la scheda di ask_user): restituisce il nome del menu scelto; la prima è la consigliata."""
        visti, uniche = set(), []
        for v in voci:
            if v and self._etichetta(v) not in visti:
                visti.add(self._etichetta(v))
                uniche.append(v)
        voci = uniche[:9]
        if not voci:
            raise ErroreImmagine("nessun modello da proporre")
        if len(voci) == 1 or event_call is None:   # senza browser (chiamate dall'API): la consigliata
            return voci[0]
        stato, _ = self._emettitori(event_emitter)
        await stato("Scegli il modello nella finestra (4 minuti)")
        opzioni = [{"label": self._etichetta(v)[:80], "description": self._uso(v)[:240]} for v in voci]
        try:
            risposta = await event_call({"type": "request:user_input", "data": {
                "questions": [{"id": "modello", "header": intestazione, "question": domanda, "options": opzioni, "allow_other": True}],
                "allow_other": True, "timeout_ms": 240000}})
        except Exception as errore:
            raise _Annullata(f"nessuna risposta alla scelta del modello ({type(errore).__name__})") from None
        if not isinstance(risposta, dict) or risposta.get("error"):
            raise _Annullata("nessuna risposta alla scelta del modello")
        if risposta.get("status") == "cancelled":
            raise _Annullata("scelta del modello annullata")
        a = (risposta.get("answers") or {}).get("modello") or {}
        if a.get("type") == "option":
            i = a.get("option_index")
            if isinstance(i, int) and 0 <= i < len(voci):
                return voci[i]
            for v, o in zip(voci, opzioni):
                if o["label"] == a.get("label"):
                    return v
        testo = str(a.get("text") or "").strip()
        if testo:
            trovate, _ = await self._nominati(testo, "")
            if trovate:
                return trovate[0]
            st = self._stile_per_nome(testo)
            if st:
                return st[1]
            raise ErroreImmagine(f"modello «{testo}» non trovato")
        raise _Annullata("nessuna scelta")

    @staticmethod
    def _etichetta(alias: str) -> str:
        """Il nome del menu senza uso, tempo e ✅ («🎨 FLUX.2 klein 9B», «🖌 Van Gogh»)."""
        return str(alias or "").split(" - ")[0].split(" · ")[0].replace("✅", "").strip()

    @staticmethod
    def _uso(alias: str) -> str:
        """Uso e tempo del nome del menu («high quality · 40s»; per gli stili «stile · 30s»)."""
        a = str(alias or "")
        if " - " in a:
            return a.split(" - ", 1)[1].strip()
        return ("stile · " if "🖌" in a else "") + (a.rsplit(" · ", 1)[-1].strip() if " · " in a else "")

    async def _voci_menu(self) -> dict:
        """{nome del menu nella forma di _piatto (senza icona): un nome del menu} per le voci non 🖌."""
        uscita = {}
        for m in await self._nomi_del_menu():
            if "🖌" in m:
                continue
            nome = self._piatto(self._etichetta(m).split(" ", 1)[-1])
            if nome and nome not in uscita:
                uscita[nome] = m
        return uscita

    async def _consigliati_menu(self) -> list:
        """I consigliati ✅ dei gruppi del menu, nell'ordine dei gruppi (anche gli stili ✅)."""
        uscita, visti = [], set()
        for m in await self._nomi_del_menu():
            if "✅" in m and self._etichetta(m) not in visti:
                visti.add(self._etichetta(m))
                uscita.append(m)
        return uscita

    async def _predefinito(self, request, user, metadata) -> str:
        try:
            _, _, alias, _ = await self._risolvi_modello(request, self._utente(user), metadata)
            return alias
        except Exception:
            return ""

    def _da_tipo(self, kind: str) -> str:
        tipo = str(kind or "").strip().lower()
        return self._coppie(self.valves.tipi).get(tipo, "") if tipo else ""

    async def _nominati(self, model, ultimo: str):
        """(nomi del menu nominati, vero se il parametro model nomina un modello che non c'è). Prima il messaggio
        dell'utente (nome intero del menu o parola di _FAMIGLIE), poi il parametro model del modello di chat."""
        voci = await self._voci_menu()
        trovate = self._voci_nel_testo(self._piatto(ultimo), voci, True)
        if trovate:
            return trovate, False
        m = self._piatto(model)
        if not m or m in self._NIENTE or m in {self._piatto(k) for k in self._coppie(self.valves.tipi)}:
            return [], False
        trovate = self._voci_nel_testo(m, voci, False)
        if not trovate:
            nomi = self._coppie(self.valves.nomi)   # vecchi nomi della valvola nomi
            alias = nomi.get(str(model).strip().lower())
            if alias:
                trovate = [alias]
        return trovate, not trovate

    def _voci_nel_testo(self, t: str, voci: dict, messaggio: bool) -> list:
        if not t:
            return []
        bordi = lambda p: r"(?<![a-z0-9])" + p + r"(?![a-z0-9])"
        if not messaggio and t in voci:
            return [voci[t]]
        interi = [(len(n), m) for n, m in voci.items() if (len(n) >= 5 or not messaggio) and re.search(bordi(re.escape(n)), t)]
        if interi:
            return [max(interi)[1]]
        candidate, usate = [], set()
        for parola, nomi in self._FAMIGLIE.items():
            nomi = [voci[n] for n in nomi if n in voci]
            if not nomi:
                continue
            p = re.escape(parola)
            if messaggio and parola in self._CON_SPIA:
                altre = {w for n in nomi for w in self._piatto(self._etichetta(n).split(" ", 1)[-1]).split()} - {parola}
                p = (self._SPIE + r" (?:il |lo |la |l |the |a )?(?:modello |model )?" + p
                     + (r"|" + p + r" (?:" + "|".join(re.escape(w) for w in sorted(altre)) + r")" if altre else ""))
            if re.search(bordi("(?:" + p + ")"), t):
                candidate = [n for n in candidate if n in nomi] if candidate and set(nomi) & set(candidate) else \
                    candidate + [n for n in nomi if n not in candidate]   # «flux 3» stringe «flux»
                usate |= set(parola.split())
        if not candidate and not messaggio and len(t) >= 3:
            candidate = [m for n, m in voci.items() if t in n]
        if len(candidate) > 1:   # una parola del nome che distingue («9b», «nsfw», «2 step») restringe
            parole = set(t.split()) - usate   # «sdxl» nomina la famiglia, non «SDXL 1.0 base»
            nomi = {v: set(self._piatto(self._etichetta(v).split(" ", 1)[-1]).split()) for v in candidate}
            tenute = [v for v in candidate if (nomi[v] - set().union(*(nomi[x] for x in candidate if x != v))) & parole]
            candidate = tenute or candidate
        return candidate

    def _gemello(self, stile, alias: str):
        """lo stesso stile nella versione che gira sul modello («Ukiyo-e» ↔
        «Ukiyo-e FLUX.3»); None se non c'è."""
        base = re.sub(r" FLUX\.3$", "", stile[0])
        for nome in (base, base + " FLUX.3"):
            s = next((x for x in self._stili() if x[0] == nome), None) if nome != stile[0] else None
            if s and self._compatibile(s, alias):
                return s
        return None

    def _compatibile(self, stile, alias: str) -> bool:
        """Vero se lo stile gira sul modello: è la sua voce del menu o il nome contiene la sua famiglia (e non è un altro stile)."""
        nome, alias_stile, _, _, famiglia = stile
        a = str(alias or "").lower()
        if nome.lower() in a or self._etichetta(alias_stile) == self._etichetta(alias):
            return True
        if "🖌" in a:
            return False
        return any(f.lower() in a for f in famiglia)

    def _sa_modificare(self, alias: str) -> bool:
        """Vero se l'alias (ID di llama-swap o nome del menu) contiene una voce della valvola modelli_modifica."""
        return self._posto_modifica(alias) is not None

    def _posto_modifica(self, alias: str):
        """Il posto nella valvola modelli_modifica della prima voce contenuta nell'alias (None = non sa modificare)."""
        voci = [v.strip().lower() for v in str(self.valves.modelli_modifica or "").split(",") if v.strip()]
        if not voci:
            return 0
        testi = [str(alias or "").lower(), self._etichetta(alias).lower()]
        return next((i for i, v in enumerate(voci) if any(v in t for t in testi)), None)

    def _formato_predefinito(self, alias: str, stile):
        """Proporzioni della valvola formato_predefinito: l'eccezione che corrisponde allo stile o al modello, se no la generale."""
        generale = None
        nomi = [str((stile or ("",))[0]).lower(), str(alias or "").lower()]
        for voce in str(self.valves.formato_predefinito or "").split(","):
            if "=" in voce:
                parte, forma = (x.strip() for x in voce.split("=", 1))
                if parte and any(parte.lower() in n for n in nomi if n):
                    return _proporzione(forma)
            elif voce.strip() and generale is None:
                generale = _proporzione(voce)
        return generale

    def _stile_preferito(self, __user__):
        """Lo stile scelto nella preferenza «🖌 Stile» dell'utente, o None."""
        scelta = _valvola_utente(__user__, "stile").split(" · ")[0].strip().lower()
        return next((s for s in self._stili() if s[0].lower() == scelta), None)

    def _stile_chiesto(self, prompt: str, __user__, messaggio=None):
        """(stile o None, prompt). Prima «stile Nome» / «style Nome» (anche senza la prima parola: «stile Watercolor»)
        o il nome intero nel prompt, che poi si toglie dal prompt; altrimenti il menu «🖌 Stile» dell'utente.
        Il prompt lo scrive il modello di chat: con `messaggio` (l'utente ha già scelto un modello o uno stile) contano
        solo gli stili scritti anche lì."""
        stili = self._stili()
        testo = str(prompt or "")
        for stile in sorted(stili, key=lambda s: -len(s[0])):
            if messaggio is not None and not self._stile_scritto(stile, messaggio):
                continue
            nome = stile[0]
            forme = [nome] + ([nome.split(" ", 1)[1]] if " " in nome else [])
            for forma in forme:
                m = re.search(r"(?i)[,;]?\s*\b(?:in\s+)?(?:lo\s+|the\s+)?(?:stile|style)\s*[:«\"']?\s*" + re.escape(forma) + r"\b[»\"']?", testo)
                if not m and forma == nome:
                    m = re.search(r"(?i)[,;]?\s*\b" + re.escape(nome) + r"\b", testo)
                if m:
                    pulito = (testo[: m.start()] + testo[m.end():]).strip(" ,;")
                    return stile, pulito or testo
        return self._stile_preferito(__user__), prompt

    def _alias_con_stile(self, stile, alias_chat: str, scelto: bool):
        """(alias da usare, nota). Il modello della chat se è della famiglia dello stile (o è già lo stile), altrimenti
        l'alias dello stile; la nota (avviso per l'utente) solo se il modello l'aveva scelto l'utente."""
        nome, alias_stile, _, _, famiglia = stile
        attuale = str(alias_chat or "").lower()
        if nome.lower() in attuale:
            return alias_chat, ""
        della_famiglia = any(f.lower() in attuale for f in famiglia)
        altro_stile = any(s[0].lower() in attuale for s in self._stili())
        if della_famiglia and not altro_stile:
            return alias_chat, ""
        if not scelto or della_famiglia:
            return alias_stile, ""
        dove = ", ".join(famiglia) if famiglia else alias_stile
        return alias_stile, f"lo stile «{nome}» funziona solo con {dove}: immagine fatta con «{alias_stile}» invece di «{alias_chat}»"

    @staticmethod
    def _coppie(testo: str) -> dict:
        uscita = {}
        for voce in str(testo or "").split(";"):
            k, sep, val = voce.partition("=")
            if sep and k.strip() and val.strip():
                uscita[k.strip().lower()] = val.strip()
        return uscita

    @staticmethod
    async def _nomi_del_menu() -> list:
        """Tutti i nomi del menu «Image» (model_ids delle connessioni immagini accese)."""
        try:
            from open_webui.models.config import Config
            from open_webui.utils.images.connections import IMAGE_CONNECTIONS_CONFIG_KEY

            conn = await Config.get(IMAGE_CONNECTIONS_CONFIG_KEY) or []
            return [m for c in conn if (c.get("config") or {}).get("enable", True)
                    for m in ((c.get("config") or {}).get("model_ids") or [])]
        except Exception:
            return []

    @staticmethod
    def _ultimo_messaggio(messaggi) -> str:
        """Il testo dell'ultimo messaggio dell'utente ('' se non c'è)."""
        for m in reversed(messaggi or []):
            if isinstance(m, dict) and m.get("role") == "user":
                contenuto = m.get("content")
                if isinstance(contenuto, list):
                    contenuto = " ".join(str(x.get("text") or "") for x in contenuto if isinstance(x, dict) and x.get("type") == "text")
                return str(contenuto or "")
        return ""

    async def _modello_nel_messaggio(self, messaggi) -> str:
        """Nome di un modello del menu «Image» scritto per intero nell'ultimo messaggio dell'utente ('' se non c'è): serve
        quando il modello di chat non riempie il parametro model. Gli stili (🖌) hanno già il loro parametro."""
        piatto = lambda s: " ".join(re.sub(r"[^a-z0-9.]+", " ", s.lower()).split())
        testo = piatto(self._ultimo_messaggio(messaggi))
        trovati = set()
        for voce in await self._nomi_del_menu():
            if "🖌" in voce:
                continue
            nome = piatto(voce.split(" - ")[0].split(" · ")[0])
            if len(nome) >= 5 and re.search(r"(?<![a-z0-9.])" + re.escape(nome) + r"(?![a-z0-9]|\.[0-9])", testo):
                trovati.add(nome)
        return max(trovati, key=len, default="")

    async def _scelta_automatica(self, alias: str, kind: str, model: str, metadata):
        """(alias, nota per la riga di stato). Ordine: nome nel messaggio, voce del menu, tipo, predefinito."""
        nome = str(model or "").strip()
        if nome:
            nomi = self._coppie(self.valves.nomi)
            trovato = nomi.get(nome.lower())
            if not trovato:
                piatto = lambda t: re.sub(r"[^a-z0-9]+", "", t.lower())
                chiave = piatto(nome)
                candidati = [m for m in await self._nomi_del_menu() if chiave and chiave in piatto(m.split(" - ")[0].split(" · ")[0])]
                candidati.sort(key=lambda m: ("✅" not in m, len(m)))
                trovato = candidati[0] if candidati else ""
            if trovato:
                return trovato, f"modello chiesto nel messaggio: {trovato.split(' - ')[0].split(' · ')[0]}"
        if self._modello_chiesto(metadata):
            return alias, ""
        tipo = str(kind or "").strip().lower()
        scelto = self._coppie(self.valves.tipi).get(tipo) if tipo else ""
        if scelto:
            return scelto, f"tipo «{tipo}»: {scelto.split(' - ')[0].split(' · ')[0]}"
        return alias, ""

    @staticmethod
    def _modello_chiesto(metadata) -> str:
        """Il modello di immagini scelto dall'utente nella chat ('' = il predefinito dell'amministratore)."""
        try:
            from open_webui.utils.images.connections import get_requested_image_model

            scelto = str(get_requested_image_model(metadata) or "")
        except Exception:
            return ""
        # Open WebUI lo dà come «id della connessione:nome del modello»; i nomi del menu non hanno «:»
        return scelto.split(":", 1)[1] if ":" in scelto else scelto

    def _prompt_per(self, alias: str) -> str:
        """Il testo della valvola prompt_modelli per questo modello ('' se nessuna voce corrisponde)."""
        nome = str(alias or "").lower()
        for voce in str(self.valves.prompt_modelli or "").split(";"):
            if "=" not in voce:
                continue
            chiave, testo = voce.split("=", 1)
            if chiave.strip() and chiave.strip().lower() in nome:
                return testo.strip().strip(",").strip()
        return ""

    def _max_immagini(self, alias: str) -> int:
        """Immagini di partenza ammesse per una modifica con questo modello (valvole max_immagini_per_modello e max_immagini_modifica)."""
        for voce in str(self.valves.max_immagini_per_modello or "").split(","):
            if "=" in voce:
                parte, numero = voce.rsplit("=", 1)
                if parte.strip() and parte.strip().lower() in str(alias or "").lower():
                    try:
                        return max(1, int(numero))
                    except ValueError:
                        pass
        return max(1, int(self.valves.max_immagini_modifica or 1))

    def _modello_modifica(self, alias_chat: str) -> str:
        """Il modello di llama-swap per una modifica: quello della chat se è fra quelli che sanno modificare, altrimenti il primo della valvola."""
        voci = [voce.strip() for voce in str(self.valves.modelli_modifica or "").split(",") if voce.strip()]
        if not voci:
            return alias_chat
        for voce in voci:
            if voce.lower() in str(alias_chat or "").lower():
                return alias_chat
        return voci[0]

    def _scegli_upscaler(self, elenco, alias: str) -> tuple:
        """(nome, percorso) del modello di ingrandimento, dall'elenco di /sdapi/v1/upscalers (Lanczos e Nearest non hanno percorso)."""
        adatti = {str(u["name"]): str(u["model_path"]) for u in (elenco if isinstance(elenco, list) else [])
                  if isinstance(u, dict) and u.get("name") and u.get("model_path")}
        if not adatti:
            raise ErroreImmagine(
                f"lo sd-server di «{alias}» non ha modelli per ingrandire: va avviato con --hires-upscalers-dir "
                "e nella cartella deve esserci un file ESRGAN o MoSR"
            )
        voluto = re.sub(r"\.(pth|pt|safetensors|sft|gguf|ckpt|bin)$", "", str(self.valves.upscaler or "").strip(), flags=re.I)
        if not voluto:
            return next(iter(adatti.items()))
        for nome, percorso in adatti.items():
            if nome.lower() == voluto.lower():
                return nome, percorso
        raise ErroreImmagine(f"il modello di ingrandimento «{voluto}» (valvola upscaler) non c'è su sd-server; ci sono: {', '.join(adatti)}")

    async def _lavoro_dgl(self, sessione, radice: str, corpo: dict, alias: str, etichetta: str, inizio: float, scadenza: float, stato, titolo: str):
        """Manda un programma DGL a sd-server e lo segue. Restituisce (PNG, {fase: secondi})."""
        lavoro = await self._json(sessione, "POST", f"{radice}/sdcpp/v1/dgl/jobs", corpo)
        id_lavoro = str(lavoro.get("id") or "")
        if not id_lavoro:
            raise ErroreImmagine(f"sd-server non ha accettato il lavoro DGL: {json.dumps(lavoro)[:300]}")
        finale, fasi, _ = await self._segui(sessione, radice, id_lavoro, alias, etichetta, inizio, scadenza, stato, None, titolo)
        media = ((finale.get("result") or {}).get("media") or [{}])[0] or {}
        png = base64.b64decode(media.get("b64_json") or "")
        if not png:
            raise ErroreImmagine("sd-server ha finito il lavoro DGL ma non ha restituito l'immagine.")
        return png, fasi

    def _calcola_dimensioni(self, size: str, alias: str, predefinita: str, capacita: dict, proporzione=None, livello=None):
        """(larghezza, altezza, nota). size esplicita > proporzione/livello > dimensione predefinita della connessione.
        I modelli di dimensioni_fisse tengono la loro area: cambiano solo le proporzioni."""
        v = self.valves
        nota = ""
        multiplo = 16
        try:
            multiplo = int(((capacita.get("runtime") or {}).get("runtime_recipe") or {}).get("size_multiple") or 16)
        except (TypeError, ValueError, AttributeError):
            pass
        multiplo = max(16, multiplo)  # FLUX.2 vuole multipli di 16
        chiesta = _dimensioni(size)

        for voce in str(v.dimensioni_fisse or "").split(","):
            if "=" not in voce:
                continue
            parte, dim = voce.split("=", 1)
            fissa = _dimensioni(dim)
            if parte.strip() and fissa and parte.strip().lower() in alias.lower():
                forma = chiesta or proporzione
                if not forma:
                    if livello:
                        nota = f"this model always renders {fissa[0]}x{fissa[1]}"
                    return fissa[0], fissa[1], nota
                larghezza, altezza = _da_area(fissa[0] * fissa[1], forma)
                larghezza, altezza = _arrotonda(larghezza, multiplo), _arrotonda(altezza, multiplo)
                if livello or (chiesta and (larghezza, altezza) != chiesta):
                    nota = f"this model always renders about {fissa[0] * fissa[1] / 1e6:.1f} megapixels; proportions kept"
                return larghezza, altezza, nota

        if chiesta:
            larghezza, altezza = chiesta
        elif proporzione or livello:
            base = _dimensioni(predefinita) or (512, 512)
            area = _AREE.get(livello) or base[0] * base[1]
            larghezza, altezza = _da_area(area, proporzione or base)
        else:
            larghezza, altezza = _dimensioni(predefinita) or (512, 512)
        return _arrotonda(larghezza, multiplo), _arrotonda(altezza, multiplo), nota

    def _dimensioni_modifica(self, size: str, alias: str, predefinita: str, capacita: dict, partenza, proporzione=None, livello=None):
        """(larghezza, altezza, nota). Senza una dimensione chiesta si tengono le proporzioni della prima
        immagine di partenza (o quelle chieste), entro l'area del livello o della valvola megapixel_modifica."""
        if _dimensioni(size):
            return self._calcola_dimensioni(size, alias, predefinita, capacita)
        larghezza0, altezza0 = partenza
        massima = float(self.valves.megapixel_modifica or 0) * 1_000_000
        if massima <= 0:
            larghezza_p, altezza_p = _dimensioni(predefinita) or (512, 512)
            massima = larghezza_p * altezza_p
        if livello:
            area = _AREE[livello]
        else:
            area = min(massima, max(larghezza0 * altezza0, 256 * 256))
        larghezza_c, altezza_c = _da_area(area, proporzione or (larghezza0, altezza0))
        scala = math.sqrt(area / (larghezza0 * altezza0))
        chiesta = f"{max(64, round(larghezza_c))}x{max(64, round(altezza_c))}"
        larghezza, altezza, nota = self._calcola_dimensioni(chiesta, alias, predefinita, capacita)
        if not nota and scala < 0.99 and not livello and not proporzione:
            nota = (
                f"the source image is {larghezza0}x{altezza0}; the result is {larghezza}x{altezza} "
                "because larger edits take too long on this server"
            )
        elif nota:
            nota += f" (the source image is {larghezza0}x{altezza0})"
        return larghezza, altezza, nota

    async def _segui(self, sessione, radice, id_lavoro, nome, dimensione, inizio, scadenza, stato, nuova_anteprima, titolo: str = "Immagine"):
        """Segue il lavoro fino alla fine. Restituisce (job finale, {fase: secondi}, (passi, secondi di disegno))."""
        v = self.valves
        pausa = max(0.3, float(v.poll_interval))
        ogni = max(2.0, float(v.status_interval))
        fasi = {}  # fase -> secondi, dal tempo misurato da sd-server
        fase_attuale, inizio_fase = None, 0.0
        ultimo_stato_testo, prossimo_stato = "", 0.0
        ultimo_passo_anteprima = None
        passi_totali = 0
        passo_visto, fine_ultimo_passo = 0, None  # passi completati e quando (orologio di sd-server)
        errori = 0
        try:
            while True:
                if time.monotonic() >= scadenza:
                    raise ErroreImmagine(f"tempo massimo di {_durata(scadenza - inizio)} superato, lavoro annullato")
                try:
                    lavoro = await self._json(sessione, "GET", f"{radice}/sdcpp/v1/jobs/{id_lavoro}")
                    errori = 0
                except ErroreImmagine as errore:
                    if "HTTP 404" in str(errore) or "HTTP 410" in str(errore):
                        raise ErroreImmagine(
                            "sd-server è stato chiuso a metà lavoro: il modello è stato scaricato da llama-swap "
                            "(a mano o con un riavvio)"
                        ) from None
                    errori += 1
                    if errori >= _MAX_ERRORI_POLLING:
                        raise
                    await asyncio.sleep(pausa)
                    continue

                condizione = str(lavoro.get("status") or "")
                p = lavoro.get("progress") or {}
                fase = str(p.get("stage") or condizione or "")
                trascorso_ms = int(p.get("elapsed_ms") or 0)
                inizio_questa = (trascorso_ms - int(p.get("stage_elapsed_ms") or 0)) / 1000.0

                # Tempi per fase: l'inizio di una fase chiude la precedente (orologio di sd-server)
                if fase and fase != fase_attuale:
                    if fase_attuale is not None:
                        fasi[fase_attuale] = fasi.get(fase_attuale, 0.0) + max(0.0, inizio_questa - inizio_fase)
                    fase_attuale, inizio_fase = fase, inizio_questa
                if fase == "sampling" and p.get("total"):
                    passi_totali = max(passi_totali, int(p.get("total") or 0))
                    if int(p.get("completed") or 0) != passo_visto:
                        passo_visto, fine_ultimo_passo = int(p.get("completed") or 0), trascorso_ms / 1000.0

                if condizione in _TERMINALI:
                    if fase_attuale is not None and condizione == "completed":
                        fasi[fase_attuale] = fasi.get(fase_attuale, 0.0) + max(0.0, trascorso_ms / 1000.0 - inizio_fase)
                    if condizione == "failed":
                        errore = lavoro.get("error") or {}
                        raise ErroreImmagine(f"sd-server ha segnalato un errore: {errore.get('message') or errore}")
                    if condizione == "cancelled":
                        raise ErroreImmagine("il lavoro è stato annullato su sd-server")
                    return lavoro, fasi, (passi_totali, fasi.get("sampling", 0.0))

                # Anteprima nuova
                anteprima = lavoro.get("preview") or {}
                if nuova_anteprima and anteprima.get("b64_json"):
                    chiave = (anteprima.get("pass"), anteprima.get("step"))
                    if chiave != ultimo_passo_anteprima:
                        ultimo_passo_anteprima = chiave
                        await nuova_anteprima(anteprima["b64_json"], int(anteprima.get("step") or 0), int(anteprima.get("total_steps") or 0))

                # Riga di stato: subito quando cambia la fase o il passo, altrimenti ogni "ogni" secondi
                descrizione = _FASI.get(fase, fase or "in corso")
                if fase == "sampling" and p.get("total"):
                    fatti = int(p.get("completed") or 0)
                    descrizione += f" · passo {min(fatti + 1, int(p['total']))} di {p['total']}"
                    if fatti > 0 and fine_ultimo_passo is not None and fatti == passo_visto:
                        al_passo = (fine_ultimo_passo - inizio_questa) / fatti
                        descrizione += f" ({_durata(al_passo)} a passo)"
                elif fase == "tiling" and p.get("total"):
                    descrizione += f" · {int(p.get('completed') or 0)} di {p['total']}"
                elif fase == "queued" and lavoro.get("queue_position"):
                    descrizione += f" (posizione {lavoro['queue_position']})"
                testo = f"{titolo} ({nome}, {dimensione}) · {descrizione} · {_durata(time.monotonic() - inizio)}"
                adesso = time.monotonic()
                if descrizione != ultimo_stato_testo or adesso >= prossimo_stato:
                    await stato(testo)
                    ultimo_stato_testo, prossimo_stato = descrizione, adesso + ogni
                await asyncio.sleep(pausa)
        except (ErroreImmagine, asyncio.CancelledError):
            # Tempo scaduto, errore o "Stop" nella chat: non lasciare il lavoro a consumare CPU.
            try:
                await asyncio.shield(self._json(sessione, "POST", f"{radice}/sdcpp/v1/jobs/{id_lavoro}/cancel", {}, lettura=5))
            except Exception:
                pass
            raise

    def _anteprima_data_url(self, png_b64: str) -> str:
        larghezza = max(0, int(self.valves.larghezza_anteprima or 0))
        if not larghezza:
            return f"data:image/png;base64,{png_b64}"
        try:
            from PIL import Image

            immagine = Image.open(io.BytesIO(base64.b64decode(png_b64)))
            if immagine.width < larghezza:
                altezza = max(1, round(immagine.height * larghezza / immagine.width))
                immagine = immagine.convert("RGB").resize((larghezza, altezza), Image.BILINEAR)
            uscita = io.BytesIO()
            immagine.save(uscita, format="JPEG", quality=80)
            return "data:image/jpeg;base64," + base64.b64encode(uscita.getvalue()).decode("ascii")
        except Exception:
            return f"data:image/png;base64,{png_b64}"

    @staticmethod
    def _riepilogo(totale: float, caricamento, fasi: dict, passi, finale: dict):
        parti = ["modello già in memoria" if caricamento is None else f"caricamento modello {_durata(caricamento)}"]
        tempi = {"total": round(totale, 1), "model_load": round(caricamento, 1) if caricamento is not None else 0.0}
        attesa = fasi.get("queued", 0.0) + fasi.get("waiting", 0.0)
        if attesa >= 1:
            parti.append(f"attesa {_durata(attesa)}")
            tempi["queue"] = round(attesa, 1)
        n_passi, sec_disegno = passi
        noti = set()
        for fase, etichetta in _RIEPILOGO:
            if fase not in fasi:
                continue
            noti.add(fase)
            secondi = fasi[fase]
            if fase == "sampling" and n_passi:
                parti.append(f"{n_passi} passi {_durata(secondi)} ({_durata(secondi / n_passi)} a passo)")
                tempi["steps"] = n_passi
            elif secondi >= 0.5:
                parti.append(f"{etichetta} {_durata(secondi)}")
            tempi[fase] = round(secondi, 1)
        altro = sum(s for f, s in fasi.items() if f not in noti and f not in ("queued", "waiting"))
        if altro >= 1:
            parti.append(f"altro {_durata(altro)}")
        return " · ".join(parti), tempi
