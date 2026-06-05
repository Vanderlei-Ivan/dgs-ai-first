"""
Configurações centralizadas do pipeline de RAG.
Todos os outros módulos importam constantes daqui — nenhum caminho
ou nome de modelo fica hardcoded espalhado pelo código.
"""

import os

# Raiz do pacote pipeline/
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# Documentos de origem (3 níveis acima de pipeline/ → raiz do projeto)
DOCS_DIR = os.path.normpath(os.path.join(BASE_DIR, "..", "..", "..", "contexto", "Prática 1"))

# Artefatos gerados pelo pipeline
CHROMA_DIR = os.path.join(BASE_DIR, "data", "chroma_db")
CHUNKS_MAP_PATH = os.path.join(BASE_DIR, "data", "chunks_map.json")
TEST_RESULTS_PATH = os.path.join(BASE_DIR, "data", "test_results.json")

# Modelo de embeddings (sentence-transformers)
MODEL_NAME = "all-MiniLM-L6-v2"

# ChromaDB
COLLECTION_NAME = "novatech_docs"

# Retrieval
TOP_K_DEFAULT = 5

# Catálogo de documentos: (doc_id, autoridade, nome_do_arquivo)
DOCS: list[tuple[str, str, str]] = [
    ("POL-001",     "normativo",    "POL-001-politica-devolucao.md"),
    ("PROC-042-v1", "procedimento", "PROC-042-frete-especial-v1.md"),
    ("PROC-042-v2", "procedimento", "PROC-042-v2-frete-especial-revisado.md"),
    ("SLA-2024",    "contratual",   "SLA-2024-tabela-sla-clientes.md"),
    ("FAQ",         "informal",     "FAQ-atendimento.md"),
]
