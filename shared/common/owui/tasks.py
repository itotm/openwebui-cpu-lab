#!/usr/bin/env python3
"""Modello dei compiti di Open WebUI (titoli, domande per la ricerca) e modello di embedding (Conoscenza e documenti allegati), tutti e due
attraverso llama-swap. Cambiando modello di embedding i documenti già indicizzati vanno reindicizzati."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import site_settings
from owui import api

TASKS = "gemma-4-e2b"
EMBEDDING = "embeddinggemma-2"
LLAMA_SWAP = "@@LLAMA_OWUI@@/v1"          # visto dal container open-webui
QUESTION_PREFIX = "task: search result | query: "  # scheda di EmbeddingGemma
TEXT_PREFIX = "title: none | text: "

# Open WebUI 0.14.0: il modello dei compiti è «System Model» (/api/v1/system_model)
t = api("GET", "/api/v1/system_model/config")
# Istruzioni in italiano (title.txt, tag.txt, questions.txt): con quelle di serie titoli e tag venivano anche in inglese.
# Domande di seguito spente; il loro testo resta pronto.
t.update({"SYSTEM_MODEL": TASKS, "SYSTEM_MODEL_EXTERNAL": TASKS,
          "TITLE_GENERATION_PROMPT_TEMPLATE": open(f"{site_settings.OWUI}/title.txt").read(),
          "TAGS_GENERATION_PROMPT_TEMPLATE": open(f"{site_settings.OWUI}/tag.txt").read(),
          "FOLLOW_UP_GENERATION_PROMPT_TEMPLATE": open(f"{site_settings.OWUI}/questions.txt").read(),
          "ENABLE_TAGS_GENERATION": True, "ENABLE_FOLLOW_UP_GENERATION": False})
r = api("POST", "/api/v1/system_model/config/update", t)
print("⟦messages.tasks⟧", r.get("SYSTEM_MODEL_EXTERNAL"), "⟦messages.titles⟧", r.get("ENABLE_TITLE_GENERATION"),
      "⟦messages.search_queries⟧", r.get("ENABLE_SEARCH_QUERY_GENERATION"), "⟦messages.document_queries⟧", r.get("ENABLE_RETRIEVAL_QUERY_GENERATION"))

print("· tag", r.get("ENABLE_TAGS_GENERATION"), "⟦messages.follow_up_questions⟧", r.get("ENABLE_FOLLOW_UP_GENERATION"))

# La durata del login (52 settimane) si cambia solo a mano: Admin → Settings → General (l'API vuole una
# sessione di un amministratore umano, HTTP 403).

e = api("GET", "/api/v1/retrieval/embedding")
body = {
    "RAG_EMBEDDING_ENGINE": "openai",
    "RAG_EMBEDDING_MODEL": EMBEDDING,
    "RAG_EMBEDDING_BATCH_SIZE": 16,
    "ENABLE_ASYNC_EMBEDDING": e.get("ENABLE_ASYNC_EMBEDDING", True),
    "RAG_EMBEDDING_CONCURRENT_REQUESTS": e.get("RAG_EMBEDDING_CONCURRENT_REQUESTS", 0),
    "RAG_EMBEDDING_QUERY_PREFIX": QUESTION_PREFIX,
    "RAG_EMBEDDING_CONTENT_PREFIX": TEXT_PREFIX,
    "openai_config": {"url": LLAMA_SWAP, "key": site_settings.ENV.get("LLAMA_API_KEY") or os.environ.get("LLAMA_API_KEY", "")},
    "ollama_config": e.get("ollama_config") or {"url": "", "key": ""},
    "azure_openai_config": e.get("azure_openai_config") or {"url": "", "key": "", "version": ""},
}
r = api("POST", "/api/v1/retrieval/embedding/update", body)
print("embedding:", r.get("RAG_EMBEDDING_ENGINE"), r.get("RAG_EMBEDDING_MODEL"), "⟦messages.lotti⟧", r.get("RAG_EMBEDDING_BATCH_SIZE"),
      "⟦messages.prefissi⟧", repr(r.get("RAG_EMBEDDING_QUERY_PREFIX")), repr(r.get("RAG_EMBEDDING_CONTENT_PREFIX")),
      "· url", (r.get("openai_config") or {}).get("url"), "⟦messages.key⟧", bool((r.get("openai_config") or {}).get("key")))
