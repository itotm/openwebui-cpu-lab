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
   8. in the valves of the image tools the project style is chosen from a grid of thumbnails, and under the general style
      appears the card of the chosen one, with a warning when projects do not use it.
   A second part adds a drop-down with every voice, grouped by engine, next to "Set Voice" in Settings → Audio.
   Only the displayed text changes: the model name saved and sent stays the full one. If an update changes the menu,
   the script finds nothing and breaks nothing. */
(() => {
  const DESCR = /*DESCR*/{};
  const DOPPI = /*DOPPI*/{};
  const ESEMPI = /*ESEMPI*/{};
  const PROGETTI = /*PROGETTI*/{};   // stili della finestra «✍️ Project style» del Lettering (scena, uso, miniatura)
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
    // con la miniatura il riquadro arriva a 530 px, quanto ne stanno a destra del menu e in altezza; mai meno di 360 né più di 640
    const posto = Math.min(640, window.innerWidth - bordoDestro(ancora) - 20, Math.round(window.innerHeight * 0.75));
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
    // nella finestra degli stili dei progetti valgono le loro schede
    const sezione = bottone.closest('section');
    const progetto = sezione && /Project style/.test(sezione.textContent || '') ? PROGETTI[(etichetta.textContent || '').trim()] : null;
    if (sezione && /Project style/.test(sezione.textContent || '') && !progetto) return;
    const descr = progetto ? progetto.d : DESCR[k];
    const es = progetto ? { e: progetto.e, m: progetto.m } : ESEMPI[k];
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

  // 3e. valvole: il menu è un <select> del browser (sulle sue voci non si può aprire niente) con aria-label = titolo della valvola
  if (!document.getElementById('ow-valvole')) {
    const st = document.createElement('style');
    st.id = 'ow-valvole';
    st.textContent = `
      .ow-scheda { display: flex; gap: .75rem; align-items: flex-start; margin-top: .5rem; font-size: .75rem; line-height: 1.35; }
      .ow-scheda img { width: 11rem; max-width: 45%; height: auto; border-radius: .4rem; flex: none; }
      .ow-scheda b { display: block; margin-bottom: .2rem; }
      .ow-scheda span { white-space: pre-line; opacity: .8; }
      .ow-scheda em { display: block; margin-top: .35rem; font-style: normal; font-weight: 600; color: #b45309; }
      .dark .ow-scheda em { color: #fbbf24; }
      .ow-griglia { display: grid; grid-template-columns: repeat(auto-fill, minmax(7.5rem, 1fr)); gap: .5rem; margin-top: .5rem; }
      .ow-griglia button { display: flex; flex-direction: column; gap: .25rem; padding: .25rem; border-radius: .5rem; border: 2px solid transparent;
        text-align: left; font-size: .7rem; line-height: 1.2; cursor: pointer; background: rgba(128, 128, 128, .12); }
      .ow-griglia button[aria-pressed="true"] { border-color: #3b82f6; }
      .ow-griglia button.ow-testo { justify-content: center; text-align: center; min-height: 3rem; }
      .ow-griglia img { width: 100%; aspect-ratio: 4 / 3; object-fit: cover; border-radius: .3rem; }`;
    document.head.appendChild(st);
  }
  const schedaStile = (v) => PROGETTI[v] || (DESCR[chiave(v)] || ESEMPI[chiave(v)] ? { d: DESCR[chiave(v)], ...ESEMPI[chiave(v)] } : null);
  function nuovoEl(tipo, classe, testo) {
    const e = document.createElement(tipo);
    if (classe) e.className = classe;
    if (testo) e.textContent = testo;
    return e;
  }
  function immagine(src) {
    const i = nuovoEl('img');
    i.alt = ''; i.loading = 'lazy'; i.src = src;
    return i;
  }
  // il menu si riconosce dalle voci, non dal titolo (nel pannello laterale non c'è); Open WebUI lo riusa passando da uno
  // strumento all'altro: se le voci cambiano (firma) griglia e scheda si rifanno
  const valvole = new Map();   // select -> { firma, scheda, griglia, visto }
  const noti = new WeakMap();   // select senza stili -> firma, per non ricontrollarli
  const firma = (sel) => { const o = sel.options; return `${o.length}|${o.length ? `${o[0].value}|${o[Math.min(2, o.length - 1)].value}|${o[o.length - 1].value}` : ''}`; };
  function togli(sel) {
    const v = valvole.get(sel);
    if (v) for (const e of [v.griglia, v.scheda]) if (e) e.remove();
    valvole.delete(sel);
  }
  function costruisci(sel, f) {
    const voci = [...sel.options].map((o) => o.value);
    const progetti = voci.filter((x) => PROGETTI[x]).length > 5 && voci.length < 60;
    if (!progetti && voci.filter(schedaStile).length < Math.max(6, voci.length / 2)) { noti.set(sel, f); return null; }
    const v = { firma: f, scheda: nuovoEl('div', 'ow-scheda'), griglia: null, visto: null };
    if (progetti) {
      v.griglia = nuovoEl('div', 'ow-griglia');
      for (const x of voci) {
        const s = schedaStile(x);
        const b = nuovoEl('button', s && s.m ? '' : 'ow-testo');
        b.type = 'button';
        b.dataset.valore = x;
        if (s && s.m) b.appendChild(immagine(s.m));
        b.appendChild(nuovoEl('span', '', x.split(' · ')[0]));
        b.addEventListener('click', () => {
          sel.value = x;
          sel.dispatchEvent(new Event('change', { bubbles: true }));   // come una scelta dal menu: la riceve Open WebUI
          sistemaValvola(sel);
        });
        v.griglia.appendChild(b);
      }
    }
    valvole.set(sel, v);
    return v;
  }
  function sistemaValvola(sel) {
    const f = firma(sel);
    let v = valvole.get(sel);
    if (v && v.firma !== f) { togli(sel); v = null; }
    if (!v) {
      if (noti.get(sel) === f) return;
      v = costruisci(sel, f);
      if (!v) return;
    }
    let dopo = sel;
    for (const e of [v.griglia, v.scheda]) {
      if (!e) continue;
      if (dopo.nextSibling !== e) dopo.after(e);
      dopo = e;
    }
    // «🖌 Stile» non conta nei progetti se «📐 Stile dei progetti» ha uno stile scelto: lo si dice nella scheda
    const p = v.griglia ? null : [...valvole].find(([s, w]) => w.griglia && s.isConnected && PROGETTI[s.value]);
    const ora = `${sel.value}|${p ? p[0].value : ''}`;
    if (v.visto === ora) return;
    v.visto = ora;
    if (v.griglia) for (const b of v.griglia.children) b.setAttribute('aria-pressed', String(b.dataset.valore === sel.value));
    v.scheda.textContent = '';
    const s = schedaStile(sel.value);
    v.scheda.style.display = s ? '' : 'none';
    if (!s) return;
    if (s.m) v.scheda.appendChild(immagine(s.m));
    const testo = nuovoEl('div');
    if (s.e) testo.appendChild(nuovoEl('b', '', s.e));
    if (s.d) testo.appendChild(nuovoEl('span', '', s.d));
    if (p) testo.appendChild(nuovoEl('em', '', `⚠ Non usato nei progetti: lì vale «${p[0].value}». Per usarlo anche lì, metti «📐 Stile dei progetti» su «automatico».`));
    v.scheda.appendChild(testo);
  }
  function tutteLeValvole() {
    try {
      for (const sel of [...valvole.keys()]) if (!sel.isConnected) togli(sel);
      document.querySelectorAll('select').forEach(sistemaValvola);
    } catch (e) { console.warn('loader.js (valvole):', e); }
  }
  document.addEventListener('change', () => { if (valvole.size) tutteLeValvole(); });   // subito dopo una scelta
  setInterval(() => { if (valvole.size) tutteLeValvole(); }, 400);   // il valore può cambiare senza che cambi la pagina

  let atteso = false;
  function giro() {
    atteso = false;
    tutteLeValvole();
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

// 6. barra di stato dell'AI locale: legge ogni 5 s /static/stato/stato.json, scritto da services/status/stato_ai.py. Mostra
//    RAM, memoria del container ai, CPU e modelli caricati (✍️ al lavoro, ⏳ si carica); un clic apre il dettaglio. Sul telefono
//    (≤ 700 px) il riquadro è più piccolo, con solo RAM e modelli.
(() => {
  const URL_STATO = '/static/stato/stato.json';
  const GIB = 2 ** 30;
  const g = (b) => (b / GIB).toFixed(b >= 10 * GIB ? 0 : 1);
  const mem = (b) => b < GIB ? `${Math.round(b / 2 ** 20)} MiB` : `${g(b)} GiB`;
  const breve = (nome) => nome.split(' · ')[0].replace(/\s*\(.*?\)\s*/g, ' ').replace(/\s+/g, ' ').trim();
  const mmss = (s) => s == null ? '' : `${Math.floor(s / 60)}:${String(s % 60).padStart(2, '0')}`;
  const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
  let barra = null, pannello = null, aperto = false, ultimo = null, timer = null, larga = 0, stretta = false;

  function stile() {
    const s = document.createElement('style');
    s.textContent = `
#owx-stato{position:fixed;right:8px;bottom:8px;z-index:45;font:500 13px/1.45 ui-sans-serif,system-ui,sans-serif;
  display:grid;grid-template-columns:auto auto;column-gap:10px;padding:4px 9px;border-radius:9px;cursor:pointer;
  user-select:none;white-space:nowrap;max-width:min(280px,40vw);background:rgba(245,245,245,.88);color:#444;
  border:1px solid rgba(0,0,0,.08);backdrop-filter:blur(6px);box-shadow:0 1px 4px rgba(0,0,0,.08);opacity:.85;transition:opacity .2s}
#owx-stato .owx-e{opacity:.6}
#owx-stato .owx-v{text-align:right;font-variant-numeric:tabular-nums}
#owx-stato .owx-r{grid-column:1/-1;overflow:hidden;text-overflow:ellipsis}
#owx-stato .owx-v+.owx-r{margin-top:2px}
#owx-stato .owx-avv{font-weight:600}
#owx-stato:hover{opacity:1}
@media (min-width:701px){body:has(.absolute.end-3.bottom-3 button) #owx-stato{bottom:48px}}   /* above the «Edit Home» button of the widgets */
html.dark #owx-stato{background:rgba(38,38,38,.88);color:#ccc;border-color:rgba(255,255,255,.08)}
#owx-stato.owx-par{background:rgba(253,230,138,.95);color:#5b4300}
html.dark #owx-stato.owx-par{background:rgba(120,90,10,.9);color:#fde68a}
#owx-stato.owx-vecchio{opacity:.45}
#owx-stato.owx-riga{display:block;font-size:12.5px;padding:2px 9px;max-width:min(420px,40vw);overflow:hidden;text-overflow:ellipsis}
#owx-stato-p{position:fixed;right:8px;z-index:46;font:14px/1.45 ui-sans-serif,system-ui,sans-serif;
  padding:10px 12px;border-radius:12px;min-width:380px;max-width:min(640px,92vw);max-height:70vh;overflow:auto;
  background:rgba(250,250,250,.97);color:#333;border:1px solid rgba(0,0,0,.1);box-shadow:0 6px 24px rgba(0,0,0,.15)}
html.dark #owx-stato-p{background:rgba(30,30,30,.97);color:#ddd;border-color:rgba(255,255,255,.1)}
#owx-stato-p h4{margin:8px 0 3px;font-size:12.5px;font-weight:600;text-transform:uppercase;letter-spacing:.04em;opacity:.6}
#owx-stato-p h4:first-child{margin-top:0}
#owx-stato-p table{border-collapse:collapse;width:100%}
#owx-stato-p td{padding:1px 6px 1px 0;vertical-align:top}
#owx-stato-p td.n{text-align:right;font-variant-numeric:tabular-nums;white-space:nowrap}
#owx-stato-p .grigio{opacity:.55}
#owx-stato-p .avviso{color:#a16207;font-weight:600}
@media (max-width:700px){#owx-stato{bottom:auto;top:56px;right:4px;font-size:10.5px;line-height:1.25;padding:2px 6px;column-gap:6px;
  border-radius:7px;max-width:34vw;opacity:.7}#owx-stato .owx-m{display:none}
#owx-stato-p{min-width:0;width:calc(100vw - 16px);max-width:none;right:8px;font-size:12.5px;padding:8px 10px}}`;
    document.head.appendChild(s);
  }

  // contatori uno sopra l'altro nell'angolo
  // coda unica: chi aspetta, con i nomi dei modelli quando si conoscono
  const inCoda = (d) => ((d.coda || {}).aspettano || []).length;
  function htmlBarra(d) {
    const pc = d.pc;
    const riga = (e, v, cl = '') => `<span class="owx-e ${cl}">${e}</span><span class="owx-v ${cl}">${v}</span>`;
    const tutta = (testo, cl = '') => `<span class="owx-r ${cl}">${testo}</span>`;
    const r = [];
    r.push(riga('RAM', `${g(pc.ram_usata)}/${g(pc.ram_totale)} GiB`));
    if (pc.ai_ram != null && pc.ai_tetto) r.push(riga('ai', `${g(pc.ai_ram)}/${g(pc.ai_tetto)} GiB`, 'owx-m'));
    r.push(riga('CPU', `${Math.round(pc.cpu)}%`, 'owx-m'));
    // la temperatura è solo nel dettaglio
    for (const m of d.modelli || [])
      r.push(tutta(esc(breve(m.nome)) + (m.richieste ? ' ✍️' : m.stato !== 'ready' ? ' ⏳' : '')));
    if (!(d.modelli || []).length) r.push(tutta('nessun modello', 'owx-e'));
    if (inCoda(d)) r.push(tutta(`⏸ ${inCoda(d)} in coda`, 'owx-avv'));
    if (!d.collegato) r.push(tutta('llama-swap non risponde', 'owx-avv'));
    return r.join('');
  }

  // Se accanto alla
  // colonna della chat non c'è posto, una riga sola nello spazio vuoto dell'intestazione: RAM e modelli al lavoro; il resto nel dettaglio
  function htmlRiga(d) {
    const tutti = d.modelli || [], attivi = tutti.filter((m) => m.richieste || m.stato !== 'ready');
    const cosa = !d.collegato ? 'llama-swap non risponde'
      : attivi.length ? attivi.map((m) => esc(breve(m.nome)) + (m.richieste ? ' ✍️' : ' ⏳')).join(' · ')
      : tutti.length === 1 ? '1 modello' : tutti.length ? `${tutti.length} modelli` : 'nessun modello';
    return `<span class="owx-e">RAM</span> ${g(d.pc.ram_usata)}/${g(d.pc.ram_totale)} GiB · ${cosa}${inCoda(d) ? ` · ⏸ ${inCoda(d)} in coda` : ''}`;
  }

  function colonna() {   // la colonna della chat, se ci sono messaggi (sul telefono la barra ha già il suo posto)
    if (innerWidth <= 700) return null;
    const m = document.querySelectorAll('#messages-container .message-listitem');
    const c = m.length ? m[m.length - 1].getBoundingClientRect() : null;
    return c && c.width ? c : null;
  }

  function posto() {
    if (!barra || barra.style.display === 'none') return;
    const c = colonna(), ora = !!c && innerWidth - 8 - larga < c.right - 8;   // 8: il margine della casella
    if (ora !== stretta) { stretta = ora; disegna(); return; }
    if (!stretta) { barra.style.top = barra.style.right = barra.style.bottom = ''; return; }
    const w = barra.offsetWidth, h = barra.offsetHeight;
    const nav = [...document.querySelectorAll('nav')].map((n) => [n, n.getBoundingClientRect()])
      .find(([, r]) => r.height > 0 && r.height < 90 && r.top < 60 && r.left <= c.left + 1 && r.right >= c.right - 1);
    let top = 52, right = 8;
    if (nav) {
      const [n, r] = nav, pezzi = [];
      for (const e of n.querySelectorAll('*')) {
        let q;
        if (e.matches('button,a,svg,img,input')) q = e.getBoundingClientRect();
        else if (!e.children.length && e.textContent.trim()) { const x = document.createRange(); x.selectNodeContents(e); q = x.getBoundingClientRect(); const y = e.getBoundingClientRect(); q = { left: Math.max(q.left, y.left), right: Math.min(q.right, y.right) }; }
        if (q && q.right > q.left) pezzi.push([q.left, q.right]);
      }
      pezzi.push([r.right, r.right + 1]); pezzi.sort((a, b) => a[0] - b[0]);
      let fine = r.left, trovato = false;
      for (const [a, b] of pezzi) {
        if (a - fine >= w + 20) { right = innerWidth - a + 10; trovato = true; }   // resta l'ultimo spazio buono, il più a destra
        fine = Math.max(fine, b);
      }
      top = trovato ? r.top + (r.height - h) / 2 : r.bottom + 2;
    }
    barra.style.bottom = 'auto'; barra.style.top = `${Math.round(top)}px`; barra.style.right = `${Math.round(right)}px`;
  }

  function testoPannello(d) {
    const pc = d.pc;
    const righe = [];
    righe.push('<h4>PC</h4><table>');
    righe.push(`<tr><td>RAM</td><td class="n">${g(pc.ram_usata)} / ${g(pc.ram_totale)} GiB</td></tr>`);
    if (pc.ai_ram != null && pc.ai_tetto) righe.push(`<tr><td>Container ai (tetto)</td><td class="n">${g(pc.ai_ram)} / ${g(pc.ai_tetto)} GiB</td></tr>`);
    if (pc.swap_usata > 0) righe.push(`<tr><td>Swap</td><td class="n">${g(pc.swap_usata)} GiB</td></tr>`);
    righe.push(`<tr><td>CPU</td><td class="n">${pc.cpu.toFixed(0)}% di ${pc.cpu_n} · carico ${pc.carico.join(' / ')}</td></tr>`);
    if (pc.temp != null) righe.push(`<tr><td>Temperatura CPU</td><td class="n">${pc.temp} °C</td></tr>`);
    righe.push('</table>');
    const [usata, tetto] = d.pool_ram || [0, 0];
    const vera = d.ram_modelli ? `${g(d.ram_modelli)} GiB in memoria` : '';
    righe.push(`<h4>Modelli${tetto ? ` · ${usata}/${tetto} GiB prenotati` : ''}${vera ? ` · ${vera}` : ''}</h4>`);
    if (!d.collegato) righe.push('<div class="avviso">llama-swap non risponde</div>');
    if ((d.modelli || []).length) {
      righe.push('<table>');
      for (const m of d.modelli) {
        const stato = m.richieste ? `✍️ al lavoro${m.richieste > 1 ? ` (${m.richieste})` : ''}`
          : m.stato === 'ready' ? (m.chiude_fra_s != null ? `fermo, si chiude fra ${mmss(m.chiude_fra_s)}` : 'fermo')
          : m.stato === 'starting' ? '⏳ si carica' : m.stato === 'stopping' ? 'si chiude' : esc(m.stato);
        righe.push(`<tr><td>${esc(breve(m.nome))}</td><td>${stato}</td><td class="n grigio">${m.cpu >= 50 ? `${(m.cpu / 100).toFixed(m.cpu < 1000 ? 1 : 0)} core · ` : ''}${m.ram ? mem(m.ram) : ''}${m.ram_gib ? ` di ${m.ram_gib}` : ''}</td></tr>`);
      }
      righe.push('</table>');
    } else righe.push('<div class="grigio">nessun modello caricato</div>');
    righe.push('<h4>Container</h4><table>');
    for (const c of d.container || [])
      righe.push(`<tr><td>${esc(c.nome)}</td><td class="n">${c.cpu == null ? '' : c.cpu.toFixed(1) + '%'}</td><td class="n">${mem(c.ram)}</td></tr>`);
    righe.push('</table>');
    if (d.coda && (d.coda.lavora || inCoda(d))) {
      const riga = (x, k) => `<tr><td>${k}</td><td>${esc(x.modello)}</td><td class="n">${mmss(x.da_s)}</td></tr>`;
      righe.push('<h4>Coda</h4><table>', d.coda.lavora ? riga(d.coda.lavora, 'lavora') : '', ...d.coda.aspettano.map((x, i) => riga(x, `${i + 1}ª in attesa`)), '</table>');
    }
    const eta = Math.max(0, Math.round(Date.now() / 1000 - d.t));
    righe.push(`<div class="grigio" style="margin-top:6px">aggiornato ${eta < 5 ? 'adesso' : `${eta} s fa`} · CPU dei container in % di tutto il PC</div>`);
    return righe.join('');
  }

  function disegna() {
    if (!ultimo) return;
    if (!barra) {
      stile();
      barra = document.createElement('div');
      barra.id = 'owx-stato';
      barra.title = 'Stato dell\u2019AI locale: clic per il dettaglio';
      // stopPropagation: disegna() riscrive il riquadro, e il clic su una riga arriverebbe a document con un elemento
      // ormai staccato, che sembra «fuori» e richiuderebbe subito il dettaglio
      barra.addEventListener('click', (e) => { e.stopPropagation(); aperto = !aperto; disegna(); });
      document.body.appendChild(barra);
      document.addEventListener('click', (e) => {
        if (aperto && pannello && !pannello.contains(e.target) && !barra.contains(e.target)) { aperto = false; disegna(); }
      });
    }
    const vecchio = Date.now() / 1000 - ultimo.t > 30;
    const html = vecchio ? '<span class="owx-r">Stato dell\u2019AI<br>non aggiornato</span>' : htmlBarra(ultimo);
    if (barra.dataset.pieno !== html || !larga) {   // la larghezza che avrebbe da intera decide se c'è posto
      barra.classList.remove('owx-riga'); barra.innerHTML = html; larga = barra.offsetWidth; barra.dataset.pieno = html;
    }
    const mostra = stretta && !vecchio ? htmlRiga(ultimo) : html;
    if (barra.innerHTML !== mostra) barra.innerHTML = mostra;
    barra.classList.toggle('owx-riga', stretta);
    barra.classList.toggle('owx-vecchio', vecchio);
    posto();
    if (aperto) {
      if (!pannello) { pannello = document.createElement('div'); pannello.id = 'owx-stato-p'; document.body.appendChild(pannello); }
      pannello.innerHTML = testoPannello(ultimo);
      pannello.style.display = '';
      const b = barra.getBoundingClientRect();   // il pannello si apre sopra la barra (sotto, se la barra sta in alto)
      if (b.top > innerHeight / 2) { pannello.style.top = 'auto'; pannello.style.bottom = `${innerHeight - b.top + 6}px`; }
      else { pannello.style.bottom = 'auto'; pannello.style.top = `${b.bottom + 6}px`; }
    } else if (pannello) pannello.style.display = 'none';
  }

  async function leggi() {
    if (document.visibilityState !== 'visible') return;
    if (location.pathname.startsWith('/auth')) { if (barra) barra.style.display = 'none'; if (pannello) pannello.style.display = 'none'; return; }   // non prima del login
    if (barra) barra.style.display = '';
    try {
      const r = await fetch(`${URL_STATO}?${Date.now()}`, { cache: 'no-store' });
      if (r.ok) ultimo = await r.json();
    } catch (e) { /* servizio fermo: la barra diventa grigia */ }
    if (document.body) disegna();
  }
  const avvia = () => { if (!timer) { leggi(); timer = setInterval(leggi, 5000); setInterval(() => { if (document.visibilityState === 'visible') posto(); }, 400); addEventListener('resize', posto); } };
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', avvia); else avvia();
  document.addEventListener('visibilitychange', () => { if (document.visibilityState === 'visible') leggi(); });
})();
