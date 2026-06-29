# Exercício 3.2 — Revisão Crítica do Código Gerado pelo Copilot

> **Código original (Copilot):** fornecido no enunciado — `feedback-handler.ts`
> **Código reescrito:** [`feedback-handler-reescrito.ts`](feedback-handler-reescrito.ts)
> **Path no projeto:** `src/functions/feedback/handler.ts` (conforme Anexo C)

---

## 1. Minha Revisão (antes do Claude)

### Código analisado

```typescript
// feedback-handler.ts — gerado pelo Copilot
import { app, HttpRequest, HttpResponseInit } from '@azure/functions';

export async function feedbackHandler(
  request: HttpRequest
): Promise<HttpResponseInit> {
  const body = await request.json() as any;

  const feedback = {
    queryId: body.queryId,
    rating: body.rating,
    comment: body.comment,
    attendantEmail: body.attendantEmail,
    timestamp: new Date().toISOString()
  };

  console.log('Feedback recebido:', JSON.stringify(feedback));

  const { CosmosClient } = require('@azure/cosmos');
  const client = new CosmosClient(process.env.COSMOS_CONNECTION_STRING);
  const database = client.database('novatech');
  const container = database.container('feedbacks');

  await container.items.create(feedback);

  return { status: 200, body: 'OK' };
}

app.http('feedback', {
  methods: ['POST'],
  handler: feedbackHandler
});
```

### Problemas identificados

| # | Problema | Tipo | Criticidade |
|---|----------|------|-------------|
| 1 | `await request.json() as any` — cast sem validação Zod | Violação AGENTS.md | Alta |
| 2 | `console.log(...)` em vez de pino | Violação AGENTS.md | Alta |
| 3 | `require('@azure/cosmos')` dentro da função — import dinâmico | Violação AGENTS.md | Alta |
| 4 | `attendantEmail` incluído no log via `JSON.stringify(feedback)` | Segurança / LGPD | Crítica |
| 5 | `new CosmosClient(process.env.COSMOS_CONNECTION_STRING)` sem checar se a env var existe | Bug potencial | Alta |
| 6 | `await container.items.create(feedback)` sem try/catch — erro do Cosmos derruba o handler | Bug potencial | Alta |
| 7 | `return { status: 200, body: 'OK' }` — body é string, não JSON | Inconsistência de contrato | Média |
| 8 | `rating` aceita qualquer valor — sem validação de range (1-5) | Bug potencial | Média |
| 9 | `authLevel` ausente no `app.http` — endpoint fica sem autenticação | Segurança | Alta |
| 10 | `InvocationContext` não recebido como parâmetro — sem `invocation_id` nos logs | Observabilidade | Baixa |

**Problema mais crítico: #4** — O `JSON.stringify(feedback)` serializa o objeto inteiro, incluindo `attendantEmail`. Mesmo que a intenção seja apenas logar para debug, um e-mail corporativo num log de produção (Azure Application Insights) é dado pessoal processado fora do controle do titular. Viola o AGENTS.md e potencialmente a LGPD.

---

## 2. Revisão do Claude (segundo avaliador)

**Prompt enviado:**

> Revise este feedback-handler.ts gerado pelo Copilot. O AGENTS.md do projeto define: TypeScript strict mode, Zod para validação, pino para logging (nunca console.log), nunca logar dados pessoais (e-mail, nome), imports estáticos no topo. Identifique todos os problemas classificando como: violação do AGENTS.md, problema de segurança, ou bug potencial.

**Resposta do Claude:**

O Claude identificou os seguintes problemas:

**Violações do AGENTS.md:**
1. `as any` no cast do body — sem validação de schema, qualquer input malformado entra na função sem rejeição
2. `console.log` — viola a regra de logging estruturado com pino
3. `require()` dinâmico dentro da função — viola a regra de imports estáticos; além do problema de convenção, recria o cliente Cosmos a cada request (sem singleton), o que é ineficiente

**Problemas de segurança:**
4. `attendantEmail` logado — dado pessoal em log estruturado. O Claude destacou que mesmo sem intenção maliciosa, o Application Insights retém logs por 30-90 dias e pode ser acessado por pessoas sem necessidade de ver dados de atendentes
5. Variável de ambiente sem verificação — `process.env.COSMOS_CONNECTION_STRING` pode ser `undefined` em tempo de execução, o que levaria a uma exceção não tratada na construção do cliente

**Bugs potenciais:**
6. Sem `try/catch` no `container.items.create` — falhas transientes do Cosmos (429, 503) derrubariam o handler com 500 não informativo
7. `body: 'OK'` string — clientes que esperam JSON receberiam uma string, não um objeto; inconsistência com o contrato do endpoint

---

## 3. Comparação: minha revisão vs Claude

| Problema | Eu identifiquei | Claude identificou | Observação |
|----------|:--------------:|:-----------------:|------------|
| `as any` sem Zod | ✅ | ✅ | Concordância total |
| `console.log` | ✅ | ✅ | Concordância total |
| `require` dinâmico | ✅ | ✅ | Claude adicionou o impacto de performance (novo cliente por request) |
| `attendantEmail` logado | ✅ | ✅ | Claude trouxe contexto de retenção de logs (30-90 dias) |
| Env var sem verificação | ✅ | ✅ | Concordância total |
| Sem try/catch no Cosmos | ✅ | ✅ | Concordância total |
| `body: 'OK'` string | ✅ | ✅ | Concordância total |
| `rating` sem validação de range | ✅ | ❌ | Não identificado pelo Claude — lembrete de que o segundo avaliador não substitui o primeiro |
| `authLevel` ausente | ✅ | ❌ | Não identificado pelo Claude — endpoint ficaria sem autenticação |
| `InvocationContext` ausente | ✅ | ❌ | Claude não mencionou |

**Balanço:** concordamos nos 7 problemas mais graves. Eu identifiquei 3 adicionais que o Claude não mencionou (rating sem range, authLevel, InvocationContext). A análise dupla foi útil: o Claude trouxe contexto de negócio (retenção de logs, impacto de performance do Cosmos), eu trouxe cobertura mais ampla dos critérios do AGENTS.md.

A comparação não foi "concordamos em tudo" — houve diferenças reais.

---

## 4. Código reescrito

O código reescrito está em [`feedback-handler-reescrito.ts`](feedback-handler-reescrito.ts).

### Resumo das correções aplicadas

| Problema | Correção |
|----------|----------|
| `as any` | Schema Zod com `feedbackRequestSchema` — `rating` validado como `z.number().int().min(1).max(5)` |
| `console.log` | Substituído por `pino` com child logger por request (`correlation_id`, `operation`, `invocation_id`) |
| `require` dinâmico | `import { CosmosClient } from "@azure/cosmos"` estático no topo; cliente como singleton fora da função |
| `attendantEmail` logado | Campo removido do schema e do log — apenas `feedback_id`, `query_id` e `rating` são logados |
| Env var sem verificação | IIFE que lança `ConfigurationError` se `COSMOS_CONNECTION_STRING` estiver ausente |
| Sem try/catch | `try/catch` com `error: unknown` e log estruturado — retorna 500 com mensagem segura |
| `body: 'OK'` string | `jsonBody: { id: feedback.id }` — JSON com o ID gerado, status 201 |
| `rating` sem range | `z.number().int().min(1).max(5)` — validação de domínio no schema |
| `authLevel` ausente | `authLevel: "function"` explícito no `app.http` |
| `InvocationContext` ausente | Segundo parâmetro `context: InvocationContext` adicionado; `invocation_id` propagado no log |
