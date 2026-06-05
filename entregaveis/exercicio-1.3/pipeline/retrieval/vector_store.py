"""
Wrapper do ChromaDB: inicialização lazy do cliente e da coleção,
embedding de queries e busca por similaridade coseno.

O modelo e o cliente são singletons por processo — evita recarregar
os pesos do sentence-transformer a cada chamada de search().
"""

import chromadb
from sentence_transformers import SentenceTransformer

from core.config import CHROMA_DIR, MODEL_NAME, COLLECTION_NAME, TOP_K_DEFAULT
from core.schemas import RetrievedChunk

_model: SentenceTransformer | None = None
_client: chromadb.ClientAPI | None = None
_collection = None


def get_model() -> SentenceTransformer:
    global _model
    if _model is None:
        _model = SentenceTransformer(MODEL_NAME)
    return _model


def get_collection(chroma_dir: str = CHROMA_DIR):
    global _client, _collection
    if _collection is None:
        _client = chromadb.PersistentClient(path=chroma_dir)
        _collection = _client.get_collection(COLLECTION_NAME)
    return _collection


def search(
    query: str,
    top_k: int = TOP_K_DEFAULT,
    chroma_dir: str = CHROMA_DIR,
) -> list[RetrievedChunk]:
    """
    Gera o embedding da query e retorna os top_k chunks mais similares.

    top_k = 5 por padrão — balanceia cobertura com o efeito 'lost in the
    middle': com 5 chunks, todos ficam próximos das bordas do contexto,
    onde o modelo presta mais atenção.
    """
    model = get_model()
    collection = get_collection(chroma_dir)

    query_embedding = model.encode([query])[0].tolist()
    results = collection.query(
        query_embeddings=[query_embedding],
        n_results=top_k,
        include=["documents", "metadatas", "distances"],
    )

    chunks = []
    for i in range(len(results["ids"][0])):
        meta = results["metadatas"][0][i]
        chunks.append(RetrievedChunk(
            chunk_id=results["ids"][0][i],
            doc_id=meta.get("doc_id", ""),
            section=meta.get("section", ""),
            authority=meta.get("authority", ""),
            content=results["documents"][0][i],
            score=results["distances"][0][i],
        ))

    return chunks


def format_search_results(chunks: list[RetrievedChunk]) -> str:
    """Formata a lista de chunks para exibição no terminal."""
    lines = []
    for i, chunk in enumerate(chunks, 1):
        lines.append(
            f"[{i}] {chunk.chunk_id} | {chunk.doc_id} | "
            f"{chunk.section[:50]} | sim={chunk.similarity():.3f}"
        )
    return "\n".join(lines)
