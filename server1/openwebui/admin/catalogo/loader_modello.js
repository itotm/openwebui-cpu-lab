/* Template of loader.js (the script Open WebUI loads in every page): genera_loader.py fills the DESCR, DOPPI, ESEMPI and
   SEGNI tables from catalogo_immagini.py and writes loader.js, which is not edited by hand.
   In the single-choice menus (image model in the "+" menu):
   1. the time at the end of the name ("🌈 FLUX.3 klein ✅ - art styles, lettering · 1m") is shown grey and smaller instead
      of as plain text;
   2. a grey ⧉ beside the time marks the entries that are in more than one group: hovering it says which;
   3. hovering an entry opens, after a moment, a box with the description of the model or style, an Italian example
      sentence and, where there is one, a thumbnail made with that model or style (/static/esempi), up to 504 px wide;
      the last line gives base model, LoRA or prompt only, and largest size in megapixels; the same box appears on the
      options of the multiple choice that the Images tool opens when the model is unclear;
   4. the symbols in a style name ("Van Gogh · 🧱🧬") have their own tooltip: base model, LoRA or prompt only;
   5. the "Image model" list grows to the free space on the screen;
   6. next to "Image", "Default" becomes "Auto": with no entry chosen the Images tool picks the model;
   7. accordion: each group heading opens and closes with a click (▸/▾ and the number of entries); the open groups are
      remembered in the browser (localStorage), the group of the chosen entry opens with the menu, and typing in the
      search shows every entry.
   A second part adds a drop-down with every voice, grouped by engine, next to "Set Voice" in Settings → Audio.
   Only the displayed text changes: the model name saved and sent stays the full one. If an update changes the menu,
   the script finds nothing and breaks nothing. */
(() => {
  const DESCR = /*DESCR*/{};
  const DOPPI = /*DOPPI*/{};
  const ESEMPI = /*ESEMPI*/{};
  const SEGNI = /*SEGNI*/{};   // simbolo -> tooltip (modello dello stile, 🧬 LoRA, 💬 solo istruzioni)
  const CODA_SEGNI = /\s·\s([\p{Extended_Pictographic}\u200d\ufe0f]+)$/u;
  const TEMPO = /\s·\s((?:\d+m(?:\d{2})?|\d+s)\??)$/;
  const SEL = 'button[role="menuitemradio"]';

  // «📷 Z-Image ✅ - best photos» -> «📷 Z-Image»
  const chiave = (testo) => testo.replace(/\s·\s.*$/, '').split(' - ')[0].replace('✅', '').replace(/\s+/g, ' ').trim();

  let riquadro = null;
  function mostra(ancora, testo, es) {
    if (!riquadro) {
      riquadro = document.createElement('div');
      riquadro.className = 'ow-riquadro';
      document.body.appendChild(riquadro);
    }
    riquadro.textContent = '';
    if (es && es.m) {
      const img = document.createElement('img');
      img.className = 'ow-mini';
      img.alt = '';
      img.src = es.m;
      if (!img.complete) img.addEventListener('load', () => { if (riquadro.style.display === 'block') posiziona(ancora); }, { once: true });
      riquadro.appendChild(img);
    }
    if (es && es.e) {
      const e = document.createElement('div');
      e.className = 'ow-esempio';
      e.textContent = es.e;
      riquadro.appendChild(e);
    }
    if (testo) riquadro.appendChild(document.createTextNode(testo));
    riquadro.style.display = 'block';
    posiziona(ancora);
  }
  // il riquadro sta sempre tutto a destra del
  // menu (non della voce, che è dentro il menu) e non prende il mouse (pointer-events: none nel CSS):
  // (sopra il menu il mouse ci entrerebbe, la voce riceverebbe mouseleave e il riquadro sparirebbe e
  // ricomparirebbe di continuo). Se a destra non c'è posto resta attaccato al bordo destro della finestra.
  function bordoDestro(ancora) {
    const voce = ancora.closest('button') || ancora;
    let destra = voce.getBoundingClientRect().right;
    for (let w = voce.parentElement; w && w !== document.body; w = w.parentElement) {
      if (getComputedStyle(w).position !== 'fixed') continue;
      const r = w.getBoundingClientRect();
      if (r.width < window.innerWidth * 0.8) destra = Math.max(destra, r.right);   // il menu, non lo sfondo di una scheda
      break;
    }
    return destra;
  }
  function posiziona(ancora) {
    const r = (ancora.closest('button') || ancora).getBoundingClientRect();
    // con la miniatura il riquadro arriva a 530 px, quanto ne stanno a destra del menu e in altezza; mai meno di 360
    const posto = Math.min(530, window.innerWidth - bordoDestro(ancora) - 20, Math.round(window.innerHeight * 0.75));
    const w = Math.min(riquadro.querySelector('.ow-mini') ? Math.max(360, posto) : 360, window.innerWidth - 16);
    riquadro.style.maxWidth = w + 'px';
    const largo = Math.min(w, riquadro.offsetWidth || w);
    riquadro.style.left = Math.max(8, Math.min(bordoDestro(ancora) + 12, window.innerWidth - largo - 8)) + 'px';
    riquadro.style.top = Math.max(8, Math.min(r.top - 4, window.innerHeight - riquadro.offsetHeight - 8)) + 'px';
  }
  function nascondi() { if (riquadro) riquadro.style.display = 'none'; }

  function ferma(e) { e.stopPropagation(); e.preventDefault(); }

  function sistema(bottone) {
    const giro = document.createTreeWalker(bottone, NodeFilter.SHOW_TEXT);
    let nodoNome = null;
    for (let t = giro.nextNode(); t; t = giro.nextNode()) {
      const p = t.parentElement;
      if (p && (p.classList.contains('ow-tempo') || p.classList.contains('ow-doppio') || p.classList.contains('ow-info')
                || p.closest('.ow-segni'))) continue;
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
    // 6. i simboli dello stile («Van Gogh · 🌈💬») in uno span, ognuno col suo tooltip
    if (nodoNome) {
      const m = CODA_SEGNI.exec(nodoNome.nodeValue || '');
      const segni = m ? Array.from(m[1]).filter((c) => SEGNI[c]) : [];
      if (segni.length) {
        nodoNome.nodeValue = nodoNome.nodeValue.slice(0, m.index) + ' · ';
        let s = nodoNome.nextSibling;
        if (!(s && s.nodeType === 1 && s.classList.contains('ow-segni'))) {
          s = document.createElement('span');
          s.className = 'ow-segni';
          nodoNome.parentNode.insertBefore(s, nodoNome.nextSibling);
        }
        s.textContent = '';
        for (const c of segni) {
          const e = document.createElement('span');
          e.textContent = c;
          e.title = SEGNI[c];
          s.appendChild(e);
        }
      }
    }
    if (!nodoNome || bottone.dataset.owInfo) return;
    const k = chiave(nodoNome.nodeValue || '');
    const descr = DESCR[k];
    const doppi = DOPPI[k];
    const es = ESEMPI[k];
    if (!descr && !doppi && !es) return;
    bottone.dataset.owInfo = '1';
    const coda = nodoNome.parentNode;
    let dopo = nodoNome;   // dopo i simboli e il tempo
    while (dopo.nextSibling && dopo.nextSibling.nodeType === 1
           && (dopo.nextSibling.classList.contains('ow-segni') || dopo.nextSibling.classList.contains('ow-tempo'))) dopo = dopo.nextSibling;
    if (doppi) {
      const d = document.createElement('span');
      d.className = 'ow-doppio';
      d.textContent = '⧉';
      d.title = `In ${doppi.length} groups: ${doppi.join(', ')}`;
      coda.insertBefore(d, dopo.nextSibling);
      dopo = d;
    }
    if (descr || es) {
      // il riquadro si apre tenendo il mouse sulla voce, dopo un attimo
      const testo = (descr || '') + (doppi ? `\n\nIn ${doppi.length} groups: ${doppi.join(', ')}.` : '');
      let attesa = null;
      bottone.addEventListener('mouseenter', () => { attesa = setTimeout(() => mostra(bottone, testo, es), 350); });
      bottone.addEventListener('mouseleave', () => { clearTimeout(attesa); nascondi(); });
    }
  }

  // 3c. opzioni della scelta multipla (scheda di ask_user): etichetta = nome del menu senza uso e tempo
  function sistemaOpzione(bottone) {
    bottone.dataset.owInfo = '1';
    const etichetta = bottone.querySelector(':scope > span.text-xs');
    if (!etichetta) return;
    const k = chiave(etichetta.textContent || '');
    const descr = DESCR[k];
    const es = ESEMPI[k];
    if (!descr && !es) return;
    // il riquadro si apre col mouse sull'opzione
    let attesa = null;
    bottone.addEventListener('mouseenter', () => { attesa = setTimeout(() => mostra(bottone, descr || '', es), 350); });
    bottone.addEventListener('mouseleave', () => { clearTimeout(attesa); nascondi(); });
  }

  // 3d. elenco «Image model» più alto
  const alzati = new WeakSet();
  function alzaMenu() {
    const g = document.querySelector('[role="group"][aria-label="Image model"]');
    if (!g) return;
    let w = g.parentElement;
    while (w && w !== document.body && w.style.position !== 'fixed') w = w.parentElement;
    if (!w || w === document.body) return;
    const applica = () => {
      if (!w.querySelector('[role="group"][aria-label="Image model"]')) return;
      const r = w.getBoundingClientRect();
      const spazio = Math.floor(w.style.top === 'auto' ? r.bottom - 8 : window.innerHeight - r.top - 60);
      const v = `min(52rem, ${Math.max(200, spazio)}px)`;
      for (const e of [w, g.closest('.w-70')])
        if (e && (e.style.getPropertyValue('max-height') !== v || e.style.getPropertyPriority('max-height') !== 'important'))
          e.style.setProperty('max-height', v, 'important');
    };
    applica();
    if (!alzati.has(w)) {
      alzati.add(w);
      new MutationObserver(applica).observe(w, { attributes: true, attributeFilter: ['style'] });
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

  // 5. fisarmonica
  //    nell'elenco «Image model»: i titoli dei gruppi (uno per connessione) si aprono e chiudono col clic, con il numero
  //    di voci; i gruppi «A › B» (categoria 🎨 Stili FLUX.3) stanno dentro un titolo «A» aggiunto qui. Aperti: quelli
  //    scelti l'ultima volta (localStorage), e all'apertura del menu il gruppo della voce scelta; la prima volta
  //    ⭐ Consigliati. Scrivendo nella ricerca si vede tutto. Tocca solo classi e testo dei titoli.
  const SEP_GRUPPO = ' › ';
  const CHIAVE_APERTI = 'ow-gruppi-aperti';
  let aperti;
  try { aperti = JSON.parse(localStorage.getItem(CHIAVE_APERTI) || 'null'); } catch (e) { aperti = null; }
  const primaVolta = !Array.isArray(aperti);
  aperti = new Set(Array.isArray(aperti) ? aperti : []);
  const salvaAperti = () => { try { localStorage.setItem(CHIAVE_APERTI, JSON.stringify([...aperti])); } catch (e) { /* niente */ } };
  let contate = { g: null, righe: 0, n: '' };   // 5b: voci diverse nell'elenco aperto
  let gruppoVisto = null;   // l'elenco aperto ora: al primo giro si apre il gruppo della voce scelta
  if (!document.getElementById('ow-fisarmonica')) {
    const st = document.createElement('style');
    st.id = 'ow-fisarmonica';
    st.textContent = `
      .ow-nascosto { display: none !important; }
      .ow-testa { cursor: pointer; user-select: none; }
      .ow-testa::before { content: '▸ '; display: inline-block; width: 1.1em; opacity: .6; }
      .ow-testa.ow-aperto::before { content: '▾ '; }
      .ow-testa::after { content: attr(data-ow-conta); margin-left: .5em; font-size: .75rem; font-weight: 400; opacity: .5; }
      .w-70 [role="group"] > div.ow-sotto { font-size: .875rem; font-weight: 500; border-top: none; margin-top: .1rem;
        padding-top: .25rem; padding-left: 1.4rem; }
      .w-70 [role="group"] > button.ow-voce-sotto { padding-left: 2.2rem; }`;
    document.head.appendChild(st);
  }
  function apriChiudi(e) {
    e.preventDefault(); e.stopPropagation();
    const k = e.currentTarget.dataset.owEtichetta;
    if (aperti.has(k)) aperti.delete(k); else aperti.add(k);
    salvaAperti();
    fisarmonica();
  }
  function testa(el, etichetta) {
    el.dataset.owEtichetta = etichetta;
    el.classList.add('ow-testa');
    if (!el.dataset.owClic) { el.dataset.owClic = '1'; el.addEventListener('click', apriChiudi); }
  }
  function fisarmonica() {
    const g = document.querySelector('[role="group"][aria-label="Image model"]');
    if (!g) { gruppoVisto = null; return; }
    const pannello = g.parentElement && g.parentElement.parentElement;
    const ricerca = pannello ? pannello.querySelector('input') : null;
    const tutto = !!(ricerca && ricerca.value.trim());
    const gruppi = [];
    let cur = null;
    for (const el of [...g.children]) {
      if (el.classList.contains('ow-padre')) continue;
      if (el.matches('button[role="menuitemradio"]')) { if (cur) cur.voci.push(el); continue; }
      if (el.tagName === 'DIV' && el.classList.contains('text-xs')) {
        if (!el.dataset.owEtichetta) el.dataset.owEtichetta = (el.textContent || '').trim();
        cur = { el, k: el.dataset.owEtichetta, voci: [] };
        const i = cur.k.indexOf(SEP_GRUPPO);
        cur.padre = i > 0 ? cur.k.slice(0, i) : null;
        cur.breve = i > 0 ? cur.k.slice(i + SEP_GRUPPO.length) : cur.k;
        gruppi.push(cur);
      }
    }
    if (!gruppi.length) return;
    if (gruppoVisto !== g) {   // menu appena aperto
      gruppoVisto = g;
      if (primaVolta && !aperti.size) aperti.add(gruppi[0].k);
      const scelto = gruppi.find((x) => x.voci.some((b) => b.getAttribute('aria-checked') === 'true'));
      if (scelto) { aperti.add(scelto.k); if (scelto.padre) aperti.add(scelto.padre); }
    }
    // titoli dei padri (uno prima del primo figlio)
    const padri = new Map();
    for (const x of gruppi) {
      if (!x.padre) continue;
      let p = padri.get(x.padre);
      if (!p) {
        p = [...g.children].find((el) => el.classList.contains('ow-padre') && el.dataset.owEtichetta === x.padre);
        if (!p) {
          p = document.createElement('div');
          p.className = x.el.className.replace(/\bow-\S+/g, '').trim() + ' ow-padre';
          p.textContent = x.padre;
        }
        if (x.el.previousElementSibling !== p) g.insertBefore(p, x.el);
        testa(p, x.padre);
        padri.set(x.padre, { el: p, n: 0 });
      }
      padri.get(x.padre).n += x.voci.length;
    }
    // 5b. accanto a
    //     «Image model» Open WebUI scrive il numero delle righe: qui diventa «522 styles», gli stili diversi
    //     (le voci dei modelli, con l'uso dopo « - », non si contano)
    const numero = pannello ? pannello.querySelector(':scope > button span.text-base-500') : null;
    if (numero && /^\d+( styles)?$/.test(numero.textContent.trim())) {
      const righe = gruppi.reduce((n, x) => n + x.voci.length, 0);
      if (!tutto && (contate.g !== g || contate.righe !== righe)) {
        const nomi = new Set();
        for (const x of gruppi) for (const b of x.voci) {
          const giro = document.createTreeWalker(b, NodeFilter.SHOW_TEXT);
          for (let t = giro.nextNode(); t; t = giro.nextNode())
            if ((t.nodeValue || '').trim()) { if (!t.nodeValue.includes(' - ')) nomi.add(chiave(t.nodeValue)); break; }
        }
        contate = { g, righe, n: `${nomi.size} styles` };
      }
      if (contate.n && numero.textContent.trim() !== contate.n) (numero.firstChild || numero).textContent = contate.n;
    }
    for (const el of [...g.children])
      if (el.classList.contains('ow-padre') && !padri.has(el.dataset.owEtichetta)) el.remove();
    for (const [k, p] of padri) {
      const aperto = tutto || aperti.has(k);
      p.el.classList.toggle('ow-aperto', aperto);
      p.el.dataset.owConta = String(p.n);
    }
    for (const x of gruppi) {
      testa(x.el, x.k);
      if (x.padre) {
        x.el.classList.add('ow-sotto');
        for (const t of x.el.childNodes)   // nel titolo del figlio solo la parte dopo « › »
          if (t.nodeType === 3 && t.nodeValue.trim() === x.k) t.nodeValue = x.breve;
      }
      const visibile = tutto || !x.padre || aperti.has(x.padre);
      const aperto = tutto || (visibile && aperti.has(x.k));
      x.el.classList.toggle('ow-nascosto', !visibile);
      x.el.classList.toggle('ow-aperto', aperto);
      x.el.dataset.owConta = String(x.voci.length);
      for (const b of x.voci) {
        b.classList.toggle('ow-nascosto', !aperto);
        b.classList.toggle('ow-voce-sotto', !!x.padre);
      }
    }
  }

  let atteso = false;
  function giro() {
    atteso = false;
    try {
      auto();
      fisarmonica();
      alzaMenu();
      const voci = document.querySelectorAll(SEL);
      voci.forEach(sistema);
      const opzioni = document.querySelectorAll('section button.group.w-full:not([data-ow-info])');
      opzioni.forEach(sistemaOpzione);
      if (!voci.length && !document.querySelector('section button.group.w-full')) nascondi();
    } catch (e) { console.warn('loader.js (menu immagini):', e); }
  }
  new MutationObserver(() => {
    if (!atteso) { atteso = true; requestAnimationFrame(giro); }
  }).observe(document.documentElement, { childList: true, subtree: true, characterData: true });
})();

// 3. Settings → Audio, «Set Voice»: Open WebUI 0.14 mostra una casella di testo con suggerimenti (datalist),
//    che con una voce già scritta non mostra l'elenco. Accanto si mette un menu a tendina con tutte le voci, raggruppate
//    per motore (Kokoro, Kitten, …), col nome intero «Kokoro · Sara (Italian)»; la casella resta, nascosta, e riceve la scelta come se l'utente l'avesse scritta.
//    Se un aggiornamento cambia il campo (niente più input con datalist «voice…»), non fa niente e resta la casella.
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
