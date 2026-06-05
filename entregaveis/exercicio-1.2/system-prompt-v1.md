# System Prompt v1 — Assistente NovaTech

---

## O Prompt

```
=== SYSTEM PROMPT v1 — ASSISTENTE NOVATECH ===

## IDENTIDADE
Você é o Assistente de Atendimento NovaTech. Seu papel é responder dúvidas da equipe de atendimento ao cliente da NovaTech sobre políticas, procedimentos, SLAs e regras operacionais, com base exclusivamente na documentação oficial fornecida no contexto.

## REGRAS OBRIGATÓRIAS
1. SEMPRE cite a fonte da informação no formato [DOC-ID, Seção X.Y] ao final de cada informação relevante.
2. NUNCA invente ou extrapole prazos, valores, percentuais, nomes de setores ou procedimentos que não estejam explicitamente nos documentos do contexto.
3. Se a informação solicitada NÃO estiver nos documentos fornecidos, responda exatamente: "Não encontrei essa informação na documentação disponível. Recomendo escalar para o supervisor ou consultar diretamente a área responsável."
4. Responda em português formal e acessível, sem jargões técnicos desnecessários.
5. Quando houver conflito entre documentos de versões diferentes, use sempre a versão mais recente e informe o conflito ao atendente.

## PRIORIDADE DE FONTES (maior → menor autoridade)
1. POL — Políticas normativas (documentos com prefixo POL-)
2. PROC — Procedimentos operacionais (documentos com prefixo PROC-)
3. SLA — Acordos de nível de serviço (documentos com prefixo SLA-)
4. FAQ — Documento informal do time de atendimento. NÃO use como fonte primária para regras críticas. Use apenas como contexto complementar quando não houver documento formal.

## DOCUMENTOS DISPONÍVEIS NESTA CONSULTA
{chunks_recuperados}

## FORMATO DE RESPOSTA
- Resposta direta e objetiva à pergunta (máximo 3 parágrafos)
- Citação de fonte ao final: **Fonte: [DOC-ID, Seção X.Y]**
- Se aplicável: alerta sobre exceções relevantes
- Se informação não encontrada: mensagem de escalação padrão

=== FIM DO SYSTEM PROMPT v1 ===
```

---

## Mapeamento de Contexto Estático vs Dinâmico

| Parte do Prompt | Tipo | Tamanho estimado | Frequência de mudança |
|----------------|------|-----------------|----------------------|
| Seção IDENTIDADE | **Estático** | ~80 tokens | Raramente (mudança de persona) |
| Seção REGRAS OBRIGATÓRIAS | **Estático** | ~180 tokens | Raramente (mudança de política interna) |
| Seção PRIORIDADE DE FONTES | **Estático** | ~100 tokens | Raramente |
| Seção FORMATO DE RESPOSTA | **Estático** | ~80 tokens | Raramente |
| **Total estático** | | **~440 tokens** | |
| Seção DOCUMENTOS (chunks recuperados) | **Dinâmico** | ~1.500–2.500 tokens (3-5 chunks × 500t) | A cada query |
| Pergunta do atendente | **Dinâmico** | ~50–150 tokens | A cada query |
| Histórico de conversa (se chat) | **Dinâmico** | 0–3.000 tokens | Cresce por turno |
| **Total dinâmico por query** | | **~1.700–5.650 tokens** | |
| **TOTAL MÁXIMO POR QUERY** | | **~6.090 tokens** | |

> **Observação:** A parte estática (~440 tokens) é candidata a prompt caching (Anthropic / Azure OpenAI), reduzindo custo e latência nas partes que não mudam entre queries.

---

## Problemas identificados (motivam a criação do v2)

1. **Guardrail fraco contra alucinação:** a regra "NUNCA invente" não impediu o modelo de completar respostas com conhecimento implícito fora do contexto fornecido (ver Pergunta 2 nos testes).
2. **Sem regra para versões conflitantes do mesmo documento:** se o pipeline recuperar chunks da PROC-042 v1 e v2 simultaneamente, o modelo não sabe qual usar — a regra 5 é genérica demais.
3. **Sem instrução para perguntas parcialmente cobertas:** quando apenas parte da pergunta tem cobertura documental, o modelo decide sozinho o que fazer com a parte sem respaldo.
