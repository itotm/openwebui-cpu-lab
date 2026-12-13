/* Open WebUI: /static/loader.js (empty in the official image, loaded by every page), mounted by the compose file:
   1. in the chat "Image model" menu, an ⓘ to the right of each entry with the long description of the model or style
      (hover or tap; tapping it does not select the model);
   2. the time at the end of the name, "(3m50)", is shown without parentheses, in grey;
   3. next to "Image" in the + menu, the chosen model by name only;
   4. a grey ⧉ next to entries that belong to several groups (hover lists the groups; the ⓘ repeats it);
   5. next to "Image", with no entry chosen, "Auto" instead of "Default" (the tool picks the model); in + → Tools
      "Images (sd.cpp)", which is always on, is hidden and the counter next to "Tools" is reduced by one;
   6. Settings → Audio, "Set Voice": next to the text box with suggestions, a drop-down menu with every voice grouped
      by engine (see the comment of block 6 below).
   Se un aggiornamento di Open WebUI cambia il menu,
   non trova più le voci e non fa niente: i nomi restano come sono, con il tempo tra parentesi. */
(() => {
  "use strict";
  const DESC = {
    "🏆 Qwen-Image 2.1": "The best open image model: top quality, sharp lettering, transparent backgrounds. The slowest of the recommended ones. Non-commercial licence.",
    "⭐ Iris-3B Turbo": "Good all-round images, always 1024×1024 (3B model, 4 steps). Apache 2.0 licence.",
    "🔤 Mage-Flow": "Very fast, follows the prompt closely and writes text well. Good for quick drafts.",
    "📷 Z-Image": "Photorealistic images: people, places, products. Natural light and skin.",
    "🎨 FLUX.2 klein 9B": "High-quality images, on par with Z-Image, good with art styles. Non-commercial licence.",
    "✏️ FLUX.2 klein 4B": "Fast, and the model used for edits: attach an image and say what to change. Base of the klein styles.",
    "📷 BEYOND REALITY": "A Z-Image fine-tune with even more natural skin and light. The slowest photo model.",
    "📷 RealVisXL": "Quick photorealistic images (SDXL), always 768×768. Also the base of the Faces tool.",
    "🏛 RealArchvis XL": "Architecture and interiors, photorealistic (SDXL), always 768×768. Images not for sale (licence).",
    "🌸 Anima Turbo 1.2": "Anime illustrations, the best of the anime models. Non-commercial licence.",
    "🌸 Anima 1.2b": "Anime illustrations with flatter colours; base of the Anima styles. Non-commercial licence.",
    "🌸 WAI v17": "Anime on SDXL, the most popular Illustrious fine-tune; always 768×768. Works best with tag prompts (the chat model writes them).",
    "🌸 One Obsession": "Anime on SDXL with a retro touch; always 768×768. Base of the One Obsession Retro style.",
    "🗯 Nova Comic XL": "Western comic-book illustrations (SDXL), always 768×768.",
    "📰 ERNIE-Image Turbo": "Long text, posters and comics (Baidu, 8B). Apache 2.0 licence.",
    "🔤 MOSS-Image": "Excellent lettering and layouts: posters and covers, also photos, anime and 3D. Base of the MOSS styles.",
    "🪧 Ming-Image Design": "Graphic design: posters, logos, stickers, also with a transparent background.",
    "🧷 MiniMax-H3-Image": "Images and edits from up to 16 reference images (people, objects, styles). Slow with several references. The licence excludes the EU.",
    "🧩 MiniMax-H3 2-step": "MiniMax-H3 at 2 steps: about 3 times faster, slightly less detail. The licence excludes the EU.",
    "🔞 Z-Image NSFW": "Uncensored photorealistic images (community version of Z-Image). Needs the uncensored chat model.",
    "🔞 LUSTIFY": "Uncensored photorealistic images, quick (SDXL), always 768×768. Needs the uncensored chat model.",
    "🖌 Anima PC-98": "Style (LoRA). 1990s Japanese PC game art (PC-98): flat colours, dithering, retro anime faces. Runs on Anima 1.2b; if you picked Anima in this menu, it keeps that model.",
    "🖌 Anima Rutkowski": "Style (LoRA). Epic painted fantasy in the manner of Greg Rutkowski: dramatic light, visible brush strokes. Runs on Anima 1.2b; if you picked Anima in this menu, it keeps that model.",
    "🖌 Anima Painterly": "Style (LoRA). Visible brush strokes and impasto, like an oil painting. Runs on Anima 1.2b; if you picked Anima in this menu, it keeps that model.",
    "🖌 Anima Urasawa manga": "Style (LoRA). Black-and-white manga with realistic faces, in the manner of Naoki Urasawa. Runs on Anima 1.2b; if you picked Anima in this menu, it keeps that model.",
    "🖌 klein Watercolor": "Style (LoRA). Soft watercolour: washes, paper texture, light edges. Runs on FLUX.2 klein 4B; if you picked klein 4B in this menu, it keeps that model.",
    "🖌 klein Studio Portrait": "Style (LoRA). Professional studio portrait: realistic skin, soft lighting, correct anatomy. Runs on FLUX.2 klein 4B; if you picked klein 4B in this menu, it keeps that model.",
    "🖌 klein Pixel art": "Style (LoRA). Pixel-art sprites and scenes, like a retro video game. Runs on FLUX.2 klein 4B; if you picked klein 4B in this menu, it keeps that model.",
    "🖌 klein Anime": "Style (LoRA). Clean modern anime look. Runs on FLUX.2 klein 4B; if you picked klein 4B in this menu, it keeps that model.",
    "🖌 klein Fantasy": "Style (LoRA). Painterly fantasy illustration. Runs on FLUX.2 klein 9B; if you picked klein 9B in this menu, it keeps that model.",
    "🖌 klein Tuniques Bleues": "Style (LoRA). Franco-Belgian comic style (clear line, like Les Tuniques Bleues). Runs on FLUX.2 klein 9B; if you picked klein 9B in this menu, it keeps that model.",
    "🖌 Z-Image Vintage Comics": "Style (LoRA). 1950s–60s American comics: halftone dots, bold ink, faded colours. Runs on Z-Image; if you picked Z-Image or BEYOND REALITY in this menu, it keeps that model.",
    "🖌 MOSS Pixel art": "Style (LoRA). 16×16 pixel-art game icons and items. Runs on MOSS-Image; if you picked MOSS in this menu, it keeps that model.",
    "🖌 MOSS Gouache": "Style (LoRA). Gouache painting: matte, opaque colours, illustrated look. Runs on MOSS-Image; if you picked MOSS in this menu, it keeps that model.",
    "🖌 One Obsession Retro": "Style (LoRA). 1990s anime look: cel shading, film grain. Runs on One Obsession; if you picked One Obsession or WAI or Nova Comic in this menu, it keeps that model."
  };
  const DOPPI = {"🏆 Qwen-Image 2.1": ["⭐ Recommended", "🔤 Text, posters, logos", "✏️ Edits & references"], "⭐ Iris-3B Turbo": ["⭐ Recommended", "📷 Photos", "🎨 Art & painting"], "🔤 Mage-Flow": ["⭐ Recommended", "🔤 Text, posters, logos"], "📷 Z-Image": ["⭐ Recommended", "📷 Photos"], "🎨 FLUX.2 klein 9B": ["⭐ Recommended", "🎨 Art & painting"], "🖌 Anima Urasawa manga": ["🌸 Anime & manga", "🗯 Comics"], "📰 ERNIE-Image Turbo": ["🗯 Comics", "🔤 Text, posters, logos"]};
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
    .owx-tip { position: fixed; z-index: 99999; max-width: 22rem; background: #fff; color: #1f1f23; border: 1px solid #d6d6dc;
               border-radius: 0.75rem; padding: 0.6rem 0.75rem; font-size: 0.8125rem; line-height: 1.4;
               box-shadow: 0 6px 20px rgba(0,0,0,.16); pointer-events: none; }`;
  document.head.appendChild(stile);

  let tip = null, aperta = null;
  function chiudi() { if (tip) tip.remove(); tip = null; if (aperta) aperta.classList.remove("owx-su"); aperta = null; }
  function apri(icona, testo) {
    chiudi();
    tip = document.createElement("div");
    tip.className = "owx-tip"; tip.style.whiteSpace = "pre-line";
    tip.textContent = testo;
    document.body.appendChild(tip);
    const r = icona.getBoundingClientRect(), t = tip.getBoundingClientRect();
    let x = r.left - t.width - 8, y = r.top + r.height / 2 - t.height / 2;
    if (x < 8) x = Math.min(window.innerWidth - t.width - 8, r.left);           // telefono: sotto l'icona
    if (x === r.left || x < 8) y = r.bottom + 6;
    y = Math.max(8, Math.min(y, window.innerHeight - t.height - 8));
    tip.style.left = Math.max(8, x) + "px"; tip.style.top = y + "px";
    aperta = icona; icona.classList.add("owx-su");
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
    const gruppi = DOPPI[chiave(nome)];
    if (gruppi) {
      const d = document.createElement("span");
      d.className = "owx-d"; d.textContent = "⧉"; d.title = "Also in other groups: " + gruppi.join(", ");
      div.appendChild(d);
    }
    let testo = DESC[chiave(nome)];
    if (!testo) return;
    if (gruppi) testo += "\nIn " + gruppi.length + " groups: " + gruppi.join(", ") + ".";
    const i = document.createElement("span");
    i.className = "owx-i"; i.textContent = "ⓘ"; i.setAttribute("role", "button"); i.setAttribute("aria-label", "Description");
    for (const ev of ["pointerdown", "mousedown", "pointerup", "mouseup"]) i.addEventListener(ev, (e) => e.stopPropagation());
    i.addEventListener("click", (e) => { e.stopPropagation(); e.preventDefault(); aperta === i ? chiudi() : apri(i, testo); });
    i.addEventListener("pointerenter", (e) => { if (e.pointerType === "mouse") apri(i, testo); });
    i.addEventListener("pointerleave", (e) => { if (e.pointerType === "mouse" && aperta === i) chiudi(); });
    const check = voce.lastElementChild && voce.lastElementChild.tagName === "svg" ? voce.lastElementChild : null;
    voce.insertBefore(i, check);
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

  let attesa = false;
  function cerca() {
    attesa = false;
    try {
      document.querySelectorAll(VOCI + ":not([data-owx])").forEach(sistema);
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
