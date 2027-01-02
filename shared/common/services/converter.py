#!/usr/bin/env python3
"""Converter of the "📄 Documents" tool of Open WebUI (container `strumenti`, /opt/documents).

Usage: convert.py FOLDER      (FOLDER holds job.json, written by the tool with /files/write)
Writes the produced files into the same folder and prints one line «RESULT {json}»:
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

HERE = os.path.dirname(os.path.abspath(__file__))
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
COLORS = ["#0072B2", "#E69F00", "#009E73", "#D55E00", "#CC79A7", "#56B4E9", "#F0E442", "#555555"]
CHART_KINDS = {"bar", "barh", "stacked_bar", "line", "area", "pie", "donut", "scatter"}


class Error(Exception):
    """Errore da riferire al modello così com'è (deve poter correggere la richiesta)."""


def run(cmd, folder, deadline=180, env=None):
    try:
        r = subprocess.run(cmd, cwd=folder, capture_output=True, text=True, timeout=deadline,
                           env={**os.environ, **(env or {})})
    except subprocess.TimeoutExpired:
        raise Error(f"⟦converter.more_than_s_stopped|cmd=cmd[0]|deadline=deadline⟧")
    if r.returncode != 0:
        lines = [l for l in (r.stderr or r.stdout or "").strip().splitlines()
                 if l.strip() and not l.lstrip().startswith("at ") and "mermaid-cli-intercept" not in l]
        useful = [l for l in lines if re.search(r"error|expecting|line \d|^-+\^", l, re.I)]
        queue_ = (useful or lines)[-8:]
        raise Error(f"⟦converter.failed|cmd=os.path.basename(cmd[0])⟧" + " | ".join(queue_)[:1500])
    return r.stdout


def file_name(text, default="⟦converter.document⟧"):
    s = re.sub(r"[^\w\- ]+", "", str(text or ""), flags=re.U).strip()
    s = re.sub(r"\s+", "-", s)[:60].strip("-")
    return s or default


# ----------------------------------------------------------------------------------------------------------
# grafici
# ----------------------------------------------------------------------------------------------------------
def number(v, where):
    if isinstance(v, bool) or v is None:
        raise Error(f"⟦converter.number_needed_not|where=where|v=v!r⟧")
    if isinstance(v, (int, float)):
        return v
    try:
        return float(str(v).replace(",", "."))
    except ValueError:
        raise Error(f"⟦converter.not_number|where=where|v=v⟧")


def chart_validate(spec):
    if isinstance(spec, str):
        try:
            spec = json.loads(spec)
        except json.JSONDecodeError as e:
            raise Error(f"⟦converter.chart_invalid_json|e=e⟧")
    if not isinstance(spec, dict):
        raise Error("⟦converter.chart_json_object_type_x_series⟧")
    kind = str(spec.get("type") or "bar").lower()
    if kind not in CHART_KINDS:
        raise Error(f"⟦converter.chart_unknown_type_valid|kind=kind|tipi_grafico=', '.join(sorted(CHART_KINDS))⟧")
    x = spec.get("x") or spec.get("labels") or []
    series = spec.get("series") or []
    if isinstance(series, dict):
        series = [series]
    if not isinstance(x, list) or not x:
        raise Error("⟦converter.chart_x_must_list_not_empty⟧")
    if not isinstance(series, list) or not series:
        raise Error("⟦converter.chart_series⟧")
    clean = []
    for i, s in enumerate(series):
        if not isinstance(s, dict) or not isinstance(s.get("values"), list):
            raise Error(f"⟦converter.chart_series_must|i=i + 1⟧")
        values = [number(v, f"⟦converter.series_value|i=s.get('name', i + 1)|j=j + 1⟧") for j, v in enumerate(s["values"])]
        if len(values) != len(x):
            raise Error(f"⟦converter.long_series|i=s.get('name', i + 1)|values=len(values)|x=len(x)⟧")
        clean.append({"name": str(s.get("name") or f"⟦converter.series|i=i + 1⟧"), "values": values})
    if kind in ("pie", "donut") and len(clean) > 1:
        clean = clean[:1]
    if kind == "scatter":
        x = [number(v, f"⟦converter.x_value|j=j + 1⟧") for j, v in enumerate(x)]
    return {"type": kind, "title": str(spec.get("title") or ""), "x": x, "series": clean,
            "x_label": str(spec.get("x_label") or ""), "y_label": str(spec.get("y_label") or "")}


def matplotlib_chart(g, path, fmt):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    plt.rcParams.update({"font.family": ["Liberation Sans", "DejaVu Sans"], "font.size": 10.5,
                         "axes.spines.top": False, "axes.spines.right": False, "svg.fonttype": "none"})
    kind, x, series = g["type"], g["x"], g["series"]
    fig, ax = plt.subplots(figsize=(8, 4.6))
    ax.set_axisbelow(True)
    labels = [str(v) for v in x]
    pos = list(range(len(x)))
    if kind in ("pie", "donut"):
        values = series[0]["values"]
        ax.pie(values, labels=labels, colors=(COLORS * 10)[:len(values)], autopct="%1.1f%%", startangle=90,
               counterclock=False, pctdistance=0.78 if kind == "donut" else 0.6, wedgeprops={"width": 0.45, "edgecolor": "white"} if kind == "donut" else {"edgecolor": "white"})
        ax.axis("equal")
    elif kind in ("bar", "barh"):
        n = len(series)
        width = 0.8 / n
        for i, s in enumerate(series):
            offsets = [p - 0.4 + width * (i + 0.5) for p in pos]
            if kind == "bar":
                ax.bar(offsets, s["values"], width, label=s["name"], color=COLORS[i % len(COLORS)])
            else:
                ax.barh(offsets, s["values"], width, label=s["name"], color=COLORS[i % len(COLORS)])
        if kind == "bar":
            ax.set_xticks(pos, labels, rotation=30 if max(map(len, labels)) > 8 else 0, ha="right" if max(map(len, labels)) > 8 else "center")
            ax.grid(axis="y", alpha=0.3)
        else:
            ax.set_yticks(pos, labels)
            ax.invert_yaxis()
            ax.grid(axis="x", alpha=0.3)
    elif kind == "stacked_bar":
        base = [0.0] * len(x)
        for i, s in enumerate(series):
            ax.bar(pos, s["values"], 0.65, bottom=base, label=s["name"], color=COLORS[i % len(COLORS)])
            base = [b + v for b, v in zip(base, s["values"])]
        ax.set_xticks(pos, labels, rotation=30 if max(map(len, labels)) > 8 else 0, ha="right" if max(map(len, labels)) > 8 else "center")
        ax.grid(axis="y", alpha=0.3)
    elif kind in ("line", "area"):
        for i, s in enumerate(series):
            ax.plot(pos, s["values"], marker="o" if len(x) <= 30 else None, linewidth=2, label=s["name"], color=COLORS[i % len(COLORS)])
            if kind == "area":
                ax.fill_between(pos, s["values"], alpha=0.15, color=COLORS[i % len(COLORS)])
        step = max(1, len(x) // 12)
        ax.set_xticks(pos[::step], labels[::step], rotation=30 if max(map(len, labels)) > 6 else 0, ha="right" if max(map(len, labels)) > 6 else "center")
        ax.grid(alpha=0.3)
    elif kind == "scatter":
        for i, s in enumerate(series):
            ax.scatter(x, s["values"], label=s["name"], color=COLORS[i % len(COLORS)], alpha=0.8)
        ax.grid(alpha=0.3)
    if g["title"]:
        ax.set_title(g["title"], fontsize=13, fontweight="bold", loc="left")
    if kind not in ("pie", "donut"):
        ax.set_xlabel(g["x_label"])
        ax.set_ylabel(g["y_label"])
        if len(series) > 1:
            ax.legend(frameon=False)
    fig.tight_layout()
    fig.savefig(path, format=fmt, dpi=200 if fmt == "png" else None, facecolor="white")
    plt.close(fig)


CHARTJS = "/usr/lib/node_modules/chart.js/dist/chart.umd.min.js"


def config_chartjs(g):
    """Configurazione di Chart.js (stessa palette dei grafici statici)."""
    kind, x, series = g["type"], g["x"], g["series"]
    base = {"bar": "bar", "barh": "bar", "stacked_bar": "bar", "line": "line", "area": "line",
            "pie": "pie", "donut": "doughnut", "scatter": "scatter"}[kind]
    sets = []
    for i, s in enumerate(series):
        color = COLORS[i % len(COLORS)]
        d = {"label": s["name"], "data": s["values"], "backgroundColor": color, "borderColor": color}
        if kind in ("pie", "donut"):
            d.update({"backgroundColor": (COLORS * 10)[:len(x)], "borderColor": "#fff"})
        elif kind in ("line", "area"):
            d.update({"tension": 0.25, "pointRadius": 3 if len(x) <= 30 else 0, "borderWidth": 2.5,
                      "fill": "origin" if kind == "area" else False, "backgroundColor": color + "26"})
        elif kind == "scatter":
            d["data"] = [{"x": a, "y": b} for a, b in zip(x, s["values"])]
        sets.append(d)
    options = {"responsive": True, "maintainAspectRatio": False,
               "plugins": {"title": {"display": bool(g["title"]), "text": g["title"], "align": "start", "font": {"size": 17}},
                           "legend": {"display": len(series) > 1 or kind in ("pie", "donut"), "position": "bottom"}}}
    if kind not in ("pie", "donut"):
        options["scales"] = {"x": {"title": {"display": bool(g["x_label"]), "text": g["x_label"]}, "stacked": kind == "stacked_bar"},
                             "y": {"title": {"display": bool(g["y_label"]), "text": g["y_label"]}, "stacked": kind == "stacked_bar"}}
        if kind == "barh":
            options["indexAxis"] = "y"
    data = {"datasets": sets} if kind == "scatter" else {"labels": x, "datasets": sets}
    return {"type": base, "data": data, "options": options}


def chart_div(g, ident):
    return (f'<div class="chart" style="position:relative;width:100%;height:440px"><canvas id="{ident}"></canvas></div>\n'
            f"<script>new Chart(document.getElementById({json.dumps(ident)}), {json.dumps(config_chartjs(g), ensure_ascii=False)});</script>")


def script_chartjs():
    with open(CHARTJS, encoding="utf-8") as f:
        return "<script>" + f.read() + "</script>"


# ----------------------------------------------------------------------------------------------------------
# diagrammi
# ----------------------------------------------------------------------------------------------------------
# Etichette dei flowchart con caratteri che Mermaid legge come forme o separatori: vanno fra virgolette.
_NODE = re.compile(r'(\b[\w-]+)\[(?![\[(/\\"])([^\[\]"\n]*?[(){}|][^\[\]"\n]*?)\]')
_ARC = re.compile(r'\|(?!")([^|"\n]*?[(){}\[\]][^|"\n]*?)\|')
_DIAMOND = re.compile(r'(\b[\w-]+)\{(?![{"])([^{}"\n]*?[()|\[\]][^{}"\n]*?)\}')


def repair_mermaid(source):
    """Mette fra virgolette le etichette di nodi e archi con ( ) { } | [ ] nei flowchart. Solo graph/flowchart:
    negli altri tipi | e le parentesi hanno altri significati (classDiagram, sequenceDiagram...)."""
    before = next((l.strip() for l in source.splitlines() if l.strip() and not l.strip().startswith("%%")), "")
    if not re.match(r"(graph|flowchart)\b", before):
        return source
    lines = []
    for l in source.splitlines():
        l = _NODE.sub(lambda m: f'{m.group(1)}["{m.group(2)}"]', l)
        l = _ARC.sub(lambda m: f'|"{m.group(1)}"|', l)
        l = _DIAMOND.sub(lambda m: f'{m.group(1)}{{"{m.group(2)}"}}', l)
        lines.append(l)
    return "\n".join(lines)


def _mmdc(source, base, path, fmt, folder):
    with open(base + ".mmd", "w") as f:
        f.write(source)
    cmd = ["mmdc", "-q", "-i", base + ".mmd", "-o", path, "-p", os.path.join(HERE, "puppeteer.json"), "-c", os.path.join(HERE, "mermaid.json"), "-b", "white"]
    if fmt == "png":
        cmd += ["-s", "2"]
    run(cmd, folder, 120, {"HOME": "/tmp"})


SVG_NS = "http://www.w3.org/2000/svg"


def clean_svg(source):
    """SVG scritto dal modello per figure esatte.
    Controlla che sia XML valido e toglie script, foreignObject, attributi on* e collegamenti esterni."""
    import xml.etree.ElementTree as ET
    ET.register_namespace("", SVG_NS)
    ET.register_namespace("xlink", "http://www.w3.org/1999/xlink")
    text = source.strip()
    text = text[text.find("<svg"):] if "<svg" in text else text
    # «α + β < 180°» o «A & B» nel testo rendono l'XML non valido: si scappano
    text = re.sub(r"&(?!(?:[A-Za-z][A-Za-z0-9]*|#[0-9]+|#x[0-9A-Fa-f]+);)", "&amp;", text)
    text = re.sub(r"<(?![A-Za-z/!?])", "&lt;", text)
    if "xmlns=" not in text.split(">", 1)[0]:
        text = text.replace("<svg", f'<svg xmlns="{SVG_NS}"', 1)
    try:
        root = ET.fromstring(text)
    except ET.ParseError as e:
        raise Error(f"⟦converter.invalid_svg|e=e⟧") from None
    if root.tag.split("}")[-1] != "svg":
        raise Error("⟦converter.svg_root_element_must_svg⟧")
    for parent in list(root.iter()):
        for child in list(parent):
            if child.tag.split("}")[-1].lower() in ("script", "foreignobject"):
                parent.remove(child)
    for el in root.iter():
        for k in list(el.attrib):
            v = el.attrib[k].strip().lower()
            if k.split("}")[-1].lower().startswith("on") or (k.split("}")[-1] == "href" and not (v.startswith("#") or v.startswith("data:image/"))):
                del el.attrib[k]
    if not root.get("viewBox") and not (root.get("width") and root.get("height")):
        root.set("viewBox", "0 0 800 600")
    # Gemma scrive anche viewBox="-5 -5 15 15" senza width/height, e il PNG uscirebbe di 30 px: senza
    # dimensioni in pixel, o con dimensioni piccole, il lato lungo diventa 1000 px (rsvg-convert -z 2 → PNG da 2000)
    try:
        vb = [float(x) for x in re.split(r"[\s,]+", (root.get("viewBox") or "").strip())]
    except ValueError:
        vb = []
    def _px(v):
        m = re.fullmatch(r"\s*([0-9.]+)\s*(px)?\s*", v or "")
        return float(m.group(1)) if m else None
    w, h = _px(root.get("width")), _px(root.get("height"))
    if len(vb) == 4 and vb[2] > 0 and vb[3] > 0 and (w is None or h is None or max(w, h) < 600):
        k = 1000 / max(vb[2], vb[3])
        root.set("width", f"{vb[2] * k:.0f}")
        root.set("height", f"{vb[3] * k:.0f}")
    return ET.tostring(root, encoding="unicode")


def diagram(language, source, path, fmt, folder):
    base = os.path.splitext(path)[0]
    if language == "mermaid":
        try:
            _mmdc(source, base, path, fmt, folder)
        except Error as e:
            repaired = repair_mermaid(source)
            if repaired == source:
                raise Error(f"{e} (Mermaid: put labels containing ( ) or other symbols in double quotes, "
                             'e.g. A["Text (x)"] and -->|"label"|)') from None
            try:
                _mmdc(repaired, base, path, fmt, folder)   # il .mmd salvato resta quello riparato
            except Error:
                with open(base + ".mmd", "w") as f:
                    f.write(source)
                raise Error(f"{e} (Mermaid: put labels containing ( ) or other symbols in double quotes, "
                             'e.g. A["Text (x)"] and -->|"label"|)') from None
    elif language in ("graphviz", "dot"):
        with open(base + ".dot", "w") as f:
            f.write(source)
        run(["dot", f"-T{fmt}", *(["-Gdpi=200"] if fmt == "png" else []), "-o", path, base + ".dot"], folder, 60)
    elif language == "svg":
        with open(base + ".svg", "w") as f:
            f.write(clean_svg(source))
        if fmt == "png":
            run(["rsvg-convert", "-z", "2", "-b", "white", "-o", path, base + ".svg"], folder, 60)
    else:
        raise Error(f"⟦converter.diagram_unknown_language_mermaid_graphviz|language=language⟧")
    if not os.path.exists(path) or os.path.getsize(path) == 0:
        raise Error("⟦converter.diagram_no_file_produced_check_syntax⟧")


# ----------------------------------------------------------------------------------------------------------
# documenti
# ----------------------------------------------------------------------------------------------------------
BLOCK = re.compile(r"^(?P<rec>```+|~~~+)[ \t]*\{?\.?(?P<lin>mermaid|dot|graphviz|chart|grafico)\}?[ \t]*\n(?P<src>.*?)\n(?P=rec)[ \t]*$",
                    re.S | re.M)


def prepare_markdown(md, fmt, folder, notices):
    """Sostituisce i blocchi mermaid/dot/chart con figure. Restituisce (markdown, serve_chartjs)."""
    serve_chartjs = False
    counter = [0]
    img_format = "svg" if fmt in ("html", "pdf") else "png"

    def replace(m):
        nonlocal serve_chartjs
        counter[0] += 1
        n, lin, src = counter[0], m.group("lin"), m.group("src")
        name = "⟦converter.figure⟧" + f"-{n}.{img_format}"
        try:
            if lin in ("chart", "chart"):
                g = chart_validate(src)
                if fmt == "html":
                    serve_chartjs = True
                    return "\n```{=html}\n" + chart_div(g, f"grafico-{n}") + "\n```\n"
                matplotlib_chart(g, os.path.join(folder, name), img_format)
            else:
                diagram("mermaid" if lin == "mermaid" else "graphviz", src, os.path.join(folder, name), img_format, folder)
        except Error as e:
            notices.append(f"⟦converter.figure_not_drawn|n=n|lin=lin|e=e⟧")
            return m.group(0)
        return f"\n![]({name})\n"

    return BLOCK.sub(replace, md), serve_chartjs


def document(lav, folder, notices):
    fmt = str(lav.get("format") or "pdf").lower().lstrip(".")
    if fmt not in ("pdf", "docx", "odt", "html", "md", "pptx"):
        raise Error(f"⟦converter.format_not_supported_pdf_docx_odt|fmt=fmt⟧")
    title = str(lav.get("title") or "").strip() or "⟦converter.document_title⟧"
    md = str(lav.get("markdown") or "")
    if not md.strip():
        raise Error("⟦converter.empty_text⟧")
    if not re.match(r"\s*#\s", md):
        md = f"# {title}\n\n{md}"
    name = file_name(lav.get("filename") or title)
    output = os.path.join(folder, f"{name}.{fmt}")
    if fmt == "md":
        with open(output, "w", encoding="utf-8") as f:
            f.write(md.rstrip() + "\n")
        return [output]
    source = os.path.join(folder, f"{name}.md")
    with open(source, "w", encoding="utf-8") as f:
        f.write(md.rstrip() + "\n")
    md, serve_chartjs = prepare_markdown(md, fmt, folder, notices)
    with open(os.path.join(folder, "source.md"), "w", encoding="utf-8") as f:
        f.write(md)
    shutil.copy(os.path.join(HERE, "style.css"), os.path.join(folder, "style.css"))
    base = ["pandoc", "source.md", "-f", "markdown+emoji-implicit_figures", "--resource-path", folder,
            "-M", f"pagetitle={title}", "-M", f"lang={lav.get('language') or '@@LANGUAGE@@'}"]
    if fmt == "html":
        extra = []
        if serve_chartjs:
            with open(os.path.join(folder, "chartjs.html"), "w") as f:
                f.write(script_chartjs())
            extra = ["-H", "chartjs.html"]
        run(base + ["-t", "html5", "-s", "--embed-resources", "--css", "style.css", *extra, "-o", output], folder)
    elif fmt == "pdf":
        run(base + ["-t", "html5", "-s", "--css", "style.css", "-o", "pagina.html"], folder)
        run(["weasyprint", "-q", "pagina.html", output], folder, 240)
    else:  # docx, odt, pptx
        run(base + ["-o", output], folder)
    for temporary in ("source.md", "style.css", "pagina.html", "chartjs.html"):
        if os.path.exists(os.path.join(folder, temporary)):
            os.remove(os.path.join(folder, temporary))
    return [output, source]


# ----------------------------------------------------------------------------------------------------------
# fogli di calcolo
# ----------------------------------------------------------------------------------------------------------
def sheet_name(text, used):
    s = re.sub(r"[\[\]:*?/\\]", " ", str(text or "⟦converter.sheet_title⟧")).strip()[:31] or "⟦converter.sheet_title⟧"
    base, i = s, 2
    while s.lower() in used:
        s = f"{base[:28]} {i}"
        i += 1
    used.add(s.lower())
    return s


def cell_value(v):
    if v is None or isinstance(v, (bool, int, float)):
        return v
    if isinstance(v, (list, dict)):
        return json.dumps(v, ensure_ascii=False)
    return str(v)


def column(c, n_columns):
    """«B», 2 o «Totale» (intestazione) -> indice 1-based."""
    from openpyxl.utils import column_index_from_string
    if isinstance(c, int):
        return c
    if isinstance(c, str) and re.fullmatch(r"[A-Za-z]{1,3}", c):
        return column_index_from_string(c.upper())
    return None


def sheet(lav, folder, notices):
    fmt = str(lav.get("format") or "xlsx").lower().lstrip(".")
    if fmt not in ("xlsx", "ods", "csv"):
        raise Error(f"⟦converter.format_not_supported_xlsx_ods_csv|fmt=fmt⟧")
    sheets = lav.get("sheets") or []
    if isinstance(sheets, dict):
        sheets = [sheets]
    if not sheets or not all(isinstance(f, dict) and isinstance(f.get("rows"), list) for f in sheets):
        raise Error("⟦converter.sheets⟧")
    title = str(lav.get("title") or "⟦converter.sheet_title⟧")
    name = file_name(lav.get("filename") or title, "⟦converter.sheet_name⟧")
    if fmt == "csv":
        exited = []
        for i, f in enumerate(sheets):
            suffix = "" if len(sheets) == 1 else "-" + file_name(f.get("name") or "⟦converter.sheet_name⟧" + f"-{i + 1}")
            p = os.path.join(folder, f"{name}{suffix}.csv")
            with open(p, "w", newline="", encoding="utf-8") as fh:
                w = csv.writer(fh)
                for line in f["rows"]:
                    w.writerow([("" if v is None else cell_value(v)) for v in (line if isinstance(line, list) else [line])])
            exited.append(p)
        return exited

    from openpyxl import Workbook
    from openpyxl.chart import AreaChart, BarChart, LineChart, PieChart, Reference, ScatterChart, Series
    from openpyxl.styles import Alignment, Font, PatternFill
    from openpyxl.utils import get_column_letter

    wb = Workbook()
    wb.remove(wb.active)
    used = set()
    for f in sheets:
        ws = wb.create_sheet(sheet_name(f.get("name"), used))
        lines = [r if isinstance(r, list) else [r] for r in f["rows"]]
        for r in lines:
            ws.append([cell_value(v) for v in r])
        n_cols = max((len(r) for r in lines), default=0)
        if not lines or not n_cols:
            continue
        header = f.get("header", True) is not False
        if header:
            for cell in ws[1]:
                cell.font = Font(bold=True, color="FFFFFF")
                cell.fill = PatternFill("solid", fgColor="0B5CAD")
                cell.alignment = Alignment(vertical="center", wrap_text=True)
            ws.freeze_panes = "A2"
            if len(lines) > 1:
                ws.auto_filter.ref = f"A1:{get_column_letter(n_cols)}{len(lines)}"
        for c in range(1, n_cols + 1):
            length = max((len(str(r[c - 1])) for r in lines if len(r) >= c and r[c - 1] is not None
                             and not str(r[c - 1]).startswith("=")), default=8)
            ws.column_dimensions[get_column_letter(c)].width = min(max(10, length + 2), 60)
            if any(isinstance(r[c - 1], float) for r in lines[1:] if len(r) >= c):
                for (cell,) in ws.iter_rows(min_row=2, min_col=c, max_col=c):
                    if isinstance(cell.value, float):
                        cell.number_format = "#,##0.00"
        g = f.get("chart")
        if g and header and len(lines) > 1:
            try:
                kind = str(g.get("type") or "bar").lower()
                cx = column(g.get("x_column", 1), n_cols) or 1
                cy = [column(c, n_cols) for c in (g.get("y_columns") or [])]
                cy = [c for c in cy if c] or [c for c in range(1, n_cols + 1) if c != cx and
                                              all(isinstance(r[c - 1], (int, float)) or (isinstance(r[c - 1], str) and r[c - 1].startswith("="))
                                                  for r in lines[1:] if len(r) >= c)]
                if not cy:
                    raise Error("⟦converter.no_numeric_column_chart⟧")
                classes = {"bar": BarChart, "barh": BarChart, "stacked_bar": BarChart, "line": LineChart, "area": AreaChart,
                          "pie": PieChart, "donut": PieChart, "scatter": ScatterChart}
                ch = classes.get(kind, BarChart)()
                if kind == "barh":
                    ch.type = "bar"
                if kind == "stacked_bar":
                    ch.grouping, ch.overlap = "stacked", 100
                ch.title = g.get("title") or None
                ch.width, ch.height = 18, 9
                last = len(lines)
                categories = Reference(ws, min_col=cx, min_row=2, max_row=last)
                if kind == "scatter":
                    for c in cy:
                        s = Series(Reference(ws, min_col=c, min_row=1, max_row=last), categories, title_from_data=True)
                        s.marker.symbol, s.graphicalProperties.line.noFill = "circle", True
                        ch.series.append(s)
                else:
                    for c in (cy[:1] if kind in ("pie", "donut") else cy):
                        ch.add_data(Reference(ws, min_col=c, min_row=1, max_row=last), titles_from_data=True)
                    ch.set_categories(categories)
                if kind not in ("pie", "donut"):
                    ch.x_axis.title = g.get("x_label") or None
                    ch.y_axis.title = g.get("y_label") or None
                ws.add_chart(ch, f"{get_column_letter(n_cols + 2)}2")
            except Error as e:
                notices.append(f"⟦converter.chart_sheet_not_created|title=ws.title|e=e⟧")
    if lav.get("title"):
        wb.properties.title = title
    xlsx = os.path.join(folder, f"{name}.xlsx")
    wb.save(xlsx)
    if fmt == "xlsx":
        return [xlsx]
    run(["soffice", "-env:UserInstallation=file:///home/user/.config/libreoffice-documents", "--headless", "--norestore",
            "--convert-to", "ods", "--outdir", folder, xlsx], folder, 180)
    os.remove(xlsx)
    return [os.path.join(folder, f"{name}.ods")]


# ----------------------------------------------------------------------------------------------------------
# grafici e diagrammi da soli
# ----------------------------------------------------------------------------------------------------------
def formats(lav, valid, defaults):
    f = lav.get("formats") or lav.get("format") or defaults
    if isinstance(f, str):
        f = re.split(r"[,\s]+", f)
    f = [str(x).lower().lstrip(".") for x in f if str(x).strip()]
    wrong = [x for x in f if x not in valid]
    if wrong:
        raise Error(f"⟦converter.formats|wrong=', '.join(wrong)|valid=', '.join(valid)⟧")
    return list(dict.fromkeys(f)) or defaults


def chart(lav, folder, notices):
    g = chart_validate(lav.get("chart") or lav.get("spec") or {})
    if lav.get("title") and not g["title"]:
        g["title"] = str(lav["title"])
    name = file_name(lav.get("filename") or g["title"] or "⟦converter.chart⟧", "⟦converter.chart⟧")
    spec = os.path.join(folder, f"{name}.json")
    with open(spec, "w", encoding="utf-8") as f:
        json.dump(g, f, ensure_ascii=False, indent=1)
    exited = []
    for fmt in formats(lav, ["html", "svg", "png"], ["html", "svg", "png"]):
        p = os.path.join(folder, f"{name}.{fmt}")
        if fmt == "html":
            page = ("<!DOCTYPE html>\n<html lang=\"@@LANGUAGE@@\"><head><meta charset=\"utf-8\">"
                      f"<title>{html.escape(g['title'] or name)}</title>"
                      "<meta name=\"viewport\" content=\"width=device-width, initial-scale=1\">"
                      "<style>body{font-family:'Liberation Sans','DejaVu Sans',sans-serif;margin:1.5em auto;max-width:1000px;padding:0 1em}</style>"
                      + script_chartjs() + "</head><body>\n" + chart_div(g, "chart") + "\n</body></html>\n")
            with open(p, "w", encoding="utf-8") as f:
                f.write(page)
        else:
            matplotlib_chart(g, p, fmt)
        exited.append(p)
    return exited + [spec]


def only_diagram(lav, folder, notices):
    language = str(lav.get("language") or "mermaid").lower()
    source = str(lav.get("source") or "").strip()
    if not source:
        raise Error("⟦converter.source_diagram_empty⟧")
    source = re.sub(r"^```\w*\s*\n|\n```\s*$", "", source)
    name = file_name(lav.get("filename") or lav.get("title") or "⟦converter.diagram⟧", "⟦converter.diagram⟧")
    exited = []
    for fmt in formats(lav, ["svg", "png"], ["svg", "png"]):
        p = os.path.join(folder, f"{name}.{fmt}")
        diagram(language, source, p, fmt, folder)
        exited.append(p)
    if language == "svg":   # il sorgente è l'SVG stesso
        return exited
    return exited + [os.path.join(folder, name + (".mmd" if language == "mermaid" else ".dot"))]


# ----------------------------------------------------------------------------------------------------------
# esportazione di un messaggio della chat (azione "📥 Export files")
# ----------------------------------------------------------------------------------------------------------
EXTENSIONS = {"python": "py", "py": "py", "javascript": "js", "js": "js", "typescript": "ts", "ts": "ts", "json": "json",
              "csv": "csv", "yaml": "yaml", "yml": "yaml", "bash": "sh", "sh": "sh", "shell": "sh", "zsh": "sh",
              "sql": "sql", "xml": "xml", "css": "css", "markdown": "md", "md": "md", "latex": "tex", "tex": "tex",
              "c": "c", "cpp": "cpp", "c++": "cpp", "csharp": "cs", "cs": "cs", "java": "java", "go": "go", "rust": "rs",
              "toml": "toml", "ini": "ini", "powershell": "ps1", "ps1": "ps1", "dockerfile": "Dockerfile", "php": "php",
              "ruby": "rb", "kotlin": "kt", "swift": "swift", "r": "r", "lua": "lua", "text": "txt", "txt": "txt",
              "plaintext": "txt", "": "txt"}
GENERIC_BLOCK = re.compile(r"^(?P<rec>```+|~~~+)[ \t]*\{?\.?(?P<lin>[\w+#.-]*)\}?[^\n]*\n(?P<src>.*?)\n(?P=rec)[ \t]*$", re.S | re.M)


def export(lav, folder, notices):
    md = str(lav.get("markdown") or "")
    if not md.strip():
        raise Error("⟦converter.empty_message⟧")
    name = file_name(lav.get("title") or "⟦converter.message_2⟧", "⟦converter.message_2⟧")
    exited = []
    p = os.path.join(folder, f"{name}.md")
    with open(p, "w", encoding="utf-8") as f:
        f.write(md.rstrip() + "\n")
    exited.append(p)
    counters = {}
    for m in GENERIC_BLOCK.finditer(md):
        lin, src = m.group("lin").lower(), m.group("src")
        kind = {"graphviz": "dot", "chart": "chart"}.get(lin, lin)
        counters[kind] = counters.get(kind, 0) + 1
        base = (kind or "⟦converter.text⟧") + f"-{counters[kind]}"
        try:
            if kind in ("mermaid", "dot"):
                for fmt in ("svg", "png"):
                    q = os.path.join(folder, f"{base}.{fmt}")
                    diagram("mermaid" if kind == "mermaid" else "graphviz", src, q, fmt, folder)
                    exited.append(q)
                exited.append(os.path.join(folder, f"{base}.{'mmd' if kind == 'mermaid' else 'dot'}"))
            elif kind == "chart":
                exited += chart({"chart": src, "filename": base}, folder, notices)
            elif kind == "svg" or (kind in ("xml", "html") and src.lstrip().startswith("<svg")):
                q = os.path.join(folder, f"{base}.svg")
                with open(q, "w", encoding="utf-8") as f:
                    f.write(src)
                run(["rsvg-convert", "-z", "2", "-b", "white", "-o", q[:-4] + ".png", q], folder, 60)
                exited += [q, q[:-4] + ".png"]
            elif kind == "html":
                q = os.path.join(folder, f"{base}.html")
                with open(q, "w", encoding="utf-8") as f:
                    f.write(src if "<html" in src.lower() else f"<!DOCTYPE html><html><head><meta charset=\"utf-8\"></head><body>\n{src}\n</body></html>\n")
                exited.append(q)
            else:
                est = EXTENSIONS.get(kind, "txt")
                q = os.path.join(folder, base if est == "Dockerfile" else f"{base}.{est}")
                with open(q, "w", encoding="utf-8") as f:
                    f.write(src.rstrip() + "\n")
                exited.append(q)
        except Error as e:
            notices.append(f"⟦converter.block_not_exported|base=base|e=e⟧")
    if lav.get("pdf", True):
        try:
            exited.append(document({"format": "pdf", "title": lav.get("title") or "⟦converter.message⟧", "markdown": md,
                                     "filename": name}, folder, notices)[0])
        except Error as e:
            notices.append(f"⟦converter.pdf_not_created|e=e⟧")
    return exited


def main():
    folder = os.path.abspath(sys.argv[1])
    notices = []
    try:
        with open(os.path.join(folder, "job.json"), encoding="utf-8") as f:
            lav = json.load(f)
        functions = {"document": document, "spreadsheet": sheet, "chart": chart, "diagram": only_diagram, "export": export}
        if lav.get("kind") not in functions:
            raise Error(f"⟦converter.kind|kind=lav.get('kind')⟧")
        exited = functions[lav["kind"]](lav, folder, notices)
        result = {"files": [{"path": p, "name": os.path.basename(p),
                                "mime": MIME.get(os.path.splitext(p)[1].lstrip("."), "text/plain" if os.path.splitext(p)[1].lstrip(".") in EXTENSIONS.values() or os.path.basename(p) == "Dockerfile" else "application/octet-stream"),
                                "size": os.path.getsize(p)} for p in exited], "warnings": notices}
    except Error as e:
        result = {"error": str(e), "warnings": notices}
    except Exception as e:  # imprevisto: tipo e messaggio, senza traceback lungo
        result = {"error": f"⟦converter.imprevisto|name=type(e).__name__|e=e⟧", "warnings": notices}
    print("RESULT " + json.dumps(result, ensure_ascii=False), flush=True)


if __name__ == "__main__":
    main()
