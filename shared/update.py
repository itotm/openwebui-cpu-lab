#!/usr/bin/env python3
"""Installa su questa macchina i file costruiti da build.py e li manda a Open WebUI. Senza opzioni mostra soltanto.

Uso: python3 update.py MACCHINA [--apply | --restore COPIA] [--from CARTELLA]
Prima copia i file che cambiano in una cartella nuova di ~/shared-backups, poi li sostituisce e rilancia solo gli script che li usano.
Con host e container separati si lancia su tutti e due: ognuno aggiorna i file che ha. Non riavvia servizi: dice quali vanno riavviati."""
import json
import os
import shutil
import subprocess
import sys
import time

from languages import notice

HERE = os.path.dirname(os.path.abspath(__file__))
BACKUPS = os.path.expanduser("~/shared-backups")
# script -> file che, se cambiano, chiedono di rilanciarlo; nell'ordine in cui vanno lanciati
SCRIPT = (("image_tools.py", ("image_tools.py", "openwebui-tool-images_sdcpp.py", "image_catalog.py", "styles.json", "style_texts.json", "icons.py")),
          ("check_lettering.py", ("lettering.json", "check_lettering.py")),
          ("generate_loader.py", ("generate_loader.py", "loader_template.js", "image_catalog.py", "styles.json", "style_texts.json", "custom.css")),
          ("connections.py", ("connections.py", "image_catalog.py", "styles.json", "style_texts.json")),
          ("tools.py", ("tools.py", "site_settings.py", "documents.py", "web.py", "books.py", "music_acestep.py", "remix_acestep.py", "sounds_stable_audio.py", "video_sdcpp.py",
                            "faces_photomaker.py", "image_tools.py", "openwebui-tool-images_sdcpp.py", "styles.json", "style_texts.json", "image_catalog.py")),
          ("functions.py", ("functions.py", "site_settings.py", "auto_tools.py.template", "export.py.template", "translation_filter.py", "icons.py", "openwebui-tool-images_sdcpp.py")),
          ("models.py", ("models.py", "chat_voices.py")),
          ("tasks.py", ("tasks.py", "title.txt", "tag.txt", "questions.txt")),
          ("install_response_times.py", ("response_times.py", "install_response_times.py")))
SERVICES = {"voice_server.py", "transcription_server.py", "ai_queue.py", "ai_status.py"}


def place(values, f):
    """dove sta un file su questa macchina, o None"""
    owui = os.path.expanduser(values["OWUI_FOLDER"])
    before, rest = f.split("/", 1)
    for p in [os.path.join(owui, rest)] if before == "owui" else [os.path.join(os.path.dirname(owui), f), os.path.expanduser("~/" + rest)]:
        if os.path.isfile(p) or before == "owui" and os.path.isdir(os.path.dirname(p)):
            return p
    return None


def read(p):
    try:
        return open(p, encoding="utf-8").read()
    except FileNotFoundError:
        return None


def reraise(values, changed, file):
    names = {os.path.basename(f): f for f in file}
    done = {os.path.basename(f) for f in changed}
    launch = [(names[s], s) for s, uses in SCRIPT if s in names and done & set(uses)]
    for f, s in launch:
        p = place(values, f)
        other = [values["CATALOG_LORA"]] if s == "image_tools.py" and os.path.exists(os.path.join(os.path.dirname(p), values["CATALOG_LORA"])) else []
        r = subprocess.run([sys.executable, "-B", p, *other], cwd=os.path.dirname(p), capture_output=True, text=True)
        print(("ok  " if r.returncode == 0 else "NO  ") + s + (": " + (r.stdout.strip().splitlines() or [""])[-1][:160] if r.returncode == 0 else "\n" + (r.stderr or r.stdout)[-1500:]))
        if r.returncode:
            raise SystemExit(notice("inst_stopped", script=s))
        publish = os.path.join(os.path.dirname(p), "publish.sh")
        if s == "generate_loader.py" and os.path.exists(publish):
            subprocess.run(["bash", publish], check=True)


def main(a):
    if not a or a[0].startswith("-"):
        raise SystemExit(__doc__)
    m = a[0]
    values = json.load(open(m if m.endswith(".json") else os.path.join(HERE, "machines", f"{m}.json"), encoding="utf-8"))["values"]
    values = {k: v[values["LANGUAGE"]] if isinstance(v, dict) and set(v) == {"it", "en"} else v for k, v in values.items()}
    from_ = a[a.index("--from") + 1] if "--from" in a else os.path.join(HERE, "output", m)
    file = sorted(os.path.relpath(os.path.join(d, f), from_) for d, _, ff in os.walk(from_) for f in ff)
    if "--restore" in a:
        backup = a[a.index("--restore") + 1]
        list_ = json.load(open(os.path.join(backup, "list.json"), encoding="utf-8"))
        for f, c_era in list_.items():
            p = place(values, f)
            if c_era:
                shutil.copy2(os.path.join(backup, f), p)
            elif os.path.exists(p):
                os.remove(p)
        print(notice("inst_restored", n=len(list_)))
        return reraise(values, [f for f, c in list_.items() if c], [f for f, c in list_.items() if c] + [f for f in file if f not in list_])
    here = {f: p for f in file if (p := place(values, f))}
    changed = [f for f, p in here.items() if read(p) != read(os.path.join(from_, f))]
    print(notice("inst_status", machine=m, n=len(here), changed=len(changed)))
    for f in changed:
        print("   " + ("~ " if os.path.exists(here[f]) else "+ ") + here[f])
    if "--apply" not in a or not changed:
        return print(notice("inst_test") if changed else notice("inst_nothing"))
    backup = os.path.join(BACKUPS, time.strftime("%Y%m%d-%H%M%S"))
    for f in changed:
        if os.path.exists(here[f]):
            os.makedirs(os.path.dirname(os.path.join(backup, f)), exist_ok=True)
            shutil.copy2(here[f], os.path.join(backup, f))
    os.makedirs(backup, exist_ok=True)
    json.dump({f: os.path.exists(here[f]) for f in changed}, open(os.path.join(backup, "list.json"), "w"), indent=1)
    print(notice("inst_backup", backup=backup))
    for f in changed:
        shutil.copyfile(os.path.join(from_, f), here[f])
    reraise(values, changed, file)
    restart = sorted(f for f in changed if os.path.basename(f) in SERVICES)
    if restart:
        print(notice("inst_restart", list_=", ".join(restart)))
    print(notice("inst_done", machine=m, backup=backup))


if __name__ == "__main__":
    main(sys.argv[1:])
