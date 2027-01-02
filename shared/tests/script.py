"""Gli script costruiti, nelle due lingue: si compilano, sono uguali fra le macchine, si caricano, riconoscono i messaggi. Senza modelli."""
import ast
import asyncio
import json
import os
import re
import subprocess
import sys
import tempfile
import types
import unittest.mock

from base import LANGUAGES, MACHINES, load, code_, build, outcome, of_file, auto_functions, reads, languages, output

EXPECTED = {"video_sdcpp.py": ["generate_video"], "faces_photomaker.py": ["generate_image_with_face"], "documents.py": None, "web.py": None, "books.py": None,
          "sounds_stable_audio.py": ["generate_sound"], "music_acestep.py": ["generate_song"], "remix_acestep.py": ["redo_song", "separate_tracks"],
          "openwebui-tool-images_sdcpp.py": ["edit_image", "expand_image", "fix_faces", "generate_image", "image_to_svg", "image_with_text",
                                               "remove_background", "upscale_image"]}
ONLY_WHERE_PRESENT = ("guides/model_guide.py", "guides/tool_guide.py", "tools/video_sdcpp.py", "tools/faces_photomaker.py", "services/face_service.py", "services/converter.py")   # strumenti che una macchina può non avere
TO_TRY = {"images": "openwebui-tool-images_sdcpp.py", "music": "music_acestep.py", "sounds": "sounds_stable_audio.py", "translation": "translation_filter.py"}


def _public(m):
    t = m.Tools()
    t.valves.model_dump()
    if hasattr(t, "UserValves"):
        t.UserValves().model_dump()
        t.UserValves.model_json_schema()
    return sorted(n for n in dir(t) if not n.startswith("_") and callable(getattr(t, n)) and not isinstance(getattr(t, n), type))


def _compile(m, language):
    u, faults = output(m, language), []
    for f, t in u.items():
        if re.search(r"^\s*#\[\[|@@[A-Z0-9_]+@@|⟦|⟧", t, re.M):
            faults.append(f"{f}: @@ / ⟦⟧")
        try:
            if ".py" in f:
                ast.parse(code_(t))
            elif f.endswith(".json"):
                json.loads(t)
        except (SyntaxError, ValueError) as e:
            faults.append(f"{f}: {e}")
    outcome(not faults, "compiled", faults, machine=m, language=language, n=len(u))


def _one_code_only(m):
    my = {str(s): f for f, s in MACHINES[m]["files"].items()}
    for n, other in MACHINES.items():
        if n == m:
            continue
        its, with_its = output(n, "it"), output(m, "it", other["values"])
        common = [(my[str(s)], f) for f, s in other["files"].items() if str(s) in my]
        different = [a for a, b in common if with_its[a] != its[b]]
        missing = set(map(str, MACHINES[m]["files"].values())) ^ set(map(str, other["files"].values()))
        outcome(not different and missing <= set(ONLY_WHERE_PRESENT), "single_code", different + sorted(missing), machine=m, other=n, n=len(common))


def _tools(m, language):
    faults, modules = [], {}
    for f, t in output(m, language).items():
        b = os.path.basename(f)
        if b in EXPECTED:
            try:
                modules[b] = load(t, f"prova_{language}_" + re.sub(r"\W", "_", b))
                p = _public(modules[b])
                if p != (EXPECTED[b] or p) or not p:
                    faults.append(f"{b}: {p}")
            except Exception as e:  # noqa: BLE001
                faults.append(f"{b}: {type(e).__name__}: {str(e)[:300]}")
    outcome(not faults, "loaded_tools", faults, machine=m, language=language, n=len(modules))
    return modules


def _same(c, r):
    if "index_" in c:
        r = r[c["index_"]]
    if "direction" in c:
        return bool(r) and ((r[0] > r[1]) if c["direction"] == "largo" else (r[0] < r[1]))
    if "contains" in c:
        return c["contains"] in str(r)
    return (list(r) if isinstance(r, tuple) else r) == c["expected"]


def _cases(m, language, modules):
    for group, functions in reads("cases.json").items():
        module = auto_functions(of_file(m, language, "auto_tools.py.template")) if group == "auto_tools" else \
            modules.get(TO_TRY[group]) or load(of_file(m, language, TO_TRY[group]), f"prova_{language}_{group}")
        faults, n = [], 0
        for name, cases in functions.items():
            for c in cases:
                for sentence in c[language]:
                    with_ = [sentence if x == "@" else [sentence] if x == ["@"] else x for x in c["with"]]
                    n += 1
                    for case in (0.0, 0.999):   # qualche scelta è a sorte: la risposta deve essere giusta comunque vada
                        with unittest.mock.patch("random.random", lambda case=case: case):
                            r = getattr(module, name)(*with_)
                        if not _same(c, r):
                            faults.append(f"{name}({sentence!r}) = {r!r}")
                            break
        outcome(not faults, "recognition", faults, group=group, language=language, n=n)


def _format(m, language, module):
    """generate_image fino alla richiesta di disegno: formato e grandezza insieme, e le preferenze dell'utente che vincono"""
    class Fake(module.Tools):
        async def _choose(self, *a):
            return "FLUX.3 klein", None, ""

        async def _create(self, edit, prompt, size, *a, **k):
            draft = module._DRAFT.get()   # in bozza la grandezza la decide il modello di immagini
            seen.append((module._sizes(size) or module._ratio(size), None if draft else module._size_level(size), draft))
            return "{}"

    high = next(x for x in module._FORMAT_OPTIONS if "9:16" in x)
    draft = next(x for x in module._SIZE_OPTIONS if module._size_level(x) == "bozza")
    cases = (("9:16", "draft", {}, ((9, 16), None, True)), ("16:9", "large", {}, ((16, 9), "grande", False)), ("", "1536x1024", {}, ((1536, 1024), None, False)),
            ("", "", {}, (None, None, False)), ("16:9", "large", {"format": high}, ((9, 16), "grande", False)), ("16:9", "large", {"size": draft}, ((16, 9), None, True)))
    faults = []
    for shape, measure, preferences, expected in cases:
        seen = []
        messages = [{"role": "user", "content": {"it": "un gatto sul tetto", "en": "a cat on the roof"}[language]}]
        r = asyncio.run(Fake().generate_image("A red cat sitting on the roof of an old house", aspect_ratio=shape, size=measure, __user__={"id": "u", "valves": preferences}, __messages__=messages))
        if seen != [expected]:
            faults.append(f"{shape!r} {measure!r} {preferences}: {seen} {r}")
    outcome(not faults, "format_and_size", faults, language=language, n=len(cases))


def _queue(m):
    """memoria 44: caricati chat 25, immagine 14 e aiutante 5, fermi; arriva un modello da 18"""
    t = of_file(m, "it", "ai_queue.py")
    class_ = next(n for n in ast.parse(t).body if isinstance(n, ast.ClassDef) and n.name == "Models")
    g = {"os": os}
    exec(compile(ast.Module([class_], []), "queue", "exec"), g)
    q = g["Models"]("")
    q.needs = {"chat": {"ram": 25}, "img": {"ram": 14}, "aiutante": {"ram": 5}, "nuovo": {"ram": 18}, "enorme": {"ram": 60}}
    q.pools, q.cost, q.light = {"ram": 44}, {"chat": 10, "img": 5, "aiutante": 1}, {"aiutante"}
    all_ = ["chat", "img", "aiutante"]
    v = q.to_close("nuovo", all_, [])
    left = 18 + sum(q.needs[x]["ram"] for x in all_ if x not in v)
    outcome((left <= 44 or not v) and q.to_close("enorme", ["chat"], []) == [] and q.to_close("nuovo", all_, all_) == [], "queue", [v, left], machine=m)


def _missing(m, language):
    g = auto_functions(of_file(m, language, "auto_tools.py.template"))
    away = set(MACHINES[m]["values"]["MISSING_TOOLS"])
    lines = {r[2:].split(":")[0] for r in g.INSTRUCTIONS.split("\n") if r.startswith("- ")}
    outcome(not any(set(x) & away for x in g.CHOICES.values()) and all((r in lines) == (r in g.CHOICES) for r in ("faces", "video")),
          "missing", [lines, list(g.CHOICES)], machine=m, language=language, n=len(away))


def _services(m, language):
    """il convertitore di Documents, lanciato come nel container, e il servizio volti: nomi predefiniti e errori sono nella lingua"""
    names, texts, faults, n = {os.path.basename(f) for f in output(m, language)}, languages.read(language), [], 0
    if "convert.py" in names:
        c = texts["converter"]
        series = {"kind": "chart", "chart": {"x": [1, 2], "series": [{"values": [1]}]}}
        cases = (({"kind": "spreadsheet", "format": "csv", "sheets": [{"rows": [["a"], [1]]}, {"rows": [["b"]]}]},
                 [f"{c['sheet_title']}-{c['sheet_name']}-{i}.csv" for i in (1, 2)]),
                ({"kind": "document", "format": "md", "markdown": "x"}, [c["document_title"] + ".md"]),
                ({"kind": "document"}, c["empty_text"]), ({"kind": "boh"}, c["kind"].format(kind="boh")),
                ({"kind": "chart", "chart": {"x": [1]}}, c["chart_series"]), (series, c["long_series"].format(i=1, values=1, x=2)),
                ({"kind": "export", "markdown": ""}, c["empty_message"]))
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "convert.py")
            open(p, "w", encoding="utf-8").write(of_file(m, language, "convert.py"))
            for job, expected in cases:
                json.dump(job, open(os.path.join(d, "job.json"), "w"))
                r = subprocess.run([sys.executable, "-B", p, d], capture_output=True, text=True).stdout
                r = json.loads(r.split("RESULT ")[1]) if "RESULT " in r else {"error": r}
                got = r.get("error") or [f["name"] for f in r["files"]]
                n += 1
                if got != expected:
                    faults.append(f"{job}: {got} / {expected}")
    if "face_service.py" in names:
        v = load(of_file(m, language, "face_service.py"), "face_service")
        for request, key in (({}, "missing_prompt"), ({"prompt": "a woman"}, "word_img"), ({"prompt": "a woman img"}, "missing_photo")):
            async def body(r=request):
                return r
            got = json.loads(asyncio.run(v.create_job(types.SimpleNamespace(json=body))).text)["error"]
            n += 1
            if got != texts["face_service"][key]:
                faults.append(f"{request}: {got}")
    if n:
        outcome(not faults, "services_language", faults, machine=m, language=language, n=n)


def test(machines):
    for m in machines:
        _one_code_only(m)
        _queue(m)
        for language in LANGUAGES:
            _compile(m, language)
            modules = _tools(m, language)
            _missing(m, language)
            _services(m, language)
            if m == machines[0]:   # il codice è uno solo: i casi si provano una volta per lingua
                _cases(m, language, modules)
                _format(m, language, modules["openwebui-tool-images_sdcpp.py"])
