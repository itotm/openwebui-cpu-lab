
# --- Appended to open_terminal/main.py by the Dockerfile: functions hidden from the OpenAPI schema, so from the models
# of Open WebUI (Machine). The routes stay active (the interface uses them); about 1300 tokens less per request.
# Searches are done with run_command (grep, find); get_process_status stays for commands that outlast the wait.
_OT_NASCOSTE = {"grep_search", "match_files", "search_files", "glob_search",
                 "list_processes", "send_process_input", "kill_process", "manage_terminal"}
_ot_trovate = set()
for _ot_r in app.routes:
    if getattr(_ot_r, "operation_id", None) in _OT_NASCOSTE:
        _ot_r.include_in_schema = False
        _ot_trovate.add(_ot_r.operation_id)
assert _ot_trovate == _OT_NASCOSTE, f"open_terminal: funzioni da nascondere non trovate: {_OT_NASCOSTE - _ot_trovate}"
