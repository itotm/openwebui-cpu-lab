"""Described FLUX.3 styles, generated from a style list and one description per style (do not edit by hand).

- STILI: styles that run on FLUX.3 klein with a prompt only, in the format of catalogo_immagini.STILI plus synonyms; the
  seventh field is the long English description (60-100 words: medium first, then technique, named colours, line,
  texture and light) that the Images tool puts at the start of the prompt.
- DESCRITTI: long description for the other prompt-only FLUX.3 styles (it replaces their short prefix).
- SPOSTATI: styles that use FLUX.3 klein with the long description instead of a LoRA.
- GRUPPI_STILI: the thematic groups of catalogo_immagini.GRUPPI where each style appears.
- ESEMPI: Italian sentence and English subject of each thumbnail."""


STILI = [('img-flux3-klein',
  '🚶',
  'Bianco e nero da strada',
  '35s',
  'strada, grana, istante',
  '',
  'Black-and-white street photograph shot on 35mm Tri-X film pushed to ISO 1600 with a 35mm wide-angle lens on a rangefinder camera: coarse visible grain, deep inky blacks and bright paper whites, '
  'high contrast printed on glossy fibre-based silver gelatin paper. Candid decisive-moment framing, slightly tilted horizons, layered foreground and background, hard midday sun with long graphic '
  'shadows or flat overcast city light, zone-focused depth of field, a touch of motion blur at the edges, the gritty spontaneous energy of mid-century urban photography.',
  'Fotografia di strada in bianco e nero, grana forte e contrasti netti, colta al volo; su FLUX.3 klein, solo prompt',
  ['street photography', 'fotografia di strada', 'street in bianco e nero', 'foto di strada bianco e nero']),
 ('img-flux3-klein',
  '🕵️',
  'Film noir',
  '35s',
  'ombre nette, notte',
  '',
  '1940s film noir movie still, black-and-white 35mm nitrate film photographed with hard tungsten key lights: deep chiaroscuro, venetian-blind shadow stripes across walls, isolated pools of light in '
  'darkness, wet reflective pavements, haze and cigarette smoke catching the beam, low camera angles and tilted Dutch framing, wide-angle lens distortion, silver grey midtones and crushed blacks, '
  'soft halation around practical lamps, the fine grain of a projected print and a fatalistic, suspenseful nocturnal atmosphere.',
  'Fotogramma di un noir hollywoodiano anni 40: bianco e nero, ombre a strisce, fumo e luci dure; su FLUX.3 klein, solo prompt',
  ['film noir anni 40', 'noir hollywoodiano', 'stile film noir', 'classic film noir']),
 ('img-flux3-klein',
  '🖼️',
  'Polaroid',
  '35s',
  'istantanea, bordo bianco',
  '',
  'Instant film photograph from a 1970s integral instant camera, shown as the whole square print with its thick white frame and wider bottom margin: soft slightly blurry plastic lens, on-camera '
  'flash or window light, washed-out creamy highlights, warm yellow and teal colour shifts, faded magenta-tinted blacks, low contrast, chemical streaks and uneven development spots near the edges, '
  'gentle vignetting, a small square format and the intimate snapshot feel of a family photo kept for decades in a drawer.',
  'Foto istantanea quadrata col bordo bianco, colori sbiaditi e caldi, aria da album di famiglia; su FLUX.3 klein, solo prompt',
  ['foto istantanea', 'instant film', 'instant photo', 'stile polaroid', 'foto polaroid']),
 ('img-flux3-klein',
  '📸',
  'Foto con flash anni 2000',
  '35s',
  'flash diretto, digitale',
  '',
  'Early-2000s compact digital camera snapshot taken with harsh direct on-camera flash: bright blown-out foregrounds, dark falloff into the background, hard black shadow outlines behind objects, a '
  'slight red-eye glow, cool bluish white balance, oversaturated JPEG colours with compression noise and sharpening halos, a low resolution four-megapixel look, wide-angle lens at eye level, crooked '
  'casual framing, an orange date stamp in the lower corner and the candid party-photo mood of an old digital memory card.',
  'Scatto da fotocamera compatta digitale dei primi anni 2000: flash sparato, sfondo buio, data in arancione; su FLUX.3 klein, solo prompt',
  ['flash anni 2000', 'compatta digitale', 'y2k flash photo', 'digicam anni 2000', 'foto da festa con flash']),
 ('img-flux3-klein',
  '📼',
  'Foto anni 80',
  '35s',
  'stampa lucida, colori caldi',
  '',
  '1980s colour snapshot printed on glossy 4x6 photo paper from consumer 35mm colour negative film shot on a point-and-shoot camera: warm saturated reds and yellows, faded with age toward orange and '
  'magenta, soft focus and moderate grain, built-in flash with flat frontal light or bright hazy daylight, pastel and neon accents typical of the decade, rounded print corners, a faint overall '
  'colour cast, slightly off-centre family-album framing and the nostalgic feel of a print kept in a shoebox.',
  "Stampa a colori anni 80 da compatta a pellicola: rossi caldi, flash piatto, colori un po' virati dal tempo; su FLUX.3 klein, solo prompt",
  ['foto anni ottanta', '1980s snapshot', 'stampa anni 80', 'fotografia anni 80']),
 ('img-flux3-klein',
  '🪞',
  'Dagherrotipo',
  '35s',
  "lastra d'argento, 1840",
  '',
  'Daguerreotype from the 1840s, a unique image on a silver-plated copper plate: mirror-like polished surface where the picture shifts between positive and negative, extremely fine detail with no '
  'grain, cool silvery grey and pale blue-white tones, a bloom of tarnish in iridescent blue, gold and violet around the edges, the stillness of a long exposure, rigid formal poses, shallow focus, '
  'presented inside a velvet-lined hinged case behind an ornate gilt brass mat with an oval window.',
  'La prima fotografia: immagine argentea a specchio su lastra, con alone iridescente e astuccio di velluto; su FLUX.3 klein, solo prompt',
  ['daguerreotype', 'dagherrotipia', 'stile dagherrotipo', "fotografia su lastra d'argento"]),
 ('img-flux3-klein',
  '🧪',
  'Ferrotipo al collodio',
  '35s',
  'collodio, lastra scura',
  '',
  'Wet-plate collodion tintype from the 1860s, a direct positive on a black-lacquered iron plate: creamy silver highlights against deep chocolate-brown and black shadows, very shallow depth of field '
  'from a large brass Petzval lens with swirling bokeh, a blue-sensitive emulsion that renders skies white and reds dark, pour marks, comet streaks and flowing edges of the collodion, dust specks '
  'and scratches, an uneven dark border and the solemn stillness of a long exposure.',
  'Fotografia al collodio umido su lastra di ferro: toni caldi su fondo nero, colature e bordi irregolari; su FLUX.3 klein, solo prompt',
  ['tintype', 'wet plate collodion', 'collodio umido', 'ferrotipia', 'ambrotipo']),
 ('img-flux3-klein',
  '🌸',
  'Autocromia',
  '35s',
  'primo colore, puntinato',
  '',
  'Autochrome colour photograph on a glass plate from around 1910: the image formed by a fine mosaic of dyed potato-starch grains, giving a soft pointillist shimmer, dreamy subdued colours of muted '
  'rose, sage green, dusty violet and warm ochre, low contrast and gentle diffusion like an Impressionist painting, a slightly dark overall density, soft focus and still poses from long exposures, '
  'faint mottling and cracks in the varnish, the quiet luminous charm of the first colour photographs of the Belle Époque.',
  'Fotografia a colori su lastra di vetro dei primi del Novecento: colori tenui e vibrazione puntinata; su FLUX.3 klein, solo prompt',
  ['autochrome', 'autocromo', 'autochrome lumière', 'fotografia autocroma']),
 ('img-flux3-klein',
  '🔵',
  'Cianotipia',
  '35s',
  'blu di Prussia, sole',
  '',
  'Cyanotype print on thick watercolour paper: monochrome Prussian blue and white, the subject rendered as pale silhouettes and soft photographic tones, brush-stroke edges of the light-sensitive '
  'coating visible around the image, slight uneven exposure, fine paper fibres, a botanical-archive, nineteenth-century feel. Tones range from pale cyan highlights to deep indigo shadows, with soft '
  'sun-printed contrast, occasional streaks and specks, and the quiet handmade character of an alternative process exposed in daylight.',
  "Stampa fotografica blu e bianca su carta, con i bordi pennellati dell'emulsione sensibile alla luce; su FLUX.3 klein, solo prompt",
  ['cyanotype', 'cianotipo', 'stampa blu', 'blueprint fotografico']),
 ('img-flux3-klein',
  '🌫️',
  'Infrarosso',
  '35s',
  'falsi colori, foglie bianche',
  '',
  'Infrared photograph shot on a digital camera converted to 720nm with a false-colour channel swap: green foliage and grass turned glowing white or soft candy pink, deep blue-black skies with '
  'brilliant white clouds, golden and cream tones elsewhere, a luminous dreamlike glow and halation around bright areas, smooth pale skin, strong contrast, crisp wide-angle landscape rendering, a '
  'slight hotspot in the centre of the frame and an otherworldly, surreal mood under bright sunlight.',
  "Fotografia all'infrarosso: vegetazione bianca o rosa, cielo scurissimo, atmosfera irreale e luminosa; su FLUX.3 klein, solo prompt",
  ['infrared photography', 'fotografia infrarossa', "foto all'infrarosso", 'falsi colori infrarosso']),
 ('img-flux3-klein',
  '🌊',
  'Lunga esposizione',
  '35s',
  'scie di luce, acqua setosa',
  '',
  'Long exposure photograph taken on a tripod with a neutral density filter and the shutter open for many seconds: moving water smoothed into silky mist, clouds stretched into soft streaks, red and '
  'white light trails from passing traffic, moving figures dissolved into ghostly blur while static elements stay razor sharp, a deep blue-hour sky, starburst highlights from a small aperture, a '
  'clean low-noise digital image, calm minimalist composition and a sense of time flowing through a single still frame.',
  'Scatto a tempo lungo su cavalletto: acqua come nebbia, nuvole stirate, scie luminose delle auto; su FLUX.3 klein, solo prompt',
  ['long exposure', 'tempo lungo', 'scie luminose', 'light trails', 'foto a lunga esposizione']),
 ('img-flux3-klein',
  '🔬',
  'Macrofotografia',
  '35s',
  'dettaglio minuscolo, sfocato',
  '',
  'Extreme macro photograph taken with a 100mm macro lens at life-size magnification or more: a razor-thin plane of focus, everything else melting into creamy smooth bokeh, tiny textures revealed in '
  'microscopic detail such as fibres, scales, droplets and pores, a focus-stacked crisp centre, soft diffused ring-flash or natural morning light, dew drops acting as small lenses, vivid natural '
  'colours with rich greens and warm highlights, a dark or pastel out-of-focus background and a hidden world made monumental.',
  'Primissimo piano con obiettivo macro: dettagli microscopici, gocce di rugiada e sfondo morbidissimo; su FLUX.3 klein, solo prompt',
  ['macro photography', 'foto macro', 'fotografia macro', 'macro']),
 ('img-flux3-klein',
  '🏘️',
  'Diorama in miniatura',
  '35s',
  'plastico, tilt-shift',
  '',
  'Photograph of a handmade miniature diorama, tilt-shift macro lens with very shallow depth of field: tiny painted model figures and props, visible handcrafted materials such as foam, cardboard, '
  'static grass and acrylic paint, warm studio lighting with soft shadows, toy-like scale, saturated colours, the charm of a model railway layout. A slightly overhead viewpoint, blurred foreground '
  'and background framing a sharp central strip, a painted backdrop and tiny glue marks revealing the handmade scale.',
  'Foto di un plastico fatto a mano: figurine dipinte, erba sintetica e sfocato tilt-shift da modellino; su FLUX.3 klein, solo prompt',
  ['miniature diorama', 'plastico', 'effetto tilt-shift', 'modellino in scala', 'diorama']),
 ('img-flux3-klein',
  '👗',
  'Foto di moda',
  '35s',
  'editoriale, luce da studio',
  '',
  'High-end fashion editorial photograph for a glossy magazine, shot on a medium-format digital camera with an 85mm lens: polished studio or location lighting with a large softbox key and crisp rim '
  'light, natural skin texture with refined retouching, bold styling, confident elongated poses, a clean seamless backdrop or dramatic architecture, a carefully curated colour palette with one '
  'strong accent colour, sharp detail on fabric texture, generous negative space for the layout and a sophisticated, aspirational contemporary look.',
  "Servizio di moda da rivista patinata: luce curata, pose eleganti, un colore d'accento forte; su FLUX.3 klein, solo prompt",
  ['fashion photography', 'editoriale di moda', 'fashion editorial', 'servizio di moda']),
 ('img-flux3-klein',
  '🍝',
  'Foto di cibo',
  '35s',
  'luce laterale, appetitoso',
  '',
  'Professional food photograph for a cookbook, shot with a 100mm lens at a 45-degree angle or straight overhead: soft directional window light from the side with gentle shadows, shallow depth of '
  'field, glistening highlights on sauces and fresh ingredients, crumbs and scattered herbs styled casually, rustic linen napkins, matte ceramic plates on a dark wooden or grey stone surface, warm '
  'natural tones of golden brown, deep green and tomato red, with steam and texture rendered in appetising detail.',
  'Fotografia da libro di cucina: luce morbida di finestra, piatti di ceramica opaca, dettagli invitanti; su FLUX.3 klein, solo prompt',
  ['food photography', 'fotografia di cibo', 'food styling', 'foto da ricettario']),
 ('img-flux3-klein',
  '📦',
  'Foto di prodotto',
  '35s',
  'studio, sfondo pulito',
  '',
  'Commercial product photograph for an advertising catalogue, shot in a studio on a medium-format camera with a sharp macro lens: a perfectly clean seamless gradient background in soft grey or a '
  'single bold colour, large softboxes and strip lights creating smooth controlled reflections and crisp edge highlights, a subtle mirror reflection on a glossy acrylic base, focus-stacked sharpness '
  'from front to back, precise symmetrical centred composition, accurate true-to-life colours, flawless retouched surfaces and a minimalist premium look.',
  'Foto pubblicitaria da catalogo: sfondo uniforme, riflessi controllati, nitidezza perfetta; su FLUX.3 klein, solo prompt',
  ['product photography', 'packshot', 'foto da catalogo', 'still life pubblicitario']),
 ('img-flux3-klein',
  '🦁',
  'Documentario naturalistico',
  '35s',
  'teleobiettivo, animali',
  '',
  'Wildlife documentary still captured with a 600mm super-telephoto lens from a hide: the subject isolated by very shallow depth of field against a softly blurred natural background, warm '
  'golden-hour backlight with glowing rim light on fur, feathers or leaves, crisp detail and true natural colours, earthy greens, ochres and sky blues, mist or dust in the air, an eye-level '
  'perspective, patient observational composition with room in the frame and the high-definition cinematic look of a prestige nature series.',
  'Fotogramma da documentario sulla natura: teleobiettivo, controluce dorato, sfondo naturale sfocato; su FLUX.3 klein, solo prompt',
  ['wildlife photography', 'fotografia naturalistica', 'documentario sulla natura', 'nature documentary']),
 ('img-flux3-klein',
  '📰',
  'Reportage anni 60',
  '35s',
  'fotogiornalismo, diapositiva',
  '',
  '1960s photojournalism for an illustrated weekly magazine, shot on 35mm with a 28mm lens on Ektachrome colour slide film: faded warm tones with cyan-tinted shadows, available light only, visible '
  'grain, candid moments captured close to the action, slightly imperfect focus and motion blur, period details of clothing, cars and signage, bold off-centre composition with strong diagonals, '
  'printed as a full-bleed magazine spread with a faint halftone texture, conveying urgency and the feeling of history being made.',
  "Reportage da settimanale illustrato anni 60, su diapositiva a colori sbiadita, preso nel vivo dell'azione; su FLUX.3 klein, solo prompt",
  ['reportage anni sessanta', 'fotogiornalismo anni 60', '1960s photojournalism', "reportage d'epoca"]),
 ('img-flux3-klein',
  '🌃',
  'Neon notturno',
  '35s',
  'luci al neon, asfalto bagnato',
  '',
  'Night photograph lit by neon signs and city lights, shot on a fast 35mm f/1.4 lens wide open: saturated magenta, electric cyan and red glow, wet asphalt reflecting coloured light in long streaks, '
  'large round bokeh balls, haze and light rain catching the beams, deep shadows with teal blacks, surfaces painted by coloured light from the side, high-ISO digital grain, shallow depth of field '
  'and a moody, lonely, cinematic urban night atmosphere.',
  "Foto notturna illuminata da insegne al neon: magenta e ciano, riflessi sull'asfalto bagnato, bokeh; su FLUX.3 klein, solo prompt",
  ['neon night photography', 'foto notturna al neon', 'luci al neon di notte', 'neon noir']),
 ('img-flux3-klein',
  '👥',
  'Doppia esposizione',
  '35s',
  'sovrapposizione, silhouette',
  '',
  'Double exposure photograph made by blending two images in camera on film: a silhouette or bold shape filled with a second image that shows through it, a bright white or pale background where the '
  'layers merge cleanly, overlapping transparent tones, soft grain, a limited palette of monochrome grey, faded teal or warm sepia, high-key highlights dissolving into the second picture, dreamy '
  'poetic symbolism, a clean graphic composition with plenty of negative space and the layered effect of an analogue multiple exposure.',
  'Due immagini fuse in una: una sagoma riempita da un paesaggio, su fondo chiaro e pulito; su FLUX.3 klein, solo prompt',
  ['double exposure', 'esposizione multipla', 'sovrapposizione fotografica', 'multiple exposure']),
 ('img-flux3-klein',
  '🕯️',
  'Luce bassa drammatica',
  '35s',
  'low key, ombra profonda',
  '',
  'Low-key studio photograph lit by a single hard light from the side against a black background: most of the frame falls into deep shadow, sculptural highlights reveal only edges and textures, '
  'strong light falloff, a classic small triangle of light on the shadow side, rich dark tones of charcoal, mahogany and muted gold, a subtle rim light separating forms from the darkness, shot on a '
  'medium-format camera with crisp detail and fine grain, deep saturated colour in the lit areas and an intense, mysterious, theatrical mood.',
  'Foto in low key: una sola luce dura di lato su fondo nero, quasi tutto in ombra, colori profondi; su FLUX.3 klein, solo prompt',
  ['low key', 'low-key lighting', 'luce low key', 'foto in chiave bassa']),
 ('img-flux3-klein',
  '☁️',
  'Luce alta e chiara',
  '35s',
  'high key, luminoso',
  '',
  'High-key photograph flooded with soft bright light: white or very pale backgrounds, large diffused light sources and fill from every side so that shadows almost disappear, an airy overexposed '
  'look with highlights gently clipping to white, a pastel palette of cream, blush pink, powder blue and pale mint, low contrast, clean smooth surfaces, generous empty white space, delicate details, '
  'shot on a full-frame digital camera with a 50mm lens, with a fresh, serene, optimistic and minimalist mood.',
  'Foto in high key: luce morbida ovunque, fondo bianco, ombre quasi assenti e colori pastello; su FLUX.3 klein, solo prompt',
  ['high key', 'high-key lighting', 'luce high key', 'foto in chiave alta']),
 ('img-flux3-klein',
  '🚁',
  'Foto aerea',
  '35s',
  "dall'alto, geometrie",
  '',
  'Aerial photograph taken from a drone or helicopter looking straight down or at a steep oblique angle: the landscape flattened into abstract patterns, geometric shapes, lines and textures seen '
  'from high above, long shadows from a low morning sun, crisp detail across the frame, vivid colours of turquoise water, ochre earth, green fields and grey rooftops, tiny elements emphasising '
  'vastness, slight atmospheric haze toward the horizon in oblique views, a high-resolution wide-angle lens and a striking graphic top-down composition.',
  "Vista dall'alto da drone o elicottero: il paesaggio diventa trama di forme, linee e ombre lunghe; su FLUX.3 klein, solo prompt",
  ['aerial photography', 'foto da drone', "vista dall'alto", 'fotografia aerea', 'drone shot']),
 ('img-flux3-klein',
  '🐠',
  'Foto subacquea',
  '35s',
  "sott'acqua, raggi di luce",
  '',
  'Underwater photograph taken with a wide-angle lens in a dome port housing: clear blue-green water with suspended particles catching the light, shafts of sunlight and dancing caustic patterns from '
  'the surface, colours fading with depth from warm reds near the camera to deep cobalt and teal in the distance, strobe light reviving vivid hues in the foreground, rising bubbles, soft haze and '
  'limited visibility toward the background, the weightless calm of the sea, sometimes a split-level frame with the waterline crossing it.',
  "Fotografia sott'acqua: acqua blu-verde, raggi di sole dalla superficie, colori vivi solo in primo piano; su FLUX.3 klein, solo prompt",
  ['underwater photography', 'fotografia subacquea', "foto sott'acqua", 'underwater shot']),
 ('img-flux3-klein',
  '🎞️',
  'Lomografia',
  '35s',
  'vignettatura, colori acidi',
  '',
  'Lo-fi toy camera snapshot from a cheap plastic camera with a soft plastic lens on cross-processed 35mm slide film: heavy dark vignetting in the corners, saturated colours with strong shifts '
  'toward acid yellow-green, cyan and magenta, high contrast, a sharp centre and blurred edges, orange and red light leaks streaking across the frame, crooked spontaneous shoot-from-the-hip framing, '
  'occasional overlapping frames, visible film grain and the playful experimental imperfection of 1990s analogue culture.',
  'Scatto da macchina giocattolo in plastica: angoli scuri, colori acidi da sviluppo incrociato, luce che filtra; su FLUX.3 klein, solo prompt',
  ['lomography', 'lomo', 'toy camera', 'macchina giocattolo', 'sviluppo incrociato']),
 ('img-flux3-klein',
  '🏛️',
  'Foto di architettura',
  '35s',
  'linee dritte, geometria',
  '',
  'Professional architectural photograph shot with a tilt-shift lens on a full-frame camera: perfectly vertical lines and corrected perspective, crisp geometry and symmetry, clean surfaces of '
  'concrete, glass, stone and steel, even blue-hour light or clear daylight with crisp shadows that model the volumes, a deep cobalt or pale sky, high dynamic range with detail in both highlights '
  'and shadows, extensive depth of field, minimal clutter and wide calm compositions that emphasise scale, rhythm and materials.',
  "Fotografia d'architettura professionale: verticali corrette, geometrie nette, luce che modella i volumi; su FLUX.3 klein, solo prompt",
  ['architectural photography', "fotografia d'architettura", 'foto di edifici', 'architettura fotografata']),
 ('img-flux3-klein',
  '🤠',
  'Spaghetti western',
  '35s',
  'deserto, primissimi piani',
  '',
  'Italian spaghetti western film still from the 1960s, shot on two-perforation widescreen 35mm film: extreme close-ups alternating with vast desert wide shots, a sun-bleached dusty landscape of '
  'burnt ochre, sienna and pale sky blue, harsh overhead sunlight casting short deep shadows, sweaty weathered textures, heat haze, warm faded colour with a grainy print and light scratches, low '
  'angles and tight widescreen framing, and the slow, operatic tension of a silent standoff.',
  "Fotogramma da western all'italiana anni 60: deserto bruciato, sole a picco, primissimi piani e grandi spazi; su FLUX.3 klein, solo prompt",
  ["western all'italiana", 'spaghetti-western', 'western italiano', 'italian western']),
 ('img-flux3-klein',
  '🎬',
  'Neorealismo',
  '35s',
  'dopoguerra, vita vera',
  '',
  'Italian neorealist film still from the late 1940s, black-and-white 35mm shot on location in real streets with natural light: a soft grey tonal range, modest contrast, visible grain and slight '
  'softness from post-war film stock, documentary framing at eye level, period backdrops of worn plaster walls and cobblestones, ordinary non-professional faces, unglamorous everyday life, overcast '
  'diffused daylight, humble poverty and quiet dignity, a sober, humane and unadorned realism.',
  'Fotogramma da film neorealista del dopoguerra: bianco e nero morbido, luce naturale, strade vere; su FLUX.3 klein, solo prompt',
  ['neorealismo italiano', 'italian neorealism', 'cinema neorealista', 'stile neorealista']),
 ('img-flux3-klein',
  '🔪',
  "Giallo all'italiana",
  '35s',
  'luci colorate, suspense',
  '',
  'Italian giallo thriller film still from the 1970s, shot on 35mm with richly saturated dye-transfer colour: lurid red, emerald green and electric blue gel lighting, deep black shadows, glossy '
  'stylised interiors with mirrors, modernist architecture and baroque decor, extreme close-ups, sudden zooms and voyeuristic framing through doorways or from behind objects, fine grain and a '
  'slightly soft lens, and an atmosphere of suspense, glamour and menace.',
  'Fotogramma da thriller italiano anni 70: luci rosse e blu, interni sontuosi, inquadrature da voyeur; su FLUX.3 klein, solo prompt',
  ['giallo italiano', 'italian giallo', 'thriller italiano anni 70', 'cinema giallo', 'giallo anni 70']),
 ('img-flux3-klein',
  '✏️',
  'Disegno a matita',
  '35s',
  'grafite, sfumato a matita',
  '',
  'Graphite pencil drawing on smooth white cartridge paper, made with a range of pencils from hard 2H to soft 6B: fine parallel hatching and cross-hatching that follow the forms, soft blended '
  'shading rubbed with a paper stump, crisp dark accents in the deepest shadows, lifted highlights picked out with a kneaded eraser, faint construction lines and loose unfinished edges fading into '
  'the blank page, silvery grey tones with a slight metallic sheen, light paper grain visible through the strokes, careful academic observation.',
  'Disegno in grafite su carta bianca: tratteggio, sfumature morbide e segni di costruzione; su FLUX.3 klein, solo prompt',
  ['pencil drawing', 'disegno in grafite', 'graphite sketch', 'a matita']),
 ('img-flux3-klein',
  '🖍️',
  'Sanguigna',
  '35s',
  'gesso rosso, carta avorio',
  '',
  "Renaissance red chalk drawing on warm ivory laid paper, a master's study sheet from the early sixteenth century: sanguine chalk in rusty terracotta and brick-red tones, delicate diagonal "
  'hatching, soft stumped modelling of volumes, touches of white chalk heightening on the lights, occasional accents of black chalk in the darkest points, visible chain lines and foxing spots in the '
  'aged paper, pentimenti and searching contour lines, several studies sometimes arranged on one sheet, refined anatomical observation and a warm glowing monochrome.',
  'Disegno rinascimentale a gesso rosso su carta avorio, con lumeggiature bianche; su FLUX.3 klein, solo prompt',
  ['red chalk drawing', 'disegno a sanguigna', 'sanguine drawing', 'gesso rosso']),
 ('img-flux3-klein',
  '🔪',
  'Pittura a spatola',
  '35s',
  'impasto, colore a spatola',
  '',
  'Contemporary oil painting made entirely with a palette knife: thick sculptural impasto laid down in flat angular slabs and sharp ridges of paint, colours partly mixed on the canvas with streaks '
  'of one hue dragged into another, glossy buttery texture catching the light, bold saturated palette of cadmium orange, cobalt blue, crimson and titanium white, small gaps showing the primed '
  'canvas, crisp edges where the blade lifted, simplified shapes built from facets of colour, energetic expressive surface that stands out in relief.',
  'Olio steso col coltello da pittore: blocchi di colore spesso, creste e superfici a rilievo; su FLUX.3 klein, solo prompt',
  ['palette knife painting', 'dipinto a spatola', 'pittura a coltello', 'impasto a spatola']),
 ('img-flux3-klein',
  '🖍️',
  'Pastelli a cera',
  '35s',
  'cera, segno infantile',
  '',
  "Wax crayon drawing on white sketchbook paper, done with chunky children's crayons: waxy uneven strokes laid in quick back-and-forth scribbles, bright primary colours of red, yellow, blue and "
  'grass green, white paper speckles showing through where the crayon skipped over the grain, heavy outlines pressed hard, slightly naive shapes and playful proportions, layered colours with a waxy '
  'sheen, a few scratched sgraffito marks, flat even daylight like a drawing pinned to a fridge, cheerful and spontaneous.',
  'Disegno a pastelli a cera su carta da album, con segni ruvidi e colori vivaci come quelli dei bambini; su FLUX.3 klein, solo prompt',
  ['wax crayon drawing', 'crayon drawing', 'disegno a cera', 'pastelli a cera colorati']),
 ('img-flux3-klein',
  '🖊️',
  'Penna a sfera',
  '35s',
  'biro blu, tratteggio',
  '',
  'Ballpoint pen drawing in blue ink on lined notebook paper: dense layers of fine hatching and cross-hatching built up slowly to deep shadows, scribbled circular strokes for texture, a slight sheen '
  'and tiny blobs where the ink pooled, impossible-to-erase confident lines with a few corrected double contours, pale blue ruled lines and a red margin visible under the drawing, monochrome cobalt '
  'blue from pale grey-blue to near black-violet, crisp detail, casual yet obsessive sketchbook quality.',
  "Disegno a biro blu su carta: tratteggi fitti, linee sovrapposte e piccole macchie d'inchiostro; su FLUX.3 klein, solo prompt",
  ['ballpoint pen drawing', 'disegno a biro', 'biro blu', 'ballpoint sketch']),
 ('img-flux3-klein',
  '🧑\u200d🏫',
  'Gessetti su lavagna',
  '35s',
  'gesso, lavagna verde',
  '',
  'Chalk drawing on a dark green-black school blackboard: soft powdery strokes of white chalk with accents of pastel yellow, pink, sky blue and mint green, grainy broken lines where the chalk '
  'dragged over the slate, smudged areas blended with a finger, ghostly half-erased traces of earlier lessons and wide eraser swipes in the background, fine chalk dust on the surface, slightly '
  'hand-lettered feel, flat even classroom light, a worn wooden frame at the edges, friendly educational sketch.',
  'Disegno a gessetti colorati su lavagna di ardesia, con polvere, sbavature e segni cancellati; su FLUX.3 klein, solo prompt',
  ['chalkboard drawing', 'chalk on blackboard', 'disegno su lavagna', 'lavagna di scuola']),
 ('img-flux3-klein',
  '📓',
  'Taccuino di viaggio',
  '35s',
  'schizzo e acquerello',
  '',
  'Travel sketchbook page drawn on location with a fine black fineliner and loose watercolour washes: quick wobbly ink lines with lively imperfect perspective, transparent splashes of colour that '
  'spill past the outlines, warm ochre, terracotta, cerulean blue and sap green, white paper left as highlights, a few handwritten notes and dates in the margins, the faint gutter of the bound book '
  'in the middle, slightly cockled thick cream paper, bright outdoor daylight, spontaneous unfinished on-the-spot charm.',
  "Pagina di taccuino con schizzi a penna e velature d'acquerello, appunti e colori veloci sul posto; su FLUX.3 klein, solo prompt",
  ['urban sketching', 'travel sketchbook', 'carnet de voyage', 'diario di viaggio disegnato']),
 ('img-flux3-klein',
  '🌸',
  'Pastelli morbidi',
  '35s',
  'pastello secco, sfumato',
  '',
  'Soft pastel painting on toned sanded paper in warm grey-blue: velvety powdery colour laid in broad side strokes and blended with fingers into soft glowing gradients, crisp linear accents on top, '
  'the tooth of the paper catching pigment and leaving tiny specks of the ground colour, luminous palette of rose pink, peach, lilac, turquoise and pale gold, chalky matte surface with loose pigment '
  'dust, soft diffuse light, late nineteenth-century intimate feel, gentle atmospheric edges and vibrating colour.',
  'Pastelli secchi su carta colorata vellutata: colori polverosi, sfumati col dito e tratti morbidi; su FLUX.3 klein, solo prompt',
  ['soft pastel drawing', 'pastelli secchi', 'dry pastel', 'pastelli gessosi']),
 ('img-flux3-klein',
  '🖍️',
  'Matite colorate',
  '35s',
  'matite colorate, strati',
  '',
  'Coloured pencil drawing on smooth bright white bristol paper: many thin layers of pigment built up gradually with fine directional strokes, visible hatching texture and tiny white flecks of paper '
  'tooth in the lighter areas, burnished glossy passages where the colours were pressed together, rich but slightly soft hues of vermilion, ultramarine, olive green and burnt sienna, precise '
  'outlines and delicate detail, clean soft daylight, careful patient illustration quality with a gentle waxy sheen.',
  'Disegno a matite colorate: strati sottili di colore, tratteggio visibile e dettagli precisi; su FLUX.3 klein, solo prompt',
  ['colored pencil drawing', 'coloured pencils', 'pastelli colorati', 'disegno a matite colorate']),
 ('img-flux3-klein',
  '🎨',
  'Acrilico',
  '35s',
  'acrilico, colori piatti vivaci',
  '',
  'Contemporary acrylic painting on stretched cotton canvas: fast-drying opaque colour applied with flat synthetic brushes, clean crisp edges and clearly separated shapes, smooth satin finish with '
  'slight ridges of paint, layered opaque passages painted over one another, vivid saturated palette of phthalo blue, magenta, lemon yellow and bright turquoise, bold contrasts and graphic '
  'simplification, a few dry-brush scumbles and visible canvas weave in thin areas, bright even studio light, fresh modern look.',
  'Dipinto acrilico su tela: colori pieni e brillanti, pennellate nette e superficie opaca satinata; su FLUX.3 klein, solo prompt',
  ['acrylic painting', 'dipinto acrilico', 'colori acrilici', 'acrylic on canvas']),
 ('img-flux3-klein',
  '🕯️',
  'Encausto',
  '35s',
  'cera calda, strati traslucidi',
  '',
  'Encaustic painting made with hot pigmented beeswax on a wooden panel: translucent layers fused with heat, luminous depth where colours glow through one another, soft melted edges and drips, '
  'scraped and incised lines revealing earlier layers, a waxy satin sheen with subtle surface ridges, rich colours of amber, honey gold, deep teal and madder red, small embedded textures and slight '
  'bubbles in the wax, warm side light skimming the relief, dreamy semi-abstract atmosphere.',
  'Pittura a cera fusa su tavola: strati traslucidi, superficie lucida e colori profondi e luminosi; su FLUX.3 klein, solo prompt',
  ['encaustic painting', 'pittura a cera', 'encaustic wax', 'pittura a encausto']),
 ('img-flux3-klein',
  '🩶',
  'Grisaille',
  '35s',
  'monocromo grigio, finto rilievo',
  '',
  'Grisaille oil painting rendered entirely in shades of grey, from warm pearl white to charcoal black: smooth academic modelling in careful chiaroscuro that imitates carved stone relief, figures '
  'and forms appearing like marble sculpture in a shallow niche, soft directional light from the upper left, crisp highlights on edges and deep cast shadows, fine glazed brushwork with no visible '
  "colour, a faintly warm tinted ground, trompe-l'oeil illusion of volume, calm solemn classical elegance.",
  'Dipinto monocromo in toni di grigio che imita la scultura, con modellato chiaroscurale preciso; su FLUX.3 klein, solo prompt',
  ['grisaille painting', 'dipinto in grisaille', 'monocromo grigio', 'finto rilievo']),
 ('img-flux3-klein',
  '〰️',
  'Disegno a linea continua',
  '35s',
  'una sola linea',
  '',
  'Minimalist continuous line drawing made with a single unbroken black ink line on clean white paper: the pen never lifts, so the line loops, overlaps and doubles back to connect every shape, '
  'uniform thin stroke weight, elegant fluid curves and simplified contours, lots of empty white space, a few abstract shapes of flat muted colour such as terracotta, sage or blush pink placed '
  'loosely behind the line, modern gallery wall print aesthetic, calm and graceful.',
  "Disegno minimale fatto con un'unica linea che non si stacca mai dal foglio; su FLUX.3 klein, solo prompt",
  ['continuous line drawing', 'one line drawing', 'disegno a linea unica', 'single line art']),
 ('img-flux3-klein',
  '🪟',
  'Pittura su vetro',
  '35s',
  'vetro dipinto, contorni neri',
  '',
  'Folk reverse painting on glass from Central Europe in the nineteenth century: bold black outlines painted first and colour filled in behind them, flat glossy enamel-like areas of ruby red, cobalt '
  'blue, emerald green and yellow, naive symmetrical composition with stylised flowers and ornaments, metallic foil or mirror backing shining through in places, the reflective sheen of the glass '
  'surface with faint light glare, simple decorative border, a painted wooden frame, devotional rustic charm.',
  'Pittura popolare dipinta al rovescio su vetro: contorni neri, colori smaltati brillanti e fondi lucidi; su FLUX.3 klein, solo prompt',
  ['reverse glass painting', 'pittura sotto vetro', 'Hinterglasmalerei', 'dipinto su vetro']),
 ('img-flux3-klein',
  '🦊',
  'Linoleografia',
  '35s',
  'intaglio, nero pieno',
  '',
  'Linocut relief print in black ink on cream rice paper: bold carved shapes, chunky gouge marks and parallel cutting lines that follow the forms, strong contrast with large areas of solid black, '
  'simplified shapes, a second flat colour printed slightly off-register, uneven ink coverage with paper texture showing through, hand-printed look. Faint roller marks, crisp white cut lines and the '
  'graphic folk-print character of an image pulled by hand.',
  'Stampa da linoleum intagliato: segni di sgorbia, grandi neri pieni e un secondo colore fuori registro; su FLUX.3 klein, solo prompt',
  ['linocut', 'linoleum', 'stampa su linoleum', 'linocut print']),
 ('img-flux3-klein',
  '🪵',
  'Xilografia',
  '35s',
  'legno, tratteggio',
  '',
  'Woodcut print in the manner of a fifteenth- or sixteenth-century European block book: black ink printed from a carved plank of pear wood on laid paper, bold angular outlines, parallel hatching '
  'and cross-hatching cut along the grain for shading, visible wood grain texture in the solid blacks, splintery irregular edges, sparse hand-applied watercolour washes in faded red, yellow and '
  'green, stylised schematic perspective, uneven pressure marks and the vigorous direct character of early printed illustration.',
  'Silografia europea antica: legno inciso, contorni angolosi, tratteggi e qualche acquerello sbiadito; su FLUX.3 klein, solo prompt',
  ['woodcut', 'silografia', 'stampa su legno', 'xilografia antica']),
 ('img-flux3-klein',
  '🪙',
  'Incisione a bulino',
  '35s',
  'rame, linee incise',
  '',
  'Copperplate engraving cut with a burin, printed in black ink on cream laid paper: precise swelling and tapering lines, dense systems of parallel hatching, cross-hatching and dot-and-lozenge '
  'patterns that model volume like on a banknote, crisp sharp line edges, rich gradations made only by line density, a faint plate tone and the bevelled plate mark around the image, Renaissance and '
  'Baroque precision and meticulous, refined detail across the whole surface.',
  'Incisione su rame a bulino: linee nitide che si gonfiano e assottigliano, tratteggi fittissimi; su FLUX.3 klein, solo prompt',
  ['engraving', 'copperplate engraving', 'bulino', 'incisione su rame']),
 ('img-flux3-klein',
  '🎨',
  'Serigrafia',
  '35s',
  'colori piatti, fuori registro',
  '',
  'Hand-pulled silkscreen print from the 1960s and 70s: flat opaque layers of ink pushed through a fine mesh, three to five bold colours such as hot pink, cyan, lemon yellow and black, slight '
  'misregistration between layers, a high-contrast photographic halftone pushed into solid shapes, visible mesh texture and uneven ink density, slight edge bleed, repeated or grid-like variations in '
  'different colourways, printed on heavy smooth paper with a bright, graphic, commercial look.',
  'Stampa serigrafica a pochi colori piatti e accesi, con mezzetinte forzate e strati fuori registro; su FLUX.3 klein, solo prompt',
  ['screen print', 'silkscreen', 'stampa serigrafica', 'serigrafico']),
 ('img-flux3-klein',
  '🗺️',
  'Litografia ottocentesca',
  '35s',
  'matita grassa, pietra',
  '',
  'Nineteenth-century lithograph drawn with greasy crayon on limestone and printed on soft wove paper: velvety grainy tones that look like a chalk drawing, soft transitions from black to pale grey, '
  'a warm tint stone adding a buff or ochre background with white highlights scraped out, delicate hand-colouring in watercolour in some areas, a decorative caption in fine lettering, slight foxing '
  'and yellowed margins, and the romantic documentary character of a plate from an illustrated travel album.',
  "Litografia dell'Ottocento: toni vellutati da matita grassa su pietra, fondo color camoscio, acquerellata; su FLUX.3 klein, solo prompt",
  ['lithograph', 'litografia', 'litografia antica', 'stampa litografica']),
 ('img-flux3-klein',
  '🖐️',
  'Monotipo',
  '35s',
  'stampa unica, sbavature',
  '',
  'Monotype, a unique painterly print pulled from an inked glass or metal plate: soft blotted textures, ghostly wiped-away areas, brush and rag marks, finger smudges, oily ink pools with reticulated '
  'edges, white lines scratched subtractively into dark ink, transparent overlapping layers of rich colour such as ultramarine, burnt sienna and black, irregular plate edges, a pressed embossed '
  'paper surface and a spontaneous expressive mood halfway between painting and printmaking.',
  'Stampa unica da lastra dipinta: impronte di pennello e straccio, velature trasparenti, aria spontanea; su FLUX.3 klein, solo prompt',
  ['monotype', 'monotipia', 'monoprint', 'stampa monotipo']),
 ('img-flux3-klein',
  '🌑',
  'Mezzatinta',
  '35s',
  'neri vellutati, sfumato',
  '',
  'Mezzotint print from the eighteenth century, made on a copper plate roughened with a rocker and then burnished toward the light: velvety deep black grounds, forms emerging softly from darkness, '
  'smooth continuous tonal gradations without lines, luminous soft highlights, a faint stippled texture in the half-tones, warm brownish-black ink on ivory paper, a candle-lit or moonlit atmosphere, '
  'a plate mark around the image, rich dramatic chiaroscuro and a quiet, refined, nocturnal mood.',
  'Incisione a mezzatinta del Settecento: neri vellutati da cui emergono forme morbide, senza linee; su FLUX.3 klein, solo prompt',
  ['mezzotint', 'maniera nera', 'incisione a mezzatinta', 'mezzotinto']),
 ('img-flux3-klein',
  '🎩',
  'Incisione vittoriana',
  '35s',
  'legno di testa, giornale',
  '',
  'Victorian wood engraving from an 1880s illustrated newspaper or encyclopedia, cut on the end grain of boxwood and printed in black ink on off-white paper: very fine closely spaced parallel lines, '
  'white-line technique, tonal shading through line width, crisp highly detailed rendering, engraved ruled skies, a caption in serif type beneath the image, slight show-through from the reverse '
  'page, sharp contrast without colour and the informative, earnest tone of Victorian print media.',
  'Incisione su legno di testa da giornale illustrato vittoriano: tratti finissimi e didascalia sotto; su FLUX.3 klein, solo prompt',
  ['victorian engraving', 'wood engraving', 'incisione ottocentesca da giornale', 'xilografia di testa']),
 ('img-flux3-klein',
  '🦬',
  'Pittura rupestre',
  '35s',
  'ocra su roccia, preistoria',
  '',
  'Prehistoric cave painting from the Upper Palaeolithic on a rough limestone wall: pigments of red and yellow ochre, charcoal black and white kaolin applied with fingers, pads of fur and blown '
  'spray, silhouetted shapes with simple confident outlines, bulging rock surface used to suggest volume, hand stencils and dots scattered nearby, overlapping figures without ground line or '
  'perspective, cracks, mineral crusts and calcite deposits, warm flickering light like a torch in the darkness, ancient and mysterious.',
  'Pittura preistorica su parete di caverna: ocra, carbone e sagome di animali sulla roccia; su FLUX.3 klein, solo prompt',
  ['cave painting', 'arte rupestre', 'pittura preistorica', 'prehistoric cave art']),
 ('img-flux3-klein',
  '🏺',
  'Vaso greco a figure nere',
  '35s',
  'figure nere, terracotta',
  '',
  'Archaic Greek black-figure vase painting from the sixth century BC: glossy black slip silhouettes on bright orange terracotta clay, fine details incised through the black with a sharp tool to '
  'reveal the clay beneath, touches of added purple-red and white, stiff stylised figures in profile with almond eyes, a frieze band framed by meander, tongue and palmette borders, the curved '
  'surface of an amphora with soft studio highlights, small chips and wear, museum display look.',
  'Pittura su vaso greco arcaico: sagome nere lucide su argilla arancione, dettagli incisi; su FLUX.3 klein, solo prompt',
  ['black-figure pottery', 'ceramica a figure nere', 'black-figure vase', 'anfora a figure nere']),
 ('img-flux3-klein',
  '🏛️',
  'Vaso greco a figure rosse',
  '35s',
  'figure rosse, fondo nero',
  '',
  'Classical Greek red-figure vase painting from the fifth century BC: figures left in the warm orange colour of the clay against a lustrous black glaze background, fine black relief lines and '
  'diluted golden-brown washes for anatomy and flowing drapery, graceful naturalistic poses in profile and three-quarter view, a band of meander and palmette ornament above and below, the curved '
  'surface of a krater catching soft museum light, slight wear and tiny chips on the glaze.',
  'Pittura su vaso greco classico: figure color argilla su fondo nero lucido, linee fini e panneggi; su FLUX.3 klein, solo prompt',
  ['red-figure pottery', 'ceramica a figure rosse', 'red-figure vase', 'cratere a figure rosse']),
 ('img-flux3-klein',
  '🧩',
  'Mosaico romano',
  '35s',
  'tessere di pietra',
  '',
  'Ancient Roman floor mosaic made of small square stone and glass tesserae with visible grout lines between them: earthy palette of terracotta, ochre, cream, black and muted green, figures outlined '
  'with darker tesserae, simple shading in bands of tone, a guilloche or meander border, worn surface with a few missing tiles, soft daylight raking across the slightly uneven floor and gently '
  'catching the polished stones.',
  'Mosaico pavimentale romano: tessere di pietra e vetro, colori della terra e cornici geometriche; su FLUX.3 klein, solo prompt',
  ['Roman mosaic', 'mosaico pavimentale', 'mosaico antico romano', 'opus tessellatum']),
 ('img-flux3-klein',
  '✨',
  'Mosaico bizantino',
  '35s',
  "tessere d'oro, ieratico",
  '',
  'Byzantine wall mosaic from a sixth-century church apse: small irregular tesserae of coloured glass and gold leaf set at slightly different angles so they glitter in the light, a shimmering gold '
  'background, deep lapis blue, emerald green, purple and pearl white, solemn frontal figures with large dark eyes and stylised drapery outlined in dark lines, no depth or shadows, rows of jewels '
  'and ornamental borders, curved vault surface, flickering candlelit glow.',
  'Mosaico bizantino da abside: tessere di vetro e oro scintillanti, figure frontali e solenni; su FLUX.3 klein, solo prompt',
  ['Byzantine mosaic', 'mosaico di Ravenna', 'mosaico ravennate', "mosaico d'oro"]),
 ('img-flux3-klein',
  '🐬',
  'Affresco etrusco',
  '35s',
  'tomba dipinta, figure vivaci',
  '',
  'Etruscan tomb wall painting from the fifth century BC on pale lime plaster: lively stylised figures in profile with dark outlines, men in reddish-brown skin and women in pale cream, flat areas of '
  'red ochre, yellow ochre, blue-green and black, slender trees with small leaves and birds, dolphins or garlands filling empty spaces, a decorative band of coloured stripes at the top, flaking '
  'pigment and damp stains, dim warm light in an underground chamber, joyful archaic energy.',
  'Pittura parietale da tomba etrusca: figure vivaci di profilo, colori terrosi su intonaco chiaro; su FLUX.3 klein, solo prompt',
  ['Etruscan fresco', 'pittura etrusca', 'tomba etrusca dipinta', 'Etruscan tomb painting']),
 ('img-flux3-klein',
  '⛪',
  'Affresco romanico',
  '35s',
  'affresco, figure ieratiche',
  '',
  'Romanesque church fresco from the twelfth century painted on a curved plaster wall: rigid hieratic figures with thick dark contour lines, large staring eyes and stylised drapery folds marked by '
  'parallel stripes, flat colour zones of red ochre, yellow ochre, slate blue, green earth and white, hierarchical scale, figures standing on bands of plain colour instead of a landscape, ornamental '
  'borders of zigzags and meanders, faded patches and cracks in the lime plaster, dim stone interior light.',
  'Affresco di chiesa romanica: figure rigide contornate di scuro, colori terrosi e fasce decorative; su FLUX.3 klein, solo prompt',
  ['Romanesque fresco', 'pittura romanica', 'affresco medievale romanico', 'Romanesque mural']),
 ('img-flux3-klein',
  '🦁',
  'Rilievo assiro',
  '35s',
  'bassorilievo in pietra',
  '',
  'Assyrian palace bas-relief carved in pale gypsum alabaster in the ninth to seventh century BC: low flat relief with crisp chiselled edges, figures in strict profile, muscular limbs with stylised '
  'bulging calves, curled beards and hair in neat rows of spirals, dense patterned garments with fringes and rosettes, registers stacked one above the other, bands of cuneiform inscription cut '
  'across the stone, warm beige and grey stone with faint traces of red and black paint, raking museum light.',
  'Bassorilievo assiro in alabastro: figure di profilo, barbe arricciate e cuneiforme inciso; su FLUX.3 klein, solo prompt',
  ['Assyrian relief', 'bassorilievo assiro', 'rilievo mesopotamico', 'Assyrian palace relief']),
 ('img-flux3-klein',
  '🐂',
  'Affresco minoico',
  '35s',
  'palazzo cretese, colori vivi',
  '',
  'Minoan palace fresco from Bronze Age Crete around 1500 BC: fluid lively figures with narrow waists and long curling dark hair, painted in true fresco on lime plaster with flat bright colours of '
  'Egyptian blue, red ochre, saffron yellow, black and white, wavy borders and rosette bands, stylised lilies, rocks and sea motifs in flowing curves, a sense of movement and joy, fragmentary '
  'surface with missing patches restored in plain plaster, sunny Aegean light.',
  'Affresco del palazzo di Cnosso: figure snelle e dinamiche, colori brillanti e onde decorative; su FLUX.3 klein, solo prompt',
  ['Minoan fresco', 'affresco di Cnosso', 'pittura minoica', 'Knossos fresco']),
 ('img-flux3-klein',
  '🪓',
  'Intaglio vichingo',
  '35s',
  'legno intagliato, nodi animali',
  '',
  'Viking Age wood carving from Scandinavia around the eleventh century: deep relief cut into dark weathered oak, sinuous ribbon-like animals and serpents with almond eyes interlaced in tight knots '
  'and loops, elongated bodies ending in tendrils, flowing asymmetric curves in the Urnes manner, gouge marks and chisel facets visible, surfaces polished by age with traces of tar and faded red and '
  'black paint, a few cracks along the grain, flickering firelight casting deep shadows in the grooves.',
  'Intaglio in legno vichingo: animali intrecciati in nastri e nodi, in stile Urnes e Borre; su FLUX.3 klein, solo prompt',
  ['Viking carving', 'Norse wood carving', 'arte vichinga', 'stile Urnes']),
 ('img-flux3-klein',
  '🐉',
  'Bestiario medievale',
  '35s',
  'animali fantastici, codice',
  '',
  'Thirteenth-century illuminated bestiary page on yellowed vellum: naive and charming animal figures painted in flat egg tempera with ink outlines, odd proportions and expressive faces, framed in a '
  'rectangular box on a plain blue, rose or diapered background, accents of raised gold leaf, columns of dense Gothic black-letter text with red rubrics and a decorated initial around the image, ink '
  'lines bleeding slightly, worn edges and faded colours, curious moralising medieval naturalism.',
  'Pagina di bestiario del Duecento: animali veri e fantastici dipinti in modo ingenuo con testo gotico; su FLUX.3 klein, solo prompt',
  ['medieval bestiary', 'bestiario', 'bestiary illumination', 'animali del bestiario']),
 ('img-flux3-klein',
  '👁️',
  'Ritratto del Fayyum',
  '35s',
  'ritratto funebre, encausto',
  '',
  'Romano-Egyptian funerary portrait from the second century AD painted in encaustic wax on a thin wooden panel: frontal or slightly turned bust, large dark almond eyes gazing directly outward, '
  'naturalistic modelling with warm olive and ochre flesh tones, bold confident strokes of melted wax, a plain grey-green or earthy background, touches of gold leaf on wreaths or jewellery, cracked '
  'and worn surface, the panel edges slightly broken, intense lifelike and solemn presence.',
  'Ritratto funebre romano-egizio su tavola: encausto, occhi grandi e realismo intenso; su FLUX.3 klein, solo prompt',
  ['Fayum portrait', 'Fayum mummy portrait', 'ritratto di mummia', 'ritratti del Fayum']),
 ('img-flux3-klein',
  '😇',
  'Affresco giottesco',
  '35s',
  'affresco trecentesco, cielo blu',
  '',
  'Early fourteenth-century Italian fresco in the manner of Giotto, painted on lime plaster in a chapel: solid rounded figures with heavy draped garments, simple monumental gestures and quiet '
  'emotional faces, a deep uniform ultramarine blue sky, box-like architecture and rocky hills in shallow stage-like space, soft modelling in muted rose, sage green, ochre and pale grey, gold '
  'haloes, painted frames of decorative bands, visible giornate seams and slight flaking, calm narrative clarity.',
  'Affresco del primo Trecento: figure solide e semplici, cielo blu intenso e spazio come un palcoscenico; su FLUX.3 klein, solo prompt',
  ['Giotto fresco', 'stile Giotto', 'affresco di Giotto', 'pittura giottesca']),
 ('img-flux3-klein',
  '🌹',
  'Tempera fiorentina',
  '35s',
  'tempera su tavola, Quattrocento',
  '',
  'Fifteenth-century Florentine egg tempera painting on a gessoed poplar panel: crisp graceful contour lines, delicate hatched modelling with tiny parallel brushstrokes, pale luminous flesh tones '
  'over green earth underpaint, clear light colours of rose pink, azure, sage and soft vermilion, fine gold leaf details on haloes and fabrics, early linear perspective with orderly architecture and '
  'a distant landscape, even shadowless light, fine craquelure across the matte surface, serene and refined elegance.',
  'Tempera a uovo su tavola del Quattrocento fiorentino: linee eleganti, colori chiari e dettagli dorati; su FLUX.3 klein, solo prompt',
  ['Florentine tempera', 'Early Renaissance tempera', 'pittura del Quattrocento', 'tempera a uovo']),
 ('img-flux3-klein',
  '🍷',
  'Colore veneziano',
  '35s',
  'velature calde, colore tonale',
  '',
  'Venetian High Renaissance oil painting on coarse twill canvas from the sixteenth century: warm tonal colour built up in rich transparent glazes over a reddish ground, soft blurred edges and forms '
  'modelled by colour rather than line, glowing golden flesh tones, deep crimson, Venetian red, ultramarine and olive green, loose broken brushwork in the backgrounds, golden evening light and hazy '
  'blue distant hills, sumptuous fabrics with lustrous highlights, sensual and luminous atmosphere.',
  'Olio veneziano del Cinquecento: colore tonale caldo, velature ricche e pennellata morbida; su FLUX.3 klein, solo prompt',
  ['Venetian colorito', 'pittura veneta del Cinquecento', 'colorito veneziano', 'stile Tiziano']),
 ('img-flux3-klein',
  '🌀',
  'Manierismo',
  '35s',
  'figure allungate, colori acidi',
  '',
  'Italian Mannerist oil painting from the mid sixteenth century: elongated elegant figures in twisting serpentine poses, small heads and long necks and fingers, crowded unstable compositions with '
  'ambiguous compressed space, cool porcelain-smooth flesh, acid shot colours of pink fading to lemon, lilac, pale turquoise and acid green, enamel-like polished surface, artificial cold light, '
  'strange gestures and intense stares, refined sophisticated and slightly unsettling, like a precious courtly object.',
  'Pittura manierista del Cinquecento: figure allungate e contorte, colori cangianti e spazio irreale; su FLUX.3 klein, solo prompt',
  ['Mannerism', 'pittura manierista', 'stile manierista', 'Mannerist painting']),
 ('img-flux3-klein',
  '🛶',
  'Vedutismo veneziano',
  '35s',
  'veduta, prospettiva luminosa',
  '',
  'Eighteenth-century Venetian veduta oil painting: wide topographical view drawn in precise linear perspective with a low horizon, crisp sunlit architecture with fine detail and tiny lively '
  'figures, clear luminous sky in pale azure with soft white clouds taking up much of the canvas, water rendered with small flickering white touches of light, warm cream, ochre, rose and grey stone '
  'tones, sharp cast shadows of a bright morning, smooth fine brushwork, calm and documentary yet poetic.',
  'Veduta settecentesca: prospettive precise, cieli luminosi, acqua e architetture minuziose; su FLUX.3 klein, solo prompt',
  ['Venetian veduta', 'vedutismo', 'stile Canaletto', 'veduta settecentesca']),
 ('img-flux3-klein',
  '🏞️',
  'Paesaggio arcadico',
  '35s',
  'paesaggio ideale classico',
  '',
  'Seventeenth-century classical ideal landscape oil painting: carefully balanced composition with dark framing trees on the sides like stage wings, a calm river or lake leading the eye into the '
  'distance, classical temples and ruins, small figures in antique dress, layers of receding planes fading from warm brown foreground to green middle ground and hazy pale blue horizon, soft golden '
  'light of late afternoon low in the sky, smooth glazed paint, serene nostalgic harmony.',
  'Paesaggio ideale del Seicento: alberi a quinta, rovine classiche e luce dorata che sfuma lontano; su FLUX.3 klein, solo prompt',
  ['Arcadian landscape', 'paesaggio ideale', 'paesaggio classico', 'stile Claude Lorrain']),
 ('img-flux3-klein',
  '🍋',
  'Natura morta olandese',
  '35s',
  'natura morta, fondo scuro',
  '',
  'Dutch Golden Age still life oil painting from the seventeenth century: objects arranged on a table ledge against a deep dark brown-black background, a single soft window light from the left, '
  'meticulous illusionistic textures of glass, silver, pewter, fruit skins and folded linen, tiny reflected highlights and condensation, rich colours of lemon yellow, wine red, amber and olive green '
  'glowing out of the shadow, smooth glazed surface with fine craquelure, quiet meditation on transience.',
  'Natura morta olandese del Seicento: oggetti su fondo scuro, riflessi realistici e luce radente; su FLUX.3 klein, solo prompt',
  ['Dutch still life', 'natura morta fiamminga', 'pronkstilleven', 'natura morta del Seicento']),
 ('img-flux3-klein',
  '🌫️',
  'Romanticismo nordico',
  '35s',
  'nebbia, sublime, contemplazione',
  '',
  'German Romantic oil painting from the early nineteenth century: vast contemplative landscape with misty mountains, Baltic shores, bare oaks or Gothic ruins, small solitary figures often seen from '
  'behind, strong symmetrical composition and wide empty sky, cool muted palette of slate grey, pale violet, dusky rose and moonlit blue-green, a soft glow of dawn or twilight on the horizon, smooth '
  'almost invisible brushwork, still silent atmosphere of the sublime and spiritual longing.',
  'Pittura romantica tedesca: nebbie, montagne, figure di spalle e un senso di sublime e silenzio; su FLUX.3 klein, solo prompt',
  ['German Romanticism', 'romanticismo tedesco', 'stile Friedrich', 'paesaggio romantico nordico']),
 ('img-flux3-klein',
  '🌅',
  'Luce alla Turner',
  '35s',
  'luce vorticosa, foschia dorata',
  '',
  'English Romantic oil painting from the 1840s in the manner of J. M. W. Turner: forms dissolving into swirling vortices of light, steam, mist and spray, a blazing pale-gold sun at the centre of '
  'the composition, translucent veils of chrome yellow, vermilion, ivory and pale cerulean, loose scumbled and scraped paint, a few sharp dark accents, thin glazes over a white ground that make the '
  'canvas glow from within, sublime atmospheric drama.',
  'Olio romantico inglese: luce abbagliante, vortici di vapore e colore che dissolve le forme; su FLUX.3 klein, solo prompt',
  ['Turner light', 'stile Turner', 'luce turneriana', 'William Turner']),
 ('img-flux3-klein',
  '🏔️',
  "Scuola dell'Hudson River",
  '35s',
  'natura grandiosa, luce dorata',
  '',
  'Nineteenth-century American landscape oil painting in the Hudson River School tradition: grand panoramic wilderness with towering mountains, deep valleys, waterfalls and still lakes, meticulous '
  'detail in rocks, foliage and broken tree trunks in the foreground, dramatic glowing sunset light breaking through clouds, warm amber, gold and rose sky above deep green and russet autumn forests, '
  'hazy atmospheric distance, smooth glazed surface, reverent sense of untouched nature.',
  "Paesaggio americano dell'Ottocento: vallate selvagge, luce dorata e dettagli naturali minuziosi; su FLUX.3 klein, solo prompt",
  ['Hudson River School', "paesaggio americano dell'Ottocento", 'luminismo americano', 'American luminism']),
 ('img-flux3-klein',
  '⚔️',
  'Pittura di storia',
  '35s',
  'grande scena storica',
  '',
  'Nineteenth-century academic history painting on a monumental canvas: theatrical composition arranged like a stage scene with a central group and a diagonal of figures, heroic gestures and '
  'expressive poses, highly polished smooth finish with invisible brushwork, accurate period costumes, armour and architecture, rich palette of crimson, deep blue, gold and warm brown, dramatic '
  'directional light from above and a darker background, varnished glossy surface, grand solemn and declamatory mood.',
  "Grande tela accademica dell'Ottocento: scena storica teatrale, gesti eroici e finitura levigata; su FLUX.3 klein, solo prompt",
  ['history painting', 'pittura storica', 'quadro storico', 'academic history painting']),
 ('img-flux3-klein',
  '🌾',
  'Macchiaioli',
  '35s',
  'macchie di colore, luce toscana',
  '',
  'Tuscan Macchiaioli oil painting from the 1860s on a small horizontal wooden panel: forms built from flat patches of colour placed side by side with clean edges, strong contrasts of bright light '
  'and sharp blue-violet shadows, a harsh summer sun on white walls, dusty ochre roads and dry fields, olive green, cobalt sky and sienna, simple synthetic shapes with little detail, wide elongated '
  'format, calm everyday rural or seaside life, fresh outdoor immediacy.',
  "Pittura toscana dell'Ottocento a macchie di colore: luce forte del sole, ombre nette e piccoli formati; su FLUX.3 klein, solo prompt",
  ['Macchiaioli painting', 'pittura macchiaiola', 'macchia toscana', 'stile macchiaiolo']),
 ('img-flux3-klein',
  '🌄',
  'Divisionismo',
  '35s',
  'filamenti di colore puro',
  '',
  'Italian Divisionist oil painting from the 1890s: light built from long thin filaments and threadlike strokes of pure unmixed colour laid side by side, complementary hues of orange and blue, '
  'yellow and violet vibrating together, intense crystalline mountain sunlight, luminous whites and cool shadows woven from green, lilac and turquoise, thick dry paint with a fibrous texture like '
  'woven straw, often a symbolic or social undertone, radiant shimmering atmosphere.',
  'Divisionismo italiano di fine Ottocento: luce resa con filamenti di colore puro accostati; su FLUX.3 klein, solo prompt',
  ['Italian Divisionism', 'divisionismo italiano', 'pittura divisionista', 'stile divisionista']),
 ('img-flux3-klein',
  '🚄',
  'Futurismo',
  '35s',
  'linee di forza, movimento',
  '',
  'Italian Futurist oil painting from 1912: dynamic fragmented forms, repeated overlapping contours that show speed and motion, force lines radiating across the canvas, interpenetrating transparent '
  'planes, bold complementary colours applied with divisionist dabs of paint, a sense of noise, light and machine energy, the whole scene turned into a vortex. Visible canvas texture and impasto '
  'ridges, a palette of electric blue, acid yellow, vermilion and violet, bright artificial light breaking into prismatic shards.',
  'Pittura futurista italiana: forme frammentate, linee di forza, velocità ed energia delle macchine; su FLUX.3 klein, solo prompt',
  ['futurista', 'stile futurista', 'Italian Futurism', 'Futurism']),
 ('img-flux3-klein',
  '🏛️',
  'Metafisica',
  '35s',
  'piazze vuote, ombre lunghe',
  '',
  'Italian metaphysical painting from the 1910s: smooth flat oil paint, sharp unreal perspective with steep receding lines, long raking shadows of late afternoon, a deep green-turquoise sky, ochre '
  'and brick-red arcades, empty silent space, objects placed like on a stage, enigmatic melancholy stillness, dreamlike and lucid at the same time. Thin matte paint on fine canvas, a palette of '
  'ochre, terracotta, dark green and slate grey, clear hard light, and geometric architecture of arches and towers framing the composition.',
  'Pittura metafisica italiana: piazze deserte, portici, ombre lunghe e un silenzio enigmatico; su FLUX.3 klein, solo prompt',
  ['pittura metafisica', 'metaphysical painting', 'stile metafisico', 'Pittura Metafisica']),
 ('img-flux3-klein',
  '🟠',
  'Puntinismo',
  '35s',
  'puntini di colore puro',
  '',
  'French Neo-Impressionist pointillist oil painting from the 1880s: the whole canvas built from tiny round dots of pure unmixed colour placed side by side so that they blend optically at a '
  'distance. Complementary pairs such as orange and blue, yellow and violet, red and green vibrate against each other, a luminous chalky palette with no black, calm geometric composition with stiff '
  'simplified silhouettes and clear horizontal rhythms, hazy midday sunlight, a painted dotted border around the edge, a serene, scientific and almost frozen atmosphere.',
  'Pittura neoimpressionista fatta tutta di minuscoli punti di colore puro che si fondono a distanza; su FLUX.3 klein, solo prompt',
  ['pointillism', 'puntinista', 'stile Seurat', 'pointillisme']),
 ('img-flux3-klein',
  '🍎',
  'Postimpressionismo',
  '35s',
  'volumi solidi, contorni scuri',
  '',
  'Post-Impressionist oil painting from the 1880s and 1890s in the manner of the Provence and Pont-Aven painters: forms built from small parallel constructive brushstrokes laid in patches, solid '
  'geometric volumes, simplified shapes enclosed by dark blue contour lines, areas of flat bold colour, earthy ochre, terracotta, slate blue, viridian and violet, slightly tilted unstable '
  'perspective, matte paint on coarse canvas with bare spots showing, clear southern light, a structured, solid and contemplative mood.',
  'Pittura postimpressionista: pennellate costruttive, volumi geometrici, contorni scuri e colori pieni; su FLUX.3 klein, solo prompt',
  ['Post-Impressionism', 'post impressionismo', 'stile Cézanne', 'postimpressionista']),
 ('img-flux3-klein',
  '🛋️',
  'Nabis',
  '35s',
  'interni intimi, motivi decorativi',
  '',
  'Nabis painting from 1890s Paris, oil and distemper on cardboard: intimate decorative interiors flattened into patterned surfaces, dense wallpaper and textile motifs merging with the figures, '
  'muted harmonies of plum, mustard, olive green, dusty rose and warm brown, matte chalky paint with the brown cardboard showing through, soft lamplight, compressed space with high viewpoints and '
  'cropped edges inspired by Japanese prints, small dabbed strokes, a quiet, cosy and slightly mysterious domestic mood.',
  'Pittura dei Nabis: interni intimi appiattiti in motivi di carta da parati e stoffe, toni smorzati; su FLUX.3 klein, solo prompt',
  ['Les Nabis', 'pittura nabis', 'stile Vuillard', 'stile Bonnard']),
 ('img-flux3-klein',
  '🦢',
  'Simbolismo',
  '35s',
  'sogno, allegoria, mistero',
  '',
  'Symbolist painting from the 1890s, oil and tempera with gold accents: dreamlike, mystical and allegorical mood, elongated pale figures with half-closed eyes, sinuous decorative lines, twilight '
  'landscapes and a mythological atmosphere, a jewel-like palette of deep indigo, moss green, mauve, pale ivory and touches of gold leaf, soft diffuse glowing light, smooth glazed surfaces with fine '
  'detail, ornamental flowers and halos, still silent compositions, a melancholic, sensual and otherworldly fin-de-siècle feeling.',
  "Pittura simbolista di fine Ottocento: atmosfere oniriche e mistiche, linee sinuose, tocchi d'oro; su FLUX.3 klein, solo prompt",
  ['Symbolism', 'pittura simbolista', 'simbolista', 'Symbolist painting']),
 ('img-flux3-klein',
  '✂️',
  'Fotomontaggio dada',
  '35s',
  'ritagli, collage satirico',
  '',
  'Berlin Dada photomontage from 1919 to 1920: a chaotic collage of black-and-white photographs and halftone pictures cut from newspapers and magazines, pasted together at clashing scales and '
  'angles, fragments of bold mismatched typography, letters and numbers, mechanical parts and gears, sharp scissor edges and torn paper, small areas of flat red and ochre watercolour, yellowed '
  'newsprint, visible glue stains and creases, a satirical, absurd and politically charged composition on a cream paper ground.',
  'Fotomontaggio dadaista berlinese: ritagli di giornale, foto e lettere incollati in un caos satirico; su FLUX.3 klein, solo prompt',
  ['Dada photomontage', 'fotomontaggio dadaista', 'collage dada', 'dadaismo']),
 ('img-flux3-klein',
  '🖌️',
  'Espressionismo astratto',
  '35s',
  'gesto violento, pennellate larghe',
  '',
  'Abstract Expressionist gestural painting from 1950s New York, oil and enamel on a large canvas: violent sweeping brushstrokes made with wide house-painting brushes, slashing black bars against '
  'white, scraped and overpainted layers, smeared flesh pink, cadmium yellow, cobalt blue and red, wet-into-wet colours dragged and broken, palette-knife scrapes and charcoal lines showing through, '
  'the subject fractured into aggressive marks yet still faintly recognisable, raw, urgent and physical energy, the painting process left visible.',
  'Espressionismo astratto gestuale: pennellate larghe e violente, strati raschiati, colore fisico; su FLUX.3 klein, solo prompt',
  ['Abstract Expressionism', 'action painting', 'pittura gestuale', 'stile de Kooning']),
 ('img-flux3-klein',
  '🟥',
  'Pittura a campi di colore',
  '35s',
  'grandi campi di colore',
  '',
  'Colour field painting from the 1950s and 1960s, thinned oil and acrylic stained into raw cotton canvas: vast soft-edged rectangles and bands of saturated colour that float and glow against each '
  'other, deep crimson, burnt orange, maroon, plum and midnight blue, feathered blurry edges, thin translucent veils of paint soaked into the weave, flat frontal composition, quiet monumental scale, '
  'a contemplative and meditative mood, the subject reduced to a few large luminous zones of colour with only a hint of its shape.',
  'Color field painting: grandi rettangoli di colore sfumati che galleggiano e vibrano, atmosfera meditativa; su FLUX.3 klein, solo prompt',
  ['Color Field painting', 'colour field', 'stile Rothko', 'campi di colore']),
 ('img-flux3-klein',
  '🎶',
  'Astrattismo lirico',
  '35s',
  'gesti leggeri, musica visiva',
  '',
  'European lyrical abstraction from the 1950s, oil on canvas: free calligraphic brushstrokes and loose floating patches of colour, soft rhythmic gestures like visual music, transparent washes '
  'overlapping thicker strokes, a luminous palette of cerulean blue, rose madder, lemon yellow, sea green and pearl grey, airy white grounds, delicate scratches and sgraffito lines, soft natural '
  'daylight, a poetic, intimate and contemplative mood, recognisable forms gently dissolved into flowing marks of light and colour.',
  'Astrazione lirica europea: segni calligrafici liberi, macchie fluttuanti e velature luminose; su FLUX.3 klein, solo prompt',
  ['lyrical abstraction', 'abstraction lyrique', 'astrazione lirica', 'astrattismo poetico']),
 ('img-flux3-klein',
  '🏡',
  'Arte naïf',
  '35s',
  'ingenuo, dettagli minuti',
  '',
  'Naive folk painting in oil on canvas or board by a self-taught painter: flat bright colours, careful minute detail repeated everywhere, every small element painted one by one, simplified figures '
  'with stiff poses, no true perspective, with objects stacked upward and out of scale, crisp outlines, a cheerful palette of grass green, sky blue, red and white, even shadowless light, a smooth '
  'enamel-like surface, a joyful, innocent and storybook atmosphere full of small anecdotal details.',
  'Pittura naïf di autodidatta: colori vivaci, prospettiva ingenua, ogni dettaglio dipinto con pazienza; su FLUX.3 klein, solo prompt',
  ['naive art', 'pittura naïf', 'naif', 'stile naïf', 'stile Ligabue']),
 ('img-flux3-klein',
  '🏪',
  'Realismo americano',
  '35s',
  'solitudine, luce radente',
  '',
  'American Realist oil painting from the 1930s and 1940s: solitary quiet scenes with strong geometric architecture, clean simplified forms and broad flat planes of colour, raking early morning or '
  'late afternoon sunlight casting long sharp shadows, an alienating stillness, a muted palette of ochre, brick red, teal green, cream and deep shadow blue, smooth matte paint with modest visible '
  'brushwork, large empty spaces, artificial light spilling from windows, the melancholic loneliness of small towns and city streets.',
  "Realismo americano anni '30–'40: scene silenziose e solitarie, architetture nette, luce radente; su FLUX.3 klein, solo prompt",
  ['American Realism', 'stile Hopper', 'realismo alla Hopper', 'American scene painting']),
 ('img-flux3-klein',
  '🔍',
  'Iperrealismo',
  '35s',
  'precisione estrema, riflessi',
  '',
  'Hyperrealist painting in oil and acrylic on canvas, in the photorealist tradition from the 1970s onward: every surface rendered with extreme precision beyond photography, razor-sharp detail '
  'across the entire image, microscopic textures of skin, metal, glass and fabric, crisp reflections in chrome and wet surfaces, brilliant even light, saturated true-to-life colours, smooth '
  'airbrush-like gradations with no visible brushstrokes, a tiny trace of canvas weave only up close, a cool, hyper-clear and almost uncanny presence.',
  'Pittura iperrealista: precisione più nitida di una fotografia, riflessi cromati e texture minuziose; su FLUX.3 klein, solo prompt',
  ['hyperrealism', 'fotorealismo', 'photorealism', 'iperrealista']),
 ('img-flux3-klein',
  '🎩',
  'Nuova oggettività',
  '35s',
  'realismo freddo, Weimar',
  '',
  'German New Objectivity painting from the 1920s, oil and tempera on wooden panel: cold sharp-edged realism, hard precise contours and enamel-smooth glazed surfaces, a sober palette of grey-green, '
  'sallow flesh tones, black, brick red and cold blue, flat unforgiving frontal light, slightly caricatured and critical observation, compressed stage-like space, meticulous detail in the manner of '
  'the old German masters, a detached, ironic and disquieting Weimar-era atmosphere.',
  "Nuova oggettività tedesca anni '20: realismo freddo e tagliente, superfici lisce, sguardo critico; su FLUX.3 klein, solo prompt",
  ['Neue Sachlichkeit', 'New Objectivity', 'nuova oggettivita', 'stile Otto Dix']),
 ('img-flux3-klein',
  '🪞',
  'Realismo magico',
  '35s',
  'nitido, quiete strana',
  '',
  'Magic realist painting from the 1920s to the 1950s, oil and egg tempera on panel: an ordinary world painted with crystal-clear precision yet charged with a quiet strangeness, impossible details '
  'sitting naturally within it, a smooth polished surface without visible brushstrokes, soft clear light with gentle shadows, a calm palette of sage green, soft ochre, dusty blue and pale '
  'terracotta, deep unnatural silence, perfectly balanced composition, a timeless suspended atmosphere, the familiar made subtly dreamlike and poetic.',
  'Realismo magico: un mondo quotidiano dipinto con nitidezza cristallina ma carico di silenziosa stranezza; su FLUX.3 klein, solo prompt',
  ['magic realism', 'magischer Realismus', 'pittura realista magica', 'realismo magico italiano']),
 ('img-flux3-klein',
  '⬜',
  'Minimalismo',
  '35s',
  'essenziale, spazio vuoto',
  '',
  'Minimalist art from the 1960s, a precise geometric composition in flat industrial paint: very few elements, the subject reduced to its simplest essential shape, large expanses of empty space, '
  'hard clean edges and perfectly straight lines, a restricted palette of off-white, light grey, black and one single accent colour, matte uniform surfaces like anodised aluminium or painted '
  'plywood, even shadowless gallery light, strict symmetry or modular repetition, a silent, rigorous and meditative mood.',
  'Arte minimalista: pochissimi elementi geometrici, grandi spazi vuoti, superfici piatte e un solo accento; su FLUX.3 klein, solo prompt',
  ['minimalist art', 'minimal art', 'arte minimalista', 'stile minimal']),
 ('img-flux3-klein',
  '🔪',
  'Spazialismo',
  '35s',
  'tagli e buchi, monocromo',
  '',
  'Italian Spatialist artwork from the 1950s and 1960s: a monochrome canvas painted in a single flat colour such as bright red, white, ochre or deep blue, pierced by clean vertical slashes and '
  'constellations of small punctured holes that open onto the black space behind, the edges of the cuts curling slightly inward, raking gallery light emphasising the relief, smooth water-based '
  'paint, glossy lacquer or scattered glitter and coloured glass fragments, the subject suggested only through the pattern of cuts and holes, a cosmic and conceptual feeling.',
  'Spazialismo italiano: tele monocrome con tagli e buchi che aprono sul vuoto, gusto cosmico; su FLUX.3 klein, solo prompt',
  ['Spatialism', 'spazialista', 'tagli di Fontana', 'Concetto spaziale']),
 ('img-flux3-klein',
  '🧱',
  'Informale materico',
  '35s',
  'materia, sacchi, combustioni',
  '',
  'Italian Art Informel matter painting from the 1950s: a thick heavy surface built from sackcloth, tar, sand, pumice, plaster and burnt plastic, patched with sewn burlap, cracked crusts and '
  'scorched holes, an earthy palette of raw umber, charcoal black, rust, dusty white and a single blood-red accent, rough tactile relief catching raking light, torn edges and coarse stitching, the '
  'image emerging only as a dim shape within the material, a raw, wounded post-war atmosphere.',
  'Informale materico italiano: sacchi cuciti, catrame, crepe e bruciature, una pittura fatta di materia; su FLUX.3 klein, solo prompt',
  ['Art Informel', 'pittura materica', 'stile Burri', 'informale']),
 ('img-flux3-klein',
  '🖍️',
  'Art brut',
  '35s',
  'ossessivo, fuori dalle regole',
  '',
  'Art brut drawing and painting by a self-taught outsider artist, made with coloured pencils, ballpoint pen, crayon and gouache on cheap or reused paper: obsessive repeated patterns that fill every '
  'inch, crowded compositions with no empty space, flattened distorted figures, handwritten words and numbers scattered across the sheet, a raw intense palette of red, black, yellow and blue, uneven '
  'pressure and smudges, paper stains and folds, a compulsive, visionary and unpolished energy completely outside academic rules.',
  'Art brut: disegni ossessivi di autodidatti, motivi ripetuti, scritte e colori crudi su carta povera; su FLUX.3 klein, solo prompt',
  ['outsider art', 'arte grezza', 'arte outsider', 'stile Dubuffet']),
 ('img-flux3-klein',
  '🎭',
  'Street art a stencil',
  '35s',
  'stencil spray, ironia urbana',
  '',
  'Stencil street art sprayed on an urban wall: crisp hard-edged shapes cut from cardboard templates, two or three tonal layers of black, grey and white aerosol paint, a single bright accent colour '
  'such as red, slight overspray halos and paint drips beneath the edges, the rough texture of concrete, brick or weathered plaster showing through, peeling posters and old tags around it, flat '
  'daylight, an ironic, political and graphic urban message.',
  'Street art a stencil: sagome nette a spray su muro urbano, pochi toni e un accento di colore; su FLUX.3 klein, solo prompt',
  ['stencil art', 'street art stencil', 'stencil a spray', 'arte a stencil']),
 ('img-flux3-klein',
  '🏙️',
  'Graffiti',
  '35s',
  'lettering wildstyle, spray',
  '',
  'Graffiti wall painting in spray paint from the hip-hop culture of the 1980s onward: wildstyle lettering with interlocking arrows and 3D blocks, bubbly cartoon characters, thick black outlines and '
  'white highlights, glossy fades from electric blue to magenta and lime green, fluorescent drips, glowing stars and sparkles, layered background throw-ups, sharp can-control lines with soft '
  'overspray, the rough texture of a concrete wall in daylight, a loud, colourful and rebellious energy.',
  'Graffiti hip-hop a spray: lettering wildstyle, sfumature accese, contorni neri e colature su muro; su FLUX.3 klein, solo prompt',
  ['graffiti writing', 'wildstyle', 'stile graffiti', 'graffiti hip hop']),
 ('img-flux3-klein',
  '🍭',
  'Pop surrealismo',
  '35s',
  'dolce e inquietante, lucido',
  '',
  'Pop Surrealist painting in the lowbrow style born in California in the 1990s, glossy acrylic and oil on wooden panel: dreamlike and slightly unsettling scenes with big-eyed doll-like characters, '
  'a candy-coloured palette of pastel pink, mint, turquoise, cream and deep cherry red, airbrush-smooth gradients and porcelain-perfect surfaces, meticulous detail, references to vintage toys and '
  'kitsch, soft theatrical lighting with glowing highlights, a sweet and creepy fairy-tale mood in the same image.',
  'Pop surrealismo lowbrow: scene oniriche lucide e kitsch, colori caramella, dolce e inquietante insieme; su FLUX.3 klein, solo prompt',
  ['pop surrealism', 'lowbrow art', 'lowbrow', 'pop surreale']),
 ('img-flux3-klein',
  '☸️',
  'Thangka tibetano',
  '35s',
  'simmetria sacra, oro',
  '',
  'Tibetan Buddhist thangka painting on primed cotton cloth with mineral pigments and gold: a rigid symmetrical composition centred on one large figure surrounded by smaller ones in concentric '
  'registers, fine precise ink outlines, vivid malachite green, azurite blue, cinnabar red and saffron yellow, flaming aureoles and lotus thrones, stylised clouds, rocky mountains and swirling '
  'flames, delicate gold line highlights, a brocade silk mounting frame around the image, a sacred, meditative and richly ornamental feeling.',
  'Thangka tibetano: pittura buddhista su tela con pigmenti minerali e oro, composizione simmetrica sacra; su FLUX.3 klein, solo prompt',
  ['thangka', 'tangka', 'Tibetan thangka', 'pittura tibetana']),
 ('img-flux3-klein',
  '🌹',
  'Miniatura persiana',
  '35s',
  'giardini, colori gioiello',
  '',
  "Persian miniature painting from the Safavid courts of the sixteenth century, opaque watercolour and gold on burnished paper: a high bird's-eye viewpoint with stacked flat planes and no single "
  'perspective, delicate slender figures, jewel-bright lapis blue, turquoise, vermilion, emerald green and pink, blossoming trees, intricate tiled pavilions and carpets full of patterns, a gold sky '
  'or swirling clouds, fine calligraphy panels and illuminated margins, a refined, lyrical and poetic court elegance.',
  "Miniatura persiana safavide: vista dall'alto, figure esili, giardini fioriti, oro e colori gioiello; su FLUX.3 klein, solo prompt",
  ['Persian miniature', 'miniatura safavide', 'miniatura iraniana', 'pittura persiana']),
 ('img-flux3-klein',
  '🕌',
  'Miniatura ottomana',
  '35s',
  'cronaca di corte, file ordinate',
  '',
  'Ottoman Turkish miniature painting from the sixteenth century, gouache and gold on burnished paper for a court chronicle: a documentary narrative style, figures in orderly rows and ranks, flat '
  'strong colours of brick red, ochre, leaf green, white and soft blue, little modelling and few shadows, simplified architecture shown frontally and from above at once, bold clear outlines, plain '
  'pale grounds of pistachio green or pink, a gold-ruled frame and a text block in naskh script, a sober, ceremonial and matter-of-fact mood.',
  'Miniatura ottomana da cronaca di corte: figure in file ordinate, colori pieni, architetture frontali; su FLUX.3 klein, solo prompt',
  ['Ottoman miniature', 'miniatura turca', 'nakkaş', 'pittura ottomana']),
 ('img-flux3-klein',
  '🐅',
  'Minhwa coreano',
  '35s',
  'pittura popolare, simboli augurali',
  '',
  'Korean minhwa folk painting from the Joseon era, mineral colours on mulberry hanji paper: a naive cheerful style with flat bright colours and bold ink outlines, playful and humorous animals, '
  'symbolic motifs of peonies, pine trees, cranes, rocks and clouds, a palette of cinnabar red, malachite green, ultramarine, yellow ochre and soft pink, decorative patterns, free arbitrary '
  'perspective, a gentle aged paper tone with faint creases, an auspicious, warm and joyful feeling, mounted like a tall folding-screen panel.',
  'Minhwa coreano: pittura popolare Joseon su carta hanji, colori vivaci, animali buffi e simboli augurali; su FLUX.3 klein, solo prompt',
  ['minhwa', 'Korean folk painting', 'pittura popolare coreana', 'arte popolare coreana']),
 ('img-flux3-klein',
  '📜',
  'Emaki giapponese',
  '35s',
  "rotolo narrativo, nuvole d'oro",
  '',
  "Japanese emaki narrative handscroll from the Heian and Kamakura periods, ink and mineral colours on paper: a continuous scene unrolling from right to left, a high oblique bird's-eye view with "
  'blown-off roofs revealing interiors, drifting golden clouds dividing the episodes, tiny elegant figures with line-and-hook faces, flat areas of malachite green, cinnabar, indigo and white, fine '
  'fluid ink lines, generous empty background of warm aged paper, cursive calligraphy text sections between images, a refined courtly narrative rhythm.',
  "Emaki giapponese: rotolo narrativo con vista dall'alto, tetti scoperchiati e nuvole dorate; su FLUX.3 klein, solo prompt",
  ['emakimono', 'Japanese handscroll', 'rotolo dipinto giapponese', 'yamato-e']),
 ('img-flux3-klein',
  '💠',
  'Azulejos',
  '35s',
  'piastrelle blu, cornici barocche',
  '',
  'Portuguese azulejo tile panel in eighteenth-century Lisbon style: the image painted in cobalt blue on white tin-glazed ceramic tiles laid in a square grid with thin visible grout lines, brushwork '
  'in many shades of blue from deep indigo to pale wash, baroque scrollwork and acanthus borders framing the scene, a glossy surface with soft reflections of daylight, slight crazing and chipped '
  'corners, tile edges not perfectly aligned, a few tiles slightly mismatched in tone, mounted on an outdoor wall.',
  'Azulejos portoghesi: scena dipinta in blu cobalto su piastrelle bianche smaltate, cornici barocche; su FLUX.3 klein, solo prompt',
  ['azulejo', 'piastrelle portoghesi', 'Portuguese tiles', 'pannello di azulejos']),
 ('img-flux3-klein',
  '🧵',
  'Batik',
  '35s',
  'cera e tintura, motivi fitti',
  '',
  'Indonesian batik textile from Java, drawn by hand with a canting tool and wax resist on cotton cloth: the image built from dense repeated patterns of dots, swirls, parang diagonals and floral '
  'motifs, fine crackle lines where the wax broke and dye seeped in, a palette of indigo blue, soga brown, cream and deep black, slightly blurred dye edges, soft folds and the woven texture of the '
  'fabric, layered flat colours from successive dyeing baths, a decorative and rhythmic look in warm daylight.',
  'Batik di Giava: disegno a cera e tintura su cotone, motivi fitti, crepature e indaco e marrone; su FLUX.3 klein, solo prompt',
  ['batik giavanese', 'Javanese batik', 'tessuto batik', 'batik indonesiano']),
 ('img-flux3-klein',
  '🪅',
  'Arte popolare messicana',
  '35s',
  'colori festosi, motivi fitti',
  '',
  'Mexican folk art painting in bright enamel and acrylic, inspired by Oaxacan alebrijes, papel picado and painted lacquerware: dense decorative patterns of dots, stripes, zigzags, flowers and '
  'spirals covering every surface, an exuberant palette of hot pink, turquoise, marigold orange, lime green, cobalt blue and red, bold black outlines, flat colours without shading, symmetric '
  'ornaments and borders, glossy painted wood texture, festive daylight, a joyful, lively and celebratory atmosphere of a village fiesta.',
  'Arte popolare messicana: colori sgargianti, motivi decorativi ovunque, legno dipinto come gli alebrijes; su FLUX.3 klein, solo prompt',
  ['Mexican folk art', 'stile alebrije', 'alebrijes', 'folk messicano']),
 ('img-flux3-klein',
  '🪆',
  'Lacca di Palech',
  '35s',
  'lacca nera, oro fiabesco',
  '',
  'Russian Palekh lacquer miniature painted in egg tempera on a black papier-mâché box lid: a deep glossy black background from which figures and landscapes emerge, elongated graceful figures in the '
  'manner of old icon painting, fine gold leaf hatching on clothes, trees and clouds, delicate ornamental gold borders, jewel-like colours of vermilion, emerald, ochre and turquoise glowing against '
  'the black, stylised hills and slender trees, a mirror-smooth varnished surface, a fairy-tale, refined and precious atmosphere.',
  'Lacca di Palech: miniatura russa a tempera su scatola laccata nera, figure eleganti e oro fiabesco; su FLUX.3 klein, solo prompt',
  ['Palekh', 'lacca russa', 'Palekh miniature', 'scatola di Palech']),
 ('img-flux3-klein',
  '🐻',
  'Lubok russo',
  '35s',
  'stampa popolare colorata',
  '',
  'Russian lubok popular print from the eighteenth and nineteenth centuries: a woodcut or copper engraving with bold black outlines, hand-coloured with quick uneven daubs of bright red, yellow, '
  'green and violet that spill over the lines, naive flat figures, a humorous and moralising narrative, panels of handwritten Cyrillic text integrated in the image, simple decorative frames, coarse '
  'cheap paper with stains and foxing, the cheerful and crude charm of a folk market print.',
  'Lubok russo: stampa popolare a contorni neri, colorata a mano a macchie vivaci, con scritte in cirillico; su FLUX.3 klein, solo prompt',
  ['lubok', 'lubok print', 'stampa popolare russa', 'Russian popular print']),
 ('img-flux3-klein',
  '👁️',
  'Pittura etiope',
  '35s',
  'occhi grandi, colori pieni',
  '',
  'Ethiopian Orthodox church painting in the traditional Gondarine style, tempera on canvas or wooden panel: flat figures with large almond-shaped eyes and a frontal gaze, bold dark outlines, rows '
  'of figures arranged in registers, bright saturated yellow, red, green and blue on a plain light ground, simple patterned garments, little shading or depth, decorative borders with interlaced '
  "patterns, inscriptions in Ge'ez script, slightly worn paint on the surface, a devout, direct and lively narrative quality.",
  "Pittura etiope tradizionale: figure frontali con grandi occhi a mandorla, colori pieni e scritte in ge'ez; su FLUX.3 klein, solo prompt",
  ['Ethiopian painting', 'arte etiope', 'pittura etiopica', 'stile gondarino']),
 ('img-flux3-klein',
  '🔺',
  'Pittura Warli',
  '35s',
  'bianco su terra, figure a triangoli',
  '',
  'Warli tribal painting from Maharashtra in India: white rice-paste pigment applied with a bamboo stick on a mud-coloured background of terracotta red or earthy brown, everything drawn with basic '
  'geometric shapes, stick figures built from two triangles joined at the tip, circles and lines, repeated rhythmic patterns, spiral dance circles and dotted borders, no perspective and no shading, '
  'a flat graphic monochrome look, the rough texture of a plastered clay wall, a communal and joyful village rhythm.',
  'Pittura Warli indiana: figure stilizzate a triangoli in bianco su fondo di terra, ritmi di danza; su FLUX.3 klein, solo prompt',
  ['Warli', 'Warli art', 'arte Warli', 'pittura tribale Warli']),
 ('img-flux3-klein',
  '🌀',
  'Tessuto wax africano',
  '35s',
  'motivi grandi, colori accesi',
  '',
  'African wax print fabric design, cotton cloth printed with resin and dye in the West African style: bold large-scale repeating motifs, graphic circles, concentric rings, stylised leaves and '
  'geometric shapes, intensely saturated contrasting colours such as royal blue, orange, fuchsia, emerald green, golden yellow and black, characteristic crackle veining and slightly misregistered '
  'overlapping colour areas, a glossy wax-sheen surface, the image itself composed of flat repeated pattern fields, a vibrant, joyful and fashionable look.',
  'Tessuto wax africano: motivi grafici grandi e ripetuti, colori accesi a contrasto, venature di cera; su FLUX.3 klein, solo prompt',
  ['African wax print', 'stoffa wax', 'ankara', 'tessuto ankara']),
 ('img-flux3-klein',
  '🌴',
  'Pittura haitiana',
  '35s',
  'giungla fitta, colori tropicali',
  '',
  'Haitian naive painting from the market art tradition of Port-au-Prince, acrylic on canvas: densely packed scenes framed by lush stylised tropical vegetation, layered rows of broad leaves, palms '
  'and flowers, bold flat colours of emerald green, turquoise, hot orange, magenta and yellow, tiny repeated figures and details, sharp outlines, no perspective depth, a decorative almost '
  'symmetrical arrangement, thick creamy paint, bright Caribbean sunlight, a vibrant, crowded and joyful atmosphere.',
  'Pittura naïf haitiana: vegetazione tropicale fitta e stilizzata, colori caraibici e tanti piccoli dettagli; su FLUX.3 klein, solo prompt',
  ['Haitian art', 'arte haitiana', 'pittura naïf haitiana', 'Haitian painting']),
 ('img-flux3-klein',
  '🦜',
  'Mola panamense',
  '35s',
  'applicazione inversa, stoffe a strati',
  '',
  'Panamanian mola textile made by Guna women in reverse appliqué: several layers of brightly coloured cotton cloth stacked and cut away to reveal the colours below, the image outlined by narrow '
  'parallel channels of colour that echo every shape, tiny hand stitches, small slits and triangles filling the background, a palette of red, orange, black, yellow, turquoise and green, slightly '
  'uneven edges, soft fabric texture, bold symmetrical stylised forms, a lively and graphic look.',
  'Mola panamense: stoffe colorate sovrapposte e ritagliate, contorni a canali paralleli e piccoli punti; su FLUX.3 klein, solo prompt',
  ['mola', 'Guna mola', 'mola Kuna', 'Panamanian mola']),
 ('img-flux3-klein',
  '🦭',
  'Stampa inuit',
  '35s',
  'sagome nette, fondo bianco',
  '',
  'Inuit printmaking in the Cape Dorset tradition, stonecut and stencil on soft Japanese paper: simple bold silhouettes floating on a large empty white ground, flat areas of strong colour like '
  'black, deep blue, rust red, turquoise and ochre, few shapes and no background scenery, subtle stone grain texture inside the inked areas, stylised spiritual arctic motifs with curving lines, a '
  'clean balanced composition, a small chop seal in a corner, a calm and powerful presence.',
  'Stampa inuit: sagome semplici e forti a colori pieni su grande fondo bianco, sapore artico e spirituale; su FLUX.3 klein, solo prompt',
  ['Inuit print', 'arte inuit', 'Cape Dorset', 'stampa eschimese']),
 ('img-flux3-klein',
  '🛕',
  'Murale thailandese',
  '35s',
  'tempio, oro e linee a zigzag',
  '',
  'Traditional Thai temple mural painted in tempera on plaster walls in the Rattanakosin style: flat figures with graceful curving poses and elongated fingers, ornate pointed crowns and costumes, '
  'zigzag lines dividing the narrative episodes, stylised flame-shaped decorations, a palette of deep red, dark green, earth ochre, black and abundant gold leaf, layered landscapes seen from above, '
  'fine gold detailing, a softly faded and cracked plaster surface, dim temple light, a sacred, ornate and storytelling mood.',
  'Murale dei templi thailandesi: figure aggraziate e ornate, oro abbondante, episodi separati da zigzag; su FLUX.3 klein, solo prompt',
  ['Thai mural', 'pittura murale thailandese', 'arte thai', 'murale dei templi thai']),
 ('img-flux3-klein',
  '⚔️',
  'Wuxia',
  '35s',
  'arti marziali, volo e nebbia',
  '',
  'Cinematic still from a Chinese wuxia martial arts film: anamorphic widescreen framing, sweeping wire-work motion with flowing silk robes and blades suspended in mid-air, misty mountain peaks, '
  'bamboo forests and ancient tiled rooftops in the background, wind-blown leaves and petals, a palette of jade green, misty grey, crimson red and pale gold, soft volumetric backlight through haze, '
  'a slow-motion feel, shallow depth of field, a romantic, heroic and poetic atmosphere of legendary China.',
  'Wuxia: fotogramma di film cinese di arti marziali, sete al vento, montagne nebbiose, epica romantica; su FLUX.3 klein, solo prompt',
  ['wuxia', 'film wuxia', 'Chinese martial arts film', 'cappa e spada cinese']),
 ('img-flux3-klein',
  '🤠',
  'Fumetto bonelliano',
  '35s',
  'bianco e nero, tratteggio',
  '',
  'Italian popular black-and-white comic book page in the Bonelli tradition, small digest format from the 1970s to the 1990s: realistic anatomy and faces drawn with brush and dip pen, dense black '
  'inks, fine cross-hatching and parallel hatching for volume, solid black shadows, no colour at all, a regular grid of six rectangular panels with white gutters, hand-lettered speech balloons, '
  'cinematic framing that alternates close-ups and wide establishing shots, slightly yellowed cheap newsprint paper, the serious adventurous tone of a western or horror detective series.',
  'Tavola in bianco e nero da albo italiano da edicola: anatomie realistiche, tratteggio fitto, gabbia a sei vignette; su FLUX.3 klein, solo prompt',
  ['stile Bonelli', 'fumetto Bonelli', 'bonelliano', 'albo da edicola']),
 ('img-flux3-klein',
  '💀',
  'Horror a fumetti anni 50',
  '35s',
  'macabro, colori acidi',
  '',
  'American 1950s horror comic book panel in the pre-Code crime and terror anthology style: heavy expressive brush inking with feathered strokes, deep black shadows, grotesque exaggerated faces with '
  'bulging eyes, lurid four-colour printing in acid green, sickly yellow, blood red and purple, coarse Ben-Day halftone dots, slight misregistration of the colour plates, cheap pulpy newsprint gone '
  'yellow-brown, dramatic low and tilted angles, a hand-lettered caption box in a creepy wobbly font, macabre sensational mood with a darkly ironic twist.',
  'Vignetta da fumetto horror americano anni 50: inchiostri pesanti, volti grotteschi, colori acidi su carta ingiallita; su FLUX.3 klein, solo prompt',
  ['horror comics anni 50', 'fumetto horror vintage', '1950s horror comic', "fumetto dell'orrore"]),
 ('img-flux3-klein',
  '🕶',
  'Graphic novel noir',
  '35s',
  'bianco e nero estremo, rosso',
  '',
  'Modern noir graphic novel artwork in stark black and white: extreme chiaroscuro with large solid black masses and pure white shapes, almost no midtones, silhouettes cut out by hard light, rain '
  'rendered as white streaks, a single spot colour of blood red used sparingly, angular expressive inking with brush and marker, hard shadows from venetian blinds and street lamps, tall vertical '
  'panels and wide letterbox frames, rough bold lettering in caption boxes, gritty urban night atmosphere, hard-boiled fatalistic mood, matte uncoated paper.',
  'Graphic novel moderna in bianco e nero assoluto: grandi masse nere, silhouette, pioggia bianca e un solo rosso; su FLUX.3 klein, solo prompt',
  ['noir graphic novel', 'fumetto noir', 'graphic novel in bianco e nero', 'noir a fumetti']),
 ('img-flux3-klein',
  '📰',
  'Striscia da quotidiano',
  '35s',
  'vignette in fila, battuta',
  '',
  'Classic newspaper comic strip from the mid twentieth century: a horizontal row of three or four panels, simple round-nosed cartoon characters drawn with a clean brush line of varying thickness, '
  'minimal backgrounds with a few horizon lines, hand-lettered speech balloons in neat capitals, gag rhythm leading to a punchline in the last panel, black ink on off-white newsprint, in the Sunday '
  'version flat pale yellow, sky blue and pink printed with coarse halftone dots, gentle wit and warm everyday humour.',
  'Striscia comica da giornale: tre o quattro vignette in fila, personaggi semplici, battuta finale, carta da quotidiano; su FLUX.3 klein, solo prompt',
  ['newspaper comic strip', 'striscia a fumetti', 'fumetto da giornale', 'striscia comica']),
 ('img-flux3-klein',
  '🍄',
  'Fumetto underground',
  '35s',
  'tratteggio ossessivo, satira',
  '',
  'American underground comix from the late 1960s and 1970s, self-published counterculture style: obsessive crosshatched pen-and-ink drawing, rubbery bulbous figures with oversized feet and sweaty '
  'exaggerated expressions, cluttered panels full of tiny scribbled details and handwritten wobbly lettering, black ink on cheap paper, covers in clashing psychedelic flat colours like orange, '
  'magenta and acid yellow, uneven hand-ruled panel borders, smudges and visible corrections in white paint, irreverent satirical and grotesque tone, a raw intimate amateur energy.',
  'Comix underground americano anni 60-70: tratteggio fitto a penna, figure gommose e grottesche, scritte a mano storte; su FLUX.3 klein, solo prompt',
  ['underground comix', 'fumetto underground anni 70', 'comix', 'fumetto controcultura']),
 ('img-flux3-klein',
  '🦸',
  'Fumetto di supereroi',
  '35s',
  'pose dinamiche, colori saturi',
  '',
  'Modern American superhero comic book art, inked by hand and digitally coloured: dynamic foreshortened poses, heroic muscular anatomy, confident contours with tapering brush lines, volumes '
  'rendered with smooth gradient shading and glossy specular highlights, saturated primary red, blue and yellow against dramatic purple and orange skies, crackling energy effects and speed lines, '
  'extreme low-angle camera, flying debris and motion blur, splash-page composition with bold sound-effect lettering, glossy paper sheen, explosive epic action mood.',
  "Tavola di supereroi americana moderna: anatomie eroiche in scorcio, colori digitali saturi, effetti d'energia; su FLUX.3 klein, solo prompt",
  ['superhero comic', 'stile supereroi', 'fumetto supereroistico', 'comics di supereroi']),
 ('img-flux3-klein',
  '📕',
  'Copertina pulp',
  '35s',
  'colori sgargianti, sensazionale',
  '',
  '1930s and 1940s American pulp magazine cover painted in oil on illustration board: lurid melodramatic composition built on a steep diagonal, thick juicy brushstrokes, hot saturated reds, yellows '
  'and electric blues against inky night backgrounds, strong rim lighting and theatrical spotlit faces, a bold masthead lettering block at the top with a price corner, sensational adventure '
  'atmosphere, cheap rough wood-pulp paper with worn creased edges, faded printing and small tears, a feeling of breathless danger and cliffhanger thrill.',
  'Copertina dipinta di rivista pulp anni 30-40: colori sgargianti, luce teatrale, titolo in testata, carta consumata; su FLUX.3 klein, solo prompt',
  ['pulp cover', 'copertina pulp anni 30', 'rivista pulp', 'pulp magazine']),
 ('img-flux3-klein',
  '🍝',
  'Fumetto umoristico italiano',
  '35s',
  'caricatura, caos allegro',
  '',
  "Italian humorous comic page in the style of 1960s and 1970s children's weeklies: rounded caricatured figures with long noses, huge feet and big shoes, energetic brush-and-pen lines, crowded "
  'joyful scenes packed with tiny absurd background gags, salamis and fish bones popping up from the ground, bright flat colours in tomato red, lemon yellow, grass green and cobalt blue on white, '
  'wavy movement lines and dust clouds, large onomatopoeic sound words, cheerful chaotic slapstick humour, printed on matte magazine paper with a slight colour shift.',
  'Fumetto comico italiano anni 60-70: nasoni, piedi enormi, scene affollate di gag assurde e colori piatti vivaci; su FLUX.3 klein, solo prompt',
  ['fumetto comico italiano', 'stile Jacovitti', "umoristico all'italiana", 'Italian humour comic']),
 ('img-flux3-klein',
  '🌸',
  'Shōjo manga',
  '35s',
  'occhi scintillanti, romantico',
  '',
  "Japanese shōjo manga illustration in the classic 1970s to 1990s girls' magazine style: delicate thin pen lines, enormous sparkling eyes with multiple white highlights and long lashes, flowing "
  'hair drawn strand by strand, soft screentone gradients, floating flowers, bubbles and sparkles filling the background, pastel colour in pink, lavender and baby blue, decorative panel layouts with '
  'figures breaking the borders, airy white space, fine watercolour-like washes on smooth paper, a dreamy romantic and emotional atmosphere.',
  'Manga per ragazze anni 70-90: occhi enormi e luminosi, capelli fluenti, fiori e scintille, pastelli romantici; su FLUX.3 klein, solo prompt',
  ['shoujo', 'shojo manga', 'manga per ragazze', 'stile shojo']),
 ('img-flux3-klein',
  '🖋',
  'Gekiga',
  '35s',
  'realistico, crudo, inchiostro',
  '',
  'Japanese gekiga comic art from the late 1960s and 1970s, dramatic realistic manga for adult readers: gritty brush and pen inking with rough energetic strokes, heavy black shadows and dense '
  'cross-hatching, realistic proportions and weathered lined faces, cinematic panel sequences with long silent frames, speed lines and dark screentone, black and white on rough cheap paper, sweat, '
  'rain and dust rendered by hand, raw urban or historical atmosphere, serious violent and melancholic tone, strong contrast like a crime film still.',
  'Manga drammatico per adulti anni 60-70: inchiostri ruvidi, ombre pesanti, volti segnati, atmosfera cruda; su FLUX.3 klein, solo prompt',
  ['gekiga manga', 'manga drammatico', 'manga realista anni 70', '劇画']),
 ('img-flux3-klein',
  '🍡',
  'Chibi',
  '35s',
  'testoni, proporzioni buffe',
  '',
  'Japanese chibi illustration with super-deformed proportions: oversized round heads about half the body height, tiny stubby limbs and mitten-like hands, big shiny eyes and small simple mouths, '
  'clean thick outlines, soft cel shading with a single shadow tone, candy pastel palette of pink, mint, peach and sky blue, rosy blush marks on the cheeks, little sweat drops, hearts and sparkle '
  'symbols around the characters, plain or softly patterned background, glossy digital finish, playful adorable comic mood.',
  'Personaggi super-deformati in stile giapponese: testa enorme, corpo minuscolo, occhioni lucidi e colori pastello; su FLUX.3 klein, solo prompt',
  ['super deformed', 'stile chibi', 'personaggi chibi', 'chibi anime']),
 ('img-flux3-klein',
  '🌿',
  'Tavola botanica',
  '35s',
  'precisione scientifica, acquerello',
  '',
  'Scientific botanical illustration plate from the late eighteenth or nineteenth century: precise copperplate engraving hand-coloured with delicate watercolour washes, fine stippled and hatched '
  'shading, accurate naturalistic forms shown in several stages with dissected details arranged around the main figure, soft greens, rose, ochre and violet on cream laid paper, generous white space, '
  'small numbered parts and a Latin caption in tidy copperplate script at the bottom, light foxing spots, a calm encyclopaedic clarity.',
  "Tavola scientifica di botanica dell'Ottocento: incisione colorata a mano, dettagli sezionati, didascalia latina; su FLUX.3 klein, solo prompt",
  ['botanical illustration', 'illustrazione botanica', 'tavola di botanica', 'disegno botanico']),
 ('img-flux3-klein',
  '🫀',
  'Tavola anatomica',
  '35s',
  'spaccato, incisione',
  '',
  'Antique anatomical atlas plate from the eighteenth and nineteenth centuries: precise copperplate engraving with fine parallel hatching and cross-hatching that models every volume, cutaway and '
  'layered views peeling back the surface, thin leader lines to small reference letters and numbers, sepia and black ink on aged ivory paper, muted hand-tinted reds and ochres, a symmetrical '
  'academic layout with an engraved title and Latin labels, faint foxing and a visible plate mark at the edges, scholarly and slightly uncanny atmosphere.',
  'Tavola da atlante anatomico antico: incisione a tratteggio, spaccati a strati, lettere di riferimento, rossi seppia; su FLUX.3 klein, solo prompt',
  ['anatomical plate', 'atlante anatomico', 'illustrazione anatomica', 'disegno anatomico antico']),
 ('img-flux3-klein',
  '🐦',
  'Tavola ornitologica',
  '35s',
  'piumaggio, storia naturale',
  '',
  'Nineteenth-century ornithological plate in large natural history folio format: hand-coloured aquatint and lithograph, life-size naturalistic rendering with meticulous feather detail in fine '
  'lines, layered watercolour giving iridescent sheen, a sparse habitat background of branches, reeds or rocks, earthy greens and browns set against precise vivid plumage colours, soft even light, '
  'elegant lively poses, common and Latin names printed below in small engraved capitals, wide cream margins with a plate number, gentle age toning of heavy rag paper.',
  "Tavola ornitologica dell'Ottocento a grandezza naturale: piume minuziose, acquerello, nome latino a piè di pagina; su FLUX.3 klein, solo prompt",
  ['bird illustration', 'illustrazione ornitologica', 'tavola di uccelli', 'stile Audubon']),
 ('img-flux3-klein',
  '👗',
  'Figurino di moda',
  '35s',
  'figure allungate, tessuti',
  '',
  'Fashion design illustration in the manner of a couture atelier sketch: elongated elegant figures about nine heads tall, rapid confident marker and brush strokes, loose gouache and watercolour '
  'washes that suggest fabric folds and drape, fine ink outlines with deliberately unfinished areas, bold accent colours on bright white paper, minimal facial features, small fabric swatches and a '
  'few handwritten notes at the side, dynamic catwalk stance, airy empty background, the chic sophisticated feel of a fashion house sketchbook.',
  'Bozzetto da atelier di moda: figure slanciate, pennarello e acquerello veloci, tessuti suggeriti, fondo bianco; su FLUX.3 klein, solo prompt',
  ['fashion illustration', 'bozzetto di moda', 'illustrazione di moda', 'fashion sketch']),
 ('img-flux3-klein',
  '🗞',
  'Illustrazione editoriale',
  '35s',
  'metafora visiva, colori piatti',
  '',
  'Contemporary editorial illustration for a magazine feature or newspaper opinion page: a conceptual visual metaphor built around one clear idea, simplified geometric figures, a limited palette of '
  'four or five flat colours such as coral, mustard, teal and navy on cream, subtle grainy print texture and digital brush noise, clever use of negative space, flat perspective with surreal shifts '
  'of scale, clean vector-like shapes with a hand-made touch, smart witty composition, calm modern graphic look.',
  "Illustrazione da rivista contemporanea: un'idea visiva chiara, forme semplici, pochi colori piatti con grana; su FLUX.3 klein, solo prompt",
  ['editorial illustration', 'illustrazione da rivista', 'illustrazione concettuale', 'illustrazione per giornale']),
 ('img-flux3-klein',
  '🌲',
  'Fiaba nordica',
  '35s',
  'boschi muschiosi, folklore',
  '',
  'Scandinavian fairy-tale book illustration from the early twentieth century: watercolour and ink on textured paper, muted earthy palette of moss green, peat brown, slate grey, birch white and '
  'faded gold, settings that lean toward misty pine forests and mossy boulders, soft diffuse northern light, delicate pen outlines with gentle washes, huge contrasts of scale between ancient beings '
  'and small figures, hushed folklore atmosphere of melancholy wonder, an aged book plate with faint foxing and a thin printed border.',
  'Illustrazione da libro di fiabe scandinavo di inizio Novecento: acquerello in toni di muschio, luce nordica nebbiosa; su FLUX.3 klein, solo prompt',
  ['fiaba scandinava', 'Scandinavian fairy tale', 'folklore nordico illustrato', 'stile John Bauer']),
 ('img-flux3-klein',
  '🎞',
  'Cartone anni 30',
  '35s',
  'arti di gomma, bianco e nero',
  '',
  'Black-and-white animated cartoon frame from the early 1930s: rubber-hose characters with bendy boneless limbs, white gloves, pie-cut eyes and wide grins, bouncy squash-and-stretch poses, thick '
  'inked outlines, flat grey tones, hand-painted watercolour backgrounds in soft greys, visible film grain, dust specks, scratches and a soft flickering vignette, slightly unsteady gate weave, '
  'everything seeming to bounce in time with jazz music, surreal cheerful mischief, a 4:3 frame with rounded corners.',
  'Fotogramma di cartone animato anni 30: personaggi con braccia di gomma e guanti bianchi, grana e graffi di pellicola; su FLUX.3 klein, solo prompt',
  ['rubber hose', 'rubber hose cartoon', 'cartone in bianco e nero anni 30', 'cartoni anni 30']),
 ('img-flux3-klein',
  '🛋',
  'Animazione anni 50',
  '35s',
  'forme geometriche, colori sfalsati',
  '',
  'Mid-century modern animation frame from the 1950s: limited-animation graphic style with flat stylised characters built from geometric shapes, angular heads and thin legs, loose offset colour '
  'fills that slip outside the black outlines, textured background paintings made with dry brush and sponge, bold flat palette of turquoise, mustard yellow, coral orange and olive green, boomerang '
  'and starburst motifs, slanted architecture and stylised lollipop trees, playful jazzy modernist design, clean cel surface with slight print grain.',
  'Animazione modernista anni 50: personaggi geometrici, colori fuori contorno, fondali a spugna, turchese e senape; su FLUX.3 klein, solo prompt',
  ['mid-century animation', 'animazione modernista anni 50', 'cartoni anni 50', 'limited animation']),
 ('img-flux3-klein',
  '✂',
  'Animazione a ritagli',
  '35s',
  'carta ritagliata, snodi',
  '',
  'Cutout stop-motion animation frame: flat characters and scenery made of hand-cut paper, cardboard and fabric, arranged on several stacked glass planes, visible scissor edges and slight deckled '
  'tears, jointed limbs held together with tiny metal brads, soft shadows cast between the layers, textures of construction paper, newsprint and kraft card in warm ochre, brick red, teal and black, '
  'simple frontal staging like a puppet theatre, a handmade slightly jerky feel, warm tabletop studio lighting.',
  'Fotogramma di animazione a passo uno con ritagli di carta: figure snodate, bordi a forbice, strati e ombre; su FLUX.3 klein, solo prompt',
  ['cutout animation', 'stop motion di carta', 'cut-out animation', 'animazione con ritagli']),
 ('img-flux3-klein',
  '🗿',
  'Render in argilla',
  '35s',
  'grigio opaco, solo forme',
  '',
  'Clay render 3D image as used for modelling previews: every surface in one uniform matte light grey or warm off-white material, only form and shading carry the image, soft global illumination with '
  'gentle ambient occlusion darkening the creases, a large soft area light from above, smooth subtle shadows on an infinite seamless backdrop, crisp clean geometry and readable silhouettes, calm '
  'sculptural quality, the look of an architectural or character model before texturing, quiet monochrome studio render.',
  'Render 3D senza texture: tutto in un materiale grigio opaco, luce morbida e occlusione ambientale, solo forme; su FLUX.3 klein, solo prompt',
  ['clay render', 'render in grigio', 'rendering argilla', 'untextured render']),
 ('img-flux3-klein',
  '🧸',
  'Giocattolo in vinile',
  '35s',
  'figura da collezione, lucido',
  '',
  'Designer vinyl toy product photograph: a chunky collectible figure with simplified rounded forms, oversized head and small body, smooth glossy or satin soft-vinyl surface with subtle mould seams, '
  'flat bold paint applications in saturated candy red, teal and sunflower yellow, tiny printed details and graphic patterns, standing on a pastel seamless background, soft studio lighting with '
  'crisp reflections and a gentle contact shadow, shallow depth of field, playful urban art collectible aesthetic.',
  "Foto di giocattolo d'autore in vinile: forme tonde e semplici, colori pieni lucidi, fondale pastello da studio; su FLUX.3 klein, solo prompt",
  ['vinyl toy', 'designer toy', 'art toy', 'figura in vinile']),
 ('img-flux3-klein',
  '🔺',
  'Low poly',
  '35s',
  'sfaccettature, triangoli',
  '',
  'Low poly 3D render: every form built from a small number of large flat triangular facets, each face filled with a single solid shade, sharp polygon edges clearly visible, faceted steps of colour '
  'across curved surfaces, bright clean palette of teal, coral, sand and violet, simple directional sunlight with flat shading and soft ambient shadows, minimal geometric landscape elements, '
  'untextured clean digital look, crisp uncluttered clarity, calm stylised modern indie game art.',
  'Render 3D a pochi poligoni: superfici a triangoli piatti, ognuno di un solo colore, toni puliti e luce semplice; su FLUX.3 klein, solo prompt',
  ['low poly', 'lowpoly', 'grafica low poly', '3D poligonale']),
 ('img-flux3-klein',
  '🧊',
  'Voxel',
  '35s',
  'cubetti, blocchi',
  '',
  'Voxel art 3D render: the whole scene built from small uniform cubes on a strict grid, stepped blocky silhouettes and staircase curves, each cube a flat solid colour, warm bright palette of grass '
  'green, earth brown, sky blue and stone grey, soft global illumination with ambient occlusion in the corners between cubes, gentle tilt-shift depth of field, three-quarter view of a compact chunk '
  'of world floating like a diorama, crisp toy-like charm, clean digital finish.',
  'Scena 3D fatta di cubetti tutti uguali: sagome a gradini, colori pieni, luce morbida, aspetto da modellino; su FLUX.3 klein, solo prompt',
  ['voxel art', 'arte voxel', 'grafica a cubetti', '3D a cubetti']),
 ('img-flux3-klein',
  '📐',
  'Isometrico',
  '35s',
  'proiezione isometrica, ordinato',
  '',
  'Isometric vector illustration: everything drawn in true isometric projection at thirty degrees, parallel lines and equal-scale axes with no vanishing point, a cutaway block or room seen from '
  'above at an angle, clean shapes with crisp edges, flat shading with three tones per object for top, left and right faces, fresh palette of mint, lavender, warm grey and peach, many tiny tidy '
  'details, soft drop shadows, plain light background, neat infographic clarity.',
  'Illustrazione in proiezione isometrica: linee parallele senza prospettiva, scena a blocco, colori piatti a tre toni; su FLUX.3 klein, solo prompt',
  ['isometric', 'isometric illustration', 'vista isometrica', 'illustrazione isometrica']),
 ('img-flux3-klein',
  '🎮',
  'Cel shading',
  '35s',
  'ombre nette, contorni neri',
  '',
  'Cel-shaded 3D render in toon style: three-dimensional models lit with hard two-tone shading, a lit side and one crisp shadow band, thick black ink outlines around silhouettes and inner edges, '
  'bright saturated flat colours, small sharp specular highlights, a simple painted sky with soft stylised clouds, a clean graphic look that mixes real 3D depth with hand-drawn animation, crisp '
  'anti-aliased edges, sunny lively adventure game atmosphere.',
  '3D con resa da cartone animato: ombre a due toni nette, contorni neri spessi, colori pieni saturi; su FLUX.3 klein, solo prompt',
  ['cel shading', 'cel-shaded', 'toon shading', 'stile cel shaded']),
 ('img-flux3-klein',
  '💿',
  '3D anni 90',
  '35s',
  'texture sgranate, poligoni',
  '',
  'Late-1990s early 3D computer graphics: low-resolution blurry textures stretched over simple polygonal models, jagged aliased edges, flat vertex lighting and hard dark shading, slightly warped '
  'wobbling texture perspective, distance fog fading far geometry into a solid colour, limited dithered colour depth with visible banding, glossy chrome and plastic materials, saturated teal and '
  'purple tones, the look of a period console game or a CD-ROM pre-rendered scene at 640 by 480 pixels.',
  'Grafica 3D di fine anni 90: pochi poligoni, texture sgranate, bordi seghettati, nebbia e colori a bande; su FLUX.3 klein, solo prompt',
  ['grafica 3D anni 90', 'retro 3D', 'primo 3D', '90s 3D graphics']),
 ('img-flux3-klein',
  '👾',
  'Grafica 8 bit',
  '35s',
  'pochi colori, sprite',
  '',
  '8-bit video game screen from the mid-1980s home console era: tiny low-resolution sprites made of hard square pixels, a strict limited palette with only three colours per sprite, flat solid fills '
  'with black outlines, tile-based backgrounds repeated on a grid, crude checkerboard dithering instead of gradients, chunky pixel lettering in a score bar at the top, bright primary colours on a '
  'flat sky-blue or black background, crisp nearest-neighbour scaling, nostalgic arcade charm.',
  'Schermata di videogioco a 8 bit: sprite minuscoli, tavolozza ridottissima, sfondi a mattonelle, punteggio in alto; su FLUX.3 klein, solo prompt',
  ['8-bit', '8 bit', 'grafica a 8 bit', 'retro gaming 8 bit']),
 ('img-flux3-klein',
  '📱',
  'Icona 3D',
  '35s',
  'forme morbide, lucido',
  '',
  'Glossy 3D app icon render: one simplified object with soft rounded chunky forms, smooth plastic and frosted glass materials, subtle subsurface glow, vivid gradients from violet to blue or orange '
  'to pink, soft studio lighting with a big diffuse highlight and gentle reflections, clean floating composition centred on a plain pastel or gradient background, a soft contact shadow, minimal '
  'details, polished modern interface aesthetic, crisp high-resolution finish.',
  'Icona 3D moderna: un oggetto semplificato in plastica lucida e vetro smerigliato, sfumature vivaci, fondo pastello; su FLUX.3 klein, solo prompt',
  ['3D icon', 'icona tridimensionale', 'app icon 3D', 'emoji 3D']),
 ('img-flux3-klein',
  '🍓',
  'Kawaii',
  '35s',
  'faccine, colori tenui, dolce',
  '',
  'Japanese kawaii character design: everything turned cute with tiny dot eyes, small blush ovals and a simple smile, even on objects and food, soft rounded blob shapes, thick even outlines in warm '
  'brown or dark plum, pastel palette of strawberry pink, cream, mint and lilac, small stars, hearts and sparkles scattered around, flat colours with a gentle highlight, sticker-like clean edges, '
  'playful stationery and mascot look, sweet cheerful mood on a light patterned background.',
  'Grafica kawaii giapponese: tutto diventa tenero con faccine a puntino, forme morbide e pastelli da cartoleria; su FLUX.3 klein, solo prompt',
  ['kawaii', 'stile kawaii', 'cute giapponese', 'carino giapponese']),
 ('img-flux3-klein',
  '🧱',
  'Mattoncini',
  '35s',
  'mattoncini a incastro',
  '',
  'Photograph of a scene built entirely from plastic interlocking toy bricks: glossy bricks with round studs on top, visible seams between pieces, blocky stepped shapes, small minifigures with '
  'cylindrical heads, simple printed smiles and claw hands, saturated primary red, yellow, blue and green with white and grey, crisp macro photography with shallow depth of field, soft studio light '
  'and small reflections on the plastic, tabletop toy scale, playful construction-set charm.',
  'Scena costruita con mattoncini di plastica a incastro: bottoncini sopra, colori primari, omini gialli, macro; su FLUX.3 klein, solo prompt',
  ['toy bricks', 'mattoncini da costruzione', 'costruzioni a mattoncini', 'brick toy']),
 ('img-flux3-klein',
  '📄',
  'Carta ritagliata a strati',
  '35s',
  'strati, profondità, ombre',
  '',
  'Layered paper-cut artwork photographed inside a shallow shadow box: many stacked sheets of coloured card cut with a craft knife into smooth flowing shapes, each layer raised on foam spacers so it '
  'casts a soft drop shadow on the one beneath. Graduated palette from pale cream and mint in front to deep teal and navy at the back, crisp clean edges with tiny fibre roughness, matte paper '
  'texture, gentle overhead studio light raking across the layers, a strong sense of depth like a theatre set, tidy and handcrafted.',
  'Fogli di cartoncino colorato tagliati e sovrapposti a strati, con ombre morbide e profondità; su FLUX.3 klein, solo prompt',
  ['layered paper cut', 'paper cut art', 'carta a strati', 'carta intagliata a strati']),
 ('img-flux3-klein',
  '✂️',
  'Silhouette di carta',
  '35s',
  'nero pieno, profilo',
  '',
  'Traditional paper silhouette cut from a single sheet of black paper with fine scissors and mounted on a plain ivory background: everything rendered as solid flat black shapes with no interior '
  'shading, outlines in strict profile, delicate lacy details such as thin grass blades, filigree tendrils and tiny cut-out openings for eyes and windows, symmetrical folk ornament borders, crisp '
  'edges with a faint relief shadow on the backing card. Nineteenth-century European scherenschnitte and shadow-theatre tradition, elegant, graphic and quiet.',
  'Sagome nere ritagliate con le forbici da un solo foglio, in profilo, con dettagli a merletto; su FLUX.3 klein, solo prompt',
  ['scherenschnitte', 'paper silhouette', 'silhouette ritagliata', 'sagoma di carta nera']),
 ('img-flux3-klein',
  '🦢',
  'Origami',
  '35s',
  'pieghe, sfaccettature',
  '',
  'Origami paper-folding sculpture photographed on a seamless light grey backdrop: every form built from folded square sheets of thin washi paper, sharp creases, crisp angular facets and pleats, '
  'mountain and valley folds catching light and shadow in clean geometric planes, no glue or cuts visible. Solid colours such as vermilion red, indigo, mustard yellow and white, some sheets with '
  'subtle fibre speckles or printed patterns, soft diffused daylight from the side, shallow depth of field, minimal Japanese craft aesthetic, precise and delicate.',
  'Tutto fatto di fogli di carta piegati, con pieghe nette e sfaccettature geometriche; su FLUX.3 klein, solo prompt',
  ['origami', 'paper folding', 'carta piegata', 'arte origami']),
 ('img-flux3-klein',
  '🌀',
  'Quilling',
  '35s',
  'strisce arrotolate, spirali',
  '',
  'Paper quilling artwork seen from slightly above: narrow strips of coloured paper rolled into tight coils, loose teardrops, scrolls and marquise shapes, glued edge-on to a white card base so that '
  'the edges form raised outlines and filled textures. Bright candy palette of coral pink, turquoise, lemon yellow, lime green and lilac, the spiral lines of each coil clearly visible, curled '
  'tendrils and swirling ornaments filling the space, soft side light casting tiny shadows between the strips, macro photograph with crisp detail, cheerful handmade feel.',
  'Strisce di carta colorata arrotolate in spirali e gocce, incollate di taglio su un cartoncino; su FLUX.3 klein, solo prompt',
  ['quilling', 'paper quilling', 'carta arrotolata', 'filigrana di carta']),
 ('img-flux3-klein',
  '🧸',
  'Feltro ad ago',
  '35s',
  'lana, morbido, peloso',
  '',
  'Needle-felted wool figure photographed with a macro lens: soft sculptural forms built from compressed carded wool roving, fuzzy surface with stray fibres and a fine halo of fluff around the '
  'edges, rounded chubby proportions, tiny black bead eyes, simplified features shaped by the felting needle. Muted natural wool colours such as oatmeal, heather grey, moss green, rust and dusty '
  'pink, slight colour blending where fibres mix, warm window light, shallow depth of field against a blurred linen and wooden table background, cosy handmade charm.',
  "Figurine di lana cardata infeltrita con l'ago, morbide e pelose, con occhietti di perlina; su FLUX.3 klein, solo prompt",
  ['needle felting', 'needle felted', 'feltro', 'lana infeltrita', 'pupazzo di feltro']),
 ('img-flux3-klein',
  '🧶',
  'Lavoro a maglia',
  '35s',
  'maglia, filato, punti',
  '',
  'Hand-knitted wool textile art photographed in close-up: everything made of chunky knitted yarn in stockinette stitch, rows of small V-shaped loops clearly visible, cable twists and ribbing, '
  'colourwork patterns knitted in like a Nordic jumper with small repeating snowflake and diamond motifs. Warm palette of cream, cranberry red, forest green, mustard and navy, soft fuzzy fibres with '
  'a slight halo, puffy stuffed shapes where forms become three-dimensional, gentle diffuse daylight, cosy winter atmosphere, shallow depth of field.',
  'Tutto lavorato a maglia in lana grossa, con punti a V, trecce e motivi jacquard; su FLUX.3 klein, solo prompt',
  ['knitted', 'knitting', 'fatto a maglia', 'lavorato a maglia', 'maglia di lana']),
 ('img-flux3-klein',
  '🪡',
  'Punto croce',
  '35s',
  'crocette, griglia, ricamo',
  '',
  'Counted cross-stitch embroidery on white Aida cloth, photographed flat: the whole image made of tiny X-shaped stitches in stranded cotton thread placed on a regular square grid, so shapes have '
  'stepped pixel-like edges, a few backstitched outlines in dark brown, the open weave of the fabric showing between the stitches. Limited folk palette of madder red, cobalt blue, leaf green, golden '
  'yellow and black, a decorative border of small geometric motifs, slight sheen of the thread, soft even light, homely sampler charm.',
  'Ricamo a punto croce su tela Aida: piccole x di cotone su una griglia, bordi a scalini; su FLUX.3 klein, solo prompt',
  ['cross stitch', 'cross-stitch', 'ricamo a punto croce', 'punto a croce']),
 ('img-flux3-klein',
  '🧵',
  'Patchwork',
  '35s',
  'toppe, stoffe, cuciture',
  '',
  'Patchwork quilt made of sewn fabric pieces, photographed flat from above: the image composed of geometric patches of cotton prints, calico florals, gingham checks, polka dots and plain solids, '
  'joined by visible seams and crossed by lines of running-stitch hand quilting that puff up the padded surface. Warm country palette of faded red, indigo, mustard yellow, sage green and cream, '
  'appliqué shapes with turned-under edges, slightly irregular piecing, soft daylight showing the fabric weave and gentle wrinkles, American folk craft tradition.',
  'Coperta trapuntata fatta di toppe di stoffe stampate, cuciture visibili e impunture; su FLUX.3 klein, solo prompt',
  ['patchwork', 'quilt', 'trapunta patchwork', 'patchwork quilt']),
 ('img-flux3-klein',
  '🗿',
  'Statua di marmo',
  '35s',
  'marmo bianco, scultura classica',
  '',
  'Classical sculpture carved in white Carrara marble, photographed in a museum: smooth polished stone with subtle grey veining, delicate translucency where light passes through thin edges, crisp '
  'chisel-carved details, flowing drapery and idealised forms in the manner of Greek and Neoclassical statuary, blank eyes without pupils, everything including clothing and hair turned to stone. '
  'Soft directional light from a high window, deep shadows in the folds, a dark neutral background, monumental calm, a nearly monochrome image with a warm ivory tint.',
  'Tutto scolpito in marmo bianco levigato, con panneggi e luce da museo; su FLUX.3 klein, solo prompt',
  ['marble statue', 'marble sculpture', 'scultura in marmo', 'statua marmorea', 'di marmo']),
 ('img-flux3-klein',
  '🥉',
  'Bronzo',
  '35s',
  'metallo fuso, patina',
  '',
  'Cast bronze sculpture photographed against a dark backdrop: lost-wax casting with a rich patina of deep chocolate brown, verdigris green settled in the recesses and golden polished highlights '
  'where the metal has been rubbed bright, the surface still showing the modelled clay touches and tool marks of the sculptor, slightly rough texture, heavy solid forms standing on a stone plinth. '
  'Warm spotlighting creating specular glints and strong shadows, foundry tradition from the Renaissance to the early twentieth century, timeless monumental feel.',
  'Scultura in bronzo fuso con patina bruna e verderame, lucida dove il metallo è consumato; su FLUX.3 klein, solo prompt',
  ['bronze sculpture', 'bronze statue', 'statua di bronzo', 'scultura in bronzo']),
 ('img-flux3-klein',
  '🏺',
  'Porcellana bianca e blu',
  '35s',
  'blu cobalto, smalto',
  '',
  'Blue-and-white porcelain decoration painted in cobalt underglaze on a glossy white glazed body, in the tradition of Ming dynasty and Delft ware: all forms rendered in shades of a single deep '
  'cobalt blue, from pale washes to fine brush outlines, with ornamental borders of scrolling lotus, waves and key patterns. The image appears painted on the curved surface of a plate or vase, with '
  'a bright glaze reflection, subtle crazing and soft pooling of the blue, a cool clean palette and elegant calligraphic brushwork.',
  'Decoro dipinto in blu cobalto sotto vetrina su porcellana bianca lucida, come vasi Ming e Delft; su FLUX.3 klein, solo prompt',
  ['blue and white porcelain', 'porcellana Ming', 'ceramica di Delft', 'Delft blue', 'bianco e blu']),
 ('img-flux3-klein',
  '🍽️',
  'Maiolica',
  '35s',
  'ceramica dipinta, colori vivi',
  '',
  'Italian Renaissance maiolica painted on tin-glazed earthenware, as in the workshops of Deruta, Faenza and Urbino: opaque milky white glaze decorated in high-fire colours of cobalt blue, copper '
  'green, antimony yellow, ochre orange and manganese purple-brown, bold brushwork outlines, grotesque ornaments, scrolling acanthus and medallions around the scene, istoriato narrative painting '
  'filling the whole plate. Glossy slightly uneven surface with tiny pinholes and a chipped rim, bright cheerful colour, sixteenth-century Italian decorative art.',
  'Ceramica rinascimentale italiana con smalto bianco e colori vivaci, grottesche e cornici; su FLUX.3 klein, solo prompt',
  ['maiolica', 'majolica', 'ceramica di Deruta', 'ceramica di Faenza', 'istoriato']),
 ('img-flux3-klein',
  '💠',
  'Terracotta robbiana',
  '35s',
  'bianco su azzurro, ghirlande',
  '',
  'Glazed terracotta relief in the style of the Della Robbia workshop in fifteenth-century Florence: forms modelled in high relief and covered in glossy opaque white tin glaze, set against a smooth '
  'background of intense light blue, framed by a garland of fruit, lemons, pine cones and leaves glazed in yellow, green and purple. Round tondo or lunette composition, serene idealised modelling '
  'catching soft light, slightly crazed glaze, set into the stone architecture of a church facade, calm devotional Renaissance elegance.',
  'Rilievo in terracotta invetriata bianca su fondo azzurro, con ghirlande di frutta, come i Della Robbia; su FLUX.3 klein, solo prompt',
  ['Della Robbia', 'terracotta invetriata', 'robbiana', 'glazed terracotta']),
 ('img-flux3-klein',
  '🪵',
  'Tarsia lignea',
  '35s',
  'legni intarsiati, prospettiva',
  '',
  'Italian Renaissance intarsia, a picture made of inlaid wood veneers fitted together like a puzzle: different natural woods such as walnut, maple, pear, boxwood, ebony and greenish stained poplar '
  "provide the colours, with visible grain direction and fine joints between the pieces. Precise linear perspective with geometric solids, half-open cupboard doors and trompe-l'oeil depth, shading "
  'made by scorching pieces in hot sand, warm honey and brown palette, satin waxed surface, like the choir stalls of a fifteenth-century church.',
  'Immagine composta di legni di colori diversi intarsiati, con prospettiva rinascimentale; su FLUX.3 klein, solo prompt',
  ['intarsia', 'intarsio', 'tarsia', 'intarsio in legno', 'marquetry']),
 ('img-flux3-klein',
  '💎',
  'Pietre dure',
  '35s',
  'pietre intarsiate, lucido',
  '',
  'Florentine pietre dure, commesso inlay of polished semi-precious stones set into a black marble ground: each shape cut from a single piece of lapis lazuli, malachite, jasper, agate, chalcedony, '
  'coral or alabaster, using the natural veins and colour gradients of the stone as shading, hairline joints almost invisible, glossy mirror-polished surface reflecting the light. Rich jewel palette '
  'against deep black, naturalistic forms framed by delicate scrolling borders, the luxury of a seventeenth-century grand-ducal workshop tabletop.',
  'Commesso fiorentino di pietre dure lucidate su marmo nero, colori dati dalle venature della pietra; su FLUX.3 klein, solo prompt',
  ['pietra dura', 'commesso fiorentino', 'commesso di pietre dure', 'Florentine mosaic']),
 ('img-flux3-klein',
  '🫧',
  'Vetro di Murano',
  '35s',
  'vetro soffiato, trasparenze',
  '',
  'Venetian Murano glass sculpture, hand-blown and hot-sculpted, photographed on a dark background: translucent glowing glass in vivid ruby red, cobalt blue, amber and emerald, with millefiori '
  'murrine patterns, fine white lattimo filigree threads, swirls of gold aventurine flecks and small trapped air bubbles. Smooth glossy surfaces with bright specular reflections, light passing '
  'through the glass and casting coloured caustics on the table, soft rounded fluid forms frozen from molten glass, luxurious artisan craft.',
  'Tutto in vetro soffiato veneziano, trasparente e colorato, con murrine, filigrana e bolle; su FLUX.3 klein, solo prompt',
  ['Murano glass', 'vetro soffiato', 'vetro veneziano', 'murrine', 'Venetian glass']),
 ('img-flux3-klein',
  '🪓',
  'Legno intagliato',
  '35s',
  'intaglio, venature, sgorbia',
  '',
  'Hand-carved wooden sculpture in natural lime wood and walnut, photographed in warm light: forms cut with gouges and chisels, visible faceted tool marks, deep undercut relief, flowing wood grain '
  'following the curves, small cracks and knots. Honey, amber and dark brown tones, oiled satin finish with darker wax in the recesses and lighter worn edges, in the tradition of Alpine folk '
  'woodcarving and Gothic altarpieces, soft side lighting that reveals the depth of the carving, warm and tactile.',
  'Scultura intagliata nel legno con segni di sgorbia, venature e finitura a cera; su FLUX.3 klein, solo prompt',
  ['wood carving', 'carved wood', 'scultura in legno', 'intaglio in legno', 'legno scolpito']),
 ('img-flux3-klein',
  '💡',
  'Insegna al neon',
  '35s',
  'tubi luminosi, linee',
  '',
  'Glowing neon sign made of bent glass tubes mounted on a dark brick wall at night: every shape and outline drawn as a single continuous luminous line of hot pink, electric blue, warm orange and '
  'acid green gas light, with visible metal mounting clips, dark painted connecting segments and thin wires. Soft coloured halo bleeding onto the wall, glowing reflections on the bricks, a few tubes '
  'slightly brighter than others, a minimal line-drawing style, retro roadside diner and bar atmosphere.',
  'Insegna fatta di tubi di vetro al neon piegati, linee luminose colorate su un muro scuro; su FLUX.3 klein, solo prompt',
  ['neon sign', 'insegna luminosa', 'scritta al neon', 'tubi al neon']),
 ('img-flux3-klein',
  '🧊',
  'Scultura di ghiaccio',
  '35s',
  'ghiaccio, trasparenza, gelo',
  '',
  'Carved ice sculpture photographed at night: everything made of clear crystal ice blocks shaped with chainsaws and chisels, smooth melted surfaces mixed with crisp carved facets and chisel '
  'grooves, trapped air bubbles and cloudy white frost veins inside. Lit from below by cold blue and cyan light with a few violet accents, bright refractions and glints along the edges, droplets of '
  'meltwater, frosted base on packed snow, dark background with a faint cold mist, winter festival atmosphere.',
  'Tutto scolpito in blocchi di ghiaccio trasparente, illuminato di blu nella notte; su FLUX.3 klein, solo prompt',
  ['ice sculpture', 'ice carving', 'ghiaccio scolpito', 'statua di ghiaccio']),
 ('img-flux3-klein',
  '🌺',
  'Manifesto liberty italiano',
  '35s',
  'linee floreali, litografia',
  '',
  'Italian Liberty-style advertising poster from around 1900, printed in colour lithography: elegant flowing whiplash lines, stylised floral ornaments and sinuous curling hair and drapery, flat '
  'areas of colour outlined in dark brown, a muted warm palette of ochre, olive green, terracotta, gold and soft rose on cream paper, a decorative frame with hand-drawn Art Nouveau lettering '
  'integrated into the composition. Visible lithographic grain, slight paper ageing, the Belle Epoque optimism of the great Milanese poster printers.',
  'Manifesto pubblicitario Liberty del 1900, litografia con linee sinuose, fiori e scritte decorative; su FLUX.3 klein, solo prompt',
  ['Liberty italiano', 'stile Liberty', 'manifesto Liberty', 'cartellonismo Liberty', 'Italian Liberty poster']),
 ('img-flux3-klein',
  '🇨🇭',
  'Poster svizzero',
  '35s',
  'griglia, tipografia, rigore',
  '',
  'Swiss International Typographic Style poster from the 1950s and 1960s: strict modular grid, asymmetric layout, bold grotesque sans-serif lettering in lowercase set flush left, large areas of '
  'white space, the image reduced to a high-contrast black-and-white photograph or to simple geometric shapes. Limited palette of black, white and one strong accent such as signal red, objective '
  'rational clarity, clean offset print on smooth matte paper, precise alignment, functional modernist design.',
  'Grafica svizzera anni 50–60: griglia rigorosa, caratteri senza grazie, foto in bianco e nero, molto bianco; su FLUX.3 klein, solo prompt',
  ['Swiss style', 'International Typographic Style', 'stile svizzero', 'grafica svizzera']),
 ('img-flux3-klein',
  '🧳',
  'Poster di viaggio retrò',
  '35s',
  'turismo, forme piatte',
  '',
  'Vintage travel poster from the 1930s, printed in colour lithography: bold simplified shapes, flat areas of colour with smooth airbrushed gradients in the sky, strong graphic composition with a '
  'low horizon and dramatic perspective, a large headline in Art Deco sans-serif capitals across the top or bottom. Sunny palette of cerulean blue, warm orange, sand yellow, sea green and cream, '
  'crisp edges, subtle grain and gentle fading of the paper, the golden age of railway and ocean liner tourism advertising.',
  'Manifesto turistico anni 30 in litografia: forme semplici, colori solari, grande titolo; su FLUX.3 klein, solo prompt',
  ['vintage travel poster', 'manifesto turistico', 'poster turistico vintage', 'affiche di viaggio']),
 ('img-flux3-klein',
  '🖌️',
  'Insegna dipinta a mano',
  '35s',
  'lettering, smalto, pennello',
  '',
  'Hand-painted sign lettering made by a traditional sign writer with lettering enamel and long-haired quill brushes on a wooden board: bold decorative letterforms with drop shadows, outlines and '
  'highlights, flourishes, scrolls and pointing hands, a mix of script, serif and block capitals. Glossy enamel in red, cream, black and deep green with gold leaf accents, visible brush strokes and '
  'slight irregularities, weathered paint with fine cracks, the early twentieth-century shopfront and fairground tradition.',
  "Scritte dipinte a pennello su legno da un insegnista, con ombre, filetti e foglia d'oro; su FLUX.3 klein, solo prompt",
  ['hand-painted sign', 'sign painting', 'insegna a pennello', 'lettering a mano', 'insegnista']),
 ('img-flux3-klein',
  '🏷️',
  'Etichetta vintage',
  '35s',
  'cornici ornate, cromolitografia',
  '',
  'Vintage product label from around 1900, printed in chromolithography: an ornate frame of scrolls, laurel, ribbons and medallions, engraved fine-line borders, a central illustration inside an oval '
  'cartouche, lettering in mixed Victorian typefaces on curved banners. Rich muted colours of burgundy, forest green, gold, cream and dark navy, embossed gold foil details, worn paper with faded '
  'ink, small scuffs and torn edges, like a cigar box, perfume or fruit crate label, nostalgic apothecary charm.',
  'Etichetta di fine Ottocento in cromolitografia, con cornici ornate, nastri, medaglie e oro; su FLUX.3 klein, solo prompt',
  ['vintage label', 'etichetta antica', "etichetta d'epoca", 'etichetta retrò']),
 ('img-flux3-klein',
  '🔷',
  'Grafica vettoriale piatta',
  '35s',
  'forme piatte, colori pieni',
  '',
  'Flat vector illustration made in a digital design program: clean geometric shapes with crisp edges and no outlines, solid colour fills, simplified forms with no texture, minimal shading made of a '
  'single darker or lighter flat tone, long subtle shadows at a 45 degree angle. Harmonious modern palette of coral, teal, mustard yellow, soft lavender and navy on a pastel background, balanced '
  'spacing and generous negative space, the friendly contemporary style of corporate websites, apps and editorial infographics.',
  'Illustrazione vettoriale moderna: forme geometriche semplici, colori pieni, niente contorni; su FLUX.3 klein, solo prompt',
  ['flat design', 'flat vector', 'illustrazione vettoriale', 'grafica flat', 'vettoriale piatto']),
 ('img-flux3-klein',
  '🏷',
  'Adesivo',
  '35s',
  'bordo bianco, vinile lucido',
  '',
  'Die-cut vinyl sticker design: a bold cartoon-style graphic with thick clean dark outlines and a wide white border that follows the silhouette, glossy laminated surface with a soft light '
  'reflection across it, bright saturated flat colours with simple cel shading and small white highlights, playful chunky proportions. The sticker lies on a plain neutral surface with a subtle drop '
  'shadow and one slightly peeled corner, crisp print quality with sharp edges, the cute look of merchandise sold at a comic fair.',
  'Adesivo fustellato in vinile lucido, con contorni spessi e il bordo bianco attorno alla sagoma; su FLUX.3 klein, solo prompt',
  ['sticker', 'die-cut sticker', 'sticker design', 'adesivo fustellato']),
 ('img-flux3-klein',
  '🔺',
  'Memphis design',
  '35s',
  'forme pop, motivi a contrasto',
  '',
  'Memphis design graphic from 1980s Milan: playful postmodern collage of geometric shapes, squiggles, zigzags, confetti dots, terrazzo speckles and black-and-white grid patterns, bold primary and '
  'pastel colours such as hot pink, turquoise, canary yellow, mint and cobalt, flat solid fills with thick black outlines, deliberately clashing patterns side by side, forms built from cones, '
  'spheres and cylinders, plastic laminate surfaces, flat even lighting, an irreverent and joyful mood.',
  'Design Memphis anni 80: forme geometriche giocose, zigzag, puntini e colori accesi in contrasto; su FLUX.3 klein, solo prompt',
  ['Memphis', 'Memphis Milano', 'stile Memphis', 'Memphis Group', 'design anni 80']),
 ('img-flux3-klein',
  '🌅',
  'Aerografo anni 80',
  '35s',
  'sfumature, cromature',
  '',
  '1980s airbrush illustration painted on illustration board: ultra-smooth gradients, glossy chrome reflections with a sharp mirrored horizon line, star-shaped sparkles and soft glows on every '
  'highlight, hyper-polished surfaces with a flawless satin finish. Sunset palette of magenta, purple, electric blue, peach and orange blended seamlessly, masked hard edges next to soft sprayed '
  'fades, a slight overspray haze and fine speckle of paint particles seen up close, the glamorous slick look of retro record sleeves and advertising.',
  "Illustrazione all'aerografo anni 80: sfumature perfette, cromature lucide, bagliori e tramonti; su FLUX.3 klein, solo prompt",
  ['airbrush', 'airbrush anni 80', '80s airbrush', 'illustrazione ad aerografo']),
 ('img-flux3-klein',
  '📐',
  'Disegno tecnico',
  '35s',
  'proiezioni, quote, china',
  '',
  'Technical drawing on a drafting board: precise ink lines of uniform and varied weights drawn with technical pens, rulers and French curves on white vellum, orthographic front, side and section '
  'views, exploded and isometric projections, dimension lines with arrows, centre lines, hatching for cut surfaces, small hand-lettered annotations and a title block in the corner. Monochrome black '
  'ink on off-white paper with a faint grid, mechanical engineering precision, the atmosphere of a mid-twentieth-century drafting office.',
  'Tavola di disegno tecnico a china: viste ortogonali, sezioni, esplosi, quote e cartiglio; su FLUX.3 klein, solo prompt',
  ['technical drawing', 'disegno meccanico', 'tavola tecnica', 'disegno ingegneristico', 'engineering drawing']),
 ('img-flux3-klein',
  '🗺️',
  'Mappa antica',
  '35s',
  'cartografia, pergamena',
  '',
  'Antique hand-coloured map engraved on copper in the seventeenth century: finely hatched coastlines, hills drawn as small shaded mounds, tiny trees and towns, a compass rose with radiating rhumb '
  'lines, an ornate cartouche with scrolls and lettering in Latin italic script, sea monsters and sailing ships decorating the oceans. Soft watercolour washes of faded green, ochre, rose and blue '
  'over sepia ink, aged parchment-coloured paper with foxing, creases and worn edges, the atmosphere of the Age of Exploration.',
  'Carta geografica del Seicento incisa e acquerellata, con rosa dei venti, cartigli e mostri marini; su FLUX.3 klein, solo prompt',
  ['antique map', 'old map', 'carta geografica antica', 'mappa del Seicento', 'cartografia antica']),
 ('img-flux3-klein',
  '⚓',
  'Tatuaggio old school',
  '35s',
  'contorni spessi, colori pieni',
  '',
  'American traditional tattoo flash: bold black outlines of thick even weight, simple solid black whip shading, a limited saturated palette of red, green, yellow and black with skin-tone fills, '
  'iconic flat graphic shapes, banners and ribbons with lettering, small stars and sparkles around the design. Painted in watercolour and ink on a sheet of flash paper, slightly yellowed, with '
  'pinholes and faded edges, the sailor-era tattoo parlour tradition of the 1940s.',
  'Flash da tatuatore americano tradizionale: contorni neri spessi, rosso, verde e giallo pieni, nastri; su FLUX.3 klein, solo prompt',
  ['old school tattoo', 'American traditional tattoo', 'tattoo flash', 'tatuaggio tradizionale', 'tattoo old school']),
 ('img-flux3-klein',
  '🎷',
  'Copertina jazz anni 50',
  '35s',
  'foto virata, tipografia',
  '',
  '1950s modern jazz record sleeve design: a high-contrast black-and-white photograph with strong grain, cropped tightly and tinted with a single bold colour such as blue, orange or mustard, large '
  'blocky sans-serif lettering, an asymmetric layout with blocks of flat colour, cool hard-bop sophistication. Visible halftone dots and slightly off-register printing on cardboard, worn ring-wear '
  'on the square sleeve, a smoky late-night club atmosphere, the modernist graphic design of that era.',
  'Copertina di disco jazz anni 50: foto sgranata virata in un colore, grandi scritte, blocchi di colore; su FLUX.3 klein, solo prompt',
  ['jazz album cover', 'copertina jazz', 'hard bop cover', 'copertina di disco jazz', 'jazz record sleeve']),
 ('img-flux3-klein',
  '🍄',
  'Poster psichedelico',
  '35s',
  'colori vibranti, scritte fuse',
  '',
  '1960s psychedelic concert poster, offset printed: swirling melting shapes, vibrating complementary colours such as electric orange against violet and acid green against hot pink, hand-drawn '
  'bubble lettering that warps to fill the space until it is barely readable, flowing Art Nouveau curves, kaleidoscopic patterns and radiating spirals. Dense composition with almost no empty space, '
  'flat saturated inks with slight misregistration, optical vibration between the colours, the atmosphere of the San Francisco counterculture.',
  'Manifesto da concerto anni 60: forme che si sciolgono, colori complementari vibranti, scritte deformate; su FLUX.3 klein, solo prompt',
  ['psychedelic poster', 'psichedelico', 'poster anni 60', 'manifesto psichedelico', 'arte psichedelica']),
 ('img-flux3-klein',
  '🧷',
  'Fanzine punk',
  '35s',
  'fotocopia, collage, caos',
  '',
  'Punk fanzine page from the late 1970s, photocopied in black and white: cut-and-paste collage of torn photographs, ransom-note lettering cut from newspapers, typewriter text and hand-scrawled '
  'marker headlines, safety-pin graphics, high-contrast xerox grain that destroys the mid-tones, smudges, toner speckles and crooked alignment. A single splash of fluorescent pink or yellow spot '
  'colour, staples and folded cheap paper, raw do-it-yourself energy of a self-published underground scene, rough and aggressive.',
  'Pagina di fanzine punk fine anni 70: collage fotocopiato, lettere ritagliate, scritte a pennarello; su FLUX.3 klein, solo prompt',
  ['punk zine', 'fanzine', 'punk fanzine', 'collage punk', 'estetica DIY']),
 ('img-flux3-klein',
  '🎬',
  'Locandina dipinta',
  '35s',
  'pittura, titolo, cinema',
  '',
  'Painted movie poster from the 1960s and 1970s, gouache and oil on illustration board: dramatic painterly realism, one large central image with several smaller vignettes collaged around it, '
  'expressive visible brushwork, saturated warm tones against deep blue and red backgrounds, strong rim light and theatrical lighting, a bold title in large lettering with a block of credits at the '
  'bottom. Printed on thin paper with fold creases and faded colour, the style of Italian cinema hoardings.',
  'Locandina cinematografica dipinta anni 60–70: realismo pittorico, scene affiancate, titolo grande; su FLUX.3 klein, solo prompt',
  ['painted movie poster', 'locandina cinematografica', 'manifesto di film dipinto', 'locandina anni 70']),
 ('img-flux3-klein',
  '⭕',
  'Logo piatto',
  '35s',
  'simbolo, spazio negativo',
  '',
  'Minimal flat logo mark design: a single simple symbol built from a few geometric shapes, clean vector edges, perfect symmetry or careful balance, solid flat colour in one or two tones, clever use '
  'of negative space, no gradients or textures, centred on a plain white background with generous margins. Restrained palette such as deep navy with a single bright accent of orange or teal, the '
  'crisp scalable look of a modern brand identity, readable even at very small sizes.',
  'Marchio grafico minimale: un solo simbolo geometrico, colori piatti, uso furbo dello spazio negativo; su FLUX.3 klein, solo prompt',
  ['flat logo', 'logo minimal', 'logotipo', 'logo design', 'logo minimalista']),
 ('img-flux3-klein',
  '🌿',
  'Carta da parati Arts and Crafts',
  '35s',
  'motivo ripetuto, foglie',
  '',
  'Arts and Crafts wallpaper pattern from the 1880s, hand block-printed: a dense seamless repeating design of intertwining acanthus leaves, scrolling stems, willow boughs and flowers, flat stylised '
  'natural forms with crisp outlines, layered so that foreground and background tendrils weave over and under each other. Muted earthy palette of indigo, sage green, olive, madder red and ochre on a '
  'cream ground, slight misregistration and ink texture from carved wooden blocks, medieval-inspired English craftsmanship, every element filling the surface as an all-over pattern.',
  'Carta da parati inglese fine Ottocento stampata a blocchi: tralci, foglie e fiori intrecciati in ripetizione; su FLUX.3 klein, solo prompt',
  ['William Morris', 'stile William Morris', 'Arts and Crafts', 'carta da parati Morris', 'Arts and Crafts wallpaper']),
 ('img-flux3-klein',
  '🌃',
  'Cyberpunk',
  '35s',
  'neon, distopia hi-tech',
  '',
  'Cyberpunk digital matte painting: high-tech dystopian future at night, settings leaning toward dense rain-soaked megacities, layers of glowing holographic signs in kanji and katakana, electric '
  'magenta, cyan and acid green neon reflecting on wet asphalt, deep blue-black shadows, haze and steam, cramped vertical architecture with tangled cables and air ducts, chrome implants and worn '
  'tech details, cinematic anamorphic lens flares, high contrast, gritty grim atmosphere of high tech and low life.',
  "Futuro distopico high-tech: neon magenta e ciano sull'asfalto bagnato, ologrammi, pioggia e cromature; su FLUX.3 klein, solo prompt",
  ['cyberpunk', 'stile cyberpunk', 'cyber punk', 'futuro distopico al neon']),
 ('img-flux3-klein',
  '⚙',
  'Steampunk',
  '35s',
  'ottone, ingranaggi, vapore',
  '',
  'Steampunk Victorian science fiction illustration: polished brass and copper machinery, riveted iron plates, exposed gears, pressure gauges and steam pipes, mahogany and leather details, airships '
  'and clockwork contraptions as recurring motifs, warm sepia, amber and verdigris palette, soft golden gaslight and drifting steam, intricate engraved filigree ornament and etched glass dials, '
  'nineteenth-century industrial elegance mixed with fantastic invention, painterly detailed rendering with a slightly aged varnished look.',
  'Fantascienza vittoriana: ottone e rame, ingranaggi, valvole e vapore, luce a gas dorata e toni seppia; su FLUX.3 klein, solo prompt',
  ['steampunk', 'stile steampunk', 'vittoriano a vapore', 'retrofuturo vittoriano']),
 ('img-flux3-klein',
  '🌱',
  'Solarpunk',
  '35s',
  'futuro verde, ottimista',
  '',
  'Solarpunk eco-futurist illustration: an optimistic sunlit future where lush greenery grows over curved white and timber architecture, solar panels, slender wind turbines and photovoltaic canopies '
  'like stained glass, hanging gardens and vertical farms, organic Art Nouveau inspired lines, palette of leaf green, sky blue, warm gold and terracotta, clear soft daylight with gentle haze, clean '
  'hopeful community atmosphere, detailed painterly digital rendering with a hand-drawn storybook touch.',
  'Futuro ecologico e ottimista: architetture curve coperte di verde, pannelli solari, luce dorata e colori freschi; su FLUX.3 klein, solo prompt',
  ['solarpunk', 'solar punk', 'futuro ecologico', 'eco futurismo']),
 ('img-flux3-klein',
  '🏭',
  'Dieselpunk',
  '35s',
  'acciaio, motori, guerra',
  '',
  'Dieselpunk retro-futurist illustration rooted in the 1930s and 1940s: massive riveted steel machinery, oily diesel engines, heavy armoured vehicles and huge propeller aircraft as typical motifs, '
  'monumental Art Deco and brutalist architecture, gunmetal grey, olive drab, rust orange and soot black palette, smoky skies crossed by searchlight beams, grimy industrial textures, dramatic low '
  'angles like a propaganda poster, painterly concept art rendering with grain, tense wartime atmosphere.',
  "Retrofuturo anni 30-40: macchine d'acciaio rivettate, motori diesel, cieli fumosi, toni ferro e ruggine; su FLUX.3 klein, solo prompt",
  ['dieselpunk', 'diesel punk', 'retrofuturo anni 40', 'stile dieselpunk']),
 ('img-flux3-klein',
  '🐬',
  'Vaporwave',
  '35s',
  'nostalgia digitale, pastello',
  '',
  'Vaporwave digital collage aesthetic steeped in early internet and 1990s computer nostalgia: pastel pink, lavender, teal and baby blue gradients, a glossy checkerboard floor receding toward a pink '
  'sunset grid, classical marble busts and palm trees as recurring props, old operating-system windows, glitch artifacts and VHS scan lines, Japanese katakana text, low-resolution 3D shapes and '
  'chrome spheres, flat compositing with a soft glow, dreamy ironic surreal mood.',
  'Estetica vaporwave: collage digitale anni 90, rosa e azzurri pastello, busti di marmo, palme, griglie e glitch; su FLUX.3 klein, solo prompt',
  ['vaporwave', 'vapor wave', 'estetica vaporwave', 'aesthetic anni 90']),
 ('img-flux3-klein',
  '🌅',
  'Synthwave',
  '35s',
  'neon anni 80, griglia',
  '',
  'Synthwave retro 1980s digital artwork: a glowing neon wireframe grid stretching to the horizon, a huge striped setting sun in orange and hot pink, deep purple and midnight blue night sky dotted '
  'with stars, chrome reflections, magenta and cyan rim lights and laser lines, light fog and bloom glow, sports-car and palm-tree silhouettes as typical motifs, airbrushed gradients, sleek '
  'retro-futuristic outrun mood, high contrast, cinematic widescreen composition.',
  'Retrofuturo anni 80 al neon: griglia luminosa, sole a strisce, viola e rosa shocking, cromature e bagliori; su FLUX.3 klein, solo prompt',
  ['synthwave', 'outrun', 'retrowave', 'neon anni 80']),
 ('img-flux3-klein',
  '🗡',
  'Fantasy oscuro',
  '35s',
  'cupo, minaccioso',
  '',
  'Dark fantasy oil painting in the tradition of grim heroic fantasy art: heavy painterly brushwork, murky low-key palette of charcoal, bruised purple, dried-blood red and tarnished gold, dramatic '
  'chiaroscuro from a single cold light source, smoke, embers and ash drifting in the air, weathered armour, bone and rusted iron textures, monumental ruined architecture, a sense of ancient curse '
  'and danger, ominous oppressive atmosphere, rough canvas texture with visible underpainting.',
  'Fantasy cupo a olio: tavolozza scura di grigi, viola e rosso secco, luce fredda unica, rovine, cenere e ferro; su FLUX.3 klein, solo prompt',
  ['dark fantasy', 'grimdark', 'fantasy cupo', 'fantasy dark']),
 ('img-flux3-klein',
  '🦇',
  'Horror gotico',
  '35s',
  'candele, castelli, inquietudine',
  '',
  'Gothic horror oil painting in the manner of nineteenth-century romantic illustration: candlelit gloom and cold moonlight falling through tall pointed windows, deep shadows in black, oxblood, '
  'bottle green and silver blue, crumbling stone, cobwebs, heavy velvet drapes and wrought iron, swirling ground fog, high theatrical contrast, glazed oil paint under dark amber varnish with fine '
  'crackle, a heavy gilded-frame museum feel, Victorian melodramatic dread, an elegant yet sinister atmosphere.',
  'Orrore gotico ottocentesco: luce di candela e luna, pietre in rovina, velluti e nebbia, toni neri e rosso sangue; su FLUX.3 klein, solo prompt',
  ['gothic horror', 'gotico vittoriano', 'horror vittoriano', 'orrore gotico']),
 ('img-flux3-klein',
  '🐙',
  'Orrore cosmico',
  '35s',
  'immensità, terrore',
  '',
  'Lovecraftian cosmic horror illustration: vast incomprehensible scale, human-sized elements dwarfed by impossible non-Euclidean geometry, writhing organic forms and tentacular shapes half-hidden '
  'in mist, sickly palette of green-black, deep teal, bruised violet and pale bioluminescent glow, oppressive cloud-heavy skies, dense ink and wash textures with blotted stains and spidery pen '
  'lines, eerie unnatural light rising from below, an overwhelming sense of dread and insignificance, muted grainy painterly finish.',
  'Orrore cosmico lovecraftiano: scale immense, geometrie impossibili, tentacoli nella nebbia, verdi malati e bagliori; su FLUX.3 klein, solo prompt',
  ['cosmic horror', 'lovecraftiano', 'orrore lovecraftiano', 'horror cosmico']),
 ('img-flux3-klein',
  '🚀',
  'Fantascienza retrò',
  '35s',
  'razzi, età atomica',
  '',
  'Retro science fiction illustration from 1950s paperback covers and pulp magazines: gouache and airbrush painting with smooth gradients, sleek finned rockets, chrome domes and ray guns as '
  'recurring motifs, alien landscapes under ringed planets, optimistic atomic-age design, palette of turquoise, coral red, cream and deep space navy, rim light from twin suns, clean streamlined '
  'shapes and dramatic perspective, slightly faded printed colours with halftone texture, golden age space adventure wonder.',
  'Fantascienza degli anni 50: razzi con alettoni, cupole cromate, pianeti con anelli, gouache e aerografo; su FLUX.3 klein, solo prompt',
  ['retro sci-fi', 'fantascienza anni 50', 'sci-fi vintage', 'fantascienza vintage']),
 ('img-flux3-klein',
  '👑',
  'Afrofuturismo',
  '35s',
  'tradizioni africane, futuro',
  '',
  'Afrofuturist digital painting fusing African cultural heritage with advanced future technology: patterns inspired by kente cloth, mud cloth and Ndebele geometry integrated into sleek '
  'architecture, gold, bronze and copper ornaments threaded with glowing circuitry, rich palette of deep indigo, royal purple, saturated orange, emerald and gold, warm sunlight with luminous '
  'holographic accents, regal confident poses, intricate beadwork and textile textures, crisp detailed rendering, majestic visionary and celebratory atmosphere.',
  'Afrofuturismo: motivi tessili africani e tecnologia avanzata, oro e indaco, architetture visionarie e regali; su FLUX.3 klein, solo prompt',
  ['afrofuturism', 'afrofuturista', 'futurismo africano', 'fantascienza africana']),
 ('img-flux3-klein',
  '🚪',
  'Spazi liminali',
  '35s',
  'luoghi vuoti, inquietudine',
  '',
  'Liminal space photograph taken with a cheap early-2000s digital camera: deserted transitional interiors, flat fluorescent overhead lighting, monotone yellowed beige, pale teal and off-white '
  'walls, worn carpet or glossy tiles, long symmetrical perspectives of corridors and halls, unnatural stillness and silence, slightly overexposed highlights, mild sensor noise and soft focus, eerie '
  'nostalgic familiarity, as if the place exists between moments and nobody will ever arrive.',
  'Luoghi di passaggio vuoti e silenziosi: neon piatti, corridoi beige, foto digitale povera, familiarità inquietante; su FLUX.3 klein, solo prompt',
  ['liminal space', 'liminal spaces', 'backrooms', 'spazio liminale']),
 ('img-flux3-klein',
  '☢',
  'Post-apocalittico',
  '35s',
  'rovine, polvere, ruggine',
  '',
  'Post-apocalyptic cinematic concept art of a world decades after collapse: overgrown ruins and rusted vehicles, cracked concrete reclaimed by weeds and drifting sand, dusty desaturated palette of '
  'khaki, ochre, rust and faded teal, harsh hazy sunlight filtered through dust, patched improvised gear and scrap-metal structures, wind-blown debris, makeshift shelters of corrugated sheet metal, '
  'wide-angle realism with fine film grain, a lonely survivalist atmosphere of decay and stubborn resilience.',
  'Mondo dopo il crollo: rovine invase da erbacce e sabbia, ruggine, colori polverosi e luce dura; su FLUX.3 klein, solo prompt',
  ['post-apocalyptic', 'postapocalittico', "dopo l'apocalisse", 'mondo in rovina']),
 ('img-flux3-klein',
  '🕯',
  'Fiaba gotica',
  '35s',
  'macabro tenero, fiaba',
  '',
  'Gothic fairy-tale book illustration in pen, ink and muted watercolour: whimsical yet eerie storybook look, spindly elongated figures with big hollow eyes, twisted bare trees and crooked houses '
  'with tall spires as recurring motifs, scratchy fine-line hatching, palette of ash grey, plum, moss green and faded crimson on parchment-toned paper, pale moonlight and curling mist, delicate '
  'macabre charm, the bittersweet melancholic tone of a dark bedtime story.',
  'Fiaba gotica illustrata: figure esili con grandi occhi, alberi contorti, case storte, china e acquerello spento; su FLUX.3 klein, solo prompt',
  ['gothic fairy tale', 'fiaba dark', 'fiaba macabra', 'favola gotica'])]

DESCRITTI = {'Ritratto in studio': 'Professional studio portrait photograph shot on a full-frame digital camera with an 85mm f/1.8 lens: large softbox key light at forty-five degrees with a gentle fill and a '
                       'thin rim light separating the subject from a seamless mid-grey paper backdrop. Realistic skin texture with visible pores, fine hairs and natural imperfections, crisp '
                       'catchlights in the eyes, shallow depth of field with the eyes in sharp focus, neutral true-to-life colour, soft controlled shadows, clean head-and-shoulders framing, calm '
                       'editorial look of a magazine portrait session.',
 'Film Technicolor': '1950s Hollywood Technicolor film still printed with the three-strip dye-transfer process: lush saturated colour with deep lipstick reds, emerald greens, cobalt blues and creamy '
                     'flesh tones, rich dense blacks, bright studio lighting with glamorous key lights and soft fill, slightly painterly backdrops, fine 35mm film grain, gentle softness at the '
                     'edges, wide Academy-era framing with careful staging, the glossy romantic look of a classic studio melodrama or musical projected in a movie palace.',
 'Scena da film': 'Cinematic film still from a modern feature shot on anamorphic lenses in a 2.39:1 widescreen frame: oval bokeh, horizontal blue lens flares, shallow depth of field with soft '
                  'falloff, moody teal-and-orange colour grading with deep shadows and warm highlights, motivated practical lighting from lamps, windows and signs, light haze in the air catching the '
                  'beams, subtle film grain and halation, carefully composed off-centre framing with negative space, the tension of a single paused moment in a story.',
 'Foto su pellicola 35mm': 'Analog 35mm film photograph, shot on a rangefinder with a 50mm lens on Kodak Portra 400 and scanned from the negative. Visible organic film grain, slightly lifted blacks, '
                           'soft warm highlights with gentle halation, natural muted colours with a faint cyan cast in the shadows, imperfect focus falloff, a little vignetting, candid unposed '
                           'framing like a print from a 1990s photo album.',
 'Pittura a olio': 'Traditional oil painting on stretched linen canvas: thick impasto brushstrokes laid with bristle brushes and a palette knife, ridges of paint catching the light, visible canvas '
                   'weave in thinner passages, rich chiaroscuro with warm light against deep transparent shadows, a palette of burnt sienna, raw umber, yellow ochre, cadmium red, ultramarine and '
                   'lead white, soft blended edges next to bold confident strokes, glossy varnished surface, the painterly weight and texture of a gallery canvas.',
 'Dipinto fantasy epico': 'Epic fantasy digital painting in the manner of classic painterly concept art for games and book covers: loose expressive brushwork that looks like oil on canvas, dramatic '
                          'cinematic lighting with strong backlight and glowing rim light, swirling smoke, embers and dust in the air, a palette of warm amber, burnt orange and gold against cold '
                          'slate blue and grey, deep atmospheric perspective, heroic low-angle composition, rough textured edges and sharp detail only at the focal point, a sense of grand scale and '
                          'danger.',
 'Illustrazione fantasy': 'Painterly fantasy illustration and concept art, digital painting with the feel of gouache and oil: soft brushwork with loosely blended edges, atmospheric light filtering '
                          'through mist and clouds, luminous god rays, a harmonious palette of misty teal, soft violet, warm gold and pale rose, layered depth with hazy distant shapes, gentle glow '
                          'around light sources, delicate texture of the brush visible in the sky, a wondrous and serene storybook mood, detailed focal point and suggested surroundings.',
 'Acquerello FLUX.3': 'Loose watercolor painting on cold-pressed cotton paper with a rough visible grain: transparent washes that bleed wet-in-wet into soft blooms and granulating pigment, crisp '
                      'hard edges where the paint dried, white paper left untouched for highlights, a fresh palette of cerulean blue, sap green, raw sienna, rose madder and soft violet grey, quick '
                      'confident brushstrokes, a few light pencil lines still visible underneath, gentle drips and splatters, airy natural daylight and an unfinished, spontaneous sketchbook feeling.',
 'Acquaforte': 'Monochrome antique etching printed in black ink on cream laid paper: fine bitten lines of even width, dense parallel hatching and cross-hatching that build tone from pale grey to '
               'deep velvety black, stippled dots in the half-tones, crisp contours, a faint plate tone of wiped ink across the sheet, the rectangular bevelled plate mark pressed into the paper, '
               "slight foxing and age-yellowed margins, the precise meticulous look of a seventeenth or eighteenth-century printmaker's work.",
 'Stampa risograph': 'Two-colour risograph print on uncoated off-white recycled paper: flat overlapping soy inks in fluorescent pink and teal blue that mix into a dark purple where they overlap, '
                     'coarse halftone dots and grainy stencil texture, slight misregistration leaving thin gaps and offset edges between the layers, uneven ink coverage with small speckles and '
                     'roller marks, simplified graphic shapes with bold silhouettes, a handmade zine and independent poster look from a small print studio.',
 'Pittura egizia': 'Ancient Egyptian tomb wall painting from the New Kingdom, mineral pigments on smooth gypsum plaster: figures in strict composite profile with frontal eyes and shoulders, crisp '
                   'black outlines filled with flat colour, red and yellow ochre, Egyptian blue, malachite green, carbon black and white, no shading and no perspective, figures arranged in '
                   'horizontal registers on ground lines, hierarchical scale, vertical columns and bands of painted hieroglyphs, a warm beige background, faded and slightly flaked paint.',
 'Affresco pompeiano': 'Ancient Roman fresco from Pompeii painted on lime plaster in the first century: deep Pompeian red and golden ochre wall panels framed by painted architectural borders, '
                       'slender columns and thin decorative lines, figures modelled with quick loose brushwork and soft tonal shading, a palette of cinnabar red, yellow ochre, green earth, Egyptian '
                       'blue and black, colours faded and powdery with age, cracked and chipped plaster, missing fragments showing the rough wall underneath, the warm light of an excavated villa.',
 'Icona bizantina': 'Byzantine icon painted in egg tempera on a gessoed wooden panel with a burnished gold-leaf background: solemn frontal figures with elongated faces, large almond eyes and long '
                    'straight noses, flesh built up in layers of green ochre and warm highlights, stylised drapery with fine gold lines, a palette of deep red, lapis blue, olive and ochre, round '
                    'gold halos, reverse perspective and no shadows, darkened varnish, small cracks and worn edges on the wood, a timeless sacred stillness.',
 'Pittura medievale': 'Late medieval tempera painting on a wooden panel: flat perspective with tilted ground planes and buildings drawn at odd angles, naive figures with simple gestures and stiff '
                      'draped clothing, different scales for important figures, a muted earthy palette of brick red, ochre, olive green, brown and faded blue, thin outlines and little modelling, '
                      'patterned fields and stylised trees, a pale sky band at the top, matte surface with fine cracks and worn paint, the humble charm of a fifteenth-century provincial workshop.',
 'Fondo oro senese': 'Fourteenth-century Sienese Gothic tempera painting on a wooden panel with a burnished gold ground, in the manner of Simone Martini: slender elegant figures with swaying poses '
                     'and flowing curved outlines, delicate faces with narrow eyes, haloes and borders decorated with punched and incised patterns in the gold, intense lapis lazuli blue, vermilion '
                     'and soft rose, fine gold hatching on the robes, pointed Gothic arch frame, aged varnish and hairline cracks, a refined courtly and devotional atmosphere.',
 'Nodi celtici': 'Insular Celtic manuscript illumination from early medieval Ireland, painted on vellum: dense knotwork of interlaced ribbons weaving over and under in endless loops, triple spirals '
                 'and trumpet patterns, stylised elongated animals whose bodies and tails twist into the knots, rows of tiny red dots outlining the shapes, a rich palette of orpiment yellow, '
                 'verdigris green, purple, red lead and deep blue on dark panels, crisp black outlines, aged parchment with soft stains and faded pigment.',
 'Vetrata gotica FLUX.3': 'Gothic stained-glass window from a thirteenth-century cathedral: pieces of hand-blown coloured glass held by thick dark lead lines and iron armatures, details and faces '
                          'painted in brown grisaille, deep ruby red, cobalt blue, emerald green, amber and violet glowing as sunlight shines through, slight bubbles and uneven thickness in the '
                          'glass, flat stylised figures in medallions and pointed arches, decorative borders, a luminous jewel-like effect against the dark stone around it.',
 'Miniatura medievale': 'Medieval illuminated manuscript miniature painted on vellum with egg tempera and burnished gold leaf. Flat stylised figures with elongated proportions and no real '
                        'perspective, bright lapis blue, vermilion and leaf green, raised gold background with punched patterns, a decorated border of vines, gold ivy leaves and small marginal '
                        'creatures, age-darkened parchment with slight cracks in the paint and softly faded pigments.',
 'Ricamo di Bayeux': 'Eleventh-century embroidery on natural undyed linen, worked in wool yarn: stem-stitch outlines and laid-and-couched filling in terracotta red, ochre yellow, sage green and dark '
                     'blue-black. Naive flat figures in profile, horses with coloured legs, a narrative frieze read left to right, upper and lower borders with small animals, a Latin inscription '
                     'stitched along the top, visible weave of the cloth.',
 'Antichi maestri': 'Old master oil painting on panel or canvas from the Renaissance to the eighteenth century, museum quality: smooth translucent glazes built in many thin layers, soft sfumato '
                    'modelling of form, deep warm shadows and a restrained palette of umber, ochre, vermilion, lead white and dark green, a yellowed amber varnish over everything, fine craquelure '
                    'across the paint surface, subtle dust and age, balanced classical composition, calm dignified light, the look of a painting hanging in a great European gallery.',
 'Pittura barocca': 'Seventeenth-century Baroque oil painting on canvas: dramatic warm candlelight and deep surrounding darkness, theatrical poses with dynamic diagonals and twisting bodies, rich '
                    'heavy drapery in velvet and silk with glossy folds, a palette of crimson, deep gold, olive, burnt umber and luminous flesh tones, energetic brushwork in the fabrics and smooth '
                    'modelling in the faces, strong contrasts of light and shadow, aged varnish with fine cracks, a sense of grandeur, emotion and movement.',
 'Chiaroscuro alla Caravaggio': 'Italian Baroque oil painting around 1600 in the manner of Caravaggio: extreme chiaroscuro with figures emerging from a plain dark brown background, a single harsh '
                                'raking light from high on one side carving faces, hands and folds of cloth, naturalistic unidealised figures, a palette of deep red, ochre, earthy brown and warm '
                                'flesh against near black, crisp edges where the light falls and forms dissolving into shadow, smooth paint with little visible brushwork, aged varnish, intense '
                                'dramatic stillness.',
 'Tenebrismo': 'Tenebrist oil painting in the Spanish and Neapolitan manner of the seventeenth century: an almost black background filling most of the canvas, a single dramatic light source picking '
               'out only a few surfaces, everything else sunk into deep shadow, sharp transitions from light to darkness, sober palette of bone white, ochre, dark brown and muted red, rough worn '
               'textures of skin, wood and cloth rendered with severe realism, heavy aged varnish, a silent, austere and meditative mood.',
 'Rococò': 'Eighteenth-century French Rococo painting in oil on canvas, in the manner of Fragonard: light feathery brushwork and frothy foliage, a pastel palette of powder pink, sky blue, mint '
           'green, cream and pale gold, soft hazy sunlight, swirling asymmetric curves, shimmering silk and lace, powdered wigs, ribbons and flowers, gilded ornamental details, playful flirtatious '
           'and theatrical mood like an elegant costume film, cloud-filled skies and lush garden settings, delicate glazes and a warm varnished glow.',
 'Apocalisse alla John Martin': 'Romantic apocalyptic oil painting from the 1820s in the manner of John Martin, the sublime: immense stormy skies filling most of the canvas, towering cliffs and '
                                'colossal architecture, tiny swarming crowds dwarfed by the landscape, jagged lightning, volcanic fire and blood-red glow breaking through black clouds, a palette of '
                                'deep crimson, sulphur yellow, molten orange and inky blue-black, vast dizzying perspective, dramatic contrast of light and darkness, a sense of cosmic catastrophe '
                                'and awe.',
 'Marina alla Aivazovsky': 'Romantic seascape oil painting in the manner of Ivan Aivazovsky, nineteenth century: towering luminous waves with translucent green crests that glow from within, '
                           'wind-blown spray and foam, a low horizon with a vast sky, silver moonlight or golden sunset breaking through heavy clouds and shimmering on the water, a palette of '
                           'emerald, turquoise, deep navy, pearly grey and warm gold, smooth glazes in the sky and crisp highlights on the foam, a dramatic and poetic mood.',
 'Realismo alla Courbet': 'Mid-nineteenth-century French realist oil painting in the manner of Gustave Courbet: solid heavy brushwork and palette-knife passages, thick paint on a dark ground, an '
                          'earthy palette of umber, ochre, olive green, slate grey and muted brick red, honest unidealised figures from ordinary rural life, overcast natural daylight, dense rocks, '
                          'soil and foliage with tactile texture, sober grounded composition, darkened varnish, a down-to-earth and dignified atmosphere.',
 'Bosco alla Shishkin': 'Nineteenth-century Russian realist landscape oil painting in the manner of Ivan Shishkin: meticulously detailed pines, oaks and birches with individual needles, bark and '
                        'moss, warm sunlight streaming through the trunks and falling in golden patches on the forest floor, a palette of deep pine green, olive, ochre, warm brown and soft blue-grey '
                        'haze, crisp naturalistic drawing, ferns and fallen branches in the foreground, clear fresh air, calm majestic and solemn nature.',
 'Preraffaelliti': 'Victorian Pre-Raphaelite oil painting from the 1850s and 1860s: meticulous detail painted with fine brushes over a wet white ground, jewel-like vivid colours of emerald green, '
                   'deep crimson, ultramarine and copper, every leaf, flower and strand of long flowing hair rendered with botanical precision, bright even daylight without deep shadows, rich '
                   'medieval fabrics and embroidered patterns, symbolic flowers and objects, a flattened decorative composition, a dreamy, melancholy and poetic mood.',
 'Waterhouse': 'Late Victorian oil painting in the manner of John William Waterhouse: romantic heroines of myth and legend, soft natural light diffused through leaves and over water, delicate '
               'realistic faces and long auburn hair, flowing medieval and classical gowns, lush gardens, reeds and roses rendered with loose yet precise brushwork, a palette of sage green, soft '
               'rose, deep teal, cream and warm copper, gentle atmosphere and melancholy dreaminess, a smooth varnished surface.',
 'Impressionismo': 'French Impressionist oil painting en plein air in the manner of Claude Monet, around 1875: broken dabs and short commas of pure colour laid side by side, shimmering outdoor light '
                   'and moving air, coloured shadows in violet and blue, a fresh palette of cerulean, viridian, cadmium yellow, vermilion and lead white, forms dissolving into light and atmosphere, '
                   'loosely suggested details, visible canvas texture, a bright, spontaneous impression of a fleeting moment of everyday life.',
 'Olio impressionista': 'Impressionist oil painting on canvas with thick buttery brushstrokes and loaded impasto: shimmering reflections broken into horizontal strokes of colour, glowing light on '
                        'water, mist and sky, a luminous palette of pink, lavender, peach, gold and soft blue with coloured shadows, wet-into-wet blending and broken colour, visible ridges of paint '
                        'and canvas grain, soft edges and loosely suggested forms, a warm vibrant atmosphere of sunrise or sunset captured quickly outdoors.',
 'Van Gogh': 'Post-Impressionist oil painting from the late 1880s in the manner of Vincent van Gogh: thick impasto applied in short directional strokes that swirl and ripple through skies, fields '
             'and trees, rhythmic dashes following every form, intense complementary colours of cobalt and ultramarine blue against chrome yellow and orange, vivid greens, dark blue outlines, paint '
             'so thick it casts tiny shadows, visible canvas between strokes, vibrating energy and emotional intensity.',
 'Klimt': 'Vienna Secession painting in the manner of Gustav Klimt, golden period around 1907: oil paint combined with real gold and silver leaf, flat ornamental surfaces of spirals, eyes, circles '
          'and rectangles like a Byzantine mosaic, realistic softly modelled faces and hands emerging from richly patterned robes, a palette of gold, ochre, black, ivory and touches of emerald, '
          'coral and turquoise, a flattened decorative space, elegant elongated figures, sensual and luxurious atmosphere.',
 'Illustrazione alla Anton Pieck': 'Nostalgic Dutch illustration in the manner of Anton Pieck, ink and watercolour on paper: fine detailed pen lines with lively hatching, soft transparent washes in '
                                   'warm sepia, ochre, brick red, muted green and dusty blue, old crooked gabled houses, cobbled streets and shop signs, busy bustling scenes full of small details, '
                                   'warm golden lamplight and glowing windows, a cosy old-fashioned nineteenth-century atmosphere, aged cream paper with a storybook and Christmas-card charm.',
 'Munch': 'Norwegian expressionist painting from the 1890s in the manner of Edvard Munch, oil and tempera on unprimed cardboard or canvas: long wavy undulating lines that flow through sky, water and '
          'figures, simplified mask-like faces, thin scraped paint and raw visible ground, anxious colours of blood orange, acid yellow, deep Prussian blue and sickly green, swirling sky bands, a '
          'flattened distorted space, the haunting melancholy and inner anguish of the northern twilight.',
 'Espressionismo tedesco': 'German Expressionist oil painting from Dresden and Berlin around 1910 to 1914: violent unnatural colours of acid green, magenta, vermilion, ultramarine and harsh yellow, '
                           'jagged angular forms and splintered tilted perspectives, thick black contours, crude rapid brushwork with raw unblended paint, elongated mask-like figures, distorted '
                           'architecture leaning at sharp angles, coarse canvas showing through, the restless nervous energy, tension and alienation of the crowded the modern metropolis.',
 'Fauvismo': 'French Fauvist oil painting from 1905 in the manner of André Derain and Henri Matisse: pure bright colours squeezed straight from the tube, vermilion, cadmium orange, emerald, cobalt '
             'blue, violet and lemon yellow, colour used freely and not as in nature, loose broad brushstrokes and short mosaic-like dabs, free sketchy outlines, patches of bare white canvas between '
             'strokes, flattened space, intense Mediterranean light without shadows, a joyful, wild and spontaneous energy.',
 'Cubismo': 'Analytic Cubist oil painting from Paris around 1910 to 1912: forms broken into faceted overlapping planes and geometric shapes, several viewpoints shown at once, transparent '
            'intersecting fragments, a restrained palette of muted browns, ochre, olive, warm grey and black, small grid-like brushstrokes and subtle shading on each facet, a shallow compressed '
            'space lit by dim even studio light, occasional stencilled letters and imitation wood grain, a quiet, intellectual, café-table mood.',
 'Surrealismo alla Magritte': 'Belgian surrealist oil painting in the manner of René Magritte: smooth flat paint with invisible brushwork, a precise illustrational clarity, calm everyday objects '
                              'placed in impossible situations, a clear pale blue sky with soft white cumulus clouds, a palette of sky blue, apple green, slate grey, warm beige and black, even cool '
                              'daylight, simple frontal composition, uncanny stillness and silence, a deadpan, poetic and puzzling sense of mystery.',
 'Surrealismo simbolico': 'Surrealist oil painting from the 1930s in the manner of Salvador Dalí: hyperrealistic meticulous technique with tiny brushes, vast empty dreamlike landscapes under clear '
                          'skies, long sharp shadows, distant cliffs and flat horizons, soft melting and stretching forms, metamorphosis where one object turns into another, a palette of golden '
                          'ochre, sand, deep ultramarine sky, coral and pale turquoise, crisp glassy light, strange symbolic juxtapositions, an eerie and hallucinatory atmosphere.',
 'Distopia alla Beksinski': 'Dystopian surrealist oil painting on hardboard in the manner of Zdzisław Beksiński, Poland, 1970s and 1980s: smooth meticulous brushwork with fine glazes and almost '
                            'photographic detail, a suffocating palette of burnt orange, rust, sepia, bone white and charred brown, thick glowing haze and dust in the air, crumbling gothic ruins, '
                            'organic decaying architecture fused with bone and cloth-like textures, elongated skeletal shapes, a low apocalyptic sun behind the fog, vast desolate silence, a '
                            'dreamlike nightmarish atmosphere that feels ancient and post-human at the same time.',
 'Retrofuturo Art Déco': 'Retrofuturist Art Deco science fiction illustration like a 1930s pulp magazine cover painted in gouache and airbrush: streamlined forms, soaring stepped towers and vertical '
                         'cities with setbacks, chrome and polished brass surfaces with crisp specular highlights, sweeping speed lines and elegant symmetrical geometry, a palette of deep teal, '
                         'midnight blue, burnished gold, ivory and coral, smooth airbrushed gradients in the sky, dramatic low-angle perspective, searchlight beams and glowing windows, the '
                         'optimistic machine-age glamour of the future imagined between the wars.',
 'Suprematismo': 'Russian Suprematist oil painting from 1915 in the manner of Kazimir Malevich: pure geometric forms such as squares, rectangles, circles, crosses and thin bars floating weightlessly '
                 'on a flat off-white ground, solid unmodulated planes of black, red, yellow, blue and occasional green, crisp hand-painted edges, dynamic diagonal arrangements that tilt and overlap '
                 'without perspective, matte paint with fine craquelure on slightly aged canvas, everything reduced to abstract colour shapes, the feeling of pure sensation, weightless space and '
                 'cosmic stillness.',
 'Bauhaus e De Stijl': 'Bauhaus and De Stijl graphic design from the 1920s, a flat screen-printed composition: an asymmetric grid of thick black horizontal and vertical lines dividing the surface '
                       'into rectangles, blocks of pure primary red, yellow and blue among broad areas of white and light grey, circles, triangles and squares used as building elements, geometric '
                       'sans-serif lettering set at right angles, precise hard edges with no gradients or shadows, slightly textured cream paper, a rational balanced layout in the spirit of Piet '
                       'Mondrian, functional modernist clarity.',
 'Dripping alla Pollock': 'Abstract expressionist drip painting in the manner of Jackson Pollock, late 1940s: enamel and oil paint poured, flung and dripped from sticks onto raw unprimed canvas laid '
                          'on the floor, dense interlaced skeins of looping lines, splatters, pools and thin whiplash threads, layered black, white, aluminium silver, ochre, rust and teal, glossy '
                          'and matte areas side by side, an all-over composition with no centre or focal point, raw canvas showing through, rhythmic energetic gesture, forms only half emerging from '
                          'the tangled web of paint.',
 'Arte ottica': 'Op Art painting from the 1960s in the manner of Victor Vasarely: precise hard-edged geometric patterns that create optical illusions of movement and depth, repeated squares, '
                'circles, stripes and rhombuses that swell, bend and vibrate across a grid, high-contrast black and white or saturated cobalt blue, violet, magenta and green in graded steps, flat '
                'acrylic and screen-printed surfaces without brushwork, mathematical rhythm, warped checkerboards and moiré effects, a pulsating surface that seems to bulge and recede, crisp and '
                'dizzying.',
 'Art Nouveau FLUX.3': 'Art Nouveau decorative poster from 1890s Paris in the manner of Alphonse Mucha, a colour lithograph: graceful sinuous whiplash lines, flowing contours drawn with an even '
                       'sepia-brown outline, a circular halo or arched frame behind the main figure, ornate borders of stylised flowers, vines and mosaic-like patterns, a soft muted palette of dusty '
                       'rose, sage green, cream, ochre and pale gold, flat areas of colour with delicate shading, Byzantine-inspired ornament, an elegant decorative lettering panel, printed on warm '
                       'aged paper.',
 'Pop Art FLUX.3': 'American Pop Art painting from the early 1960s in the manner of Roy Lichtenstein, enlarged from a comic book panel: thick bold black outlines, flat areas of pure primary red, '
                   'yellow and blue, skin tones and backgrounds filled with regular Ben-Day dots, hard clean edges, simplified graphic shading, speech balloons and onomatopoeic lettering, a stylised '
                   'melodramatic mood, acrylic paint on canvas with a mechanical printed look, cool ironic distance, crisp and graphic like a giant blown-up commercial print.',
 'Inchiostro cinese': 'Traditional Chinese ink painting on absorbent xuan rice paper, made with a soft goat-hair brush and pine-soot ink: confident calligraphic strokes ranging from dry scratchy '
                      'lines to wet blooming washes, five tones of ink from glossy black to pale silvery grey, occasional light touches of indigo and ochre, generous empty space suggesting mist, '
                      'water or sky, depth built through fading ink, red seal stamps and a vertical calligraphic inscription, soft fibres and a slight bleed of ink into the paper, a contemplative '
                      'literati atmosphere.',
 'Sumi-e': 'Japanese sumi-e ink wash painting on thin white washi paper: very few spontaneous brush strokes made with a single loaded brush, each stroke shifting from dense black to watery grey in '
           'one gesture, dry-brush flecks and soft bleeding edges, vast empty white space dominating the composition, asymmetric balance, monochrome sumi ink with at most a faint touch of pale '
           'colour, a small red hanko seal in a corner, visible paper fibres, Zen simplicity and restraint, a quiet meditative atmosphere where suggestion matters more than detail.',
 'Inchiostro MoXin': 'Delicate Chinese xieyi ink painting on soft cream rice paper: light airy washes of diluted grey ink, translucent layers that melt into one another, gentle wet-on-wet blooms and '
                     'feathery edges, sparse fine lines for accents, subtle hints of pale celadon green, soft peach and faded indigo, abundant empty space and drifting mist, low contrast and a very '
                     'light overall tonality, loose spontaneous brushwork that captures the spirit rather than the detail, a small red seal stamp, a calm, poetic and weightless mood.',
 'Paesaggio cinese': 'Chinese shanshui landscape ink painting on a tall vertical hanging scroll of aged silk, in the monumental manner of the Song dynasty: towering mountains rising in stacked '
                     'layers, texture strokes describing rocks and ridges, pine trees and cascading waterfalls rendered with fine brushwork, bands of white mist separating near, middle and far '
                     'distance, ink in graded blacks and greys with soft mineral blue-green and pale ochre washes, shifting high-distance perspective, tiny human traces dwarfed by nature, a '
                     'calligraphic colophon and red seals.',
 'Colorwater cinese': 'Contemporary Chinese watercolour painting on absorbent rice paper: transparent soft washes of colour that bleed and diffuse into the fibres, wet-on-wet gradients, delicate '
                      'thin ink outlines here and there, a gentle palette of blush pink, jade green, pale lotus rose, misty blue and warm cream, light luminous tones with plenty of white paper left '
                      'showing, soft edges and blurred backgrounds, fine detail only in key areas, a dreamy lyrical atmosphere, subtle traditional ornament and a small red seal in a corner.',
 'Gongbi': 'Chinese gongbi painting on aged golden silk in the meticulous court style of the Song dynasty: extremely fine, even outlines drawn with a thin wolf-hair brush, colours built up in many '
           'thin layers of mineral pigment with careful gradations inside each shape, malachite green, azurite blue, cinnabar red, lead white and touches of gold, every fold, feather, petal and vein '
           'rendered with precision, a flat decorative composition with naturalistic detail, warm silk texture with slight fading, a calligraphic inscription and small red seals.',
 'Affresco di Dunhuang': 'Buddhist cave mural from the Dunhuang Mogao grottoes, Tang dynasty, painted with mineral pigments on dry clay plaster: flowing rhythmic outlines in red-brown and black, '
                         'fluttering ribbons and swirling clouds, a faded palette of ochre, malachite green, lapis and turquoise blue, earthy red and lead white darkened to grey-brown by oxidation, '
                         'flaking paint revealing rough plaster beneath, soft cracks and water stains, halos and floral borders, dense celestial ornament, the warm dim light of a cave, an ancient '
                         'sacred atmosphere.',
 'Pittura di figure cinese': 'Traditional Chinese figure painting in ink and light colour on xuan paper, in the vigorous style of twentieth-century illustrated editions of the classic heroic novels: '
                             'powerful calligraphic contour lines that thicken and thin with each movement of the brush, dynamic poses and swirling robes, expressive faces with bold brows, light '
                             'washes of ochre, vermilion, indigo and pale green over the ink, a sparse background of rocks, pines or clouds, generous empty paper, inscribed calligraphy and red '
                             'seals, heroic dramatic energy.',
 'Dei delle porte': 'Chinese New Year nianhua woodblock print in the folk tradition of door gods: bold black carved outlines printed from a woodblock, hand-stencilled flat areas of saturated '
                    'vermilion red, golden yellow, emerald green, violet and pink, a symmetrical frontal composition, figures rendered as fierce guardians in ornate armour with fluttering ribbons '
                    'and banners, decorative cloud and flame motifs, auspicious symbols, slightly misregistered colours, coarse absorbent paper with visible fibres, a festive and protective folk '
                    'atmosphere.',
 'Kawase Hasui': 'Japanese shin-hanga woodblock print from the 1920s and 1930s in the manner of Kawase Hasui: subtle bokashi colour gradations in the sky and water, fine carved keyblock lines, '
                 'layered impressions on soft washi paper with visible wood grain, quiet evening or night light, falling snow or slanting rain, glowing lantern windows, a palette of deep Prussian '
                 'blue, indigo, slate grey, warm orange and soft white, atmospheric reflections on wet ground, the calm melancholic poetry of ordinary places, a still and silent mood.',
 'Shin-hanga': 'Japanese shin-hanga woodblock print from the early twentieth century, Taisho and early Showa era: precise keyblock outlines combined with Western-influenced naturalism, many layered '
               'colour impressions with soft bokashi gradations, light effects of dawn, dusk, moonlight and reflections, rich Prussian blue, rose pink, warm ochre, moss green and soft grey, visible '
               "baren rubbing marks and wood grain texture on thick washi paper, a slightly embossed surface, a refined calm atmosphere, a publisher's seal and a red signature cartouche in the "
               'margin.',
 'Miniatura moghul': 'Mughal miniature painting from seventeenth-century India, opaque watercolour and gouache on burnished paper: extremely fine brushwork with single-hair details, flat decorative '
                     'space combined with delicate naturalism, figures often in profile, rich jewel colours of lapis blue, emerald green, saffron, crimson and pearl white, generous shell gold on '
                     'textiles and ornaments, intricate floral patterns, stylised plants, water channels and architecture, a wide decorated border with gold arabesques and calligraphic panels, a '
                     'polished smooth surface, luxurious courtly refinement.',
 'Pattachitra': 'Pattachitra scroll painting from Odisha, eastern India, painted with natural pigments on cloth stiffened with chalk and gum: bold black outlines of even weight, stylised figures '
                'with large almond eyes and sharp profiles, flat areas of vermilion red, yellow ochre, conch-shell white, lamp black and indigo, every surface filled with tiny dots, leaves and '
                'floral motifs, no perspective and no shading, symmetrical decorated borders of repeating patterns, a slight lacquered sheen with fine cracks, a devotional folk-temple atmosphere.',
 'Madhubani': 'Madhubani folk painting from the Mithila region of Bihar, India, made with natural pigments and a bamboo pen on handmade paper: double outlines in black filled with fine '
              'crosshatching, dots, scales and repeated geometric patterns, no empty space, flat bright colours of turmeric yellow, vermilion red, leaf green, indigo blue and pink, stylised figures '
              'with large eyes in profile, fish, birds, suns and lotus flowers as decorative fillers, ornate borders, a two-dimensional joyful composition, slightly rough paper texture.',
 'Codice azteco': 'Aztec pictorial codex page painted on gesso-coated deer hide or amate bark paper, Mesoamerica, fifteenth and sixteenth century: flat blocky figures with thick black contour lines '
                  'of uniform width, bodies shown in profile with stylised proportions, saturated turquoise, cochineal red, maize yellow, Maya blue, black and ochre, no shading and no perspective, '
                  'glyphs and day signs, footprints and speech scrolls, rows of dots for numbers, geometric frets and step patterns, a cracked chalky surface with worn edges, a sacred calendrical '
                  'atmosphere.',
 'Pittura aborigena': 'Australian Aboriginal dot painting in acrylic on canvas in the Western Desert style: compositions built entirely from thousands of small round dots applied with a stick, '
                      'concentric circles, meandering lines, U-shaped symbols and tracks seen from above like a map, a palette of red and yellow ochre, white, charcoal black, burnt sienna and '
                      'occasional deep blue, layered dotted halos around shapes, a flat view without perspective, a rhythmic shimmering surface on a dark earthy background, a deep connection to land '
                      'and ancestral stories.',
 'Ukiyo-e FLUX.3': 'Japanese ukiyo-e woodblock print from the Edo period in the manner of Utagawa Hiroshige: crisp carved black keyblock outlines, flat areas of colour printed from separate blocks, '
                   'soft bokashi gradations in the sky and water, Prussian blue, indigo, vermilion, pale green and warm beige, a bold diagonal composition with strong foreground framing and deep '
                   'recession, stylised waves, rain or snow drawn as patterned lines, cartouches with vertical calligraphy and red seals, visible wood grain and fibres of soft washi paper, a '
                   'slightly faded aged print.',
 'Manga in bianco e nero': 'Black and white seinen manga page drawn with a G-pen and fine ink lines: realistic proportions and subtle expressive faces, a cinematic panel layout with white gutters '
                           'and borders, grey screentone shading cut and layered by hand, dot gradients for skies and shadows, dense crosshatching in dark areas, speed lines and texture tones, solid '
                           'black spots for contrast, detailed backgrounds drawn from real places, printed on cheap off-white manga paper, the quiet suspenseful atmosphere of a 1990s serialised '
                           'mystery thriller.',
 'Manhwa': 'Korean manhwa webtoon illustration in digital full colour, vertical-scroll style: clean thin lineart with tapered ends, soft cel shading with two or three tones per area plus gentle '
           'airbrushed gradients, idealised attractive characters with large expressive eyes, glossy hair and slender proportions, a luminous palette of pastel pink, lavender, peach, sky blue and '
           'warm cream, glowing rim light and bloom, sparkles and bokeh, softly blurred painted backgrounds, a polished smooth surface, the romantic dreamy mood of a modern drama.',
 'Fumetto americano vintage': '1950s American comic book panel printed on cheap yellowed newsprint: bold confident black brush inks with feathered shading, heavy panel borders, four-colour printing '
                              'in flat cyan, magenta, yellow and black, visible Ben-Day halftone dots in skin tones and skies, slight misregistration of colours, dynamic heroic poses and strong '
                              'foreshortening, dramatic action lines, caption boxes and hand-lettered speech balloons, saturated red, blue and yellow with muted secondary colours, faded paper '
                              'texture with small creases, Golden and Silver Age optimism.',
 'Fumetto alla Manara': 'Italian auteur comic art from the 1980s, elegant and sensual: very fine, precise pen-and-ink lines of even weight, minimal hatching, graceful realistic figures with long '
                        'limbs and refined faces, delicate transparent watercolour colouring in soft flesh tones, warm sepia, terracotta, faded turquoise and pale gold, plenty of white paper left '
                        'around the lines, carefully drawn historical architecture and costumes, clean panel borders, a romantic and languid atmosphere, the polished look of a European graphic novel '
                        'album.',
 'Fumetto alla Pratt': 'Italian adventure comic art in the manner of Hugo Pratt, 1970s and 1980s: bold expressive black brush ink with large solid shadows and spare economical lines, faces and '
                       'figures shaped by a few confident strokes, loose transparent watercolour washes in sea blue, ochre, sand, tropical green and warm rust that spill beyond the outlines, white '
                       'paper breathing through, sketchy suggestive backgrounds of sea, sky and harbours, strong chiaroscuro, a melancholy romantic adventure mood, an album page with handwritten '
                       'lettering.',
 'Metal Hurlant': '1970s French adult science fiction comic art from the golden age of European fantasy magazines: intricate pen-and-ink detail with obsessive crosshatching and stippling, surreal '
                  'alien landscapes and gigantic baroque architecture, organic machines fused with stone and flesh, psychedelic colouring in saturated violet, acid green, burnt orange, turquoise and '
                  'blood red, hand-painted gradients in gouache and airbrush, a vast cosmic scale with tiny figures, strange suns and moons, panels of unconventional shapes, glossy magazine paper, a '
                  'mystical and uncanny mood.',
 'Lianhuanhua': 'Vintage Chinese lianhuanhua picture-story book illustration from the 1950s to the 1970s, small horizontal format: detailed realistic ink drawing made with brush and pen, fine '
                'hatching and confident contour lines, carefully drawn folds of clothing and textured backgrounds, black and white printing on thin yellowed paper, occasional soft grey wash, the '
                'influence of traditional baimiao line painting and socialist realism, a printed caption area below the picture, slightly faded ink and small foxing marks, a nostalgic everyday '
                'atmosphere.',
 'Fumetto francese': 'Franco-Belgian humorous comic panel from a 1970s bande dessinée album, inked with a dip pen and brush: clean confident black outlines of even weight, slightly caricatured '
                     'characters with big noses and lively expressive faces, flat bright colours without gradients, simple cast shadows, detailed but readable backgrounds, printed on off-white album '
                     'paper with a panel border and hand-lettered speech balloons, the cheerful nostalgic look of a classic adventure album.',
 'Animazione 3D': '3D computer-animated feature film still from a big-budget family studio: soft global illumination and warm bounced light, subsurface scattering on skin, stylised expressive '
                  'characters with large eyes and appealing rounded proportions, slightly exaggerated shapes, highly detailed textures of fabric, fur and wood, a saturated cheerful palette with warm '
                  'golden highlights and cool blue shadows, shallow cinematic depth of field with soft bokeh, polished rendered materials, clean composition and appealing staging, a heartwarming '
                  'emotional mood.',
 'Cartone animato classico': 'Classic hand-drawn 2D animation cel from a 1990s feature film: clean ink outlines of smooth varying weight, characters painted in flat colours with one crisp cel-shadow '
                             'tone and a light highlight, appealing squash-and-stretch shapes and expressive faces, set against a lush painted background in gouache and watercolour with soft depth '
                             'and atmospheric perspective, a rich warm palette of golden amber, forest green, sky blue and rose, gentle glow effects, slight film grain, theatrical storybook '
                             'lighting, a frame from a musical fairy tale.',
 'Pixel art': 'Retro 16-bit pixel art from early 1990s console and arcade games: low resolution with crisp square pixels and no anti-aliasing, a limited palette of about thirty-two colours with '
              'saturated blues, greens, warm reds and earthy browns, ordered dithering for gradients and shading, hard single-pixel outlines, tiled backgrounds with parallax layers, clear readable '
              'silhouettes, a slight CRT glow, side view or three-quarter top-down perspective, the charming nostalgic look of a game screen.',
 'Plastilina FLUX.3': 'Claymation stop-motion film still: handmade plasticine figures and sets with visible fingerprints, tool marks and slightly lumpy surfaces, rounded chunky shapes and big simple '
                      'eyes, matte saturated colours of tomato red, mustard yellow, grass green and sky blue, miniature props made of felt, cardboard and wood, soft studio lighting with gentle '
                      'shadows, shallow depth of field like a macro lens, tiny imperfections from frame to frame, a cosy handcrafted tabletop world full of warmth and humour.',
 'Pixel art da videogioco FLUX.3': '16-bit pixel art game sprite from early 1990s console games: a single clear figure or object drawn with crisp square pixels and no anti-aliasing, a one-pixel dark '
                                   'outline, a limited palette of around sixteen colours with two or three shading tones per material, small dithering accents, a strong readable silhouette, '
                                   'three-quarter side view, highlight pixels along the edges, centred on a plain flat solid-colour background, a clean isolated asset ready for a game, nostalgic and '
                                   'charming.',
 'Manifesto sovietico': 'Soviet constructivist propaganda poster from the 1920s and 1930s, lithograph and photomontage: strong dynamic diagonals, bold flat blocks of red, black and off-white with '
                        'touches of grey and ochre, monumental heroic figures seen from a low angle, geometric circles, wedges and rays, bold sans-serif Cyrillic lettering in slanted blocks, cut-out '
                        'photographic elements, coarse halftone texture, slightly worn and creased paper, the rousing energetic mood of industrial progress and collective effort.',
 'Manifesto Art Déco': 'Art Deco travel poster from the late 1920s and 1930s, a colour lithograph: streamlined geometric shapes, flat areas of colour with smooth airbrushed gradients, bold '
                       'perspective and stylised sun rays, elegant sans-serif lettering in a band at the top or bottom, a palette of navy, black, cream, jade green, coral and metallic gold, crisp '
                       'hard edges and simplified forms, the sleek luxury of the machine age, night glow and spotlights, slightly grainy printed paper, sophisticated cosmopolitan glamour.'}

SPOSTATI = {'Fumetto francese': ('bande dessinée', 'Fumetto franco-belga umoristico: contorni puliti, personaggi caricaturali, colori piatti; su FLUX.3 klein, solo prompt'),
 'Miniatura medievale': ('pagina miniata', "Miniatura medievale su pergamena: tempera, foglia d'oro, bordi a tralci; su FLUX.3 klein, solo prompt"),
 'Ricamo di Bayeux': ('ricamo su lino', "Ricamo dell'XI secolo su lino: lana a punto erba, figure di profilo, fregio narrativo; su FLUX.3 klein, solo prompt"),
 'Foto su pellicola 35mm': ('grana, colori morbidi', 'Foto analogica su pellicola 35 mm: grana, neri sollevati, colori morbidi; su FLUX.3 klein, solo prompt')}

GRUPPI_STILI = {'Bianco e nero da strada': ['immagini-foto'],
 'Film noir': ['immagini-foto'],
 'Polaroid': ['immagini-foto'],
 'Foto con flash anni 2000': ['immagini-foto'],
 'Foto anni 80': ['immagini-foto'],
 'Dagherrotipo': ['immagini-foto'],
 'Ferrotipo al collodio': ['immagini-foto'],
 'Autocromia': ['immagini-foto'],
 'Cianotipia': ['immagini-foto'],
 'Infrarosso': ['immagini-foto'],
 'Lunga esposizione': ['immagini-foto'],
 'Macrofotografia': ['immagini-foto'],
 'Diorama in miniatura': ['immagini-foto', 'immagini-insoliti'],
 'Foto di moda': ['immagini-foto'],
 'Foto di cibo': ['immagini-foto'],
 'Foto di prodotto': ['immagini-foto'],
 'Documentario naturalistico': ['immagini-foto'],
 'Reportage anni 60': ['immagini-foto'],
 'Neon notturno': ['immagini-foto'],
 'Doppia esposizione': ['immagini-foto', 'immagini-insoliti'],
 'Luce bassa drammatica': ['immagini-foto'],
 'Luce alta e chiara': ['immagini-foto'],
 'Foto aerea': ['immagini-foto'],
 'Foto subacquea': ['immagini-foto'],
 'Lomografia': ['immagini-foto'],
 'Foto di architettura': ['immagini-foto'],
 'Spaghetti western': ['immagini-foto'],
 'Neorealismo': ['immagini-foto'],
 "Giallo all'italiana": ['immagini-foto'],
 'Disegno a matita': ['immagini-arte'],
 'Sanguigna': ['immagini-arte', 'immagini-rinascimento'],
 'Pittura a spatola': ['immagini-arte'],
 'Pastelli a cera': ['immagini-arte'],
 'Penna a sfera': ['immagini-arte'],
 'Gessetti su lavagna': ['immagini-arte'],
 'Taccuino di viaggio': ['immagini-arte'],
 'Pastelli morbidi': ['immagini-arte'],
 'Matite colorate': ['immagini-arte'],
 'Acrilico': ['immagini-arte'],
 'Encausto': ['immagini-arte'],
 'Grisaille': ['immagini-arte', 'immagini-rinascimento'],
 'Disegno a linea continua': ['immagini-arte', 'immagini-scritte'],
 'Pittura su vetro': ['immagini-arte'],
 'Linoleografia': ['immagini-arte'],
 'Xilografia': ['immagini-arte'],
 'Incisione a bulino': ['immagini-arte'],
 'Serigrafia': ['immagini-arte', 'immagini-moderno'],
 'Litografia ottocentesca': ['immagini-arte', 'immagini-rinascimento'],
 'Monotipo': ['immagini-arte'],
 'Mezzatinta': ['immagini-arte', 'immagini-rinascimento'],
 'Incisione vittoriana': ['immagini-arte', 'immagini-rinascimento'],
 'Pittura rupestre': ['immagini-antico'],
 'Vaso greco a figure nere': ['immagini-antico'],
 'Vaso greco a figure rosse': ['immagini-antico'],
 'Mosaico romano': ['immagini-antico'],
 'Mosaico bizantino': ['immagini-antico'],
 'Affresco etrusco': ['immagini-antico'],
 'Affresco romanico': ['immagini-antico'],
 'Rilievo assiro': ['immagini-antico'],
 'Affresco minoico': ['immagini-antico'],
 'Intaglio vichingo': ['immagini-antico'],
 'Bestiario medievale': ['immagini-antico'],
 'Ritratto del Fayyum': ['immagini-antico'],
 'Affresco giottesco': ['immagini-rinascimento', 'immagini-antico'],
 'Tempera fiorentina': ['immagini-rinascimento'],
 'Colore veneziano': ['immagini-rinascimento'],
 'Manierismo': ['immagini-rinascimento'],
 'Vedutismo veneziano': ['immagini-rinascimento'],
 'Paesaggio arcadico': ['immagini-rinascimento'],
 'Natura morta olandese': ['immagini-rinascimento'],
 'Romanticismo nordico': ['immagini-rinascimento'],
 'Luce alla Turner': ['immagini-rinascimento'],
 "Scuola dell'Hudson River": ['immagini-rinascimento'],
 'Pittura di storia': ['immagini-rinascimento'],
 'Macchiaioli': ['immagini-rinascimento', 'immagini-moderno'],
 'Divisionismo': ['immagini-rinascimento', 'immagini-moderno'],
 'Futurismo': ['immagini-moderno'],
 'Metafisica': ['immagini-moderno'],
 'Puntinismo': ['immagini-moderno'],
 'Postimpressionismo': ['immagini-moderno'],
 'Nabis': ['immagini-moderno'],
 'Simbolismo': ['immagini-moderno'],
 'Fotomontaggio dada': ['immagini-moderno', 'immagini-insoliti'],
 'Espressionismo astratto': ['immagini-moderno'],
 'Pittura a campi di colore': ['immagini-moderno'],
 'Astrattismo lirico': ['immagini-moderno'],
 'Arte naïf': ['immagini-moderno'],
 'Realismo americano': ['immagini-moderno'],
 'Iperrealismo': ['immagini-moderno'],
 'Nuova oggettività': ['immagini-moderno'],
 'Realismo magico': ['immagini-moderno'],
 'Minimalismo': ['immagini-moderno'],
 'Spazialismo': ['immagini-moderno'],
 'Informale materico': ['immagini-moderno'],
 'Art brut': ['immagini-moderno', 'immagini-insoliti'],
 'Street art a stencil': ['immagini-moderno'],
 'Graffiti': ['immagini-moderno'],
 'Pop surrealismo': ['immagini-moderno', 'immagini-insoliti'],
 'Thangka tibetano': ['immagini-mondo'],
 'Miniatura persiana': ['immagini-mondo'],
 'Miniatura ottomana': ['immagini-mondo'],
 'Minhwa coreano': ['immagini-mondo'],
 'Emaki giapponese': ['immagini-mondo'],
 'Azulejos': ['immagini-mondo'],
 'Batik': ['immagini-mondo'],
 'Arte popolare messicana': ['immagini-mondo'],
 'Lacca di Palech': ['immagini-mondo'],
 'Lubok russo': ['immagini-mondo'],
 'Pittura etiope': ['immagini-mondo'],
 'Pittura Warli': ['immagini-mondo'],
 'Tessuto wax africano': ['immagini-mondo'],
 'Pittura haitiana': ['immagini-mondo'],
 'Mola panamense': ['immagini-mondo'],
 'Stampa inuit': ['immagini-mondo'],
 'Murale thailandese': ['immagini-mondo'],
 'Wuxia': ['immagini-mondo'],
 'Fumetto bonelliano': ['immagini-fumetti'],
 'Horror a fumetti anni 50': ['immagini-fumetti'],
 'Graphic novel noir': ['immagini-fumetti'],
 'Striscia da quotidiano': ['immagini-fumetti'],
 'Fumetto underground': ['immagini-fumetti'],
 'Fumetto di supereroi': ['immagini-fumetti'],
 'Copertina pulp': ['immagini-fumetti', 'immagini-scritte'],
 'Fumetto umoristico italiano': ['immagini-fumetti'],
 'Shōjo manga': ['immagini-anime', 'immagini-fumetti'],
 'Gekiga': ['immagini-anime', 'immagini-fumetti'],
 'Chibi': ['immagini-anime'],
 'Tavola botanica': ['immagini-arte'],
 'Tavola anatomica': ['immagini-arte'],
 'Tavola ornitologica': ['immagini-arte'],
 'Figurino di moda': ['immagini-arte'],
 'Illustrazione editoriale': ['immagini-arte', 'immagini-scritte'],
 'Fiaba nordica': ['immagini-arte'],
 'Cartone anni 30': ['immagini-cartoni'],
 'Animazione anni 50': ['immagini-cartoni'],
 'Animazione a ritagli': ['immagini-cartoni'],
 'Render in argilla': ['immagini-cartoni'],
 'Giocattolo in vinile': ['immagini-cartoni'],
 'Low poly': ['immagini-cartoni', 'immagini-pixel'],
 'Voxel': ['immagini-cartoni', 'immagini-pixel'],
 'Isometrico': ['immagini-cartoni', 'immagini-pixel'],
 'Cel shading': ['immagini-cartoni'],
 '3D anni 90': ['immagini-cartoni', 'immagini-pixel'],
 'Grafica 8 bit': ['immagini-pixel'],
 'Icona 3D': ['immagini-pixel'],
 'Kawaii': ['immagini-cartoni', 'immagini-anime'],
 'Mattoncini': ['immagini-cartoni'],
 'Carta ritagliata a strati': ['immagini-insoliti'],
 'Silhouette di carta': ['immagini-insoliti'],
 'Origami': ['immagini-insoliti'],
 'Quilling': ['immagini-insoliti'],
 'Feltro ad ago': ['immagini-insoliti', 'immagini-cartoni'],
 'Lavoro a maglia': ['immagini-insoliti'],
 'Punto croce': ['immagini-insoliti'],
 'Patchwork': ['immagini-insoliti'],
 'Statua di marmo': ['immagini-insoliti'],
 'Bronzo': ['immagini-insoliti'],
 'Porcellana bianca e blu': ['immagini-insoliti'],
 'Maiolica': ['immagini-insoliti'],
 'Terracotta robbiana': ['immagini-insoliti', 'immagini-rinascimento'],
 'Tarsia lignea': ['immagini-insoliti', 'immagini-rinascimento'],
 'Pietre dure': ['immagini-insoliti'],
 'Vetro di Murano': ['immagini-insoliti'],
 'Legno intagliato': ['immagini-insoliti'],
 'Insegna al neon': ['immagini-insoliti', 'immagini-scritte'],
 'Scultura di ghiaccio': ['immagini-insoliti'],
 'Manifesto liberty italiano': ['immagini-scritte', 'immagini-moderno'],
 'Poster svizzero': ['immagini-scritte'],
 'Poster di viaggio retrò': ['immagini-scritte'],
 'Insegna dipinta a mano': ['immagini-scritte'],
 'Etichetta vintage': ['immagini-scritte'],
 'Grafica vettoriale piatta': ['immagini-scritte', 'immagini-pixel'],
 'Adesivo': ['immagini-scritte', 'immagini-pixel'],
 'Memphis design': ['immagini-scritte', 'immagini-moderno'],
 'Aerografo anni 80': ['immagini-scritte'],
 'Disegno tecnico': ['immagini-scritte', 'immagini-insoliti'],
 'Mappa antica': ['immagini-scritte', 'immagini-insoliti'],
 'Tatuaggio old school': ['immagini-scritte', 'immagini-insoliti'],
 'Copertina jazz anni 50': ['immagini-scritte'],
 'Poster psichedelico': ['immagini-scritte', 'immagini-moderno'],
 'Fanzine punk': ['immagini-scritte'],
 'Locandina dipinta': ['immagini-scritte'],
 'Logo piatto': ['immagini-scritte'],
 'Carta da parati Arts and Crafts': ['immagini-scritte'],
 'Cyberpunk': ['immagini-insoliti'],
 'Steampunk': ['immagini-insoliti'],
 'Solarpunk': ['immagini-insoliti'],
 'Dieselpunk': ['immagini-insoliti'],
 'Vaporwave': ['immagini-insoliti'],
 'Synthwave': ['immagini-insoliti'],
 'Fantasy oscuro': ['immagini-insoliti', 'immagini-arte'],
 'Horror gotico': ['immagini-insoliti'],
 'Orrore cosmico': ['immagini-insoliti'],
 'Fantascienza retrò': ['immagini-insoliti'],
 'Afrofuturismo': ['immagini-insoliti'],
 'Spazi liminali': ['immagini-insoliti'],
 'Post-apocalittico': ['immagini-insoliti'],
 'Fiaba gotica': ['immagini-insoliti']}

ESEMPI = {'Bianco e nero da strada': ("es.: un incrocio affollato all'ora di punta", 'a busy city crossroads with pedestrians, a cyclist and long shadows'),
 'Film noir': ('es.: un detective sotto un lampione', 'a detective in a trench coat under a streetlamp on a wet night'),
 'Polaroid': ('es.: un gatto sul davanzale', 'a cat sleeping on a sunny windowsill next to a potted plant'),
 'Foto con flash anni 2000': ('es.: amici a una festa in casa', 'friends laughing at a house party holding drinks in a small kitchen'),
 'Foto anni 80': ('es.: una gita al mare in famiglia', 'a family beach day with a striped umbrella and an old car'),
 'Dagherrotipo': ("es.: il ritratto di un signore dell'Ottocento", 'a seated nineteenth-century gentleman with a top hat and a cane'),
 'Ferrotipo al collodio': ('es.: un soldato della guerra civile americana', 'a bearded blacksmith standing in front of his workshop door'),
 'Autocromia': ('es.: un giardino fiorito nel 1910', 'a garden with roses and a woman in a white dress holding a parasol'),
 'Cianotipia': ('es.: felci e fiori di campo', 'ferns and dandelions with a hummingbird'),
 'Infrarosso': ('es.: un viale alberato in campagna', 'a tree-lined country road with a lake and a small chapel'),
 'Lunga esposizione': ('es.: una cascata nel bosco', 'a waterfall flowing over mossy rocks in a forest at dusk'),
 'Macrofotografia': ('es.: una coccinella su una foglia', 'a ladybird on a leaf covered in dew drops'),
 'Diorama in miniatura': ('es.: un porticciolo con le barche', 'a small Italian harbour town with fishing boats and a lighthouse'),
 'Foto di moda': ('es.: una modella con un cappotto rosso', 'a model in a red tailored coat on a concrete staircase'),
 'Foto di cibo': ('es.: un piatto di tagliatelle al ragù', 'a plate of tagliatelle with ragù, fresh basil and grated parmesan'),
 'Foto di prodotto': ('es.: un orologio da polso', 'a wristwatch with a leather strap on a glossy reflective base'),
 'Documentario naturalistico': ('es.: una leonessa nella savana', 'a lioness walking through tall golden grass in the savanna'),
 'Reportage anni 60': ('es.: una manifestazione in piazza', 'a crowded protest march in a city square with banners'),
 'Neon notturno': ('es.: un vicolo di Tokyo sotto la pioggia', 'a narrow Tokyo alley with noodle stalls in the rain at night'),
 'Doppia esposizione': ('es.: un profilo di donna e un bosco', "a woman's profile silhouette blended with a pine forest and birds"),
 'Luce bassa drammatica': ('es.: il volto di un vecchio pescatore', 'the weathered face of an old fisherman with a wool cap'),
 'Luce alta e chiara': ('es.: una colazione su un tavolo bianco', 'a breakfast table with croissants, flowers and a white teapot'),
 'Foto aerea': ('es.: risaie e una strada tortuosa', 'terraced rice fields with a winding road and a small village'),
 'Foto subacquea': ('es.: una tartaruga marina sulla barriera', 'a sea turtle swimming above a colourful coral reef'),
 'Lomografia': ("es.: amici in bicicletta d'estate", 'friends riding bicycles on a summer seaside promenade'),
 'Foto di architettura': ('es.: un museo moderno in cemento', 'a modern concrete museum with a reflecting pool at blue hour'),
 'Spaghetti western': ('es.: un pistolero in una città fantasma', 'a lone gunslinger in a poncho in a dusty ghost town'),
 'Neorealismo': ('es.: un ragazzo con la bicicletta a Roma', 'a boy with a bicycle on a cobbled street in postwar Rome'),
 "Giallo all'italiana": ('es.: un corridoio di un palazzo antico', 'a dark baroque palazzo corridor with mirrors and a half-open door'),
 'Disegno a matita': ('es.: un vecchio con il cappello', 'an elderly fisherman with a weathered face and a knitted cap'),
 'Sanguigna': ('es.: studio di una testa di giovane', "a study of a young woman's head turned in three-quarter view"),
 'Pittura a spatola': ('es.: un porto al tramonto', 'a fishing harbour with moored boats at sunset'),
 'Pastelli a cera': ('es.: una casa con il sole e un cane', 'a house with a garden, a big sun and a happy dog'),
 'Penna a sfera': ('es.: un gatto addormentato', 'a cat sleeping curled up on a cushion'),
 'Gessetti su lavagna': ('es.: il sistema solare per la scuola', 'the solar system with planets and orbits'),
 'Taccuino di viaggio': ('es.: un vicolo di Lisbona', 'a narrow street in Lisbon with a yellow tram and laundry on balconies'),
 'Pastelli morbidi': ('es.: una ballerina dietro le quinte', 'a ballet dancer tying her shoe backstage'),
 'Matite colorate': ('es.: un pettirosso su un ramo', 'a robin perched on a snowy branch with red berries'),
 'Acrilico': ('es.: un paesaggio tropicale', 'a tropical beach with palm trees and a turquoise lagoon'),
 'Encausto': ('es.: un campo di papaveri', 'a field of red poppies under a hazy summer sky'),
 'Grisaille': ('es.: una scena mitologica', 'a mythological scene with a winged horse and a hero'),
 'Disegno a linea continua': ('es.: un volto di donna con fiori', "a woman's face in profile with a flower in her hair"),
 'Pittura su vetro': ('es.: un santo tra i fiori', 'a folk saint surrounded by flowers and birds'),
 'Linoleografia': ('es.: una volpe nel bosco innevato', 'a fox in a snowy forest under the moon'),
 'Xilografia': ('es.: un drago e un cavaliere', 'a knight on horseback facing a dragon near a castle'),
 'Incisione a bulino': ('es.: un ritratto allegorico con cornice', 'an allegorical figure of Fortune standing on a globe'),
 'Serigrafia': ('es.: una diva del cinema ripetuta', 'a glamorous film star portrait repeated in four colour variations'),
 'Litografia ottocentesca': ('es.: una veduta di un porto del Mediterraneo', 'a Mediterranean harbour view with sailing ships and a fortress'),
 'Monotipo': ('es.: ballerine dietro le quinte', 'ballet dancers resting backstage in dim theatre light'),
 'Mezzatinta': ('es.: uno studioso a lume di candela', 'a scholar reading by candlelight among books and a globe'),
 'Incisione vittoriana': ('es.: una locomotiva a vapore', 'a steam locomotive crossing an iron bridge over a river'),
 'Pittura rupestre': ('es.: una caccia al mammut', 'a herd of bison and hunters with spears'),
 'Vaso greco a figure nere': ('es.: Ercole che lotta col leone', 'two warriors fighting with spears and round shields'),
 'Vaso greco a figure rosse': ('es.: un simposio con musici', 'a banquet scene with musicians and reclining guests'),
 'Mosaico romano': ('es.: delfini e pescatori', 'dolphins and fishermen in a boat on the sea'),
 'Mosaico bizantino': ('es.: un imperatore con la corte', 'an emperor and his court holding offerings'),
 'Affresco etrusco': ('es.: danzatori e musici a banchetto', 'dancers and a flute player between leafy trees'),
 'Affresco romanico': ('es.: il Giudizio con angeli', 'a Last Judgement with angels blowing trumpets'),
 'Rilievo assiro': ('es.: una caccia al leone del re', 'a king hunting lions from a horse-drawn chariot'),
 'Affresco minoico': ('es.: il salto del toro', 'acrobats leaping over a charging bull'),
 'Intaglio vichingo': ('es.: un drago sulla prua di una nave', 'a dragon head carved on the prow of a ship'),
 'Bestiario medievale': ('es.: un unicorno e un pellicano', 'a unicorn and a pelican beside a strange whale'),
 'Ritratto del Fayyum': ("es.: un giovane con la corona d'alloro", 'a young man with dark curly hair and a laurel wreath'),
 'Affresco giottesco': ('es.: una processione in città', 'a procession of townspeople entering a medieval city gate'),
 'Tempera fiorentina': ('es.: una dama di profilo', 'a noblewoman in profile with pearls in her braided hair'),
 'Colore veneziano': ('es.: una Venere in un paesaggio', 'a reclining figure in a lush landscape at dusk'),
 'Manierismo': ('es.: una deposizione dalla croce', 'a group of elegant figures in twisting poses on a staircase'),
 'Vedutismo veneziano': ('es.: il Canal Grande con le gondole', 'a grand canal with gondolas and palaces under a bright sky'),
 'Paesaggio arcadico': ('es.: un porto antico al tramonto', 'a classical harbour with temples and ships at sunset'),
 'Natura morta olandese': ('es.: frutta, calici e un limone sbucciato', 'fruit, a silver goblet and a half-peeled lemon on a table'),
 'Romanticismo nordico': ('es.: un viandante su una cima nella nebbia', 'a lone wanderer seen from behind on a rocky peak above the fog'),
 'Luce alla Turner': ('es.: un vascello nella tempesta', 'a sailing ship caught in a storm at sea'),
 "Scuola dell'Hudson River": ('es.: una valle con cascata al tramonto', 'a wild river valley with a waterfall and distant mountains'),
 'Pittura di storia': ("es.: un'incoronazione in una cattedrale", 'a general addressing his troops before a battle'),
 'Macchiaioli': ('es.: una strada di campagna in estate', 'a dusty country road with a cart and cypresses in summer'),
 'Divisionismo': ('es.: un pascolo alpino al sole', 'an alpine pasture with cows grazing under bright sunlight'),
 'Futurismo': ('es.: un tram in corsa nella città', 'a speeding tram and cyclists in a busy city street at night'),
 'Metafisica': ('es.: una piazza deserta al tramonto', 'a lone train passing behind a town square with a classical statue'),
 'Puntinismo': ('es.: una domenica al parco sul fiume', 'people strolling with parasols along a river bank on a sunny afternoon'),
 'Postimpressionismo': ('es.: una natura morta con mele', 'apples, a jug and a white tablecloth on a wooden table'),
 'Nabis': ('es.: una stanza con una lampada accesa', 'a cosy room with a lamp, a patterned sofa and a sleeping cat'),
 'Simbolismo': ('es.: una figura in un bosco al crepuscolo', 'a pale woman holding a lily beside a dark lake at twilight'),
 'Fotomontaggio dada': ('es.: un politico fatto di ingranaggi', 'a businessman whose head is made of gears and newspaper headlines'),
 'Espressionismo astratto': ('es.: un ritratto fatto di gesti', 'a seated woman dissolving into violent brushstrokes'),
 'Pittura a campi di colore': ('es.: un tramonto sul mare', 'a sunset over a calm sea with a low horizon'),
 'Astrattismo lirico': ('es.: un giardino in primavera', 'a spring garden with blossoming trees and a small pond'),
 'Arte naïf': ('es.: una festa di paese', 'a village festival with a church, market stalls and dancing people'),
 'Realismo americano': ('es.: una tavola calda di notte', 'a corner diner at night with a few customers seen through the window'),
 'Iperrealismo': ('es.: una moto cromata davanti a una vetrina', 'a chrome motorcycle parked in front of a shop window reflecting the street'),
 'Nuova oggettività': ('es.: un ritratto in un caffè berlinese', 'a journalist with a monocle sitting at a café table'),
 'Realismo magico': ('es.: una casa con il mare in salotto', 'a quiet living room where a calm sea fills the floor'),
 'Minimalismo': ('es.: una barca sola sul lago', 'a single small boat on a vast still lake'),
 'Spazialismo': ('es.: una costellazione sopra la città', 'a constellation of stars above a sleeping city'),
 'Informale materico': ('es.: un paesaggio dopo la guerra', 'a ruined landscape after a war under a heavy sky'),
 'Art brut': ('es.: una città immaginaria piena di scritte', 'an imaginary city full of towers, trains and tiny people'),
 'Street art a stencil': ('es.: una bambina con un palloncino', 'a little girl reaching for a red heart-shaped balloon'),
 'Graffiti': ('es.: un drago su un muro di periferia', 'a dragon on a concrete wall beside an underpass'),
 'Pop surrealismo': ('es.: una bambola in un bosco di dolci', 'a big-eyed girl with a tiny deer in a candy forest'),
 'Thangka tibetano': ('es.: una figura meditante tra le nuvole', 'a meditating figure on a lotus throne surrounded by clouds and mountains'),
 'Miniatura persiana': ('es.: un poeta in un giardino fiorito', 'a poet reading to friends in a blossoming palace garden'),
 'Miniatura ottomana': ('es.: un corteo davanti a una moschea', "a sultan's procession passing in front of a domed mosque"),
 'Minhwa coreano': ('es.: una tigre buffa sotto un pino', 'a funny tiger and a magpie under a pine tree'),
 'Emaki giapponese': ('es.: la vita in un palazzo di corte', 'courtiers and musicians inside an open-roofed palace with a garden'),
 'Azulejos': ('es.: un veliero in porto', 'a sailing ship entering a harbour with a city on the hills'),
 'Batik': ('es.: due pavoni tra i fiori', 'two peacocks among flowering vines and small birds'),
 'Arte popolare messicana': ('es.: un giaguaro fantastico', 'a fantastic winged jaguar covered in patterns'),
 'Lacca di Palech': ('es.: un uccello di fuoco nel bosco', 'a firebird flying over a troika in a winter forest'),
 'Lubok russo': ('es.: un orso che balla alla fiera', 'a dancing bear and musicians at a village fair'),
 'Pittura etiope': ('es.: un re a cavallo con il suo seguito', 'a king on horseback with his followers under parasols'),
 'Pittura Warli': ('es.: una danza in cerchio nel villaggio', 'villagers dancing in a circle around a tree with animals nearby'),
 'Tessuto wax africano': ('es.: un ritratto tra motivi a cerchi', 'a woman in a headwrap against bold circular patterns'),
 'Pittura haitiana': ('es.: un mercato nella giungla', 'a busy market under banana trees and palms'),
 'Mola panamense': ('es.: un pappagallo tra le foglie', 'a parrot perched among leaves and flowers'),
 'Stampa inuit': ('es.: una civetta artica', 'a snowy owl with spread wings'),
 'Murale thailandese': ('es.: una processione di elefanti', 'a royal procession of elephants and dancers near a temple'),
 'Wuxia': ('es.: un duello sulle cime dei bambù', 'two swordsmen dueling on top of a swaying bamboo forest'),
 'Fumetto bonelliano': ('es.: un detective in un vicolo nebbioso', 'a detective in a trench coat in a foggy London alley at night'),
 'Horror a fumetti anni 50': ('es.: uno scheletro che esce dalla bara', 'a skeleton rising from an open coffin in a candlelit crypt'),
 'Graphic novel noir': ('es.: una donna sotto un lampione nella pioggia', 'a woman in a raincoat under a street lamp in heavy rain'),
 'Striscia da quotidiano': ('es.: un gatto pigro e il suo padrone', 'a lazy cat and its owner arguing in a small kitchen'),
 'Fumetto underground': ('es.: un hippie su un furgone pieno di gatti', 'a hippie driving a battered van full of cats through the desert'),
 'Fumetto di supereroi': ("es.: un'eroina in volo tra i grattacieli", 'a caped heroine flying between skyscrapers during a thunderstorm'),
 'Copertina pulp': ('es.: un aviatore attaccato da una piovra gigante', 'an aviator escaping a giant octopus attacking a seaplane'),
 'Fumetto umoristico italiano': ('es.: una sagra di paese con un maiale in fuga', 'a crowded Italian village festival with a runaway pig'),
 'Shōjo manga': ('es.: una violinista tra petali di rosa', 'a young violinist on a balcony among falling rose petals'),
 'Gekiga': ('es.: un samurai ferito sotto la pioggia', 'a wounded ronin walking along a muddy road in pouring rain'),
 'Chibi': ('es.: un cavaliere piccolissimo su un pony', 'a tiny knight with a huge helmet riding a round pony'),
 'Tavola botanica': ('es.: un carciofo con fiore, foglie e semi', 'an artichoke plant with flower, leaves, roots and cut seed pod'),
 'Tavola anatomica': ("es.: l'anatomia di un drago", 'the anatomy of a dragon with skeleton, muscles and wing structure'),
 'Tavola ornitologica': ('es.: due martin pescatori su un ramo', 'a pair of kingfishers perched on a branch over a stream'),
 'Figurino di moda': ('es.: un abito da sera rosso con mantello', 'a woman in a flowing red evening gown with a long cape'),
 'Illustrazione editoriale': ('es.: un uomo che pesca dentro una lampadina', 'a tiny man fishing inside a giant light bulb'),
 'Fiaba nordica': ('es.: un troll gigante in un bosco di abeti', 'a giant mossy troll and a small princess in a pine forest'),
 'Cartone anni 30': ('es.: un pianoforte che balla con una teiera', 'a dancing piano and a cheerful teapot on a vaudeville stage'),
 'Animazione anni 50': ('es.: un gatto ladro sui tetti di notte', 'a cat burglar sneaking across slanted rooftops at night'),
 'Animazione a ritagli': ('es.: una volpe che ruba la luna', 'a fox stealing the moon from a paper sky'),
 'Render in argilla': ('es.: una villa moderna sulla scogliera', 'a modern villa on a cliff with a car parked outside'),
 'Giocattolo in vinile': ('es.: un orsetto astronauta da collezione', 'a collectible bear astronaut toy with a round helmet'),
 'Low poly': ('es.: una volpe in un bosco autunnale', 'a fox standing in an autumn forest next to a lake'),
 'Voxel': ("es.: un'isola volante con un castello", 'a floating island with a small castle and a waterfall'),
 'Isometrico': ("es.: un appartamento visto dall'alto", 'a cozy two-room apartment with a home office and plants'),
 'Cel shading': ('es.: un giovane pirata sul ponte della nave', 'a young pirate on the deck of a ship under a bright sky'),
 '3D anni 90': ('es.: un corridoio di astronave con un robot', 'a spaceship corridor with a robot guard and blinking panels'),
 'Grafica 8 bit': ('es.: un cavaliere che salta tra piattaforme', 'a knight jumping between floating platforms over lava'),
 'Icona 3D': ("es.: un razzo come icona di un'app", 'a rocket icon with a round window and soft flames'),
 'Kawaii': ('es.: una colazione con tazze sorridenti', 'a breakfast table where the toast, egg and cups have smiling faces'),
 'Mattoncini': ('es.: una nave pirata nella baia', 'a pirate ship and harbour town built from toy bricks'),
 'Carta ritagliata a strati': ('es.: una valle di montagna al tramonto', 'a mountain valley with a river and pine forests at sunset'),
 'Silhouette di carta': ('es.: una coppia che balla sotto un albero', 'a couple dancing under a tree with birds in the branches'),
 'Origami': ('es.: una gru e un drago di carta', 'a crane and a dragon flying over folded paper mountains'),
 'Quilling': ('es.: un pavone con la coda aperta', 'a peacock with its tail fully open among flowers'),
 'Feltro ad ago': ('es.: una volpe che dorme raggomitolata', 'a sleeping fox curled up on a mossy stump'),
 'Lavoro a maglia': ('es.: una casetta nella neve', 'a small cottage with a smoking chimney in a snowy landscape'),
 'Punto croce': ('es.: un cesto di fragole', 'a basket of strawberries with a small bird and flowers'),
 'Patchwork': ('es.: una fattoria con il granaio rosso', 'a farm with a red barn, fields and a windmill'),
 'Statua di marmo': ('es.: un astronauta come statua classica', 'an astronaut in a spacesuit sculpted as a classical statue'),
 'Bronzo': ('es.: un cavallo impennato', 'a rearing horse on a stone pedestal'),
 'Porcellana bianca e blu': ('es.: un paesaggio con pagoda e ponte', 'a landscape with a pagoda, a bridge and willow trees'),
 'Maiolica': ('es.: un piatto con un mito antico', 'an ancient myth with gods and a chariot painted on a plate'),
 'Terracotta robbiana': ('es.: una madre con il bambino', 'a mother holding a child surrounded by angels'),
 'Tarsia lignea': ('es.: uno studiolo con libri e strumenti', 'a study cabinet with books, a lute and an hourglass'),
 'Pietre dure': ('es.: un ramo con frutti e uccellini', 'a branch with fruits, butterflies and a small bird'),
 'Vetro di Murano': ('es.: un pesce rosso tra le alghe', 'a goldfish swimming among seaweed and bubbles'),
 'Legno intagliato': ('es.: un gufo su un ramo', 'an owl perched on a gnarled branch'),
 'Insegna al neon': ('es.: un gatto con una tazza di caffè', 'a cat sitting next to a steaming coffee cup'),
 'Scultura di ghiaccio': ('es.: un cigno con le ali aperte', 'a swan with open wings on a frozen pedestal'),
 'Manifesto liberty italiano': ('es.: pubblicità di un liquore', 'an advertisement for a herbal liqueur with a woman holding a glass'),
 'Poster svizzero': ('es.: manifesto di un concerto', 'a concert poster with a grand piano seen from above'),
 'Poster di viaggio retrò': ('es.: la costiera amalfitana', 'the Amalfi coast with a seaside village and a sailing boat'),
 'Insegna dipinta a mano': ("es.: l'insegna di una barberia", 'the sign of an old barber shop with ornate lettering'),
 'Etichetta vintage': ("es.: l'etichetta di una marmellata", 'a label for orange marmalade with oranges and a sailing ship'),
 'Grafica vettoriale piatta': ('es.: una persona che lavora al computer', 'a person working on a laptop at a desk with plants'),
 'Adesivo': ('es.: un panda che mangia ramen', 'a panda eating a bowl of ramen with chopsticks'),
 'Memphis design': ('es.: un soggiorno con mobili colorati', 'a living room with colourful geometric furniture and a lamp'),
 'Aerografo anni 80': ("es.: un'auto sportiva al tramonto", 'a sports car on a coastal road at sunset with palm trees'),
 'Disegno tecnico': ('es.: un motore a vapore in sezione', 'a steam engine shown in section and exploded view'),
 'Mappa antica': ("es.: la mappa di un'isola fantastica", 'an imaginary island with mountains, castles and harbours'),
 'Tatuaggio old school': ("es.: un'aquila con un pugnale", 'an eagle clutching a dagger with a ribbon banner'),
 'Copertina jazz anni 50': ('es.: un trombettista nel fumo', 'a trumpet player in a smoky club under a single spotlight'),
 'Poster psichedelico': ('es.: un concerto rock al parco', 'a rock concert in a park with a giant blooming flower'),
 'Fanzine punk': ('es.: una band che suona in cantina', 'a band playing in a crowded basement club'),
 'Locandina dipinta': ("es.: un film d'avventura nella giungla", 'an adventure film in the jungle with explorers and a temple'),
 'Logo piatto': ('es.: logo di una caffetteria', 'a logo for a coffee shop combining a cup and a leaf'),
 'Carta da parati Arts and Crafts': ('es.: un motivo di uccelli e melograni', 'a repeating pattern of birds, pomegranates and vines'),
 'Cyberpunk': ('es.: una hacker in un mercato notturno', 'a hacker with a cybernetic arm in a crowded night market'),
 'Steampunk': ("es.: un'aeronave che attracca a una torre", 'an airship docking at a brass clock tower above Victorian London'),
 'Solarpunk': ('es.: una città sul mare con giardini pensili', 'a seaside city with hanging gardens and solar sail boats'),
 'Dieselpunk': ('es.: uno zeppelin corazzato sopra una città', 'an armoured zeppelin over a monumental industrial city'),
 'Vaporwave': ('es.: un delfino che salta su una griglia rosa', 'a dolphin leaping over a pink grid ocean at sunset'),
 'Synthwave': ("es.: un'auto sportiva verso il tramonto", 'a sports car driving toward a striped neon sunset on an empty highway'),
 'Fantasy oscuro': ('es.: un cavaliere davanti a un trono in rovina', 'a lone knight facing a ruined throne in a dark cathedral'),
 'Horror gotico': ('es.: un vampiro sulla scala di un castello', 'a vampire on the grand staircase of a candlelit castle'),
 'Orrore cosmico': ("es.: una barca davanti a un'entità gigantesca", 'a small fishing boat before a colossal shape rising from the sea'),
 'Fantascienza retrò': ('es.: un razzo che atterra su un pianeta rosso', 'a finned rocket landing on a red desert planet with two moons'),
 'Afrofuturismo': ('es.: una regina guerriera in una città futura', 'a warrior queen in golden armour above a futuristic African city'),
 'Spazi liminali': ('es.: una piscina coperta deserta', 'an empty indoor swimming pool with tiled walls at night'),
 'Post-apocalittico': ('es.: una città sommersa dalla sabbia', 'a ruined highway overpass half buried in sand with a lone scavenger'),
 'Fiaba gotica': ('es.: una bambina con una lanterna nel bosco', 'a pale girl with a lantern walking through a crooked moonlit forest')}


