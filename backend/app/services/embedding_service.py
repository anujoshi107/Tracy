from __future__ import annotations

from functools import lru_cache

from sentence_transformers import SentenceTransformer
# SentenceTransformer is a class whose job is to load and operate an embedding model. 
# The official docs describe it as a model class that maps text into dense embeddings.
from app.config import EMBEDDING_MODEL

## it caches the model instance, not every embedding.
@lru_cache(maxsize=1)
 # Load and cache the SentenceTransformer embedding model
def get_embedding_model() -> SentenceTransformer:
    return SentenceTransformer(EMBEDDING_MODEL)

# Convert multiple text strings into normalized embedding vectors
def embed_texts(texts: list[str]) -> list[list[float]]:
    if not texts:
        return []
    vectors = get_embedding_model().encode(
        texts,
        normalize_embeddings=True,
        convert_to_numpy=True,
        show_progress_bar=False,
    )
    return vectors.astype("float32").tolist()

# Convert one user query into a single embedding vector for retrieval.
def embed_query(query: str) -> list[float]:
    return embed_texts([query])[0]
