"""Stili FLUX.3 scelti a occhio fra molte prove, tutti col solo prompt.
- STILI, ESEMPI, GRUPPI_STILI: come stili_flux3.py.
- SOGGETTI: nomi e sinonimi che possono essere il soggetto dell'immagine (pittori, oggetti): contano solo con «stile X» o «alla X».
- TOLTI: stili tolti dal menu lo stesso giorno -> stile che ne prende i nomi ("" = nessuno). I loro alias restano in llama-swap. """

STILI = [('img-flux3-klein',
  '🦁',
  'Mattoni smaltati babilonesi',
  '3m30',
  'mattoni blu, leoni dorati',
  '',
  'Ancient Babylonian glazed brick relief from the sixth century BC: figures built in low moulded relief across many rectangular bricks, the joints '
  'visible as a fine regular grid, glossy glazes pooling at the edges, a deep cobalt and lapis blue background with golden yellow, cream white and '
  'turquoise accents, borders of white daisy rosettes and geometric bands above and below, strict side profiles in calm procession, small chips and '
  'crazing in the glaze, the monumental flatness of a royal processional wall.',
  'Rilievi a mattoni blu cobalto con animali dorati in fila e bordi di rosette; su FLUX.3 klein, solo prompt',
  ['Ishtar Gate', 'porta di Ishtar', 'babilonese', 'arte babilonese', 'glazed brick relief']),
 ('img-flux3-klein',
  '🗿',
  'Bronzetto nuragico',
  '3m30',
  'figurine di bronzo allungate',
  '',
  'Nuragic bronze figurine from Iron Age Sardinia, cast by the lost-wax method: a small elongated and highly stylised form with tubular limbs, big '
  'round disc eyes, a ridge-like nose and a solemn frontal pose, details incised as simple parallel lines and dots, rough granular bronze surface '
  'with dark brown metal and soft green patina in the hollows, mounted on a small plain stone base, museum photograph with a neutral grey background '
  'and raking light that models the archaic silhouette.',
  'Figurine allungate in bronzo con occhi a disco, armi e navicelle, stilizzatissime; su FLUX.3 klein, solo prompt',
  ['bronzetti nuragici', 'nuragico', 'arte nuragica', 'bronzetto sardo', 'Nuragic bronze']),
 ('img-flux3-klein',
  '🦌',
  'Oro degli Sciti',
  '3m30',
  'oro sbalzato delle steppe',
  '',
  'Scythian goldwork in the animal style of the ancient Eurasian steppes: a thick gold plaque in hammered repoussé relief, the form curled into a '
  'compact silhouette, muscles rendered as smooth bevelled planes meeting at sharp ridges, antlers, manes and tails turned into rows of rhythmic '
  'scrolls, tiny punched dots and granulation, small turquoise inlays, warm buttery high-karat gold with scratches and soft wear, photographed on a '
  'black museum background with dramatic side light.',
  "Placche d'oro sbalzato con cervi rannicchiati e animali in lotta, stile delle steppe; su FLUX.3 klein, solo prompt",
  ['arte scita', 'sciti', 'oro scita', 'arte delle steppe', 'Scythian gold']),
 ('img-flux3-klein',
  '🐴',
  'Ricalco su pietra',
  '3m30',
  'figure bianche su nero',
  '',
  'Chinese stone rubbing in the Han dynasty tradition: ink tamped on thin paper laid over a carved stone slab, figures appearing as flat white and '
  'pale grey silhouettes with fine incised lines against a mottled black ink ground, irregular speckles, cracks and worn patches of the stone '
  'showing through, strict side views arranged on horizontal ground lines, no perspective and no shading, strong two-tone contrast, the soft fibrous '
  'texture of old xuan paper with slightly uneven edges.',
  "Figure bianche su nero ottenute sfregando l'inchiostro su carta stesa su un rilievo; su FLUX.3 klein, solo prompt",
  ['stone rubbing', 'ricalco di rilievo', 'frottage di pietra', 'sfregamento su pietra']),
 ('img-flux3-klein',
  '🏺',
  'Ceramica Maya',
  '3m30',
  'linea nera e rossa, glifi',
  '',
  'Classic Maya painted ceramic vase shown as an unrolled scene: figures outlined in supple calligraphic black brush lines of varying width, flat '
  'washes of brick red, orange and dark brown on a warm cream slip, profile faces with sloping foreheads, large feathered headdresses and jade '
  'ornaments, columns of square glyph blocks between the figures, a red band framing top and bottom, slightly burnished surface with fine cracks and '
  'worn pigment, the ceremonial flatness of a court scene.',
  'Scene di corte e dèi in linea calligrafica nera e rossa su crema, con glifi; su FLUX.3 klein, solo prompt',
  ['Maya pottery', 'vaso maya', 'maya', 'arte maya', 'pittura maya']),
 ('img-flux3-klein',
  '🐦',
  'Linee di Nazca',
  '3m30',
  'linee enormi nel deserto',
  '',
  'Giant geoglyph in the manner of the Nazca lines, seen in a high aerial photograph: the subject drawn as one continuous pale line of constant '
  'width, cleared into a reddish brown stony desert plain, simplified to a few geometric curves, spirals and parallel strokes, enormous scale with '
  'faint vehicle tracks and dry stream beds crossing the ground, low sun casting tiny shadows along the furrows, dusty ochre, rust and sand colours, '
  'slight atmospheric haze, documentary survey photography.',
  "Sagome enormi a linea unica tracciate nel deserto, viste dall'alto; su FLUX.3 klein, solo prompt",
  ['Nazca', 'linee di Nazca', 'Nazca lines', 'geoglifi', 'geoglifo']),
 ('img-flux3-klein',
  '🐫',
  'Scuola di Baghdad',
  '3m30',
  'miniatura araba vivace',
  '',
  'Arab miniature of the thirteenth-century Baghdad school on aged paper: lively figures in robes covered with curling scroll-like folds, dark '
  'expressive eyes and gesturing hands, gold halos behind the heads, no sky and almost no background, only a thin strip of grass as ground line, a '
  'few stylised plants, palette of brick red, olive green, blue, ochre and gold leaf with fine black outlines, a line of Arabic script above, worn '
  'edges, stains and flaked pigment.',
  'Miniatura araba vivace: gruppi di mercanti e cammelli senza sfondo, vesti a pieghe ricciute; su FLUX.3 klein, solo prompt',
  ['Baghdad School', 'miniatura araba', 'al-Wasiti', 'miniatura abbaside']),
 ('img-flux3-klein',
  '🌿',
  'Erbario medievale',
  '3m30',
  'piante dei codici di salute',
  '',
  'Illustration from a medieval health handbook of the late fourteenth century, northern Italian: a naive ink drawing with delicate transparent '
  'washes on cream parchment, one large stylised plant or scene centred on a narrow strip of green ground, simple figures in hooded tunics and long '
  'gowns, tilted perspective, muted sage green, rose, pale blue and brown with a touch of gold, a thin red ruled frame, a few lines of Gothic '
  'handwriting below, parchment stains and slightly faded colour.',
  'Piante e mestieri dei codici di salute (Tacuinum), disegno ingenuo e tinte tenui; su FLUX.3 klein, solo prompt',
  ['Tacuinum Sanitatis', 'medieval herbal', 'erbario miniato', 'erbario']),
 ('img-flux3-klein',
  '💀',
  'Danza macabra',
  '3m30',
  'scheletri che ballano',
  '',
  'Late medieval Danse Macabre as a hand-coloured woodcut from about 1490: grinning skeletons and living figures linked in a procession, thick '
  'angular black contour lines, sparse parallel hatching, jagged drapery folds, a shallow stage-like ground with a few tufts of grass, flat washes '
  'of ochre, dull red, moss green and grey applied loosely by hand, rag paper with uneven inking, broken lines and wormholes, a grim but ironic '
  'mood, a simple architectural frame around the scene.',
  'Scheletri ballerini che trascinano re e contadini, affresco o xilografia; su FLUX.3 klein, solo prompt',
  ['danse macabre', 'danza macabra', 'dance of death', 'danza della morte']),
 ('img-flux3-klein',
  '📿',
  'Smalto di Limoges',
  '3m30',
  'smalto blu su rame dorato',
  '',
  'Medieval Limoges champlevé enamel plaque from about 1200: gilded copper with sunken cells filled with opaque glass enamel in lapis blue, '
  'turquoise, green, white and a little red, colours blending softly from blue to white inside one cell, figures engraved in the gilt metal with '
  'applied relief heads, background covered with scrolling foliage and round rosettes, a beaded border with small rivets, polished worn gold at the '
  'edges, tiny losses in the enamel, soft museum lighting on precious metalwork.',
  'Rame dorato con campi di smalto blu, verde e bianco, figure a rilievo; su FLUX.3 klein, solo prompt',
  ['Limoges enamel', 'champlevé', 'smalto champlevé', 'smalto medievale']),
 ('img-flux3-klein',
  '🐸',
  'Bosch',
  '3m30',
  'mostri e strutture assurde',
  '',
  "Early Netherlandish oil painting on oak panel in the manner of Hieronymus Bosch, about 1500: a wide bird's-eye landscape teeming with tiny pale "
  'figures, hybrid creatures, egg shapes, giant fruit and impossible pink and blue structures, thin luminous glazes, crisp miniature detail '
  'everywhere, cool green meadows, milky blue distance, coral pink and small flames against smoky darkness, deadpan absurd humour mixed with menace, '
  'fine craquelure in the varnish, every corner filled with its own small enigmatic episode.',
  'Paesaggi brulicanti di ibridi, demoni e strutture assurde, smalti chiari; su FLUX.3 klein, solo prompt',
  ['Hieronymus Bosch', 'Boschian', 'giardino delle delizie']),
 ('img-flux3-klein',
  '🎿',
  'Bruegel',
  '3m30',
  "villaggi affollati dall'alto",
  '',
  'Flemish Renaissance oil painting on panel in the manner of Pieter Bruegel the Elder, 1560s: high viewpoint over a broad landscape with many small '
  'sturdy figures busy with everyday life, rounded simplified bodies in plain wool clothing, flat patches of brick red, ochre, brown and off-white, '
  'dark bare trees in silhouette, receding diagonals leading to a pale greenish horizon, thin paint with the warm ground showing through, humorous '
  'anecdotal detail, calm wintry light, fine craquelure of an old panel.',
  "Scene di villaggio dall'alto, folle di contadini, neve e colori di terra; su FLUX.3 klein, solo prompt",
  ['Pieter Bruegel', 'Brueghel', 'Bruegel il Vecchio']),
 ('img-flux3-klein',
  '🍇',
  'Arcimboldo',
  '3m30',
  'teste fatte di frutta',
  '',
  'Mannerist oil painting in the manner of Giuseppe Arcimboldo, about 1570: the form composed entirely of tightly packed objects that together build '
  'the likeness, such as fruit, flowers, roots, leaves, fish or books, each piece painted with the precision of a botanical study, glossy highlights '
  'and deep modelled shadows, saturated reds, oranges, greens and golds emerging from a plain almost black background, bust-length composition in '
  'three-quarter or profile view, playful courtly strangeness, smooth glazed surface with fine craquelure.',
  'Teste composte di frutta, fiori, pesci o libri su fondo scuro; su FLUX.3 klein, solo prompt',
  ['Giuseppe Arcimboldo', 'Arcimboldi', 'testa composta', 'Arcimboldesque']),
 ('img-flux3-klein',
  '🦚',
  'Grottesche',
  '3m30',
  'tralci, sfingi e maschere',
  '',
  'Italian Renaissance grotesque wall decoration in fresco, about 1520: a symmetrical candelabra-like arrangement of thin stems, scrolling acanthus, '
  'masks, winged sphinxes, garlands, small birds, urns and tiny framed medallions floating on a white plaster ground, light calligraphic brushwork, '
  'weightless structures joined by threads and ribbons, palette of terracotta red, ochre, olive green, pale blue and black, delicate shading, thin '
  'painted borders in red and gold, faded patches and hairline cracks in the old plaster.',
  'Decorazione a candelabra su fondo bianco: sfingi, tralci, maschere, uccelli; su FLUX.3 klein, solo prompt',
  ['grottesca', 'decorazione a grottesche', 'grottesche', 'grotesque ornament', 'raffaellesche']),
 ('img-flux3-klein',
  '⚡',
  'El Greco',
  '3m30',
  'figure allungate, cieli lividi',
  '',
  'Spanish Mannerist oil painting in the manner of El Greco, about 1600: elongated flame-like figures with small heads and long expressive hands, '
  'twisting upward movement, flickering broken highlights as if lit by lightning, cold acid palette of steel blue, lemon yellow, crimson, olive '
  'green and silvery white over dark grounds, loose visible brushwork, crumpled metallic draperies, a turbulent sky of torn clouds pressing close to '
  'the figures, compressed space without clear depth, intense spiritual fervour.',
  'Figure a fiamma, cieli di tempesta, verdi e blu lividi; su FLUX.3 klein, solo prompt',
  ['Theotokopoulos']),
 ('img-flux3-klein',
  '🧔',
  'Rembrandt',
  '3m30',
  'ombra bruna, luce dorata',
  '',
  'Dutch Golden Age oil painting in the manner of Rembrandt, 1650s: deep warm chiaroscuro where the subject emerges from brown darkness into a '
  'single soft golden light, thick crusty impasto in the highlights, thin transparent glazes in the shadows, rough broken brushwork scratched with '
  'the brush handle, palette of umber, burnt sienna, ochre, dull red and lead white, humble worn textures, lost edges dissolving into the '
  'background, quiet psychological intimacy, aged golden varnish and canvas texture.',
  'Ombra bruna e dorata, volti segnati, impasto spesso nelle luci; su FLUX.3 klein, solo prompt',
  ['Rembrandt van Rijn', 'luce alla Rembrandt']),
 ('img-flux3-klein',
  '🍋',
  'Bodegón spagnolo',
  '3m30',
  'oggetti umili su fondo nero',
  '',
  'Spanish Baroque bodegón in oil on canvas, about 1610: a few humble things placed with severe order on a bare stone ledge or hung from strings, '
  'set against a pitch-black void, hard raking light from the left giving sharp edges and sculptural volume, matt earthy textures of clay, pewter, '
  'bread, cloth and rind rendered with austere precision, restrained palette of ochre, dusty green, pale yellow, brown and grey, wide empty space, '
  'silent and almost mystical stillness.',
  'Pochi oggetti umili su un davanzale, fondo nero, luce secca; su FLUX.3 klein, solo prompt',
  ['bodegon', 'natura morta spagnola', 'Spanish still life', 'Zurbarán']),
 ('img-flux3-klein',
  '👼',
  'Affresco a soffitto',
  '3m30',
  'cieli aperti visti dal basso',
  '',
  'Baroque illusionistic ceiling fresco seen straight from below: painted architecture with balustrades, columns and cornices opening onto a '
  'luminous sky, figures floating on banks of cloud in steep foreshortening, draperies billowing, the composition spiralling toward a bright golden '
  'centre, light airy fresco colours of pale blue, peach, rose, soft yellow and warm white with darker tones only at the edges, gilded stucco '
  'framing, matt plaster surface with faint seams, theatrical sense of infinite height.',
  'Cieli aperti con figure in volo viste dal basso, finte architetture; su FLUX.3 klein, solo prompt',
  ['ceiling fresco', 'soffitto affrescato', 'quadratura barocca', 'Tiepolo', 'sotto in su']),
 ('img-flux3-klein',
  '📌',
  "Trompe-l'œil",
  '3m30',
  'oggetti finti che sembrano veri',
  '',
  "Trompe-l'œil oil painting in the seventeenth-century letter-rack tradition: hyper-precise life-size illusion in very shallow space, everything "
  'seen frontally against a flat board of worn pine planks with knots and nail holes, red leather straps and brass tacks, crisp cast shadows from a '
  'single light at upper left that make the edges seem to lift off the surface, curled paper corners, smooth invisible brushwork, natural browns, '
  'cream, faded red and dull green, playful visual deception.',
  'Oggetti dipinti che sembrano veri: lettere appuntate, nicchie, finestre finte; su FLUX.3 klein, solo prompt',
  ["trompe l'oeil", 'trompe loeil', 'inganno ottico dipinto', 'quodlibet']),
 ('img-flux3-klein',
  '🏰',
  'Piranesi',
  '3m30',
  'carceri e scale immense',
  '',
  'Eighteenth-century etching in the manner of Giovanni Battista Piranesi: colossal architecture seen from a very low diagonal viewpoint, tiny '
  'figures giving the scale, dense networks of wiry etched lines, deep bitten blacks and layered cross-hatching, rough scribbled textures of ruined '
  'masonry, stairways, vaults and beams receding without end, beams of pale light cutting through gloom, black ink on warm ivory laid paper with a '
  'plate mark and wide margins, sublime oppressive grandeur.',
  'Acqueforti di carceri immense: scale, ponti, catene, archi senza fine; su FLUX.3 klein, solo prompt',
  ['Giovanni Battista Piranesi', "carceri d'invenzione", 'incisione di Piranesi']),
 ('img-flux3-klein',
  '🏺',
  'Neoclassicismo',
  '3m30',
  'contorni netti, toghe',
  '',
  'French Neoclassical oil painting of the 1780s in the manner of Jacques-Louis David: clear frieze-like composition parallel to the picture plane, '
  'firm sculptural contours, polished enamel-smooth surface without visible brushstrokes, cool even light from one side against a sober dark '
  'architectural background, restrained palette of grey stone, white, deep red and muted blue, carefully studied drapery folds and antique '
  'furnishings, noble controlled gestures, severe geometry, moral gravity and theatrical stillness.',
  'Alla David: composizione da bassorilievo, contorni netti, luce fredda, toghe; su FLUX.3 klein, solo prompt',
  ['Neoclassicism', 'neoclassico francese', 'Jacques-Louis David', 'Ingres']),
 ('img-flux3-klein',
  '🌑',
  'Goya nero',
  '3m30',
  'neri e volti deformi',
  '',
  "Spanish painting in the manner of Goya's late black murals, about 1820: oil applied directly on plaster with brutal sweeping strokes, scraped "
  'with knife and rags, almost monochrome blacks, earthy browns, dirty ochres and raw bony whites with rare touches of dull red, distorted mask-like '
  'faces with gaping mouths, heavy masses crowded to one side of an empty brown space, coarse cracked surface, murky light without source, a '
  'nightmare mood of dread and bitter irony.',
  'Volti deformi e folle cupe, neri, terre e bianchi raschiati; su FLUX.3 klein, solo prompt',
  ['pitture nere', 'Goya', 'Francisco Goya', 'Black Paintings']),
 ('img-flux3-klein',
  '🔥',
  'William Blake',
  '3m30',
  'corpi visionari e fiamme',
  '',
  'Visionary relief etching finished in watercolour in the manner of William Blake, 1790s: muscular weightless figures with flowing hair and '
  'clinging drapery, sinuous pen outlines, symmetrical flame-like composition, radiant suns, clouds and fire, mottled printed colour with watery '
  'washes of orange, rose, gold, indigo and deep green, grainy blotted texture, little depth, curling vegetal borders and tendrils, cream wove '
  'paper, a prophetic and mystical mood between illuminated book and dream.',
  'Acquerelli visionari: corpi muscolosi e fluttuanti, sole e fiamme, contorno a penna; su FLUX.3 klein, solo prompt',
  ['Blake', 'acquerello visionario']),
 ('img-flux3-klein',
  '🐎',
  'Romanticismo francese',
  '3m30',
  'movimento e rossi accesi',
  '',
  'French Romantic oil painting of the 1830s in the manner of Eugène Delacroix: turbulent diagonal composition full of movement, loose energetic '
  'brushwork with broken strokes of pure colour side by side, glowing crimson, emerald, orange and deep blue against smoky browns, flickering '
  'highlights on silk, metal and skin, restless sky and dust, contours dissolved in colour, exotic richness of fabric, high drama and passion, thick '
  'paint in the lights and warm transparent shadows.',
  'Alla Delacroix: movimento, rossi accesi, cavalli, tumulto, pennellata libera; su FLUX.3 klein, solo prompt',
  ['French Romanticism', 'Delacroix', 'Eugène Delacroix', 'Géricault']),
 ('img-flux3-klein',
  '🕌',
  'Orientalismo',
  '3m30',
  'cortili e luce abbagliante',
  '',
  'Nineteenth-century academic Orientalist oil painting: meticulous almost photographic finish, strong southern sunlight falling in sharp patches '
  'into cool shaded courtyards, carved wooden lattices, patterned tiles, inlaid wood, carpets and embroidered textiles rendered with minute detail, '
  'rich palette of turquoise, saffron, carmine, ivory and dusty rose, smooth porcelain-like surface, carefully staged composition with deep '
  'perspective through arches, thin blue smoke and dust in the light, calm theatrical exoticism of a Paris Salon picture.',
  'Mercati, deserti e cortili con precisione quasi fotografica e luce abbagliante; su FLUX.3 klein, solo prompt',
  ['Orientalism', 'pittura orientalista', 'orientalista', 'Gérôme']),
 ('img-flux3-klein',
  '🌋',
  'Scuola di Posillipo',
  '3m30',
  'golfo, pini e luce calda',
  '',
  'Romantic landscape painting of the Posillipo school, Naples, 1820s to 1840s: small oil on paper study painted outdoors, luminous Mediterranean '
  'light at sunrise or sunset, honey-coloured haze melting into pale blue and pink sky, umbrella pines and agaves framing the view, calm water with '
  'long reflections, tiny quick figures in local dress, fluid delicate brushwork with lively dabs of white and red, warm golden, turquoise and '
  'violet tones, nostalgic poetic calm of a Grand Tour souvenir.',
  'Vedute romantiche del golfo, luce calda, barche, pini e Vesuvio; su FLUX.3 klein, solo prompt',
  ['School of Posillipo', 'Posillipo', 'veduta napoletana', 'vedutismo napoletano', 'Gigante']),
 ('img-flux3-klein',
  '🌾',
  'Ambulanti russi',
  '3m30',
  'realismo sociale russo',
  '',
  'Russian realist oil painting of the 1870s in the tradition of the Peredvizhniki: honest large-scale narrative scene with individual weathered '
  'faces and patched clothing, wide flat landscape under a high pale sky, solid academic drawing softened by broad confident brushwork, restrained '
  'natural palette of grey, brown, straw yellow, dull green and faded blue, diffuse northern daylight, mud, snow and rough wood rendered with '
  'weight, empathetic social observation, quiet dignity and melancholy, matt canvas surface.',
  'Grande realismo sociale alla Repin: folle, neve, volti intensi; su FLUX.3 klein, solo prompt',
  ['Peredvizhniki', 'Itinerants', 'realismo russo', 'Repin', 'Ilya Repin']),
 ('img-flux3-klein',
  '💨',
  'Scapigliatura',
  '3m30',
  'contorni che svaniscono',
  '',
  'Milanese Scapigliatura painting of the 1870s: forms dissolving in hazy atmosphere, edges lost in feathery vibrating strokes, the subject half '
  'emerging from warm smoky shadow, soft patches of pearly light on faces and fabric, blurred brushwork that mixes colours wet in wet, muted palette '
  'of mauve, tobacco brown, dusty rose, ash grey and dull gold with small brighter accents, intimate close framing, languid bohemian melancholy, an '
  'unfinished sketch-like look with bare canvas showing at the borders.',
  'Figure che si sciolgono nella luce, contorni sfatti, atmosfera languida; su FLUX.3 klein, solo prompt',
  ['scapigliato', 'Tranquillo Cremona', 'pittura scapigliata']),
 ('img-flux3-klein',
  '🥭',
  'Gauguin',
  '3m30',
  'campiture piatte, tropicale',
  '',
  'Post-Impressionist Synthetist oil painting in the manner of Paul Gauguin, 1890s: large flat areas of unmixed colour enclosed by dark blue '
  'contours, simplified solid figures with calm mask-like faces, shadowless decorative space without perspective, hot pink ground, orange, emerald, '
  'violet, deep blue and chrome yellow in unnatural combinations, sinuous plant shapes used as ornament, thin matt paint on coarse sackcloth with '
  'the weave visible, quiet dreamlike symbolism and tropical stillness.',
  'Campiture piatte e contorni scuri, rosa, arancio e verde tropicale; su FLUX.3 klein, solo prompt',
  ['Paul Gauguin', 'sintetismo', 'Synthetism', 'cloisonnismo']),
 ('img-flux3-klein',
  '👀',
  'Odilon Redon',
  '3m30',
  'pastelli, visioni, fiori',
  '',
  'French Symbolist pastel in the manner of Odilon Redon, about 1905: powdery velvety strokes of chalk rubbed into textured paper, glowing unreal '
  'colour in cobalt, orange, vermilion, violet, turquoise and pale gold, forms floating in an undefined cloud of colour without horizon, blossoms '
  'and butterflies like drifting sparks, closed eyes and soft profiles emerging from mist, blurred edges next to a few precise dark accents, silent '
  'inward reverie, the luminous bloom of dry pigment on paper.',
  'Visioni a pastello: fiori luminosi, profili chiusi, occhi fluttuanti; su FLUX.3 klein, solo prompt',
  ['Redon']),
 ('img-flux3-klein',
  '🪶',
  'Beardsley',
  '3m30',
  'bianco e nero decadente',
  '',
  'Black-and-white ink illustration in the manner of Aubrey Beardsley, 1890s: razor-thin flowing contour lines against large areas of solid black '
  'and blank white paper, strongly asymmetrical composition influenced by Japanese prints, elongated elegant silhouettes, elaborate patterns of '
  'peacock feathers, dots, roses and scallops concentrated in small zones, no shading and no grey, decadent theatrical costume, whiplash curves, a '
  'thin ruled border, line-block print crispness, wicked refined irony.',
  'Inchiostro nero e bianco puro, curve decadenti, grandi vuoti, dettagli a puntini; su FLUX.3 klein, solo prompt',
  ['Aubrey Beardsley']),
 ('img-flux3-klein',
  '🎩',
  'Toulouse-Lautrec',
  '3m30',
  'cabaret, sagome piatte',
  '',
  'Parisian lithographic poster in the manner of Henri de Toulouse-Lautrec, 1890s: bold flat silhouettes cropped abruptly by the frame, energetic '
  'crayon contours, large areas of plain colour with spattered ink texture, mustard yellow, olive green, brick red, black and bare buff paper, steep '
  'tilted viewpoint, caricatural faces lit from below by gaslight, free brush-drawn lettering that follows the figures, visible grain of the '
  'lithographic stone, the smoky nervous energy of cabaret nightlife.',
  'Manifesti e cabaret: sagome piatte, contorno a pennello, spruzzi di litografia; su FLUX.3 klein, solo prompt',
  ['Lautrec', 'Henri de Toulouse-Lautrec', 'manifesto del Moulin Rouge']),
 ('img-flux3-klein',
  '👗',
  'Modigliani',
  '3m30',
  'colli lunghi, occhi vuoti',
  '',
  'Paris School oil portrait style in the manner of Amedeo Modigliani, about 1918: elongated oval forms with swan-like neck and sloping shoulders, '
  'narrow almond eyes filled with blank grey-blue, long thin nose drawn as a single ridge, one continuous sinuous dark contour, warm terracotta, '
  'ochre and rose against muted blue-green and brown backgrounds, dry dabbed brushwork with the canvas weave visible, very simple interior setting, '
  'slight tilt of the head, tender melancholic stillness.',
  'Colli lunghi, occhi a mandorla vuoti, terre calde e contorno continuo; su FLUX.3 klein, solo prompt',
  ['Amedeo Modigliani', 'Modì']),
 ('img-flux3-klein',
  '🎻',
  'Chagall',
  '3m30',
  'amanti in volo, blu intensi',
  '',
  'Dreamlike modernist painting in the manner of Marc Chagall: weightless figures, animals and houses floating at odd angles and different scales, '
  'memories overlapping like transparent facets, loose poetic drawing, glowing cobalt and ultramarine fields with emerald, violet, ruby red and '
  'lemon yellow, soft scumbled brushwork with powdery halos, crooked village roofs and a large moon, naive folk-tale charm, gouache and oil texture '
  'on paper, tender nostalgic and musical atmosphere.',
  'Amanti e capre in volo sui tetti, blu intensi, sogno e folklore; su FLUX.3 klein, solo prompt',
  ['Marc Chagall']),
 ('img-flux3-klein',
  '🎼',
  'Kandinsky',
  '3m30',
  'cerchi e linee musicali',
  '',
  'Early abstract oil painting in the manner of Wassily Kandinsky, between 1911 and 1923: bursting composition of floating colour clouds, black '
  'whip-like lines, arcs, circles, triangles and grids without a fixed ground, subjects reduced to barely readable signs, saturated yellow, '
  'vermilion, cobalt, violet and green on a creamy white field, soft watercolour-like transitions next to crisp geometric edges, diagonal tensions '
  'and rhythm like an orchestral score, energetic brushwork, joyful spiritual dynamism.',
  'Cerchi, linee e macchie che si muovono come musica; su FLUX.3 klein, solo prompt',
  ['Wassily Kandinsky', 'Vasilij Kandinskij', 'Kandinskij']),
 ('img-flux3-klein',
  '🌕',
  'Paul Klee',
  '3m30',
  'quadratini di colore',
  '',
  'Poetic modernist watercolour and oil transfer in the manner of Paul Klee, 1920s: a patchwork of small irregular squares and bands of colour, '
  'subject drawn over it with thin hesitant childlike lines, arrows, stars and simple signs, glowing muted harmonies of rose, ochre, moss green, '
  'rust, plum and grey-blue that shift gradually from tile to tile, grainy stained paper or burlap mounted on card, smudged black transfer marks, '
  'quiet humour and musical rhythm, handwritten thin margin line.',
  'Quadratini di colore, segni infantili, città e pesci poetici; su FLUX.3 klein, solo prompt',
  ['Klee']),
 ('img-flux3-klein',
  '🌟',
  'Miró',
  '3m30',
  'stelle, occhi, primari',
  '',
  'Playful Surrealist painting in the manner of Joan Miró: simplified biomorphic signs, eyes, stars, crescents, ladders and dots connected by thin '
  'wiry black lines, flat shapes that change colour where they overlap, pure red, yellow, blue, green and black on a softly rubbed grey, cream or '
  'blue washed background, plenty of empty space, calligraphic brush marks and small splashes, childlike spontaneity with precise balance, matt '
  'gouache texture, cheerful cosmic poetry.',
  'Forme biomorfe nere, stelle e occhi, primari su fondo sfumato; su FLUX.3 klein, solo prompt',
  ['Joan Miró']),
 ('img-flux3-klein',
  '🌊',
  'Ritagli di Matisse',
  '3m30',
  'carta dipinta e ritagliata',
  '',
  'Paper cut-out collage in the manner of late Henri Matisse, about 1950: shapes cut freehand with scissors from paper painted with flat gouache, '
  'wavy leaf, algae and body silhouettes with slightly irregular edges, pure ultramarine, emerald, orange, magenta, lemon yellow and black on '
  'rectangular panels of contrasting colour or white, visible brush streaks in the painted sheets, small overlaps, pin marks and thin shadows of '
  'layered paper, no outlines and no modelling, joyful decorative rhythm.',
  'Alghe e figure ritagliate da carte dipinte a guazzo, colori pieni accostati; su FLUX.3 klein, solo prompt',
  ['Matisse cut-outs', 'papiers découpés', 'gouaches découpées', 'ritagli alla Matisse']),
 ('img-flux3-klein',
  '🚢',
  'Vorticismo e dazzle',
  '3m30',
  'diagonali bianche e nere',
  '',
  'British Vorticist woodcut and dazzle camouflage design from about 1918: hard diagonal stripes and jagged wedges breaking the subject into shards, '
  'black, white and grey with a few blocks of steel blue, green or ochre, aggressive machine-like geometry, interlocking planes that confuse depth '
  'and direction, steep angles and no curves except turbines and funnels, crisp printed edges with slight wood grain, strong optical vibration, the '
  'explosive energy of the early machine age.',
  'Diagonali bianche e nere che spezzano navi e città; su FLUX.3 klein, solo prompt',
  ['Vorticism', 'vorticismo', 'dazzle camouflage', 'dazzle', 'mimetica dazzle']),
 ('img-flux3-klein',
  '🏭',
  'Precisionismo',
  '3m30',
  'silos e fabbriche, luce netta',
  '',
  'American Precisionist oil painting of the 1920s and 1930s: industrial and architectural forms reduced to clean geometric volumes, razor-sharp '
  'edges, smooth brushless surfaces, rays of light turned into transparent planes crossing the sky, clear cool light with simple cast shadows, '
  'palette of cream, pale grey, brick red, steel blue and black, frontal monumental composition, no people and no disorder, quiet pride and eerie '
  'emptiness, the immaculate stillness of a machine-age cathedral.',
  'Silos, fabbriche e ponti in piani lisci e luce netta, nessuna figura; su FLUX.3 klein, solo prompt',
  ['Precisionism', 'precisionista', 'Charles Sheeler']),
 ('img-flux3-klein',
  '🚜',
  'Regionalismo americano',
  '3m30',
  'colline tonde e fattorie',
  '',
  'American Regionalist oil painting of the 1930s in the manner of Grant Wood: rolling hills rounded like cushions, trees as perfect globes, fields '
  'combed into rhythmic stripes, crisp enamel-like finish with tiny decorative detail, stylised sober figures with smooth faces, high viewpoint, '
  'warm low sunlight with long soft shadows, palette of fresh green, golden wheat, terracotta, cream and deep brown, careful symmetry inspired by '
  'Flemish panels and folk art, gentle irony and rural nostalgia.',
  'Colline tonde come cuscini, fattorie e contadini stilizzati alla Grant Wood; su FLUX.3 klein, solo prompt',
  ['American Regionalism', 'Grant Wood', 'regionalismo americano anni 30']),
 ('img-flux3-klein',
  '🚴',
  'Novecento italiano',
  '3m30',
  'periferie vuote, figure massicce',
  '',
  'Italian Novecento painting of the 1920s in the manner of Mario Sironi: massive simplified volumes, bare urban outskirts with blank factories, '
  'gasworks and lonely streets, heavy static figures like archaic statues, thick sombre brushwork with rough scraped surface, palette of soot black, '
  'brown, ochre, brick and dirty white under a livid greenish sky, harsh slanting light with deep black shadows, monumental emptiness, solemn '
  'industrial melancholy, matt plaster-like texture.',
  'Figure massicce e immobili, periferie vuote, terre e grigi alla Sironi; su FLUX.3 klein, solo prompt',
  ['Mario Sironi', 'Sironi', 'pittura italiana anni 20', 'Novecento Italiano painting']),
 ('img-flux3-klein',
  '🍶',
  'Morandi',
  '3m30',
  'bottiglie, toni di polvere',
  '',
  'Quiet Italian still-life painting in the manner of Giorgio Morandi, 1950s: simple shapes grouped closely in the centre of a plain tabletop, edges '
  'softly trembling and almost touching, dusty chalk-like palette of cream, pale pink, grey, beige, muted ochre and faded blue with very close tonal '
  'values, matt opaque brushstrokes that follow the forms, diffuse indirect light with barely visible shadows, horizon line low and blurred, silent '
  'contemplative balance and slow time.',
  'Bottiglie e scatole in fila, toni di polvere, luce ferma; su FLUX.3 klein, solo prompt',
  ['Giorgio Morandi', 'natura morta metafisica di bottiglie']),
 ('img-flux3-klein',
  '🦎',
  'Escher',
  '3m30',
  'scale e incastri impossibili',
  '',
  'Lithograph and wood engraving in the manner of M. C. Escher: impossible architecture, interlocking tessellated creatures, endless staircases or '
  'mirrored spheres rendered with rigorous mathematical logic, black and white with a full scale of finely grained greys, meticulous parallel line '
  'shading, perfectly clean contours, multiple contradictory perspectives joined seamlessly, figures turning into their own background, even cool '
  'light, smooth paper, the calm precision of a technical drawing applied to a visual paradox.',
  'Scale impossibili e tassellature di animali, litografia in grigio; su FLUX.3 klein, solo prompt',
  ['MC Escher', 'tassellatura impossibile', 'tessellation', 'geometrie impossibili']),
 ('img-flux3-klein',
  '🐓',
  'Collage surreale da incisioni',
  '3m30',
  'vecchie incisioni ricomposte',
  '',
  'Surrealist collage-novel plate from the 1930s in the manner of Max Ernst: fragments of nineteenth-century wood engravings cut out and recombined '
  'seamlessly into an absurd scene, dense parallel engraved lines and cross-hatching, black ink on yellowed paper, Victorian interiors, machines, '
  'wings, waves and anatomical parts in impossible scale, faint cut edges visible on close look, melodramatic gestures, theatrical gaslight shadows, '
  'a plain margin around the plate, disturbing deadpan humour.',
  'Vecchie incisioni ritagliate e ricomposte in scene assurde alla Max Ernst; su FLUX.3 klein, solo prompt',
  ['Max Ernst', 'collage vittoriano surreale', 'surreal engraving collage', 'collage di incisioni']),
 ('img-flux3-klein',
  '🍎',
  'Botero',
  '3m30',
  'figure gonfie e lisce',
  '',
  'Latin American figurative painting in the manner of Fernando Botero: people, animals, fruit and objects inflated into smooth monumental volumes '
  'with tiny facial features, calm blank expressions, small hands and feet, soft even light without harsh shadows, satin surface with invisible '
  'brushwork, warm palette of rose, cream, moss green, tomato red and sky blue, simple provincial interiors and tiled streets, frontal static '
  'composition filling the canvas, gentle satire and affectionate nostalgia.',
  'Persone e cose gonfie e monumentali, superfici lisce, ironia; su FLUX.3 klein, solo prompt',
  ['Fernando Botero', 'figure boteriane']),
 ('img-flux3-klein',
  '🕺',
  'Keith Haring',
  '3m30',
  'omini e linee di movimento',
  '',
  'New York street-art graphic in the manner of Keith Haring, 1980s: faceless simplified figures drawn with one thick continuous black line of '
  'constant width, short radiating dashes showing movement and energy, flat fills in pure red, yellow, green, blue and orange or chalk white on '
  'black paper, shapes interlocking to fill the whole surface like a maze, no shading and no perspective, slight drips of acrylic paint, exuberant '
  'rhythm and instant pictogram clarity.',
  'Omini a contorno spesso con linee di movimento, colori primari; su FLUX.3 klein, solo prompt',
  ['Haring']),
 ('img-flux3-klein',
  '🌵',
  'Modernismo brasiliano',
  '3m30',
  'forme tonde tropicali',
  '',
  'Brazilian modernist oil painting of the 1920s in the manner of Tarsila do Amaral: swollen simplified figures and plants with tiny heads and giant '
  'limbs, smooth gradated volumes with clean contours, tropical cacti, palms, round hills and toy-like houses, bright caipira palette of bottle '
  'green, sky blue, lemon yellow, pink and orange, big plain areas of sky, naive geometry learned from Cubism, satiny brushless surface, dreamy '
  'sunlit strangeness.',
  'Figure gonfie, cactus e soli, verde e giallo tropicali alla Tarsila do Amaral; su FLUX.3 klein, solo prompt',
  ['Brazilian Modernism', 'Tarsila do Amaral', 'Tarsila', 'antropofagia']),
 ('img-flux3-klein',
  '📈',
  'Arte generativa',
  '3m30',
  'linee di plotter e flussi',
  '',
  'Early computer-generated plotter drawing, 1960s to 1970s algorithmic art: thousands of thin ink lines drawn by a pen plotter on white paper, '
  'regular grids that slowly drift into disorder, flow fields, repeated squares with random rotation, the subject emerging only from the density and '
  'bending of lines, black ink with occasional red or blue pen, tiny ink blots where the pen stops, perfectly constant line width, large empty '
  'margins with a small printed label, cool mathematical elegance.',
  'Linee di plotter, griglie che si disordinano, campi di flusso; su FLUX.3 klein, solo prompt',
  ['generative art', 'plotter art', 'arte algoritmica', 'flow field', 'creative coding']),
 ('img-flux3-klein',
  '👹',
  'Yōkai',
  '3m30',
  'mostri del folklore giapponese',
  '',
  'Edo-period Japanese yōkai illustration, eighteenth to nineteenth century woodblock and handscroll tradition: grotesque comical monsters and '
  'ghosts with bulging eyes, long tongues and wispy hair, expressive brush-like black lines, flat muted colours of indigo, brick red, ochre, '
  'grey-green and bone white, gradated night background with curls of smoke and floating flames, visible paper fibre and wood grain, vertical '
  'handwritten captions and a red seal, eerie folklore mood mixed with slapstick.',
  'Mostri e spettri del folklore in stampe e rotoli, grotteschi e comici; su FLUX.3 klein, solo prompt',
  ['yokai', 'yōkai', 'mostri giapponesi', 'Hyakki Yagyo', 'Toriyama Sekien']),
 ('img-flux3-klein',
  '🐟',
  'Gyotaku',
  '3m30',
  "impronta d'inchiostro di pesce",
  '',
  'Traditional Japanese gyotaku print: the subject inked directly and pressed on thin washi paper, leaving a life-size impression in sumi black and '
  'grey, every scale, rib and surface texture recorded as tiny broken marks, uneven pressure with pale bald patches and darker edges, details such '
  'as the eye painted afterwards with a fine brush, slight wrinkles and bleeding of ink in the soft paper, no background, a vertical line of '
  'calligraphy and one red seal, raw documentary simplicity.',
  "Impronta d'inchiostro di un pesce vero su carta di riso; su FLUX.3 klein, solo prompt",
  ['gyotaku', 'impronta di pesce', 'fish print']),
 ('img-flux3-klein',
  '🐓',
  'Carta ritagliata cinese',
  '3m30',
  'carta rossa traforata',
  '',
  'Chinese folk paper cutting: one sheet of bright red paper cut with scissors and knife into an intricate symmetrical silhouette, interior details '
  'made only of cut-out gaps such as crescents, saw-teeth, commas and petals, everything connected in a single lace-like piece, flat red on a plain '
  'white background with a very faint shadow at the lifted edges, auspicious flowers, clouds and borders filling the empty areas, crisp hand-cut '
  'irregularities, festive New Year window decoration.',
  'Carta rossa traforata: fiori, animali e simboli di fortuna; su FLUX.3 klein, solo prompt',
  ['jianzhi', 'Chinese paper cutting', 'papercut cinese', 'carta rossa cinese']),
 ('img-flux3-klein',
  '🐖',
  'Stampa Đông Hồ',
  '3m30',
  'contorno nero su carta perlata',
  '',
  'Vietnamese Đông Hồ folk woodblock print: thick rounded black outlines printed over flat blocks of natural colour, brick red, turmeric yellow, '
  'leaf green, indigo and soft brown, on handmade paper coated with crushed shell that gives a pearly granular sparkle and broad brush streaks, '
  'simple plump friendly shapes, slightly misregistered colours and patchy ink, no shading and little background, a few characters in the corner, '
  'cheerful New Year humour and rustic village charm.',
  'Maiali, galli e bambini a contorno nero su carta perlata, colori naturali; su FLUX.3 klein, solo prompt',
  ['Dong Ho', 'Đông Hồ', 'stampa popolare vietnamita', 'Dong Ho painting']),
 ('img-flux3-klein',
  '🪷',
  'Lacca vietnamita',
  '3m30',
  "lacca bruna e guscio d'uovo",
  '',
  'Vietnamese sơn mài lacquer painting: many layers of translucent lacquer sanded back with water to reveal buried colours, deep glossy black and '
  'dark amber brown, cinnabar red, fragments of crushed eggshell forming crackled white areas, gold and silver leaf glowing through the surface, '
  'shapes simplified and slightly blurred by the polishing, mirror-like depth with soft reflections, misty poetic landscape space, rich nocturnal '
  'warmth, fine scratches and uneven metallic dust, precious decorative panel from the 1940s.',
  "Strati di lacca bruna e rossa levigati, guscio d'uovo e argento; su FLUX.3 klein, solo prompt",
  ['Vietnamese lacquer', 'son mai', 'sơn mài', 'pittura a lacca']),
 ('img-flux3-klein',
  '🐎',
  'Mongol zurag',
  '3m30',
  'nomadi, cavalli e yurte',
  '',
  "Mongol zurag painting: flat bird's-eye panorama without perspective, countless tiny lively figures, horses, camels, carts and white felt yurts "
  'scattered over rolling green and ochre steppe, fine even black outlines, opaque mineral colours in turquoise, vermilion, orange, white and deep '
  'blue, stylised curling clouds and layered blue mountains, every small scene of daily life carefully described, decorative rhythm derived from '
  'Buddhist scroll painting, matt gouache on cotton cloth, humorous storytelling and wide open air.',
  'Nomadi, cavalli e yurte in pittura piatta e minuta, azzurri e rossi; su FLUX.3 klein, solo prompt',
  ['Mongol zurag painting', 'pittura mongola', 'arte mongola']),
 ('img-flux3-klein',
  '🌳',
  'Miniatura Pahari',
  '3m30',
  'giardini verdi e amanti',
  '',
  'Pahari miniature painting from the Kangra valley, late eighteenth century: delicate refined outlines, graceful figures in profile with long eyes '
  'and translucent veils, lush rounded hills, flowering trees and creepers painted leaf by leaf, white marble terraces, soft natural palette of cool '
  'greens, rose, pale yellow, lilac and moonlit grey-blue, fine gold details, smooth burnished opaque watercolour on paper, lyrical romantic mood, '
  'an oval or rectangular frame with a speckled pink border.',
  'Krishna e amanti in giardini verdi, linee delicate, colline tonde; su FLUX.3 klein, solo prompt',
  ['Pahari painting', 'Kangra', 'miniatura Kangra', 'pittura Pahari']),
 ('img-flux3-klein',
  '🐘',
  'Miniatura Rajput',
  '3m30',
  'campi piatti rossi e gialli',
  '',
  'Rajput court miniature from Rajasthan, seventeenth to eighteenth century: bold flat fields of hot red, saffron yellow, deep green and midnight '
  'blue, figures in strict profile with huge lotus-shaped eyes, stacked architecture with domes, balconies and patterned carpets shown without '
  'perspective, strong contours, stylised trees like round fans, swirling white rain clouds along the top edge, gold jewellery in raised dots, '
  'opaque watercolour on burnished paper, a broad plain red border, intense musical emotion.',
  'Colori puri accesi, campi piatti rossi e gialli, profili con grandi occhi; su FLUX.3 klein, solo prompt',
  ['Rajput painting', 'miniatura rajasthana', 'Rajasthani miniature', 'pittura Rajput']),
 ('img-flux3-klein',
  '🐈',
  'Pittura Kalighat',
  '3m30',
  'figura sola a pennellate curve',
  '',
  'Kalighat painting from nineteenth-century Calcutta: a single large figure on blank cheap paper, drawn with sweeping confident brush curves, broad '
  'bands of shaded watercolour following the contour to suggest roundness, deep blue, crimson, orange-yellow, green and lamp black with silver-grey '
  'accents, big almond eyes and simplified hands, no background and no ground line, very few rapid strokes, bold poster-like clarity, satirical '
  'bazaar humour, slightly browned and creased paper.',
  'Figure sole a pennellate curve e ombreggiate, satira, fondo vuoto; su FLUX.3 klein, solo prompt',
  ['Kalighat', 'Kalighat painting', 'Kalighat pat']),
 ('img-flux3-klein',
  '🌴',
  'Arte gond',
  '3m30',
  'trattini e puntini vivaci',
  '',
  'Gond tribal painting from central India: animals, birds and trees merging into one another, drawn with firm dark contours and filled entirely '
  'with fine repeated patterns of dots, dashes, fish scales, combs and tiny waves, vivid acrylic colours in turquoise, orange, magenta, leaf green, '
  'yellow and black on a plain white or cream background, no perspective and no shading, rhythmic curling silhouettes, every shape vibrating with '
  'texture, joyful mythic bond between nature and spirits.',
  'Animali e alberi riempiti di trattini e puntini, colori vivi; su FLUX.3 klein, solo prompt',
  ['Gond art', 'Gond', 'pittura gond', 'arte tribale gond']),
 ('img-flux3-klein',
  '🪭',
  'Kalamkari',
  '3m30',
  'tela dipinta a penna',
  '',
  'Hand-drawn Indian kalamkari textile: cotton cloth painted with a bamboo pen and natural dyes, flowing dark brown to black outlines of uneven '
  'width, flat areas of madder red, indigo blue, mustard yellow and olive green on cream cloth, large-eyed mythological figures, trees of life, '
  'peacocks and dense flowering vines filling every space, wide ornamental borders with repeated buds, soft bleeding of dye into the weave, small '
  'fold lines and a slightly faded handmade look.',
  'Tela dipinta a penna: miti e alberi della vita in rosso robbia, indaco e nero; su FLUX.3 klein, solo prompt',
  ['kalamkari', 'tela kalamkari', 'Kalamkari textile']),
 ('img-flux3-klein',
  '🪔',
  'Oleografia indiana',
  '3m30',
  'dee in sari, cromolitografia',
  '',
  'Indian oleograph of the late nineteenth century in the manner of Raja Ravi Varma: academic European realism applied to mythological and courtly '
  'scenes, softly modelled faces, silk saris with gold borders and heavy jewellery, stage-like landscape with lotus ponds, marble steps and misty '
  'hills, rich varnished chromolithograph colours of crimson, peacock blue, gold, pink and deep green, fine stippled printing dots, sentimental '
  'graceful poses, slight fading and a thin printed margin of a calendar picture.',
  'Dee in sari, realismo da salotto, cromolitografia satura; su FLUX.3 klein, solo prompt',
  ['Raja Ravi Varma', 'Ravi Varma', 'calendar art indiana', 'Indian oleograph']),
 ('img-flux3-klein',
  '🎬',
  'Locandina Bollywood dipinta',
  '3m30',
  'volti enormi, melodramma',
  '',
  'Hand-painted Bollywood film poster of the 1970s: enormous emotional faces in thick visible brush and knife strokes, unnatural skin tones of '
  'orange, magenta, green and yellow, smaller action scenes, vehicles and flames montaged around them, dramatic diagonal composition, glowing '
  'highlights and heavy dark outlines, big three-dimensional hand lettering in Hindi and Latin letters, cheap offset printing with visible dots, '
  'folds and torn edges, overheated melodrama full of revenge, romance and dust.',
  'Volti enormi a pennellate, arancio e magenta, melodramma; su FLUX.3 klein, solo prompt',
  ['Bollywood poster', 'poster Bollywood', 'Bollywood dipinto', 'hand-painted Bollywood poster']),
 ('img-flux3-klein',
  '🧵',
  'Kantha',
  '3m30',
  'coperta ricamata a filza',
  '',
  'Bengali nakshi kantha quilt: layers of old soft white cotton held together by thousands of tiny running stitches that ripple the whole surface, '
  'motifs of lotus, elephants, boats, fish, trees and people embroidered in red, indigo, black, green and mustard thread, shapes filled with broken '
  'parallel stitches, naive scattered arrangement around a central medallion, scalloped and zigzag borders, fabric gently puckered and worn, '
  'photographed flat in soft daylight, warm domestic folk storytelling.',
  'Coperte ricamate a punto filza: elefanti, loti e scene di paese; su FLUX.3 klein, solo prompt',
  ['nakshi kantha', 'kantha embroidery', 'ricamo kantha']),
 ('img-flux3-klein',
  '🌸',
  'Rangoli',
  '3m30',
  'polveri colorate sul pavimento',
  '',
  'Indian rangoli floor decoration seen directly from above: design laid by hand with loose coloured powders, rice flour and flower petals on a dark '
  'stone or earthen floor, crisp white outlines with slightly grainy edges, concentric symmetrical petals, paisleys, dots and loops, brilliant pink, '
  'orange, turquoise, violet, green and yellow with soft blended gradients in the powder, small oil lamps glowing around the border, scattered '
  'grains, festive ephemeral brightness of Diwali morning.',
  "Disegni simmetrici di polveri colorate e petali sul pavimento, visti dall'alto; su FLUX.3 klein, solo prompt",
  ['rangoli', 'kolam', 'polveri colorate indiane']),
 ('img-flux3-klein',
  '🪬',
  'Mandala di sabbia',
  '3m30',
  'geometria sacra di sabbia',
  '',
  'Tibetan Buddhist sand mandala seen from directly above: an exact geometric diagram of concentric circles and squares built grain by grain from '
  'coloured crushed stone, raised granular lines of sand with tiny shadows, palace gates, lotus petals, flames, clouds and small symbols in perfect '
  'radial symmetry, saturated blue, red, yellow, green, white and orange with stepped shades, matt powder texture, dark blue wooden table around it '
  'with chalk guidelines, serene meditative precision.',
  "Geometria sacra di sabbia colorata, vista dall'alto; su FLUX.3 klein, solo prompt",
  ['sand mandala', 'mandala', 'mandala tibetano', 'kalachakra']),
 ('img-flux3-klein',
  '🌷',
  'Ceramica di Iznik',
  '3m30',
  'tulipani blu e rossi su bianco',
  '',
  'Ottoman İznik ceramic dish or tile of the sixteenth century: brilliant white glossy ground under transparent glaze, design outlined in fine '
  'black, painted in cobalt blue, turquoise, emerald green and thick raised tomato red, stylised tulips, carnations, hyacinths, saw-edged curving '
  'leaves and cloud bands arranged in sweeping elegant curves, wave and rock pattern around the rim, smooth wet shine with tiny pinholes and slight '
  'blurring of the colours, courtly botanical refinement.',
  'Tulipani e garofani in blu, turchese e rosso pomodoro su bianco; su FLUX.3 klein, solo prompt',
  ['Iznik', 'İznik pottery', 'ceramica ottomana', 'piastrelle di Iznik']),
 ('img-flux3-klein',
  '🧶',
  'Tappeto persiano',
  '3m30',
  'medaglione e nodi di lana',
  '',
  'Persian knotted carpet seen straight from above: design built from thousands of small wool and silk knots with slightly stepped pixel-like '
  'curves, central medallion with pendants, spiralling arabesques, palmettes, cypress trees, birds and animals, several nested borders with '
  'repeating rosettes, madder red, midnight blue, ivory, camel, sage green and soft gold with subtle colour variation between dye lots, visible pile '
  'direction and sheen, knotted fringe at the ends, dense symmetrical garden of paradise.',
  'Medaglione centrale, arabeschi e bordi, nodi di lana visibili; su FLUX.3 klein, solo prompt',
  ['tappeto persiano', 'tappeto orientale', 'Persian carpet', 'Persian rug', 'tappeto annodato']),
 ('img-flux3-klein',
  '🚪',
  'Al-Qatt Al-Asiri',
  '3m30',
  'fasce di zigzag accese',
  '',
  'Al-Qatt Al-Asiri wall painting from southwestern Saudi Arabia: horizontal bands of hand-painted zigzags, triangles, diamonds, combs, dots and '
  'small stylised trees stacked on a white gypsum wall, subject reduced to simple geometric signs inside the bands, strong red, green, yellow, blue, '
  'orange and black with slightly uneven brush edges, fine grids between wider stripes, flat frontal view, matt plaster texture, bright interior '
  'daylight, the cheerful rhythmic order of domestic decoration painted by women.',
  'Fasce di zigzag e triangoli dipinte dalle donne, colori accesi; su FLUX.3 klein, solo prompt',
  ['Al-Qatt', 'Al Qatt Al Asiri', 'Asiri mural', 'pittura murale saudita']),
 ('img-flux3-klein',
  '👑',
  'Bronzi del Benin',
  '3m30',
  'placche di ottone con re',
  '',
  'Benin bronze plaque from the sixteenth-century royal court in West Africa: cast brass in high relief, frontal dignified figures with large heads, '
  'wide eyes, coral-bead collars, patterned skirts and ceremonial weapons, size showing rank, flat background densely engraved with small '
  'four-petalled river-leaf rosettes and dots, warm brown-gold metal with dark patina in the recesses and traces of red earth, nail holes at the '
  'corners, museum photograph with strong side light revealing every engraved detail.',
  'Placche in ottone con re e guerrieri frontali, fondo a fiorellini; su FLUX.3 klein, solo prompt',
  ['Benin bronzes', 'bronzo del Benin', 'arte del Benin']),
 ('img-flux3-klein',
  '🎭',
  'Maschera africana',
  '3m30',
  'legno scuro a volumi netti',
  '',
  'West and Central African carved wooden mask: bold abstraction in clean geometric volumes, high domed forehead, slit eyes, long ridged nose, small '
  'protruding mouth, incised scarification patterns in parallel lines and triangles, dark polished hardwood with worn edges, traces of white kaolin, '
  'red ochre and black pigment, attached raffia fibre, cowrie shells and small metal tacks, strong symmetrical silhouette, frontal museum photograph '
  'on a neutral background with dramatic light from one side, powerful ritual presence.',
  'Legno scuro scolpito a volumi netti, scarificazioni, rafia e conchiglie; su FLUX.3 klein, solo prompt',
  ['maschera africana', 'African mask', 'maschera tribale', 'scultura africana']),
 ('img-flux3-klein',
  '🛶',
  'Intaglio maori',
  '3m30',
  'spirali koru e madreperla',
  '',
  'Māori whakairo wood carving from New Zealand: deep relief in reddish-brown tōtara wood, surfaces completely covered with double spirals, koru '
  'curls and notched parallel ridges flowing around the form, guardian figures with three-fingered hands, protruding tongue and round eyes inlaid '
  'with iridescent blue-green pāua shell, openwork spirals with light passing through, smooth tool marks, traces of red ochre, strong side lighting '
  'that brings out the rhythm of the grooves, ancestral solemn energy.',
  'Spirali koru, figure tiki con occhi di madreperla, legno rosso; su FLUX.3 klein, solo prompt',
  ['whakairo', 'Maori carving', 'arte maori', 'maori']),
 ('img-flux3-klein',
  '🐋',
  'Arte Haida',
  '3m30',
  'animali in nero e rosso',
  '',
  'Haida formline art of the Pacific Northwest Coast: the animal split and rearranged into flowing ovoids, U-shapes and crescents, continuous black '
  'primary lines that swell and taper, secondary shapes in strong red and a little blue-green, eyes and joints filled with nested ovoids, perfect '
  'bilateral symmetry and compact silhouette that fills the available field, flat unshaded colour on natural cedar wood or cream paper, crisp curves '
  'with tense negative spaces, heraldic and mythical authority.',
  'Animali scomposti in ovoidi e curve a U, nero e rosso; su FLUX.3 klein, solo prompt',
  ['Haida art', 'formline', 'arte della costa nordovest', 'Haida']),
 ('img-flux3-klein',
  '🐇',
  'Ceramica Mimbres',
  '3m30',
  'animali neri su bianco',
  '',
  'Mimbres black-on-white pottery bowl from the ancient American Southwest, about the year 1050: a single flat animal or human figure centred in the '
  'round hollow of the bowl, painted with a yucca brush in brown-black slip on chalky white, body filled with fine hatching, checkerboards and '
  'stepped triangles, precise concentric framing lines and zigzags around the rim, elegant empty space, slight unevenness of hand-painted lines, '
  'hairline cracks and a small pierced hole, witty minimalist geometry.',
  'Animali e insetti in nero su bianco al centro di ciotole, bordi geometrici; su FLUX.3 klein, solo prompt',
  ['Mimbres', 'Mimbres pottery', 'ceramica del Nuovo Messico']),
 ('img-flux3-klein',
  '🦅',
  'Tessitura navajo',
  '3m30',
  'rombi a gradini di lana',
  '',
  'Navajo handwoven wool rug: tapestry weave with tight horizontal ribs, all shapes built from stepped diagonals, terraced diamonds, crosses, arrows '
  'and zigzag lightning, the subject translated into angular geometric blocks, natural wool colours of cream, charcoal, brown and grey with deep '
  'aniline red and touches of indigo, strong symmetry inside a dark border with a thin contrasting line, slightly irregular edges and corner '
  'tassels, soft fuzzy fibre visible, flat frontal photograph, austere desert balance.',
  'Rombi a gradini, rosso, nero, grigio lana, simmetria; su FLUX.3 klein, solo prompt',
  ['Navajo weaving', 'tappeto navajo', 'navajo', 'Navajo rug']),
 ('img-flux3-klein',
  '🌽',
  'Filo huichol',
  '3m30',
  'fili colorati elettrici',
  '',
  'Huichol yarn painting from western Mexico: brightly coloured wool threads pressed side by side into beeswax on a wooden board, every area filled '
  'with parallel lines of yarn that follow the contours and swirl around the figures, deer, eagles, snakes, corn, candles and suns connected by '
  'energy lines, electric pink, orange, turquoise, lime green, yellow, purple and red, no empty space and no perspective, visible twisted fibre '
  'texture, visionary ceremonial intensity.',
  'Fili di lana incollati: cervi, peyote e soli in colori elettrici; su FLUX.3 klein, solo prompt',
  ['Huichol art', 'Huichol yarn painting', 'arte huichol', 'nierika']),
 ('img-flux3-klein',
  '🐴',
  'Carretto siciliano',
  '3m30',
  'paladini in riquadri accesi',
  '',
  'Painted Sicilian cart panel in traditional folk style: chivalric and legendary scenes squeezed into small framed compartments, figures with '
  'theatrical poses, feathered helmets and round shields, hard dark outlines, glossy oil enamel in bright yellow, scarlet, green and cobalt blue '
  'with white highlights, every surrounding strip of wood covered with carved and painted geometric borders, garlands, fruit, rosettes and scrolls, '
  'shallow stage-like space, slightly naive anatomy, worn varnish on old wood, southern festive exuberance.',
  'Paladini e battaglie in riquadri, giallo, rosso e blu, ornati ovunque; su FLUX.3 klein, solo prompt',
  ['carretto siciliano', 'Sicilian cart', 'carretti siciliani', 'arte popolare siciliana']),
 ('img-flux3-klein',
  '🌠',
  'Presepe napoletano',
  '3m30',
  'terracotta, mercati affollati',
  '',
  'Eighteenth-century Neapolitan nativity scene set: small figures with painted terracotta heads and hands, glass eyes and real fabric clothing in '
  'worn silk and wool, expressive lifelike faces of common people, crowded among cork rocks, ruined columns, tiny taverns, baskets, miniature bread, '
  'fruit and cheeses, warm candle-like light with deep shadows between the alleys, shallow depth of field of a close museum photograph, aged '
  'varnish, dust and frayed cloth, baroque theatrical abundance.',
  'Figure in terracotta e stoffa, mercati affollati, rovine e luce calda; su FLUX.3 klein, solo prompt',
  ['presepe', 'presepe napoletano', 'Neapolitan nativity', 'San Gregorio Armeno', 'presepio']),
 ('img-flux3-klein',
  '🤡',
  'Cartapesta di carnevale',
  '3m30',
  'giganti caricaturali lucidi',
  '',
  'Giant Italian carnival float figure in papier-mâché: huge caricatured heads with exaggerated noses, cheeks and grins, smooth glossy surface built '
  'from layers of pasted newspaper, seams and slight dents visible under shiny enamel paint, saturated red, yellow, blue, pink and green with '
  'airbrushed shading, jointed moving arms, cardboard ornaments and ruffles, seen from low street level against a bright winter sky with confetti in '
  'the air, satirical theatrical energy, festive outdoor documentary photograph.',
  'Giganti caricaturali in cartapesta lucida su carri allegorici; su FLUX.3 klein, solo prompt',
  ['carro di Viareggio', 'cartapesta', 'papier-mâché carnival', 'carro allegorico', 'carnevale di Viareggio']),
 ('img-flux3-klein',
  '🦢',
  'Merletto',
  '3m30',
  'filo bianco su fondo scuro',
  '',
  'Fine handmade bobbin and needle lace: the image formed entirely by white cotton and linen thread, dense cloth-stitch areas for solid shapes, airy '
  'net and tiny picot loops for lighter zones, twisted cords following the contours, floral sprays and scalloped borders, laid flat on deep black or '
  'dark blue velvet so that every hole reads clearly, soft raking light revealing thread thickness and slight relief, small irregularities of '
  'handwork, delicate symmetrical elegance of nineteenth-century Venetian and Flemish lace.',
  'Figure e fiori in filo bianco su fondo scuro; su FLUX.3 klein, solo prompt',
  ['merletto', 'pizzo', 'trina', 'lace art', 'merletto di Burano', 'bobbin lace']),
 ('img-flux3-klein',
  '🌼',
  'Rosemaling',
  '3m30',
  'volute e fiori su legno',
  '',
  'Norwegian rosemaling folk painting on wood: flowing C-shaped and S-shaped scrolls growing from a common root, stylised tulips and roses, two-tone '
  'brushstrokes loaded with two colours at once, long teardrop highlights and thin white liner lines, muted blue-green, brick red, ochre, cream and '
  'dark brown on a solid painted ground, slightly asymmetrical balance, matt oil paint with visible wood grain and worn edges, rounded frame like a '
  'trunk lid or plate, rustic rhythmic elegance.',
  'Volute e fiori a C su legno blu, rosso e verde; su FLUX.3 klein, solo prompt',
  ['rosemaling', 'rosemåling', 'pittura norvegese su legno', 'Norwegian folk painting']),
 ('img-flux3-klein',
  '🪟',
  'Vetrata Tiffany',
  '3m30',
  'glicini e vetro opalescente',
  '',
  'American Art Nouveau leaded glass window from about 1900: opalescent, rippled, streaked and confetti glass where colour, shading and texture lie '
  'inside the glass itself rather than in paint, irregular dark copper-foil and lead lines of varying thickness following stems and branches, '
  'glowing backlight, amber and rose skies, deep violet, peacock blue, emerald and milky white, layered plates creating misty distance, rich natural '
  'motifs, thick folded drapery glass, jewel-like luminous serenity.',
  'Glicini, libellule e paesaggi in vetro opalescente; su FLUX.3 klein, solo prompt',
  ['Tiffany glass', 'Tiffany lamp', 'vetro Tiffany', 'Tiffany', 'lampada Tiffany']),
 ('img-flux3-klein',
  '🗻',
  'Gustave Doré',
  '3m30',
  'incisioni epiche, abissi',
  '',
  'Nineteenth-century wood engraving in the manner of Gustave Doré: epic theatrical composition with tiny figures against colossal cliffs, forests '
  'or clouds, shafts of light breaking through darkness, extremely fine parallel white and black lines and cross-hatching creating a full range of '
  'silvery greys, swirling mist, gnarled trees and dramatic silhouettes, deep recession in successive planes, black ink on slightly yellowed book '
  'paper with a thin printed frame, sublime awe and gothic imagination.',
  'Incisioni epiche: abissi, foreste, raggi di luce, folle minuscole; su FLUX.3 klein, solo prompt',
  ['Doré', 'incisione alla Doré']),
 ('img-flux3-klein',
  '🦔',
  'Animali ad acquerello inglesi',
  '3m30',
  'animaletti vestiti, tinte lievi',
  '',
  "Edwardian English children's book illustration in delicate watercolour: small animals observed with naturalist accuracy yet wearing little "
  'jackets and aprons, fine brown ink outlines, transparent pale washes of moss green, sky blue, russet and cream, careful fur and plant detail, '
  'cottage gardens and burrow kitchens, the image fading softly into white paper without a frame, gentle morning light, small intimate scale, tidy '
  'hand-painted charm, calm countryside humour and nostalgia, slightly textured paper.',
  'Coniglietti e topini vestiti, linea sottile e tinte delicate; su FLUX.3 klein, solo prompt',
  ['Beatrix Potter', 'Peter Rabbit', 'English animal watercolour', 'acquerello inglese per bambini']),
 ('img-flux3-klein',
  '🏴',
  "Età d'oro americana",
  '3m30',
  'pirati e avventura a olio',
  '',
  'Golden Age American book illustration of the Brandywine tradition, 1900s to 1920s: dramatic narrative oil painting with a low viewpoint and '
  'strong silhouettes, thick confident brushwork, theatrical sunlight against big cumulus clouds or stormy shadows, bold simplified shapes, rich '
  'palette of sea blue, warm ochre, crimson, leather brown and cream, historical costume and weathered wood, tension caught an instant before '
  'action, canvas texture and slightly warm old printing, heroic adventure and salty air.',
  'Pirati e cavalieri a olio alla Pyle e Wyeth, azione e luce drammatica; su FLUX.3 klein, solo prompt',
  ['Golden Age illustration', 'Howard Pyle', 'NC Wyeth', 'Brandywine School', "illustrazione d'avventura americana"]),
 ('img-flux3-klein',
  '🍎',
  'Copertina americana anni 40',
  '3m30',
  'vita quotidiana buffa e calda',
  '',
  'American magazine cover illustration of the 1940s in oil on canvas: warm humorous slice of everyday life told in one glance, meticulously '
  'observed expressive faces and slightly exaggerated postures, realistic textures of worn shoes, wool, wood and enamel, soft studio light, clean '
  'cream or white background with few selected props, gentle palette of tomato red, navy, mustard, brown and mint, careful staging like a theatre '
  'scene, smooth painterly finish, affectionate small-town nostalgia.',
  'Vita quotidiana buffa e tenera, realismo caldo, espressioni precise; su FLUX.3 klein, solo prompt',
  ['Norman Rockwell', 'Rockwell', 'Saturday Evening Post', 'copertina americana vintage']),
 ('img-flux3-klein',
  '🎩',
  'Caricatura satirica inglese',
  '3m30',
  'politici grassi, nuvolette',
  '',
  'British satirical hand-coloured etching from about 1800: grotesquely caricatured figures with bloated bellies, spindly legs, huge noses and '
  'purple cheeks, nervous wiry etched lines and stippled shading, loose translucent watercolour washes in pink, blue, yellow and green that slip '
  'over the contours, crowded anecdotal details, speech balloons with cramped handwriting floating above, title line engraved below, cream laid '
  'paper with plate mark and foxing, savage theatrical humour and political mischief.',
  'Politici obesi e nuvolette, acquaforte colorata a mano alla Gillray; su FLUX.3 klein, solo prompt',
  ['Gillray', 'James Gillray', 'Georgian caricature', 'satira georgiana', 'caricatura inglese']),
 ('img-flux3-klein',
  '👒',
  'Pochoir di moda',
  '3m30',
  'figurini a mascherina',
  '',
  'French Art Deco fashion plate printed in pochoir stencil, 1912 to 1925: flat opaque gouache colours brushed by hand through stencils with crisp '
  'edges and slight ridges, extremely thin ink outlines, elongated stylised silhouettes, large areas of untouched cream paper, refined combinations '
  'of coral, jade, midnight blue, lemon, black and silver, simplified garden, balcony or screen as setting, decorative patterns on fabric, delicate '
  'caption line underneath, deckled handmade paper, aristocratic lightness and theatrical chic.',
  'Figurini a mascherina in Gazette du Bon Ton, colori puri e vuoto; su FLUX.3 klein, solo prompt',
  ['pochoir', 'Gazette du Bon Ton', 'pochoir fashion plate', 'figurino Art Déco']),
 ('img-flux3-klein',
  '🚂',
  'Libri sovietici per bambini',
  '3m30',
  'geometrie, pochi inchiostri',
  '',
  "Soviet children's picture book illustration of the 1920s: Constructivist flat geometric shapes without outlines, figures and machines built from "
  'cut-out-like planes, only three or four lithographic inks in brick red, black, ochre and blue-grey on unprinted cream paper, grainy stippled '
  'texture giving simple volume, isolated objects floating on empty white space, diagonal rhythm, bold sans-serif lettering, cheap thin paper with '
  'slight misregistration, playful didactic clarity about work, animals and machines.',
  'Forme geometriche, pochi inchiostri piatti, treni, pompieri e pane; su FLUX.3 klein, solo prompt',
  ["Soviet children's book", 'libro sovietico per bambini', 'Lebedev', 'illustrazione sovietica per bambini']),
 ('img-flux3-klein',
  '🚤',
  'Libretto americano anni 50',
  '3m30',
  'gouache allegra e paffuta',
  '',
  "American mid-century children's storybook illustration from around 1950: cosy gouache painting with rounded friendly forms, round rosy cheeks and "
  'big simple eyes, soft airbrushed shading mixed with dry brush texture, cheerful primary red, butter yellow, sky blue and grass green slightly '
  'softened by cheap letterpress printing, tidy kitchens, gardens and small-town streets, decorative small details to discover, warm even light, '
  'clean white page around the scene, innocent optimistic bedtime mood.',
  'Gouache allegra, animali paffuti, dettagli decorativi; su FLUX.3 klein, solo prompt',
  ['Little Golden Books', 'Golden Book', 'libretto per bambini anni 50', "1950s children's book"]),
 ('img-flux3-klein',
  '🦉',
  'Animali modernisti',
  '3m30',
  'uccelli fatti di cerchi',
  '',
  'Mid-century modernist wildlife illustration from the 1950s and 1960s: animals reduced to perfect circles, triangles, arcs and ruled straight '
  'lines, flat silkscreen colours without gradients, feathers and fur turned into neat repeated stripes, overlapping transparent shapes, precise '
  'hairline details like legs and whiskers, harmonious palette of cardinal red, olive, mustard, teal, charcoal and warm white, plain flat background '
  'with a few geometric leaves, balanced graphic composition, crisp edges, witty minimal realism.',
  'Uccelli ridotti a cerchi e righe, colori piatti alla Charley Harper; su FLUX.3 klein, solo prompt',
  ['Charley Harper', 'minimal realism', 'uccelli geometrici', 'mid-century wildlife']),
 ('img-flux3-klein',
  '🐚',
  'Puntinato a china',
  '3m30',
  'ombre a puntini neri',
  '',
  'Scientific pen-and-ink stipple illustration: volume and shadow built exclusively from thousands of tiny black dots, dense clusters in the darks '
  'thinning gradually to bare white paper in the lights, crisp fine outline only where needed, no lines of hatching and no grey wash, extremely '
  'smooth tonal transitions, light from the upper left according to the naturalist convention, isolated subject centred on clean bright white paper, '
  'patient meticulous accuracy of a museum engraving plate, quiet elegance.',
  'Ombre fatte di soli puntini neri, precisione scientifica; su FLUX.3 klein, solo prompt',
  ['stippling', 'puntinato', 'illustrazione a puntini', 'dotwork']),
 ('img-flux3-klein',
  '🦉',
  'Ex libris',
  '3m30',
  'incisione con cornice e scritta',
  '',
  'Small engraved ex libris bookplate from the early twentieth century: compact symbolic vignette inside an ornamental frame, crisp wood-engraved or '
  'etched black lines with fine parallel shading, strong contrast, heraldic and literary emblems, leaves and ribbons, a banner for hand-cut '
  'lettering along the bottom, balanced vertical composition, printed in black or deep sepia on a small sheet of cream laid paper with a plate mark '
  'and generous margins, bookish intimacy and precise craftsmanship.',
  'Piccole incisioni simboliche con cornice e scritta; su FLUX.3 klein, solo prompt',
  ['bookplate', 'exlibris', 'ex libris', 'ex-libris']),
 ('img-flux3-klein',
  '🪼',
  'Tavole di Haeckel',
  '3m30',
  'simmetrie marine su nero',
  '',
  'Natural history lithograph plate from about 1900 in the manner of Ernst Haeckel: organisms arranged in perfect radial and bilateral symmetry '
  'across the page, astonishingly intricate tentacles, spines, shells and lace-like structures, fine lithographic line and soft grainy shading, '
  'translucent layered volumes, delicate tints of coral, seafoam, violet and pale ochre against either plain cream or solid black ground, small '
  'scattered detail figures, thin plate numbers, ornamental Art Nouveau rhythm joined with scientific precision.',
  'Meduse e radiolari in simmetria perfetta su fondo nero o carta; su FLUX.3 klein, solo prompt',
  ['Haeckel', 'Ernst Haeckel', 'Kunstformen der Natur', 'art forms in nature']),
 ('img-flux3-klein',
  '🦕',
  'Paleoarte classica',
  '3m30',
  'dinosauri in paludi dipinte',
  '',
  'Classic mid-twentieth-century palaeontological mural: prehistoric life painted in tempera and oil with majestic slow poses, heavy scaly bodies in '
  'olive, brown and slate grey, humid primeval landscape of cycads, tree ferns, swamps and distant volcanoes, soft hazy golden light, deep '
  'atmospheric perspective with pale blue mountains, smooth academic modelling, muted natural palette, wide panoramic composition, slightly matt '
  'fresco-like surface, solemn educational grandeur of an old natural history museum hall.',
  'Dinosauri e mammut in paludi dipinte, gouache da museo; su FLUX.3 klein, solo prompt',
  ['paleoart', 'vintage paleoart', 'paleoarte', 'Charles Knight', 'Zdeněk Burian']),
 ('img-flux3-klein',
  '🚀',
  'Astronavi anni 70',
  '3m30',
  'astronavi a strisce, aerografo',
  '',
  'British science-fiction paperback cover painting of the 1970s: enormous chunky spacecraft covered with bold stripes, checks, hazard markings and '
  'weathered panels, glossy airbrushed gradients with fine acrylic detail, brilliant orange, yellow, turquoise and magenta against deep starry space '
  'or coloured gas clouds, strong diagonal perspective and tiny lit windows showing colossal scale, hard sunlight with sharp shadows, slight grain '
  'of old offset printing, optimistic cosmic spectacle and exuberant industrial design.',
  'Astronavi enormi a strisce e aerografo, pianeti, scale immense; su FLUX.3 klein, solo prompt',
  ['1970s space art', 'astronave anni 70', 'fantascienza anni 70', 'copertina di fantascienza anni 70']),
 ('img-flux3-klein',
  '🌒',
  'Spazio sovietico',
  '3m30',
  'cosmonauti, rosso e blu notte',
  '',
  'Soviet space-age painting of the 1960s: visionary cosmic landscape in tempera and oil with broad simplified planes, glowing alien horizons, '
  'sharp-peaked mountains, spherical spacecraft and slender needle rockets, intense cobalt, violet, crimson and lemon yellow against black sky, '
  'radiant halos around suns and engines, strong silhouettes, dry brush texture on board, small heroic figures in orange or white suits, '
  'popular-science magazine printing with slight grain, utopian wonder and solemn confidence in the future.',
  'Cosmonauti e cupole lunari in tempera, rosso e blu notte; su FLUX.3 klein, solo prompt',
  ['Soviet space art', 'fantascienza sovietica', 'arte spaziale sovietica', 'retrofuturismo sovietico']),
 ('img-flux3-klein',
  '🐲',
  'Gioco di ruolo anni 80',
  '3m30',
  'avventurieri e mostri a tratteggio',
  '',
  'Early 1980s fantasy role-playing game cover art: earnest detailed oil painting with slightly stiff dynamic poses, a small party of armed '
  'adventurers against huge creatures, hard-edged muscles, scales and chainmail, saturated blue, red, green and gold, torchlight and magical glow in '
  'dark stone chambers, every strap and coin carefully rendered, clear theatrical staging, smooth blended brushwork on board, plain coloured border, '
  'slightly worn printed cardboard, nostalgic heroic sense of danger and treasure.',
  "Mostri e avventurieri a china un po' goffa, tratteggio e puntini; su FLUX.3 klein, solo prompt",
  ['old school D&D', 'Dungeons & Dragons', 'D&D anni 80', 'old school RPG', 'manuale di gioco di ruolo']),
 ('img-flux3-klein',
  '🎄',
  'Cartolina di Natale antica',
  '3m30',
  'agrifoglio, lucida e dolce',
  '',
  'Victorian embossed Christmas postcard from about 1900: chromolithographed scraps in rich layered colour with fine stippled dots, rosy-cheeked '
  'figures, robins, holly, pine cones, bells and snow-covered cottages, moonlit blue evenings with glowing yellow windows, gold ink frames and '
  'ornate curling lettering, raised embossed relief catching the light, sprinkled mica glitter on the snow, soft sentimental faces, deep red, forest '
  'green, cream and gold, worn corners and slight yellowing, cosy old-fashioned nostalgia.',
  'Babbi Natale, gattini e agrifoglio lucidi e dolciastri; su FLUX.3 klein, solo prompt',
  ['Victorian Christmas card', 'cartolina di Natale', 'biglietto di Natale', 'vintage Christmas card']),
 ('img-flux3-klein',
  '📰',
  'Domenica del Corriere',
  '3m30',
  'cronaca drammatica in copertina',
  '',
  'Italian illustrated Sunday weekly cover from the 1900s to 1930s: a dramatic news event frozen at its most intense instant, watercolour and '
  'tempera with energetic realistic drawing, crowded diagonal composition, frightened gesturing people, horses, trams or stormy seas, theatrical '
  'facial expressions, coarse colour printing in brick red, yellow-ochre, blue-grey and brown on cheap newsprint, strong black key drawing, a long '
  'caption in small type beneath the picture, sensational and slightly naive popular storytelling.',
  'Fatti drammatici in piena azione alla Beltrame, acquerello da copertina; su FLUX.3 klein, solo prompt',
  ['Achille Beltrame', 'Beltrame', 'copertina della Domenica']),
 ('img-flux3-klein',
  '🌀',
  'Copertina di fantascienza italiana',
  '3m30',
  'cerchio bianco e rosso, surreale',
  '',
  'Italian science-fiction paperback cover of the 1960s: surreal symbolic painting set inside a large circle on a plain white cover with a thin red '
  'ring, smooth tempera and airbrush, enigmatic organic forms, melting structures, lone figures and alien eyes in dreamlike space, sober palette of '
  'grey-green, rust, flesh pink, deep blue and black, eerie soft light, precise surrealist finish influenced by Bosch and Dalí, printed grain, cool '
  'metaphysical unease and elegant graphic restraint.',
  'Cerchio bianco e rosso, visioni surreali e biologiche alla Karel Thole; su FLUX.3 klein, solo prompt',
  ['Urania', 'copertina Urania', 'Karel Thole', 'romanzo Urania']),
 ('img-flux3-klein',
  '📖',
  'Pop-up',
  '3m30',
  'castelli di carta dal libro',
  '',
  'Intricate pop-up book photographed wide open: layered paper structures rising from the centre fold, cut-out towers, trees, waves and figures held '
  'by tiny tabs and folds, crisp die-cut edges with visible white paper thickness, printed flat colours and patterned paper, real cast shadows '
  'between the layers, V-folds, arches and spirals unfolding toward the viewer, pages lying flat on a wooden table, soft directional light, shallow '
  'depth of field, delightful paper engineering and storybook wonder.',
  'Pagine che si aprono in castelli e foreste di carta; su FLUX.3 klein, solo prompt',
  ['pop-up book', 'pop-up', 'libro pop-up', 'libro animato', 'paper engineering']),
 ('img-flux3-klein',
  '🧭',
  'Mappa illustrata',
  '3m30',
  'monumenti e omini su mappa',
  '',
  "Illustrated pictorial map from the 1930s to 1950s: tilted bird's-eye geography dotted with oversized little buildings, animals, people, ships, "
  'trees and local products, cheerful pen outlines with flat gouache colour, sea in pale turquoise with tiny wave marks, land in cream, sage and '
  'mustard, winding roads and rivers, hand-lettered ribbons, a decorated compass rose, a cartouche and a patterned border, humorous small scenes '
  'everywhere, offset print on folded paper, friendly tourist curiosity.',
  'Città con monumenti fuori scala, vignette, scritte e omini; su FLUX.3 klein, solo prompt',
  ['pictorial map', 'illustrated map', 'mappa turistica', 'mappa disegnata']),
 ('img-flux3-klein',
  '🧍',
  'Omini stilizzati',
  '3m30',
  'stecchini e battute',
  '',
  'Minimal stick-figure webcomic drawing: simple black pen lines of even thin width on pure white, circle heads without faces, bodies made of single '
  'strokes, expressive posture told by angles alone, sparse props drawn with ruler-like economy, small hand-lettered capitals in speech lines '
  'without balloons, neat panels with thin borders, occasional graph, arrow or diagram, no shading and no colour except one tiny accent, generous '
  'empty space, dry intellectual deadpan humour.',
  'Figure a stecchino a penna nera, grafici e battute; su FLUX.3 klein, solo prompt',
  ['stick figure', 'stickman', 'omino stilizzato', 'xkcd', 'omini a stecchino']),
 ('img-flux3-klein',
  '🦹',
  'Fumetto nero italiano',
  '3m30',
  'tascabile, retino, notte',
  '',
  'Italian crime pocket comic of the 1960s: small-format black-and-white page with two large panels, sharp pen and brush inking, strong spotted '
  'blacks, mechanical grey dot screens for night shadows, elegant cars, villas, masked silhouettes in tight black suits and staring eyes, cinematic '
  'close-ups and low camera angles, realistic faces with hard cheekbones, simple backgrounds, rectangular captions and speech balloons, slightly '
  'rough ink on cheap yellowed paper, cold suspense and ruthless sixties glamour.',
  'Ladri in calzamaglia, tascabile in bianco e nero, retino grigio e notte; su FLUX.3 klein, solo prompt',
  ['Diabolik', 'Kriminal', 'Satanik', 'fumetti neri', 'fumetto nero']),
 ('img-flux3-klein',
  '🫧',
  'Umorismo grafico argentino',
  '3m30',
  'linea tonda, sguardi parlanti',
  '',
  'Argentine humour cartoon of the 1960s and 1970s in the manner of Quino: thin clean pen line with rounded forms, big noses, tiny expressive eyes '
  'and hunched little bodies, precise perspective of offices, streets and living rooms full of small details, delicate parallel hatching for shadow, '
  'black ink on white paper with plenty of air, wordless scene understood at a glance, contrast between tiny individuals and enormous systems, '
  'bittersweet philosophical irony and human tenderness.',
  'Linea pulita e tonda, sguardi parlanti, vignette mute, alla Quino; su FLUX.3 klein, solo prompt',
  ['Quino', 'Mafalda', 'vignetta muta', 'umorismo alla Quino']),
 ('img-flux3-klein',
  '🏹',
  'Fumetto mitologico indiano',
  '3m30',
  'dèi e re in tinte calde',
  '',
  'Indian mythological comic book of the 1970s: heroic gods, kings and sages with serene idealised faces, large outlined eyes, crowns, garlands and '
  'jewellery, soft rounded brush inking, flat warm colours of saffron, peacock blue, crimson, leaf green and lilac, simple palace and forest '
  'backgrounds, dramatic haloes and clouds, narrow caption boxes in pale yellow and round speech balloons, cheap newsprint with visible colour dots '
  'and slight misregistration, devotional clarity and adventurous storytelling.',
  'Dèi e re in colori piatti caldi, contorni morbidi, didascalie; su FLUX.3 klein, solo prompt',
  ['Amar Chitra Katha', 'Indian mythological comic', 'fumetto indiano']),
 ('img-flux3-klein',
  '🌙',
  'Vignette di Feng Zikai',
  '3m30',
  'poche pennellate, infanzia',
  '',
  'Lyrical Chinese ink cartoon of the 1920s and 1930s in the manner of Feng Zikai: a handful of broad soft brush strokes on absorbent paper, '
  'simplified figures with blank faces or just a few dots, willow branches, swallows, moon, teapot or window, large poetic emptiness, occasional '
  'light washes of pale green, blue and rose, calligraphic inscription down one side with a small red seal, unfinished childlike sincerity, quiet '
  'tenderness toward everyday life and seasons.',
  'Poche pennellate, volti senza tratti, infanzia e salici; su FLUX.3 klein, solo prompt',
  ['Feng Zikai', 'Zikai manhua', 'vignetta cinese a pennello']),
 ('img-flux3-klein',
  '🥋',
  'Manhua di kung fu',
  '3m30',
  'colpi con scie di energia',
  '',
  'Hong Kong kung-fu comic of the 1980s and 1990s: hyper-muscular fighters in violent dynamic poses, radiating speed lines, shock waves and swirling '
  'coloured energy trails, extreme foreshortening of fists and feet, detailed hatched anatomy, lush airbrushed colour painting with glowing orange, '
  'electric blue, purple and gold, flying debris, torn clothing, metallic highlights, dense backgrounds of temples or neon streets, large '
  'brush-lettered sound effects in Chinese characters, glossy printing, explosive melodramatic intensity.',
  'Muscoli, colpi con scie di energia, colori aerografati; su FLUX.3 klein, solo prompt',
  ['Hong Kong manhua', 'manhua', 'kung fu comic', 'fumetto di kung fu', 'wuxia manhua']),
 ('img-flux3-klein',
  '🚗',
  'Linea chiara valenciana',
  '3m30',
  'linea chiara, mediterraneo',
  '',
  'Spanish neo clear-line comic of the 1980s from the Valencia school: uniform crisp ink contour without hatching, elegant retro-futurist design '
  'inspired by the 1950s, streamlined cars, modernist villas, boomerang tables and palm trees, flat Mediterranean colours in turquoise, coral, '
  'lemon, lilac and cream with graphic drop shadows, stylish slightly ironic figures, sharply geometric composition, strong sunlight, some Art Deco '
  'lettering, clean album printing on white paper, cool nostalgic glamour and playful adventure.',
  'Linea chiara rétro, design anni 50, colori piatti mediterranei; su FLUX.3 klein, solo prompt',
  ['Valencian ligne claire', 'linea clara valenciana', 'Nueva escuela valenciana']),
 ('img-flux3-klein',
  '🛵',
  'Stile Atom',
  '3m30',
  'spigoli, design anni 50',
  '',
  'Belgian Atom style comic illustration inspired by the late 1950s: lively brush ink outlines with swelling thick and thin strokes, rounded '
  'aerodynamic cars, scooters, lamps and buildings with slanted legs and antenna shapes, asymmetrical kidney forms, flat bright colours in mustard, '
  "red, mint, sky blue and black, spotted shadows with dry-brush feathering, optimistic world's fair modernity, tilted dynamic composition, "
  'off-white paper with light print texture, jazzy elegant energy and wry humour.',
  'Spigoli, auto con pinne e mobili moderni, nostalgia anni 50; su FLUX.3 klein, solo prompt',
  ['Atomium style', 'atoomstijl', 'atomic style comic', 'École de Marcinelle']),
 ('img-flux3-klein',
  '🌵',
  'Western franco-belga',
  '3m30',
  'pennello sporco, deserti',
  '',
  'French realistic western comic of the 1960s and 1970s: dense gritty brush and pen inking, sweaty weather-beaten faces with stubble and wrinkles, '
  'dust, leather, horses and wooden towns drawn with documentary detail, wide cinematic panels of canyons and deserts, dramatic low sun, bold '
  'colourist choices with whole panels in orange, violet, dusty yellow or night blue, heavy spotted shadows, small speech balloons, matt album '
  'printing, spaghetti-western tension and sense of immense space.',
  'Pennello realistico e sporco, deserti, colori innaturali; su FLUX.3 klein, solo prompt',
  ['western a fumetti', 'Franco-Belgian western', 'western comic', 'Blueberry']),
 ('img-flux3-klein',
  '👵',
  'Graphic memoir',
  '3m30',
  'nero pieno, autobiografia',
  '',
  'Autobiographical graphic memoir in stark black and white: simple rounded figures with large dark eyes, thick even brush contours, flat areas of '
  'solid black without hatching or grey, decorative patterns for textiles, walls and crowds, naive frontal staging without realistic perspective, '
  'small regular panels with white gutters, narrow caption boxes of handwritten text, strong symbolic images made from repeated silhouettes, matt '
  'off-white paper, intimate honest narration mixing childlike humour and grief.',
  'Nero pieno e figure semplici, autobiografia, ritmo regolare; su FLUX.3 klein, solo prompt',
  ['graphic memoir', 'Persepolis', 'fumetto autobiografico', 'romanzo grafico autobiografico']),
 ('img-flux3-klein',
  '💪',
  'Supereroi anni 90',
  '3m30',
  'muscoli e trattini ovunque',
  '',
  'American superhero comic of the early 1990s: exaggerated anatomy with huge shoulders and tiny feet, gritted teeth, pouches, straps, spikes, '
  'oversized guns and shredded capes, frantic fine crosshatching and feathered ink lines on every surface, extreme perspective and splash-page '
  'posing that breaks the panel borders, early digital colouring with metallic gradients in purple, teal, red and orange, glowing energy effects, '
  'glossy paper shine, aggressive overloaded attitude and maximum intensity.',
  'Tasche, denti stretti, trattini ovunque, muscoli impossibili; su FLUX.3 klein, solo prompt',
  ['1990s superhero comic', 'comics anni 90', 'supereroe anni 90', 'Image Comics']),
 ('img-flux3-klein',
  '🤖',
  'Manga anni 50',
  '3m30',
  'occhioni, corpi tondi',
  '',
  'Japanese manga of the 1950s: rounded rubbery characters with big oval eyes, small bodies and mitten-like hands inspired by early animation, clean '
  'lively pen outline, simple black shapes and a few parallel lines for speed, cinematic sequence of small regular panels, cheerful futuristic '
  'cities, robots, cars and round clouds, black ink printed on rough pulp paper with one extra red or blue tint, slightly blurred printing, innocent '
  'humanistic optimism and fast visual storytelling.',
  'Occhioni, corpi tondi, tagli da cinema alla Tezuka; su FLUX.3 klein, solo prompt',
  ['Tezuka', 'Osamu Tezuka', 'Astro Boy', '1950s manga', 'manga classico']),
 ('img-flux3-klein',
  '👊',
  'Shōnen manga',
  '3m30',
  'velocità, pose esplosive',
  '',
  'Contemporary Japanese shōnen manga page in black and white: sharp dynamic G-pen lines with strong thick-to-thin variation, spiky hair, determined '
  'eyes and wide shouting mouths, explosive speed lines and impact flashes, dramatic foreshortening, crisp screentone shading with dot gradients, '
  'shattered ground and flying debris, bold solid blacks, slanted panels with figures bursting out of the frame, large hand-drawn sound effects, '
  'clean white highlights, high-energy friendship-and-battle excitement, sharp digital printing.',
  'Linee di velocità, pose esplosive, capelli a punta; su FLUX.3 klein, solo prompt',
  ['shonen', 'shōnen', 'shonen manga', 'battle manga', "manga d'azione"]),
 ('img-flux3-klein',
  '🔪',
  'Seinen dark fantasy',
  '3m30',
  'armature, tratteggio fitto',
  '',
  'Japanese seinen dark fantasy manga: monumental black-and-white drawing with obsessive pen hatching, heavy plate armour, gnarled trees, gothic '
  'architecture and monstrous creatures rendered in engraving-like detail, deep solid blacks, brutal weight and scale, rain, ash and blood-dark '
  'skies, grim realistic faces with scars, dramatic double-page composition seen from below, fine texture on stone, metal and fur, hardly any '
  'screentone, tragic medieval atmosphere, despair and stubborn human will.',
  'Armature e demoni a tratteggio maniacale, neri densi; su FLUX.3 klein, solo prompt',
  ['Berserk', 'dark fantasy manga', 'seinen', 'manga dark fantasy']),
 ('img-flux3-klein',
  '🌀',
  "Manga dell'orrore",
  '3m30',
  'volti sbarrati, spirali',
  '',
  'Japanese horror manga of the 1970s and 1980s: meticulous thin black pen lines, wide staring eyes with tiny pupils, pale faces surrounded by '
  'individually drawn strands of black hair, obsessive hatching on walls, skin and shadows, spirals, cracks and unnatural organic growths, ordinary '
  'houses and school corridors turned claustrophobic, heavy black corners, frozen screaming expressions, sudden full-page close-ups, off-white pulp '
  'paper, slow creeping dread and grotesque beauty.',
  'Volti sbarrati, spirali e vermi, tratteggio minuzioso; su FLUX.3 klein, solo prompt',
  ['horror manga', 'manga horror', 'Umezu', 'J-horror manga']),
 ('img-flux3-klein',
  '🛵',
  'Manga cyberpunk',
  '3m30',
  'megalopoli, moto, macerie',
  '',
  'Japanese cyberpunk manga of the 1980s: incredibly detailed black-and-white linework of a gigantic decaying megacity, tangled cables, pipes, '
  'concrete towers and broken glass in exact perspective, mechanical vehicles with believable engineering, fine even pen lines, precise screentone, '
  'headlight trails and speed blur drawn as streaks, explosions with spherical shock waves and countless fragments, small tough figures against vast '
  'structures, cinematic wide panels, cool urban night mood, rebellion and technological collapse.',
  'Megalopoli dettagliate, moto, cavi e macerie; su FLUX.3 klein, solo prompt',
  ['cyberpunk manga', 'Akira', 'Otomo', 'manga fantascienza anni 80']),
 ('img-flux3-klein',
  '🐻',
  'Animazione sovietica',
  '3m30',
  'fiabe morbide ad acquerello',
  '',
  'Soviet hand-drawn animation from the 1950s to 1970s: gouache painted backgrounds with soft textured brushwork, storybook forests, wooden huts and '
  'snowy villages, rounded expressive characters painted on cels with thin coloured outlines, gentle ornamental touches from Russian folk art and '
  'lacquer miniatures, muted warm palette of birch white, pine green, berry red, ochre and dusk blue, slightly grainy colour film with soft flicker '
  'and small dust marks, kind humorous fairy-tale mood.',
  'Fiabe morbide, boschi ad acquerello, animali dolci; su FLUX.3 klein, solo prompt',
  ['Soviet animation', 'Soyuzmultfilm', 'cartone sovietico', 'cartone russo', 'cartoni sovietici']),
 ('img-flux3-klein',
  '📞',
  'Scuola di Zagabria',
  '3m30',
  'segni ridotti e ironia',
  '',
  'Zagreb school modern animation of the 1960s: radically simplified geometric characters with a wobbly ink line, flat bodies made of triangles and '
  'scribbles, coloured paper, torn textures, newsprint collage and splashes of paint used as background, no realistic perspective, large empty '
  'fields of mustard, grey, red or turquoise, jerky limited-animation poses, abstract signs for noise and emotion, grainy film colour, existential '
  'satire of modern city life, witty experimental design.',
  'Figure ridotte a segni, fondi materici, ironia; su FLUX.3 klein, solo prompt',
  ['Zagreb School', 'Zagreb Film', 'animazione jugoslava', 'animazione di Zagabria']),
 ('img-flux3-klein',
  '🪆',
  'Pupazzi cechi',
  '3m30',
  'pupazzi di legno, poesia',
  '',
  'Czech stop-motion puppet film of the 1950s: hand-carved wooden puppets with unchanging painted faces, large calm eyes and real cloth costumes, '
  'poetic miniature sets with painted skies, gauze, paper leaves and carved architecture, theatrical spotlights and long soft shadows that give '
  'expression to still faces, visible grain of wood and brush marks, muted colour film in amber, moss green, faded blue and red, shallow depth of '
  'field, lyrical folk-tale melancholy and handmade magic.',
  'Pupazzi in legno dai volti fissi, scenografie poetiche, ombre; su FLUX.3 klein, solo prompt',
  ['Czech puppet animation', 'Jiří Trnka', 'Trnka', 'pupazzi di legno cechi', 'stop motion ceca']),
 ('img-flux3-klein',
  '🐶',
  'Cartone TV anni 60',
  '3m30',
  'contorni spessi, fondali semplici',
  '',
  'American television cartoon of the 1960s: limited animation cel with bold black outlines of even weight, characters built from simple geometric '
  'shapes with collars or neckties, flat solid colours, half-lidded eyes and broad grins, stylised backgrounds of sponge-painted trees, skewed '
  'windows and repeated furniture in mismatched colour patches, palette of avocado, orange, turquoise, mustard and pink, colour drifting outside the '
  'lines, slight cel shadows, broadcast film softness, breezy suburban sitcom humour.',
  'Contorni spessi, colletti e cravatte, fondali a spugna ripetuti; su FLUX.3 klein, solo prompt',
  ['Hanna-Barbera', 'Hanna e Barbera', '1960s TV cartoon', 'cartoni TV anni 60']),
 ('img-flux3-klein',
  '🌲',
  'Fondali stilizzati anni 50',
  '3m30',
  'boschi squadrati a gouache',
  '',
  'Stylised 1950s animation background painting in gouache: sharply vertical and horizontal design inspired by Gothic tapestries and Persian '
  'miniatures, trees with square or spiky geometric foliage, every leaf, stone and blade of grass painted as tiny crisp ornament, stacked planes '
  'without atmospheric blur, deep black-green shadows against glowing emerald, turquoise, plum and gold, long slender trunks framing the view, matt '
  'opaque paint, precise dry-brush highlights, majestic quiet, elegant storybook enchantment.',
  'Alberi squadrati, boschi gotici a gouache, ombre a lama, alla Eyvind Earle; su FLUX.3 klein, solo prompt',
  ['Eyvind Earle', 'stylized 1950s background', 'sfondo stilizzato anni 50', 'fondale animato anni 50']),
 ('img-flux3-klein',
  '😖',
  'Cartone anni 90',
  '3m30',
  'contorno nervoso, smorfie',
  '',
  'American television cartoon of the 1990s: wobbly thick black outlines of irregular width, oddly shaped heads, bulging eyes, crooked teeth and '
  'spindly limbs, grotesque close-up expressions, deliberately ugly-cute design, cel-painted flat colours in mustard, purple, teal, brick orange and '
  'sickly green, skewed walls, wonky furniture, splattered and scribbled patterns in the background, slight cel shadow and tube-television softness, '
  'chaotic suburban kid energy, gross-out humour and surreal imagination.',
  'Contorno nervoso, occhi sporgenti, colori acidi, smorfie; su FLUX.3 klein, solo prompt',
  ['1990s cartoon', 'Nicktoons', 'cartoni anni 90', 'cartone Nickelodeon']),
 ('img-flux3-klein',
  '🍭',
  'Cartone moderno tondo',
  '3m30',
  'occhi a puntino, pastelli',
  '',
  'American animated series look of the 2010s: thin clean even outlines, noodle-like bendy arms without elbows, small black dot eyes and tiny curved '
  'mouths, soft rounded shapes, flat pastel and candy colours in mint, lilac, peach, sky blue and lemon, backgrounds painted with fine coloured '
  'linework, whimsical landscapes of gentle hills, odd houses and floating things, simple two-tone lighting, crisp digital edges, relaxed friendly '
  'mood mixing innocent adventure with dreamy melancholy.',
  'Occhi a puntino, braccia a spaghetto, pastelli, fondali sognanti; su FLUX.3 klein, solo prompt',
  ['modern rounded cartoon', 'Adventure Time', 'CalArts style', 'cartone Cartoon Network']),
 ('img-flux3-klein',
  '🔧',
  'Animazione 3D pittorica',
  '3m30',
  '3D con pennellate',
  '',
  'Painterly 3D animation style: three-dimensional characters textured with visible hand-painted brushstrokes, angular planes of colour describing '
  'faces, dramatic rim light and coloured bounce light, painted two-dimensional smoke, sparks and backgrounds combined with sculpted forms, '
  'sophisticated palette of deep teal, plum, amber and copper, strong chiaroscuro, Art Nouveau and industrial design details, expressive realistic '
  'emotion with stylised proportions, cinematic lenses and shallow depth, rich oil-like texture, intense dramatic atmosphere.',
  'Modelli 3D con texture a pennellate, luce da quadro; su FLUX.3 klein, solo prompt',
  ['painterly 3D animation', 'Arcane', '3D dipinto', 'animazione 3D dipinta']),
 ('img-flux3-klein',
  '🦾',
  'Super robot anni 70',
  '3m30',
  'robot squadrati, primari',
  '',
  'Japanese super robot animation of the 1970s: colossal humanoid machine with simple heroic volumes, horned helmet, broad chest plates and glowing '
  'eyes, thick uneven hand-inked outlines, cel paint in primary red, blue, yellow, black and white, hard two-tone shadow, painted gouache '
  'backgrounds of volcanoes, secret bases and stormy seas, low-angle power poses, lightning and radiating light rays, slightly faded film colour '
  'with dust specks and grain, bold naive heroism and roaring enthusiasm.',
  'Robot squadrati a colori primari, linee spesse, pose eroiche; su FLUX.3 klein, solo prompt',
  ['Mazinga', 'Mazinger', 'Goldrake', 'super robot', 'robottoni', 'robot anni 70', 'mecha anni 70']),
 ('img-flux3-klein',
  '🌃',
  'OVA anni 80',
  '3m30',
  'neon, cromature, dettaglio',
  '',
  'Japanese direct-to-video anime of the late 1980s: highly detailed cel animation with fine lines, glossy mechanical design, glowing panels and '
  'reflective visors, big layered hair with sharp highlights, airbrushed backlight glow and lens flares, rain-soaked neon city at night in magenta, '
  'cyan and deep blue, hard-edged double shadows on skin and metal, painted urban backgrounds full of signs and steam, 4:3 film grain and slight '
  'colour bleed, synth-driven melancholy and cool futuristic glamour.',
  'Città notturne a cel, cromature, luci diffuse e dettagli meccanici; su FLUX.3 klein, solo prompt',
  ['1980s OVA', 'OVA', 'Bubblegum Crisis', 'anime cyberpunk anni 80']),
 ('img-flux3-klein',
  '🌅',
  'Anime dai cieli luminosi',
  '3m30',
  'nuvole immense, riflessi',
  '',
  'Contemporary Japanese animated film look with breathtaking skies: towering cumulus clouds lit from behind, vivid gradients from cobalt to pink '
  'and gold, sun rays, lens flare, drifting petals or raindrops with sparkling reflections, hyper-detailed backgrounds of ordinary streets, railway '
  'wires and windows painted with luminous precision, small clean-lined characters with soft rim light, saturated blue, violet, peach and turquoise, '
  'wet surfaces acting as mirrors, wide-angle composition, aching romantic nostalgia of a fleeting moment.',
  'Nuvole enormi, riflessi, treni e tramonti iperreali; su FLUX.3 klein, solo prompt',
  ['Makoto Shinkai', 'Shinkai', 'Your Name', 'luminous anime sky', 'anime alla Shinkai']),
 ('img-flux3-klein',
  '🏃',
  'Rotoscopio',
  '3m30',
  'figure vere ricalcate',
  '',
  'Rotoscoped animation: real movement and anatomy traced frame by frame from live footage, loose trembling contour lines that do not quite match '
  'the colour areas beneath, flat patches of simplified light and shadow crawling like cut paper, natural casual poses and realistic proportions '
  'combined with painterly surfaces, subdued skin tones with unexpected blue, ochre and violet planes, backgrounds reduced to shifting blocks of '
  'colour, slight boiling texture, dreamy uneasy feeling between documentary film and drawing.',
  'Figure vere ricalcate, campiture che tremano; su FLUX.3 klein, solo prompt',
  ['rotoscoping', 'rotoscope', 'animazione a rotoscopio', 'rotoscoping animation']),
 ('img-flux3-klein',
  '🎣',
  'Pittura su vetro animata',
  '3m30',
  'olio mosso con le dita',
  '',
  'Paint-on-glass animation frame: slow-drying oil paint pushed with fingertips and soft brushes on backlit glass, luminous translucent colour with '
  'visible finger smears, swirling transitions where one form melts into the next, warm golden light glowing through thin layers, deep blue, amber, '
  'sea green and brown, soft edges without any outline, realistic impressionistic light, layered glass giving gentle depth and blur, streaky marks '
  'of wiped paint, tender epic lyricism of wind, water and memory.',
  'Olio mosso con le dita, luce da dietro, forme che si sciolgono; su FLUX.3 klein, solo prompt',
  ['paint-on-glass', 'paint on glass animation', 'animazione a olio su vetro', 'Petrov']),
 ('img-flux3-klein',
  '⏳',
  'Animazione di sabbia',
  '3m30',
  'sabbia su vetro illuminato',
  '',
  'Sand animation on a lightbox seen from above: fine dark sand scattered, swept and drawn with fingers on an evenly backlit glass plate, glowing '
  'warm amber and cream light where the sand is thin, deep brown and black where it is piled, soft granular gradients, sharp lines made by a '
  'fingernail, finger trails and scattered grains at the edges, simple expressive silhouettes, monochrome sepia tones, slight vignette, ephemeral '
  'flowing image, quiet handmade poetry of a live performance.',
  'Sabbia su vetro illuminato, seppia e ombre a mano; su FLUX.3 klein, solo prompt',
  ['sand animation', 'sand art animation', 'animazione con la sabbia']),
 ('img-flux3-klein',
  '🧦',
  'Pupazzi di stoffa',
  '3m30',
  'gommapiuma, pelo, bocche larghe',
  '',
  'Foam and fleece hand-puppet characters for television, 1970s: wide mouths with felt tongues, ping-pong ball eyes with black felt pupils, fuzzy '
  'antron fleece or shaggy fake fur in bright blue, orange, green and purple, stitched seams softly visible, thin arm rods, floppy ostrich-feather '
  'hair, simple cloth costumes, handmade studio sets with painted flats and oversized props, warm three-point studio lighting, slight videotape '
  'softness, shallow framing at chest height, goofy good-natured vaudeville humour.',
  'Pupazzi di gommapiuma e pelo, occhi a pallina, bocche larghe; su FLUX.3 klein, solo prompt',
  ['Muppet', 'Muppets', 'pupazzi di stoffa', 'felt puppet', 'hand puppet', 'burattini di stoffa']),
 ('img-flux3-klein',
  '🎬',
  'Manifesto cinematografico ceco',
  '3m30',
  'collage e surrealismo',
  '',
  'Czechoslovak film poster of the 1960s: surreal photo-collage of cut-out engravings, faces, eyes and hands combined with torn paper, bold flat '
  'colour fields and hand-drawn marks, poetic metaphor instead of film scenes, unexpected scale jumps, duotone and halftone textures, restrained '
  'palette of black, cream, vermilion, violet or acid green, small elegant sans-serif or handwritten lettering placed with care, small vertical '
  'format, matt offset paper with fold lines, dark absurd wit and quiet dreamlike unease.',
  'Collage, retini ingranditi e surrealismo elegante; su FLUX.3 klein, solo prompt',
  ['Czech film poster', 'poster ceco', 'manifesto ceco', 'poster cinematografico ceco']),
 ('img-flux3-klein',
  '✊',
  'Manifesto cubano',
  '3m30',
  'serigrafia piatta e tropicale',
  '',
  'Cuban silkscreen poster of the 1960s and 1970s: bold flat shapes in unmodulated hot colours, orange, magenta, turquoise, yellow, black and red, '
  'simplified high-contrast silhouettes and psychedelic contour echoes, one strong visual idea with ingenious symbolism, hand-cut stencil edges with '
  'slight overlaps and visible ink thickness, tropical Pop energy, plenty of plain background, small multilingual text line, vertical poster format '
  'on thin matt paper, poor means turned into brilliance, joyful solidarity and revolutionary optimism.',
  'Serigrafie a colori piatti, silhouette e solidarietà, tropicali e pop; su FLUX.3 klein, solo prompt',
  ['Cuban poster', 'OSPAAAL', 'poster cubano', 'ICAIC']),
 ('img-flux3-klein',
  '🎥',
  'Manifesto costruttivista di cinema',
  '3m30',
  'volti ritagliati, vortici',
  '',
  'Soviet Constructivist cinema poster of the late 1920s: hand-lithographed imitation of photographic faces and figures cut out and placed on tilted '
  'geometric planes, dizzying perspective from above or below, spirals, concentric circles and diagonal beams, film strip and skyscraper motifs, '
  'limited inks in vermilion, black, cold grey, yellow-ochre and blue on cream paper, bold Cyrillic block letters wrapped around circles or climbing '
  'diagonals, grainy crayon shading, mechanical rhythm, urgent avant-garde dynamism.',
  'Volti fotografici ritagliati, vortici e prospettive impossibili alla Stenberg; su FLUX.3 klein, solo prompt',
  ['Stenberg', 'fratelli Stenberg', 'Constructivist film poster', 'poster costruttivista']),
 ('img-flux3-klein',
  '🔲',
  'Secessione viennese grafica',
  '3m30',
  'quadratini, oro e nero',
  '',
  'Viennese Secession graphic design from about 1900 to 1908: strict square format and grids, small black-and-white checkerboard squares, gold and '
  'black ornament, elongated stylised figures with flowing hair enclosed in rectangles, flat colour without depth, hand-drawn block lettering packed '
  'into dense rectangular fields, stylised laurel, roses and spirals, large calm empty areas, printed in two or three inks such as gold, black and '
  'brick red on cream paper, refined geometric elegance and solemn modernity.',
  'Quadratini, oro e nero, lettere a blocco, figure verticali; su FLUX.3 klein, solo prompt',
  ['Vienna Secession', 'Ver Sacrum', 'secessione viennese', 'Wiener Werkstätte', 'Koloman Moser']),
 ('img-flux3-klein',
  '🌈',
  'Grafica anni 60 alla Push Pin',
  '3m30',
  'arcobaleni, profili neri',
  '',
  'American psychedelic-retro graphic design of the late 1960s: eclectic mix of Art Nouveau curves, Victorian ornament and comic-book outline, fine '
  'uniform black contour filled with flat bright colour, rainbow bands, swirling hair, clouds and stylised flowers, solid silhouettes with colourful '
  'patterns inside, warm cream ground, orange, magenta, royal blue, green and yellow, chunky rounded custom lettering, witty visual puns, offset '
  'print crispness, cheerful intelligent optimism of a New York design studio.',
  'Capelli arcobaleno, profili neri, ombre tonde, rétro colorato; su FLUX.3 klein, solo prompt',
  ['Push Pin Studios', 'Push Pin', 'Milton Glaser', 'grafica pop anni 60']),
 ('img-flux3-klein',
  '🔴',
  'Grafica giapponese moderna',
  '3m30',
  'cerchi rossi, vuoto',
  '',
  'Japanese modernist poster of the 1960s: monumental simplicity with one powerful geometric form such as a circle, wave or fan centred on a wide '
  'empty ground, pure vermilion, gold, black, white and deep blue, perfectly smooth gradients and razor-sharp edges, precise photogravure photograph '
  'or flat silkscreen shape, very small disciplined sans-serif lettering aligned under the image, strict balance between tradition and international '
  'modernism, glossy fine printing, immense calm and controlled tension.',
  'Cerchi rossi, volti geometrici, vuoto e sfumature perfette; su FLUX.3 klein, solo prompt',
  ['Japanese modernist graphic design', 'Yusaku Kamekura', 'grafica giapponese anni 60', 'poster giapponese moderno']),
 ('img-flux3-klein',
  '🗻',
  'Collage pop giapponese',
  '3m30',
  'sole raggiato, kitsch',
  '',
  'Japanese pop collage poster of the 1960s: rising-sun rays in red and white, stylised waves, bullet trains, roses, playing-card figures and '
  'cut-out photographs mixed with woodblock-print borrowings, loud flat silkscreen colours in scarlet, cobalt, yellow, pink and green, hard '
  'outlines, decorative frames and banners with mixed Japanese and Latin lettering, symmetrical shrine-like composition crowded with ironic kitsch, '
  'morbid humour and nostalgia, visible halftone dots, electric theatrical underground energy.',
  'Sole raggiato, onde, foto e kitsch, colori saturi; su FLUX.3 klein, solo prompt',
  ['Tadanori Yokoo', 'Japanese pop collage', 'collage giapponese', 'pop giapponese']),
 ('img-flux3-klein',
  '🎪',
  'Manifesto da circo',
  '3m30',
  'tigri, acrobati, caratteri giganti',
  '',
  'American and European circus poster from about 1900: full-colour stone lithograph with roaring animals, acrobats, clowns and bareback riders in '
  'impossible action, crowded spectacular composition with inset medallions, deep red, golden yellow, royal blue and green, stippled crayon shading '
  'on faces and fur, huge ornate drop-shadowed letters curving across banners, striped tents, stars and scrolls, creases, pinholes and torn edges '
  'from outdoor posting, loud boastful excitement and sawdust glamour.',
  'Tigri, acrobati e caratteri giganti, litografia accesa; su FLUX.3 klein, solo prompt',
  ['circus poster', 'manifesto del circo', 'poster da circo', 'vintage circus poster']),
 ('img-flux3-klein',
  '🥊',
  'Manifesto in caratteri di legno',
  '3m30',
  'righe di caratteri consumati',
  '',
  'Letterpress broadside printed from wood type: stacked lines of mismatched condensed, slab-serif and fat-face letters filling the full width, '
  'small woodcut or linocut image in the middle, two inks such as red and black or blue and orange on rough cream card, worn type with scratches, '
  'nicks and uneven inking, visible impression pressed into the paper, stars, pointing hands and thick rules as ornament, slight misalignment, '
  'lively fairground and concert-hall announcement character.',
  'Righe di caratteri diversi, inchiostro consumato, due colori; su FLUX.3 klein, solo prompt',
  ['letterpress', 'wood type poster', 'letterpress poster', 'stampa a caratteri mobili']),
 ('img-flux3-klein',
  '🦖',
  'Locandina di film di serie B',
  '3m30',
  'mostri, urla, lettere che colano',
  '',
  'American B-movie poster of the 1950s: lurid painted montage with a gigantic monster towering over tiny fleeing people, screaming faces in '
  'close-up, searchlights and burning cities, gouache and airbrush in toxic green, blood red, orange and purple with deep black shadows, dramatic '
  'low viewpoint, jagged dripping three-dimensional title lettering at a steep angle, sensational taglines in yellow, coarse offset dots on folded '
  'paper, hysterical atomic-age menace with unintentional humour.',
  'Mostri giganti, urla, lettere che colano, giallo e rosso; su FLUX.3 klein, solo prompt',
  ['B movie poster', 'film di serie B', 'B-movie', 'poster horror anni 50']),
 ('img-flux3-klein',
  '🤘',
  'Copertina heavy metal',
  '3m30',
  'demoni, fulmini, loghi appuntiti',
  '',
  'Heavy metal album cover painting of the 1980s: apocalyptic fantasy scene in airbrush and acrylic, skulls, chains, armour, demons, lightning and '
  'burning ruins, electric blue, toxic green, crimson and molten orange over deep black, extremely detailed bones, muscles and metal reflections, '
  'low heroic viewpoint, central symmetrical icon, swirling smoke and radiating light, jagged chrome lettering at the top, square format with slight '
  'vinyl sleeve wear, exaggerated theatrical darkness and adolescent power.',
  'Demoni, guerrieri e fulmini, loghi appuntiti; su FLUX.3 klein, solo prompt',
  ['heavy metal album cover', 'copertina metal', 'heavy metal', 'album metal']),
 ('img-flux3-klein',
  '🎸',
  'Copertina prog rock',
  '3m30',
  'paesaggi alieni gentili',
  '',
  'Progressive rock album cover of the early 1970s: dreamlike alien landscape in ink, gouache and airbrush, floating islands, natural stone arches, '
  'twisted bonsai-like trees, organic insect-like machines and still lakes, smooth gradient skies from deep green to turquoise and gold, delicate '
  'fine outlines with soft watery texture, vast quiet distances, small mysterious details, flowing liquid lettering, square gatefold format with '
  'slight cardboard wear, meditative cosmic romanticism and otherworldly calm.',
  'Isole volanti, archi di roccia, paesaggi alieni gentili; su FLUX.3 klein, solo prompt',
  ['prog rock album cover', 'progressive rock cover', 'Roger Dean', 'copertina di disco prog']),
 ('img-flux3-klein',
  '🐘',
  'Pubblicità italiana anni 60',
  '3m30',
  'forme giocose, fondo bianco',
  '',
  'Italian advertising poster of the 1950s and 1960s: one playful synthetic image built from elementary shapes, spheres, half circles and cylinders, '
  'object and character fused into a visual pun, clean white or single-colour background, soft airbrushed volume combined with flat colour, vivid '
  'red, black, yellow and blue, smiling surreal simplicity, very large bold lowercase lettering, a lot of empty space, offset lithograph on smooth '
  'paper, ironic elegance of the economic boom years.',
  'Forme semplici e giocose, parole-immagine, fondo bianco, alla Testa; su FLUX.3 klein, solo prompt',
  ['Armando Testa', 'Carosello', 'Italian 1960s advertising', 'pubblicità anni 60', 'réclame italiana']),
 ('img-flux3-klein',
  '🔠',
  'Tipografia grunge',
  '3m30',
  'lettere graffiate e sporche',
  '',
  'Deconstructed grunge graphic design of the early 1990s: overlapping scratched, blurred and cut-off typewriter and sans-serif letters in clashing '
  'sizes, text running into other text until nearly illegible, photocopy noise, torn tape, ink smears, stains and rough halftone photographs, '
  'misregistered layers in rust, mustard, dirty white, black and petrol blue, crooked columns and upside-down fragments, dust and scratches '
  'everywhere, no visible grid, nervous anti-design attitude of an alternative music magazine.',
  'Lettere graffiate e sovrapposte, sporco, testo illeggibile; su FLUX.3 klein, solo prompt',
  ['grunge typography', 'David Carson', 'grafica grunge', 'grunge design']),
 ('img-flux3-klein',
  '🪩',
  'Volantino rave',
  '3m30',
  'frattali, fluo, cromature',
  '',
  'Rave party flyer of the early to mid 1990s: fluorescent fractals, spirals and tunnel grids, chrome three-dimensional spheres and alien shapes '
  'from early computer rendering, smiling suns, dolphins, planets and lightning, acid yellow, hot pink, ultraviolet, lime and cyan on black, warped '
  'metallic lettering with bevel and glow, lens flares, kaleidoscopic symmetry, crammed small text blocks, glossy cheap card with trimmed edges, '
  'ecstatic techno-futurist overload and naive digital optimism.',
  'Frattali, faccine, cromature 3D e acidi fluorescenti; su FLUX.3 klein, solo prompt',
  ['rave flyer', 'volantino techno', 'acid graphics', 'flyer anni 90']),
 ('img-flux3-klein',
  '📮',
  'Francobollo',
  '3m30',
  'bordo dentellato, incisione',
  '',
  'Classic engraved postage stamp from the first half of the twentieth century: tiny intaglio picture built from extremely fine curved parallel '
  'lines, dots and cross-hatching in one deep ink such as carmine, Prussian blue, bottle green or violet, ornamental frame with scrolls and a value '
  'numeral in the corners, small country-name lettering, slightly raised ink, perforated white edge with regular teeth, cream gummed paper fibre '
  "visible, part of a round black postmark, miniature dignity and collector's precision.",
  'Incisione minuta, bordo dentellato, valore e cornice; su FLUX.3 klein, solo prompt',
  ['francobollo', 'francobolli', 'postage stamp', 'stamp']),
 ('img-flux3-klein',
  '💶',
  'Banconota',
  '3m30',
  'bulino e rosoni guilloché',
  '',
  'Engraved banknote design: portrait or vignette cut in steel with flowing contour-following lines of varying thickness, surrounded by intricate '
  'guilloché rosettes and lathe-work spirals, interlacing hairline waves in pastel green, pink, blue and ochre shifting gradually across the paper, '
  'ornate denomination numerals in the corners, micro-lines, serial number and official seal, crisp raised dark green or brown ink on cotton paper '
  'with tiny coloured fibres, symmetrical horizontal layout, precise official grandeur.',
  'Ritratto a bulino, rosoni guilloché, inchiostri verde e viola; su FLUX.3 klein, solo prompt',
  ['banconota', 'banconote', 'banknote', 'guilloché', 'carta moneta']),
 ('img-flux3-klein',
  '🦁',
  'Araldica',
  '3m30',
  'scudi e leoni rampanti',
  '',
  'Medieval heraldic coat of arms from an illuminated armorial roll: strongly stylised beast or emblem stretched to fill a pointed shield, flat '
  'heraldic tinctures of red, blue, black and green against gold and silver, thick dark outlines, claws and tongue in contrasting colour, strict '
  'divisions such as chevrons, bars and quarters, helmet with crest and ragged leaf-like mantling around it, small banner scroll below, gouache and '
  'gold leaf on parchment, slight flaking, proud ceremonial clarity.',
  'Scudi, leoni rampanti, smalti piatti e mantelli frastagliati; su FLUX.3 klein, solo prompt',
  ['heraldry', 'stemma', 'araldica', 'stemma araldico', 'coat of arms', 'blasone']),
 ('img-flux3-klein',
  '🐈',
  'Etichetta di fiammiferi',
  '3m30',
  'tre inchiostri fuori registro',
  '',
  'Vintage matchbox label from the 1920s to 1950s, Swedish, Indian, Japanese or Eastern European type: one bold central emblem, animal or object, '
  'printed in two or three flat inks such as red, black and yellow on thin cheap paper, rough misregistered colours and ink spread, thick simple '
  'outlines, radiating rays, stars and ornate tiny frame, short arched lettering above and below, coarse dots, paper wrinkles and worn corners, '
  'naive powerful graphic charm at miniature scale.',
  'Un animale o un oggetto in tre inchiostri fuori registro; su FLUX.3 klein, solo prompt',
  ['matchbox label', 'matchbox art', 'scatola di fiammiferi', 'etichetta fiammiferi']),
 ('img-flux3-klein',
  '🚇',
  'Mappa della metropolitana',
  '3m30',
  'linee a 45 gradi, pallini',
  '',
  'Modernist metro transport diagram: geography turned into clean lines running only horizontally, vertically and at forty-five degrees with rounded '
  'corners, each line a different flat colour such as red, blue, green, yellow, brown and black, evenly spaced small tick marks and white '
  'interchange circles with black outline, a simplified pale blue river band, small neat sans-serif station names, plain white background, constant '
  'line width, perfect order and legibility, the subject translated into the same schematic line system.',
  'Linee colorate a 45 gradi, stazioni a pallino, scritte pulite; su FLUX.3 klein, solo prompt',
  ['subway map', 'tube map', 'metro map', 'mappa della metropolitana', 'mappa della metro']),
 ('img-flux3-klein',
  '🎮',
  'Scatola di videogioco anni 80',
  '3m30',
  'epica ad aerografo',
  '',
  'Home video game box art of the early 1980s: dramatic airbrush and gouache painting promising far more than the simple game inside, heroic '
  'figures, spaceships, monsters and explosions arranged in swirling montage, rainbow gradients, glowing laser trails, starry black background, '
  'saturated orange, purple, red and electric blue, dynamic perspective toward the viewer, rounded bold title lettering and coloured border stripes, '
  'slightly scuffed cardboard package with print grain, wide-eyed arcade adventure.',
  'Illustrazione epica ad aerografo per un gioco di quattro pixel; su FLUX.3 klein, solo prompt',
  ['video game box art', 'box art anni 80', 'copertina di videogioco anni 80', 'Atari box art']),
 ('img-flux3-klein',
  '💧',
  'Frutiger Aero',
  '3m30',
  'vetro lucido, acqua, prati',
  '',
  'Glossy optimistic digital interface aesthetic from about 2005 to 2012: translucent glass surfaces with bright curved reflections, water droplets, '
  'bubbles, lush green grass, blue sky with soft clouds, tropical fish and swirling light ribbons, aqua, lime, azure and white, heavy lens flare and '
  'bokeh, smooth rounded shapes with gel-like shine, crisp high-definition stock photo look merged with clean vector curves, fresh air and sunlight '
  'everywhere, friendly eco-technological utopia.',
  'Vetro lucido, gocce, prati, cielo azzurro, bolle e pesci; su FLUX.3 klein, solo prompt',
  ['Web 2 glossy', 'grafica lucida anni 2000', 'Windows Vista']),
 ('img-flux3-klein',
  '📎',
  'Clip art anni 90',
  '3m30',
  'omini da ufficio a macchie',
  '',
  'Office software clip art of the 1990s: simple vector cartoon with a brush-like black outline that swells from thin to thick, flat colour blobs '
  'deliberately offset from the lines, faceless or cheerful generic figures with briefcases, computers, light bulbs and arrows, limited palette of '
  'teal, purple, mustard, red and grey, abstract geometric patch or squiggle behind the subject, pure white background, jagged early digital edges, '
  'naive corporate enthusiasm of a slide presentation.',
  'Omini da ufficio a contorno variabile e macchie di colore; su FLUX.3 klein, solo prompt',
  ['1990s clip art', 'clip art', 'clipart', 'Microsoft clip art']),
 ('img-flux3-klein',
  '🍺',
  'Avventura grafica anni 90',
  '3m30',
  '256 colori, ironia',
  '',
  'Point-and-click adventure game background of the early 1990s: 256-colour hand-painted pixel scene at low resolution, rich dithering creating soft '
  'gradients, moody night blue, violet and warm lantern orange, theatrical wide composition with clear paths and intriguing objects, crooked '
  'perspective, detailed wood, stone and foliage made of few pixels, small characters at the centre, slight crunchy scan-in texture from paintings, '
  'no anti-aliased smoothness, humorous storybook mystery and cosy exploration.',
  'Fondali dipinti in 256 colori, prospettive storte, ironia; su FLUX.3 klein, solo prompt',
  ['Monkey Island', 'point and click', 'avventura LucasArts', 'VGA adventure game', 'avventura punta e clicca']),
 ('img-flux3-klein',
  '🔺',
  'Grafica vettoriale arcade',
  '3m30',
  'linee fosforescenti su nero',
  '',
  'Vector arcade monitor graphics from about 1980: everything drawn with thin glowing straight lines on a pitch-black screen, wireframe shapes '
  'without any fill, hidden lines visible, bright dots at the vertices where the electron beam rests, soft phosphor bloom and faint trails behind '
  'moving objects, monochrome white-blue or pure green, red and yellow lines, strict geometric perspective, large empty darkness, small angular '
  'stroke-built numerals at the top, hypnotic minimal space-age tension.',
  'Linee fosforescenti su nero, wireframe; su FLUX.3 klein, solo prompt',
  ['vector arcade', 'vector graphics arcade', 'Asteroids', 'wireframe', 'vettoriale arcade']),
 ('img-flux3-klein',
  '🧱',
  'Pixel art in scena 3D',
  '3m30',
  'pixel con luce e sfocatura',
  '',
  'Modern role-playing game look combining pixel sprites with a three-dimensional diorama: chunky low-resolution characters standing in detailed '
  'voxel-like environments with pixel-textured walls, trees and water, strong tilt-shift blur in foreground and background, glowing particles, '
  'volumetric sunbeams, bloom around lanterns and realistic reflections, raised camera angle, warm amber against cool teal shadows, slight vignette, '
  'crisp square pixels next to smooth modern light, miniature theatre feeling, nostalgic and magical.',
  'Personaggi a pixel in diorami con luce e sfocatura moderne; su FLUX.3 klein, solo prompt',
  ['HD-2D', 'HD 2D', 'pixel art 3D', 'Octopath Traveler']),
 ('img-flux3-klein',
  '🐚',
  'Arte frattale',
  '3m30',
  'spirali infinite autosimili',
  '',
  'Fractal art computed from escape-time formulas: infinitely nested spirals, seahorse tails, filaments and self-similar bulbs repeating at every '
  "scale, the subject's shapes growing out of the recursive structure, smooth continuous colour bands flowing from deep indigo through electric "
  'blue, gold, orange and white, razor-sharp mathematical detail along the boundaries, soft glow and slight three-dimensional shading, deep black '
  'interior areas, centred zoom composition pulling the eye inward, hypnotic cosmic complexity.',
  'Spirali infinite autosimili, gradienti elettrici; su FLUX.3 klein, solo prompt',
  ['fractal art', 'frattale', 'frattali', 'Mandelbrot', 'fractal']),
 ('img-flux3-klein',
  '🔮',
  'Primo ray tracing',
  '3m30',
  'sfere a specchio, scacchiera',
  '',
  'Pioneering ray-traced computer graphics of the 1980s: perfectly smooth mirrored and glass spheres, cones and cylinders over an endless '
  'checkerboard floor, exact reflections of reflections, hard-edged shadows from one point light, simple blue-to-white gradient sky, primary plastic '
  'colours with small round white highlights, no dirt and no texture beyond simple marble or wood patterns, slight jagged edges and colour banding, '
  'empty mathematical space, subject modelled from basic solids, eerie pristine early digital wonder.',
  'Sfere a specchio su scacchiera, prima computer grafica; su FLUX.3 klein, solo prompt',
  ['early ray tracing', 'ray tracing', 'primo rendering', 'computer grafica anni 80']),
 ('img-flux3-klein',
  '👰',
  'Cammeo',
  '3m30',
  'rilievo chiaro in ovale',
  '',
  'Carved shell or agate cameo: white relief standing out from a smooth brown, coral or blue-grey lower layer of the same stone, strict profile or '
  'small mythological scene, extremely delicate carving where thinner areas let the dark ground shine through as half-tones, soft polished surfaces, '
  "curls, leaves and drapery cut with jeweller's precision, oval format in a thin gold frame with rope edge or seed pearls, macro museum photograph "
  'with gentle side light, classical serene refinement.',
  'Rilievo chiaro su strato bruno o azzurro, ovale; su FLUX.3 klein, solo prompt',
  ['cammeo', 'cammei', 'cameo carving', 'cameo']),
 ('img-flux3-klein',
  '🦋',
  'Filigrana',
  '3m30',
  "trine di filo d'argento",
  '',
  'Silver and gold filigree jewellery work: the whole form built from hair-thin twisted wires curled into tiny scrolls, spirals, rosettes and '
  'lattice, soldered inside a slightly thicker outer frame, small granules of metal like beads at the joints, completely openwork so that light and '
  'background show through, bright polished highlights with darker oxidised recesses, delicate symmetrical construction, macro photograph on dark '
  'velvet with soft reflections and crisp shadows, airy precious lacework in metal.',
  "Trine di filo d'argento e granuli; su FLUX.3 klein, solo prompt",
  ['filigrana', 'filigree', "filigrana d'argento"]),
 ('img-flux3-klein',
  '🥚',
  'Uovo imperiale',
  '3m30',
  'smalto, oro e sorpresa',
  '',
  "Imperial Russian jewelled egg and objet d'art from about 1900: translucent guilloché enamel in rose, royal blue, pale green or pearly white over "
  'engine-turned sunburst engraving, applied gold garlands, laurel swags, ribbons and tiny diamond-set trellis, pearls and rubies, hinged opening '
  'with a miniature surprise inside, slender ornate gold stand, flawless mirror polish, dark neutral background with sparkling studio reflections, '
  'macro sharpness, extravagant court luxury and watchmaker precision.',
  'Smalto guilloché traslucido, oro, perline, sorpresa dentro; su FLUX.3 klein, solo prompt',
  ['Fabergé', 'uovo Fabergé', 'Fabergé egg', 'uovo imperiale']),
 ('img-flux3-klein',
  '🐉',
  'Giada scolpita',
  '3m30',
  'pietra verde traslucida',
  '',
  'Chinese carved jade: smooth translucent nephrite in pale celadon, mutton-fat white or spinach green with natural russet veins, rounded softly '
  'polished volumes without sharp edges, openwork and low relief of scrolling clouds, waves, fungus and coiled creatures cut from a single stone, '
  'waxy inner glow where light passes through thin parts, fine incised lines, small carved dark-wood stand, plain grey background, quiet soft museum '
  'lighting, cool tactile serenity and scholarly elegance.',
  'Pietra verde latte traslucida, forme levigate; su FLUX.3 klein, solo prompt',
  ['giada', 'jade carving', 'giada cinese', 'carved jade']),
 ('img-flux3-klein',
  '🐳',
  'Scrimshaw',
  '3m30',
  'navi e balene incise su osso',
  '',
  "Nineteenth-century sailor's scrimshaw: fine lines and dots scratched with a needle into polished cream-coloured whale tooth or bone and filled "
  'with black lampblack ink, naive but patient drawing of ships, waves, rigging, stars and portraits, short parallel hatching for shadow, a touch of '
  'faded red or green, curved glossy surface with natural grain, tiny cracks and honey-yellow patina toward the base, decorative rope or leaf '
  'borders, dark background, lonely seafaring nostalgia.',
  "Navi e balene incise a inchiostro su dente d'avorio; su FLUX.3 klein, solo prompt",
  ['scrimshaw', 'incisione su avorio', 'incisione su osso di balena']),
 ('img-flux3-klein',
  '🐺',
  'Pirografia',
  '3m30',
  'disegno bruciato nel legno',
  '',
  'Pyrography on light wood: image burned with a hot metal tip into smooth birch or lime panel, lines ranging from pale golden tan to deep charcoal '
  'brown, soft scorched halos around darker strokes, shading built from dots, short strokes and fur-like hatching, natural wood grain and a few '
  'knots running through the picture as background, no other colour, slightly sunken burnt lines catching side light, raw bark or plain edge, warm '
  'rustic handcrafted feeling.',
  'Disegno bruciato nel legno chiaro, toni seppia; su FLUX.3 klein, solo prompt',
  ['pyrography', 'wood burning', 'pirografo', 'pirografia']),
 ('img-flux3-klein',
  '🤹',
  'Scultura di filo metallico',
  '3m30',
  'disegni in fil di ferro',
  '',
  'Wire sculpture made from a continuous length of bent black or silver metal wire: three-dimensional line drawing in space, contours looping and '
  'twisting around themselves, small coils for eyes and joints, hollow transparent volumes, visible plier marks and slight wobble in the curves, '
  'suspended or standing on a tiny base in front of a plain white wall, sharp cast shadow forming a second drawing beside it, soft gallery light, '
  'weightless humour, balance and playful economy of means.',
  "Volti e animali disegnati nell'aria col fil di ferro; su FLUX.3 klein, solo prompt",
  ['wire sculpture', 'scultura in fil di ferro', 'wire art', 'fil di ferro']),
 ('img-flux3-klein',
  '⛵',
  'Filo teso',
  '3m30',
  'fili tesi fra chiodini',
  '',
  'String art panel from the 1970s: coloured cotton and metallic threads stretched straight between rows of small nails on a board covered with '
  'black or dark blue velvet, hundreds of crossing straight lines creating smooth curves, fans, stars and moiré patterns, orange, gold, white, '
  'turquoise and silver thread with slight sheen, brass nail heads clearly visible around the outline, thin shadows under the taut strings, precise '
  'geometric layering, wooden frame, retro handcrafted mathematical elegance.',
  'Curve di fili colorati tra chiodini su velluto nero; su FLUX.3 klein, solo prompt',
  ['string art', 'arte con i fili', 'quadro di fili']),
 ('img-flux3-klein',
  '⛺',
  'Patch ricamata',
  '3m30',
  'toppa a punto pieno',
  '',
  'Embroidered patch badge: compact emblem filled with dense satin-stitch and fill-stitch embroidery, thread direction changing from shape to shape '
  'and catching the light, flat limited colours such as navy, red, mustard, forest green and cream, thick raised merrowed border around a round, '
  'shield or custom-cut outline, twill fabric visible in open areas, simplified bold shapes with no gradients, small stitched lettering on a curved '
  'band, loose thread ends, photographed flat on denim, scout and souvenir charm.',
  'Toppa a punto pieno, bordo spesso, colori piatti; su FLUX.3 klein, solo prompt',
  ['embroidered patch', 'toppa', 'toppa ricamata', 'iron-on patch', 'patch']),
 ('img-flux3-klein',
  '📦',
  'Cartone riciclato',
  '3m30',
  'cartone ondulato e nastro',
  '',
  'Handmade sculpture of recycled corrugated cardboard: everything cut, folded, scored and glued from brown packaging boxes, exposed wavy '
  'corrugation along cut edges, layered flat pieces creating relief, torn patches showing inner ridges, bits of printed shipping marks, tape and '
  'staples, slightly crooked joints and pencil guide lines, natural kraft brown with occasional white or painted accents, simple studio background '
  'in plain colour, soft side light emphasising paper texture, inventive childlike resourcefulness.',
  'Tutto in cartone ondulato, tagli a vista e nastro; su FLUX.3 klein, solo prompt',
  ['cardboard art', 'cartone riciclato', 'cartone ondulato', 'scultura di cartone', 'fatto di cartone']),
 ('img-flux3-klein',
  '🔩',
  'Meccano',
  '3m30',
  'lamine forate e viti',
  '',
  'Vintage metal construction-set model: built from perforated steel strips, plates, angle girders, brass gears, pulleys, axles and wheels joined '
  'with small nuts and bolts, glossy enamel in red, dark green, blue and yellow with brass and zinc parts, rows of evenly spaced round holes '
  'everywhere, chipped paint and fingerprints, working mechanical logic, string and hooks, placed on a wooden tabletop, warm window light with '
  'shallow depth of field, engineering toy nostalgia from the 1930s to 1950s.',
  'Lamine forate, viti e pulegge rosse e verdi; su FLUX.3 klein, solo prompt',
  ['Erector set', 'costruzioni in metallo']),
 ('img-flux3-klein',
  '🎈',
  'Palloncini',
  '3m30',
  'palloncini lucidi annodati',
  '',
  # il soggetto stesso è fatto di palloncini
  'Balloon-twisting sculpture: the requested subject itself, animal, person or object, is built entirely from long glossy latex balloons '
  'twisted into segments, loops and bubbles, never a real one standing next to balloons, no fur, no skin, no real materials, tight knots between '
  'swollen rounded sections, bright solid colours in red, yellow, blue, green, pink and orange, smooth stretched rubber with strong window-like '
  'reflections and slight translucency at the thin ends, tiny wrinkled nozzles, simplified comic proportions, on a clean bright studio '
  'background with soft shadows, festive birthday silliness.',
  'Forme gonfie e lucide annodate, riflessi da palloncino; su FLUX.3 klein, solo prompt',
  ['balloon animal', 'balloon art', 'palloncini', 'sculture di palloncini', 'palloncino']),
 ('img-flux3-klein',
  '🥦',
  'Cibo scolpito',
  '3m30',
  'scene di verdura e pane',
  '',
  'Food art scene photographed in a studio: landscape and figures constructed entirely from real edible ingredients, broccoli trees, bread hills, '
  'cheese houses, rice clouds, herb grass, carrot and radish flowers, pasta fences, sliced vegetables arranged with sculptural skill, natural '
  'textures crisp and moist, warm appetising light with long soft shadows, miniature macro perspective with shallow depth of field, rich fresh '
  'greens, golden crust, tomato red and creamy white, witty illusion and abundant delight.',
  'Scene fatte di verdura, pane, riso e frutta; su FLUX.3 klein, solo prompt',
  ['food art', 'foodscape', 'paesaggio di cibo', 'scultura di verdura']),
 ('img-flux3-klein',
  '🎂',
  'Pasta di zucchero',
  '3m30',
  'torta scultura, pastello',
  '',
  'Sugar paste cake sculpture: smooth matt fondant rolled, draped and modelled into rounded forms, tiny edible flowers, ruffles and figures with '
  'finely pressed details, pastel pink, mint, vanilla, baby blue and lavender with touches of edible gold, soft powdery surface with slight sugar '
  'shine, piped royal icing dots and borders, tiered cake or cake board beneath, faint fingertip marks, bright airy pastry-shop photography with '
  'shallow depth of field, sweet delicate celebration mood.',
  'Torta scultura, zucchero lucido, colori pastello; su FLUX.3 klein, solo prompt',
  ['fondant cake', 'cake design', 'pasta di zucchero', 'torta decorata', 'sugar paste']),
 ('img-flux3-klein',
  '🌳',
  'Topiaria',
  '3m30',
  'siepi potate in figure',
  '',
  'Formal garden topiary: the subject clipped out of living boxwood and yew, dense tiny green leaves forming smooth rounded volumes with crisp '
  'trimmed edges, short fresh shoots sticking out here and there, woody stems visible at the base, standing on mown lawn or gravel among low '
  'geometric hedges and conical shrubs, many shades of natural green, soft morning sunlight with dew and long shadows, stately country-house garden '
  'photograph, whimsical horticultural patience.',
  'Figure di siepe potata, verde e ghiaia; su FLUX.3 klein, solo prompt',
  ['topiary', 'arte topiaria', 'topiaria', 'siepe potata']),
 ('img-flux3-klein',
  '🪣',
  'Castello di sabbia',
  '3m30',
  'sabbia compatta scolpita',
  '',
  'Professional sand sculpture on a beach: everything carved from compacted wet sand with spatulas and brushes, fine granular surface, crisp '
  'architectural edges, scales, folds and textures cut in relief, smooth curved planes next to crumbling damp corners, uniform warm beige with '
  'darker moist areas, loose sand and tool marks around the base, low golden sunlight raking across the details, sea and pale sky blurred in the '
  'background, monumental yet temporary summer craftsmanship.',
  'Scultura di sabbia compatta, dettagli a spatola; su FLUX.3 klein, solo prompt',
  ['castello di sabbia', 'sand castle', 'sandcastle', 'scultura di sabbia', 'sand sculpture']),
 ('img-flux3-klein',
  '🏠',
  'Casa delle bambole',
  '3m30',
  'stanzette e mobili minuscoli',
  '',
  "Antique doll's house interior photographed in close-up: cut-open miniature rooms with tiny handmade furniture, patterned wallpaper, small rugs, "
  'brass lamps, porcelain plates, framed pictures and wooden staircases, slightly wrong scale of fabrics and nails revealing the miniature, '
  'porcelain or cloth dolls, warm glow from tiny lamps and soft daylight from outside, faded rose, cream, green and walnut brown, macro lens with '
  'very shallow depth of field, dust and wear, cosy and faintly uncanny stillness.',
  'Stanzette sezionate con mobili minuscoli; su FLUX.3 klein, solo prompt',
  ['casa delle bambole', 'casa di bambola', 'dollhouse', 'doll house']),
 ('img-flux3-klein',
  '🌺',
  'Fiori pressati',
  '3m30',
  'petali secchi su carta',
  '',
  'Pressed flower picture: the subject composed entirely of real dried petals, leaves, ferns, stems and grasses laid flat and slightly overlapping '
  'on cream handmade paper, paper-thin translucent petals with visible veins, natural faded colours of violet, dusty pink, butter yellow, sage and '
  'rust brown, small tears and curled edges, delicate stems used as lines, plenty of empty paper, soft even light with faint shadows, Victorian '
  'herbarium album mood, fragile botanical poetry.',
  'Figure composte di petali secchi su carta; su FLUX.3 klein, solo prompt',
  ['pressed flowers', 'fiori secchi', 'fiori pressati', 'herbarium art', 'oshibana']),
 ('img-flux3-klein',
  '🌁',
  'Pittorialismo',
  '3m30',
  'foto morbida come un quadro',
  '',
  'Pictorialist photograph from about 1900: soft-focus lens and gum bichromate or platinum print, misty atmosphere, light dissolving the contours, '
  'broad tonal masses like a charcoal drawing or an Impressionist painting, visible brushed emulsion edges and rough watercolour-paper texture, warm '
  'sepia, olive brown or blue-grey monochrome, quiet poetic composition influenced by Japanese prints, backlit haze, hardly any sharp detail, '
  'delicate highlights, contemplative romantic stillness of an art photograph rather than a document.',
  'Foto morbida come un quadro, gomma bicromata, foschia; su FLUX.3 klein, solo prompt',
  ['Pictorialism', 'pictorialist photography', 'fotografia pittorica', 'gomma bicromata']),
 ('img-flux3-klein',
  '📐',
  'Nuova Visione',
  '3m30',
  'scorci e diagonali',
  '',
  "New Vision avant-garde photograph of the 1920s and 1930s: radical bird's-eye or worm's-eye viewpoint, tilted horizon, strong diagonals and "
  'repeating industrial geometry, extreme close-up or plunging perspective, crisp silver gelatin black and white with deep blacks and brilliant '
  'highlights, long graphic shadows doubling the forms, stairs, railings, bridges, balconies and crowds turned into abstract rhythm, unposed '
  'instant, small-camera grain, clean asymmetrical composition, exhilarating modernist faith in a new way of seeing.',
  "Scorci dall'alto e dal basso, diagonali, ombre grafiche; su FLUX.3 klein, solo prompt",
  ['New Vision photography', 'Neues Sehen', 'Moholy-Nagy', 'Rodchenko', 'fotografia Bauhaus']),
 ('img-flux3-klein',
  '👻',
  'Fotografia spiritica',
  '3m30',
  'ritratti seppia con fantasmi',
  '',
  'Spirit photograph from the 1870s to 1900s: formal seated studio portrait or parlour scene in faded sepia with translucent ghostly forms created '
  'by double exposure, pale blurred faces wrapped in white veils hovering behind or beside the subject, cloudy ectoplasm-like streaks, plain painted '
  'backdrop, stiff pose from long exposure, soft focus at the edges, albumen print on a worn cabinet card, scratches, fingerprints, chemical stains '
  'and vignette, solemn uncanny Victorian séance mood.',
  'Ritratti seppia con fantasmi sovrapposti; su FLUX.3 klein, solo prompt',
  ['spirit photography', 'foto spiritica', 'foto di fantasmi vittoriana', 'fantasma in posa']),
 ('img-flux3-klein',
  '🦖',
  'Kaiju',
  '3m30',
  'mostro su città in miniatura',
  '',
  'Japanese giant-monster film still of the 1960s: actor-in-suit creature with thick wrinkled rubber skin and blank eyes towering over detailed '
  'miniature buildings, power lines, tanks and trains, real smoke, sparks and small pyrotechnic explosions, low camera angle, studio sky backdrop '
  'painted with clouds, saturated vintage widescreen colour with slightly greenish shadows, dust and film grain, slow-motion heaviness, visible '
  'model craftsmanship, thrilling mass destruction mixed with affectionate theatrical naivety.',
  'Mostro in costume su città in miniatura, fumo e grana; su FLUX.3 klein, solo prompt',
  ['Godzilla', 'kaiju', 'tokusatsu', 'film di mostri giapponesi']),
 ('img-flux3-klein',
  '🧳',
  'Cinema simmetrico pastello',
  '3m30',
  'inquadrature centrali, pastelli',
  '',
  'Perfectly symmetrical pastel film still: frontal planimetric composition with the subject exactly in the centre, flat camera angle perpendicular '
  'to the wall, meticulous arrangement of objects in neat rows, soft pink, mint, butter yellow, powder blue and burgundy colour scheme, even '
  'diffused light with hardly any shadow, vintage hotel, train or storefront details, retro uniforms and lettering, deep focus, gentle film grain, '
  'dollhouse-like artificiality, deadpan whimsical melancholy.',
  'Inquadrature centrali, pastelli, oggetti allineati; su FLUX.3 klein, solo prompt',
  ['Wes Anderson', 'symmetrical pastel film', 'film simmetrico pastello', 'cinema pastello']),
 ('img-flux3-klein',
  '📼',
  'VHS',
  '3m30',
  'disturbi, data in video',
  '',
  'Home VHS video frame from the late 1980s: low-resolution analogue tape image with smeared colours, chroma bleeding, horizontal tracking noise at '
  'the bottom, wavy edges and soft ghosting, washed-out skin tones with reddish and cyan fringes, blown highlights from a built-in camera light, '
  'interlaced scanlines, blocky white on-screen date, time and play indicator in the corner, casual handheld amateur framing, 4:3 format, grainy dim '
  'interiors, warm awkward nostalgia of a family cassette.',
  'Righe di disturbo, colori sbavati, data in sovrimpressione; su FLUX.3 klein, solo prompt',
  ['videocassetta', 'found footage', 'camcorder anni 90', 'filmino in VHS']),
 ('img-flux3-klein',
  '🔦',
  'Pittura di luce',
  '3m30',
  'scie di luce nel buio',
  '',
  'Light painting photograph with very long exposure at night: glowing continuous ribbons of light drawn in the air with torches, coloured tubes and '
  'sparklers, the subject outlined or surrounded by fluid luminous strokes, brilliant white-hot cores with blue, orange, magenta and green halos, '
  'soft reflections on wet ground, dark surroundings with faint static details and stars, spirals, orbs and flying steel-wool sparks, no visible '
  'source, crisp tripod sharpness, smooth energetic motion, magical nocturnal silence.',
  'Scie luminose disegnate al buio con una torcia; su FLUX.3 klein, solo prompt',
  ['light painting', 'light graffiti', 'pittura con la luce']),
 ('img-flux3-klein',
  '🩻',
  'Radiografia',
  '3m30',
  'interni trasparenti su nero',
  '',
  'X-ray art photograph: the subject rendered as overlapping translucent layers, internal structures such as bones, seeds, veins, gears or wiring '
  'visible through a ghostly outer shell, dense parts glowing white, thin parts fading into smoky grey-blue on a deep black background, or inverted '
  'to black on white, extremely fine gradations, crisp delicate contours, no surface texture and no cast shadows, scientific radiograph clarity, '
  'floating centred composition, cool silent elegance and hidden fragility.',
  'Interni trasparenti bianco-azzurri su nero; su FLUX.3 klein, solo prompt',
  ['X-ray', 'raggi X', 'X-ray art']),
 ('img-flux3-klein',
  '🔥',
  'Termografia',
  '3m30',
  'dal viola al giallo',
  '',
  'Infrared thermal camera image: temperature shown as false colour, coldest areas in black, deep blue and violet, rising through magenta, red and '
  'orange to yellow and glowing white at the hottest points, soft blurred contours without surface detail or texture, flat silhouettes radiating '
  'heat against a cool background, warm handprints and reflections, low sensor resolution with slight noise, vertical colour scale bar with numbers '
  'at the side, small crosshair in the centre, surveillance-like scientific strangeness.',
  'Scala dal viola al giallo secondo il calore; su FLUX.3 klein, solo prompt',
  ['thermal camera', 'termocamera', 'infrared heat map']),
 ('img-flux3-klein',
  '🌌',
  'Astrofotografia',
  '3m30',
  'nebulose e polvere di stelle',
  '',
  'Deep-sky astrophotograph from a long stacked exposure: luminous nebula clouds in hydrogen red, oxygen teal and golden sulphur tones, dark dust '
  'lanes like smoke, thousands of sharp pinpoint stars in white, blue and amber with fine diffraction spikes on the brightest, velvety black space '
  'with a smooth gradient, immense scale and delicate filament detail, gentle noise, precise processing with natural contrast, any foreground '
  'reduced to a dark silhouette on the horizon, silent cosmic immensity.',
  'Nebulose, polvere e punte di diffrazione; su FLUX.3 klein, solo prompt',
  ['astrophotography', 'foto di nebulosa', 'deep sky']),
 ('img-flux3-klein',
  '💍',
  'Monili nordici',
  '3m30',
  'argento vichingo a giorno',
  '',
  'Viking Age silver jewellery in the Scandinavian Urnes style of the eleventh century: openwork cast and hand-finished brooch or pendant where a '
  'slender ribbon-like beast coils into elegant asymmetrical loops, thick body tapering into hair-thin interlacing tendrils, spiral hip joints, '
  'almond-shaped eye and curled lips, small round knobs at the ends of the wires, a ring with tightly wound wire coils, dull warm silver with dark '
  'patina in the recesses, scratches and wear, museum photograph on deep red woven cloth with strong side light.',
  'Argento vichingo a giorno: bestia a nastro che si intreccia in anelli sottili; su FLUX.3 klein, solo prompt',
  ['gioielli vichinghi', 'monili vichinghi', 'Viking jewellery', 'Urnes brooch', 'argento vichingo', 'monile nordico']),
 ('img-flux3-klein',
  '✴',
  'Geometria islamica',
  '3m30',
  'stelle e intrecci in piastrelle',
  '',
  'Moroccan zellige wall panel with strict Islamic geometry: one very large sixteen-pointed star rosette in the centre, surrounded by rings of '
  'smaller eight-pointed stars, hexagons and kites, all joined by continuous interlacing white straps drawn with compass and ruler. Every tile is a '
  'clean polygon with straight edges, perfectly mirrored and repeated on a regular grid, glossy emerald green, cobalt blue, honey yellow, black and '
  'white, thin pale joints, a band of carved white stucco above, soft shaded palace light, frontal symmetrical view, calm mathematical order.',
  'Stelle e poligoni intrecciati in tessere smaltate; su FLUX.3 klein, solo prompt',
  ['zellige', 'zellij', 'geometria moresca', 'mosaico marocchino', 'Islamic geometry', 'arabesco geometrico']),
 ('img-flux3-klein',
  '🐆',
  'Tingatinga',
  '3m30',
  'animali tondi a puntini',
  '',
  'Tanzanian Tingatinga folk painting on a square board: rounded playful animals with big round eyes and long curling tails, bodies covered with '
  'neat rows of dots, spots and short dabs, outlined in black and white, set against a smooth plain gradient from yellow to orange or from sky blue '
  'to white. Thick glossy enamel paint with visible brush ridges, vivid red, turquoise, yellow, green and pink, simple flowers and leaves filling '
  'the gaps, no perspective and no shadows, naive humour and tropical joy.',
  'Animali tondi a smalto da bicicletta, puntini e fondi sfumati; su FLUX.3 klein, solo prompt',
  ['Tinga Tinga', 'arte tanzaniana', 'pittura tanzaniana', "pittura dell'Africa orientale"]),
 ('img-flux3-klein',
  '💀',
  'Calaveras',
  '3m30',
  'scheletri in festa, incisi',
  '',
  'Mexican Day of the Dead relief engraving from about 1910: lively grinning skeletons dressed in hats, shawls and suits performing everyday '
  'actions, white lines cut into solid black like a type-metal block, rough energetic parallel hatching, bold contours, a simple strip of ground '
  'with strong shadows, the picture filling the whole sheet from edge to edge. Black ink on cheap thin paper of faded pink or yellow, uneven inking, '
  'small breaks in the lines and worn edges, biting cheerful satire about death.',
  'Scheletri in festa incisi per fogli volanti, bianco e nero; su FLUX.3 klein, solo prompt',
  ['Posada', 'José Guadalupe Posada', 'Día de Muertos', 'incisione messicana', 'calavera']),
 ('img-flux3-klein',
  '🧣',
  'Libri cecoslovacchi per bambini',
  '3m30',
  'collage poetico, teste tonde',
  '',
  'Modernist Czechoslovak picture-book art of the 1960s: flat childlike figures with oversized round heads, tiny dot eyes and simple triangular '
  'coats, cut from painted and printed papers and glued beside loose blots of coloured ink, wax-crayon scribbles and scratched lines. Perspective is '
  'tilted and playful, houses lean like toys, large areas stay empty, the palette is dusty blue, rust red, mustard, black and dirty white, rough '
  'paper fibres and torn edges show, the mood is poetic, dreamlike and slightly melancholy, more graphic collage than realistic watercolour.',
  'Acquerello e collage poetico, figure tonde, tinte sporche; su FLUX.3 klein, solo prompt',
  ['libri cechi per bambini', 'illustrazione cecoslovacca', 'Czech picture book', "Czechoslovak children's book"]),
 ('img-flux3-klein',
  '⚙',
  'Spaccato illustrato',
  '3m30',
  'interni svelati, da rivista',
  '',
  "Cutaway illustration from a mid-twentieth-century boys' science magazine: the whole object seen from the side in its natural surroundings, the "
  "near half of its outer skin removed along a clean curved edge, so that rooms, decks, engines and pipes appear inside like a doll's house. Precise "
  'ink linework with airbrushed gouache shading, tiny human figures at work giving scale, crisp metal highlights, muted red, blue, yellow and steel '
  'grey, the uncut part of the shell still showing its true shape, engineering clarity and boyish fascination.',
  "Navi, castelli e motori tagliati per vederne l'interno; su FLUX.3 klein, solo prompt",
  ['cutaway', 'cutaway illustration', 'spaccato tecnico', 'cross-section illustration', 'illustrazione in sezione']),
 ('img-flux3-klein',
  '🛰',
  'Colonie spaziali NASA',
  '3m30',
  'paesaggi curvi in orbita',
  '',
  'Space-agency concept painting of the 1970s: a view down the inside of a gigantic rotating cylinder, like standing in a huge tunnel whose inner '
  'wall is land. The ground rises on the left and on the right and meets overhead, so fields, rivers and small white houses hang upside down at the '
  'top of the picture, and three long window strips let in mirrored sunlight. A round end wall closes the distance, hazy blue air, soft gouache and '
  'acrylic realism, warm greens, sky blue, white and terracotta, clean optimistic mood.',
  'Interni di cilindri orbitanti con prati, case e fiumi curvi; su FLUX.3 klein, solo prompt',
  ["cilindro di O'Neill", "O'Neill cylinder", 'colonia spaziale', 'space colony art', 'Stanford torus']),
 ('img-flux3-klein',
  '🩸',
  'Fumetto argentino espressionista',
  '3m30',
  'collage, graffi e macchie',
  '',
  'Experimental Argentine horror comic panel of the 1970s made as mixed-media collage: torn newspaper, scraps of photographs and textured wallpaper '
  'glued to the page, covered with sponged grey ink, blots, splatters and monotype stains, then scratched with a razor blade into fine white lines. '
  'Figures are half drawn and half dissolved, a face made of a torn photo beside a body made of stains, many middle greys instead of pure black and '
  'white, visible glue edges and rough paper, crooked perspective, sick dreamlike tension.',
  'Neri graffiati, collage e macchie alla Breccia, orrore e politica; su FLUX.3 klein, solo prompt',
  ['Breccia', 'Alberto Breccia', 'fumetto di Breccia', 'fumetto argentino', 'historieta argentina']),
 ('img-flux3-klein',
  '🦔',
  'Animazione nella nebbia',
  '3m30',
  'nebbia, luce lattiginosa',
  '',
  'Soviet stop-motion film frame of the 1970s made with paper cut-outs: one tiny delicate creature with scratched fur or feather texture, almost '
  'lost in thick milky fog, soft round halos of pale light around it, tall grass and dark tree trunks fading away in smooth layers of mist. '
  'Monochrome grey-blue, silver and brown with a single small warm light, very soft focus, gentle film grain, dew drops and moths, wide empty space '
  'around the figure, hushed wonder and quiet fear, the tactile softness of handmade animation.',
  'Strati di vetro e foschia, figurine di carta, luce lattiginosa; su FLUX.3 klein, solo prompt',
  ['Norstein', 'Yuri Norstein', 'Jurij Norstein', 'animazione di Norstein', 'animazione a strati di vetro']),
 ('img-flux3-klein',
  '🤖',
  'Giocattolo di latta',
  '3m30',
  'latta litografata a molla',
  '',
  'Studio photograph of one vintage lithographed tin toy from the 1950s standing alone on a plain pastel background: a single simple object with a '
  'clear readable shape, made of thin pressed metal with folded tabs and visible seams, buttons, gauges and rivets printed flat on the surface, '
  'glossy enamel in red, yellow, blue and silver, a small wind-up key, rounded boxy parts, light scratches, small dents and spots of rust, soft '
  'reflections and a gentle shadow under it, cheerful space-age collector charm.',
  'Latta litografata, robot e macchinine a molla; su FLUX.3 klein, solo prompt',
  ['giocattolo di latta', 'tin toy', 'vintage tin toy', 'robot di latta', 'latta litografata', 'giocattoli di latta']),
 ('img-flux3-klein',
  '🏯',
  'Foto colorata a mano',
  '3m30',
  'seppia con tinte tenui',
  '',
  'Hand-coloured albumen photograph of the late nineteenth century from a travel album: wide view with deep perspective, sharp sepia photographic '
  'detail gently tinted with transparent watercolour, pale rose, sky blue, leaf green and soft yellow brushed on signs, roofs, plants and sky, the '
  'colour slightly uneven and crossing the contours here and there. Creamy highlights and warm brown shadows, long exposure stillness, thin glossy '
  'print mounted on card with a fine gold edge, light spots, fading and foxing, delicate nostalgia for distant places.',
  'Albumine con tinte tenui a pennello, Yokohama; su FLUX.3 klein, solo prompt',
  ['hand-colored photograph', 'hand-tinted photo', 'fotografia di Yokohama', 'foto dipinta a mano', 'foto acquerellata']),
 ('img-flux3-klein',
  '🎭',
  'Espressionismo tedesco al cinema',
  '3m30',
  'scene storte, ombre aguzze',
  '',
  'Black-and-white photograph, a still from a German silent horror film of 1920: a real actor with chalk-white face and black-ringed eyes, '
  'photographed on a theatre stage with painted plywood scenery, slanting walls, jagged windows and crooked chimneys, shadows and beams of light '
  'painted directly on the floor and walls. Real skin, real cloth and visible studio boards, hard side lighting from carbon lamps, deep blacks, '
  'round iris vignette at the corners, scratches, dust and coarse nitrate film grain, claustrophobic nightmare mood.',
  'Scenografie storte dipinte, ombre aguzze, trucco pesante; su FLUX.3 klein, solo prompt',
  ['Caligari', 'cinema espressionista', 'film espressionista tedesco', 'German expressionist film', 'cinema muto tedesco']),
 ('img-flux3-klein',
  '👓',
  'Anaglifo 3D',
  '3m30',
  'rosso e ciano sfalsati',
  '',
  'Red and cyan anaglyph 3D photograph to be viewed with paper glasses: one single scene in neutral grey tones, with a thin red fringe on the left '
  'edge of every contour and a thin cyan fringe on the right edge, the fringes narrow on distant things and wider on close ones. One subject only, '
  'never repeated, strong depth with a part reaching out of the picture, high contrast black-and-white photographic detail, slight print grain, '
  'vibrating coloured outlines, the novelty excitement of a 1950s stereoscopic magazine.',
  'Doppia immagine rossa e ciano sfalsata; su FLUX.3 klein, solo prompt',
  ['anaglifo', 'anaglyph', 'anaglyph 3D', 'foto 3D rosso ciano', 'occhialini 3D']),
 ('img-flux3-klein',
  '🔬',
  'Microscopio elettronico',
  '3m30',
  'ingrandimento estremo, rilievi',
  '',
  'Scanning electron microscope photograph of one small subject filling the frame: extreme magnification with razor-sharp surface relief, every '
  'hair, facet, scale and pore visible, bright glowing edges and velvety dark recesses, an even eerie light without direction. Neutral grey with a '
  'restrained false-colour tint of teal and rust, huge depth of field, plain black background, a small white scale bar at the bottom, the whole '
  'shape of the subject clearly recognisable, clinical precision that turns something familiar into an alien creature.',
  'Superfici aliene ingrandite, grigio o falsi colori; su FLUX.3 klein, solo prompt',
  ['microscopio elettronico', 'SEM', 'scanning electron microscope', 'micrografia elettronica', 'microscopio', 'foto al microscopio elettronico']),
 ('img-flux3-klein',
  '🪶',
  'Calligrafia araba',
  '3m30',
  'lettere che formano una figura',
  '',
  'Ottoman zoomorphic calligram on an album leaf: the body of the subject is packed with interlaced Arabic thuluth letters, tall straight verticals, '
  'wide curved bowls, loops, dots and small vowel marks, crowded close together in dense black ink so that the script itself fills the whole '
  'silhouette. The longest strokes sweep out to draw the outline, and the head, with its eye, stays simple and readable. Empty cream paper all '
  'around, fine gold dots, a narrow blue and gold ruled border, crisp reed-pen edges, the balanced rhythm of a master calligrapher.',
  'Lettere intrecciate che diventano animali, navi o medaglioni; su FLUX.3 klein, solo prompt',
  ['calligrafia islamica', 'calligrafia ottomana', 'calligramma arabo', 'Arabic calligraphy', 'Islamic calligraphy', 'zoomorphic calligraphy']),
 ('img-flux3-klein',
  '🌀',
  'Carta marmorizzata',
  '3m30',
  'colori che galleggiano in vene',
  '',
  'Marbled paper made by floating inks on water: spiralling shells, rippling bands like agate, peacock-comb feathers and stretched drops of colour '
  'fill the image from edge to edge, in indigo blue, brick red, ochre, sage green and cream. The subject is made of the same flowing marbled bands, '
  'larger and more saturated than the rest, with a clear outline that can be read at once, concentric veins running inside it. Matt handmade paper, '
  'sharp swirling threads, no shading, flowing decorative rhythm.',
  'Colori che galleggiano: venature, pettini, fiori; su FLUX.3 klein, solo prompt',
  ['ebru', 'marmorizzazione', 'carta marezzata', 'paper marbling', 'marbled paper', 'marbling'])]

# prima erano solo sinonimi di «Bauhaus e De Stijl» e «Art Nouveau»
STILI += [
 ('img-flux3-klein', '🔺', 'Bauhaus', '3m30', 'cerchi, triangoli e diagonali', '',
  'Bauhaus school graphic art from Weimar and Dessau, 1919 to 1933, colour lithograph on smooth cream paper: ruler-drawn edges and perfect arcs, the subject itself rebuilt from circles, half circles, triangles, bars and thin parallel lines, volumes hinted only by overlapping transparent planes and a fine sprayed gradient, vermilion red, cobalt blue, chrome yellow, black and warm grey, flat shadowless light, matt ink with faint paper grain, one strong diagonal axis, dynamic balance between a large shape and several small ones, wide calm empty areas.',
  'Cerchi, triangoli e barre, rosso blu giallo e nero, tanto vuoto; su FLUX.3 klein, solo prompt',
  ['Bauhaus style', 'stile Bauhaus', 'Herbert Bayer', 'Joost Schmidt', 'scuola del Bauhaus']),
 ('img-flux3-klein', '💐', 'Mucha', '3m30', 'arabeschi, aureola e oro antico', '',
  'Decorative panel in the manner of Alphonse Mucha, Paris about 1897, colour lithograph on cream paper: firm dark sepia outer contour with delicate thinner lines inside, soft idealised modelling, any hair, fabric or trailing edge drawn out into long coiling arabesques, a large ornamental disc like a halo behind the subject, fine mosaic-like borders and a slender arched frame, pale peach, old gold, sage green, dusty lilac and warm brown, gentle even light with very light shading, lithographic crayon grain, tall graceful composition with the subject large and centred.',
  'Pannello decorativo alla Alphonse Mucha: contorni morbidi, arabeschi, disco ornamentale, colori pastello e oro; su FLUX.3 klein, solo prompt',
  ['Alphonse Mucha', 'Alfons Mucha', 'alla Mucha', 'Mucha style']),
]

ESEMPI = {'Bauhaus': ('es.: una teiera accanto a una lampada', 'a teapot next to a table lamp on a table'),
 'Mucha': ('es.: donna con capelli lunghi e gigli', 'a woman with long flowing hair holding white lilies'),
 'Mattoni smaltati babilonesi': ('es.: una fila di leoni sotto un fregio di fiori', 'a row of striding lions below a band of flowers'),
 'Bronzetto nuragico': ('es.: un guerriero con elmo cornuto, scudo e spada', 'a warrior with a horned helmet, shield and sword'),
 'Oro degli Sciti': ('es.: un cervo accovacciato dalle lunghe corna', 'a crouching stag with long branching antlers'),
 'Ricalco su pietra': ('es.: un carro con due cavalli e un parasole', 'a chariot with two horses and a driver under a canopy'),
 'Ceramica Maya': ('es.: un signore riceve un messaggero a palazzo', 'a seated lord receiving a messenger in a palace'),
 'Linee di Nazca': ("es.: un colibrì tracciato nella sabbia, dall'alto", 'a hummingbird with a long beak and spread wings'),
 'Scuola di Baghdad': ('es.: mercanti con i cammelli sotto una palma', 'merchants resting with their camels beside a palm tree'),
 'Erbario medievale': ('es.: una persona raccoglie salvia in un orto', 'a person picking sage in a small garden'),
 'Danza macabra': ('es.: scheletri guidano un re e un fornaio', 'skeletons leading a king and a baker in a dance'),
 'Smalto di Limoges': ('es.: un angelo col libro fra due alberi', 'an angel holding a book between two trees'),
 'Bosch': ('es.: una fontana bizzarra in un lago di ibridi', 'a strange fountain in a lake with tiny hybrid creatures'),
 'Bruegel': ("es.: un mercato d'inverno con lo stagno gelato", 'a village market in winter with a frozen pond'),
 'Arcimboldo': ("es.: un busto composto di frutta d'autunno", 'a bust portrait made entirely of autumn fruit and vegetables'),
 'Grottesche': ('es.: una sfinge alata fra due candelabri', 'a winged sphinx between two candelabra with birds'),
 'El Greco': ('es.: un santo guarda il cielo in tempesta', 'a saint looking up at a stormy sky above a city'),
 'Rembrandt': ('es.: un vecchio legge una lettera alla finestra', 'an old man reading a letter by a window'),
 'Bodegón spagnolo': ('es.: un cavolo, due limoni e una brocca', 'a cabbage, two lemons and a clay jug on a stone ledge'),
 'Affresco a soffitto': ('es.: figure alate e cavalli fra le nuvole', 'winged figures and horses rising into bright clouds'),
 "Trompe-l'œil": ("es.: vecchie lettere e una chiave su un'asse", 'old letters, a key and a feather pinned on a wooden board'),
 'Piranesi': ('es.: una sala sotterranea con scale e corde', 'a vast underground hall with stairways, arches and ropes'),
 'Neoclassicismo': ('es.: tre guerrieri giurano davanti a un colonnato', 'three warriors swearing an oath before a colonnade'),
 'Goya nero': ('es.: pellegrini in cammino di notte', 'a crowd of pilgrims walking at night in the hills'),
 'William Blake': ('es.: un gigante barbuto si sporge dal sole', 'a bearded giant leaning out of the sun with a compass'),
 'Romanticismo francese': ('es.: cavalieri alla carica nel fumo', 'riders charging through smoke under a red banner'),
 'Orientalismo': ('es.: un cortile con tappeti e maioliche', 'a carpet seller in a shaded bazaar street'),
 'Scuola di Posillipo': ('es.: barche nel golfo col vulcano che fuma', 'fishing boats in a bay with a smoking volcano behind'),
 'Ambulanti russi': ('es.: battellieri lungo un fiume fangoso', 'barge workers pulling a boat along a muddy river'),
 'Scapigliatura': ('es.: due giovani sussurrano nella penombra', 'two young people whispering in dim evening light'),
 'Gauguin': ('es.: una donna con un cesto di manghi', 'a woman with a basket of mangoes beside a red path'),
 'Odilon Redon': ('es.: fiori di campo e un profilo che sogna', 'a vase of wild flowers with a dreaming face in profile'),
 'Beardsley': ('es.: una dama col mantello di pavone', 'a lady in a huge peacock-patterned cloak'),
 'Toulouse-Lautrec': ('es.: una ballerina vista dal pubblico', 'a dancer on stage seen over the heads of the audience'),
 'Modigliani': ('es.: una ragazza dal collo lungo in blu', 'a young woman with a long neck in a blue dress'),
 'Chagall': ('es.: una coppia vola su un villaggio', 'a couple flying over a village with a violin and a goat'),
 'Kandinsky': ('es.: montagne e cavalieri che si sciolgono in forme', 'mountains, riders and a rainbow dissolving into shapes'),
 'Paul Klee': ('es.: una cittadina di notte con la luna piena', 'a small town at night with a full moon'),
 'Miró': ('es.: una donna, un uccello e una stella', 'a woman, a bird and a star in the night'),
 'Ritagli di Matisse': ('es.: un nuotatore fra alghe e coralli', 'a swimmer among seaweed and coral'),
 'Vorticismo e dazzle': ('es.: una nave da guerra in porto', 'a warship in a harbour'),
 'Precisionismo': ("es.: silos e una torre dell'acqua", 'grain silos and a water tower under a clear sky'),
 'Regionalismo americano': ('es.: campi ondulati con piccoli covoni', 'rolling farmland with a road and tiny haystacks'),
 'Novecento italiano': ('es.: un ciclista davanti a fabbriche deserte', 'a cyclist passing empty factories at the edge of a city'),
 'Morandi': ('es.: bottiglie, una ciotola e una scatola', 'a few bottles, a bowl and a small box on a table'),
 'Escher': ('es.: lucertole fra solidi impossibili', 'lizards crawling out of a drawing and climbing on books'),
 'Collage surreale da incisioni': ("es.: un signore con la testa d'uccello in salotto", "a gentleman with a bird's head in a Victorian parlour"),
 'Botero': ('es.: una famiglia col cane a un picnic', 'a family with a dog having a picnic'),
 'Keith Haring': ('es.: omini che ballano intorno a un cuore', 'dancing people and a barking dog around a radiant heart'),
 'Modernismo brasiliano': ('es.: figure tonde fra cactus e un sole giallo', 'a figure with huge feet beside a cactus and a yellow sun'),
 'Arte generativa': ('es.: creste di monti fatte di linee', 'mountain ridges built from shifting parallel lines'),
 'Yōkai': ('es.: un ombrello fantasma e vecchi oggetti animati', 'a one-eyed umbrella ghost and a parade of old objects'),
 'Gyotaku': ('es.: una grande orata con le scaglie', 'a large sea bream with detailed scales and fins'),
 'Carta ritagliata cinese': ('es.: un gallo fra le peonie in un tondo', 'a rooster among peonies inside a round frame'),
 'Stampa Đông Hồ': ('es.: una scrofa con i maialini', 'a fat sow with piglets and yin-yang spirals on their sides'),
 'Lacca vietnamita': ('es.: carpe sotto le foglie di loto', 'carp swimming under lotus leaves by moonlight'),
 'Mongol zurag': ('es.: nomadi con cavalli e yurte nella steppa', 'nomads with horses and white yurts on the steppe'),
 'Miniatura Pahari': ('es.: due amanti sotto un albero in fiore', 'two lovers under a flowering tree in a garden at dusk'),
 'Miniatura Rajput': ('es.: un principe su un elefante', 'a prince on an elephant outside a fort'),
 'Pittura Kalighat': ('es.: un gatto con un gambero in bocca', 'a cat holding a prawn in its mouth'),
 'Arte gond': ('es.: un cervo con le corna ad albero', 'a deer whose antlers grow into a tree full of birds'),
 'Kalamkari': ('es.: un albero della vita con pavoni', 'a tree of life with peacocks and flowers'),
 'Oleografia indiana': ('es.: una dea suona la vina lungo il fiume', 'a goddess playing a string instrument beside a river'),
 'Locandina Bollywood dipinta': ('es.: due innamorati al tramonto con un treno', 'a hero and heroine under a burning sunset with a train'),
 'Kantha': ('es.: elefanti intorno a un loto', 'elephants and a central lotus surrounded by village scenes'),
 'Rangoli': ('es.: un pavone in un disegno di fiori', 'a peacock inside a symmetrical flower pattern'),
 'Mandala di sabbia': ('es.: un palazzo con quattro porte e cerchi', 'a palace with four gates in the centre of concentric circles'),
 'Ceramica di Iznik': ('es.: una nave a vela fra tulipani e onde', 'a ship with sails among tulips and waves'),
 'Tappeto persiano': ('es.: un giardino con cipressi e uccelli', 'a garden with cypress trees, birds and a pond'),
 'Al-Qatt Al-Asiri': ("es.: l'ingresso di una casa con una panca", 'a house entrance with a small window and a bench'),
 'Bronzi del Benin': ('es.: un re con due servitori', 'a king with two attendants and raised swords'),
 'Maschera africana': ('es.: un volto di antilope con lunghe corna', 'an antelope face with tall curved horns'),
 'Intaglio maori': ('es.: la prua di una canoa da guerra', 'a war canoe prow with a fierce guardian figure'),
 'Arte Haida': ("es.: un corvo sopra un'orca", 'a raven above a killer whale'),
 'Ceramica Mimbres': ('es.: un coniglio in un cerchio di zigzag', 'a rabbit curled inside a circle of zigzag lines'),
 'Tessitura navajo': ('es.: un uccello del tuono sui monti', 'a thunderbird over stepped mountains'),
 'Filo huichol': ('es.: un cervo col sole fra le corna', 'a deer with the sun between its antlers and corn plants'),
 'Carretto siciliano': ('es.: un cavaliere contro il drago', 'a knight on a white horse fighting a dragon'),
 'Presepe napoletano': ('es.: un fornaio e un pescivendolo nel vicolo', 'a baker and a fishmonger in a crowded alley'),
 'Cartapesta di carnevale': ('es.: un re gigante che ride su un carro', 'a giant grinning king riding a wobbly tower'),
 'Merletto': ('es.: un cigno sul lago fra le felci', 'a swan on a lake among ferns'),
 'Rosemaling': ('es.: un uccello fra i tralci fioriti', 'a bird sitting among scrolling flowers'),
 'Vetrata Tiffany': ('es.: uno stagno con iris e libellule', 'a pond with irises and dragonflies at sunset'),
 'Gustave Doré': ("es.: un viandante sull'orlo di un canyon", 'a lone traveller at the edge of an enormous canyon'),
 'Animali ad acquerello inglesi': ('es.: un riccio in grembiule stende il bucato', 'a hedgehog in an apron hanging out laundry'),
 "Età d'oro americana": ('es.: pirati seppelliscono un forziere', 'pirates burying a chest on a windy beach'),
 'Copertina americana anni 40': ('es.: un ragazzo mostra una rana alla maestra', 'a boy showing a frog to his surprised teacher'),
 'Caricatura satirica inglese': ('es.: due politici tagliano un budino enorme', 'two politicians carving a huge pudding'),
 'Pochoir di moda': ('es.: una donna elegante in terrazza', 'an elegant woman in a long cape on a terrace'),
 'Libri sovietici per bambini': ('es.: una locomotiva rossa porta il pane', 'a red locomotive delivering bread to the city'),
 'Libretto americano anni 50': ('es.: un rimorchiatore saluta il sole', 'a little tugboat waving at the morning sun'),
 'Animali modernisti': ('es.: un gufo e due uccellini su un ramo', 'an owl and two small birds on a birch branch'),
 'Puntinato a china': ('es.: una conchiglia di nautilo e un coleottero', 'a nautilus shell and a beetle'),
 'Ex libris': ('es.: un gufo sui libri sotto la luna', 'an owl on a stack of books under a crescent moon'),
 'Tavole di Haeckel': ('es.: meduse e anemoni intorno a un centro', 'jellyfish and sea anemones arranged around a centre'),
 'Paleoarte classica': ('es.: due dinosauri dal collo lungo', 'two long-necked dinosaurs near a prehistoric swamp'),
 'Astronavi anni 70': ('es.: un cargo spaziale sopra un pianeta', 'a huge striped cargo spaceship above a ringed planet'),
 'Spazio sovietico': ('es.: cosmonauti in marcia verso un razzo', 'cosmonauts walking on an alien plain toward a rocket'),
 'Gioco di ruolo anni 80': ('es.: avventurieri con torce contro un mostro', 'adventurers with torches facing a monster in a cavern'),
 'Cartolina di Natale antica': ('es.: un pettirosso e un cottage nella neve', 'a robin on a snowy fence beside a lit cottage'),
 'Domenica del Corriere': ('es.: un tram impazzito fra la folla', 'a tram running out of control through a frightened crowd'),
 'Copertina di fantascienza italiana': ('es.: un astronauta in una città organica', 'a lone astronaut before a strange organic city'),
 'Pop-up': ('es.: un castello col drago fra le torri', 'a castle with a dragon rising from its towers'),
 'Mappa illustrata': ("es.: un'isola con paesi, monti e mostri marini", 'an island with its towns, mountains and sea monsters'),
 'Omini stilizzati': ('es.: un omino spiega una macchina enorme', 'a stick figure explaining a huge machine to another'),
 'Fumetto nero italiano': ('es.: un ladro mascherato sui tetti', 'a masked thief running across rooftops at night'),
 'Umorismo grafico argentino': ('es.: un ometto davanti a una fila enorme', 'a small man looking up at a gigantic queue of people'),
 'Fumetto mitologico indiano': ('es.: un principe spezza un arco enorme', 'a young prince breaking an enormous bow at court'),
 'Vignette di Feng Zikai': ('es.: due bambini guardano la luna', 'two children watching the moon beneath a willow'),
 'Manhua di kung fu': ('es.: due lottatori sul tetto di un tempio', 'two martial artists clashing on a temple roof'),
 'Linea chiara valenciana': ('es.: una coppia in decappottabile sul mare', 'a couple driving a convertible along a seaside road'),
 'Stile Atom': ("es.: uno scooter davanti all'Expo", "a scooter parked in front of a world's fair pavilion"),
 'Western franco-belga': ('es.: un esploratore barbuto nel canyon', 'a bearded scout riding through a desert canyon'),
 'Graphic memoir': ('es.: una bambina e la nonna in cucina', 'a girl and her grandmother talking in a kitchen'),
 'Supereroi anni 90': ('es.: un vigilante col mantello salta da una torre', 'a caped vigilante with glowing eyes leaping from a tower'),
 'Manga anni 50': ('es.: un piccolo robot vola sulla città', 'a small robot boy flying over a city'),
 'Shōnen manga': ('es.: un ragazzo dai capelli a punta alla carica', 'a spiky-haired boy charging a glowing punch'),
 'Seinen dark fantasy': ('es.: uno spadaccino davanti alla cattedrale', 'a swordsman in dark armour before a ruined cathedral'),
 "Manga dell'orrore": ('es.: una ragazza terrorizzata e muri che si muovono', 'a girl finding an endless hole behind her mirror'),
 'Manga cyberpunk': ('es.: una megalopoli in rovina e un motociclista', 'a motorcycle rider in a ruined neon megacity'),
 'Animazione sovietica': ('es.: un orso e una lepre prendono il tè', 'a bear and a hare drinking tea in a snowy forest'),
 'Scuola di Zagabria': ('es.: un impiegato inseguito da un telefono', 'a tiny office worker chased by a giant telephone'),
 'Pupazzi cechi': ('es.: un pastore di legno suona il flauto', 'a wooden shepherd playing a flute on a small stage'),
 'Cartone TV anni 60': ('es.: un gatto ladro e un bulldog che dorme', 'a cat burglar tiptoeing past a sleeping bulldog'),
 'Fondali stilizzati anni 50': ('es.: un bosco col castello lontano', 'a forest with a distant castle on a cliff'),
 'Cartone anni 90': ('es.: due bambini e un cane nervoso in salotto', 'two kids and a nervous dog in a messy living room'),
 'Cartone moderno tondo': ('es.: un bambino e una nuvola che parla', 'a boy and a talking cloud on candy-coloured hills'),
 'Animazione 3D pittorica': ('es.: una giovane inventrice in officina', 'a young inventor in a workshop full of brass machines'),
 'Super robot anni 70': ('es.: un robot gigante esce dal mare', 'a giant robot rising from the sea beside a base'),
 'OVA anni 80': ('es.: una donna in armatura sul tetto', 'a woman in powered armour on a rain-soaked rooftop'),
 'Anime dai cieli luminosi': ("es.: un treno sull'acqua sotto un cielo enorme", 'a train crossing shallow water beneath a huge sky'),
 'Rotoscopio': ('es.: un uomo corre sul molo la sera', 'a man running along a pier in the evening'),
 'Pittura su vetro animata': ('es.: un vecchio pescatore fra le onde', 'an old fisherman in a small boat in heavy waves'),
 'Animazione di sabbia': ('es.: un albero si trasforma in uccelli', 'a tree turning into a flock of birds'),
 'Pupazzi di stoffa': ('es.: due pupazzi leggono il giornale', 'a furry green creature reading a newspaper on a couch'),
 'Manifesto cinematografico ceco': ('es.: un occhio gigante su una scala minuscola', 'a giant eye watching a tiny staircase'),
 'Manifesto cubano': ('es.: un pugno che cresce dalla canna da zucchero', 'a raised fist growing out of a sugar cane field'),
 'Manifesto costruttivista di cinema': ('es.: un cineoperatore sopra un grattacielo', 'a camera operator spiralling above a skyscraper'),
 'Secessione viennese grafica': ("es.: una figura con la corona d'alloro", 'a female figure holding a laurel wreath'),
 'Grafica anni 60 alla Push Pin': ('es.: un uomo col cappello pieno di uccelli', 'a man whose hat is full of rainbows and birds'),
 'Grafica giapponese moderna': ('es.: un corridore attraversa un sole rosso', 'a runner crossing a huge red sun'),
 'Collage pop giapponese': ("es.: una geisha sull'onda con un treno", 'a smiling geisha above a wave with a bullet train'),
 'Manifesto da circo': ('es.: una tigre salta nel cerchio di fuoco', 'a tiger jumping through a flaming hoop'),
 'Manifesto in caratteri di legno': ('es.: un guantone fra righe di lettere grandi', 'a boxing glove between lines of big letters'),
 'Locandina di film di serie B': ('es.: un mostro e un ragno attaccano la città', 'a giant spider attacking a drive-in cinema'),
 'Copertina heavy metal': ('es.: un re scheletro sul trono', 'a horned skeleton king on a throne of thunder'),
 'Copertina prog rock': ('es.: un lago alieno con cascate e due lune', 'floating islands with waterfalls under two moons'),
 'Pubblicità italiana anni 60': ('es.: un elefante con lo pneumatico sulla proboscide', 'an elephant balancing a tyre on its trunk'),
 'Tipografia grunge': ('es.: un volto dietro strati di parole', 'a distorted face behind layers of scratched words'),
 'Volantino rave': ('es.: un sole che ride fra delfini e pianeti', 'a smiling sun over a spiral of dolphins and planets'),
 'Francobollo': ('es.: un veliero passa davanti al faro', 'a sailing ship passing a lighthouse'),
 'Banconota': ('es.: il ritratto di un astronomo', 'a portrait of an astronomer with a telescope and stars'),
 'Araldica': ('es.: un leone rampante con una torre', 'a rampant lion holding a tower'),
 'Etichetta di fiammiferi': ('es.: un gatto nero sotto una stella', 'a black cat arching its back under a star'),
 'Mappa della metropolitana': ('es.: una rete di trasporti con un fiume', 'a city transport network with a river'),
 'Scatola di videogioco anni 80': ('es.: eroi e astronavi contro una fortezza aliena', 'a tiny spaceship facing an enormous alien fortress'),
 'Frutiger Aero': ('es.: acqua e sfere di vetro su colline verdi', 'water splashing around green hills and glass spheres'),
 'Clip art anni 90': ('es.: un impiegato fra telefono e orologio', 'an office worker juggling a telephone and a clock'),
 'Avventura grafica anni 90': ('es.: una taverna di pirati sul molo', 'a pirate tavern at night on a tropical dock'),
 'Grafica vettoriale arcade': ("es.: un'astronave fra gli asteroidi", 'a triangular spaceship among drifting asteroids'),
 'Pixel art in scena 3D': ('es.: la piazza di un villaggio al tramonto', 'a village square with a fountain at dusk'),
 'Arte frattale': ('es.: una costa di spirali senza fine', 'a seahorse-shaped coast of endless spirals'),
 'Primo ray tracing': ('es.: tre sfere e un cono di vetro sul mare', 'three mirror spheres and a glass cone by the sea'),
 'Cammeo': ('es.: il profilo di una donna coi fiori', 'a profile of a woman with flowers in her hair'),
 'Filigrana': ('es.: una farfalla su un fiore', 'a butterfly resting on a flower'),
 'Uovo imperiale': ("es.: una carrozza d'oro in un uovo", 'a miniature golden carriage inside an open egg'),
 'Giada scolpita': ('es.: un drago intorno a una nuvola', 'a dragon coiled around a cloud'),
 'Scrimshaw': ('es.: una baleniera insegue un capodoglio', 'a whaling ship chasing a sperm whale'),
 'Pirografia': ('es.: un lupo fra i rami di pino', 'a wolf looking out from pine branches'),
 'Scultura di filo metallico': ("es.: un funambolo con l'ombrello", 'a tightrope walker with an umbrella'),
 'Filo teso': ('es.: una barca a vela su onde geometriche', 'a sailing boat on geometric waves'),
 'Patch ricamata': ('es.: un monte con falò e luna', 'a mountain with a campfire and a rising moon'),
 'Cartone riciclato': ('es.: un castello col ponte levatoio', 'a castle with a drawbridge and flags'),
 'Meccano': ("es.: una gru solleva un'automobilina", 'a tall crane lifting a small car'),
 'Palloncini': ('es.: una giraffa con un uccellino in testa', 'a long-necked giraffe with a bird on its head'),
 'Cibo scolpito': ('es.: un villaggio con colline e un fiume', 'a village with hills, trees and a river'),
 'Pasta di zucchero': ('es.: volpi e funghi su una torta', 'a fox sleeping beside mushrooms'),
 'Topiaria': ('es.: elefanti di siepe sul prato', 'an elephant family walking across a lawn'),
 'Castello di sabbia': ('es.: un castello con ponti e torri', 'a fairy-tale castle with bridges and towers'),
 'Casa delle bambole': ('es.: una cucina minuscola con un gatto', 'a tiny kitchen with a cat by the stove'),
 'Fiori pressati': ('es.: un colibrì davanti a un fiore', 'a hummingbird feeding from a blossom'),
 'Pittorialismo': ('es.: una donna col parasole allo stagno', 'a woman with a parasol beside a misty pond'),
 'Nuova Visione': ("es.: una scala a chiocciola dall'alto", 'a spiral staircase with people seen from above'),
 'Fotografia spiritica': ('es.: un uomo seduto e una figura pallida', 'a seated man with a pale figure floating behind him'),
 'Kaiju': ('es.: un rettile gigante nel porto', 'a giant reptile wading through a harbour city'),
 'Cinema simmetrico pastello': ('es.: una piccola reception con le valigie', 'a small hotel reception with a porter and suitcases'),
 'VHS': ('es.: un compleanno in salotto', 'a birthday party in a living room'),
 'Pittura di luce': ('es.: una ballerina fra spirali luminose', 'a dancer surrounded by glowing spirals'),
 'Radiografia': ('es.: un giglio e una conchiglia', 'a lily and a seashell'),
 'Termografia': ('es.: un gatto in cucina di notte', 'a cat walking across a kitchen floor at night'),
 'Astrofotografia': ('es.: una nebulosa nel cielo del deserto', 'a glowing nebula above a desert observatory'),
 'Monili nordici': ('es.: una bestia arrotolata che si morde la coda', 'a coiled beast biting its own tail, with a hanging ring'),
 'Geometria islamica': ('es.: la parete di un cortile con una fontanella', 'a palace courtyard wall with a small fountain in front'),
 'Tingatinga': ("es.: un leopardo e due uccelli sotto un'acacia", 'a leopard and two birds under an acacia'),
 'Calaveras': ('es.: scheletri eleganti che ballano con la chitarra', 'an elegant skeleton couple dancing with a guitar player'),
 'Libri cecoslovacchi per bambini': ('es.: bambini pattinano sullo stagno del villaggio', 'children skating on a village pond with a dog'),
 'Spaccato illustrato': ('es.: un sottomarino col suo equipaggio al lavoro', 'a submarine under the sea with its crew at work inside'),
 'Colonie spaziali NASA': ('es.: case, orti e un fiume dentro un cilindro', 'houses, gardens and a river on the curved inner wall'),
 'Fumetto argentino espressionista': ('es.: un uomo in impermeabile entra in una casa', 'a man in a raincoat entering an abandoned house'),
 'Animazione nella nebbia': ('es.: un piccolo gufo in un prato di notte', 'one small owl in a misty meadow at night'),
 'Giocattolo di latta': ('es.: un robot di latta con la chiave sulla schiena', 'a toy robot standing with a key in its back and sparks in its chest'),
 'Foto colorata a mano': ('es.: una strada di botteghe verso il monte', 'an empty street of wooden shops leading to a distant snowy mountain'),
 'Espressionismo tedesco al cinema': ('es.: un sonnambulo fra tetti sghembi', 'an actor as a sleepwalker crossing a stage set of crooked rooftops'),
 'Anaglifo 3D': ('es.: uno scheletro di dinosauro al museo', 'a dinosaur skeleton in a museum hall reaching toward the viewer'),
 'Microscopio elettronico': ('es.: la testa di una mosca vista di fronte', 'the head of a fly seen from the front, with two huge compound eyes'),
 'Calligrafia araba': ('es.: un uccello in piedi fatto di lettere', 'a standing bird in profile with a beak and a long raised tail'),
 'Carta marmorizzata': ('es.: un grande tulipano su uno stelo curvo', 'a single big tulip flower on a curved stem with two long leaves')}

GRUPPI_STILI = {'Bauhaus': ['immagini-moderno', 'immagini-scritte'],
 'Mucha': ['immagini-moderno', 'immagini-scritte'],
 'Mattoni smaltati babilonesi': ['immagini-antico'],
 'Bronzetto nuragico': ['immagini-antico'],
 'Oro degli Sciti': ['immagini-antico'],
 'Ricalco su pietra': ['immagini-antico', 'immagini-mondo'],
 'Ceramica Maya': ['immagini-antico', 'immagini-mondo'],
 'Linee di Nazca': ['immagini-antico', 'immagini-mondo'],
 'Scuola di Baghdad': ['immagini-antico', 'immagini-mondo'],
 'Erbario medievale': ['immagini-antico'],
 'Danza macabra': ['immagini-antico'],
 'Smalto di Limoges': ['immagini-antico', 'immagini-insoliti'],
 'Bosch': ['immagini-rinascimento'],
 'Bruegel': ['immagini-rinascimento'],
 'Arcimboldo': ['immagini-rinascimento', 'immagini-insoliti'],
 'Grottesche': ['immagini-rinascimento'],
 'El Greco': ['immagini-rinascimento'],
 'Rembrandt': ['immagini-rinascimento'],
 'Bodegón spagnolo': ['immagini-rinascimento'],
 'Affresco a soffitto': ['immagini-rinascimento'],
 "Trompe-l'œil": ['immagini-rinascimento', 'immagini-insoliti'],
 'Piranesi': ['immagini-rinascimento'],
 'Neoclassicismo': ['immagini-rinascimento'],
 'Goya nero': ['immagini-rinascimento'],
 'William Blake': ['immagini-rinascimento'],
 'Romanticismo francese': ['immagini-rinascimento'],
 'Orientalismo': ['immagini-rinascimento'],
 'Scuola di Posillipo': ['immagini-rinascimento'],
 'Ambulanti russi': ['immagini-rinascimento'],
 'Scapigliatura': ['immagini-rinascimento'],
 'Gauguin': ['immagini-moderno'],
 'Odilon Redon': ['immagini-moderno'],
 'Beardsley': ['immagini-moderno', 'immagini-arte'],
 'Toulouse-Lautrec': ['immagini-moderno', 'immagini-scritte'],
 'Modigliani': ['immagini-moderno'],
 'Chagall': ['immagini-moderno'],
 'Kandinsky': ['immagini-moderno'],
 'Paul Klee': ['immagini-moderno'],
 'Miró': ['immagini-moderno'],
 'Ritagli di Matisse': ['immagini-moderno'],
 'Vorticismo e dazzle': ['immagini-moderno'],
 'Precisionismo': ['immagini-moderno'],
 'Regionalismo americano': ['immagini-moderno'],
 'Novecento italiano': ['immagini-moderno'],
 'Morandi': ['immagini-moderno'],
 'Escher': ['immagini-moderno', 'immagini-insoliti'],
 'Collage surreale da incisioni': ['immagini-moderno', 'immagini-insoliti'],
 'Botero': ['immagini-moderno'],
 'Keith Haring': ['immagini-moderno', 'immagini-insoliti'],
 'Modernismo brasiliano': ['immagini-moderno', 'immagini-mondo'],
 'Arte generativa': ['immagini-moderno', 'immagini-insoliti'],
 'Yōkai': ['immagini-mondo'],
 'Gyotaku': ['immagini-mondo', 'immagini-insoliti'],
 'Carta ritagliata cinese': ['immagini-mondo', 'immagini-insoliti'],
 'Stampa Đông Hồ': ['immagini-mondo'],
 'Lacca vietnamita': ['immagini-mondo'],
 'Mongol zurag': ['immagini-mondo'],
 'Miniatura Pahari': ['immagini-mondo'],
 'Miniatura Rajput': ['immagini-mondo'],
 'Pittura Kalighat': ['immagini-mondo'],
 'Arte gond': ['immagini-mondo'],
 'Kalamkari': ['immagini-mondo'],
 'Oleografia indiana': ['immagini-mondo'],
 'Locandina Bollywood dipinta': ['immagini-mondo', 'immagini-scritte'],
 'Kantha': ['immagini-mondo', 'immagini-insoliti'],
 'Rangoli': ['immagini-mondo', 'immagini-insoliti'],
 'Mandala di sabbia': ['immagini-mondo', 'immagini-insoliti'],
 'Ceramica di Iznik': ['immagini-mondo', 'immagini-insoliti'],
 'Tappeto persiano': ['immagini-mondo', 'immagini-insoliti'],
 'Al-Qatt Al-Asiri': ['immagini-mondo'],
 'Bronzi del Benin': ['immagini-mondo', 'immagini-insoliti'],
 'Maschera africana': ['immagini-mondo', 'immagini-insoliti'],
 'Intaglio maori': ['immagini-mondo', 'immagini-insoliti'],
 'Arte Haida': ['immagini-mondo'],
 'Ceramica Mimbres': ['immagini-mondo'],
 'Tessitura navajo': ['immagini-mondo', 'immagini-insoliti'],
 'Filo huichol': ['immagini-mondo', 'immagini-insoliti'],
 'Carretto siciliano': ['immagini-mondo', 'immagini-insoliti'],
 'Presepe napoletano': ['immagini-mondo', 'immagini-insoliti'],
 'Cartapesta di carnevale': ['immagini-insoliti'],
 'Merletto': ['immagini-insoliti'],
 'Rosemaling': ['immagini-mondo'],
 'Vetrata Tiffany': ['immagini-moderno', 'immagini-insoliti'],
 'Gustave Doré': ['immagini-arte', 'immagini-rinascimento'],
 'Animali ad acquerello inglesi': ['immagini-arte', 'immagini-cartoni'],
 "Età d'oro americana": ['immagini-arte'],
 'Copertina americana anni 40': ['immagini-arte'],
 'Caricatura satirica inglese': ['immagini-arte', 'immagini-fumetti'],
 'Pochoir di moda': ['immagini-arte'],
 'Libri sovietici per bambini': ['immagini-arte', 'immagini-cartoni'],
 'Libretto americano anni 50': ['immagini-arte', 'immagini-cartoni'],
 'Animali modernisti': ['immagini-arte'],
 'Puntinato a china': ['immagini-arte'],
 'Ex libris': ['immagini-arte', 'immagini-scritte'],
 'Tavole di Haeckel': ['immagini-arte'],
 'Paleoarte classica': ['immagini-arte'],
 'Astronavi anni 70': ['immagini-arte', 'immagini-insoliti'],
 'Spazio sovietico': ['immagini-arte', 'immagini-insoliti'],
 'Gioco di ruolo anni 80': ['immagini-arte', 'immagini-insoliti'],
 'Cartolina di Natale antica': ['immagini-arte', 'immagini-scritte'],
 'Domenica del Corriere': ['immagini-arte'],
 'Copertina di fantascienza italiana': ['immagini-arte', 'immagini-insoliti'],
 'Pop-up': ['immagini-insoliti'],
 'Mappa illustrata': ['immagini-arte', 'immagini-scritte'],
 'Omini stilizzati': ['immagini-fumetti'],
 'Fumetto nero italiano': ['immagini-fumetti'],
 'Umorismo grafico argentino': ['immagini-fumetti'],
 'Fumetto mitologico indiano': ['immagini-fumetti', 'immagini-mondo'],
 'Vignette di Feng Zikai': ['immagini-fumetti', 'immagini-mondo'],
 'Manhua di kung fu': ['immagini-fumetti', 'immagini-mondo'],
 'Linea chiara valenciana': ['immagini-fumetti'],
 'Stile Atom': ['immagini-fumetti'],
 'Western franco-belga': ['immagini-fumetti'],
 'Graphic memoir': ['immagini-fumetti'],
 'Supereroi anni 90': ['immagini-fumetti'],
 'Manga anni 50': ['immagini-anime', 'immagini-fumetti'],
 'Shōnen manga': ['immagini-anime', 'immagini-fumetti'],
 'Seinen dark fantasy': ['immagini-anime', 'immagini-fumetti'],
 "Manga dell'orrore": ['immagini-anime', 'immagini-fumetti'],
 'Manga cyberpunk': ['immagini-anime', 'immagini-fumetti'],
 'Animazione sovietica': ['immagini-cartoni'],
 'Scuola di Zagabria': ['immagini-cartoni'],
 'Pupazzi cechi': ['immagini-cartoni'],
 'Cartone TV anni 60': ['immagini-cartoni'],
 'Fondali stilizzati anni 50': ['immagini-cartoni', 'immagini-arte'],
 'Cartone anni 90': ['immagini-cartoni'],
 'Cartone moderno tondo': ['immagini-cartoni'],
 'Animazione 3D pittorica': ['immagini-cartoni'],
 'Super robot anni 70': ['immagini-anime'],
 'OVA anni 80': ['immagini-anime'],
 'Anime dai cieli luminosi': ['immagini-anime'],
 'Rotoscopio': ['immagini-cartoni'],
 'Pittura su vetro animata': ['immagini-cartoni', 'immagini-insoliti'],
 'Animazione di sabbia': ['immagini-cartoni', 'immagini-insoliti'],
 'Pupazzi di stoffa': ['immagini-cartoni', 'immagini-insoliti'],
 'Manifesto cinematografico ceco': ['immagini-scritte'],
 'Manifesto cubano': ['immagini-scritte'],
 'Manifesto costruttivista di cinema': ['immagini-scritte', 'immagini-moderno'],
 'Secessione viennese grafica': ['immagini-scritte', 'immagini-moderno'],
 'Grafica anni 60 alla Push Pin': ['immagini-scritte'],
 'Grafica giapponese moderna': ['immagini-scritte'],
 'Collage pop giapponese': ['immagini-scritte', 'immagini-insoliti'],
 'Manifesto da circo': ['immagini-scritte'],
 'Manifesto in caratteri di legno': ['immagini-scritte'],
 'Locandina di film di serie B': ['immagini-scritte', 'immagini-insoliti'],
 'Copertina heavy metal': ['immagini-scritte', 'immagini-insoliti'],
 'Copertina prog rock': ['immagini-scritte', 'immagini-insoliti'],
 'Pubblicità italiana anni 60': ['immagini-scritte'],
 'Tipografia grunge': ['immagini-scritte', 'immagini-insoliti'],
 'Volantino rave': ['immagini-scritte', 'immagini-insoliti'],
 'Francobollo': ['immagini-scritte', 'immagini-insoliti'],
 'Banconota': ['immagini-scritte', 'immagini-insoliti'],
 'Araldica': ['immagini-scritte', 'immagini-antico'],
 'Etichetta di fiammiferi': ['immagini-scritte'],
 'Mappa della metropolitana': ['immagini-scritte'],
 'Scatola di videogioco anni 80': ['immagini-scritte', 'immagini-pixel'],
 'Frutiger Aero': ['immagini-scritte', 'immagini-insoliti'],
 'Clip art anni 90': ['immagini-scritte', 'immagini-pixel'],
 'Avventura grafica anni 90': ['immagini-pixel'],
 'Grafica vettoriale arcade': ['immagini-pixel'],
 'Pixel art in scena 3D': ['immagini-pixel'],
 'Arte frattale': ['immagini-insoliti'],
 'Primo ray tracing': ['immagini-pixel', 'immagini-cartoni'],
 'Cammeo': ['immagini-insoliti'],
 'Filigrana': ['immagini-insoliti'],
 'Uovo imperiale': ['immagini-insoliti'],
 'Giada scolpita': ['immagini-insoliti', 'immagini-mondo'],
 'Scrimshaw': ['immagini-insoliti'],
 'Pirografia': ['immagini-insoliti', 'immagini-arte'],
 'Scultura di filo metallico': ['immagini-insoliti'],
 'Filo teso': ['immagini-insoliti'],
 'Patch ricamata': ['immagini-insoliti', 'immagini-scritte'],
 'Cartone riciclato': ['immagini-insoliti'],
 'Meccano': ['immagini-insoliti'],
 'Palloncini': ['immagini-insoliti'],
 'Cibo scolpito': ['immagini-insoliti'],
 'Pasta di zucchero': ['immagini-insoliti'],
 'Topiaria': ['immagini-insoliti'],
 'Castello di sabbia': ['immagini-insoliti'],
 'Casa delle bambole': ['immagini-insoliti'],
 'Fiori pressati': ['immagini-insoliti'],
 'Pittorialismo': ['immagini-foto'],
 'Nuova Visione': ['immagini-foto'],
 'Fotografia spiritica': ['immagini-foto', 'immagini-insoliti'],
 'Kaiju': ['immagini-foto', 'immagini-insoliti'],
 'Cinema simmetrico pastello': ['immagini-foto'],
 'VHS': ['immagini-foto'],
 'Pittura di luce': ['immagini-foto'],
 'Radiografia': ['immagini-foto', 'immagini-insoliti'],
 'Termografia': ['immagini-foto', 'immagini-insoliti'],
 'Astrofotografia': ['immagini-foto'],
 'Monili nordici': ['immagini-antico', 'immagini-insoliti'],
 'Geometria islamica': ['immagini-mondo'],
 'Tingatinga': ['immagini-mondo'],
 'Calaveras': ['immagini-mondo'],
 'Libri cecoslovacchi per bambini': ['immagini-arte'],
 'Spaccato illustrato': ['immagini-arte'],
 'Colonie spaziali NASA': ['immagini-arte'],
 'Fumetto argentino espressionista': ['immagini-fumetti'],
 'Animazione nella nebbia': ['immagini-cartoni'],
 'Giocattolo di latta': ['immagini-insoliti'],
 'Foto colorata a mano': ['immagini-foto'],
 'Espressionismo tedesco al cinema': ['immagini-foto'],
 'Anaglifo 3D': ['immagini-foto'],
 'Microscopio elettronico': ['immagini-foto'],
 'Calligrafia araba': ['immagini-mondo'],
 'Carta marmorizzata': ['immagini-mondo']}

SOGGETTI = ['Mucha', 'Alphonse Mucha', 'Alfons Mucha', 'Herbert Bayer', 'Joost Schmidt', 'Achille Beltrame',
 'Akira',
 'Amedeo Modigliani',
 'anaglifo',
 'araldica',
 'Arcane',
 'Arcimboldi',
 'Arcimboldo',
 'Armando Testa',
 'Astro Boy',
 'Aubrey Beardsley',
 'babilonese',
 'banconota',
 'banconote',
 'Beardsley',
 'Beatrix Potter',
 'Beltrame',
 'Berserk',
 'biglietto di Natale',
 'Blake',
 'blasone',
 'Blueberry',
 'Bosch',
 'Botero',
 'Breccia',
 'Bruegel',
 'Bruegel il Vecchio',
 'Brueghel',
 'burattini di stoffa',
 'calavera',
 'Caligari',
 'cameo',
 'cammei',
 'cammeo',
 'Carosello',
 'carretto siciliano',
 'carro allegorico',
 'carta moneta',
 'cartapesta',
 'cartolina di Natale',
 'cartone ondulato',
 'cartone riciclato',
 'casa delle bambole',
 'casa di bambola',
 'castello di sabbia',
 'Chagall',
 'Charles Sheeler',
 'Charley Harper',
 "cilindro di O'Neill",
 'clip art',
 'colonia spaziale',
 'danza macabra',
 'David Carson',
 'Delacroix',
 'Diabolik',
 'Domenica del Corriere',
 'Doré',
 'Día de Muertos',
 'El Greco',
 'erbario',
 'Ernst Haeckel',
 'Escher',
 'Eugène Delacroix',
 'ex libris',
 'Eyvind Earle',
 'Fabergé',
 'Feng Zikai',
 'Fernando Botero',
 'fil di ferro',
 'filigrana',
 'fiori pressati',
 'fiori secchi',
 'Francisco Goya',
 'francobolli',
 'francobollo',
 'frattale',
 'frattali',
 'Gauguin',
 'giada',
 'Gigante',
 'Gillray',
 'giocattolo di latta',
 'gioielli vichinghi',
 'Giorgio Morandi',
 'Giovanni Battista Piranesi',
 'Giuseppe Arcimboldo',
 'Godzilla',
 'Goldrake',
 'Goya',
 'Grant Wood',
 'grottesca',
 'grottesche',
 'Gustave Doré',
 'Géricault',
 'Gérôme',
 'Haeckel',
 'Haida',
 'Hanna e Barbera',
 'Haring',
 'heavy metal',
 'Henri de Toulouse-Lautrec',
 'Hieronymus Bosch',
 'Howard Pyle',
 'Ilya Repin',
 'Ingres',
 'Itinerants',
 'Jacques-Louis David',
 'James Gillray',
 'Jiří Trnka',
 'Joan Miró',
 'kaiju',
 'Kandinskij',
 'Kandinsky',
 'Karel Thole',
 'Keith Haring',
 'Klee',
 'Kriminal',
 'latta litografata',
 'Lautrec',
 'Lebedev',
 'libro animato',
 'linee di Nazca',
 'Mafalda',
 'Makoto Shinkai',
 'mandala',
 'manhua',
 'manifesto del circo',
 'maori',
 'mappa della metro',
 'mappa della metropolitana',
 'mappa turistica',
 'Marc Chagall',
 'Mario Sironi',
 'maschera africana',
 'maschera tribale',
 'Max Ernst',
 'maya',
 'Mazinga',
 'Mazinger',
 'MC Escher',
 'Meccano',
 'merletto',
 'microscopio',
 'microscopio elettronico',
 'Milton Glaser',
 'Miró',
 'Modigliani',
 'Modì',
 'Moholy-Nagy',
 'monile nordico',
 'monili vichinghi',
 'Monkey Island',
 'Morandi',
 'Muppet',
 'Muppets',
 'navajo',
 'Nazca',
 'NC Wyeth',
 'Norman Rockwell',
 'Norstein',
 'nuragico',
 'occhialini 3D',
 'Odilon Redon',
 'omino stilizzato',
 'Osamu Tezuka',
 'Otomo',
 'paleoarte',
 'palloncini',
 'palloncino',
 'pasta di zucchero',
 'patch',
 'Paul Gauguin',
 'Paul Klee',
 'Persepolis',
 'Peter Rabbit',
 'Petrov',
 'Pieter Bruegel',
 'Piranesi',
 'pirografia',
 'pizzo',
 'pop-up',
 'Posada',
 'Posillipo',
 'presepe',
 'presepe napoletano',
 'presepio',
 'pupazzi di stoffa',
 'Quino',
 'raggi X',
 'rangoli',
 'ray tracing',
 'Redon',
 'Rembrandt',
 'Rembrandt van Rijn',
 'Repin',
 'robot di latta',
 'Rockwell',
 'Rodchenko',
 'Roger Dean',
 'Satanik',
 'scatola di fiammiferi',
 'sciti',
 'Shinkai',
 'siepe potata',
 'Sironi',
 'Soyuzmultfilm',
 'stamp',
 'Stanford torus',
 'stemma',
 'stemma araldico',
 'Stenberg',
 'Tadanori Yokoo',
 'tappeto annodato',
 'tappeto orientale',
 'tappeto persiano',
 'Tarsila',
 'Tarsila do Amaral',
 'termocamera',
 'Tezuka',
 'Tiepolo',
 'Tiffany',
 'topiaria',
 'toppa',
 'toppa ricamata',
 'torta decorata',
 'Toulouse-Lautrec',
 'Tranquillo Cremona',
 'trina',
 'Trnka',
 'Umezu',
 'uovo imperiale',
 'Urania',
 'Vasilij Kandinskij',
 'Ver Sacrum',
 'vorticismo',
 'Wassily Kandinsky',
 'Wes Anderson',
 'William Blake',
 'yokai',
 'Your Name',
 'yōkai',
 'Zurbarán']

TOLTI = {'Graphic novel noir': '', 'Kawase Hasui': 'Shin-hanga'}
