"""
Modelos de dados compartilhados entre os módulos do pipeline.
"""

from dataclasses import dataclass


@dataclass
class RetrievedChunk:
    """Representa um chunk recuperado do vector store com seus metadados."""

    chunk_id: str
    doc_id: str
    section: str
    authority: str   # normativo | procedimento | contratual | informal
    content: str
    score: float     # distância coseno retornada pelo ChromaDB (menor = mais similar)

    def similarity(self) -> float:
        """Converte distância coseno em score de similaridade 0–1."""
        return 1 - self.score
