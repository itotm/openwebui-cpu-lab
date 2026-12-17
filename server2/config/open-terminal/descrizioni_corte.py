
# --- Appended to open_terminal/main.py by the Dockerfile, after nascondi_funzioni.py: shorter descriptions in the
# OpenAPI schema, so for the models of Open WebUI (Machine). Routes and behaviour do not change; "title" and
# "examples" of the parameters are dropped too. The line "This system is running …" is left out of run_command:
# the system prompt of Open Terminal already gives it.
_POS_OP = {
    "list_files": "List files and directories at a path.",
    "read_file": "Read a text file (optionally a line range) or an image. To show a file to the user use display_file.",
    "write_file": "Write text to a file, creating its folders; overwrites.",
    "replace_file_content": "Replace exact strings in a file, several per call.",
    "run_command": "Run a shell command and return its output. Still running after wait: it goes on and returns a command ID; background true returns the ID at once.",
    "get_process_status": "New output since offset, status and exit code of a command ID.",
}
_POS_QUERY = {
    ("list_files", "directory"): "Directory to list.",
    ("read_file", "path"): "File path.",
    ("read_file", "start_line"): "First line (1-based).",
    ("read_file", "end_line"): "Last line (1-based).",
    ("run_command", "wait"): "Seconds to wait (default 300); the command goes on after.",
    ("run_command", "tail"): "Only the last N output entries.",
    ("get_process_status", "wait"): "Seconds to wait for the end; returns early when it ends.",
    ("get_process_status", "offset"): "Entries to skip: next_offset of the previous call.",
    ("get_process_status", "tail"): "Only the last N output entries.",
}
_POS_BODY = {
    ("WriteRequest", "path"): "File path.",
    ("WriteRequest", "content"): "Text to write.",
    ("ReplaceRequest", "path"): "File path.",
    ("ReplaceRequest", "replacements"): "Find-and-replace operations, applied in order.",
    ("ReplacementChunk", "target"): "Exact text to find, whitespace included.",
    ("ReplacementChunk", "replacement"): "New text.",
    ("ReplacementChunk", "start_line"): "Search from this line (1-based).",
    ("ReplacementChunk", "end_line"): "Search up to this line.",
    ("ReplacementChunk", "allow_multiple"): "Replace every match; false = error if several.",
    ("ExecRequest", "command"): "Shell command; pipes, &&, ; and redirections work.",
    ("ExecRequest", "cwd"): "Working directory.",
    ("ExecRequest", "env"): "Extra environment variables.",
    ("ExecRequest", "background"): "Return the ID at once: for servers and watchers.",
}
_pos_openapi_originale = app.openapi


def _pos_senza_titoli(x):
    if isinstance(x, dict):
        if isinstance(x.get("title"), str):   # la chiave "title" dello schema, non un campo che si chiami così
            x.pop("title")
        if isinstance(x.get("examples"), list):
            x.pop("examples")
        for v in x.values():
            _pos_senza_titoli(v)
    elif isinstance(x, list):
        for v in x:
            _pos_senza_titoli(v)


def _pos_openapi():
    if app.openapi_schema:
        return app.openapi_schema
    s = _pos_openapi_originale()
    fatti = set()
    for _p, _ops in s.get("paths", {}).items():
        for _m, op in _ops.items():
            oid = op.get("operationId") if isinstance(op, dict) else None
            if oid not in _POS_OP:
                continue
            op["summary"] = op["description"] = _POS_OP[oid]
            fatti.add(oid)
            for prm in op.get("parameters", []):
                d = _POS_QUERY.get((oid, prm.get("name")))
                if d:
                    prm["description"] = d
                    prm.get("schema", {})["description"] = d
                    fatti.add((oid, prm["name"]))
                _pos_senza_titoli(prm.get("schema"))
    schemi = s.get("components", {}).get("schemas", {})
    for (nome, campo), d in _POS_BODY.items():
        prop = schemi.get(nome, {}).get("properties", {}).get(campo)
        if prop is not None:
            prop["description"] = d
            fatti.add((nome, campo))
    for nome in ("WriteRequest", "ReplaceRequest", "ReplacementChunk", "ExecRequest"):
        _pos_senza_titoli(schemi.get(nome))
    mancanti = (set(_POS_OP) | set(_POS_QUERY) | set(_POS_BODY)) - fatti
    if mancanti:
        log.warning("open_terminal: descrizioni non applicate a %s", sorted(map(str, mancanti)))
    app.openapi_schema = s
    return s


app.openapi = _pos_openapi
