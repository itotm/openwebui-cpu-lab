#!/usr/bin/env python3
"""Open WebUI task model and embedding model.

- Tasks (chat titles, tags, queries for web and document search): Gemma 4 E2B Q8_0 without thinking, hidden entry
  gemma-4-e2b-compiti in the "piccoli" pool of llama-swap, so it neither evicts the chat model nor spoils its prompt
  cache. Italian prompts from prompt_compiti.py; tags on, follow-up questions off.
- Embeddings (Knowledge and attached documents): EmbeddingGemma 2 through llama-swap (hidden entry embeddinggemma-2,
  mainline llama.cpp, 1 GiB) instead of the built-in all-MiniLM-L6-v2 (English only), with the model's query/document
  prefixes. Changing the embedding model requires re-indexing existing Knowledge.
llama-swap address from this file, key from sito.py / .env (never printed)."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import prompt_compiti
import sito
from owui import api

COMPITI = "gemma-4-e2b-compiti"
EMBEDDING = "embeddinggemma-2"
LLAMA_SWAP = "http://10.0.0.30:8080/v1"          # visto dal container open-webui
PREFISSO_DOMANDA = "task: search result | query: "  # scheda di EmbeddingGemma
PREFISSO_TESTO = "title: none | text: "

# in Open WebUI il modello dei compiti si chiama «System Model»
t = api("GET", "/api/v1/system_model/config")
t.update({"SYSTEM_MODEL": COMPITI, "SYSTEM_MODEL_EXTERNAL": COMPITI,
          "TITLE_GENERATION_PROMPT_TEMPLATE": prompt_compiti.TITOLO,
          "TAGS_GENERATION_PROMPT_TEMPLATE": prompt_compiti.TAG,
          "FOLLOW_UP_GENERATION_PROMPT_TEMPLATE": prompt_compiti.APPROFONDIMENTI,
          "ENABLE_TAGS_GENERATION": True, "ENABLE_FOLLOW_UP_GENERATION": False})
r = api("POST", "/api/v1/system_model/config/update", t)
print("compiti:", r.get("SYSTEM_MODEL_EXTERNAL"), "· titoli", r.get("ENABLE_TITLE_GENERATION"),
      "· domande ricerca", r.get("ENABLE_SEARCH_QUERY_GENERATION"), "· domande documenti", r.get("ENABLE_RETRIEVAL_QUERY_GENERATION"))

print("· tag", r.get("ENABLE_TAGS_GENERATION"), "· domande di seguito", r.get("ENABLE_FOLLOW_UP_GENERATION"))


e = api("GET", "/api/v1/retrieval/embedding")
corpo = {
    "RAG_EMBEDDING_ENGINE": "openai",
    "RAG_EMBEDDING_MODEL": EMBEDDING,
    "RAG_EMBEDDING_BATCH_SIZE": 16,
    "ENABLE_ASYNC_EMBEDDING": e.get("ENABLE_ASYNC_EMBEDDING", True),
    "RAG_EMBEDDING_CONCURRENT_REQUESTS": e.get("RAG_EMBEDDING_CONCURRENT_REQUESTS", 0),
    "RAG_EMBEDDING_QUERY_PREFIX": PREFISSO_DOMANDA,
    "RAG_EMBEDDING_CONTENT_PREFIX": PREFISSO_TESTO,
    "openai_config": {"url": LLAMA_SWAP, "key": sito.ENV["LLAMA_API_KEY"]},
    "ollama_config": e.get("ollama_config") or {"url": "", "key": ""},
    "azure_openai_config": e.get("azure_openai_config") or {"url": "", "key": "", "version": ""},
}
r = api("POST", "/api/v1/retrieval/embedding/update", corpo)
print("embedding:", r.get("RAG_EMBEDDING_ENGINE"), r.get("RAG_EMBEDDING_MODEL"), "· lotti", r.get("RAG_EMBEDDING_BATCH_SIZE"),
      "· prefissi", repr(r.get("RAG_EMBEDDING_QUERY_PREFIX")), repr(r.get("RAG_EMBEDDING_CONTENT_PREFIX")),
      "· url", (r.get("openai_config") or {}).get("url"), "· chiave", bool((r.get("openai_config") or {}).get("key")))
