#!/usr/bin/env python3
"""Downloads the models listed in a TSV manifest into ~/.local/share/ai/models (= /srv/models in the container).

Usage: download-manifest.py [--also-uncertain] MANIFEST.tsv [group ...]      (no groups: all)
Columns: group, local_folder, local_name, repo, path_in_repo, bytes, sha256, state, license, note.
Downloads only the rows with state OK or RENAMED (UNCERTAIN too with --also-uncertain: the bf16 sources converted
locally by convert-q8.sh). Resumes interrupted files, checks the sha256 (or, if missing, the size) and only then gives
the file its final name; every verified file is added to .sha256-verified in its folder. Re-running skips what is
already in place.
civitai.com needs an API key: CIVITAI_TOKEN in the environment or in the .env file; it is passed to curl in a
temporary header file (never on the command line nor in the log)."""
import csv
import hashlib
import os
import subprocess
import sys
import tempfile
import time

ROOT = os.path.expanduser("~/.local/share/ai/models")
DOWNLOADABLE = {"OK", "RENAMED"}
if "--also-uncertain" in sys.argv:      # bf16 sources to convert here (Mage-Flow, Qwen-Image)
    sys.argv.remove("--also-uncertain")
    DOWNLOADABLE.add("UNCERTAIN")


def now():
    return time.strftime("%F %T")


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for piece in iter(lambda: f.read(8 << 20), b""):
            h.update(piece)
    return h.hexdigest()


def civitai_key():
    key = os.environ.get("CIVITAI_TOKEN", "")
    try:
        for line in open(os.path.expanduser("~/.local/share/ai/.env"), encoding="utf-8"):
            if not key and line.startswith("CIVITAI_TOKEN="):
                key = line.split("=", 1)[1].strip().strip('"').strip("'")
    except FileNotFoundError:
        pass
    return key


def verified(folder, name):
    try:
        return any(r.rstrip("\n").endswith("  " + name) for r in open(os.path.join(folder, ".sha256-verified")))
    except FileNotFoundError:
        return False


def main():
    manifest, groups = sys.argv[1], set(sys.argv[2:])
    rows = list(csv.DictReader(open(manifest, encoding="utf-8"), delimiter="\t", quoting=csv.QUOTE_NONE))
    done = skipped = errors = 0
    for r in rows:
        if groups and r["group"] not in groups:
            continue
        name, folder = r["local_name"], os.path.join(ROOT, r["local_folder"])
        if r["state"] not in DOWNLOADABLE:
            print(f"{now()} NOT DOWNLOADED ({r['state']}) {r['local_folder']}/{name}", flush=True)
            skipped += 1
            continue
        os.makedirs(folder, exist_ok=True)
        final, partial = os.path.join(folder, name), os.path.join(folder, name + ".part")
        if os.path.exists(final) and verified(folder, name):
            continue
        url = r["repo"] if r["repo"].startswith("http") else \
            f"https://huggingface.co/{r['repo']}/resolve/main/{r['path_in_repo']}"
        print(f"{now()} downloading {url} -> {r['local_folder']}/{name}", flush=True)
        command = ["curl", "-fsSL", "--retry", "5", "--retry-delay", "10", "-C", "-", "-o", partial]
        header = None
        if "civitai.com/" in url:
            key = civitai_key()
            if not key:
                print(f"{now()} SKIPPED {name}: CIVITAI_TOKEN is missing (in the .env of the stack)", flush=True)
                skipped += 1
                continue
            fd, header = tempfile.mkstemp(prefix="civitai-")   # 0600
            with os.fdopen(fd, "w") as f:
                f.write(f"Authorization: Bearer {key}\n")
            command += ["-H", "@" + header]
        try:
            result = subprocess.run(command + [url])
        finally:
            if header:
                os.unlink(header)
        if result.returncode != 0:
            print(f"{now()} ERROR curl {result.returncode}: {name}", flush=True)
            errors += 1
            continue
        expected, size = r["sha256"].strip(), r["bytes"].strip()
        actual = sha256(partial)
        if expected and actual != expected:
            print(f"{now()} DIFFERENT {name}: expected {expected}, actual {actual} (left as .part)", flush=True)
            errors += 1
            continue
        if not expected and size and os.path.getsize(partial) != int(size):
            print(f"{now()} DIFFERENT SIZE {name}: expected {size} bytes, actual {os.path.getsize(partial)}", flush=True)
            errors += 1
            continue
        os.replace(partial, final)
        with open(os.path.join(folder, ".sha256-verified"), "a") as f:
            f.write(f"{actual}  {name}\n")
        print(f"{now()} OK {name} {actual}" + ("" if expected else " (sha256 not declared: only the size was checked)"), flush=True)
        done += 1
    print(f"{now()} END: {done} downloaded, {skipped} not downloadable, {errors} errors", flush=True)
    sys.exit(1 if errors else 0)


if __name__ == "__main__":
    main()
