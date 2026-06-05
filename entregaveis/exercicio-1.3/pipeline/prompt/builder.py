"""
Montagem do prompt completo para o LLM.

Responsabilidades:
- Formatar os chunks recuperados como contexto legível
- Compor system prompt + contexto + pergunta
- Executar o pipeline end-to-end (busca → prompt)

Os chunks são posicionados imediatamente antes da pergunta do atendente
(não no início do system prompt) para mitigar o efeito 'lost in the middle':
a informação relevante fica próxima da query, maximizando atenção do modelo.
"""

from core.config import TOP_K_DEFAULT
from core.schemas import RetrievedChunk
from prompt.templates import SYSTEM_PROMPT_TEMPLATE
from retrieval.vector_store import search, format_search_results


def format_chunks_for_prompt(chunks: list[RetrievedChunk]) -> str:
    """Serializa os chunks como bloco de texto estruturado para o LLM."""
    sections = []
    for chunk in chunks:
        sections.append(
            f"--- [{chunk.chunk_id}] {chunk.doc_id} | {chunk.section} "
            f"(autoridade: {chunk.authority}) ---\n{chunk.content}"
        )
    return "\n\n".join(sections)


def build_prompt(query: str, chunks: list[RetrievedChunk]) -> str:
    """Monta o prompt final: system prompt preenchido + pergunta do atendente."""
    chunks_context = format_chunks_for_prompt(chunks)
    system = SYSTEM_PROMPT_TEMPLATE.format(chunks_context=chunks_context)
    return f"{system}\n## PERGUNTA DO ATENDENTE\n{query}"


def run_rag_pipeline(
    query: str,
    top_k: int = TOP_K_DEFAULT,
    verbose: bool = True,
) -> dict:
    """
    Executa o pipeline completo: busca → montagem de prompt.
    Retorna dict com chunks recuperados e prompt pronto para o LLM.

    Para obter a resposta final: cole o campo 'prompt' no Claude (chat)
    ou conecte a um LLM via API.
    """
    if verbose:
        print(f"\n{'='*60}\nQUERY: {query}\n{'='*60}")

    chunks = search(query, top_k=top_k)

    if verbose:
        print(f"\nChunks recuperados (top {top_k}):")
        print(format_search_results(chunks))

    prompt = build_prompt(query, chunks)

    if verbose:
        tokens_est = int(len(prompt.split()) / 0.75)
        print(f"\nPrompt montado: ~{tokens_est} tokens estimados")

    return {
        "query": query,
        "top_k": top_k,
        "chunks_retrieved": [
            {
                "chunk_id": c.chunk_id,
                "doc_id": c.doc_id,
                "section": c.section,
                "similarity": round(c.similarity(), 4),
                "content_preview": c.content[:200] + "..." if len(c.content) > 200 else c.content,
            }
            for c in chunks
        ],
        "prompt": prompt,
    }
