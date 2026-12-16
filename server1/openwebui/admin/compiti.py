#!/usr/bin/env python3
"""Open WebUI task model and embedding model.

- Tasks (chat titles, tags, follow-up questions, queries for web and document search): Gemma 4 E2B through llama-swap
  (ik_llama.cpp, no thinking, ~2 s per task, 3.5 GiB, group "piccoli", so it neither evicts the chat model nor spoils
  its prompt cache).
- The entry must not be "unlisted" in llama-swap, otherwise Open WebUI silently uses the chat model; modelli.py hides it.
- Title, follow-up and tag prompts in Italian (titolo.txt, domande.txt, tag.txt): with the built-in English prompts
  small models write English titles and tags for Italian chats. Translate them for another language.
- Embeddings (Knowledge and attached documents): EmbeddingGemma 2 through llama-swap (hidden entry embeddinggemma-2,
  mainline llama.cpp, 1 GiB) instead of the built-in all-MiniLM-L6-v2 (English only), with the model's query/document
  prefixes. Changing the embedding model requires re-indexing existing Knowledge.
llama-swap address and key from sito.py / the stack .env (LLAMA_API_KEY), or from the environment; the key is never printed."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sito
from owui import api

COMPITI = "gemma-4-e2b"
EMBEDDING = "embeddinggemma-2"
LLAMA_SWAP = "http://ai-host:8080/v1"          # visto dal container open-webui
PREFISSO_DOMANDA = "task: search result | query: "  # scheda di EmbeddingGemma
PREFISSO_TESTO = "title: none | text: "

# Open WebUI 0.14.0: «Task Model» si chiama «System Model» (/api/v1/system_model, prima /api/v1/tasks)
t = api("GET", "/api/v1/system_model/config")
t.update({"SYSTEM_MODEL": COMPITI, "SYSTEM_MODEL_EXTERNAL": COMPITI})
t.update({"TITLE_GENERATION_PROMPT_TEMPLATE": open(f"{sito.OWUI}/titolo.txt").read(), "FOLLOW_UP_GENERATION_PROMPT_TEMPLATE": open(f"{sito.OWUI}/domande.txt").read()})
t.update({"TAGS_GENERATION_PROMPT_TEMPLATE": open(f"{sito.OWUI}/tag.txt").read()})
r = api("POST", "/api/v1/system_model/config/update", t)
print("compiti:", r.get("SYSTEM_MODEL_EXTERNAL"), "· titoli", r.get("ENABLE_TITLE_GENERATION"),
      "· domande ricerca", r.get("ENABLE_SEARCH_QUERY_GENERATION"), "· domande documenti", r.get("ENABLE_RETRIEVAL_QUERY_GENERATION"))

e = api("GET", "/api/v1/retrieval/embedding")
corpo = {
    "RAG_EMBEDDING_ENGINE": "openai",
    "RAG_EMBEDDING_MODEL": EMBEDDING,
    "RAG_EMBEDDING_BATCH_SIZE": 16,
    "ENABLE_ASYNC_EMBEDDING": e.get("ENABLE_ASYNC_EMBEDDING", True),
    "RAG_EMBEDDING_CONCURRENT_REQUESTS": e.get("RAG_EMBEDDING_CONCURRENT_REQUESTS", 0),
    "RAG_EMBEDDING_QUERY_PREFIX": PREFISSO_DOMANDA,
    "RAG_EMBEDDING_CONTENT_PREFIX": PREFISSO_TESTO,
    "openai_config": {"url": LLAMA_SWAP, "key": sito.ENV.get("LLAMA_API_KEY") or os.environ.get("LLAMA_API_KEY", "")},
    "ollama_config": e.get("ollama_config") or {"url": "", "key": ""},
    "azure_openai_config": e.get("azure_openai_config") or {"url": "", "key": "", "version": ""},
}
r = api("POST", "/api/v1/retrieval/embedding/update", corpo)
print("embedding:", r.get("RAG_EMBEDDING_ENGINE"), r.get("RAG_EMBEDDING_MODEL"), "· lotti", r.get("RAG_EMBEDDING_BATCH_SIZE"),
      "· prefissi", repr(r.get("RAG_EMBEDDING_QUERY_PREFIX")), repr(r.get("RAG_EMBEDDING_CONTENT_PREFIX")),
      "· url", (r.get("openai_config") or {}).get("url"), "· chiave", bool((r.get("openai_config") or {}).get("key")))
