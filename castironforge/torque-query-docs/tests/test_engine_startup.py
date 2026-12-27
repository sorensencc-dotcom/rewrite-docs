"""
Startup must not need a reachable Ollama server.

llama-index-llms-ollama asks the server for the model's context length
(client.show) the first time llm.metadata is read when context_window is
left at its -1 default. The query engine reads llm.metadata while it is
built, so without an explicit context_window the service never turns
healthy when Ollama is down (as in CI). These tests pin that behaviour.
"""

from unittest import mock

from llama_index.core import Settings

from src.rag import engine


def _cfg(**models):
    base = {"llm": "llama3.2:1b", "embedding": "nomic-embed-text", "reranker": "x"}
    base.update(models)
    return {"models": base}


def test_init_runtime_sets_explicit_context_window():
    with mock.patch.object(engine, "init_reranker"):
        engine.init_runtime(_cfg())
    assert Settings.llm.context_window == engine.DEFAULT_LLM_CONTEXT_WINDOW


def test_init_runtime_reads_context_window_from_config():
    with mock.patch.object(engine, "init_reranker"):
        engine.init_runtime(_cfg(llm_context_window=4096))
    assert Settings.llm.context_window == 4096


def test_llm_metadata_does_not_contact_ollama():
    with mock.patch.object(engine, "init_reranker"):
        engine.init_runtime(_cfg())
    llm = Settings.llm
    with mock.patch.object(type(llm), "client", new_callable=mock.PropertyMock) as client:
        meta = llm.metadata
    client.assert_not_called()
    assert meta.context_window == engine.DEFAULT_LLM_CONTEXT_WINDOW
