
# --- Appended to open_terminal/main.py by the Dockerfile, after hide_functions.py: shorter descriptions in the
# OpenAPI schema, so for the models of Open WebUI (Machine). Routes and behaviour do not change; "title" and
# "examples" of the parameters are dropped too. The line "This system is running …" is left out of run_command:
# the system prompt of Open Terminal already gives it.
_SHORT_OP = {
    "list_files": "List files and directories at a path.",
    "read_file": "Read a text file (optionally a line range) or an image. To show a file to the user use display_file.",
    "write_file": "Write text to a file, creating its folders; overwrites.",
    "replace_file_content": "Replace exact strings in a file, several per call.",
    "run_command": "Run a shell command and return its output. Still running after wait: it goes on and returns a command ID; background true returns the ID at once.",
    "get_process_status": "New output since offset, status and exit code of a command ID.",
}
_SHORT_QUERY = {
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
_SHORT_BODY = {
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
_original_openapi = app.openapi


def _without_titles(x):
    if isinstance(x, dict):
        if isinstance(x.get("title"), str):   # la chiave "title" dello schema, non un field che si chiami così
            x.pop("title")
        if isinstance(x.get("examples"), list):
            x.pop("examples")
        for v in x.values():
            _without_titles(v)
    elif isinstance(x, list):
        for v in x:
            _without_titles(v)


def _short_openapi():
    if app.openapi_schema:
        return app.openapi_schema
    s = _original_openapi()
    done = set()
    for _p, _ops in s.get("paths", {}).items():
        for _m, op in _ops.items():
            oid = op.get("operationId") if isinstance(op, dict) else None
            if oid not in _SHORT_OP:
                continue
            op["summary"] = op["description"] = _SHORT_OP[oid]
            done.add(oid)
            for prm in op.get("parameters", []):
                d = _SHORT_QUERY.get((oid, prm.get("name")))
                if d:
                    prm["description"] = d
                    prm.get("schema", {})["description"] = d
                    done.add((oid, prm["name"]))
                _without_titles(prm.get("schema"))
    schemas = s.get("components", {}).get("schemas", {})
    for (name, field), d in _SHORT_BODY.items():
        prop = schemas.get(name, {}).get("properties", {}).get(field)
        if prop is not None:
            prop["description"] = d
            done.add((name, field))
    for name in ("WriteRequest", "ReplaceRequest", "ReplacementChunk", "ExecRequest"):
        _without_titles(schemas.get(name))
    missing = (set(_SHORT_OP) | set(_SHORT_QUERY) | set(_SHORT_BODY)) - done
    if missing:
        log.warning("open_terminal: descriptions not applied to %s", sorted(map(str, missing)))
    app.openapi_schema = s
    return s


app.openapi = _short_openapi
