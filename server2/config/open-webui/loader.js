/* Open WebUI: script loaded by every page (/static/loader.js, empty in the official image), mounted by compose.yaml.
   The DESCR and DOPPI tables come from voci_en.py.
   In the single-choice menus (image model in the "+" menu):
   1. the approximate time at the end of the name ("🏆 Qwen-Image 2.1 ✅ - top quality, text · 1m") is shown grey and
      smaller instead of as plain text;
   2. a grey ⧉ beside the time marks the entries that are in more than one group: hovering it says which;
   3. an ⓘ on the right opens, on hover or tap, a box with the English description of the model or style; tapping it
      does not pick the entry;
   4. in the "+" menu, next to "Image", "Default" becomes "Auto": with no entry chosen the Images tool picks the
      model (name in the message, then kind of image, then the default).
   Only the displayed text changes: the model name saved and sent stays the full one. If an update changes the menu,
   the script finds nothing and breaks nothing. */
(() => {
  const DESCR = {
"🏆 Qwen-Image 2.1": "Qwen-Image 2.1 Turbo. Images, the best open model (lettering, transparent background): ~1m at 768 px (non-commercial).",
"🔤 Mage-Flow": "Mage-Flow Turbo. Images with good prompt adherence and lettering: ~5s at 768 px.",
"⭐ FLUX.2 klein 4B": "FLUX.2 klein 4B. Images, fast and good for edits too: ~20s at 768 px.",
"🎨 FLUX.2 klein 9B": "FLUX.2 klein 9B. Images, quality on par with Z-Image: ~35s at 768 px (non-commercial license).",
"🔬 Iris-3B Turbo": "Iris-3B Turbo. Images always at 1024x1024 (3B, no VAE), 4 steps; Apache 2.0; ~45s.",
"📷 Z-Image": "Z-Image Turbo. Photorealistic images: ~50s at 768 px.",
"🏆 Qwen-Image 2.1 texture-fix": "Qwen-Image 2.1 Turbo · texture-fix VAE. Like Qwen-Image 2.1 with the community VAE that removes the grid artifacts (non-commercial); ~1m at 768 px.",
"📷 RealVisXL": "RealVisXL V5 Lightning (SDXL). Photorealistic images, light censorship, 6 steps, always 768x768: ~15s.",
"🖌 klein Studio Portrait": "Style «klein Studio Portrait»: Fast studio portraits with realistic skin on FLUX.2 klein 4B. Runs on FLUX.2 klein 4B; if the model chosen in the menu is one of FLUX.2 klein 4B, the style is applied to that model. You can also ask for it by name in the message.",
"📷 CyberRealistic XL": "CyberRealistic XL v10 + DMD2 (SDXL). Photorealistic SDXL for products, food and everyday scenes, DMD2 LCM 10 steps, always 768x768; ~40s.",
"🏛 RealArchvis XL": "RealArchvis XL v3 Lightning (SDXL). Architecture and interiors (archviz), always 768x768; outputs not for sale; ~45s.",
"📷 Kromoss": "Kromoss + 8-step LoRA. MOSS-Image fine-tune by lodestones with more photographic detail and contrast, 8 steps; Apache 2.0; ~1m05 at 768 px.",
"🖌 Z-Image UltraReal": "Style «Z-Image UltraReal»: Everyday digital-camera realism on Z-Image Turbo (Lenovo UltraReal LoRA). Runs on Z-Image Turbo; if the model chosen in the menu is one of Z-Image, Zenith, the style is applied to that model. You can also ask for it by name in the message.",
"🖌 Z-Image 35mm": "Style «Z-Image 35mm»: 35 mm photography of landscapes, nature, objects and buildings on Z-Image Turbo. Runs on Z-Image Turbo; if the model chosen in the menu is one of Z-Image, Zenith, the style is applied to that model. You can also ask for it by name in the message.",
"🖌 Z-Image Cinematic": "Style «Z-Image Cinematic»: Cinematic stills on Z-Image Turbo (Cinematic Shot LoRA). Runs on Z-Image Turbo; if the model chosen in the menu is one of Z-Image, Zenith, the style is applied to that model. You can also ask for it by name in the message.",
"🖌 Z-Image Technicolor": "Style «Z-Image Technicolor»: Vintage Technicolor film look on Z-Image Turbo. Runs on Z-Image Turbo; if the model chosen in the menu is one of Z-Image, Zenith, the style is applied to that model. You can also ask for it by name in the message.",
"🖌 Anima Rutkowski": "Style «Anima Rutkowski»: Fantasy digital painting in Greg Rutkowski's style on Anima 1.2b (official LoRA). Runs on Anima Turbo 1.2b; if the model chosen in the menu is one of Anima 1.2b, Anima Turbo 1.2, One obsession Anima, Nova Anime Anima, WAI-ANIMA, the style is applied to that model. You can also ask for it by name in the message.",
"🖌 klein Watercolor": "Style «klein Watercolor»: Natural watercolor on FLUX.2 klein 4B (Ars Watercolor LoRA). Runs on FLUX.2 klein 4B; if the model chosen in the menu is one of FLUX.2 klein 4B, the style is applied to that model. You can also ask for it by name in the message.",
"🖌 Anima Painterly": "Style «Anima Painterly»: Oil painting, impressionism and chiaroscuro on Anima 1.2b (Painterly Styles LoRA). Runs on Anima Turbo 1.2b; if the model chosen in the menu is one of Anima 1.2b, Anima Turbo 1.2, One obsession Anima, Nova Anime Anima, WAI-ANIMA, the style is applied to that model. You can also ask for it by name in the message.",
"🎨 DreamShaper XL": "DreamShaper XL Lightning (SDXL). General-purpose artistic SDXL (illustration, painting, fantasy, 3D), Lightning 6 steps, always 768x768; ~35s.",
"🔤 MOSS-Image": "MOSS-Image SFT + 4-step LoRA. Images with correct lettering, layouts and many styles (photo, watercolor, anime, 3D), OpenMOSS 5B with the 4-step LoRA; Apache 2.0; ~35s at 768 px.",
"🖌 klein Fantasy": "Style «klein Fantasy»: Painterly fantasy illustration and concept art on FLUX.2 klein 9B (non-commercial). Runs on FLUX.2 klein 9B; if the model chosen in the menu is one of FLUX.2 klein 9B, the style is applied to that model. You can also ask for it by name in the message.",
"🖌 Z-Image Pratt": "Style «Z-Image Pratt»: Hugo Pratt's watercolor comic style on Z-Image Turbo. Runs on Z-Image Turbo; if the model chosen in the menu is one of Z-Image, Zenith, the style is applied to that model. You can also ask for it by name in the message.",
"🌸 Anima Turbo 1.2": "Anima Turbo 1.2. Anime-style illustrations, Turbo 1.2 (a big step over 1.1 by the authors), 8 steps; CircleStone non-commercial license; ~20s at 768 px.",
"🌸 Anima 1.2b": "Anima Turbo 1.2b. Anime-style illustrations, flatter than 1.2 and closer to the base model, works better with style LoRAs; 8 steps; non-commercial; ~20s at 768 px.",
"🌸 One obsession Anima": "One obsession Anima v5. Community Anima fine-tune, already turbo; non-commercial; ~20s at 768 px.",
"🌸 Anima Turbo": "Anima Turbo 1.1. Anime-style illustrations, 10 steps; CircleStone non-commercial license; ~25s at 768 px.",
"🌸 Anima 2.9B Turbo": "Anima 2.9B Turbo (unofficial merge). Anime-style illustrations with the bigger 2.9B Anima (40 blocks, knowledge up to July 2026), unofficial merge, 8 steps; non-commercial; ~30s at 768 px.",
"🌸 Nova Anime Anima": "Nova Anime AM v8 + Anima Turbo LoRA. Community Anima fine-tune made fast by the official Anima Turbo LoRA, 8 steps; non-commercial; ~30s at 768 px.",
"🌸 WAI-ANIMA": "WAI-ANIMA + Anima Turbo LoRA. WAI's Anima fine-tune made fast by the official Anima Turbo LoRA, 8 steps; non-commercial; ~30s at 768 px.",
"🖌 Anima Urasawa manga": "Style «Anima Urasawa manga»: Black-and-white manga with screentones, Naoki Urasawa style, on Anima 1.2b. Runs on Anima Turbo 1.2b; if the model chosen in the menu is one of Anima 1.2b, Anima Turbo 1.2, One obsession Anima, Nova Anime Anima, WAI-ANIMA, the style is applied to that model. You can also ask for it by name in the message.",
"🌸 WAI v17": "WAI-Illustrious v17 + DMD2 (SDXL). The most used anime SDXL checkpoint, with the DMD2 LoRA at 8 steps, always 768x768; may produce NSFW; ~35s.",
"🌸 Chenkin Noob XL": "ChenkinNoob-XL v0.5 + DMD2 (SDXL). Anime SDXL (NoobAI family) with recent Danbooru characters and artists, DMD2 at 8 steps, always 768x768; ~35s.",
"🖌 Z-Image Vintage Comics": "Style «Z-Image Vintage Comics»: Vintage American comics on Z-Image Turbo. Runs on Z-Image Turbo; if the model chosen in the menu is one of Z-Image, Zenith, the style is applied to that model. You can also ask for it by name in the message.",
"🖌 klein Ligne claire": "Style «klein Ligne claire»: Franco-Belgian ligne claire comics (Tintin style) on FLUX.2 klein 9B (non-commercial). Runs on FLUX.2 klein 9B; if the model chosen in the menu is one of FLUX.2 klein 9B, the style is applied to that model. You can also ask for it by name in the message.",
"🖌 klein Tuniques Bleues": "Style «klein Tuniques Bleues»: Franco-Belgian comics in the Tuniques Bleues style on FLUX.2 klein 9B (non-commercial). Runs on FLUX.2 klein 9B; if the model chosen in the menu is one of FLUX.2 klein 9B, the style is applied to that model. You can also ask for it by name in the message.",
"📰 ERNIE-Image Turbo": "ERNIE-Image Turbo. Images with long text, posters and comics (Baidu, 8B), 8 steps; Apache 2.0; ~1m05 at 768 px.",
"🖌 Z-Image Manara": "Style «Z-Image Manara»: Milo Manara's comic style on Z-Image Turbo. Runs on Z-Image Turbo; if the model chosen in the menu is one of Z-Image, Zenith, the style is applied to that model. You can also ask for it by name in the message.",
"🖌 Z-Image Disney 3D": "Style «Z-Image Disney 3D»: 3D animation look (Disney/Pixar) on Z-Image Turbo. Runs on Z-Image Turbo; if the model chosen in the menu is one of Z-Image, Zenith, the style is applied to that model. You can also ask for it by name in the message.",
"🖌 WAI Disney": "Style «WAI Disney»: Classic Disney 2D animation on WAI v17 (SDXL). Runs on WAI-Illustrious v17 + DMD2 (SDXL); if the model chosen in the menu is one of WAI v17, Chenkin Noob XL, the style is applied to that model. You can also ask for it by name in the message.",
"🔤 Ideogram 4": "Ideogram 4 + TurboTime. Typography and lettering (Ideogram 4 with the TurboTime LoRA, 4 steps); Ideogram non-commercial license; ~50s at 768 px.",
"🪧 Ming-Image Design": "Ming-Image 0.2 Design. A top open model for graphic design: posters, ads, infographics, UI, lettering, transparency; 12 steps; MIT; ~1m25 at 768 px.",
"🖌 WAI Pixel Art": "Style «WAI Pixel Art»: Pixel art on WAI v17 (SDXL). Runs on WAI-Illustrious v17 + DMD2 (SDXL); if the model chosen in the menu is one of WAI v17, Chenkin Noob XL, the style is applied to that model. You can also ask for it by name in the message.",
"🧩 MiniMax-H3 2-step": "MiniMax-H3-Image · 2-step pDMD. Like MiniMax-H3-Image in 2 steps with the pDMD LoRA (experimental); MiniMax H3-Image license (excludes the EU); ~15s at 768 px.",
"🧩 MiniMax-H3-Image": "MiniMax-H3-Image. Images and edits with up to 16 references, 20B distilled to 6 steps. MiniMax H3-Image license (excludes the EU); ~30s at 768 px.",
"🔞 Z-Image NSFW": "Z-Image Turbo NSFW v2. Uncensored images (community version by lesliemore): ~55s at 768 px.",
"🔞 LUSTIFY": "LUSTIFY ENDGAME DMD2 (SDXL). Uncensored photorealistic images, 8 steps, always 768x768: ~20s."
};
  const DOPPI = {"🏆 Qwen-Image 2.1": ["⭐ Recommended", "🔤 Text, posters, logos", "✏️ Edits & references"], "🔤 Mage-Flow": ["⭐ Recommended", "🔤 Text, posters, logos"], "⭐ FLUX.2 klein 4B": ["⭐ Recommended", "✏️ Edits & references"], "🎨 FLUX.2 klein 9B": ["⭐ Recommended", "🎨 Art & painting"], "🔬 Iris-3B Turbo": ["⭐ Recommended", "📷 Photos"], "📷 Z-Image": ["⭐ Recommended", "📷 Photos"], "🎨 DreamShaper XL": ["🎨 Art & painting", "🧸 Cartoons & 3D"], "🔤 MOSS-Image": ["🎨 Art & painting", "🔤 Text, posters, logos"], "🖌 Z-Image Pratt": ["🎨 Art & painting", "🗯 Comics"], "🖌 Anima Urasawa manga": ["🌸 Anime & manga", "🗯 Comics"], "📰 ERNIE-Image Turbo": ["🗯 Comics", "🔤 Text, posters, logos"]};
  const TEMPO = /\s·\s((?:\d+m(?:\d{2})?|\d+s)\??)$/;
  const SEL = 'button[role="menuitemradio"]';

  // «📷 Z-Image ✅ - best photos» -> «📷 Z-Image»
  const chiave = (testo) => testo.replace(/\s·\s.*$/, '').split(' - ')[0].replace('✅', '').replace(/\s+/g, ' ').trim();

  let riquadro = null;
  function mostra(ancora, testo) {
    if (!riquadro) {
      riquadro = document.createElement('div');
      riquadro.className = 'ow-riquadro';
      document.body.appendChild(riquadro);
    }
    riquadro.textContent = testo;
    riquadro.style.display = 'block';
    const r = ancora.getBoundingClientRect();
    const w = Math.min(360, window.innerWidth - 16);
    riquadro.style.maxWidth = w + 'px';
    let x = r.right + 8;
    if (x + w > window.innerWidth - 8) x = Math.max(8, r.left - w - 8);
    riquadro.style.left = x + 'px';
    riquadro.style.top = Math.max(8, Math.min(r.top - 4, window.innerHeight - riquadro.offsetHeight - 8)) + 'px';
  }
  function nascondi() { if (riquadro) riquadro.style.display = 'none'; }

  function ferma(e) { e.stopPropagation(); e.preventDefault(); }

  function sistema(bottone) {
    const giro = document.createTreeWalker(bottone, NodeFilter.SHOW_TEXT);
    let nodoNome = null;
    for (let t = giro.nextNode(); t; t = giro.nextNode()) {
      const p = t.parentElement;
      if (p && (p.classList.contains('ow-tempo') || p.classList.contains('ow-doppio') || p.classList.contains('ow-info'))) continue;
      if (!nodoNome && (t.nodeValue || '').trim()) nodoNome = t;
      const m = TEMPO.exec(t.nodeValue || '');
      if (!m) continue;
      t.nodeValue = t.nodeValue.slice(0, m.index);
      let s = t.nextSibling;
      if (!(s && s.nodeType === 1 && s.classList.contains('ow-tempo'))) {
        s = document.createElement('span');
        s.className = 'ow-tempo';
        t.parentNode.insertBefore(s, t.nextSibling);
      }
      s.textContent = m[1];
      nodoNome = t;
    }
    if (!nodoNome || bottone.dataset.owInfo) return;
    const k = chiave(nodoNome.nodeValue || '');
    const descr = DESCR[k];
    const doppi = DOPPI[k];
    if (!descr && !doppi) return;
    bottone.dataset.owInfo = '1';
    const coda = nodoNome.parentNode;
    let dopo = nodoNome.nextSibling && nodoNome.nextSibling.nodeType === 1 && nodoNome.nextSibling.classList.contains('ow-tempo')
      ? nodoNome.nextSibling : nodoNome;
    if (doppi) {
      const d = document.createElement('span');
      d.className = 'ow-doppio';
      d.textContent = '⧉';
      d.title = `In ${doppi.length} groups: ${doppi.join(', ')}`;
      coda.insertBefore(d, dopo.nextSibling);
      dopo = d;
    }
    if (descr) {
      const i = document.createElement('span');
      i.className = 'ow-info';
      i.textContent = 'ⓘ';
      const testo = descr + (doppi ? `\n\nIn ${doppi.length} groups: ${doppi.join(', ')}.` : '');
      i.addEventListener('pointerdown', ferma, true);
      i.addEventListener('mousedown', ferma, true);
      i.addEventListener('click', (e) => { ferma(e); mostra(i, testo); }, true);
      i.addEventListener('mouseenter', () => mostra(i, testo));
      i.addEventListener('mouseleave', nascondi);
      coda.insertBefore(i, dopo.nextSibling);
    }
  }

  // «Default» accanto a «Image» nel menu «+» -> «Auto» (solo il nodo di testo che dice esattamente «Default»
  // dentro una voce di menu che comincia con «Image»)
  function auto() {
    const menu = document.querySelector('[role="menu"]');
    if (!menu) return;
    menu.querySelectorAll('[role="menuitem"], [role="menuitemcheckbox"], button').forEach((el) => {
      const testo = (el.textContent || '').trim();
      if (!testo.startsWith('Image') || testo.length > 60) return;
      const giro = document.createTreeWalker(el, NodeFilter.SHOW_TEXT);
      for (let t = giro.nextNode(); t; t = giro.nextNode()) {
        if ((t.nodeValue || '').trim() === 'Default') t.nodeValue = t.nodeValue.replace('Default', 'Auto');
      }
    });
  }

  let atteso = false;
  function giro() {
    atteso = false;
    auto();
    const voci = document.querySelectorAll(SEL);
    voci.forEach(sistema);
    if (!voci.length) nascondi();
  }
  new MutationObserver(() => {
    if (!atteso) { atteso = true; requestAnimationFrame(giro); }
  }).observe(document.documentElement, { childList: true, subtree: true, characterData: true });
})();
