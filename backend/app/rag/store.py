import chromadb
from chromadb.config import Settings as ChromaSettings

from app.core.config import get_settings
from app.rag.embeddings import EmbeddingProvider

_clients: dict[str, chromadb.ClientAPI] = {}


def _client() -> chromadb.ClientAPI:
    path = get_settings().chroma_dir
    if path not in _clients:
        _clients[path] = chromadb.PersistentClient(path=path, settings=ChromaSettings(anonymized_telemetry=False))
    return _clients[path]


def get_collection(embedder: EmbeddingProvider):
    # One collection per embedding provider: vectors from different models are not comparable.
    return _client().get_or_create_collection(
        f"official_docs_{embedder.name}", metadata={"hnsw:space": "cosine"})


def delete_document(embedder: EmbeddingProvider, doc_id: str) -> None:
    get_collection(embedder).delete(where={"doc_id": doc_id})


def reset_all() -> None:
    c = _client()
    for col in c.list_collections():
        c.delete_collection(col.name if hasattr(col, "name") else col)
