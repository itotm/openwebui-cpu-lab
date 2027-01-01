#!/usr/bin/env python3
"""Converter of the "📄 Documents" tool of Open WebUI (container `strumenti`, /opt/documenti).

Usage: converti.py FOLDER      (FOLDER holds lavoro.json, written by the tool with /files/write)
Writes the produced files into the same folder and prints one line «RISULTATO {json}»:
  {"files": [{"path", "name", "mime"}], "warnings": [...]}   or   {"error": "..."}

Job kinds (field "kind"):
  document     markdown -> pdf | docx | odt | html | md | pptx; ```mermaid, ```dot and ```chart blocks become figures
  spreadsheet  sheets (rows) -> xlsx | ods | csv, with a bold header row, filters and an optional chart
  chart        one chart -> svg | png | html (interactive Chart.js, works without internet)
  diagram      mermaid, graphviz or svg (exact figures, geometry) -> svg | png
  export       one chat message -> .md, PDF and one file per block (mermaid/dot/chart -> svg+png+source)
"""
import csv
import html
import json
import os
import re
import shutil
import subprocess
import sys
import time

QUI = os.path.dirname(os.path.abspath(__file__))
MIME = {
    "pdf": "application/pdf",
    "docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    "odt": "application/vnd.oasis.opendocument.text",
    "pptx": "application/vnd.openxmlformats-officedocument.presentationml.presentation",
    "html": "text/html",
    "md": "text/markdown",
    "xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    "ods": "application/vnd.oasis.opendocument.spreadsheet",
    "csv": "text/csv",
    "svg": "image/svg+xml",
    "png": "image/png",
    "mmd": "text/plain",
    "dot": "text/plain",
    "json": "application/json",
}
# palette leggibile anche da chi distingue male i colori (Okabe-Ito riordinata)
COLORI = ["#0072B2", "#E69F00", "#009E73", "#D55E00", "#CC79A7", "#56B4E9", "#F0E442", "#555555"]
TIPI_GRAFICO = {"bar", "barh", "stacked_bar", "line", "area", "pie", "donut", "scatter"}


class Errore(Exception):
    """Errore da riferire al modello così com'è (deve poter correggere la richiesta)."""


def esegui(cmd, cartella, scadenza=180, env=None):
    try:
        r = subprocess.run(cmd, cwd=cartella, capture_output=True, text=True, timeout=scadenza,
                           env={**os.environ, **(env or {})})
    except subprocess.TimeoutExpired:
        raise Errore(f"⟦convertitore.oltre_secondi|cmd=cmd[0]|scadenza=scadenza⟧")
    if r.returncode != 0:
        righe = [l for l in (r.stderr or r.stdout or "").strip().splitlines()
                 if l.strip() and not l.lstrip().startswith("at ") and "mermaid-cli-intercept" not in l]
        utili = [l for l in righe if re.search(r"error|expecting|line \d|^-+\^", l, re.I)]
        coda = (utili or righe)[-8:]
        raise Errore(f"⟦convertitore.non_riuscito|cmd=os.path.basename(cmd[0])⟧" + " | ".join(coda)[:1500])
    return r.stdout


def nome_file(testo, predefinito="⟦convertitore.nome_documento⟧"):
    s = re.sub(r"[^\w\- ]+", "", str(testo or ""), flags=re.U).strip()
    s = re.sub(r"\s+", "-", s)[:60].strip("-")
    return s or predefinito


# ----------------------------------------------------------------------------------------------------------
# grafici
# ----------------------------------------------------------------------------------------------------------
def numero(v, dove):
    if isinstance(v, bool) or v is None:
        raise Errore(f"⟦convertitore.serve_numero|dove=dove|v=v!r⟧")
    if isinstance(v, (int, float)):
        return v
    try:
        return float(str(v).replace(",", "."))
    except ValueError:
        raise Errore(f"⟦convertitore.non_numero|dove=dove|v=v⟧")


def valida_grafico(spec):
    if isinstance(spec, str):
        try:
            spec = json.loads(spec)
        except json.JSONDecodeError as e:
            raise Errore(f"⟦convertitore.grafico_json|e=e⟧")
    if not isinstance(spec, dict):
        raise Errore("⟦convertitore.grafico_oggetto⟧")
    tipo = str(spec.get("type") or "bar").lower()
    if tipo not in TIPI_GRAFICO:
        raise Errore(f"⟦convertitore.grafico_tipo|tipo=tipo|tipi_grafico=', '.join(sorted(TIPI_GRAFICO))⟧")
    x = spec.get("x") or spec.get("labels") or []
    serie = spec.get("series") or []
    if isinstance(serie, dict):
        serie = [serie]
    if not isinstance(x, list) or not x:
        raise Errore("⟦convertitore.grafico_x⟧")
    if not isinstance(serie, list) or not serie:
        raise Errore("⟦convertitore.grafico_series⟧")
    pulite = []
    for i, s in enumerate(serie):
        if not isinstance(s, dict) or not isinstance(s.get("values"), list):
            raise Errore(f"⟦convertitore.grafico_serie|i=i + 1⟧")
        valori = [numero(v, f"⟦convertitore.serie_valore|i=s.get('name', i + 1)|j=j + 1⟧") for j, v in enumerate(s["values"])]
        if len(valori) != len(x):
            raise Errore(f"⟦convertitore.serie_lunga|i=s.get('name', i + 1)|valori=len(valori)|x=len(x)⟧")
        pulite.append({"name": str(s.get("name") or f"⟦convertitore.serie|i=i + 1⟧"), "values": valori})
    if tipo in ("pie", "donut") and len(pulite) > 1:
        pulite = pulite[:1]
    if tipo == "scatter":
        x = [numero(v, f"⟦convertitore.x_valore|j=j + 1⟧") for j, v in enumerate(x)]
    return {"type": tipo, "title": str(spec.get("title") or ""), "x": x, "series": pulite,
            "x_label": str(spec.get("x_label") or ""), "y_label": str(spec.get("y_label") or "")}


def grafico_matplotlib(g, percorso, fmt):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    plt.rcParams.update({"font.family": ["Liberation Sans", "DejaVu Sans"], "font.size": 10.5,
                         "axes.spines.top": False, "axes.spines.right": False, "svg.fonttype": "none"})
    tipo, x, serie = g["type"], g["x"], g["series"]
    fig, ax = plt.subplots(figsize=(8, 4.6))
    ax.set_axisbelow(True)
    etichette = [str(v) for v in x]
    pos = list(range(len(x)))
    if tipo in ("pie", "donut"):
        valori = serie[0]["values"]
        ax.pie(valori, labels=etichette, colors=(COLORI * 10)[:len(valori)], autopct="%1.1f%%", startangle=90,
               counterclock=False, pctdistance=0.78 if tipo == "donut" else 0.6, wedgeprops={"width": 0.45, "edgecolor": "white"} if tipo == "donut" else {"edgecolor": "white"})
        ax.axis("equal")
    elif tipo in ("bar", "barh"):
        n = len(serie)
        larghezza = 0.8 / n
        for i, s in enumerate(serie):
            spost = [p - 0.4 + larghezza * (i + 0.5) for p in pos]
            if tipo == "bar":
                ax.bar(spost, s["values"], larghezza, label=s["name"], color=COLORI[i % len(COLORI)])
            else:
                ax.barh(spost, s["values"], larghezza, label=s["name"], color=COLORI[i % len(COLORI)])
        if tipo == "bar":
            ax.set_xticks(pos, etichette, rotation=30 if max(map(len, etichette)) > 8 else 0, ha="right" if max(map(len, etichette)) > 8 else "center")
            ax.grid(axis="y", alpha=0.3)
        else:
            ax.set_yticks(pos, etichette)
            ax.invert_yaxis()
            ax.grid(axis="x", alpha=0.3)
    elif tipo == "stacked_bar":
        base = [0.0] * len(x)
        for i, s in enumerate(serie):
            ax.bar(pos, s["values"], 0.65, bottom=base, label=s["name"], color=COLORI[i % len(COLORI)])
            base = [b + v for b, v in zip(base, s["values"])]
        ax.set_xticks(pos, etichette, rotation=30 if max(map(len, etichette)) > 8 else 0, ha="right" if max(map(len, etichette)) > 8 else "center")
        ax.grid(axis="y", alpha=0.3)
    elif tipo in ("line", "area"):
        for i, s in enumerate(serie):
            ax.plot(pos, s["values"], marker="o" if len(x) <= 30 else None, linewidth=2, label=s["name"], color=COLORI[i % len(COLORI)])
            if tipo == "area":
                ax.fill_between(pos, s["values"], alpha=0.15, color=COLORI[i % len(COLORI)])
        passo = max(1, len(x) // 12)
        ax.set_xticks(pos[::passo], etichette[::passo], rotation=30 if max(map(len, etichette)) > 6 else 0, ha="right" if max(map(len, etichette)) > 6 else "center")
        ax.grid(alpha=0.3)
    elif tipo == "scatter":
        for i, s in enumerate(serie):
            ax.scatter(x, s["values"], label=s["name"], color=COLORI[i % len(COLORI)], alpha=0.8)
        ax.grid(alpha=0.3)
    if g["title"]:
        ax.set_title(g["title"], fontsize=13, fontweight="bold", loc="left")
    if tipo not in ("pie", "donut"):
        ax.set_xlabel(g["x_label"])
        ax.set_ylabel(g["y_label"])
        if len(serie) > 1:
            ax.legend(frameon=False)
    fig.tight_layout()
    fig.savefig(percorso, format=fmt, dpi=200 if fmt == "png" else None, facecolor="white")
    plt.close(fig)


CHARTJS = "/usr/lib/node_modules/chart.js/dist/chart.umd.min.js"


def config_chartjs(g):
    """Configurazione di Chart.js (stessa palette dei grafici statici)."""
    tipo, x, serie = g["type"], g["x"], g["series"]
    base = {"bar": "bar", "barh": "bar", "stacked_bar": "bar", "line": "line", "area": "line",
            "pie": "pie", "donut": "doughnut", "scatter": "scatter"}[tipo]
    insiemi = []
    for i, s in enumerate(serie):
        colore = COLORI[i % len(COLORI)]
        d = {"label": s["name"], "data": s["values"], "backgroundColor": colore, "borderColor": colore}
        if tipo in ("pie", "donut"):
            d.update({"backgroundColor": (COLORI * 10)[:len(x)], "borderColor": "#fff"})
        elif tipo in ("line", "area"):
            d.update({"tension": 0.25, "pointRadius": 3 if len(x) <= 30 else 0, "borderWidth": 2.5,
                      "fill": "origin" if tipo == "area" else False, "backgroundColor": colore + "26"})
        elif tipo == "scatter":
            d["data"] = [{"x": a, "y": b} for a, b in zip(x, s["values"])]
        insiemi.append(d)
    opzioni = {"responsive": True, "maintainAspectRatio": False,
               "plugins": {"title": {"display": bool(g["title"]), "text": g["title"], "align": "start", "font": {"size": 17}},
                           "legend": {"display": len(serie) > 1 or tipo in ("pie", "donut"), "position": "bottom"}}}
    if tipo not in ("pie", "donut"):
        opzioni["scales"] = {"x": {"title": {"display": bool(g["x_label"]), "text": g["x_label"]}, "stacked": tipo == "stacked_bar"},
                             "y": {"title": {"display": bool(g["y_label"]), "text": g["y_label"]}, "stacked": tipo == "stacked_bar"}}
        if tipo == "barh":
            opzioni["indexAxis"] = "y"
    dati = {"datasets": insiemi} if tipo == "scatter" else {"labels": x, "datasets": insiemi}
    return {"type": base, "data": dati, "options": opzioni}


def div_grafico(g, ident):
    return (f'<div class="grafico" style="position:relative;width:100%;height:440px"><canvas id="{ident}"></canvas></div>\n'
            f"<script>new Chart(document.getElementById({json.dumps(ident)}), {json.dumps(config_chartjs(g), ensure_ascii=False)});</script>")


def script_chartjs():
    with open(CHARTJS, encoding="utf-8") as f:
        return "<script>" + f.read() + "</script>"


# ----------------------------------------------------------------------------------------------------------
# diagrammi
# ----------------------------------------------------------------------------------------------------------
# Etichette dei flowchart con caratteri che Mermaid legge come forme o separatori: vanno fra virgolette.
_NODO = re.compile(r'(\b[\w-]+)\[(?![\[(/\\"])([^\[\]"\n]*?[(){}|][^\[\]"\n]*?)\]')
_ARCO = re.compile(r'\|(?!")([^|"\n]*?[(){}\[\]][^|"\n]*?)\|')
_ROMBO = re.compile(r'(\b[\w-]+)\{(?![{"])([^{}"\n]*?[()|\[\]][^{}"\n]*?)\}')


def ripara_mermaid(sorgente):
    """Mette fra virgolette le etichette di nodi e archi con ( ) { } | [ ] nei flowchart. Solo graph/flowchart:
    negli altri tipi | e le parentesi hanno altri significati (classDiagram, sequenceDiagram...)."""
    prima = next((l.strip() for l in sorgente.splitlines() if l.strip() and not l.strip().startswith("%%")), "")
    if not re.match(r"(graph|flowchart)\b", prima):
        return sorgente
    righe = []
    for l in sorgente.splitlines():
        l = _NODO.sub(lambda m: f'{m.group(1)}["{m.group(2)}"]', l)
        l = _ARCO.sub(lambda m: f'|"{m.group(1)}"|', l)
        l = _ROMBO.sub(lambda m: f'{m.group(1)}{{"{m.group(2)}"}}', l)
        righe.append(l)
    return "\n".join(righe)


def _mmdc(sorgente, base, percorso, fmt, cartella):
    with open(base + ".mmd", "w") as f:
        f.write(sorgente)
    cmd = ["mmdc", "-q", "-i", base + ".mmd", "-o", percorso, "-p", os.path.join(QUI, "puppeteer.json"), "-c", os.path.join(QUI, "mermaid.json"), "-b", "white"]
    if fmt == "png":
        cmd += ["-s", "2"]
    esegui(cmd, cartella, 120, {"HOME": "/tmp"})


SVG_NS = "http://www.w3.org/2000/svg"


def pulisci_svg(sorgente):
    """SVG scritto dal modello per figure esatte.
    Controlla che sia XML valido e toglie script, foreignObject, attributi on* e collegamenti esterni."""
    import xml.etree.ElementTree as ET
    ET.register_namespace("", SVG_NS)
    ET.register_namespace("xlink", "http://www.w3.org/1999/xlink")
    testo = sorgente.strip()
    testo = testo[testo.find("<svg"):] if "<svg" in testo else testo
    # «α + β < 180°» o «A & B» nel testo rendono l'XML non valido: si scappano
    testo = re.sub(r"&(?!(?:[A-Za-z][A-Za-z0-9]*|#[0-9]+|#x[0-9A-Fa-f]+);)", "&amp;", testo)
    testo = re.sub(r"<(?![A-Za-z/!?])", "&lt;", testo)
    if "xmlns=" not in testo.split(">", 1)[0]:
        testo = testo.replace("<svg", f'<svg xmlns="{SVG_NS}"', 1)
    try:
        radice = ET.fromstring(testo)
    except ET.ParseError as e:
        raise Errore(f"⟦convertitore.svg_non_valido|e=e⟧") from None
    if radice.tag.split("}")[-1] != "svg":
        raise Errore("⟦convertitore.svg_radice⟧")
    for padre in list(radice.iter()):
        for figlio in list(padre):
            if figlio.tag.split("}")[-1].lower() in ("script", "foreignobject"):
                padre.remove(figlio)
    for el in radice.iter():
        for k in list(el.attrib):
            v = el.attrib[k].strip().lower()
            if k.split("}")[-1].lower().startswith("on") or (k.split("}")[-1] == "href" and not (v.startswith("#") or v.startswith("data:image/"))):
                del el.attrib[k]
    if not radice.get("viewBox") and not (radice.get("width") and radice.get("height")):
        radice.set("viewBox", "0 0 800 600")
    # Gemma scrive anche viewBox="-5 -5 15 15" senza width/height, e il PNG uscirebbe di 30 px: senza
    # dimensioni in pixel, o con dimensioni piccole, il lato lungo diventa 1000 px (rsvg-convert -z 2 → PNG da 2000)
    try:
        vb = [float(x) for x in re.split(r"[\s,]+", (radice.get("viewBox") or "").strip())]
    except ValueError:
        vb = []
    def _px(v):
        m = re.fullmatch(r"\s*([0-9.]+)\s*(px)?\s*", v or "")
        return float(m.group(1)) if m else None
    w, h = _px(radice.get("width")), _px(radice.get("height"))
    if len(vb) == 4 and vb[2] > 0 and vb[3] > 0 and (w is None or h is None or max(w, h) < 600):
        k = 1000 / max(vb[2], vb[3])
        radice.set("width", f"{vb[2] * k:.0f}")
        radice.set("height", f"{vb[3] * k:.0f}")
    return ET.tostring(radice, encoding="unicode")


def diagramma(linguaggio, sorgente, percorso, fmt, cartella):
    base = os.path.splitext(percorso)[0]
    if linguaggio == "mermaid":
        try:
            _mmdc(sorgente, base, percorso, fmt, cartella)
        except Errore as e:
            riparato = ripara_mermaid(sorgente)
            if riparato == sorgente:
                raise Errore(f"{e} (Mermaid: put labels containing ( ) or other symbols in double quotes, "
                             'e.g. A["Text (x)"] and -->|"label"|)') from None
            try:
                _mmdc(riparato, base, percorso, fmt, cartella)   # il .mmd salvato resta quello riparato
            except Errore:
                with open(base + ".mmd", "w") as f:
                    f.write(sorgente)
                raise Errore(f"{e} (Mermaid: put labels containing ( ) or other symbols in double quotes, "
                             'e.g. A["Text (x)"] and -->|"label"|)') from None
    elif linguaggio in ("graphviz", "dot"):
        with open(base + ".dot", "w") as f:
            f.write(sorgente)
        esegui(["dot", f"-T{fmt}", *(["-Gdpi=200"] if fmt == "png" else []), "-o", percorso, base + ".dot"], cartella, 60)
    elif linguaggio == "svg":
        with open(base + ".svg", "w") as f:
            f.write(pulisci_svg(sorgente))
        if fmt == "png":
            esegui(["rsvg-convert", "-z", "2", "-b", "white", "-o", percorso, base + ".svg"], cartella, 60)
    else:
        raise Errore(f"⟦convertitore.diagramma_linguaggio|linguaggio=linguaggio⟧")
    if not os.path.exists(percorso) or os.path.getsize(percorso) == 0:
        raise Errore("⟦convertitore.diagramma_vuoto⟧")


# ----------------------------------------------------------------------------------------------------------
# documenti
# ----------------------------------------------------------------------------------------------------------
BLOCCO = re.compile(r"^(?P<rec>```+|~~~+)[ \t]*\{?\.?(?P<lin>mermaid|dot|graphviz|chart|grafico)\}?[ \t]*\n(?P<src>.*?)\n(?P=rec)[ \t]*$",
                    re.S | re.M)


def prepara_markdown(md, fmt, cartella, avvisi):
    """Sostituisce i blocchi mermaid/dot/chart con figure. Restituisce (markdown, serve_chartjs)."""
    serve_chartjs = False
    contatore = [0]
    formato_img = "svg" if fmt in ("html", "pdf") else "png"

    def sostituisci(m):
        nonlocal serve_chartjs
        contatore[0] += 1
        n, lin, src = contatore[0], m.group("lin"), m.group("src")
        nome = "⟦convertitore.nome_figura⟧" + f"-{n}.{formato_img}"
        try:
            if lin in ("chart", "grafico"):
                g = valida_grafico(src)
                if fmt == "html":
                    serve_chartjs = True
                    return "\n```{=html}\n" + div_grafico(g, f"grafico-{n}") + "\n```\n"
                grafico_matplotlib(g, os.path.join(cartella, nome), formato_img)
            else:
                diagramma("mermaid" if lin == "mermaid" else "graphviz", src, os.path.join(cartella, nome), formato_img, cartella)
        except Errore as e:
            avvisi.append(f"⟦convertitore.figura_no|n=n|lin=lin|e=e⟧")
            return m.group(0)
        return f"\n![]({nome})\n"

    return BLOCCO.sub(sostituisci, md), serve_chartjs


def documento(lav, cartella, avvisi):
    fmt = str(lav.get("format") or "pdf").lower().lstrip(".")
    if fmt not in ("pdf", "docx", "odt", "html", "md", "pptx"):
        raise Errore(f"⟦convertitore.formato_documento|fmt=fmt⟧")
    titolo = str(lav.get("title") or "").strip() or "⟦convertitore.titolo_documento⟧"
    md = str(lav.get("markdown") or "")
    if not md.strip():
        raise Errore("⟦convertitore.testo_vuoto⟧")
    if not re.match(r"\s*#\s", md):
        md = f"# {titolo}\n\n{md}"
    nome = nome_file(lav.get("filename") or titolo)
    uscita = os.path.join(cartella, f"{nome}.{fmt}")
    if fmt == "md":
        with open(uscita, "w", encoding="utf-8") as f:
            f.write(md.rstrip() + "\n")
        return [uscita]
    sorgente = os.path.join(cartella, f"{nome}.md")
    with open(sorgente, "w", encoding="utf-8") as f:
        f.write(md.rstrip() + "\n")
    md, serve_chartjs = prepara_markdown(md, fmt, cartella, avvisi)
    with open(os.path.join(cartella, "sorgente.md"), "w", encoding="utf-8") as f:
        f.write(md)
    shutil.copy(os.path.join(QUI, "stile.css"), os.path.join(cartella, "stile.css"))
    base = ["pandoc", "sorgente.md", "-f", "markdown+emoji-implicit_figures", "--resource-path", cartella,
            "-M", f"pagetitle={titolo}", "-M", f"lang={lav.get('language') or '@@LINGUA@@'}"]
    if fmt == "html":
        extra = []
        if serve_chartjs:
            with open(os.path.join(cartella, "chartjs.html"), "w") as f:
                f.write(script_chartjs())
            extra = ["-H", "chartjs.html"]
        esegui(base + ["-t", "html5", "-s", "--embed-resources", "--css", "stile.css", *extra, "-o", uscita], cartella)
    elif fmt == "pdf":
        esegui(base + ["-t", "html5", "-s", "--css", "stile.css", "-o", "pagina.html"], cartella)
        esegui(["weasyprint", "-q", "pagina.html", uscita], cartella, 240)
    else:  # docx, odt, pptx
        esegui(base + ["-o", uscita], cartella)
    for temporaneo in ("sorgente.md", "stile.css", "pagina.html", "chartjs.html"):
        if os.path.exists(os.path.join(cartella, temporaneo)):
            os.remove(os.path.join(cartella, temporaneo))
    return [uscita, sorgente]


# ----------------------------------------------------------------------------------------------------------
# fogli di calcolo
# ----------------------------------------------------------------------------------------------------------
def nome_foglio(testo, usati):
    s = re.sub(r"[\[\]:*?/\\]", " ", str(testo or "⟦convertitore.titolo_foglio⟧")).strip()[:31] or "⟦convertitore.titolo_foglio⟧"
    base, i = s, 2
    while s.lower() in usati:
        s = f"{base[:28]} {i}"
        i += 1
    usati.add(s.lower())
    return s


def valore_cella(v):
    if v is None or isinstance(v, (bool, int, float)):
        return v
    if isinstance(v, (list, dict)):
        return json.dumps(v, ensure_ascii=False)
    return str(v)


def colonna(c, n_colonne):
    """«B», 2 o «Totale» (intestazione) -> indice 1-based."""
    from openpyxl.utils import column_index_from_string
    if isinstance(c, int):
        return c
    if isinstance(c, str) and re.fullmatch(r"[A-Za-z]{1,3}", c):
        return column_index_from_string(c.upper())
    return None


def foglio(lav, cartella, avvisi):
    fmt = str(lav.get("format") or "xlsx").lower().lstrip(".")
    if fmt not in ("xlsx", "ods", "csv"):
        raise Errore(f"⟦convertitore.formato_foglio|fmt=fmt⟧")
    fogli = lav.get("sheets") or []
    if isinstance(fogli, dict):
        fogli = [fogli]
    if not fogli or not all(isinstance(f, dict) and isinstance(f.get("rows"), list) for f in fogli):
        raise Errore("⟦convertitore.fogli⟧")
    titolo = str(lav.get("title") or "⟦convertitore.titolo_foglio⟧")
    nome = nome_file(lav.get("filename") or titolo, "⟦convertitore.nome_foglio⟧")
    if fmt == "csv":
        usciti = []
        for i, f in enumerate(fogli):
            suffisso = "" if len(fogli) == 1 else "-" + nome_file(f.get("name") or "⟦convertitore.nome_foglio⟧" + f"-{i + 1}")
            p = os.path.join(cartella, f"{nome}{suffisso}.csv")
            with open(p, "w", newline="", encoding="utf-8") as fh:
                w = csv.writer(fh)
                for riga in f["rows"]:
                    w.writerow([("" if v is None else valore_cella(v)) for v in (riga if isinstance(riga, list) else [riga])])
            usciti.append(p)
        return usciti

    from openpyxl import Workbook
    from openpyxl.chart import AreaChart, BarChart, LineChart, PieChart, Reference, ScatterChart, Series
    from openpyxl.styles import Alignment, Font, PatternFill
    from openpyxl.utils import get_column_letter

    wb = Workbook()
    wb.remove(wb.active)
    usati = set()
    for f in fogli:
        ws = wb.create_sheet(nome_foglio(f.get("name"), usati))
        righe = [r if isinstance(r, list) else [r] for r in f["rows"]]
        for r in righe:
            ws.append([valore_cella(v) for v in r])
        n_col = max((len(r) for r in righe), default=0)
        if not righe or not n_col:
            continue
        intestazione = f.get("header", True) is not False
        if intestazione:
            for cella in ws[1]:
                cella.font = Font(bold=True, color="FFFFFF")
                cella.fill = PatternFill("solid", fgColor="0B5CAD")
                cella.alignment = Alignment(vertical="center", wrap_text=True)
            ws.freeze_panes = "A2"
            if len(righe) > 1:
                ws.auto_filter.ref = f"A1:{get_column_letter(n_col)}{len(righe)}"
        for c in range(1, n_col + 1):
            lunghezza = max((len(str(r[c - 1])) for r in righe if len(r) >= c and r[c - 1] is not None
                             and not str(r[c - 1]).startswith("=")), default=8)
            ws.column_dimensions[get_column_letter(c)].width = min(max(10, lunghezza + 2), 60)
            if any(isinstance(r[c - 1], float) for r in righe[1:] if len(r) >= c):
                for (cella,) in ws.iter_rows(min_row=2, min_col=c, max_col=c):
                    if isinstance(cella.value, float):
                        cella.number_format = "#,##0.00"
        g = f.get("chart")
        if g and intestazione and len(righe) > 1:
            try:
                tipo = str(g.get("type") or "bar").lower()
                cx = colonna(g.get("x_column", 1), n_col) or 1
                cy = [colonna(c, n_col) for c in (g.get("y_columns") or [])]
                cy = [c for c in cy if c] or [c for c in range(1, n_col + 1) if c != cx and
                                              all(isinstance(r[c - 1], (int, float)) or (isinstance(r[c - 1], str) and r[c - 1].startswith("="))
                                                  for r in righe[1:] if len(r) >= c)]
                if not cy:
                    raise Errore("⟦convertitore.nessuna_colonna⟧")
                classi = {"bar": BarChart, "barh": BarChart, "stacked_bar": BarChart, "line": LineChart, "area": AreaChart,
                          "pie": PieChart, "donut": PieChart, "scatter": ScatterChart}
                ch = classi.get(tipo, BarChart)()
                if tipo == "barh":
                    ch.type = "bar"
                if tipo == "stacked_bar":
                    ch.grouping, ch.overlap = "stacked", 100
                ch.title = g.get("title") or None
                ch.width, ch.height = 18, 9
                ultima = len(righe)
                categorie = Reference(ws, min_col=cx, min_row=2, max_row=ultima)
                if tipo == "scatter":
                    for c in cy:
                        s = Series(Reference(ws, min_col=c, min_row=1, max_row=ultima), categorie, title_from_data=True)
                        s.marker.symbol, s.graphicalProperties.line.noFill = "circle", True
                        ch.series.append(s)
                else:
                    for c in (cy[:1] if tipo in ("pie", "donut") else cy):
                        ch.add_data(Reference(ws, min_col=c, min_row=1, max_row=ultima), titles_from_data=True)
                    ch.set_categories(categorie)
                if tipo not in ("pie", "donut"):
                    ch.x_axis.title = g.get("x_label") or None
                    ch.y_axis.title = g.get("y_label") or None
                ws.add_chart(ch, f"{get_column_letter(n_col + 2)}2")
            except Errore as e:
                avvisi.append(f"⟦convertitore.foglio_grafico|title=ws.title|e=e⟧")
    if lav.get("title"):
        wb.properties.title = titolo
    xlsx = os.path.join(cartella, f"{nome}.xlsx")
    wb.save(xlsx)
    if fmt == "xlsx":
        return [xlsx]
    esegui(["soffice", "-env:UserInstallation=file:///home/user/.config/libreoffice-documenti", "--headless", "--norestore",
            "--convert-to", "ods", "--outdir", cartella, xlsx], cartella, 180)
    os.remove(xlsx)
    return [os.path.join(cartella, f"{nome}.ods")]


# ----------------------------------------------------------------------------------------------------------
# grafici e diagrammi da soli
# ----------------------------------------------------------------------------------------------------------
def formati(lav, validi, predefiniti):
    f = lav.get("formats") or lav.get("format") or predefiniti
    if isinstance(f, str):
        f = re.split(r"[,\s]+", f)
    f = [str(x).lower().lstrip(".") for x in f if str(x).strip()]
    sbagliati = [x for x in f if x not in validi]
    if sbagliati:
        raise Errore(f"⟦convertitore.formati|sbagliati=', '.join(sbagliati)|validi=', '.join(validi)⟧")
    return list(dict.fromkeys(f)) or predefiniti


def grafico(lav, cartella, avvisi):
    g = valida_grafico(lav.get("chart") or lav.get("spec") or {})
    if lav.get("title") and not g["title"]:
        g["title"] = str(lav["title"])
    nome = nome_file(lav.get("filename") or g["title"] or "⟦convertitore.nome_grafico⟧", "⟦convertitore.nome_grafico⟧")
    spec = os.path.join(cartella, f"{nome}.json")
    with open(spec, "w", encoding="utf-8") as f:
        json.dump(g, f, ensure_ascii=False, indent=1)
    usciti = []
    for fmt in formati(lav, ["html", "svg", "png"], ["html", "svg", "png"]):
        p = os.path.join(cartella, f"{nome}.{fmt}")
        if fmt == "html":
            pagina = ("<!DOCTYPE html>\n<html lang=\"@@LINGUA@@\"><head><meta charset=\"utf-8\">"
                      f"<title>{html.escape(g['title'] or nome)}</title>"
                      "<meta name=\"viewport\" content=\"width=device-width, initial-scale=1\">"
                      "<style>body{font-family:'Liberation Sans','DejaVu Sans',sans-serif;margin:1.5em auto;max-width:1000px;padding:0 1em}</style>"
                      + script_chartjs() + "</head><body>\n" + div_grafico(g, "grafico") + "\n</body></html>\n")
            with open(p, "w", encoding="utf-8") as f:
                f.write(pagina)
        else:
            grafico_matplotlib(g, p, fmt)
        usciti.append(p)
    return usciti + [spec]


def diagramma_solo(lav, cartella, avvisi):
    linguaggio = str(lav.get("language") or "mermaid").lower()
    sorgente = str(lav.get("source") or "").strip()
    if not sorgente:
        raise Errore("⟦convertitore.sorgente_vuoto⟧")
    sorgente = re.sub(r"^```\w*\s*\n|\n```\s*$", "", sorgente)
    nome = nome_file(lav.get("filename") or lav.get("title") or "⟦convertitore.nome_diagramma⟧", "⟦convertitore.nome_diagramma⟧")
    usciti = []
    for fmt in formati(lav, ["svg", "png"], ["svg", "png"]):
        p = os.path.join(cartella, f"{nome}.{fmt}")
        diagramma(linguaggio, sorgente, p, fmt, cartella)
        usciti.append(p)
    if linguaggio == "svg":   # il sorgente è l'SVG stesso
        return usciti
    return usciti + [os.path.join(cartella, nome + (".mmd" if linguaggio == "mermaid" else ".dot"))]


# ----------------------------------------------------------------------------------------------------------
# esportazione di un messaggio della chat (azione "📥 Export files")
# ----------------------------------------------------------------------------------------------------------
ESTENSIONI = {"python": "py", "py": "py", "javascript": "js", "js": "js", "typescript": "ts", "ts": "ts", "json": "json",
              "csv": "csv", "yaml": "yaml", "yml": "yaml", "bash": "sh", "sh": "sh", "shell": "sh", "zsh": "sh",
              "sql": "sql", "xml": "xml", "css": "css", "markdown": "md", "md": "md", "latex": "tex", "tex": "tex",
              "c": "c", "cpp": "cpp", "c++": "cpp", "csharp": "cs", "cs": "cs", "java": "java", "go": "go", "rust": "rs",
              "toml": "toml", "ini": "ini", "powershell": "ps1", "ps1": "ps1", "dockerfile": "Dockerfile", "php": "php",
              "ruby": "rb", "kotlin": "kt", "swift": "swift", "r": "r", "lua": "lua", "text": "txt", "txt": "txt",
              "plaintext": "txt", "": "txt"}
BLOCCO_GENERICO = re.compile(r"^(?P<rec>```+|~~~+)[ \t]*\{?\.?(?P<lin>[\w+#.-]*)\}?[^\n]*\n(?P<src>.*?)\n(?P=rec)[ \t]*$", re.S | re.M)


def esporta(lav, cartella, avvisi):
    md = str(lav.get("markdown") or "")
    if not md.strip():
        raise Errore("⟦convertitore.messaggio_vuoto⟧")
    nome = nome_file(lav.get("title") or "⟦convertitore.nome_messaggio⟧", "⟦convertitore.nome_messaggio⟧")
    usciti = []
    p = os.path.join(cartella, f"{nome}.md")
    with open(p, "w", encoding="utf-8") as f:
        f.write(md.rstrip() + "\n")
    usciti.append(p)
    contatori = {}
    for m in BLOCCO_GENERICO.finditer(md):
        lin, src = m.group("lin").lower(), m.group("src")
        tipo = {"graphviz": "dot", "grafico": "chart"}.get(lin, lin)
        contatori[tipo] = contatori.get(tipo, 0) + 1
        base = (tipo or "⟦convertitore.nome_testo⟧") + f"-{contatori[tipo]}"
        try:
            if tipo in ("mermaid", "dot"):
                for fmt in ("svg", "png"):
                    q = os.path.join(cartella, f"{base}.{fmt}")
                    diagramma("mermaid" if tipo == "mermaid" else "graphviz", src, q, fmt, cartella)
                    usciti.append(q)
                usciti.append(os.path.join(cartella, f"{base}.{'mmd' if tipo == 'mermaid' else 'dot'}"))
            elif tipo == "chart":
                usciti += grafico({"chart": src, "filename": base}, cartella, avvisi)
            elif tipo == "svg" or (tipo in ("xml", "html") and src.lstrip().startswith("<svg")):
                q = os.path.join(cartella, f"{base}.svg")
                with open(q, "w", encoding="utf-8") as f:
                    f.write(src)
                esegui(["rsvg-convert", "-z", "2", "-b", "white", "-o", q[:-4] + ".png", q], cartella, 60)
                usciti += [q, q[:-4] + ".png"]
            elif tipo == "html":
                q = os.path.join(cartella, f"{base}.html")
                with open(q, "w", encoding="utf-8") as f:
                    f.write(src if "<html" in src.lower() else f"<!DOCTYPE html><html><head><meta charset=\"utf-8\"></head><body>\n{src}\n</body></html>\n")
                usciti.append(q)
            else:
                est = ESTENSIONI.get(tipo, "txt")
                q = os.path.join(cartella, base if est == "Dockerfile" else f"{base}.{est}")
                with open(q, "w", encoding="utf-8") as f:
                    f.write(src.rstrip() + "\n")
                usciti.append(q)
        except Errore as e:
            avvisi.append(f"⟦convertitore.blocco_no|base=base|e=e⟧")
    if lav.get("pdf", True):
        try:
            usciti.append(documento({"format": "pdf", "title": lav.get("title") or "⟦convertitore.titolo_messaggio⟧", "markdown": md,
                                     "filename": nome}, cartella, avvisi)[0])
        except Errore as e:
            avvisi.append(f"⟦convertitore.pdf_no|e=e⟧")
    return usciti


def main():
    cartella = os.path.abspath(sys.argv[1])
    avvisi = []
    try:
        with open(os.path.join(cartella, "lavoro.json"), encoding="utf-8") as f:
            lav = json.load(f)
        funzioni = {"document": documento, "spreadsheet": foglio, "chart": grafico, "diagram": diagramma_solo, "export": esporta}
        if lav.get("kind") not in funzioni:
            raise Errore(f"⟦convertitore.kind|kind=lav.get('kind')⟧")
        usciti = funzioni[lav["kind"]](lav, cartella, avvisi)
        risultato = {"files": [{"path": p, "name": os.path.basename(p),
                                "mime": MIME.get(os.path.splitext(p)[1].lstrip("."), "text/plain" if os.path.splitext(p)[1].lstrip(".") in ESTENSIONI.values() or os.path.basename(p) == "Dockerfile" else "application/octet-stream"),
                                "size": os.path.getsize(p)} for p in usciti], "warnings": avvisi}
    except Errore as e:
        risultato = {"error": str(e), "warnings": avvisi}
    except Exception as e:  # imprevisto: tipo e messaggio, senza traceback lungo
        risultato = {"error": f"⟦convertitore.imprevisto|name=type(e).__name__|e=e⟧", "warnings": avvisi}
    print("RISULTATO " + json.dumps(risultato, ensure_ascii=False), flush=True)


if __name__ == "__main__":
    main()
