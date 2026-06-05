# Pipeline RAG — NovaTech

Pipeline de Retrieval-Augmented Generation para o assistente de atendimento da NovaTech.

## Stack
- **Python 3.11+**
- **ChromaDB** — vector store local persistente
- **sentence-transformers** (`all-MiniLM-L6-v2`) — embeddings open-source
- **Claude** (chat) — LLM para geração da resposta final

---

## Arquitetura

```
pipeline/
├── core/               # Configuração e modelos de dados compartilhados
│   ├── config.py       # Paths, nomes de modelo, catálogo de documentos
│   └── schemas.py      # RetrievedChunk (dataclass)
│
├── ingestion/          # Camada de ingestão de documentos
│   ├── loader.py       # Leitura de arquivos
│   └── chunker.py      # Estratégias de chunking por tipo de documento
│
├── retrieval/          # Camada de busca vetorial
│   └── vector_store.py # ChromaDB client, embedding de queries, search()
│
├── prompt/             # Camada de montagem do prompt
│   ├── templates.py    # System prompt template (conteúdo editável)
│   └── builder.py      # Composição do prompt + pipeline end-to-end
│
├── tests/              # Testes contra o gabarito do Anexo B
│   ├── fixtures.py     # GABARITO (5 casos de teste)
│   └── test_pipeline.py# Lógica de avaliação e relatório
│
├── scripts/            # Pontos de entrada CLI
│   └── ingest.py       # Executa a ingestão completa
│
└── data/               # Artefatos gerados (não versionar chroma_db/)
    ├── chroma_db/      # Banco vetorial persistente
    ├── chunks_map.json # Mapa de chunks gerados na última ingestão
    └── test_results.json
```

### Fluxo de dados

```
Documentos (.md)
      │
      ▼ ingestion/loader.py
   Texto bruto
      │
      ▼ ingestion/chunker.py
   Chunks (por seção semântica)
      │
      ▼ retrieval/vector_store.py  ← ingestão
   ChromaDB (embeddings persistidos)
      │
      │  ← Query do atendente
      ▼ retrieval/vector_store.py  ← busca
   Top-K chunks mais similares
      │
      ▼ prompt/builder.py
   Prompt completo
      │
      ▼ LLM (Claude via chat)
   Resposta fundamentada com citações
```

---

## Como executar

> Execute sempre a partir da pasta `pipeline/`.

```bash
# Instalar dependências
pip install -r requirements.txt

# 1. Ingerir documentos (rodar uma vez; re-rodar para atualizar a base)
python -m scripts.ingest

# 2. Testar o pipeline com o gabarito do Anexo B
python -m tests.test_pipeline

# 3. Usar o pipeline manualmente (monta o prompt para colar no Claude)
python -c "
from prompt.builder import run_rag_pipeline
r = run_rag_pipeline('Qual o prazo de devolução para carga perigosa?')
print(r['prompt'])
"
```

---

## Estratégia de chunking

Chunking **por seção semântica** (heading Markdown), não por tamanho fixo.

Perguntas do atendente são específicas ("qual o prazo?", "qual o multiplicador para Norte?").
Um chunk autocontido com a seção completa responde sem depender de chunks adjacentes.

| Tipo de documento | Estratégia | Função |
|-------------------|-----------|--------|
| POL, PROC, SLA | Chunk por heading `##` / `###` | `split_by_section()` |
| FAQ | Chunk por par pergunta-resposta (`### Item N`) | `split_faq_by_item()` |

Para adicionar um novo tipo: registrar a condição em `chunker.chunk_document()`.

---

## Configuração

Todos os caminhos e parâmetros ficam em `core/config.py`. Nenhum valor é hardcoded nos módulos de lógica.

| Constante | Valor padrão | Descrição |
|-----------|-------------|-----------|
| `MODEL_NAME` | `all-MiniLM-L6-v2` | Modelo de embeddings |
| `TOP_K_DEFAULT` | `5` | Chunks retornados por query |
| `COLLECTION_NAME` | `novatech_docs` | Nome da coleção no ChromaDB |
| `DOCS_DIR` | `contexto/Prática 1/` | Origem dos documentos |
| `CHROMA_DIR` | `data/chroma_db/` | Banco vetorial persistente |
