# Exercício 1.3 — Análise dos Testes e Problemas Identificados

## Resultados reais de execução

**Data de execução:** 2026-06-12
**Modelo de embedding:** `all-MiniLM-L6-v2` (sentence-transformers)
**Vector store:** ChromaDB (cosine similarity) | **Base:** 37 chunks (5 documentos)
**Resultado:** 3/5 testes passaram — atende ao critério mínimo (≥ 3/5)

| # | Pergunta | Top-1 recuperado | Similarity | Chunks esperados encontrados | Passou? |
|---|---------|-----------------|-----------|------------------------------|---------|
| 1 | "Qual o prazo de devolução?" | `POL-001-SEC08` | 0.633 | POL-001 ✅ | ✅ PASSOU |
| 2 | "Posso devolver carga perigosa?" | `FAQ-ITEM01` | 0.618 | POL-001 ❌ (FAQ dominou) | ❌ FALHOU |
| 3 | "Qual o SLA do cliente Gold?" | `SLA-2024-SEC06` | 0.549 | SLA-2024 ✅ | ✅ PASSOU |
| 4 | "Frete para 600kg para Manaus?" | `PROC-042-v1-SEC02` | 0.474 | PROC-042-v2 ✅ (porém v1 em top-1) | ❌ FALHOU |
| 5 | "O que acontece com carga danificada?" | `FAQ-ITEM07` | 0.695 | FAQ ✅ | ✅ PASSOU |

> Arquivo com resultados completos: [`test_results.json`](test_results.json)

### Análise das falhas

**Teste 2 — "Posso devolver carga perigosa?"**
O FAQ dominou o top-3 (FAQ-ITEM01 sim=0.618, FAQ-ITEM04 sim=0.579, FAQ-ITEM07 sim=0.546) e o POL-001 não apareceu. A palavra "devolver" é muito frequente no FAQ, fazendo com que chunks FAQ recebam score de similaridade maior do que o POL-001 que contém a regra de exceção. O embedding semântico de "carga perigosa" não foi suficiente para superar a frequência de "devolver" no FAQ. Isso é o mesmo risco previsto na análise: o assistente responderia usando FAQ como fonte primária — comportamento incorreto.

**Teste 4 — "Frete para 600kg para Manaus?"**
A v2 foi recuperada (posições 2, 3, 4), mas a v1 ficou em posição 1 (`PROC-042-v1-SEC02`, sim=0.474). O problema de contradição de versões se confirmou exatamente como descrito na análise: sem `deduplicate_by_doc_version`, o LLM receberia v1 como chunk mais influente.

---

## Resultados dos 5 testes (análise prévia — gabarito: Anexo B)

| # | Pergunta | Chunks Esperados | Resultado Esperado | Problema Potencial |
|---|---------|-----------------|-------------------|-------------------|
| 1 | "Qual o prazo de devolução?" | POL-001-A, POL-001-B | POL-001 nos top-3 | Baixo risco — query direta |
| 2 | "Posso devolver carga perigosa?" | POL-001-B | Resposta: NÃO | Risco: confundir exceção com regra; FAQ-03 pode aparecer |
| 3 | "Qual o SLA do cliente Gold?" | SLA-2024-B | SLA nos top-3 | Baixo risco |
| 4 | "Frete para 600kg para Manaus?" | PROC-042v2-B, PROC-042v2-A | PROC-042-v2 no top-1 | **Alto risco**: v1 e v2 na mesma base — contradição |
| 5 | "O que acontece com carga danificada?" | FAQ-38 | FAQ como única fonte | **GAP**: sem documento formal |

---

## Problema 1 — Contradição entre versões do mesmo documento

**Descrição:**
Ao buscar "frete para 600kg para Manaus", o pipeline pode recuperar chunks da PROC-042 v1 **e** da PROC-042 v2 simultaneamente. Ambas estão na base vetorial porque nenhuma foi marcada como obsoleta. O resultado é que o assistente recebe no contexto:

- PROC-042-v1: multiplicador Norte = **1.6**, prazo adicional = **+2 dias**
- PROC-042-v2: multiplicador Norte = **1.8**, prazo adicional = **+3 dias**

O LLM pode misturar os valores (ex: usar multiplicador da v1 com prazo da v2, ou vice-versa), gerando uma resposta internamente inconsistente e factualmente errada para qualquer das duas versões.

**Evidência no gabarito (Anexo B):**
> "Qual o multiplicador para o Sudeste?" → PROC-042v2-B | PROC-042-B (versão antiga — contradição: 1.0 vs 1.1)

**Proposta de correção:**
1. **Metadado de versão + filtro por doc_id:** Ao adicionar os chunks ao ChromaDB, incluir `doc_version` como metadado. Na etapa de re-ranking (pós-retrieval), para qualquer conjunto de chunks que compartilhe o mesmo `doc_id` base (ex: "PROC-042"), manter apenas o de maior versão.

```python
# Re-ranking pós-retrieval em search.py
def deduplicate_by_doc_version(chunks: list[RetrievedChunk]) -> list[RetrievedChunk]:
    """Remove chunks de versões antigas quando versão mais recente foi recuperada."""
    doc_groups = {}
    for chunk in chunks:
        base_doc = chunk.doc_id.split("-v")[0]  # "PROC-042-v2" → "PROC-042"
        version = float(chunk.doc_id.split("-v")[-1]) if "-v" in chunk.doc_id else 1.0
        if base_doc not in doc_groups or version > doc_groups[base_doc][0]:
            doc_groups[base_doc] = (version, chunk)
    return [v[1] for v in doc_groups.values()]
```

2. **Regra no system prompt** (já incluída no v2): "quando dois documentos conflitarem, use o mais recente e avise o atendente".

3. **Longo prazo:** Implementar pipeline de gestão documental que marca explicitamente documentos obsoletos no ChromaDB (soft-delete de chunks da versão anterior quando uma nova versão é ingerida).

---

## Problema 2 — Ausência de documento formal para carga danificada

**Descrição:**
A pergunta "O que acontece com carga que chegou danificada?" não tem cobertura em nenhum documento formal (POL, PROC, SLA). A única fonte é o FAQ-Atendimento, que é explicitamente marcado como informal e não validado. O pipeline recupera o FAQ-38 como chunk mais relevante, mas:

- O assistente não sabe distinguir automaticamente que o FAQ é menos confiável que os documentos formais.
- Se o system prompt não tiver instrução clara sobre isso, o assistente pode responder com confiança alta usando fonte de baixa confiabilidade.
- O processo descrito no FAQ (registrar em 48h, enviar para sinistros@novatech.com.br) pode estar desatualizado — o FAQ não tem data de atualização controlada.

**Evidência no gabarito (Anexo B):**
> "O que acontece com carga danificada?" → FAQ-38 | Nenhum documento formal cobre isso

**Proposta de correção:**
1. **Threshold de score de similaridade + metadado de autoridade:** Implementar lógica que verifica se todos os chunks recuperados têm `authority == "informal"`. Nesse caso, o assistente recebe instrução adicional para indicar a baixa confiabilidade da fonte.

```python
# Em rag.py — injeta aviso quando só fontes informais foram encontradas
def check_source_quality(chunks: list[RetrievedChunk]) -> str:
    all_informal = all(c.authority == "informal" for c in chunks)
    if all_informal:
        return (
            "\n⚠️ AVISO: Todos os documentos recuperados são informais (FAQ). "
            "Não há documentação formal cobrindo esta consulta. "
            "Informe o atendente que a resposta vem de fonte informal e "
            "recomende confirmação com a área responsável."
        )
    return ""
```

2. **Longo prazo:** Criar documento formal `POL-002 — Tratamento de Carga Danificada em Trânsito` para cobrir o gap identificado. Isso elimina a dependência do FAQ informal para um caso operacional relevante.

---

## Resumo dos aprendizados

O pipeline de RAG é um **sistema de engenharia de dados**, não apenas uma chamada de API. Os problemas mais críticos identificados não são do modelo de linguagem, mas da **qualidade e estrutura dos dados ingeridos**:

1. **Garbage in, garbage out:** documentos contraditórios na base geram respostas contraditórias, independentemente do LLM.
2. **Metadados são tão importantes quanto o conteúdo:** sem `doc_version` e `authority` nos metadados, não é possível implementar lógica de re-ranking e filtros de qualidade.
3. **Gaps de cobertura devem ser documentados e comunicados:** o pipeline deve ser capaz de dizer "não sei" com confiança, o que é mais seguro do que responder com baixa qualidade.
