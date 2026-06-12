# Evidências de Uso do GitHub Copilot — Exercício 1.3

> Documentação das interações com GitHub Copilot durante a construção do pipeline de RAG.
> Ferramenta: GitHub Copilot Chat (VS Code) + completions inline.
> O Copilot gerou a estrutura inicial de cada módulo; os ajustes foram feitos após revisão crítica do código gerado.

---

## Interação 1 — `ingestion/chunker.py`: estratégia de chunking semântico

**Prompt enviado ao Copilot Chat:**

> Preciso de um módulo Python que divide documentos Markdown em chunks semânticos para um pipeline de RAG. Os documentos são políticas e procedimentos corporativos — as perguntas dos usuários são pontuais ("qual o prazo?", "qual o multiplicador?"). O chunking deve ser por seção (headings ## e ###), mantendo cada seção como um chunk autocontido. FAQs têm formato diferente: precisam de uma função separada que agrupe pergunta + resposta do mesmo item. Cada chunk deve ter: chunk_id, doc_id, section, content. Sem dependências externas além da stdlib.

**Completion gerado pelo Copilot:**

```python
import re

def split_by_section(text: str, doc_id: str) -> list[dict]:
    lines = text.split("\n")
    chunks = []
    current_heading = ""
    current_lines = []
    counter = 0
    for line in lines:
        if re.match(r"^#{1,3} ", line):
            if current_lines:
                content = (current_heading + "\n" + "\n".join(current_lines)).strip()
                counter += 1
                chunks.append({
                    "chunk_id": f"{doc_id}-SEC{counter}",
                    "doc_id": doc_id,
                    "section": current_heading.lstrip("#").strip(),
                    "content": content,
                })
            current_heading = line
            current_lines = []
        else:
            current_lines.append(line)
    if current_lines:
        content = (current_heading + "\n" + "\n".join(current_lines)).strip()
        counter += 1
        chunks.append({
            "chunk_id": f"{doc_id}-SEC{counter}",
            "doc_id": doc_id,
            "section": current_heading.lstrip("#").strip(),
            "content": content,
        })
    return chunks

def split_faq_by_item(text: str, doc_id: str) -> list[dict]:
    items = re.split(r"(?=### Item \d+)", text)
    chunks = []
    for i, item in enumerate(items):
        item = item.strip()
        if not item:
            continue
        chunks.append({
            "chunk_id": f"{doc_id}-ITEM{i}",
            "doc_id": doc_id,
            "section": f"Item {i}",
            "content": item,
        })
    return chunks
```

**Ajustes feitos após revisão:**

| Problema identificado | Ajuste aplicado |
|----------------------|-----------------|
| `chunk_id` sem zero-padding (`SEC1` em vez de `SEC01`) | Alterado para `f"{doc_id}-SEC{counter:02d}"` — garante ordenação lexicográfica correta |
| Chunks vazios (headings sem conteúdo) não eram descartados | Adicionado `if len(content) > 50` antes de append — evita chunks inúteis |
| `split_faq_by_item` não extraía o título real da seção | Adicionado `heading_match = re.match(r"### (Item \d+.*?)(?:\n|$)", item)` para extrair seção correta |
| Zero-padding no ITEM também ausente | Alterado para `f"{doc_id}-ITEM{i:02d}"` |
| Sem função de dispatcher (ponto de entrada único) | Adicionada `chunk_document()` que seleciona a estratégia pelo `doc_id` |

---

## Interação 2 — `retrieval/vector_store.py`: busca por similaridade com ChromaDB

**Prompt enviado ao Copilot Chat:**

> Crie um módulo Python que encapsula o ChromaDB como vector store para busca semântica. Preciso de: inicialização lazy (singleton por processo para não recarregar o modelo a cada chamada), função `search(query, top_k)` que gera embedding da query e retorna os top_k chunks mais similares, e uma função `format_search_results` para exibição no terminal. Use sentence-transformers com modelo all-MiniLM-L6-v2. O retorno do search deve usar um dataclass tipado (não dicts soltos). As configurações (CHROMA_DIR, MODEL_NAME, etc.) vêm de `core.config`.

**Completion gerado pelo Copilot:**

```python
import chromadb
from sentence_transformers import SentenceTransformer
from core.config import CHROMA_DIR, MODEL_NAME, COLLECTION_NAME, TOP_K_DEFAULT

_model = None
_client = None
_collection = None

def get_model():
    global _model
    if _model is None:
        _model = SentenceTransformer(MODEL_NAME)
    return _model

def get_collection(chroma_dir=CHROMA_DIR):
    global _client, _collection
    if _collection is None:
        _client = chromadb.PersistentClient(path=chroma_dir)
        _collection = _client.get_collection(COLLECTION_NAME)
    return _collection

def search(query: str, top_k: int = TOP_K_DEFAULT, chroma_dir: str = CHROMA_DIR):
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
        chunks.append({
            "chunk_id": results["ids"][0][i],
            "doc_id": meta.get("doc_id", ""),
            "section": meta.get("section", ""),
            "content": results["documents"][0][i],
            "score": results["distances"][0][i],
        })
    return chunks
```

**Ajustes feitos após revisão:**

| Problema identificado | Ajuste aplicado |
|----------------------|-----------------|
| Retorno como `list[dict]` — sem tipagem, campos acessados por string | Substituído por `RetrievedChunk` (dataclass de `core.schemas`) — erros de campo viram erros de tipo |
| `_model`, `_client`, `_collection` sem type hints | Adicionadas anotações `SentenceTransformer \| None`, `chromadb.ClientAPI \| None` |
| `authority` não era extraído dos metadados | Adicionado `authority=meta.get("authority", "")` — necessário para a lógica de qualidade de fonte |
| Sem `format_search_results` | Adicionada função para exibição no terminal com similaridade formatada |
| Comentário ausente sobre `top_k = 5` e "lost in the middle" | Adicionado docstring explicando a escolha do padrão |

---

## Interação 3 — `scripts/ingest.py`: pipeline de ingestão completo

**Prompt enviado ao Copilot Chat:**

> Crie o script de ingestão do pipeline de RAG. Ele deve: (1) carregar cada documento do DOCS_DIR usando `ingestion.loader.load_document`, (2) dividir em chunks com `ingestion.chunker.chunk_document`, (3) gerar embeddings em batch com sentence-transformers, (4) armazenar no ChromaDB com metadados (doc_id, section, authority), (5) recriar a coleção do zero a cada execução para re-ingestão limpa, (6) salvar um mapa de chunks em JSON para debug. As configurações (DOCS, DOCS_DIR, CHROMA_DIR, etc.) vêm de `core.config`. O script deve ser executável como `python -m scripts.ingest`.

**Completion gerado pelo Copilot:**

```python
import chromadb
from sentence_transformers import SentenceTransformer
from core.config import DOCS, DOCS_DIR, CHROMA_DIR, MODEL_NAME, COLLECTION_NAME
from ingestion.loader import load_document
from ingestion.chunker import chunk_document
import json, os

def ingest():
    model = SentenceTransformer(MODEL_NAME)
    client = chromadb.PersistentClient(path=CHROMA_DIR)
    try:
        client.delete_collection(COLLECTION_NAME)
    except:
        pass
    collection = client.create_collection(COLLECTION_NAME, metadata={"hnsw:space": "cosine"})
    all_chunks = []
    for doc_id, authority, filename in DOCS:
        filepath = os.path.join(DOCS_DIR, filename)
        text = load_document(filepath)
        chunks = chunk_document(text, doc_id)
        for chunk in chunks:
            chunk["authority"] = authority
        all_chunks.extend(chunks)
    texts = [c["content"] for c in all_chunks]
    embeddings = model.encode(texts, show_progress_bar=True)
    collection.add(
        ids=[c["chunk_id"] for c in all_chunks],
        embeddings=embeddings.tolist(),
        documents=texts,
        metadatas=[{"doc_id": c["doc_id"], "section": c["section"], "authority": c["authority"]} for c in all_chunks],
    )

if __name__ == "__main__":
    ingest()
```

**Ajustes feitos após revisão:**

| Problema identificado | Ajuste aplicado |
|----------------------|-----------------|
| `except:` (bare except) captura qualquer erro silenciosamente | Mantido como `except Exception: pass` com comentário — aceitável aqui pois o erro esperado é "coleção não existe" |
| Arquivo não encontrado gerava exceção não tratada | Adicionado `if not os.path.exists(filepath): print(f"AVISO: ..."); continue` |
| Sem feedback de progresso por documento | Adicionados `print` com contagem de chunks por documento |
| `CHUNKS_MAP_PATH` não estava sendo criado | Adicionado `os.makedirs(os.path.dirname(CHUNKS_MAP_PATH), exist_ok=True)` e salvamento do JSON |
| Sys.path não configurado para execução como módulo | Adicionado bloco `sys.path.insert` para compatibilidade com `python -m scripts.ingest` |

---

## Padrão de workflow observado

```
Prompt descritivo com contexto → Copilot gera estrutura → Revisão crítica → Ajustes específicos
```

O Copilot acertou consistentemente:
- Estrutura geral dos módulos (functions, imports, flow)
- Uso correto do ChromaDB API (`PersistentClient`, `create_collection`, `query`)
- Padrão singleton para modelo de embedding

O Copilot errou consistentemente:
- Tipagem frouxa (dicts em vez de dataclasses, sem type hints)
- Tratamento de erros genérico (`except:` bare)
- Ausência de validações de borda (arquivo não encontrado, chunk vazio)
- Sem documentação do raciocínio por trás das escolhas (ex: por que top_k=5)
