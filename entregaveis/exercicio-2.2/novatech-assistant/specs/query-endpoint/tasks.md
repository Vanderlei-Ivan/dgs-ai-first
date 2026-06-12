# Tasks — Query Endpoint

> Gerado a partir de `specs/query-endpoint/plan.md`.
> Contexto: o protótipo open-source (ChromaDB + sentence-transformers, Dev 1.3 do cenário 1) validou a abordagem RAG. Este código é a versão de produção com Azure AI Search e Azure OpenAI.

---

## TASK-001 — Setup do HTTP trigger e validação de input (P)

**Descrição:** Criar o Azure Function HTTP trigger para `POST /api/query` com validação de input via Zod. É o ponto de entrada do endpoint — todas as outras tasks dependem desta.

**Arquivos:**
- `src/functions/query/validator.ts`
- `src/functions/query/handler.ts`

**Critérios de aceite:**
- `POST /api/query` com body `{ question: "" }` (string vazia) retorna `400` com mensagem de erro descritiva
- `POST /api/query` sem o campo `question` retorna `400`
- `POST /api/query` com body `{ question: "texto válido" }` retorna `200`
- Request e response têm schema Zod explícito — nenhum campo `any`
- Logs de entrada e saída usam `pino` com `correlation_id` gerado por request
- Nenhum `console.log` no código

**Dependências:** nenhuma

**Estimativa:** P

---

## TASK-002 — Geração de embedding via Azure OpenAI (M)

**Descrição:** Implementar a função que converte a pergunta do atendente em vetor de embedding usando o deployment `text-embedding-ada-002` no Azure OpenAI.

**Arquivos:**
- `src/services/completion.ts` (função `generateEmbedding`)

**Critérios de aceite:**
- Função recebe `string` e retorna `number[]` (vetor de embedding)
- Falhas transientes do Azure (429, 503) são retentadas com exponential backoff: máximo 3 tentativas, jitter aleatório, timeout de 10s por tentativa
- Falhas permanentes (401, 400) lançam `AzureAuthError` ou `InvalidInputError` sem retry
- Log estruturado inclui: `operation: "generate_embedding"`, `correlation_id`, `attempt_number`, `duration_ms`
- Tipo de retorno explícito — sem `any`

**Dependências:** TASK-001 (shared/logger, shared/errors)

**Estimativa:** M

---

## TASK-003 — Busca de chunks no Azure AI Search (M)

**Descrição:** Implementar a função de busca semântica/vetorial que recupera os top-5 chunks mais relevantes para a pergunta do atendente.

**Arquivos:**
- `src/services/search.ts` (função `searchChunks`)

**Critérios de aceite:**
- Função recebe vetor de embedding e retorna array de até 5 chunks com campos: `content`, `source_document`, `vigencia`, `score`
- Retorna array vazio (não lança exceção) quando nenhum chunk é encontrado
- Falhas transientes do Azure retentadas com mesma política de TASK-002
- Chunks são retornados ordenados por `score` decrescente
- Log estruturado inclui: `operation: "search_chunks"`, `chunks_found`, `top_score`, `correlation_id`

**Dependências:** TASK-001, TASK-002

**Estimativa:** M

---

## TASK-004 — Montagem do prompt respeitando context budget (P)

**Descrição:** Implementar a função que monta o prompt final para o GPT-4o a partir do system prompt, chunks recuperados e pergunta do atendente, respeitando o budget definido na ADR-0002 e a política de documentos contraditórios da ADR-0003.

**Arquivos:**
- `src/services/prompt-builder.ts` (função `buildPrompt`)

**Critérios de aceite:**
- System prompt nunca excede ~4.000 tokens
- Chunks somados nunca excedem ~8.000 tokens — se o total ultrapassar, os chunks com menor `score` são descartados primeiro
- Quando dois chunks têm o mesmo `source_document` em versões diferentes, o chunk com `vigencia` mais recente é mantido e o mais antigo descartado (ADR-0003)
- Histórico de conversa limitado a 3 turnos anteriores
- Função retorna `{ messages: ChatMessage[], tokensUsed: number }` — sem `any`
- Lança `ContextBudgetExceededError` se o system prompt sozinho ultrapassar o limite

**Dependências:** TASK-001, TASK-003

**Estimativa:** P

---

## TASK-005 — Geração de completion e resposta com source_document (M)

**Descrição:** Implementar a função de chat completion e montar a resposta final do endpoint com a resposta do modelo e a referência ao documento-fonte.

**Arquivos:**
- `src/services/completion.ts` (função `generateCompletion`)
- `src/functions/query/response-builder.ts`

**Critérios de aceite:**
- Função `generateCompletion` recebe `ChatMessage[]` e retorna `{ answer: string, usage: TokenUsage }`
- Resposta do endpoint segue schema: `{ answer: string, source_document: string, confidence: "high" | "low" | "not_found" }`
- `source_document` é preenchido com o campo `source_document` do chunk de maior score
- Quando nenhum chunk é encontrado, `answer` informa que não há informação disponível e `confidence` é `"not_found"` — nunca alucina
- Falhas transientes retentadas com mesma política de TASK-002

**Dependências:** TASK-001, TASK-003, TASK-004

**Estimativa:** M

---

## TASK-006 — Testes unitários: validator e prompt-builder (P)

**Descrição:** Cobrir com testes unitários (Vitest, sem chamadas externas) os dois módulos com lógica determinística: validação de input e montagem do prompt.

**Arquivos:**
- `tests/unit/validator.test.ts`
- `tests/unit/prompt-builder.test.ts`

**Critérios de aceite:**
- `validator.test.ts`: testa campo `question` ausente (espera 400), string vazia (espera 400), string válida (espera schema ok), campo extra desconhecido (espera strip ou erro)
- `prompt-builder.test.ts`: testa descarte de chunks quando budget excedido, priorização por `vigencia` quando há contradição entre versões, limite de 3 turnos no histórico
- Todos os testes passam com `vitest run` sem variáveis de ambiente Azure
- Cobertura de branches: 100% nas funções testadas

**Dependências:** TASK-001, TASK-004

**Estimativa:** P

---

## TASK-007 — Testes de integração: fluxo completo do query endpoint (M)

**Descrição:** Testar o fluxo completo do endpoint com mocks das APIs Azure (msw), verificando que todos os módulos se integram corretamente.

**Arquivos:**
- `tests/integration/query.test.ts`
- `tests/fixtures/chunks.ts` (chunks simulados do Anexo B do cenário 1)

**Critérios de aceite:**
- Testa fluxo happy path: pergunta válida → embedding → chunks → prompt → completion → resposta com `source_document`
- Testa retry: Azure AI Search retorna 503 na primeira chamada, sucesso na segunda — endpoint retorna 200
- Testa ausência de chunks: Azure AI Search retorna array vazio — endpoint retorna 200 com `confidence: "not_found"`
- Testa documentos contraditórios: fixture retorna chunks PROC-042-v1 e PROC-042-v2 — resposta usa metadados da versão mais recente
- Nenhum teste faz chamada real ao Azure

**Dependências:** TASK-001 a TASK-005, TASK-006

**Estimativa:** M

---

## Ordem de implementação recomendada

```
TASK-001 → TASK-002 → TASK-003 → TASK-004 → TASK-005 → TASK-006 → TASK-007
```

Cada task pode ser implementada e testada isoladamente antes de avançar para a próxima.
