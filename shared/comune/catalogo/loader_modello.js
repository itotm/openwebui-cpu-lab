/* Open WebUI: script caricato da ogni pagina (/static/loader.js, vuoto di serie), montato da compose.yaml.
   GENERATO da owui/genera_loader.py a partire da questo modello (le tabelle DESCR e DOPPI vengono da voci_en.py):
   non modificare owui/loader.js a mano.
   Nei menu a scelta singola (modello di immagini o di video nel menu «+»):
   1. il tempo indicativo in fondo al nome («🏆 Qwen-Image 2.1 ✅ - top quality, text · 1m») si vede in grigio e
      più piccolo invece che come testo normale;
   2. un ⧉ grigio accanto al tempo segna le voci che stanno in più gruppi: col mouse sopra
      dice in quali;
   3. col mouse sulla voce, dopo un attimo, si apre un riquadro con la descrizione in
      inglese del modello o dello stile.
   3b. il riquadro mostra anche un esempio: una frase
      in italiano («es.: tavola manga in bianco e nero con retini») e, quando c'è, la miniatura fatta con quel modello o
      stile (tabella ESEMPI, da voci_en.ESEMPI e prove/esempi-immagini). Si apre anche tenendo il mouse sulla voce.
   3c. lo stesso riquadro sulle opzioni della scelta multipla (la scheda che lo
      strumento Images apre quando il modello è dubbio): le etichette sono i nomi del menu senza uso e tempo.
   3c'. nella finestra «✍️ Project style» del Lettering il riquadro mostra lo stile del progetto (tabella PROGETTI).
   3d. l'elenco «Image model» è più alto: il menu «+» di Open WebUI 0.14 si ferma
      a 21rem con uno stile in linea che il suo JS rimette a ogni riposizionamento; qui, finché si vede l'elenco delle
      immagini, lo si porta fino allo spazio libero sullo schermo (al massimo 52rem, 60 px liberi sotto).
   4. nel menu «+», accanto a «Image», «Default» diventa «Auto»: senza una voce scelta il
      modello lo sceglie lo strumento Images (nome nel messaggio, poi tipo di immagine, poi il predefinito).
   3e. nelle valvole degli strumenti di immagini: «Stile dei progetti» diventa una griglia di miniature da toccare; sotto
      «Stile» compare la scheda dello stile scelto. Va anche su iPad. Il menu a tendina resta, e riceve la scelta.
   Tocca solo il testo mostrato: il nome del modello salvato e inviato resta quello intero. Se un aggiornamento
   cambia il menu, lo script non trova niente e non rompe niente. */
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
  // il riquadro sta sempre tutto a destra del menu (non della voce o della ⓘ, che sono dentro il menu) e non prende il mouse (pointer-events: none
  // nel CSS): prima, quando finiva sopra il menu, il mouse ci entrava, la voce riceveva mouseleave, il riquadro spariva e ricompariva di continuo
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
    // con la miniatura il riquadro è largo quanto lo spazio a destra del menu e in altezza,
    // da 360 a 640 px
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
    // niente ⓘ: il riquadro si apre col mouse sull'opzione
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

  // 5. fisarmonica nell'elenco «Image model»: i titoli dei gruppi (uno per connessione) si aprono e chiudono col clic, con il numero di voci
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
    if (p) testo.appendChild(nuovoEl('em', '', `⟦!pagina.non_usato_nei_progetti⟧${p[0].value}⟦!pagina.per_usarlo_anche_li⟧`));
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

// 3. Settings → Audio, «Set Voice»: Open WebUI 0.14 mostra una casella di testo con suggerimenti (datalist), che con una voce già scritta non mostra
// l'elenco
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

/* Segno delle valvole: è indipendente dal resto del loader. */
// 6. accanto al «+» della casella un'etichetta arancione con le icone degli strumenti che hanno preferenze (valvole utente) diverse dal predefinito:
// «⚙️ 🎨🔤»
(() => {
  const ID = 'ow-segno-valvole';
  let fuori = [];          // [{ nome, icona, voci: [[titolo, valore]] }]
  let caricate = false, inCorso = false, ultimo = 0, prove = 0;
  const pulito = (x) => String(x ?? '').replace('⭐', '').split('·')[0].trim();
  // come negli strumenti: conta il testo prima di «·»; vuoto e «predefinit…» sono il predefinito
  const predefinita = (val, base) => val === null || val === undefined || val === '' || JSON.stringify(val) === JSON.stringify(base)
    || (typeof val === 'string' && (/^predefinit/i.test(pulito(val)) || pulito(val) === pulito(base)));
  const chiedi = async (p) => {
    const r = await fetch('/api/v1/tools/' + p, { credentials: 'same-origin', cache: 'no-store' });
    if (!r.ok) throw new Error(String(r.status));
    return r.json();
  };
  async function carica() {
    if (inCorso) return;
    inCorso = true; ultimo = Date.now();
    try {
      const strumenti = (await chiedi('')).filter((t) => t.has_user_valves);
      const nuove = await Promise.all(strumenti.map(async (t) => {
        const id = 'id/' + encodeURIComponent(t.id) + '/valves/user';
        const [val, spec] = await Promise.all([chiedi(id), chiedi(id + '/spec')]);
        const campi = (spec && spec.properties) || {};
        const voci = Object.keys(campi).filter((k) => val && k in val && !predefinita(val[k], campi[k].default))
          .map((k) => [campi[k].title || k, pulito(val[k])]);
        const m = /^(\p{Extended_Pictographic}[\ufe0f\u200d\p{Extended_Pictographic}]*)\s*(.*)$/u.exec(t.name) || [0, '🔧', t.name];
        return { icona: m[1], nome: m[2].replace(/\s*\(.*$/, '').trim(), voci };
      }));
      fuori = nuove.filter((x) => x.voci.length).sort((a, b) => a.nome.localeCompare(b.nome));
      caricate = true; prove = 0;
    } catch (e) {
      prove += 1;   // sessione non pronta o da rinnovare: si riprova più tardi
    } finally { inCorso = false; }
    disegna();
  }

  const el = (tipo, stile, testo) => {
    const e = document.createElement(tipo);
    if (stile) e.style.cssText = stile;
    if (testo) e.textContent = testo;
    return e;
  };
  let pannello = null;
  function chiudi() { if (pannello) { pannello.remove(); pannello = null; } }
  function apri(ancora) {
    if (pannello) return chiudi();
    const scuro = document.documentElement.classList.contains('dark');
    pannello = el('div', 'position:fixed;z-index:99999;max-width:min(26rem,calc(100vw - 16px));max-height:60vh;overflow:auto;padding:.7rem .85rem;'
      + 'border-radius:.75rem;font-size:.8125rem;line-height:1.4;box-shadow:0 4px 16px rgb(0 0 0/.25);border:1px solid rgb(128 128 128/.3);'
      + (scuro ? 'background:#2a2a30;color:#eee' : 'background:#fff;color:#1f1f23'));
    pannello.setAttribute('role', 'dialog');
    pannello.appendChild(el('div', 'font-weight:600;margin-bottom:.35rem', '⟦!pagina.valvole_non_predefinite⟧'));
    for (const t of fuori) {
      pannello.appendChild(el('div', 'font-weight:600;margin-top:.45rem', `${t.icona} ${t.nome}`));
      for (const [k, v] of t.voci) pannello.appendChild(el('div', 'opacity:.85;padding-left:1.4rem', `${k}: ${v}`));
    }
    pannello.appendChild(el('div', 'opacity:.6;margin-top:.55rem', '⟦!pagina.si_cambiano_da⟧'));
    document.body.appendChild(pannello);
    const r = ancora.getBoundingClientRect();
    pannello.style.left = Math.max(8, Math.min(r.left, innerWidth - pannello.offsetWidth - 8)) + 'px';
    pannello.style.top = Math.max(8, r.top - pannello.offsetHeight - 8) + 'px';
  }
  addEventListener('pointerdown', (e) => { if (pannello && !pannello.contains(e.target) && !(e.target.closest && e.target.closest('#' + ID))) chiudi(); }, true);
  addEventListener('keydown', (e) => { if (e.key === 'Escape') chiudi(); });

  function disegna() {
    try {
      const piu = document.getElementById('input-menu-button');
      let segno = document.getElementById(ID);
      if (!piu || !fuori.length) { if (segno) segno.remove(); chiudi(); }
      else {
        const riga = piu.closest('div.self-end') || piu.parentElement;
        const testo = '⚙️ ' + fuori.map((t) => t.icona).join('');
        if (segno && segno.parentElement !== riga) { segno.remove(); segno = null; }
        if (!segno) {
          segno = el('button', 'display:inline-flex;align-items:center;white-space:nowrap;flex:none;height:1.6rem;padding:0 .5rem;margin-inline-end:.25rem;'
            + 'border-radius:999px;font-size:.8rem;cursor:pointer;background:rgb(245 158 11/.18);border:1px solid rgb(245 158 11/.65)');
          segno.id = ID; segno.type = 'button';
          segno.addEventListener('click', (e) => { e.preventDefault(); e.stopPropagation(); apri(segno); });
          riga.appendChild(segno);
        }
        if (segno.textContent !== testo) segno.textContent = testo;
        const nome = '⟦!pagina.valvole_non_predefinite⟧: ' + fuori.map((t) => t.nome).join(', ');
        if (segno.title !== nome) { segno.title = nome; segno.setAttribute('aria-label', nome); }
      }
      // le voci del menu «+»: gli strumenti («🔤 Lettering (sd.cpp)»), gli interruttori («Lettering») e il pulsante «Image»
      document.querySelectorAll('button[role="menuitemcheckbox"]').forEach((b) => {
        const vecchio = b.querySelector('.ow-valvola');
        const nome = [...b.querySelectorAll('div.truncate')].map((d) => d.firstChild && d.firstChild.nodeValue || d.textContent).pop() || b.textContent;
        const n = nome.replace('⚙️', '').replace(/^[^\p{L}]+/u, '').replace(/\s*\(.*$/, '').trim();
        const t = n && fuori.find((x) => x.nome === n || x.nome === n + 's');
        if (!t) { if (vecchio) vecchio.remove(); return; }
        const dice = t.voci.map(([k, v]) => `${k}: ${v}`).join('\n');
        if (vecchio) { if (vecchio.title !== dice) vecchio.title = dice; return; }
        const s = el('span', 'flex:none;padding:0 .3rem;border-radius:999px;font-size:.7rem;background:rgb(245 158 11/.25)', '⚙️');
        s.className = 'ow-valvola'; s.title = dice;
        (b.querySelector('div.flex') || b).appendChild(s);
      });
    } catch (e) { console.warn('loader.js (segno delle valvole):', e); }
  }

  let atteso = false;
  new MutationObserver(() => { if (!atteso) { atteso = true; setTimeout(() => { atteso = false; giro(); }, 80); } })
    .observe(document.documentElement, { childList: true, subtree: true });
  function giro() {
    if (!caricate && document.getElementById('input-menu-button') && Date.now() - ultimo > Math.min(60, 3 * 2 ** prove) * 1000) carica();
    disegna();
  }
  setInterval(() => { if (!caricate) giro(); }, 3000);
  // si rilegge dopo un salvataggio e quando si torna sulla pagina (valvole cambiate da un altro dispositivo)
  const vera = window.fetch;
  window.fetch = function (...a) {
    const p = vera.apply(this, a);
    try {
      const url = String((a[0] && a[0].url) || a[0]);
      if (/\/tools\/id\/[^/]+\/valves\/user\/update/.test(url)) p.then((r) => { if (r.ok) setTimeout(carica, 100); }, () => {});
    } catch (e) { /* la richiesta della pagina non si tocca */ }
    return p;
  };
  document.addEventListener('visibilitychange', () => { if (!document.hidden && caricate && Date.now() - ultimo > 15000) carica(); });
})();

/* Barra di stato: è indipendente dal resto del loader. */
// 5. barra di stato dell'AI locale (stato_ai.py, servizio utente stato-ai → /static/stato/stato.json): per ogni modello la memoria vera del processo,
// dove c'è, accanto ai GiB prenotati nel router capacity
(() => {
  const URL_STATO = '/static/stato/stato.json';
  const GIB = 2 ** 30;
  const g = (b) => (b / GIB).toFixed(b >= 10 * GIB ? 0 : 1);
  const mem = (b) => b < GIB ? `${Math.round(b / 2 ** 20)} MiB` : `${g(b)} GiB`;
  const breve = (nome) => nome.split(' · ')[0].replace(/\s*\(.*?\)\s*/g, ' ').replace(/\s+/g, ' ').trim();
  const mmss = (s) => s == null ? '' : `${Math.floor(s / 60)}:${String(s % 60).padStart(2, '0')}`;
  const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
  let barra = null, pannello = null, aperto = false, ultimo = null, timer = null, stretta = false, tip = null, sopra = false;

  function stile() {
    const s = document.createElement('style');
    s.textContent = `
#owx-stato{position:fixed;right:8px;bottom:8px;z-index:45;width:26px;height:26px;padding:0;border:0;border-radius:50%;cursor:pointer;
  display:flex;align-items:center;justify-content:center;background:transparent;color:#666;opacity:.55;transition:opacity .2s}
#owx-stato svg{width:19px;height:19px;display:block}
#owx-stato::before{content:'';position:absolute;inset:-7px}   /* bersaglio più grande per il dito */
#owx-stato:hover,#owx-stato:focus-visible,#owx-stato.owx-aperto{opacity:1}
#owx-stato[data-avviso]{opacity:.9}
#owx-stato[data-avviso]::after{content:'';position:absolute;top:2px;right:2px;width:8px;height:8px;border-radius:50%;background:#f59e0b}
#owx-stato[data-avviso=guasto]::after{background:#dc2626}
#owx-stato.owx-vecchio{opacity:.3}
@media (min-width:701px){body:has(.absolute.end-3.bottom-3 button) #owx-stato{bottom:48px}}   /* sopra il pulsante «Edit Home» dei widget */
html.dark #owx-stato{color:#bbb}
#owx-stato-t{position:fixed;z-index:46;pointer-events:none;font:500 13px/1.45 ui-sans-serif,system-ui,sans-serif;
  display:grid;grid-template-columns:auto auto;column-gap:10px;padding:5px 10px;border-radius:9px;white-space:nowrap;max-width:min(280px,80vw);
  background:rgba(250,250,250,.97);color:#444;border:1px solid rgba(0,0,0,.08);box-shadow:0 2px 10px rgba(0,0,0,.14)}
html.dark #owx-stato-t{background:rgba(38,38,38,.97);color:#ccc;border-color:rgba(255,255,255,.1)}
#owx-stato-t .owx-e{opacity:.6}
#owx-stato-t .owx-v{text-align:right;font-variant-numeric:tabular-nums}
#owx-stato-t .owx-r{grid-column:1/-1;overflow:hidden;text-overflow:ellipsis}
#owx-stato-t .owx-v+.owx-r{margin-top:2px}
#owx-stato-t .owx-avv{font-weight:600}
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
@media (max-width:700px){#owx-stato{bottom:auto;top:56px;right:4px}
#owx-stato-p{min-width:0;width:calc(100vw - 16px);max-width:none;right:8px;font-size:12.5px;padding:8px 10px}}`;
    document.head.appendChild(s);
  }

  // contatori uno sopra l'altro nell'angolo
  // (coda unica: un lavoro pesante per volta) chi aspetta, con i nomi dei modelli quando si conoscono
  const inCoda = (d) => ((d.coda || {}).aspettano || []).length;
  function htmlBarra(d) {
    const pc = d.pc;
    const riga = (e, v, cl = '') => `<span class="owx-e ${cl}">${e}</span><span class="owx-v ${cl}">${v}</span>`;
    const tutta = (testo, cl = '') => `<span class="owx-r ${cl}">${testo}</span>`;
    const r = [];
    // niente avviso «modelli insieme»
    r.push(riga('RAM', `${g(pc.ram_usata)}/${g(pc.ram_totale)} GiB`));
    if (pc.ai_ram != null && pc.ai_tetto) r.push(riga('ai', `${g(pc.ai_ram)}/${g(pc.ai_tetto)} GiB`));
    r.push(riga('CPU', `${Math.round(pc.cpu)}%`));
    // la temperatura resta solo nel dettaglio
    for (const m of d.modelli || [])
      r.push(tutta(esc(breve(m.nome)) + (m.richieste ? ' ✍️' : m.stato !== 'ready' ? ' ⏳' : '')));
    if (!(d.modelli || []).length) r.push(tutta('⟦!pagina.nessun_modello⟧', 'owx-e'));
    if (inCoda(d)) r.push(tutta(`⏸ ${inCoda(d)} ⟦!pagina.in_coda⟧`, 'owx-avv'));
    if (!d.collegato) r.push(tutta('⟦!pagina.llama_swap_non_risponde⟧', 'owx-avv'));
    return r.join('');
  }

  // se accanto alla colonna della chat non c'è posto, l'icona va nello spazio vuoto dell'intestazione
  function colonna() {   // la colonna della chat, se ci sono messaggi (sul telefono la barra ha già il suo posto)
    if (innerWidth <= 700) return null;
    const m = document.querySelectorAll('#messages-container .message-listitem');
    const c = m.length ? m[m.length - 1].getBoundingClientRect() : null;
    return c && c.width ? c : null;
  }

  function posto() {
    if (!barra || barra.style.display === 'none') return;
    const c = colonna(), ora = !!c && innerWidth - 8 - barra.offsetWidth < c.right - 8;   // 8: il margine della casella
    stretta = ora;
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
    if (pc.ai_ram != null && pc.ai_tetto) righe.push(`<tr><td>⟦!pagina.container_ai⟧</td><td class="n">${g(pc.ai_ram)} / ${g(pc.ai_tetto)} GiB</td></tr>`);
    if (pc.swap_usata > 0) righe.push(`<tr><td>Swap</td><td class="n">${g(pc.swap_usata)} GiB</td></tr>`);
    righe.push(`<tr><td>CPU</td><td class="n">${pc.cpu.toFixed(0)}% ⟦!pagina.di⟧ ${pc.cpu_n} · ⟦!pagina.carico⟧ ${pc.carico.join(' / ')}</td></tr>`);
    if (pc.temp != null) righe.push(`<tr><td>⟦!pagina.temperatura_cpu⟧</td><td class="n">${pc.temp} °C</td></tr>`);
    righe.push('</table>');
    const [usata, tetto] = d.pool_ram || [0, 0];
    const vera = d.ram_modelli ? `${g(d.ram_modelli)} ⟦!pagina.gib_in_memoria⟧` : '';
    righe.push(`<h4>⟦!pagina.modelli⟧${tetto ? ` · ${usata}/${tetto} ⟦!pagina.gib_prenotati⟧` : ''}${vera ? ` · ${vera}` : ''}</h4>`);
    if (!d.collegato) righe.push('<div class="avviso">⟦!pagina.llama_swap_non_risponde⟧</div>');
    if ((d.modelli || []).length) {
      righe.push('<table>');
      for (const m of d.modelli) {
        const stato = m.richieste ? `⟦!pagina.al_lavoro⟧${m.richieste > 1 ? ` (${m.richieste})` : ''}`
          : m.stato === 'ready' ? (m.chiude_fra_s != null ? `⟦!pagina.fermo_si_chiude_fra⟧ ${mmss(m.chiude_fra_s)}` : '⟦!pagina.fermo⟧')
          : m.stato === 'starting' ? '⏳ si carica' : m.stato === 'stopping' ? 'si chiude' : esc(m.stato);
        const gib = m.ram ? mem(m.ram) + (m.ram_gib ? ` ⟦!pagina.di⟧ ${m.ram_gib}` : '') : (m.ram_gib ? m.ram_gib + ' GiB' : '');
        righe.push(`<tr><td>${esc(breve(m.nome))}</td><td>${stato}</td><td class="n grigio">${m.cpu >= 50 ? `${(m.cpu / 100).toFixed(m.cpu < 1000 ? 1 : 0)} core · ` : ''}${gib}</td></tr>`);
      }
      righe.push('</table>');
    } else righe.push('<div class="grigio">⟦!pagina.nessun_modello_caricato⟧</div>');
    righe.push('<h4>Container</h4><table>');
    for (const c of d.container || [])
      righe.push(`<tr><td>${esc(c.nome)}</td><td class="n">${c.cpu == null ? '' : c.cpu.toFixed(1) + '%'}</td><td class="n">${mem(c.ram)}</td></tr>`);
    righe.push('</table>');
    if (d.coda && (d.coda.lavora || inCoda(d))) {
      const riga = (x, k) => `<tr><td>${k}</td><td>${esc(x.modello)}</td><td class="n">${mmss(x.da_s)}</td></tr>`;
      righe.push('<h4>⟦!pagina.coda⟧</h4><table>', d.coda.lavora ? riga(d.coda.lavora, '⟦!pagina.lavora⟧') : '', ...d.coda.aspettano.map((x, i) => riga(x, `${i + 1}⟦!pagina.in_attesa⟧`)), '</table>');
    }
    const eta = Math.max(0, Math.round(Date.now() / 1000 - d.t));
    righe.push(`<div class="grigio" style="margin-top:6px">⟦!pagina.aggiornato⟧ ${eta < 5 ? '⟦!pagina.adesso⟧' : `${eta} ⟦!pagina.s_fa⟧`} · ⟦!pagina.cpu_dei_container⟧</div>`);
    return righe.join('');
  }

  // tooltip e dettaglio si aprono sopra l'icona (sotto, se l'icona sta in alto) e restano dentro la finestra
  function accanto(e) {
    const b = barra.getBoundingClientRect();
    if (b.top > innerHeight / 2) { e.style.top = 'auto'; e.style.bottom = `${innerHeight - b.top + 6}px`; }
    else { e.style.bottom = 'auto'; e.style.top = `${b.bottom + 6}px`; }
    e.style.right = `${Math.max(8, Math.min(innerWidth - b.right, innerWidth - e.offsetWidth - 8))}px`;
  }

  function riquadro(e, id, html) {
    if (!e) { e = document.createElement('div'); e.id = id; document.body.appendChild(e); }
    if (e.dataset.html !== html) { e.innerHTML = html; e.dataset.html = html; }
    e.style.display = '';
    accanto(e);
    return e;
  }

  function disegna() {
    if (!ultimo) return;
    if (!barra) {
      stile();
      barra = document.createElement('button');
      barra.type = 'button';
      barra.id = 'owx-stato';
      barra.setAttribute('aria-label', '⟦!pagina.stato_dell_ai_locale⟧');
      barra.innerHTML = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" aria-hidden="true">'
        + '<circle cx="12" cy="12" r="9.5"/><path d="M12 11v5.5"/><path d="M12 7.5h.01" stroke-width="2.4"/></svg>';
      // solo mouse (o trackpad): col dito il tocco apre subito il dettaglio
      barra.addEventListener('pointerenter', (e) => { if (e.pointerType === 'mouse') { sopra = true; disegna(); } });
      barra.addEventListener('pointerleave', () => { sopra = false; disegna(); });
      barra.addEventListener('focus', () => { if (barra.matches(':focus-visible')) { sopra = true; disegna(); } });
      barra.addEventListener('blur', () => { sopra = false; disegna(); });
      barra.addEventListener('click', () => { aperto = !aperto; if (!aperto) sopra = false; disegna(); });
      document.body.appendChild(barra);
      document.addEventListener('click', (e) => {
        if (aperto && pannello && !pannello.contains(e.target) && !barra.contains(e.target)) { aperto = false; disegna(); }
      });
      document.addEventListener('keydown', (e) => { if (e.key === 'Escape' && (aperto || sopra)) { aperto = sopra = false; disegna(); } });
    }
    const vecchio = Date.now() / 1000 - ultimo.t > 30;
    const avviso = vecchio ? '' : !ultimo.collegato ? 'guasto' : inCoda(ultimo) ? 'coda' : '';
    if (avviso) barra.dataset.avviso = avviso; else delete barra.dataset.avviso;
    barra.classList.toggle('owx-vecchio', vecchio);
    barra.classList.toggle('owx-aperto', aperto);
    barra.setAttribute('aria-expanded', String(aperto));
    posto();
    if (sopra && !aperto) tip = riquadro(tip, 'owx-stato-t', vecchio ? '<span class="owx-r">⟦!pagina.stato_non_aggiornato⟧</span>' : htmlBarra(ultimo));
    else if (tip) tip.style.display = 'none';
    if (aperto) pannello = riquadro(pannello, 'owx-stato-p', testoPannello(ultimo));
    else if (pannello) pannello.style.display = 'none';
  }

  async function leggi() {
    if (document.visibilityState !== 'visible') return;
    if (location.pathname.startsWith('/auth')) { if (barra) barra.style.display = 'none'; if (pannello) pannello.style.display = 'none'; if (tip) tip.style.display = 'none'; return; }   // non prima del login
    if (barra) barra.style.display = '';
    try {
      const r = await fetch(`${URL_STATO}?${Date.now()}`, { cache: 'no-store' });
      if (r.ok) ultimo = await r.json();
    } catch (e) { /* servizio fermo: l'icona diventa più chiara */ }
    if (document.body) disegna();
  }
  const avvia = () => { if (!timer) { leggi(); timer = setInterval(leggi, 5000); setInterval(() => { if (document.visibilityState === 'visible') posto(); }, 400); addEventListener('resize', posto); } };
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', avvia); else avvia();
  document.addEventListener('visibilitychange', () => { if (document.visibilityState === 'visible') leggi(); });
})();
