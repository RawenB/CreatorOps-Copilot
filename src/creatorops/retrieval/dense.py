"""Dense retrieval: embed the query and search Qdrant."""

from creatorops.config import settings
from creatorops.indexing.embeddings import Embedder
from creatorops.indexing.vectorstore import VectorStore


def open_store(dim: int) -> VectorStore:
    return VectorStore(settings.collection_name, dim, path=settings.qdrant_path)


class DenseRetriever:
    def __init__(self, embedder=None, store=None):
        self.embedder = embedder or Embedder(settings.embedding_model)
        self.store = store or open_store(self.embedder.dim)

    def search(self, query: str, top_k: int = 10, **filters) -> list[dict]:
        """filters: platform, doc_type, doc_id, as_of, latest_only (see VectorStore.search)."""
        vector = self.embedder.embed_query(query)
        return self.store.search(vector, top_k=top_k, **filters)
