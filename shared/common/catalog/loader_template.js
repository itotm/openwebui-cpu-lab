/* Open WebUI: script caricato da ogni pagina (/static/loader.js, vuoto di serie), montato da compose.yaml.
   GENERATO da owui/generate_loader.py a partire da questo modello (le tabelle DESCR e DUPLICATES vengono da voices_en.py):
   non modificare owui/loader.js a mano.
   Nei menu a scelta singola (modello di immagini o di video nel menu «+»):
   1. il tempo indicativo in fondo al name («🏆 Qwen-Image 2.1 ✅ - top quality, text · 1m») si vede in grigio e
      più piccolo invece che come text normale;
   2. un ⧉ grigio beside al tempo segna le entries che stanno in più groups: col mouse hovering
      says in quali;
   3. col mouse sulla entry, afterNode un attimo, si apre un box con la descrizione in
      inglese del modello o dello css.
   3b. il box show anche un esempio: una frase
      in italiano («es.: tavola manga in bianco e nero con retini») e, quando c'è, la miniatura fatta con quel modello o
      css (tabella EXAMPLES, da voci_en.EXAMPLES e tests/esempi-immagini). Si apre anche tenendo il mouse sulla entry.
   3c. lo stesso box sulle choices della scelta multipla (la card che lo
      strumento Images apre quando il modello è dubbio): le etichette sono i names del menu senza uso e tempo.
   3c'. nella finestra «✍️ Project style» del Lettering il box show lo css del project (tabella PROJECTS).
   3d. l'list «Image model» è più alto: il menu «+» di Open WebUI 0.14 si stopEvent
      a 21rem con uno css in linea che il suo JS rimette a ogni riposizionamento; qui, finché si vede l'list delle
      immagini, lo si porta fino allo space libero sullo schermo (al massimo 52rem, 60 px liberi sotto).
   4. nel menu «+», beside a «Image», «Default» diventa «Auto»: senza una entry scelta il
      modello lo sceglie lo strumento Images (name nel messaggio, poi tag di picture, poi il predefinito).
   3e. nelle valves degli tools di immagini: «Stile dei projects» diventa una grid di miniature da toccare; sotto
      «Stile» compare la card dello css chosen. Va anche su iPad. Il menu a tendina resta, e riceve la scelta.
   Tocca solo il text mostrato: il name del modello salvato e inviato resta quello intero. Se un aggiornamento
   cambia il menu, lo script non trova niente e non rompe niente. */
(() => {
  const DESCR = /*DESCR*/{};
  const DUPLICATES = /*DUPLICATES*/{};
  const EXAMPLES = /*EXAMPLES*/{};
  const PROJECTS = /*PROJECTS*/{};   // stili della finestra «✍️ Project style» del Lettering (scena, uso, miniatura)
  const MARKS = /*MARKS*/{};   // simbolo -> tooltip (modello dello stile, 🧬 LoRA, 💬 solo istruzioni)
  const MARKS_TAIL = /\s·\s([\p{Extended_Pictographic}\u200d\ufe0f]+)$/u;
  const TIME = /\s·\s((?:\d+m(?:\d{2})?|\d+s)\??)$/;
  const SEL = 'button[role="menuitemradio"]';

  // «📷 Z-Image ✅ - best photos» -> «📷 Z-Image»
  const keyOf = (text) => text.replace(/\s·\s.*$/, '').split(' - ')[0].replace('✅', '').replace(/\s+/g, ' ').trim();

  let box = null;
  function show(anchor, text, es) {
    if (!box) {
      box = document.createElement('div');
      box.className = 'ow-box';
      document.body.appendChild(box);
    }
    box.textContent = '';
    if (es && es.m) {
      const img = document.createElement('img');
      img.className = 'ow-mini';
      img.alt = '';
      img.src = es.m;
      if (!img.complete) img.addEventListener('load', () => { if (box.style.display === 'block') place(anchor); }, { once: true });
      box.appendChild(img);
    }
    if (es && es.e) {
      const e = document.createElement('div');
      e.className = 'ow-example';
      e.textContent = es.e;
      box.appendChild(e);
    }
    if (text) box.appendChild(document.createTextNode(text));
    box.style.display = 'block';
    place(anchor);
  }
  // il riquadro sta sempre tutto a destra del menu (non della voce o della ⓘ, che sono dentro il menu) e non prende il mouse (pointer-events: none
  // nel CSS): prima, quando finiva sopra il menu, il mouse ci entrava, la voce riceveva mouseleave, il riquadro spariva e ricompariva di continuo
  function rightEdge(anchor) {
    const entry = anchor.closest('button') || anchor;
    let rightmost = entry.getBoundingClientRect().right;
    for (let w = entry.parentElement; w && w !== document.body; w = w.parentElement) {
      if (getComputedStyle(w).position !== 'fixed') continue;
      const r = w.getBoundingClientRect();
      if (r.width < window.innerWidth * 0.8) rightmost = Math.max(rightmost, r.right);   // il menu, non lo sfondo di una scheda
      break;
    }
    return rightmost;
  }
  function place(anchor) {
    const r = (anchor.closest('button') || anchor).getBoundingClientRect();
    // con la miniatura il riquadro è largo quanto lo spazio a destra del menu e in altezza,
    // da 360 a 640 px
    const spot = Math.min(640, window.innerWidth - rightEdge(anchor) - 20, Math.round(window.innerHeight * 0.75));
    const w = Math.min(box.querySelector('.ow-mini') ? Math.max(360, spot) : 360, window.innerWidth - 16);
    box.style.maxWidth = w + 'px';
    const boxWidth = Math.min(w, box.offsetWidth || w);
    box.style.left = Math.max(8, Math.min(rightEdge(anchor) + 12, window.innerWidth - boxWidth - 8)) + 'px';
    box.style.top = Math.max(8, Math.min(r.top - 4, window.innerHeight - box.offsetHeight - 8)) + 'px';
  }
  function hide() { if (box) box.style.display = 'none'; }

  function stopEvent(e) { e.stopPropagation(); e.preventDefault(); }

  function arrange(button) {
    const walk = document.createTreeWalker(button, NodeFilter.SHOW_TEXT);
    let nameNode = null;
    for (let t = walk.nextNode(); t; t = walk.nextNode()) {
      const p = t.parentElement;
      if (p && (p.classList.contains('ow-time') || p.classList.contains('ow-duplicate') || p.classList.contains('ow-info')
                || p.closest('.ow-marks'))) continue;
      if (!nameNode && (t.nodeValue || '').trim()) nameNode = t;
      const m = TIME.exec(t.nodeValue || '');
      if (!m) continue;
      t.nodeValue = t.nodeValue.slice(0, m.index);
      let s = t.nextSibling;
      if (!(s && s.nodeType === 1 && s.classList.contains('ow-time'))) {
        s = document.createElement('span');
        s.className = 'ow-time';
        t.parentNode.insertBefore(s, t.nextSibling);
      }
      s.textContent = m[1];
      nameNode = t;
    }
    // 6. i simboli dello stile («Van Gogh · 🌈💬») in uno span, ognuno col suo tooltip
    if (nameNode) {
      const m = MARKS_TAIL.exec(nameNode.nodeValue || '');
      const marks = m ? Array.from(m[1]).filter((c) => MARKS[c]) : [];
      if (marks.length) {
        nameNode.nodeValue = nameNode.nodeValue.slice(0, m.index) + ' · ';
        let s = nameNode.nextSibling;
        if (!(s && s.nodeType === 1 && s.classList.contains('ow-marks'))) {
          s = document.createElement('span');
          s.className = 'ow-marks';
          nameNode.parentNode.insertBefore(s, nameNode.nextSibling);
        }
        s.textContent = '';
        for (const c of marks) {
          const e = document.createElement('span');
          e.textContent = c;
          e.title = MARKS[c];
          s.appendChild(e);
        }
      }
    }
    if (!nameNode || button.dataset.owInfo) return;
    const k = keyOf(nameNode.nodeValue || '');
    const descr = DESCR[k];
    const duplicates = DUPLICATES[k];
    const es = EXAMPLES[k];
    if (!descr && !duplicates && !es) return;
    button.dataset.owInfo = '1';
    const holder = nameNode.parentNode;
    let afterNode = nameNode;   // dopo i simboli e il tempo
    while (afterNode.nextSibling && afterNode.nextSibling.nodeType === 1
           && (afterNode.nextSibling.classList.contains('ow-marks') || afterNode.nextSibling.classList.contains('ow-time'))) afterNode = afterNode.nextSibling;
    if (duplicates) {
      const d = document.createElement('span');
      d.className = 'ow-duplicate';
      d.textContent = '⧉';
      d.title = `In ${duplicates.length} groups: ${duplicates.join(', ')}`;
      holder.insertBefore(d, afterNode.nextSibling);
      afterNode = d;
    }
    if (descr || es) {
      // il riquadro si apre tenendo il mouse sulla voce, dopo un attimo
      const text = (descr || '') + (duplicates ? `\n\nIn ${duplicates.length} groups: ${duplicates.join(', ')}.` : '');
      let delay = null;
      button.addEventListener('mouseenter', () => { delay = setTimeout(() => show(button, text, es), 350); });
      button.addEventListener('mouseleave', () => { clearTimeout(delay); hide(); });
    }
  }

  // 3c. opzioni della scelta multipla (scheda di ask_user): etichetta = nome del menu senza uso e tempo
  function arrangeOption(button) {
    button.dataset.owInfo = '1';
    const caption = button.querySelector(':scope > span.text-xs');
    if (!caption) return;
    const k = keyOf(caption.textContent || '');
    // nella finestra degli stili dei progetti valgono le loro schede
    const section = button.closest('section');
    const project = section && /Project style/.test(section.textContent || '') ? PROJECTS[(caption.textContent || '').trim()] : null;
    if (section && /Project style/.test(section.textContent || '') && !project) return;
    const descr = project ? project.d : DESCR[k];
    const es = project ? { e: project.e, m: project.m } : EXAMPLES[k];
    if (!descr && !es) return;
    // niente ⓘ: il riquadro si apre col mouse sull'opzione
    let delay = null;
    button.addEventListener('mouseenter', () => { delay = setTimeout(() => show(button, descr || '', es), 350); });
    button.addEventListener('mouseleave', () => { clearTimeout(delay); hide(); });
  }

  // 3d. elenco «Image model» più alto
  const raised = new WeakSet();
  function raiseMenu() {
    const g = document.querySelector('[role="group"][aria-label="Image model"]');
    if (!g) return;
    let w = g.parentElement;
    while (w && w !== document.body && w.style.position !== 'fixed') w = w.parentElement;
    if (!w || w === document.body) return;
    const applyHeight = () => {
      if (!w.querySelector('[role="group"][aria-label="Image model"]')) return;
      const r = w.getBoundingClientRect();
      const space = Math.floor(w.style.top === 'auto' ? r.bottom - 8 : window.innerHeight - r.top - 60);
      const v = `min(52rem, ${Math.max(200, space)}px)`;
      for (const e of [w, g.closest('.w-70')])
        if (e && (e.style.getPropertyValue('max-height') !== v || e.style.getPropertyPriority('max-height') !== 'important'))
          e.style.setProperty('max-height', v, 'important');
    };
    applyHeight();
    if (!raised.has(w)) {
      raised.add(w);
      new MutationObserver(applyHeight).observe(w, { attributes: true, attributeFilter: ['style'] });
    }
  }

  // «Default» accanto a «Image» nel menu «+» -> «Auto» (solo il nodo di testo che dice esattamente «Default»
  // dentro una voce di menu che comincia con «Image»)
  function auto() {
    const menu = document.querySelector('[role="menu"]');
    if (!menu) return;
    menu.querySelectorAll('[role="menuitem"], [role="menuitemcheckbox"], button').forEach((el) => {
      const text = (el.textContent || '').trim();
      if (!text.startsWith('Image') || text.length > 60) return;
      const walk = document.createTreeWalker(el, NodeFilter.SHOW_TEXT);
      for (let t = walk.nextNode(); t; t = walk.nextNode()) {
        if ((t.nodeValue || '').trim() === 'Default') t.nodeValue = t.nodeValue.replace('Default', 'Auto');
      }
    });
  }

  // 5. fisarmonica nell'elenco «Image model»: i titoli dei gruppi (uno per connessione) si aprono e chiudono col clic, con il numero di voci
  const GROUP_SEP = ' › ';
  const OPEN_KEY = 'ow-groups-open';
  let openGroups;
  try { openGroups = JSON.parse(localStorage.getItem(OPEN_KEY) || 'null'); } catch (e) { openGroups = null; }
  const firstTime = !Array.isArray(openGroups);
  openGroups = new Set(Array.isArray(openGroups) ? openGroups : []);
  const saveOpen = () => { try { localStorage.setItem(OPEN_KEY, JSON.stringify([...openGroups])); } catch (e) { /* niente */ } };
  let counted = { g: null, rows: 0, n: '' };   // 5b: voci diverse nell'elenco aperto
  let seenGroup = null;   // l'elenco aperto ora: al primo giro si apre il gruppo della voce scelta
  if (!document.getElementById('ow-accordion')) {
    const st = document.createElement('style');
    st.id = 'ow-accordion';
    st.textContent = `
      .ow-hidden { display: none !important; }
      .ow-heading { cursor: pointer; user-select: none; }
      .ow-heading::before { content: '▸ '; display: inline-block; width: 1.1em; opacity: .6; }
      .ow-heading.ow-open::before { content: '▾ '; }
      .ow-heading::after { content: attr(data-ow-count); margin-left: .5em; font-size: .75rem; font-weight: 400; opacity: .5; }
      .w-70 [role="group"] > div.ow-sub { font-size: .875rem; font-weight: 500; border-top: none; margin-top: .1rem;
        padding-top: .25rem; padding-left: 1.4rem; }
      .w-70 [role="group"] > button.ow-entry-sub { padding-left: 2.2rem; }`;
    document.head.appendChild(st);
  }
  function toggleGroup(e) {
    e.preventDefault(); e.stopPropagation();
    const k = e.currentTarget.dataset.owCaption;
    if (openGroups.has(k)) openGroups.delete(k); else openGroups.add(k);
    saveOpen();
    accordion();
  }
  function heading(el, caption) {
    el.dataset.owCaption = caption;
    el.classList.add('ow-heading');
    if (!el.dataset.owClick) { el.dataset.owClick = '1'; el.addEventListener('click', toggleGroup); }
  }
  function accordion() {
    const g = document.querySelector('[role="group"][aria-label="Image model"]');
    if (!g) { seenGroup = null; return; }
    const panel = g.parentElement && g.parentElement.parentElement;
    const searchBox = panel ? panel.querySelector('input') : null;
    const everything = !!(searchBox && searchBox.value.trim());
    const groups = [];
    let cur = null;
    for (const el of [...g.children]) {
      if (el.classList.contains('ow-parent')) continue;
      if (el.matches('button[role="menuitemradio"]')) { if (cur) cur.entries.push(el); continue; }
      if (el.tagName === 'DIV' && el.classList.contains('text-xs')) {
        if (!el.dataset.owCaption) el.dataset.owCaption = (el.textContent || '').trim();
        cur = { el, k: el.dataset.owCaption, entries: [] };
        const i = cur.k.indexOf(GROUP_SEP);
        cur.parentTitle = i > 0 ? cur.k.slice(0, i) : null;
        cur.short = i > 0 ? cur.k.slice(i + GROUP_SEP.length) : cur.k;
        groups.push(cur);
      }
    }
    if (!groups.length) return;
    if (seenGroup !== g) {   // menu appena aperto
      seenGroup = g;
      if (firstTime && !openGroups.size) openGroups.add(groups[0].k);
      const chosen = groups.find((x) => x.entries.some((b) => b.getAttribute('aria-checked') === 'true'));
      if (chosen) { openGroups.add(chosen.k); if (chosen.parentTitle) openGroups.add(chosen.parentTitle); }
    }
    // titoli dei padri (uno prima del primo figlio)
    const parents = new Map();
    for (const x of groups) {
      if (!x.parentTitle) continue;
      let p = parents.get(x.parentTitle);
      if (!p) {
        p = [...g.children].find((el) => el.classList.contains('ow-parent') && el.dataset.owCaption === x.parentTitle);
        if (!p) {
          p = document.createElement('div');
          p.className = x.el.className.replace(/\bow-\S+/g, '').trim() + ' ow-parent';
          p.textContent = x.parentTitle;
        }
        if (x.el.previousElementSibling !== p) g.insertBefore(p, x.el);
        heading(p, x.parentTitle);
        parents.set(x.parentTitle, { el: p, n: 0 });
      }
      parents.get(x.parentTitle).n += x.entries.length;
    }
    // 5b. accanto a
    //     «Image model» Open WebUI scrive il numero delle righe: qui diventa «522 styles», gli stili diversi
    //     (le voci dei modelli, con l'uso dopo « - », non si contano)
    const counter = panel ? panel.querySelector(':scope > button span.text-base-500') : null;
    if (counter && /^\d+( styles)?$/.test(counter.textContent.trim())) {
      const rows = groups.reduce((n, x) => n + x.entries.length, 0);
      if (!everything && (counted.g !== g || counted.rows !== rows)) {
        const names = new Set();
        for (const x of groups) for (const b of x.entries) {
          const walk = document.createTreeWalker(b, NodeFilter.SHOW_TEXT);
          for (let t = walk.nextNode(); t; t = walk.nextNode())
            if ((t.nodeValue || '').trim()) { if (!t.nodeValue.includes(' - ')) names.add(keyOf(t.nodeValue)); break; }
        }
        counted = { g, rows, n: `${names.size} styles` };
      }
      if (counted.n && counter.textContent.trim() !== counted.n) (counter.firstChild || counter).textContent = counted.n;
    }
    for (const el of [...g.children])
      if (el.classList.contains('ow-parent') && !parents.has(el.dataset.owCaption)) el.remove();
    for (const [k, p] of parents) {
      const isOpen = everything || openGroups.has(k);
      p.el.classList.toggle('ow-open', isOpen);
      p.el.dataset.owCount = String(p.n);
    }
    for (const x of groups) {
      heading(x.el, x.k);
      if (x.parentTitle) {
        x.el.classList.add('ow-sub');
        for (const t of x.el.childNodes)   // nel titolo del figlio solo la parte dopo « › »
          if (t.nodeType === 3 && t.nodeValue.trim() === x.k) t.nodeValue = x.short;
      }
      const isVisible = everything || !x.parentTitle || openGroups.has(x.parentTitle);
      const isOpen = everything || (isVisible && openGroups.has(x.k));
      x.el.classList.toggle('ow-hidden', !isVisible);
      x.el.classList.toggle('ow-open', isOpen);
      x.el.dataset.owCount = String(x.entries.length);
      for (const b of x.entries) {
        b.classList.toggle('ow-hidden', !isOpen);
        b.classList.toggle('ow-entry-sub', !!x.parentTitle);
      }
    }
  }

  // 3e. valvole: il menu è un <select> del browser (sulle sue voci non si può aprire niente) con aria-label = titolo della valvola
  if (!document.getElementById('ow-valves')) {
    const st = document.createElement('style');
    st.id = 'ow-valves';
    st.textContent = `
      .ow-card { display: flex; gap: .75rem; align-items: flex-start; margin-top: .5rem; font-size: .75rem; line-height: 1.35; }
      .ow-card img { width: 11rem; max-width: 45%; height: auto; border-radius: .4rem; flex: none; }
      .ow-card b { display: block; margin-bottom: .2rem; }
      .ow-card span { white-space: pre-line; opacity: .8; }
      .ow-card em { display: block; margin-top: .35rem; font-style: normal; font-weight: 600; color: #b45309; }
      .dark .ow-card em { color: #fbbf24; }
      .ow-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(7.5rem, 1fr)); gap: .5rem; margin-top: .5rem; }
      .ow-grid button { display: flex; flex-direction: column; gap: .25rem; padding: .25rem; border-radius: .5rem; border: 2px solid transparent;
        text-align: left; font-size: .7rem; line-height: 1.2; cursor: pointer; background: rgba(128, 128, 128, .12); }
      .ow-grid button[aria-pressed="true"] { border-color: #3b82f6; }
      .ow-grid button.ow-text { justify-content: center; text-align: center; min-height: 3rem; }
      .ow-grid img { width: 100%; aspect-ratio: 4 / 3; object-fit: cover; border-radius: .3rem; }`;
    document.head.appendChild(st);
  }
  const styleCard = (v) => PROJECTS[v] || (DESCR[keyOf(v)] || EXAMPLES[keyOf(v)] ? { d: DESCR[keyOf(v)], ...EXAMPLES[keyOf(v)] } : null);
  function newEl(tag, cls, text) {
    const e = document.createElement(tag);
    if (cls) e.className = cls;
    if (text) e.textContent = text;
    return e;
  }
  function picture(src) {
    const i = newEl('img');
    i.alt = ''; i.loading = 'lazy'; i.src = src;
    return i;
  }
  // il menu si riconosce dalle voci, non dal titolo (nel pannello laterale non c'è); Open WebUI lo riusa passando da uno
  // strumento all'altro: se le voci cambiano (firma) griglia e scheda si rifanno
  const valves = new Map();   // select -> { firma, scheda, griglia, visto }
  const known = new WeakMap();   // select senza stili -> firma, per non ricontrollarli
  const signature = (sel) => { const o = sel.options; return `${o.length}|${o.length ? `${o[0].value}|${o[Math.min(2, o.length - 1)].value}|${o[o.length - 1].value}` : ''}`; };
  function removeValve(sel) {
    const v = valves.get(sel);
    if (v) for (const e of [v.grid, v.card]) if (e) e.remove();
    valves.delete(sel);
  }
  function build(sel, f) {
    const entries = [...sel.options].map((o) => o.value);
    const projects = entries.filter((x) => PROJECTS[x]).length > 5 && entries.length < 60;
    if (!projects && entries.filter(styleCard).length < Math.max(6, entries.length / 2)) { known.set(sel, f); return null; }
    const v = { signature: f, card: newEl('div', 'ow-card'), grid: null, seen: null };
    if (projects) {
      v.grid = newEl('div', 'ow-grid');
      for (const x of entries) {
        const s = styleCard(x);
        const b = newEl('button', s && s.m ? '' : 'ow-text');
        b.type = 'button';
        b.dataset.wanted = x;
        if (s && s.m) b.appendChild(picture(s.m));
        b.appendChild(newEl('span', '', x.split(' · ')[0]));
        b.addEventListener('click', () => {
          sel.value = x;
          sel.dispatchEvent(new Event('change', { bubbles: true }));   // come una scelta dal menu: la riceve Open WebUI
          arrangeValve(sel);
        });
        v.grid.appendChild(b);
      }
    }
    valves.set(sel, v);
    return v;
  }
  function arrangeValve(sel) {
    const f = signature(sel);
    let v = valves.get(sel);
    if (v && v.signature !== f) { removeValve(sel); v = null; }
    if (!v) {
      if (known.get(sel) === f) return;
      v = build(sel, f);
      if (!v) return;
    }
    let afterNode = sel;
    for (const e of [v.grid, v.card]) {
      if (!e) continue;
      if (afterNode.nextSibling !== e) afterNode.after(e);
      afterNode = e;
    }
    // «🖌 Stile» non conta nei progetti se «📐 Stile dei progetti» ha uno stile scelto: lo si dice nella scheda
    const p = v.grid ? null : [...valves].find(([s, w]) => w.grid && s.isConnected && PROJECTS[s.value]);
    const current = `${sel.value}|${p ? p[0].value : ''}`;
    if (v.seen === current) return;
    v.seen = current;
    if (v.grid) for (const b of v.grid.children) b.setAttribute('aria-pressed', String(b.dataset.wanted === sel.value));
    v.card.textContent = '';
    const s = styleCard(sel.value);
    v.card.style.display = s ? '' : 'none';
    if (!s) return;
    if (s.m) v.card.appendChild(picture(s.m));
    const text = newEl('div');
    if (s.e) text.appendChild(newEl('b', '', s.e));
    if (s.d) text.appendChild(newEl('span', '', s.d));
    if (p) text.appendChild(newEl('em', '', `⟦!page.not_used_projects_there⟧${p[0].value}⟦!page.applies_use_there_too_set_project⟧`));
    v.card.appendChild(text);
  }
  function allValves() {
    try {
      for (const sel of [...valves.keys()]) if (!sel.isConnected) removeValve(sel);
      document.querySelectorAll('select').forEach(arrangeValve);
    } catch (e) { console.warn('loader.js (valvole):', e); }
  }
  document.addEventListener('change', () => { if (valves.size) allValves(); });   // subito dopo una scelta
  setInterval(() => { if (valves.size) allValves(); }, 400);   // il valore può cambiare senza che cambi la pagina

  let scheduled = false;
  function walk() {
    scheduled = false;
    allValves();
    try {
      auto();
      accordion();
      raiseMenu();
      const entries = document.querySelectorAll(SEL);
      entries.forEach(arrange);
      const choices = document.querySelectorAll('section button.group.w-full:not([data-ow-info])');
      choices.forEach(arrangeOption);
      if (!entries.length && !document.querySelector('section button.group.w-full')) hide();
    } catch (e) { console.warn('loader.js (menu immagini):', e); }
  }
  new MutationObserver(() => {
    if (!scheduled) { scheduled = true; requestAnimationFrame(walk); }
  }).observe(document.documentElement, { childList: true, subtree: true, characterData: true });
})();

// 3. Settings → Audio, «Set Voice»: Open WebUI 0.14 mostra una casella di testo con suggerimenti (datalist), che con una voce già scritta non mostra
// l'elenco
(() => {
  "use strict";
  const FIELD = 'input[list*="voice" i]';
  const SEP = " · ";

  function choices(dl) {
    return [...dl.querySelectorAll("option")].map((o) => ({ id: o.value, name: (o.textContent || o.value).trim() }))
      .filter((v) => v.id);
  }

  function fillSelect(sel, entries, wanted) {
    sel.textContent = "";
    const groups = new Map();
    for (const v of entries) {
      const i = v.name.indexOf(SEP);
      const g = i > 0 ? v.name.slice(0, i) : "";
      if (!groups.has(g)) groups.set(g, []);
      groups.get(g).push(v);   // il nome intero («Kokoro · Sara»): a tendina chiusa si vede anche il motore
    }
    const inGroups = groups.size > 1 || !groups.has("");
    for (const [g, list] of groups) {
      const cont = inGroups && g ? Object.assign(document.createElement("optgroup"), { label: g }) : sel;
      for (const v of list) cont.appendChild(Object.assign(document.createElement("option"), { value: v.id, textContent: v.name }));
      if (cont !== sel) sel.appendChild(cont);
    }
    if (wanted && !entries.some((v) => v.id === wanted))   // voce scritta a mano che non è nell'elenco: resta visibile
      sel.prepend(Object.assign(document.createElement("option"), { value: wanted, textContent: wanted }));
    if (!wanted) sel.prepend(Object.assign(document.createElement("option"), { value: "", textContent: "—" }));
    sel.value = wanted;
  }

  function arrange(field) {
    const dl = field.list;
    if (!dl) return;
    let sel = field._owxSel;
    if (!sel) {
      sel = document.createElement("select");
      sel.className = field.className;
      sel.setAttribute("aria-label", field.getAttribute("aria-label") || "Voice");
      sel.addEventListener("change", () => {
        field.value = sel.value;
        field.dispatchEvent(new Event("input", { bubbles: true }));   // bind:value di Svelte ascolta «input»
        field.dispatchEvent(new Event("change", { bubbles: true }));
      });
      field.after(sel);
      field.style.display = "none";
      field._owxSel = sel;
    }
    const entries = choices(dl);
    const signature = JSON.stringify(entries) + "\n" + field.value;
    if (sel._owxSignature === signature) return;
    sel._owxSignature = signature;
    if (!entries.length) { sel.style.display = "none"; field.style.display = ""; return; }   // elenco non ancora arrivato
    sel.style.display = ""; field.style.display = "none";
    fillSelect(sel, entries, field.value);
  }

  function search() {
    try { document.querySelectorAll(FIELD).forEach(arrange); } catch (e) { console.warn("loader.js (voce):", e); }
  }
  let delay = false;
  new MutationObserver(() => { if (!delay) { delay = true; setTimeout(() => { delay = false; search(); }, 50); } })
    .observe(document.documentElement, { childList: true, subtree: true });
  setInterval(() => { if (document.querySelector(FIELD)) search(); }, 700);   // Svelte cambia .value senza mutazioni
})();

/* Segno delle valvole: è indipendente dal resto del loader. */
// 6. accanto al «+» della casella un'etichetta arancione con le icone degli strumenti che hanno preferenze (valvole utente) diverse dal predefinito:
// «⚙️ 🎨🔤»
(() => {
  const ID = 'ow-mark-valves';
  let changed = [];          // [{ nome, icona, voci: [[titolo, valore]] }]
  let loaded = false, inProgress = false, latest = 0, attempts = 0;
  const clean = (x) => String(x ?? '').replace('⭐', '').split('·')[0].trim();
  // come negli strumenti: conta il testo prima di «·»; vuoto e «predefinit…» sono il predefinito
  const isDefault = (val, base) => val === null || val === undefined || val === '' || JSON.stringify(val) === JSON.stringify(base)
    || (typeof val === 'string' && (/^predefinit/i.test(clean(val)) || clean(val) === clean(base)));
  const ask = async (p) => {
    const r = await fetch('/api/v1/tools/' + p, { credentials: 'same-origin', cache: 'no-store' });
    if (!r.ok) throw new Error(String(r.status));
    return r.json();
  };
  async function loadValves() {
    if (inProgress) return;
    inProgress = true; latest = Date.now();
    try {
      const tools = (await ask('')).filter((t) => t.has_user_valves);
      const fresh = await Promise.all(tools.map(async (t) => {
        const id = 'id/' + encodeURIComponent(t.id) + '/valves/user';
        const [val, spec] = await Promise.all([ask(id), ask(id + '/spec')]);
        const fields = (spec && spec.properties) || {};
        const entries = Object.keys(fields).filter((k) => val && k in val && !isDefault(val[k], fields[k].default))
          .map((k) => [fields[k].title || k, clean(val[k])]);
        const m = /^(\p{Extended_Pictographic}[\ufe0f\u200d\p{Extended_Pictographic}]*)\s*(.*)$/u.exec(t.name) || [0, '🔧', t.name];
        return { icon: m[1], name: m[2].replace(/\s*\(.*$/, '').trim(), entries };
      }));
      changed = fresh.filter((x) => x.entries.length).sort((a, b) => a.name.localeCompare(b.name));
      loaded = true; attempts = 0;
    } catch (e) {
      attempts += 1;   // sessione non pronta o da rinnovare: si riprova più tardi
    } finally { inProgress = false; }
    draw();
  }

  const el = (tag, css, text) => {
    const e = document.createElement(tag);
    if (css) e.style.cssText = css;
    if (text) e.textContent = text;
    return e;
  };
  let panel = null;
  function closePanel() { if (panel) { panel.remove(); panel = null; } }
  function openPanel(anchor) {
    if (panel) return closePanel();
    const isDark = document.documentElement.classList.contains('dark');
    panel = el('div', 'position:fixed;z-index:99999;max-width:min(26rem,calc(100vw - 16px));max-height:60vh;overflow:auto;padding:.7rem .85rem;'
      + 'border-radius:.75rem;font-size:.8125rem;line-height:1.4;box-shadow:0 4px 16px rgb(0 0 0/.25);border:1px solid rgb(128 128 128/.3);'
      + (isDark ? 'background:#2a2a30;color:#eee' : 'background:#fff;color:#1f1f23'));
    panel.setAttribute('role', 'dialog');
    panel.appendChild(el('div', 'font-weight:600;margin-bottom:.35rem', '⟦!page.valves_changed_default⟧'));
    for (const t of changed) {
      panel.appendChild(el('div', 'font-weight:600;margin-top:.45rem', `${t.icon} ${t.name}`));
      for (const [k, v] of t.entries) panel.appendChild(el('div', 'opacity:.85;padding-left:1.4rem', `${k}: ${v}`));
    }
    panel.appendChild(el('div', 'opacity:.6;margin-top:.55rem', '⟦!page.they_changed_tools_sliders_next_tool⟧'));
    document.body.appendChild(panel);
    const r = anchor.getBoundingClientRect();
    panel.style.left = Math.max(8, Math.min(r.left, innerWidth - panel.offsetWidth - 8)) + 'px';
    panel.style.top = Math.max(8, r.top - panel.offsetHeight - 8) + 'px';
  }
  addEventListener('pointerdown', (e) => { if (panel && !panel.contains(e.target) && !(e.target.closest && e.target.closest('#' + ID))) closePanel(); }, true);
  addEventListener('keydown', (e) => { if (e.key === 'Escape') closePanel(); });

  function draw() {
    try {
      const plus = document.getElementById('input-menu-button');
      let badge = document.getElementById(ID);
      if (!plus || !changed.length) { if (badge) badge.remove(); closePanel(); }
      else {
        const row = plus.closest('div.self-end') || plus.parentElement;
        const text = '⚙️ ' + changed.map((t) => t.icon).join('');
        if (badge && badge.parentElement !== row) { badge.remove(); badge = null; }
        if (!badge) {
          badge = el('button', 'display:inline-flex;align-items:center;white-space:nowrap;flex:none;height:1.6rem;padding:0 .5rem;margin-inline-end:.25rem;'
            + 'border-radius:999px;font-size:.8rem;cursor:pointer;background:rgb(245 158 11/.18);border:1px solid rgb(245 158 11/.65)');
          badge.id = ID; badge.type = 'button';
          badge.addEventListener('click', (e) => { e.preventDefault(); e.stopPropagation(); openPanel(badge); });
          row.appendChild(badge);
        }
        if (badge.textContent !== text) badge.textContent = text;
        const name = '⟦!page.valves_changed_default⟧: ' + changed.map((t) => t.name).join(', ');
        if (badge.title !== name) { badge.title = name; badge.setAttribute('aria-label', name); }
      }
      // le voci del menu «+»: gli strumenti («🔤 Lettering (sd.cpp)»), gli interruttori («Lettering») e il pulsante «Image»
      document.querySelectorAll('button[role="menuitemcheckbox"]').forEach((b) => {
        const old = b.querySelector('.ow-valve');
        const name = [...b.querySelectorAll('div.truncate')].map((d) => d.firstChild && d.firstChild.nodeValue || d.textContent).pop() || b.textContent;
        const n = name.replace('⚙️', '').replace(/^[^\p{L}]+/u, '').replace(/\s*\(.*$/, '').trim();
        const t = n && changed.find((x) => x.name === n || x.name === n + 's');
        if (!t) { if (old) old.remove(); return; }
        const says = t.entries.map(([k, v]) => `${k}: ${v}`).join('\n');
        if (old) { if (old.title !== says) old.title = says; return; }
        const s = el('span', 'flex:none;padding:0 .3rem;border-radius:999px;font-size:.7rem;background:rgb(245 158 11/.25)', '⚙️');
        s.className = 'ow-valve'; s.title = says;
        (b.querySelector('div.flex') || b).appendChild(s);
      });
    } catch (e) { console.warn('loader.js (segno delle valvole):', e); }
  }

  let scheduled = false;
  new MutationObserver(() => { if (!scheduled) { scheduled = true; setTimeout(() => { scheduled = false; walk(); }, 80); } })
    .observe(document.documentElement, { childList: true, subtree: true });
  function walk() {
    if (!loaded && document.getElementById('input-menu-button') && Date.now() - latest > Math.min(60, 3 * 2 ** attempts) * 1000) loadValves();
    draw();
  }
  setInterval(() => { if (!loaded) walk(); }, 3000);
  // si rilegge dopo un salvataggio e quando si torna sulla pagina (valvole cambiate da un altro dispositivo)
  const real = window.fetch;
  window.fetch = function (...a) {
    const p = real.apply(this, a);
    try {
      const url = String((a[0] && a[0].url) || a[0]);
      if (/\/tools\/id\/[^/]+\/valves\/user\/update/.test(url)) p.then((r) => { if (r.ok) setTimeout(loadValves, 100); }, () => {});
    } catch (e) { /* la richiesta della pagina non si tocca */ }
    return p;
  };
  document.addEventListener('visibilitychange', () => { if (!document.hidden && loaded && Date.now() - latest > 15000) loadValves(); });
})();

/* Barra di stato: è indipendente dal resto del loader. */
// 5. barra di stato dell'AI locale (ai_status.py, servizio utente ai-status → /static/status/status.json): per ogni modello la memoria vera del processo,
// dove c'è, accanto ai GiB prenotati nel router capacity
(() => {
  const STATUS_URL = '/static/status/status.json';
  const GIB = 2 ** 30;
  const g = (b) => (b / GIB).toFixed(b >= 10 * GIB ? 0 : 1);
  const mem = (b) => b < GIB ? `${Math.round(b / 2 ** 20)} MiB` : `${g(b)} GiB`;
  const short = (name) => name.split(' · ')[0].replace(/\s*\(.*?\)\s*/g, ' ').replace(/\s+/g, ' ').trim();
  const mmss = (s) => s == null ? '' : `${Math.floor(s / 60)}:${String(s % 60).padStart(2, '0')}`;
  const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
  let bar = null, panel = null, isOpen = false, latest = null, timer = null, narrow = false, tip = null, hovering = false;

  function css() {
    const s = document.createElement('style');
    s.textContent = `
#owx-status{position:fixed;right:8px;bottom:8px;z-index:45;width:26px;height:26px;padding:0;border:0;border-radius:50%;cursor:pointer;
  display:flex;align-items:center;justify-content:center;background:transparent;color:#666;opacity:.55;transition:opacity .2s}
#owx-status svg{width:19px;height:19px;display:block}
#owx-status::before{content:'';position:absolute;inset:-7px}   /* bersaglio più grande per il dito */
#owx-status:hover,#owx-status:focus-visible,#owx-status.owx-open{opacity:1}
#owx-status[data-notice]{opacity:.9}
#owx-status[data-notice]::after{content:'';position:absolute;top:2px;right:2px;width:8px;height:8px;border-radius:50%;background:#f59e0b}
#owx-status[data-notice=fault]::after{background:#dc2626}
#owx-status.owx-old{opacity:.3}
@media (min-width:701px){body:has(.absolute.end-3.bottom-3 button) #owx-status{bottom:48px}}   /* sopra il pulsante «Edit Home» dei widget */
html.dark #owx-status{color:#bbb}
#owx-status-t{position:fixed;z-index:46;pointer-events:none;font:500 13px/1.45 ui-sans-serif,system-ui,sans-serif;
  display:grid;grid-template-columns:auto auto;column-gap:10px;padding:5px 10px;border-radius:9px;white-space:nowrap;max-width:min(280px,80vw);
  background:rgba(250,250,250,.97);color:#444;border:1px solid rgba(0,0,0,.08);box-shadow:0 2px 10px rgba(0,0,0,.14)}
html.dark #owx-status-t{background:rgba(38,38,38,.97);color:#ccc;border-color:rgba(255,255,255,.1)}
#owx-status-t .owx-e{opacity:.6}
#owx-status-t .owx-v{text-align:right;font-variant-numeric:tabular-nums}
#owx-status-t .owx-r{grid-column:1/-1;overflow:hidden;text-overflow:ellipsis}
#owx-status-t .owx-v+.owx-r{margin-top:2px}
#owx-status-t .owx-warn{font-weight:600}
#owx-status-p{position:fixed;right:8px;z-index:46;font:14px/1.45 ui-sans-serif,system-ui,sans-serif;
  padding:10px 12px;border-radius:12px;min-width:380px;max-width:min(640px,92vw);max-height:70vh;overflow:auto;
  background:rgba(250,250,250,.97);color:#333;border:1px solid rgba(0,0,0,.1);box-shadow:0 6px 24px rgba(0,0,0,.15)}
html.dark #owx-status-p{background:rgba(30,30,30,.97);color:#ddd;border-color:rgba(255,255,255,.1)}
#owx-status-p h4{margin:8px 0 3px;font-size:12.5px;font-weight:600;text-transform:uppercase;letter-spacing:.04em;opacity:.6}
#owx-status-p h4:first-child{margin-top:0}
#owx-status-p table{border-collapse:collapse;width:100%}
#owx-status-p td{padding:1px 6px 1px 0;vertical-align:top}
#owx-status-p td.n{text-align:right;font-variant-numeric:tabular-nums;white-space:nowrap}
#owx-status-p .grey{opacity:.55}
#owx-status-p .notice{color:#a16207;font-weight:600}
@media (max-width:700px){#owx-status{bottom:auto;top:56px;right:4px}
#owx-status-p{min-width:0;width:calc(100vw - 16px);max-width:none;right:8px;font-size:12.5px;padding:8px 10px}}`;
    document.head.appendChild(s);
  }

  // contatori uno sopra l'altro nell'angolo
  // (coda unica: un lavoro pesante per volta) chi aspetta, con i nomi dei modelli quando si conoscono
  const queued = (d) => ((d.queue || {}).waiting || []).length;
  function barHtml(d) {
    const pc = d.pc;
    const row = (e, v, cl = '') => `<span class="owx-e ${cl}">${e}</span><span class="owx-v ${cl}">${v}</span>`;
    const wholeRow = (text, cl = '') => `<span class="owx-r ${cl}">${text}</span>`;
    const r = [];
    // niente avviso «modelli insieme»
    r.push(row('RAM', `${g(pc.ram_used)}/${g(pc.ram_total)} GiB`));
    if (pc.ai_ram != null && pc.ai_ceiling) r.push(row('ai', `${g(pc.ai_ram)}/${g(pc.ai_ceiling)} GiB`));
    r.push(row('CPU', `${Math.round(pc.cpu)}%`));
    // la temperatura resta solo nel dettaglio
    for (const m of d.models || [])
      r.push(wholeRow(esc(short(m.name)) + (m.requests ? ' ✍️' : m.status !== 'ready' ? ' ⏳' : '')));
    if (!(d.models || []).length) r.push(wholeRow('⟦!page.no_model⟧', 'owx-e'));
    if (queued(d)) r.push(wholeRow(`⏸ ${queued(d)} ⟦!page.queued⟧`, 'owx-warn'));
    if (!d.connected) r.push(wholeRow('⟦!page.llama_swap_does_not_answer⟧', 'owx-warn'));
    return r.join('');
  }

  // se accanto alla colonna della chat non c'è posto, l'icona va nello spazio vuoto dell'intestazione
  function chatColumn() {   // la colonna della chat, se ci sono messaggi (sul telefono la barra ha già il suo posto)
    if (innerWidth <= 700) return null;
    const m = document.querySelectorAll('#messages-container .message-listitem');
    const c = m.length ? m[m.length - 1].getBoundingClientRect() : null;
    return c && c.width ? c : null;
  }

  function spot() {
    if (!bar || bar.style.display === 'none') return;
    const c = chatColumn(), current = !!c && innerWidth - 8 - bar.offsetWidth < c.right - 8;   // 8: il margine della casella
    narrow = current;
    if (!narrow) { bar.style.top = bar.style.right = bar.style.bottom = ''; return; }
    const w = bar.offsetWidth, h = bar.offsetHeight;
    const nav = [...document.querySelectorAll('nav')].map((n) => [n, n.getBoundingClientRect()])
      .find(([, r]) => r.height > 0 && r.height < 90 && r.top < 60 && r.left <= c.left + 1 && r.right >= c.right - 1);
    let top = 52, right = 8;
    if (nav) {
      const [n, r] = nav, pieces = [];
      for (const e of n.querySelectorAll('*')) {
        let q;
        if (e.matches('button,a,svg,img,input')) q = e.getBoundingClientRect();
        else if (!e.children.length && e.textContent.trim()) { const x = document.createRange(); x.selectNodeContents(e); q = x.getBoundingClientRect(); const y = e.getBoundingClientRect(); q = { left: Math.max(q.left, y.left), right: Math.min(q.right, y.right) }; }
        if (q && q.right > q.left) pieces.push([q.left, q.right]);
      }
      pieces.push([r.right, r.right + 1]); pieces.sort((a, b) => a[0] - b[0]);
      let endX = r.left, found = false;
      for (const [a, b] of pieces) {
        if (a - endX >= w + 20) { right = innerWidth - a + 10; found = true; }   // resta l'ultimo spazio buono, il più a destra
        endX = Math.max(endX, b);
      }
      top = found ? r.top + (r.height - h) / 2 : r.bottom + 2;
    }
    bar.style.bottom = 'auto'; bar.style.top = `${Math.round(top)}px`; bar.style.right = `${Math.round(right)}px`;
  }

  function panelText(d) {
    const pc = d.pc;
    const rows = [];
    rows.push('<h4>PC</h4><table>');
    rows.push(`<tr><td>RAM</td><td class="n">${g(pc.ram_used)} / ${g(pc.ram_total)} GiB</td></tr>`);
    if (pc.ai_ram != null && pc.ai_ceiling) rows.push(`<tr><td>⟦!page.container_ai_limit⟧</td><td class="n">${g(pc.ai_ram)} / ${g(pc.ai_ceiling)} GiB</td></tr>`);
    if (pc.swap_used > 0) rows.push(`<tr><td>Swap</td><td class="n">${g(pc.swap_used)} GiB</td></tr>`);
    rows.push(`<tr><td>CPU</td><td class="n">${pc.cpu.toFixed(0)}% ⟦!page.of⟧ ${pc.cpu_n} · ⟦!page.carico⟧ ${pc.load_average.join(' / ')}</td></tr>`);
    if (pc.temp != null) rows.push(`<tr><td>⟦!page.cpu_temperature⟧</td><td class="n">${pc.temp} °C</td></tr>`);
    rows.push('</table>');
    const [used, ceiling] = d.pool_ram || [0, 0];
    const real = d.ram_models ? `${g(d.ram_models)} ⟦!page.gib_memory⟧` : '';
    rows.push(`<h4>⟦!page.models⟧${ceiling ? ` · ${used}/${ceiling} ⟦!page.gib_reserved⟧` : ''}${real ? ` · ${real}` : ''}</h4>`);
    if (!d.connected) rows.push('<div class="notice">⟦!page.llama_swap_does_not_answer⟧</div>');
    if ((d.models || []).length) {
      rows.push('<table>');
      for (const m of d.models) {
        const status = m.requests ? `⟦!page.working⟧${m.requests > 1 ? ` (${m.requests})` : ''}`
          : m.status === 'ready' ? (m.closes_in_s != null ? `⟦!page.idle_closes⟧ ${mmss(m.closes_in_s)}` : '⟦!page.stopped⟧')
          : m.status === 'starting' ? '⏳ ⟦!page.model_loading⟧' : m.status === 'stopping' ? '⟦!page.model_closing⟧' : esc(m.status);
        const gib = m.ram ? mem(m.ram) + (m.ram_gib ? ` ⟦!page.of⟧ ${m.ram_gib}` : '') : (m.ram_gib ? m.ram_gib + ' GiB' : '');
        rows.push(`<tr><td>${esc(short(m.name))}</td><td>${status}</td><td class="n grey">${m.cpu >= 50 ? `${(m.cpu / 100).toFixed(m.cpu < 1000 ? 1 : 0)} core · ` : ''}${gib}</td></tr>`);
      }
      rows.push('</table>');
    } else rows.push('<div class="grey">⟦!page.no_model_loaded⟧</div>');
    rows.push('<h4>Container</h4><table>');
    for (const c of d.container || [])
      rows.push(`<tr><td>${esc(c.name)}</td><td class="n">${c.cpu == null ? '' : c.cpu.toFixed(1) + '%'}</td><td class="n">${mem(c.ram)}</td></tr>`);
    rows.push('</table>');
    if (d.queue && (d.queue.running || queued(d))) {
      const row = (x, k) => `<tr><td>${k}</td><td>${esc(x.model)}</td><td class="n">${mmss(x.seconds)}</td></tr>`;
      rows.push('<h4>⟦!page.queue⟧</h4><table>', d.queue.running ? row(d.queue.running, '⟦!page.works⟧') : '', ...d.queue.waiting.map((x, i) => row(x, `${i + 1}⟦!page.queue_2⟧`)), '</table>');
    }
    const age = Math.max(0, Math.round(Date.now() / 1000 - d.t));
    rows.push(`<div class="grey" style="margin-top:6px">⟦!page.aggiornato⟧ ${age < 5 ? '⟦!page.now⟧' : `${age} ⟦!page.s_ago⟧`} · ⟦!page.cpu_containers_whole_pc⟧</div>`);
    return rows.join('');
  }

  // tooltip e dettaglio si aprono sopra l'icona (sotto, se l'icona sta in alto) e restano dentro la finestra
  function beside(e) {
    const b = bar.getBoundingClientRect();
    if (b.top > innerHeight / 2) { e.style.top = 'auto'; e.style.bottom = `${innerHeight - b.top + 6}px`; }
    else { e.style.bottom = 'auto'; e.style.top = `${b.bottom + 6}px`; }
    e.style.right = `${Math.max(8, Math.min(innerWidth - b.right, innerWidth - e.offsetWidth - 8))}px`;
  }

  function box(e, id, html) {
    if (!e) { e = document.createElement('div'); e.id = id; document.body.appendChild(e); }
    if (e.dataset.html !== html) { e.innerHTML = html; e.dataset.html = html; }
    e.style.display = '';
    beside(e);
    return e;
  }

  function draw() {
    if (!latest) return;
    if (!bar) {
      css();
      bar = document.createElement('button');
      bar.type = 'button';
      bar.id = 'owx-status';
      bar.setAttribute('aria-label', '⟦!page.local_ai_status⟧');
      bar.innerHTML = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" aria-hidden="true">'
        + '<circle cx="12" cy="12" r="9.5"/><path d="M12 11v5.5"/><path d="M12 7.5h.01" stroke-width="2.4"/></svg>';
      // solo mouse (o trackpad): col dito il tocco apre subito il dettaglio
      bar.addEventListener('pointerenter', (e) => { if (e.pointerType === 'mouse') { hovering = true; draw(); } });
      bar.addEventListener('pointerleave', () => { hovering = false; draw(); });
      bar.addEventListener('focus', () => { if (bar.matches(':focus-visible')) { hovering = true; draw(); } });
      bar.addEventListener('blur', () => { hovering = false; draw(); });
      bar.addEventListener('click', () => { isOpen = !isOpen; if (!isOpen) hovering = false; draw(); });
      document.body.appendChild(bar);
      document.addEventListener('click', (e) => {
        if (isOpen && panel && !panel.contains(e.target) && !bar.contains(e.target)) { isOpen = false; draw(); }
      });
      document.addEventListener('keydown', (e) => { if (e.key === 'Escape' && (isOpen || hovering)) { isOpen = hovering = false; draw(); } });
    }
    const old = Date.now() / 1000 - latest.t > 30;
    const notice = old ? '' : !latest.connected ? 'fault' : queued(latest) ? 'queue' : '';
    if (notice) bar.dataset.notice = notice; else delete bar.dataset.notice;
    bar.classList.toggle('owx-old', old);
    bar.classList.toggle('owx-open', isOpen);
    bar.setAttribute('aria-expanded', String(isOpen));
    spot();
    if (hovering && !isOpen) tip = box(tip, 'owx-status-t', old ? '<span class="owx-r">⟦!page.ai_status_not_updated⟧</span>' : barHtml(latest));
    else if (tip) tip.style.display = 'none';
    if (isOpen) panel = box(panel, 'owx-status-p', panelText(latest));
    else if (panel) panel.style.display = 'none';
  }

  async function readStatus() {
    if (document.visibilityState !== 'visible') return;
    if (location.pathname.startsWith('/auth')) { if (bar) bar.style.display = 'none'; if (panel) panel.style.display = 'none'; if (tip) tip.style.display = 'none'; return; }   // non prima del login
    if (bar) bar.style.display = '';
    try {
      const r = await fetch(`${STATUS_URL}?${Date.now()}`, { cache: 'no-store' });
      if (r.ok) latest = await r.json();
    } catch (e) { /* servizio fermo: l'icona diventa più chiara */ }
    if (document.body) draw();
  }
  const begin = () => { if (!timer) { readStatus(); timer = setInterval(readStatus, 5000); setInterval(() => { if (document.visibilityState === 'visible') spot(); }, 400); addEventListener('resize', spot); } };
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', begin); else begin();
  document.addEventListener('visibilitychange', () => { if (document.visibilityState === 'visible') readStatus(); });
})();
