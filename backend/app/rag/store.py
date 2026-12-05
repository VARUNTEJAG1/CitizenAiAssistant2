from app.core.config import get_settings
from app.rag.embeddings import EmbeddingProvider

_clients: dict[str, object] = {}


class _MemoryCollection:
    """Small process-local fallback used when ChromaDB is unavailable."""

    def __init__(self):
        self._rows: dict[str, dict] = {}

    def count(self):
        return len(self._rows)

    def add(self, ids, documents, embeddings, metadatas):
        for row_id, document, embedding, metadata in zip(ids, documents, embeddings, metadatas):
            self._rows[row_id] = {"document": document, "embedding": embedding, "metadata": metadata}

    def delete(self, where=None):
        doc_id = (where or {}).get("doc_id")
        if doc_id:
            self._rows = {key: row for key, row in self._rows.items() if row["metadata"].get("doc_id") != doc_id}

    def query(self, query_embeddings, n_results, where=None):
        q = query_embeddings[0]

        def matches(metadata):
            if not where:
                return True
            if "$and" in where:
                return all(metadata.get(k) == v for item in where["$and"] for k, v in item.items())
            return all(metadata.get(k) == v for k, v in where.items())

        rows = [(key, row) for key, row in self._rows.items() if matches(row["metadata"])]

        def cosine(row):
            e = row["embedding"]
            dot = sum(a * b for a, b in zip(q, e))
            qnorm = sum(v * v for v in q) ** 0.5
            enorm = sum(v * v for v in e) ** 0.5
            return dot / (qnorm * enorm) if qnorm and enorm else 0.0

        rows.sort(key=lambda item: cosine(item[1]), reverse=True)
        rows = rows[:n_results]
        return {
            "documents": [[row["document"] for _, row in rows]],
            "metadatas": [[row["metadata"] for _, row in rows]],
            "distances": [[1.0 - cosine(row) for _, row in rows]],
        }


def _client():
    path = get_settings().chroma_dir
    if path not in _clients:
        try:
            import chromadb
            from chromadb.config import Settings as ChromaSettings
            _clients[path] = chromadb.PersistentClient(path=path, settings=ChromaSettings(anonymized_telemetry=False))
        except ImportError:
            _clients[path] = _MemoryStore()
    return _clients[path]


class _MemoryStore:
    def __init__(self):
        self._collections: dict[str, _MemoryCollection] = {}

    def get_or_create_collection(self, name, metadata=None):
        return self._collections.setdefault(name, _MemoryCollection())

    def list_collections(self):
        return list(self._collections.values())

    def delete_collection(self, name):
        self._collections.pop(name, None)


def get_collection(embedder: EmbeddingProvider):
    return _client().get_or_create_collection(
        f"official_docs_{embedder.name}", metadata={"hnsw:space": "cosine"})


def delete_document(embedder: EmbeddingProvider, doc_id: str) -> None:
    get_collection(embedder).delete(where={"doc_id": doc_id})


def reset_all() -> None:
    c = _client()
    try:
        for col in c.list_collections():
            name = col.name if hasattr(col, "name") else col
            c.delete_collection(name)
    except Exception:
        pass
