/* Open WebUI: /static/loader.js (empty in the official image, loaded by every page), mounted by the compose file:
   1. in the chat "Image model" menu, an ⓘ to the right of each entry with the long description of the model or style
      (hover or tap; tapping it does not select the model);
   2. the time at the end of the name, "(3m50)", is shown without parentheses, in grey;
   3. next to "Image" in the + menu, the chosen model by name only;
   4. a grey ⧉ next to entries that belong to several groups (hover lists the groups; the ⓘ repeats it);
   5. next to "Image", with no entry chosen, "Auto" instead of "Default" (the tool picks the model); in + → Tools
      "Images (sd.cpp)", which is always on, is hidden and the counter next to "Tools" is reduced by one;
   6. Settings → Audio, "Set Voice": next to the text box with suggestions, a drop-down menu with every voice grouped
      by engine (see the comment of block 6 below);
   7. the options of a multiple choice of the Images tool (ask_user card) get the same ⓘ and example as the menu;
   8. while the "Image model" list is open, the + menu grows to the free space on the screen (at most 52rem).
   Se un aggiornamento di Open WebUI cambia il menu,
   non trova più le voci e non fa niente: i nomi restano come sono, con il tempo tra parentesi. */
(() => {
  "use strict";
  const DESC = {
    "✏️ FLUX.2 klein 4B": "Fast, and the model used for edits: attach an image and say what to change. Base of several styles (Watercolor, Anime illustration, Studio portrait, Pixel art sprite).",
    "📷 Z-Image": "Photorealistic images: people, places, products. Natural light and skin.",
    "🔓 Z-Image NSFW": "Uncensored photorealistic images (community version of Z-Image). Needs the uncensored chat model.",
    "🎨 FLUX.2 klein 9B": "High-quality images, on par with Z-Image, good with art styles. Non-commercial licence.",
    "🎨 FLUX.3 Klein": "Black Forest Labs' FLUX.3 Image Klein (Q8, 8 steps): many art styles from the prompt alone and correct lettering; photos on par with klein 9B. Non-commercial licence.",
    "🔤 Mage-Flow": "Very fast, follows the prompt closely and writes text well. Good for quick drafts.",
    "🏆 Qwen-Image 2.1": "The best open image model: top quality, sharp lettering, transparent backgrounds. The slowest of the recommended ones. Non-commercial licence.",
    "🔓 LUSTIFY": "Uncensored photorealistic images, quick (SDXL), fixed size of about 0.6 MP (880×672 at 4:3). Needs the uncensored chat model.",
    "📷 RealVisXL": "Quick photorealistic images (SDXL), fixed size of about 0.6 MP (880×672 at 4:3). Also the base of the Faces tool.",
    "🧷 MiniMax-H3-Image": "Images and edits from up to 16 reference images (people, objects, styles). Slow with several references. The licence excludes the EU.",
    "🌸 Anima Turbo 1.2": "Anime illustrations, the best of the anime models. Non-commercial licence.",
    "📰 ERNIE-Image Turbo": "Long text, posters and comics (Baidu, 8B). Apache 2.0 licence.",
    "⭐ Iris-3B Turbo": "Good all-round images, fixed size of about 1 MP (1024×1024, 1184×880 at 4:3; 3B model, 4 steps). Apache 2.0 licence.",
    "🌸 Anima 1.2b": "Anime illustrations with flatter colours; base of several styles (Black and white manga, PC-98, Epic fantasy, Oil painting). Non-commercial licence.",
    "🔤 MOSS-Image": "Excellent lettering and layouts: posters and covers, also photos, anime and 3D. Base of the MOSS styles.",
    "🌸 WAI v17": "Anime on SDXL, the most popular Illustrious fine-tune, fixed size of about 0.6 MP (880×672 at 4:3). Works best with tag prompts (the chat model writes them).",
    "🌸 One Obsession": "Anime on SDXL with a retro touch, fixed size of about 0.6 MP (880×672 at 4:3). Base of the 1990s retro anime style.",
    "🌸 Raehoshi XL": "Anime on SDXL: Raelina's fine-tune of Illustrious XL 1.1, cleaner colours and less noise, fixed size of about 0.6 MP (880×672 at 4:3). Works best with tag prompts (the chat model writes them).",
    "🗯 Nova Comic XL": "Western comic-book illustrations (SDXL), fixed size of about 0.6 MP (880×672 at 4:3).",
    "🧱 SDXL 1.0 base": "Stability AI's original SDXL 1.0 with the DMD2 speed-up (8 steps); fixed size of about 0.6 MP (880×672 at 4:3). Plain on its own, the base of most painting styles.",
    "🧱 DreamShaper XL": "Lykon's artistic all-round SDXL (Lightning, SFW version), 5 steps; fixed size of about 0.6 MP (880×672 at 4:3). Good painterly look on its own.",
    "🧱 SD 1.5": "The old Stable Diffusion 1.5 (2022) with the LCM speed-up: drawn small (592×448 at 4:3), then always a second pass 1.5× larger (about 960×704). Base of many classic styles.",
    "🧩 MiniMax-H3 2 passi": "MiniMax-H3 at 2 steps: about 3 times faster, slightly less detail. The licence excludes the EU.",
    "🏛 RealArchvis XL": "Architecture and interiors, photorealistic (SDXL), fixed size of about 0.6 MP (880×672 at 4:3). Images not for sale (licence).",
    "🔤 Ideogram 4.6": "Posters, titles and covers with accurate lettering (Ideogram 4.6 with the TurboTime LoRA, 4 steps), fixed size of about 0.6 MP (880×672 at 4:3).",
    "🪧 Ming-Image Design": "Graphic design: posters, logos, stickers, also with a transparent background.",
    "📷 BEYOND REALITY": "A Z-Image fine-tune with even more natural skin and light. The slowest photo model.",
    "🖌 Fumetto franco-belga": "Style (LoRA). Franco-Belgian comic (bande dessinée): clean outlines and flat colours, like Les Tuniques Bleues. Runs on FLUX.2 klein 9B.",
    "🖌 Fumetto a linea chiara": "Style (LoRA). Ligne claire: even black outlines and flat bright colours, in the manner of Hergé's Tintin. Runs on FLUX.2 klein 9B.",
    "🖌 Fumetto americano d'epoca": "Style. 1950s–60s American comics: halftone dots, bold ink, faded colours. Runs on FLUX.3 Klein.",
    "🖌 Fumetto ad acquerello alla Pratt": "Style (LoRA). Watercolour comic in the manner of Hugo Pratt (Corto Maltese): loose ink lines, soft washes. Runs on Z-Image.",
    "🖌 Manga in bianco e nero": "Style (LoRA). Black-and-white manga with screentones and realistic faces, in the manner of Naoki Urasawa. Runs on Anima 1.2b.",
    "🖌 Anime retrò PC-98": "Style (LoRA). 1990s Japanese PC game art (PC-98): flat colours, dithering, retro anime faces. Runs on Anima 1.2b.",
    "🖌 Anime anni '90": "Style. 1990s anime look: cel shading, film grain. Runs on One Obsession.",
    "🖌 Manhwa e webtoon": "Style (LoRA). Korean webtoon look (also fits manhua): soft shading, clean lines, cinematic light. LoRA on WAI v17. Runs on WAI v17.",
    "🖌 Pittura cinese a inchiostro": "Style. Chinese ink wash (shuimo): black ink, soft washes, empty space; mountains, pines, birds. Runs on FLUX.3 Klein.",
    "🖌 Sumi-e a inchiostro": "Style (LoRA). Japanese sumi-e: grey ink washes, misty layers, few strokes. LoRA on FLUX.2 klein 4B. Runs on FLUX.2 klein 4B.",
    "🖌 Stampa ukiyo-e": "Style (LoRA). Edo woodblock print in the manner of Hiroshige: flat colours, keyblock lines, Prussian blue. LoRA on Anima 1.2b. Runs on Anima 1.2b.",
    "🖌 Stampa ukiyo-e FLUX.3": "Style. Edo woodblock print in the manner of Hiroshige: flat colours, keyblock lines, Prussian blue. FLUX.3 version, from the prompt alone. Runs on FLUX.3 Klein.",
    "🖌 Liberty": "Style (LoRA). Art Nouveau (Liberty) poster: flowing hair, flowers, ornamental frames, also tarot cards. LoRA on FLUX.2 klein 4B. Runs on FLUX.2 klein 4B.",
    "🖌 Liberty FLUX.3": "Style. Art Nouveau (Liberty) poster: flowing hair, flowers, ornamental frames, also tarot cards. FLUX.3 version, from the prompt alone. Runs on FLUX.3 Klein.",
    "🖌 Pupazzi di plastilina": "Style (LoRA). Plasticine stop-motion look: soft clay figures with fingerprints, cosy sets. LoRA on FLUX.2 klein 4B. Runs on FLUX.2 klein 4B.",
    "🖌 Pupazzi di plastilina FLUX.3": "Style. Plasticine stop-motion look: soft clay figures with fingerprints, cosy sets. FLUX.3 version, from the prompt alone. Runs on FLUX.3 Klein.",
    "🖌 Manifesto sovietico": "Style (LoRA). Soviet poster: red, black and cream, rays, heroic figures. It can't write real words. LoRA on Nova Comic XL. Runs on Nova Comic XL.",
    "🖌 Stampa risograph": "Style (LoRA). Risograph print look: soft grain, few flat inks, slightly off-register colours. LoRA on Anima 1.2b. Runs on Anima 1.2b.",
    "🖌 Pittura murale egizia": "Style (LoRA). Ancient Egyptian wall painting: figures in profile, flat ochre and blue colours, bands of hieroglyphs. Runs on WAI v17.",
    "🖌 Affresco pompeiano": "Style (LoRA). Roman wall painting from Pompeii: red and ochre walls, soft faded figures, cracked plaster. Runs on SDXL 1.0 base.",
    "🖌 Icona bizantina": "Style. Byzantine icon: gold background, solemn frontal figures, haloes, dark outlines. Runs on FLUX.3 Klein.",
    "🖌 Manoscritto miniato": "Style (LoRA). Medieval illuminated manuscript: gold leaf, ornate borders, flat bright colours, religious scenes. Runs on FLUX.2 klein 9B.",
    "🖌 Pittura medievale": "Style (LoRA). Rustic medieval painting: flat perspective, earthy colours, naive figures. Runs on FLUX.2 klein 9B.",
    "🖌 Pittura senese su fondo oro": "Style (LoRA). 14th-century Sienese tempera on a gold ground, in the manner of Simone Martini: slender saints, punched haloes, rich blues. Runs on DreamShaper XL.",
    "🖌 Vetrata gotica": "Style (LoRA). Gothic stained-glass window: lead lines, glowing jewel colours, light coming through. Runs on FLUX.2 klein 9B.",
    "🖌 Vetrata gotica FLUX.3": "Style. Gothic stained-glass window: lead lines, glowing jewel colours, light coming through. FLUX.3 version, from the prompt alone. Runs on FLUX.3 Klein.",
    "🖌 Arazzo medievale": "Style (LoRA). Woven medieval tapestry: thread texture, millefleurs backgrounds, muted reds and greens. Runs on SDXL 1.0 base.",
    "🖌 Ricamo di Bayeux": "Style (LoRA). Embroidery in the manner of the Bayeux Tapestry: stitched outlines on linen, a long narrative frieze, few wool colours. Runs on SDXL 1.0 base.",
    "🖌 Intrecci celtici": "Style (LoRA). Celtic knotwork: interlaced ribbons and spirals as in the Book of Kells. Second pass always on. Runs on SD 1.5.",
    "🖌 Pittura fiamminga alla van Eyck": "Style (LoRA). 15th-century Flemish oil painting in the manner of Jan van Eyck: minute detail, jewel colours, soft window light. Runs on SDXL 1.0 base.",
    "🖌 Antichi maestri": "Style (LoRA). Old-master oil painting (trained on museum paintings): Renaissance to 18th-century look, varnish and craquelure. Runs on Z-Image.",
    "🖌 Pittura a olio classica": "Style (LoRA). Classical oil painting with visible strokes and rich glazes, good for portraits and still lifes. Runs on SDXL 1.0 base.",
    "🖌 Acquaforte": "Style (LoRA). Monochrome etching: fine hatching and cross-hatching, black ink on paper. Runs on FLUX.2 klein 9B.",
    "🖌 Pittura barocca": "Style (LoRA). Baroque painting: dramatic candlelight, rich drapery, theatrical poses. Runs on FLUX.2 klein 9B.",
    "🖌 Chiaroscuro alla Caravaggio": "Style (LoRA). Strong chiaroscuro in the manner of Caravaggio: figures emerging from darkness, one hard light. Runs on FLUX.2 klein 9B.",
    "🖌 Tenebrismo": "Style (LoRA). Tenebrism: almost black backgrounds and a single dramatic light, darker than Chiaroscuro fantasy. Runs on Z-Image.",
    "🖌 Interni alla Vermeer": "Style (LoRA). Dutch Golden Age interior in the manner of Vermeer: soft window light, pearly tones, quiet scenes. Runs on RealVisXL.",
    "🖌 Rococò da opera": "Style (LoRA). Pastel Rococo fantasy, like a still from a costume opera film: powdered wigs, pinks and pale blues, gilding. Runs on FLUX.2 klein 9B.",
    "🖌 Pittura accademica alla Bouguereau": "Style (LoRA). 19th-century academic painting in the manner of Bouguereau: smooth skin, idealised figures, pastoral scenes. Runs on SD 1.5.",
    "🖌 Apocalisse alla John Martin": "Style (LoRA). Romantic apocalyptic sublime in the manner of John Martin: vast ruins, lightning, tiny figures. Runs on RealVisXL.",
    "🖌 Marina alla Aivazovsky": "Style (LoRA). Romantic seascape in the manner of Aivazovsky: glowing waves, moonlight, ships in storms. Runs on FLUX.2 klein 9B.",
    "🖌 Realismo alla Courbet": "Style (LoRA). 19th-century French realism in the manner of Courbet: earthy palette, heavy paint, everyday people. Runs on WAI v17.",
    "🖌 Bosco alla Shishkin": "Style (LoRA). Russian realist landscape in the manner of Ivan Shishkin: pine forests, sunlit clearings, fine detail. Runs on SD 1.5.",
    "🖌 Preraffaelliti": "Style (LoRA). Pre-Raphaelite painting: meticulous detail, vivid colours, medieval and literary heroines. Runs on Z-Image.",
    "🖌 Dame alla Waterhouse": "Style (LoRA). Late Victorian painting in the manner of J. W. Waterhouse: romantic heroines, water, flowers. Runs on SDXL 1.0 base.",
    "🖌 Impressionismo": "Style (LoRA). Impressionism: broken brush strokes, light and colour over detail, plein-air scenes. Runs on FLUX.2 klein 9B.",
    "🖌 Olio impressionista": "Style (LoRA). Impressionist oil painting with thicker paint and stronger colours than Impressionism. Runs on FLUX.2 klein 9B.",
    "🖌 Pennellata impressionista": "Style (LoRA). Thick visible brush strokes in an impressionist manner. Second pass always on. Runs on SD 1.5.",
    "🖌 Alla Van Gogh": "Style. Post-impressionism in the manner of Van Gogh: swirling thick strokes, bright yellows and blues. Runs on FLUX.3 Klein.",
    "🖌 Oro di Klimt": "Style. Golden style in the manner of Klimt: gold leaf, swirls and mosaic patterns. Runs on FLUX.3 Klein.",
    "🖌 Illustrazione alla Anton Pieck": "Style (LoRA). Nostalgic illustration in the manner of Anton Pieck: old Dutch streets, crowds, warm sepia tones. Runs on SD 1.5.",
    "🖌 Alla Egon Schiele": "Style (LoRA). Expressionist drawing-painting in the manner of Egon Schiele: angular figures, nervous lines. Ask for clothes: it tends to nudes. Runs on Z-Image.",
    "🖌 Alla Munch": "Style (LoRA). Expressionism in the manner of Edvard Munch: wavy lines, anxious faces, blood-red skies. Runs on SDXL 1.0 base.",
    "🖌 Espressionismo tedesco": "Style (LoRA). German Expressionism: harsh colours, distorted angular shapes, raw brushwork. Runs on SDXL 1.0 base.",
    "🖌 Fauvismo": "Style (LoRA). Fauvism in the manner of André Derain: pure unnatural colours, flat patches, bold outlines. Runs on SDXL 1.0 base.",
    "🖌 Cubismo": "Style (LoRA). Cubist painting: faceted geometric planes, several viewpoints at once. Runs on Z-Image.",
    "🖌 Alla Picasso": "Style (LoRA). In the manner of Picasso: fragmented faces, bold outlines, flat colour areas. Runs on SDXL 1.0 base.",
    "🖌 Surrealismo alla Magritte": "Style (LoRA). Surrealism in the manner of Magritte: calm realistic painting of impossible scenes, clear skies. Runs on SDXL 1.0 base.",
    "🖌 Surrealismo simbolico": "Style (LoRA). Dreamlike symbolic surrealism: metamorphoses, melting forms, strange symbolic objects. Runs on Z-Image.",
    "🖌 Distopia alla Beksinski": "Style (LoRA). Dystopian surrealism in the manner of Beksiński: ruined towers, dusty ochre haze, desolation. Runs on SD 1.5.",
    "🖌 Biomeccanico alla Giger": "Style (LoRA). Biomechanical art in the manner of H. R. Giger: grey organic machines, ribs, pipes, airbrush. Runs on SDXL 1.0 base.",
    "🖌 Retrofuturo Art Déco": "Style (LoRA). Sepia Art Deco science fiction: streamlined towers, airships, gilded geometric ornament. Runs on FLUX.2 klein 9B.",
    "🖌 Manifesto Art Déco": "Style (LoRA). Art Deco poster: geometric shapes, sleek figures, gold and black, 1920s–30s graphic style. Runs on Z-Image.",
    "🖌 Alla Tamara de Lempicka": "Style (LoRA). Art Deco portraits in the manner of Tamara de Lempicka: glossy sculpted figures, metallic folds. Runs on SDXL 1.0 base.",
    "🖌 Suprematismo": "Style (LoRA). Suprematism in the manner of Malevich: floating geometric shapes on white, few pure colours. Runs on SDXL 1.0 base.",
    "🖌 Bauhaus e De Stijl": "Style (LoRA). Bauhaus and De Stijl: primary colours, black grids, geometric blocks. Runs on Z-Image.",
    "🖌 Dripping alla Pollock": "Style (LoRA). Abstract expressionist drip painting in the manner of Jackson Pollock: splashes and skeins of paint. Runs on SDXL 1.0 base.",
    "🖌 Arte pop": "Style (LoRA). Pop Art: Ben-Day dots, bold outlines, flat bright colours, in the manner of Lichtenstein and Warhol. Runs on FLUX.2 klein 9B.",
    "🖌 Arte pop FLUX.3": "Style. Pop Art: Ben-Day dots, bold outlines, flat bright colours, in the manner of Lichtenstein and Warhol. FLUX.3 version, from the prompt alone. Runs on FLUX.3 Klein.",
    "🖌 Arte ottica": "Style (LoRA). Op Art: black-and-white or colour patterns that seem to move, in the manner of Vasarely and Bridget Riley. Runs on SDXL 1.0 base.",
    "🖌 Inchiostro cinese MoXin": "Style (LoRA). Delicate Chinese ink wash (MoXin): light grey washes, flowers, birds and mist. Second pass always on. Runs on SD 1.5.",
    "🖌 Paesaggio cinese shanshui": "Style (LoRA). Chinese shanshui landscape: ink mountains, pines and waterfalls on paper, red seals. Runs on SDXL 1.0 base.",
    "🖌 Acquerello cinese": "Style (LoRA). Chinese watercolour: soft colour washes and ink outlines, light and airy. Second pass always on. Runs on SD 1.5.",
    "🖌 Pittura gongbi": "Style (LoRA). Chinese gongbi painting: fine precise outlines filled with delicate layered colour. Runs on SDXL 1.0 base.",
    "🖌 Illustrazione guofeng": "Style (LoRA). Modern Chinese guofeng illustration: traditional costumes and architecture, clean lines, pale colours. Runs on SDXL 1.0 base.",
    "🖌 Pittura murale di Dunhuang": "Style (LoRA). Buddhist cave murals of Dunhuang: flying apsaras, mineral greens and reds, worn plaster. Runs on Z-Image.",
    "🖌 Fumetto tascabile cinese": "Style (LoRA). Chinese pocket comic book (xiaorenshu): black-and-white line drawing, 1950s–80s. Second pass always on. Runs on SD 1.5.",
    "🖌 Fumetto cinese a inchiostro": "Style (LoRA). Chinese ink comic strip (lianhuanhua): ink-wash panels with brush lettering. Runs on SDXL 1.0 base.",
    "🖌 Eroi del Margine dell'acqua": "Style (LoRA). Chinese figure painting in the manner of Dai Dunbang's Water Margin: outlaws and generals, brush calligraphy. Second pass always on. Runs on SD 1.5.",
    "🖌 Dei delle porte cinesi": "Style (LoRA). Chinese New Year door-god print (nianhua): fierce armoured generals, bright red, yellow and blue. Second pass always on. Runs on SD 1.5.",
    "🖌 Stampa alla Kawase Hasui": "Style (LoRA). Japanese shin-hanga woodblock print in the manner of Kawase Hasui: snow, rain, temples, evening light. Runs on SDXL 1.0 base.",
    "🖌 Stampa shin-hanga": "Style (LoRA). Japanese shin-hanga woodblock print (20th century): soft gradients, quiet landscapes. Second pass always on. Runs on SD 1.5.",
    "🖌 Miniatura moghul": "Style (LoRA). Mughal miniature painting from India: fine detail, flat perspective, gold borders, courtly scenes. Runs on WAI v17.",
    "🖌 Pittura pattachitra": "Style (LoRA). Pattachitra folk painting from Odisha: bold outlines, red and ochre, ornate borders, Hindu myths. Runs on WAI v17.",
    "🖌 Pittura madhubani": "Style (LoRA). Madhubani (Mithila) folk painting from India: double outlines, bright flat colours, patterns filling every space. Second pass always on. Runs on SD 1.5.",
    "🖌 Codice azteco": "Style (LoRA). Aztec codex style: flat bright colours, thick outlines, stylised warriors and glyphs. Second pass always on. Runs on SD 1.5.",
    "🖌 Muralismo messicano": "Style (LoRA). Mexican muralism in the manner of Diego Rivera: rounded workers and farmers, earthy colours, crowded murals. Runs on SDXL 1.0 base.",
    "🖌 Pittura aborigena a punti": "Style (LoRA). Australian Aboriginal dot painting: dots and concentric circles, ochre, black and white. Runs on SDXL 1.0 base.",
    "🖌 Fumetto alla Métal Hurlant": "Style (LoRA). 1970s French sci-fi comics (Métal Hurlant: Moebius, Bilal, Druillet): surreal deserts, strange creatures. Second pass always on. Runs on SD 1.5.",
    "🖌 Fumetto alla Moebius": "Style (LoRA). Comic in the manner of Moebius (Jean Giraud): clean fine lines, flat pastel colours, vast alien landscapes. Runs on SDXL 1.0 base.",
    "🖌 Fantascienza alla Moebius": "Style (LoRA). Sci-fi illustration inspired by Moebius, fuller colour and light than Moebius comic. Runs on FLUX.2 klein 9B.",
    "🖌 Fantasy alla Frazetta": "Style (LoRA). Pulp fantasy oil painting in the manner of Frank Frazetta: muscular heroes, monsters, dramatic dark tones. Second pass always on. Runs on SD 1.5.",
    "🖌 Alla Studio Ghibli": "Style (LoRA). Studio Ghibli anime look: soft painted backgrounds, summer skies, gentle characters. Runs on FLUX.2 klein 9B.",
    "🖌 Carta dei tarocchi": "Style (LoRA). Tarot card illustration: ornate border, symbolic figure, engraved lines and muted gold. Runs on WAI v17.",
    "🖌 Illustrazione anime": "Style (LoRA). Clean modern anime look. Runs on FLUX.2 klein 4B.",
    "🖌 Pittura fantasy epica": "Style (LoRA). Epic painted fantasy in the manner of Greg Rutkowski: dramatic light, visible brush strokes. Runs on Anima 1.2b.",
    "🖌 Illustrazione fantasy": "Style (LoRA). Painterly fantasy illustration, like concept art. Runs on FLUX.2 klein 9B.",
    "🖌 Pittura a olio": "Style (LoRA). Visible brush strokes and impasto, like an oil painting. Runs on Anima 1.2b.",
    "🖌 Acquerello": "Style (LoRA). Soft watercolour: washes, paper texture, light edges. Runs on FLUX.2 klein 4B.",
    "🖌 Acquerello FLUX.3": "Style. Soft watercolour: washes, paper texture, light edges. FLUX.3 version, from the prompt alone. Runs on FLUX.3 Klein.",
    "🖌 Guazzo": "Style (LoRA). Gouache painting: matte, opaque colours, illustrated look. Runs on MOSS-Image.",
    "🖌 Ritratto in studio": "Style (LoRA). Professional studio portrait: realistic skin, soft lighting, correct anatomy. Runs on FLUX.2 klein 4B.",
    "🖌 Foto di tutti i giorni": "Style (LoRA). Ordinary, believable photos, as if taken with a phone: natural light, no gloss. Runs on Z-Image.",
    "🖌 Foto su pellicola 35 mm": "Style (LoRA). Analogue 35mm film look: grain, soft contrast, warm colours. Runs on Z-Image.",
    "🖌 Fotogramma da film": "Style (LoRA). A frame from a film: wide composition, cinematic light and colour grading. Runs on Z-Image.",
    "🖌 Film in Technicolor": "Style (LoRA). 1950s Technicolor film: saturated reds and blues, glamorous light. Runs on Z-Image.",
    "🖌 Pixel art da videogioco": "Style (LoRA). Pixel-art sprites and scenes, like a retro video game. Runs on FLUX.2 klein 4B.",
    "🖌 Pixel art da videogioco FLUX.3": "Style. Pixel-art sprites and scenes, like a retro video game. FLUX.3 version, from the prompt alone. Runs on FLUX.3 Klein.",
    "🖌 Icona pixel art": "Style (LoRA). 16×16 pixel-art game icons and items. Runs on MOSS-Image.",
    "🖌 Carboncino": "Style (LoRA). Charcoal drawing on rough paper: soft smudged shading, strong darks, visible strokes. Runs on FLUX.3 Klein.",
    "🖌 Ghibli cupo": "Style (LoRA). A dark fairytale in the manner of Studio Ghibli: night forests, spirits, lanterns, painted backgrounds. Runs on FLUX.3 Klein.",
    "🖌 Film fantasy anni '80": "Style (LoRA). A still from a 1980s fantasy film: practical creatures, fur and armour, misty sets, film grain. Runs on FLUX.3 Klein.",
    "🖌 Pellicola retrò": "Style (LoRA). A 1970s snapshot on colour film: warm faded colours, soft contrast, grain. Runs on FLUX.3 Klein.",
    "🖌 Schizzo a china": "Style (LoRA). Pen-and-ink sketch: fine lines and hatching, little colour, an artist's sketchbook look. Runs on FLUX.3 Klein.",
    "🖌 Opulenza oscura": "Style (LoRA). Sumptuous dark fantasy: velvet, gold, candles, gothic thrones, deep shadows. Runs on FLUX.3 Klein.",
    "🖌 Libro illustrato": "Style (LoRA). Children's picture-book illustration: ink outlines, warm flat colours, cosy scenes and animals. Runs on FLUX.3 Klein.",
    "🖌 Pastello": "Style (LoRA). Very light pastel illustration, anime-like: washed-out colours, soft light, airy backgrounds. Runs on FLUX.3 Klein."
  };
  const DOPPI = {"🎨 FLUX.2 klein 9B": ["⭐ Consigliati", "🧱 Modelli di base"], "🎨 FLUX.3 Klein": ["⭐ Consigliati", "🧱 Modelli di base"], "🏆 Qwen-Image 2.1": ["⭐ Consigliati", "🧱 Modelli di base", "🔤 Scritte, poster, loghi"], "⭐ Iris-3B Turbo": ["⭐ Consigliati", "🧱 Modelli di base", "📷 Foto"], "🔤 Mage-Flow": ["⭐ Consigliati", "🧱 Modelli di base", "🔤 Scritte, poster, loghi"], "📷 Z-Image": ["⭐ Consigliati", "🧱 Modelli di base", "📷 Foto"], "✏️ FLUX.2 klein 4B": ["🧱 Modelli di base", "✏️ Modifiche e riferimenti"], "🔤 MOSS-Image": ["🧱 Modelli di base", "🔤 Scritte, poster, loghi"], "📰 ERNIE-Image Turbo": ["🧱 Modelli di base", "🗯 Fumetti", "🔤 Scritte, poster, loghi"], "🖌 Fumetto ad acquerello alla Pratt": ["🎨 Arte e pittura", "🗯 Fumetti"], "🖌 Liberty": ["🌻 Arte moderna", "🧪 Stili insoliti"], "🖌 Liberty FLUX.3": ["🌻 Arte moderna", "🧪 Stili insoliti"], "🖌 Manifesto sovietico": ["🌻 Arte moderna", "🧪 Stili insoliti"], "🖌 Stampa ukiyo-e": ["🌏 Asia e arte del mondo", "🧪 Stili insoliti"], "🖌 Stampa ukiyo-e FLUX.3": ["🌏 Asia e arte del mondo", "🧪 Stili insoliti"], "🖌 Fumetto tascabile cinese": ["🌏 Asia e arte del mondo", "🗯 Fumetti"], "🖌 Fumetto cinese a inchiostro": ["🌏 Asia e arte del mondo", "🗯 Fumetti"], "🖌 Manga in bianco e nero": ["🌸 Anime e manga", "🗯 Fumetti"], "🖌 Manhwa e webtoon": ["🌸 Anime e manga", "🗯 Fumetti"]};
  const ESEMPI = {
    "✏️ FLUX.2 klein 4B": "/static/esempi/img-flux2-klein-4b.webp",
    "📷 Z-Image": "/static/esempi/img-z-image-turbo.webp",
    "🔓 Z-Image NSFW": "/static/esempi/img-z-image-turbo-nsfw.webp",
    "🎨 FLUX.2 klein 9B": "/static/esempi/img-flux2-klein-9b.webp",
    "🎨 FLUX.3 Klein": "/static/esempi/img-flux3-klein.webp",
    "🔤 Mage-Flow": "/static/esempi/img-mage-flow-turbo.webp",
    "🏆 Qwen-Image 2.1": "/static/esempi/img-qwen-image-2.1-turbo.webp",
    "🔓 LUSTIFY": "/static/esempi/img-lustify-endgame.webp",
    "📷 RealVisXL": "/static/esempi/img-realvisxl-v5-lightning.webp",
    "🧷 MiniMax-H3-Image": "/static/esempi/img-minimax-h3-image.webp",
    "🌸 Anima Turbo 1.2": "/static/esempi/img-anima-turbo.webp",
    "📰 ERNIE-Image Turbo": "/static/esempi/img-ernie-image-turbo.webp",
    "⭐ Iris-3B Turbo": "/static/esempi/img-iris-3b-turbo.webp",
    "🌸 Anima 1.2b": "/static/esempi/img-anima-turbo-12b.webp",
    "🔤 MOSS-Image": "/static/esempi/img-moss-image.webp",
    "🌸 WAI v17": "/static/esempi/img-wai-illustrious.webp",
    "🌸 One Obsession": "/static/esempi/img-one-obsession.webp",
    "🌸 Raehoshi XL": "/static/esempi/img-raehoshi.webp",
    "🗯 Nova Comic XL": "/static/esempi/img-nova-comic.webp",
    "🧱 SDXL 1.0 base": "/static/esempi/img-sdxl-base.webp",
    "🧱 DreamShaper XL": "/static/esempi/img-dreamshaper-xl.webp",
    "🧱 SD 1.5": "/static/esempi/img-sd15.webp",
    "🧩 MiniMax-H3 2 passi": "/static/esempi/img-minimax-h3-2passi.webp",
    "🏛 RealArchvis XL": "/static/esempi/img-realarchvis.webp",
    "🔤 Ideogram 4.6": "/static/esempi/img-ideogram-4.6.webp",
    "🪧 Ming-Image Design": "/static/esempi/img-ming-image.webp",
    "📷 BEYOND REALITY": "/static/esempi/img-beyond-reality.webp",
    "🖌 Fumetto franco-belga": "/static/esempi/Franco-Belgian_comic.webp",
    "🖌 Fumetto a linea chiara": "/static/esempi/Ligne_claire_comic.webp",
    "🖌 Fumetto americano d'epoca": "/static/esempi/Vintage_American_comic.webp",
    "🖌 Fumetto ad acquerello alla Pratt": "/static/esempi/Pratt-style_watercolor_comic.webp",
    "🖌 Manga in bianco e nero": "/static/esempi/Black_and_white_manga.webp",
    "🖌 Anime retrò PC-98": "/static/esempi/Retro_PC-98_anime.webp",
    "🖌 Anime anni '90": "/static/esempi/1990s_retro_anime.webp",
    "🖌 Manhwa e webtoon": "/static/esempi/Manhwa_webtoon.webp",
    "🖌 Pittura cinese a inchiostro": "/static/esempi/Chinese_ink_painting.webp",
    "🖌 Sumi-e a inchiostro": "/static/esempi/Sumi-e_ink_wash.webp",
    "🖌 Stampa ukiyo-e": "/static/esempi/Ukiyo-e_woodblock_print.webp",
    "🖌 Stampa ukiyo-e FLUX.3": "/static/esempi/Ukiyo-e_woodblock_print_FLUX.3.webp",
    "🖌 Liberty": "/static/esempi/Art_Nouveau.webp",
    "🖌 Liberty FLUX.3": "/static/esempi/Art_Nouveau_FLUX.3.webp",
    "🖌 Pupazzi di plastilina": "/static/esempi/Claymation.webp",
    "🖌 Pupazzi di plastilina FLUX.3": "/static/esempi/Claymation_FLUX.3.webp",
    "🖌 Manifesto sovietico": "/static/esempi/Soviet_propaganda_poster.webp",
    "🖌 Stampa risograph": "/static/esempi/Risograph_print.webp",
    "🖌 Pittura murale egizia": "/static/esempi/Ancient_Egyptian_mural.webp",
    "🖌 Affresco pompeiano": "/static/esempi/Pompeian_fresco.webp",
    "🖌 Icona bizantina": "/static/esempi/Byzantine_icon.webp",
    "🖌 Manoscritto miniato": "/static/esempi/Illuminated_manuscript.webp",
    "🖌 Pittura medievale": "/static/esempi/Medieval_painting.webp",
    "🖌 Pittura senese su fondo oro": "/static/esempi/Sienese_gold-ground_painting.webp",
    "🖌 Vetrata gotica": "/static/esempi/Stained_glass.webp",
    "🖌 Vetrata gotica FLUX.3": "/static/esempi/Stained_glass_FLUX.3.webp",
    "🖌 Arazzo medievale": "/static/esempi/Medieval_tapestry.webp",
    "🖌 Ricamo di Bayeux": "/static/esempi/Bayeux_tapestry_embroidery.webp",
    "🖌 Intrecci celtici": "/static/esempi/Celtic_knotwork.webp",
    "🖌 Pittura fiamminga alla van Eyck": "/static/esempi/Van_Eyck_Flemish_painting.webp",
    "🖌 Antichi maestri": "/static/esempi/Old_masters_painting.webp",
    "🖌 Pittura a olio classica": "/static/esempi/Classical_oil_painting.webp",
    "🖌 Acquaforte": "/static/esempi/Etching.webp",
    "🖌 Pittura barocca": "/static/esempi/Baroque_painting.webp",
    "🖌 Chiaroscuro alla Caravaggio": "/static/esempi/Chiaroscuro_fantasy.webp",
    "🖌 Tenebrismo": "/static/esempi/Tenebrism.webp",
    "🖌 Interni alla Vermeer": "/static/esempi/Vermeer.webp",
    "🖌 Rococò da opera": "/static/esempi/Rococo_opera.webp",
    "🖌 Pittura accademica alla Bouguereau": "/static/esempi/Bouguereau_academic_painting.webp",
    "🖌 Apocalisse alla John Martin": "/static/esempi/John_Martin_apocalyptic.webp",
    "🖌 Marina alla Aivazovsky": "/static/esempi/Aivazovsky_seascape.webp",
    "🖌 Realismo alla Courbet": "/static/esempi/Courbet_realism.webp",
    "🖌 Bosco alla Shishkin": "/static/esempi/Shishkin_forest_landscape.webp",
    "🖌 Preraffaelliti": "/static/esempi/Pre-Raphaelite.webp",
    "🖌 Dame alla Waterhouse": "/static/esempi/Waterhouse.webp",
    "🖌 Impressionismo": "/static/esempi/Impressionism.webp",
    "🖌 Olio impressionista": "/static/esempi/Impressionist_oil_painting.webp",
    "🖌 Pennellata impressionista": "/static/esempi/Impressionist_brushwork.webp",
    "🖌 Alla Van Gogh": "/static/esempi/Van_Gogh.webp",
    "🖌 Oro di Klimt": "/static/esempi/Klimt_gold.webp",
    "🖌 Illustrazione alla Anton Pieck": "/static/esempi/Anton_Pieck_illustration.webp",
    "🖌 Alla Egon Schiele": "/static/esempi/Egon_Schiele.webp",
    "🖌 Alla Munch": "/static/esempi/Munch.webp",
    "🖌 Espressionismo tedesco": "/static/esempi/German_Expressionism.webp",
    "🖌 Fauvismo": "/static/esempi/Fauvism.webp",
    "🖌 Cubismo": "/static/esempi/Cubism.webp",
    "🖌 Alla Picasso": "/static/esempi/Picasso.webp",
    "🖌 Surrealismo alla Magritte": "/static/esempi/Magritte_surrealism.webp",
    "🖌 Surrealismo simbolico": "/static/esempi/Symbolic_surrealism.webp",
    "🖌 Distopia alla Beksinski": "/static/esempi/Beksinski_dystopian.webp",
    "🖌 Biomeccanico alla Giger": "/static/esempi/Giger_biomechanical.webp",
    "🖌 Retrofuturo Art Déco": "/static/esempi/Art_Deco_retro-future.webp",
    "🖌 Manifesto Art Déco": "/static/esempi/Art_Deco_poster.webp",
    "🖌 Alla Tamara de Lempicka": "/static/esempi/Tamara_de_Lempicka.webp",
    "🖌 Suprematismo": "/static/esempi/Suprematism.webp",
    "🖌 Bauhaus e De Stijl": "/static/esempi/Bauhaus_and_De_Stijl.webp",
    "🖌 Dripping alla Pollock": "/static/esempi/Drip_painting.webp",
    "🖌 Arte pop": "/static/esempi/Pop_Art.webp",
    "🖌 Arte pop FLUX.3": "/static/esempi/Pop_Art_FLUX.3.webp",
    "🖌 Arte ottica": "/static/esempi/Op_Art.webp",
    "🖌 Inchiostro cinese MoXin": "/static/esempi/MoXin_ink_painting.webp",
    "🖌 Paesaggio cinese shanshui": "/static/esempi/Chinese_landscape_painting.webp",
    "🖌 Acquerello cinese": "/static/esempi/Chinese_watercolor.webp",
    "🖌 Pittura gongbi": "/static/esempi/Gongbi_painting.webp",
    "🖌 Illustrazione guofeng": "/static/esempi/Guofeng_illustration.webp",
    "🖌 Pittura murale di Dunhuang": "/static/esempi/Dunhuang_mural.webp",
    "🖌 Fumetto tascabile cinese": "/static/esempi/Xiaorenshu_line_comic.webp",
    "🖌 Fumetto cinese a inchiostro": "/static/esempi/Chinese_ink_comic.webp",
    "🖌 Eroi del Margine dell'acqua": "/static/esempi/Water_Margin_figure_painting.webp",
    "🖌 Dei delle porte cinesi": "/static/esempi/Chinese_door_gods.webp",
    "🖌 Stampa alla Kawase Hasui": "/static/esempi/Kawase_Hasui_print.webp",
    "🖌 Stampa shin-hanga": "/static/esempi/Shin-hanga_print.webp",
    "🖌 Miniatura moghul": "/static/esempi/Mughal_miniature.webp",
    "🖌 Pittura pattachitra": "/static/esempi/Pattachitra.webp",
    "🖌 Pittura madhubani": "/static/esempi/Madhubani_painting.webp",
    "🖌 Codice azteco": "/static/esempi/Aztec_codex.webp",
    "🖌 Muralismo messicano": "/static/esempi/Mexican_muralism.webp",
    "🖌 Pittura aborigena a punti": "/static/esempi/Aboriginal_dot_painting.webp",
    "🖌 Fumetto alla Métal Hurlant": "/static/esempi/Metal_Hurlant_comic.webp",
    "🖌 Fumetto alla Moebius": "/static/esempi/Moebius_comic.webp",
    "🖌 Fantascienza alla Moebius": "/static/esempi/Moebius_sci-fi_illustration.webp",
    "🖌 Fantasy alla Frazetta": "/static/esempi/Frazetta_fantasy_painting.webp",
    "🖌 Alla Studio Ghibli": "/static/esempi/Studio_Ghibli.webp",
    "🖌 Carta dei tarocchi": "/static/esempi/Tarot_card.webp",
    "🖌 Illustrazione anime": "/static/esempi/Anime_illustration.webp",
    "🖌 Pittura fantasy epica": "/static/esempi/Epic_fantasy_painting.webp",
    "🖌 Illustrazione fantasy": "/static/esempi/Fantasy_illustration.webp",
    "🖌 Pittura a olio": "/static/esempi/Oil_painting.webp",
    "🖌 Acquerello": "/static/esempi/Watercolor.webp",
    "🖌 Acquerello FLUX.3": "/static/esempi/Watercolor_FLUX.3.webp",
    "🖌 Guazzo": "/static/esempi/Gouache_painting.webp",
    "🖌 Ritratto in studio": "/static/esempi/Studio_portrait_photo.webp",
    "🖌 Foto di tutti i giorni": "/static/esempi/Everyday_realistic_photo.webp",
    "🖌 Foto su pellicola 35 mm": "/static/esempi/35mm_film_photo.webp",
    "🖌 Fotogramma da film": "/static/esempi/Cinematic_movie_still.webp",
    "🖌 Film in Technicolor": "/static/esempi/Technicolor_film_look.webp",
    "🖌 Pixel art da videogioco": "/static/esempi/Pixel_art_sprite.webp",
    "🖌 Pixel art da videogioco FLUX.3": "/static/esempi/Pixel_art_sprite_FLUX.3.webp",
    "🖌 Icona pixel art": "/static/esempi/Pixel_art_game_icon.webp",
    "🖌 Carboncino": "/static/esempi/Charcoal_sketch.webp",
    "🖌 Ghibli cupo": "/static/esempi/Dark_Ghibli_fairytale.webp",
    "🖌 Film fantasy anni '80": "/static/esempi/80s_fantasy_movie.webp",
    "🖌 Pellicola retrò": "/static/esempi/Retro_film_photo.webp",
    "🖌 Schizzo a china": "/static/esempi/Ink_sketch.webp",
    "🖌 Opulenza oscura": "/static/esempi/Opulent_darkness.webp",
    "🖌 Libro illustrato": "/static/esempi/Storybook_illustration.webp",
    "🖌 Pastello": "/static/esempi/Pastel.webp"
  };
  const FRASI = {
    "✏️ FLUX.2 klein 4B": "Immagini rapide di tutti i giorni; è anche il modello che modifica le foto: allega un'immagine e di' cosa cambiare.",
    "📷 Z-Image": "Foto realistiche di persone, luoghi e oggetti, con luce e pelle naturali.",
    "🔓 Z-Image NSFW": "Foto realistiche senza censura; serve il modello di chat senza censura.",
    "🎨 FLUX.2 klein 9B": "Immagini molto curate, foto o illustrazioni; va bene con gli stili artistici.",
    "🎨 FLUX.3 Klein": "Molti stili artistici dal solo prompt e scritte giuste; foto come klein 9B.",
    "🔤 Mage-Flow": "Velocissimo, segue bene la descrizione e scrive bene le parole brevi: buono per le bozze.",
    "🏆 Qwen-Image 2.1": "Il modello aperto migliore: scene ricche, scritte nitide, sfondi trasparenti. Il più lento dei consigliati.",
    "🔓 LUSTIFY": "Foto realistiche senza censura, rapide; serve il modello di chat senza censura.",
    "📷 RealVisXL": "Foto realistiche rapide; è anche la base dello strumento Volti.",
    "🧷 MiniMax-H3-Image": "Immagini e modifiche a partire da fino a 16 immagini di riferimento (persone, oggetti, stili).",
    "🌸 Anima Turbo 1.2": "Illustrazioni anime a colori: il migliore dei modelli anime.",
    "📰 ERNIE-Image Turbo": "Testi lunghi, poster e tavole a fumetti con i balloon.",
    "⭐ Iris-3B Turbo": "Immagini generiche di buona qualità, grandi (circa 1 MP).",
    "🌸 Anima 1.2b": "Illustrazioni anime dai colori più piatti; base di vari stili (manga, PC-98, fantasy, olio).",
    "🔤 MOSS-Image": "Grafica con scritte giuste e impaginazione: poster e copertine, anche foto, anime e 3D.",
    "🌸 WAI v17": "Anime nello stile più diffuso fra gli appassionati, con molti personaggi noti.",
    "🌸 One Obsession": "Anime con un tocco retrò; base dello stile anime anni '90.",
    "🌸 Raehoshi XL": "Anime dai colori più puliti e morbidi, con meno rumore.",
    "🗯 Nova Comic XL": "Illustrazioni da fumetto americano a colori.",
    "🧱 SDXL 1.0 base": "L'SDXL classico: da solo è semplice, ma è la base della maggior parte degli stili pittorici.",
    "🧱 DreamShaper XL": "SDXL artistico e veloce, con un bell'aspetto dipinto già da solo.",
    "🧱 SD 1.5": "Il vecchio Stable Diffusion 1.5 del 2022, con la seconda passata più grande; base di molti stili classici.",
    "🧩 MiniMax-H3 2 passi": "MiniMax-H3 in 2 passi: circa 3 volte più veloce, con un po' meno dettaglio.",
    "🏛 RealArchvis XL": "Architettura e interni fotorealistici, come un rendering.",
    "🔤 Ideogram 4.6": "Poster, titoli e copertine con le scritte giuste.",
    "🪧 Ming-Image Design": "Grafica: poster, loghi, adesivi, anche con lo sfondo trasparente.",
    "📷 BEYOND REALITY": "Foto con pelle e luce ancora più naturali; il modello di foto più lento.",
    "🖌 Fumetto franco-belga": "Fumetto franco-belga: contorni puliti e colori piatti, come le Giubbe Blu.",
    "🖌 Fumetto a linea chiara": "Linea chiara: contorni neri uniformi e colori vivi, alla Tintin.",
    "🖌 Fumetto americano d'epoca": "Fumetto americano anni '50-'60: retino a punti, inchiostro deciso, colori sbiaditi.",
    "🖌 Fumetto ad acquerello alla Pratt": "Fumetto ad acquerello alla Hugo Pratt (Corto Maltese): linee libere e velature morbide.",
    "🖌 Manga in bianco e nero": "Manga in bianco e nero con retini e volti realistici, alla Naoki Urasawa.",
    "🖌 Anime retrò PC-98": "Grafica dei videogiochi giapponesi anni '90 (PC-98): colori piatti e retinatura.",
    "🖌 Anime anni '90": "Anime anni '90: colori a campiture e grana di pellicola.",
    "🖌 Manhwa e webtoon": "Fumetto coreano da webtoon: ombre morbide, linee pulite, luce da film.",
    "🖌 Pittura cinese a inchiostro": "Inchiostro cinese: nero sfumato e spazi vuoti, con montagne, pini e uccelli.",
    "🖌 Sumi-e a inchiostro": "Sumi-e giapponese: velature di inchiostro grigio, nebbie, pochi tratti.",
    "🖌 Stampa ukiyo-e": "Stampa giapponese dell'epoca Edo alla Hiroshige: colori piatti e blu di Prussia.",
    "🖌 Stampa ukiyo-e FLUX.3": "Stampa giapponese dell'epoca Edo alla Hiroshige: colori piatti e blu di Prussia, fatto da FLUX.3 senza LoRA.",
    "🖌 Liberty": "Manifesto Liberty alla Mucha: capelli fluenti, fiori, cornici ornate.",
    "🖌 Liberty FLUX.3": "Manifesto Liberty alla Mucha: capelli fluenti, fiori, cornici ornate, fatto da FLUX.3 senza LoRA.",
    "🖌 Pupazzi di plastilina": "Pupazzi di plastilina come in un film in stop-motion, con le impronte delle dita.",
    "🖌 Pupazzi di plastilina FLUX.3": "Pupazzi di plastilina come in un film in stop-motion, con le impronte delle dita, fatto da FLUX.3 senza LoRA.",
    "🖌 Manifesto sovietico": "Manifesto sovietico in rosso, nero e crema, con raggi ed eroi; non sa scrivere parole vere.",
    "🖌 Stampa risograph": "Stampa risograph: grana, pochi inchiostri piatti, colori un po' fuori registro.",
    "🖌 Pittura murale egizia": "Pittura murale egizia: figure di profilo, ocra e blu, file di geroglifici.",
    "🖌 Affresco pompeiano": "Affresco romano di Pompei: pareti rosse e ocra, figure sbiadite, intonaco crepato.",
    "🖌 Icona bizantina": "Icona bizantina: fondo oro, figure frontali e solenni, aureole.",
    "🖌 Manoscritto miniato": "Pagina di manoscritto medievale: foglia d'oro, bordi ornati, colori vivi.",
    "🖌 Pittura medievale": "Pittura medievale ingenua: prospettiva piatta, colori di terra.",
    "🖌 Pittura senese su fondo oro": "Tempera senese del Trecento su fondo oro, alla Simone Martini: santi slanciati, blu intensi.",
    "🖌 Vetrata gotica": "Vetrata gotica: piombature e colori luminosi attraversati dalla luce.",
    "🖌 Vetrata gotica FLUX.3": "Vetrata gotica: piombature e colori luminosi attraversati dalla luce, fatto da FLUX.3 senza LoRA.",
    "🖌 Arazzo medievale": "Arazzo medievale tessuto: trama dei fili, fondi a millefiori, rossi e verdi spenti.",
    "🖌 Ricamo di Bayeux": "Ricamo su lino come l'arazzo di Bayeux: un fregio che racconta, pochi colori di lana.",
    "🖌 Intrecci celtici": "Intrecci celtici di nastri e spirali, come nel Libro di Kells.",
    "🖌 Pittura fiamminga alla van Eyck": "Olio fiammingo del Quattrocento alla van Eyck: dettagli minuti, luce dalla finestra.",
    "🖌 Antichi maestri": "Quadro da museo degli antichi maestri, con vernice ingiallita e crettature.",
    "🖌 Pittura a olio classica": "Pittura a olio classica con pennellate visibili: ritratti e nature morte.",
    "🖌 Acquaforte": "Acquaforte in bianco e nero: tratteggi fitti a inchiostro su carta.",
    "🖌 Pittura barocca": "Pittura barocca: luce di candela, drappi ricchi, pose teatrali.",
    "🖌 Chiaroscuro alla Caravaggio": "Chiaroscuro alla Caravaggio: figure che escono dal buio sotto una luce forte.",
    "🖌 Tenebrismo": "Tenebrismo: fondo quasi nero e una sola luce drammatica, più scuro del Chiaroscuro.",
    "🖌 Interni alla Vermeer": "Interni olandesi alla Vermeer: luce morbida dalla finestra, scene quiete.",
    "🖌 Rococò da opera": "Fantasia rococò color pastello, come un film d'opera in costume: parrucche, rosa e celesti.",
    "🖌 Pittura accademica alla Bouguereau": "Pittura accademica dell'Ottocento alla Bouguereau: figure idealizzate, pelle liscia.",
    "🖌 Apocalisse alla John Martin": "Sublime apocalittico alla John Martin: rovine enormi, fulmini, figure minuscole.",
    "🖌 Marina alla Aivazovsky": "Marine romantiche alla Aivazovsky: onde luminose, luna, navi nella tempesta.",
    "🖌 Realismo alla Courbet": "Realismo francese alla Courbet: colori di terra, gente comune al lavoro.",
    "🖌 Bosco alla Shishkin": "Paesaggio russo alla Shishkin: boschi di pini e radure al sole, molto dettagliati.",
    "🖌 Preraffaelliti": "Pittura preraffaellita: dettagli minuziosi, colori vivi, eroine medievali e letterarie.",
    "🖌 Dame alla Waterhouse": "Pittura vittoriana alla Waterhouse: eroine romantiche fra acqua e fiori.",
    "🖌 Impressionismo": "Impressionismo: pennellate spezzate, luce e colore più del dettaglio, scene all'aperto.",
    "🖌 Olio impressionista": "Olio impressionista con colore più denso e acceso dell'Impressionismo.",
    "🖌 Pennellata impressionista": "Pennellate spesse e ben visibili alla maniera impressionista.",
    "🖌 Alla Van Gogh": "Alla Van Gogh: pennellate dense e vorticose, gialli e blu accesi.",
    "🖌 Oro di Klimt": "Stile d'oro alla Klimt: foglia d'oro, spirali e mosaici.",
    "🖌 Illustrazione alla Anton Pieck": "Illustrazione nostalgica alla Anton Pieck: vecchie strade olandesi, folla, toni seppia.",
    "🖌 Alla Egon Schiele": "Disegno espressionista alla Egon Schiele: figure spigolose, linee nervose. Chiedi i vestiti: tende al nudo.",
    "🖌 Alla Munch": "Espressionismo alla Munch: linee ondulate, volti inquieti, cieli rosso sangue.",
    "🖌 Espressionismo tedesco": "Espressionismo tedesco: colori duri, forme spigolose e deformate.",
    "🖌 Fauvismo": "Fauvismo: colori puri e innaturali a macchie piatte, contorni decisi.",
    "🖌 Cubismo": "Cubismo: forme scomposte in piani geometrici, più punti di vista insieme.",
    "🖌 Alla Picasso": "Alla Picasso: volti scomposti, contorni marcati, campiture piatte.",
    "🖌 Surrealismo alla Magritte": "Surrealismo alla Magritte: pittura calma e realistica di scene impossibili.",
    "🖌 Surrealismo simbolico": "Surrealismo da sogno: metamorfosi, forme che si sciolgono, oggetti simbolici.",
    "🖌 Distopia alla Beksinski": "Surrealismo distopico alla Beksinski: torri in rovina, foschia ocra, desolazione.",
    "🖌 Biomeccanico alla Giger": "Arte biomeccanica alla Giger: macchine organiche grigie, costole e tubi.",
    "🖌 Retrofuturo Art Déco": "Fantascienza Art Déco color seppia: torri aerodinamiche, dirigibili, ornamenti dorati.",
    "🖌 Manifesto Art Déco": "Manifesto Art Déco anni '20-'30: forme geometriche, figure eleganti, oro e nero.",
    "🖌 Alla Tamara de Lempicka": "Ritratti Art Déco alla Tamara de Lempicka: figure lucide e scolpite, pieghe metalliche.",
    "🖌 Suprematismo": "Suprematismo alla Malevič: forme geometriche sospese sul bianco, pochi colori puri.",
    "🖌 Bauhaus e De Stijl": "Bauhaus e De Stijl: colori primari, griglie nere, blocchi geometrici.",
    "🖌 Dripping alla Pollock": "Pittura astratta a colature alla Pollock: schizzi e fili di colore.",
    "🖌 Arte pop": "Arte pop alla Lichtenstein e Warhol: retino a punti, contorni grossi, colori vivi.",
    "🖌 Arte pop FLUX.3": "Arte pop alla Lichtenstein e Warhol: retino a punti, contorni grossi, colori vivi, fatto da FLUX.3 senza LoRA.",
    "🖌 Arte ottica": "Arte ottica alla Vasarely: motivi in bianco e nero o a colori che sembrano muoversi.",
    "🖌 Inchiostro cinese MoXin": "Inchiostro cinese delicato: velature grigio chiaro, fiori, uccelli e nebbia.",
    "🖌 Paesaggio cinese shanshui": "Paesaggio cinese shanshui: montagne, pini e cascate a inchiostro, sigilli rossi.",
    "🖌 Acquerello cinese": "Acquerello cinese: velature di colore e contorni a inchiostro, leggero e arioso.",
    "🖌 Pittura gongbi": "Pittura cinese gongbi: contorni sottili e precisi riempiti di colore delicato.",
    "🖌 Illustrazione guofeng": "Illustrazione cinese moderna: costumi e architetture tradizionali, colori pallidi.",
    "🖌 Pittura murale di Dunhuang": "Pitture buddhiste delle grotte di Dunhuang: apsaras in volo, verdi e rossi minerali.",
    "🖌 Fumetto tascabile cinese": "Fumetto tascabile cinese (xiaorenshu): disegno al tratto in bianco e nero.",
    "🖌 Fumetto cinese a inchiostro": "Fumetto cinese a inchiostro (lianhuanhua): vignette acquerellate con scritte a pennello.",
    "🖌 Eroi del Margine dell'acqua": "Figure cinesi alla Dai Dunbang: briganti e generali del Margine dell'acqua.",
    "🖌 Dei delle porte cinesi": "Stampa del Capodanno cinese: generali in armatura, rosso, giallo e blu accesi.",
    "🖌 Stampa alla Kawase Hasui": "Stampa giapponese alla Kawase Hasui: neve, pioggia, templi, luce della sera.",
    "🖌 Stampa shin-hanga": "Stampa giapponese shin-hanga del Novecento: sfumature morbide, paesaggi quieti.",
    "🖌 Miniatura moghul": "Miniatura moghul indiana: dettagli fini, bordi dorati, scene di corte.",
    "🖌 Pittura pattachitra": "Pittura popolare dell'Odisha: contorni grossi, rosso e ocra, miti indù.",
    "🖌 Pittura madhubani": "Pittura popolare madhubani: doppi contorni, colori piatti, motivi ovunque.",
    "🖌 Codice azteco": "Codice azteco: colori piatti e vivi, contorni spessi, guerrieri e glifi stilizzati.",
    "🖌 Muralismo messicano": "Muralismo messicano alla Diego Rivera: contadini e operai, colori di terra.",
    "🖌 Pittura aborigena a punti": "Pittura aborigena australiana: puntini e cerchi concentrici, ocra, nero e bianco.",
    "🖌 Fumetto alla Métal Hurlant": "Fantascienza francese anni '70 (Métal Hurlant): deserti surreali, creature strane.",
    "🖌 Fumetto alla Moebius": "Fumetto alla Moebius: linee fini e pulite, colori pastello, paesaggi alieni.",
    "🖌 Fantascienza alla Moebius": "Illustrazione di fantascienza ispirata a Moebius, con più colore e luce.",
    "🖌 Fantasy alla Frazetta": "Fantasy pulp alla Frazetta: eroi muscolosi, mostri, toni scuri e drammatici.",
    "🖌 Alla Studio Ghibli": "Anime alla Studio Ghibli: fondali dipinti, cieli d'estate, personaggi gentili.",
    "🖌 Carta dei tarocchi": "Carta dei tarocchi: cornice ornata, figura simbolica, linee incise e oro spento.",
    "🖌 Illustrazione anime": "Illustrazione anime moderna, tratto pulito.",
    "🖌 Pittura fantasy epica": "Pittura fantasy epica alla Greg Rutkowski: luce drammatica, pennellate visibili.",
    "🖌 Illustrazione fantasy": "Illustrazione fantasy dipinta, come una concept art.",
    "🖌 Pittura a olio": "Pennellate visibili e materia densa, come un quadro a olio.",
    "🖌 Acquerello": "Acquerello leggero: velature, carta ruvida, bordi chiari.",
    "🖌 Acquerello FLUX.3": "Acquerello leggero: velature, carta ruvida, bordi chiari, fatto da FLUX.3 senza LoRA.",
    "🖌 Guazzo": "Guazzo: colori opachi e coprenti, aspetto da illustrazione.",
    "🖌 Ritratto in studio": "Ritratto fotografico in studio: pelle realistica, luce morbida, anatomia corretta.",
    "🖌 Foto di tutti i giorni": "Foto qualunque e credibile, come fatta col telefono: luce naturale, niente patinato.",
    "🖌 Foto su pellicola 35 mm": "Foto su pellicola 35 mm: grana, contrasto morbido, colori caldi.",
    "🖌 Fotogramma da film": "Un fotogramma di un film: inquadratura larga, luce e colori da cinema.",
    "🖌 Film in Technicolor": "Film in Technicolor anni '50: rossi e blu saturi, luce glamour.",
    "🖌 Pixel art da videogioco": "Personaggi e scene in pixel art, come un videogioco retrò.",
    "🖌 Pixel art da videogioco FLUX.3": "Personaggi e scene in pixel art, come un videogioco retrò, fatto da FLUX.3 senza LoRA.",
    "🖌 Icona pixel art": "Icone e oggetti da videogioco in pixel art 16×16.",
    "🖌 Carboncino": "Disegno a carboncino su carta ruvida: sfumature morbide, neri profondi, tratti visibili.",
    "🖌 Ghibli cupo": "Fiaba cupa alla Studio Ghibli: boschi di notte, spiriti, lanterne, fondali dipinti.",
    "🖌 Film fantasy anni '80": "Fotogramma da un film fantasy anni '80: mostri di scena, pellicce e armature, nebbia, grana della pellicola.",
    "🖌 Pellicola retrò": "Foto anni '70 su pellicola a colori: colori caldi e sbiaditi, contrasto morbido, grana.",
    "🖌 Schizzo a china": "Schizzo a penna e china: linee sottili e tratteggio, poco colore, come un taccuino d'artista.",
    "🖌 Opulenza oscura": "Dark fantasy sontuoso: velluti, ori, candele, troni gotici, ombre profonde.",
    "🖌 Libro illustrato": "Illustrazione da libro per bambini: contorni a inchiostro, colori caldi e piatti, scene raccolte e animali.",
    "🖌 Pastello": "Illustrazione in colori pastello molto chiari, quasi anime: tinte slavate, luce morbida, fondi ariosi."
  };
  const VOCI = '[role="group"][aria-label="Image model"] button[role="menuitemradio"]';
  const TEMPO = / \((\d+m\d*|\d+s)\)$/;
  const chiave = (nome) => nome.replace(TEMPO, "").replace(/ - .*$/, "").replace(/\s*✅/g, "").trim();

  const stile = document.createElement("style");
  stile.textContent = `
    .owx-t { color: #8a8a93; margin-left: 0.4em; }
    .owx-d { color: #8a8a93; margin-left: 0.35em; cursor: help; }
    .owx-i { flex: none; color: #9a9aa3; cursor: help; font-size: 0.875rem; line-height: 1; padding: 0.2rem 0.3rem;
             margin-left: auto; border-radius: 0.5rem; }
    .owx-i:hover, .owx-i.owx-su { color: #2563eb; background: #eef2ff; }
    .owx-ia { margin-left: 0.25rem; padding: 0 0.25rem; font-size: 0.75rem; }
    .owx-tip { position: fixed; z-index: 99999; box-sizing: border-box; width: max-content; max-width: min(380px, calc(100vw - 16px));
               background: #fff; color: #000; border: 1.5px solid #7aa9de; border-radius: 6px; padding: 8px 12px; font-size: 15px;
               line-height: 1.45; font-weight: 500; box-shadow: 0 4px 12px -2px rgb(20 50 100 / .25); pointer-events: none; }
    .dark .owx-tip { background: #2a2a30; color: #eee; border-color: rgb(128 128 128 / .3); }
    .owx-tip img { display: block; width: 240px; max-width: 100%; height: auto; border-radius: 0.35rem; margin-bottom: 0.45rem;
                   background: #f1f1f4; }
    .owx-tip b { display: block; font-size: 16px; font-weight: 700; margin-bottom: 0.15rem; }
    .owx-tip .owx-it { font-weight: 600; margin-bottom: 0.3rem; }
    .owx-tip .owx-en { white-space: pre-line; font-size: 13.5px; font-weight: 400; color: #4a4f57; }
    .dark .owx-tip .owx-en { color: #b8b8c0; }`;
  document.head.appendChild(stile);

  let tip = null, aperta = null;
  function chiudi() { if (tip) tip.remove(); tip = null; if (aperta) aperta.classList.remove("owx-su"); aperta = null; }
  // bordo destro del menu: il più a destra fra l'elemento dato e il primo antenato position: fixed (il contenitore del menu di
  // Open WebUI 0.14), purché non sia largo quasi come la finestra (lo sfondo di una scheda). Come su server2.
  function bordoDestro(el) {
    let destra = el.getBoundingClientRect().right;
    for (let w = el.parentElement; w && w !== document.body; w = w.parentElement) {
      if (getComputedStyle(w).position !== "fixed") continue;
      const r = w.getBoundingClientRect();
      if (r.width < window.innerWidth * 0.8) destra = Math.max(destra, r.right);
      break;
    }
    return destra;
  }
  // vicino = elemento accanto a cui stare (la voce o l'opzione); fuori = riquadro da non coprire (il menu), se c'è
  function apri(icona, k, testo, vicino, fuori) {
    chiudi();
    tip = document.createElement("div");
    tip.className = "owx-tip";
    if (ESEMPI[k]) {
      const img = document.createElement("img");
      img.src = ESEMPI[k]; img.alt = ""; img.decoding = "async";
      img.addEventListener("error", () => { img.remove(); posiziona(); });   // esempio che non c'è: solo il testo
      img.addEventListener("load", () => posiziona());   // l'altezza vera arriva con l'immagine: si rifà il posto
      tip.appendChild(img);
    }
    const titolo = document.createElement("b"); titolo.textContent = k; tip.appendChild(titolo);
    if (FRASI[k]) { const it = document.createElement("div"); it.className = "owx-it"; it.textContent = FRASI[k]; tip.appendChild(it); }
    const corpo = document.createElement("div"); corpo.className = "owx-en"; corpo.textContent = testo; tip.appendChild(corpo);
    document.body.appendChild(tip);
    posto = [icona, vicino, fuori];
    posiziona();
    aperta = icona; icona.classList.add("owx-su");
  }

  let posto = null;
  function posiziona() {
    if (!tip || !posto) return;
    const [icona, vicino, fuori] = posto;
    const v = (vicino || icona).getBoundingClientRect();
    const t = tip.getBoundingClientRect(), W = window.innerWidth, H = window.innerHeight;
    let x, y = v.top - 4;
    if (W >= 640) {                                                   // computer: sempre tutto a destra del menu
      x = Math.max(8, Math.min(bordoDestro(fuori || vicino || icona) + 12, W - t.width - 8));
    } else {                                                          // telefono: sopra o sotto la voce
      x = Math.max(8, Math.min(W - t.width - 8, v.left));
      y = v.top - t.height - 6 >= 8 ? v.top - t.height - 6 : v.bottom + 6;
    }
    y = Math.max(8, Math.min(y, H - t.height - 8));
    tip.style.left = x + "px"; tip.style.top = y + "px";
  }

  function icona(classe) {
    const i = document.createElement("span");
    i.className = classe; i.textContent = "ⓘ"; i.setAttribute("role", "button"); i.setAttribute("aria-label", "Description");
    for (const ev of ["pointerdown", "mousedown", "pointerup", "mouseup"]) i.addEventListener(ev, (e) => e.stopPropagation());
    return i;
  }
  // tooltip col mouse su tutta la riga e col tocco sulla ⓘ
  function collega(riga, i, k, testo, fuori) {
    i.addEventListener("click", (e) => { e.stopPropagation(); e.preventDefault(); aperta === i ? chiudi() : apri(i, k, testo, riga, fuori()); });
    riga.addEventListener("pointerenter", (e) => { if (e.pointerType === "mouse") apri(i, k, testo, riga, fuori()); });
    riga.addEventListener("pointerleave", (e) => { if (e.pointerType === "mouse" && aperta === i) chiudi(); });
  }

  function sistema(voce) {
    voce.dataset.owx = "1";
    const div = voce.querySelector("div.truncate");
    if (!div) return;
    const nodo = [...div.childNodes].find((n) => n.nodeType === 3 && n.data.trim());
    if (!nodo) return;
    const nome = nodo.data.trim();
    const m = nome.match(TEMPO);
    if (m) {   // il nodo di testo resta quello di Svelte: si accorcia e si aggiunge il tempo accanto
      nodo.data = nome.replace(TEMPO, "");
      const t = document.createElement("span");
      t.className = "owx-t"; t.textContent = m[1];
      div.appendChild(t);
    }
    const k = chiave(nome);
    const gruppi = DOPPI[k];
    if (gruppi) {
      const d = document.createElement("span");
      d.className = "owx-d"; d.textContent = "⧉"; d.title = "Anche in altri gruppi: " + gruppi.join(", ");
      div.appendChild(d);
    }
    let testo = DESC[k];
    if (!testo) return;
    if (gruppi) testo += "\nIn " + gruppi.length + " gruppi: " + gruppi.join(", ") + ".";
    const i = icona("owx-i");
    const check = voce.lastElementChild && voce.lastElementChild.tagName === "svg" ? voce.lastElementChild : null;
    voce.insertBefore(i, check);
    collega(voce, i, k, testo, () => voce.closest('[role="menu"]') || voce.parentElement);
  }

  // 7. opzioni della scelta multipla (scheda di ask_user): etichetta = nome del menu senza uso e tempo
  function sistemaOpzione(bottone) {
    bottone.dataset.owx = "1";
    const etichetta = bottone.querySelector(":scope > span.text-xs");
    if (!etichetta) return;
    const k = chiave(etichetta.textContent.trim());
    const testo = DESC[k];
    if (!testo) return;
    const i = icona("owx-i owx-ia");
    etichetta.after(i);
    collega(bottone, i, k, testo, () => bottone.closest("section"));
  }

  // 3. modello scelto accanto a «Image»: solo il nome (Svelte riscrive il testo quando cambia la scelta: si riaccorcia)
  function accorciaScelta() {
    const r = document.querySelector('button[aria-label="Choose image model"]');
    const span = r && r.closest('div[role="presentation"]') && r.closest('div[role="presentation"]').querySelector('button[role="menuitemcheckbox"] span');
    if (!span) return;
    for (const n of span.childNodes) {
      if (n.nodeType === 3 && (/ - /.test(n.data) || TEMPO.test(n.data.trimEnd()))) n.data = n.data.replace(/ - .*$/, "").replace(TEMPO, "");
      if (n.nodeType === 3 && n.data.trim() === "Default") n.data = n.data.replace("Default", "Auto");
    }
  }

  // 5. «Images (sd.cpp)» fuori dall'elenco di + → Tools (è sempre acceso) e il conteggio accanto a «Tools» meno uno
  const SEMPRE = "Images (sd.cpp)";
  function nascondiSempre() {
    document.querySelectorAll('div[role="presentation"] button div.truncate').forEach((d) => {
      if (d.textContent.trim() !== SEMPRE) return;
      const riga = d.closest('div[role="presentation"]');
      if (riga && riga.style.display !== "none") riga.style.display = "none";
    });
    document.querySelectorAll('button[role="menuitem"] span.text-base-500, button span.text-base-500').forEach((sp) => {
      const prima = sp.previousSibling;
      if (!prima || prima.nodeType !== 3 || prima.data.trim() !== "Tools") return;
      if (sp.textContent === sp.dataset.owxN) return;
      const n = parseInt(sp.textContent, 10);
      if (!(n > 0)) return;
      sp.dataset.owxN = String(n - 1);
      const t = sp.firstChild;   // il nodo di testo di Svelte resta lo stesso
      if (t && t.nodeType === 3) t.data = String(n - 1); else sp.textContent = String(n - 1);
    });
  }

  // 8. elenco «Image model» più alto: il menu «+» di Open WebUI 0.14 si ferma a
  //    21rem con uno stile in linea che il suo JS rimette a ogni riposizionamento; qui, finché si vede l'elenco delle immagini,
  //    lo si porta fino allo spazio libero sullo schermo (al massimo 52rem), insieme alla sua parte interna.
  const alzati = new WeakSet();
  function alzaMenu() {
    const g = document.querySelector('[role="group"][aria-label="Image model"]');
    if (!g) return;
    let w = g.parentElement;
    while (w && w !== document.body && w.style.position !== "fixed") w = w.parentElement;
    if (!w || w === document.body) return;
    const applica = () => {
      if (!w.querySelector('[role="group"][aria-label="Image model"]')) return;
      const r = w.getBoundingClientRect();
      const spazio = Math.floor(w.style.top === "auto" ? r.bottom - 8 : window.innerHeight - r.top - 60);   // 60 px liberi sotto
      const v = `min(52rem, ${Math.max(200, spazio)}px)`;
      for (const e of [w, g.closest(".w-70")])   // il riquadro e la sua parte interna (classe max-h-[min(21rem,…)])
        if (e && (e.style.getPropertyValue("max-height") !== v || e.style.getPropertyPriority("max-height") !== "important"))
          e.style.setProperty("max-height", v, "important");
    };
    applica();
    if (!alzati.has(w)) {
      alzati.add(w);
      new MutationObserver(applica).observe(w, { attributes: true, attributeFilter: ["style"] });
    }
  }

  let attesa = false;
  function cerca() {
    attesa = false;
    try {
      alzaMenu();
      document.querySelectorAll(VOCI + ":not([data-owx])").forEach(sistema);
      document.querySelectorAll("section button.group.w-full:not([data-owx])").forEach(sistemaOpzione);
      accorciaScelta();
      nascondiSempre();
      if (aperta && !document.body.contains(aperta)) chiudi();
    } catch (e) { console.warn("loader.js (menu immagini):", e); }
  }
  new MutationObserver(() => { if (!attesa) { attesa = true; setTimeout(cerca, 30); } })
    .observe(document.documentElement, { childList: true, subtree: true, characterData: true });
  document.addEventListener("scroll", chiudi, true);
})();
// 6. Settings → Audio, "Set Voice": Open WebUI shows a text box with suggestions (datalist), which hides the list
//    once a voice is written. A drop-down menu with every voice, grouped by engine (Kokoro, Kitten, …) and named
//    "Kokoro · Sara (Italian)", is put next to it; the box stays, hidden, and receives the choice as if typed.
//    If an update changes the field (no input with a "voice…" datalist), nothing happens and the box stays.
(() => {
  "use strict";
  const CAMPO = 'input[list*="voice" i]';
  const SEP = " · ";

  function opzioni(dl) {
    return [...dl.querySelectorAll("option")].map((o) => ({ id: o.value, nome: (o.textContent || o.value).trim() }))
      .filter((v) => v.id);
  }

  function riempi(sel, voci, valore) {
    sel.textContent = "";
    const gruppi = new Map();
    for (const v of voci) {
      const i = v.nome.indexOf(SEP);
      const g = i > 0 ? v.nome.slice(0, i) : "";
      if (!gruppi.has(g)) gruppi.set(g, []);
      gruppi.get(g).push(v);   // il nome intero («Kokoro · Sara»): a tendina chiusa si vede anche il motore
    }
    const dentro = gruppi.size > 1 || !gruppi.has("");
    for (const [g, elenco] of gruppi) {
      const cont = dentro && g ? Object.assign(document.createElement("optgroup"), { label: g }) : sel;
      for (const v of elenco) cont.appendChild(Object.assign(document.createElement("option"), { value: v.id, textContent: v.nome }));
      if (cont !== sel) sel.appendChild(cont);
    }
    if (valore && !voci.some((v) => v.id === valore))   // voce scritta a mano che non è nell'elenco: resta visibile
      sel.prepend(Object.assign(document.createElement("option"), { value: valore, textContent: valore }));
    if (!valore) sel.prepend(Object.assign(document.createElement("option"), { value: "", textContent: "—" }));
    sel.value = valore;
  }

  function sistema(campo) {
    const dl = campo.list;
    if (!dl) return;
    let sel = campo._owxSel;
    if (!sel) {
      sel = document.createElement("select");
      sel.className = campo.className;
      sel.setAttribute("aria-label", campo.getAttribute("aria-label") || "Voice");
      sel.addEventListener("change", () => {
        campo.value = sel.value;
        campo.dispatchEvent(new Event("input", { bubbles: true }));   // bind:value di Svelte ascolta «input»
        campo.dispatchEvent(new Event("change", { bubbles: true }));
      });
      campo.after(sel);
      campo.style.display = "none";
      campo._owxSel = sel;
    }
    const voci = opzioni(dl);
    const firma = JSON.stringify(voci) + "\n" + campo.value;
    if (sel._owxFirma === firma) return;
    sel._owxFirma = firma;
    if (!voci.length) { sel.style.display = "none"; campo.style.display = ""; return; }   // elenco non ancora arrivato
    sel.style.display = ""; campo.style.display = "none";
    riempi(sel, voci, campo.value);
  }

  function cerca() {
    try { document.querySelectorAll(CAMPO).forEach(sistema); } catch (e) { console.warn("loader.js (voce):", e); }
  }
  let attesa = false;
  new MutationObserver(() => { if (!attesa) { attesa = true; setTimeout(() => { attesa = false; cerca(); }, 50); } })
    .observe(document.documentElement, { childList: true, subtree: true });
  setInterval(() => { if (document.querySelector(CAMPO)) cerca(); }, 700);   // Svelte cambia .value senza mutazioni
})();
