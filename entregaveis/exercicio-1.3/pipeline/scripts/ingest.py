"""
Script de ingestão — ponto de entrada CLI.

Lê os documentos do Anexo A, divide em chunks, gera embeddings e
armazena no ChromaDB. Recria a coleção do zero a cada execução
(re-ingestão completa). Para re-ingestão incremental, ver README.

Execução (a partir de pipeline/):
    python -m scripts.ingest
"""

import os
import sys
import json

# Garante que pipeline/ está no sys.path quando executado como script
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import chromadb
from sentence_transformers import SentenceTransformer

from core.config import (
    DOCS, DOCS_DIR, CHROMA_DIR, CHUNKS_MAP_PATH,
    MODEL_NAME, COLLECTION_NAME,
)
from ingestion.loader import load_document
from ingestion.chunker import chunk_document


def ingest(docs_dir: str = DOCS_DIR, chroma_dir: str = CHROMA_DIR) -> None:
    os.makedirs(os.path.dirname(CHUNKS_MAP_PATH), exist_ok=True)

    print("Carregando modelo de embeddings...")
    model = SentenceTransformer(MODEL_NAME)

    client = chromadb.PersistentClient(path=chroma_dir)
    try:
        client.delete_collection(COLLECTION_NAME)
    except Exception:
        pass
    collection = client.create_collection(
        COLLECTION_NAME,
        metadata={"hnsw:space": "cosine"},
    )

    all_chunks: list[dict] = []

    for doc_id, authority, filename in DOCS:
        filepath = os.path.join(docs_dir, filename)
        if not os.path.exists(filepath):
            print(f"  AVISO: arquivo não encontrado: {filepath}")
            continue

        text = load_document(filepath)
        print(f"Processando {doc_id} ({filename})...")

        chunks = chunk_document(text, doc_id)
        for chunk in chunks:
            chunk["authority"] = authority

        all_chunks.extend(chunks)
        print(f"  {len(chunks)} chunks gerados")

    if not all_chunks:
        print("Nenhum documento processado. Verifique DOCS_DIR em core/config.py.")
        return

    print(f"\nGerando embeddings para {len(all_chunks)} chunks...")
    texts = [c["content"] for c in all_chunks]
    embeddings = model.encode(texts, show_progress_bar=True)

    collection.add(
        ids=[c["chunk_id"] for c in all_chunks],
        embeddings=embeddings.tolist(),
        documents=texts,
        metadatas=[
            {
                "doc_id": c["doc_id"],
                "section": c["section"],
                "authority": c["authority"],
            }
            for c in all_chunks
        ],
    )

    print(f"\nIngestão concluída: {len(all_chunks)} chunks armazenados.")
    print(f"Banco vetorial: {chroma_dir}")

    with open(CHUNKS_MAP_PATH, "w", encoding="utf-8") as f:
        json.dump(
            [{k: v for k, v in c.items() if k != "content"} for c in all_chunks],
            f,
            ensure_ascii=False,
            indent=2,
        )
    print(f"Mapa de chunks salvo em: {CHUNKS_MAP_PATH}")


if __name__ == "__main__":
    ingest()
