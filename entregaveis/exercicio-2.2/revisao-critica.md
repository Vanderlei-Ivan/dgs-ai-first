# Revisão Crítica — Código Gerado pelo Copilot (TASK-001)

> **Exercício 2.2 — Spec Driven Development**
> Código avaliado: `src/functions/query/handler.ts` e `src/functions/query/validator.ts`
> Gerado via GitHub Copilot inline chat a partir da TASK-001 de `specs/query-endpoint/tasks.md`

---

## O que o Copilot acertou

- Azure Functions v4 correto (`app.http` com `methods`, `route`, `handler`)
- Pino configurado como `child logger` por request — correlation_id propagado em todos os logs da cadeia
- `correlation_id` lido do header `x-correlation-id` quando presente, gerado via `randomUUID` quando ausente
- `payload` tipado como `unknown` antes da validação — sem `any`
- Tratamento separado de JSON inválido (try/catch no `request.json()`) vs. falha de schema Zod
- `validator.ts`: discriminated union `QueryValidationResult` com tipos explícitos; mensagens de erro incluem path do campo (`question: must contain at least 1 character`)
- Nenhum `console.log` no código

---

## Problemas reais que precisariam de ajuste antes de code review

### Problema 1 — `querySuccessResponseSchema` incompleto quebra o contrato futuro

O schema de sucesso gerado pelo Copilot foi:

```typescript
// validator.ts:9-13
export const querySuccessResponseSchema = z.object({
  answer: z.string(),
});
```

O `plan.md` define que a resposta do endpoint **deve** incluir `source_document` (o documento-fonte usado na geração). A TASK-005 vai implementar esse campo, mas vai encontrar o schema já estabelecido com contrato incompleto — forçando uma reescrita que poderia quebrar consumidores da API.

O correto é estabelecer o contrato completo já na TASK-001:

```typescript
export const querySuccessResponseSchema = z.object({
  answer: z.string(),
  source_document: z.string(),
  confidence: z.enum(["high", "low", "not_found"]),
});
```

**Por que é um problema real:** O Copilot leu apenas o escopo da TASK-001 e não considerou o contrato final definido no `plan.md`. Em SDD, o schema de output é um contrato — definir errado desde o início custa caro quando outros sistemas já consumiram o endpoint.

---

### Problema 2 — `correlation_id` gerado mas não devolvido no response header

O `correlation_id` é gerado (ou lido do request), propagado nos logs internos — mas nunca retorna no header da resposta HTTP:

```typescript
// handler.ts:21-29 — gerado pelo Copilot
function buildJsonResponse(status: number, body: ...): HttpResponseInit {
  return {
    status,
    jsonBody: body,
    headers: {
      "content-type": "application/json",
      // x-correlation-id ausente
    },
  };
}
```

Em sistemas distribuídos, o cliente (bot do Teams, painel web) precisa receber de volta o `correlation_id` para rastrear a cadeia de chamadas ponta a ponta. Sem ele, um erro reportado pelo cliente não pode ser correlacionado com os logs do Azure Functions.

Correção:

```typescript
function buildJsonResponse(
  status: number,
  body: QueryErrorResponse | QuerySuccessResponse,
  correlationId: string,
): HttpResponseInit {
  return {
    status,
    jsonBody: body,
    headers: {
      "content-type": "application/json",
      "x-correlation-id": correlationId,
    },
  };
}
```

**Por que é um problema real:** Sem o header na resposta, o rastreamento distribuído (Azure Application Insights + Teams bot) fica incompleto. É um requisito explícito da constitution (Princípio III — Observabilidade e Correlação).

---

### Problema 3 — `authLevel: "function"` hardcoded

```typescript
// handler.ts:74-79
app.http("query", {
  methods: ["POST"],
  authLevel: "function",  // exige function key em todas as chamadas
  route: "query",
  handler: queryHandler,
});
```

Em desenvolvimento local, `authLevel: "function"` exige configurar uma function key no `local.settings.json` para cada request — dificultando testes manuais e de integração. Em produção, o nível pode ser diferente dependendo do ambiente (anonymous com API Gateway na frente, ou function com key direta).

Deveria vir de configuração:

```typescript
// src/shared/config.ts
export const config = {
  authLevel: (process.env.FUNCTIONS_AUTH_LEVEL ?? "function") as "anonymous" | "function" | "admin",
};

// handler.ts
app.http("query", {
  authLevel: config.authLevel,
  ...
});
```

**Por que é um problema real:** Hardcoded significa que mudar o auth level para qualquer ambiente exige alterar o código — violando o princípio de configuração por ambiente.

---

## Resumo

| # | Problema | Impacto | Onde |
|---|----------|---------|------|
| 1 | Schema de sucesso incompleto (falta `source_document`, `confidence`) | Quebra de contrato na TASK-005 | `validator.ts:9` |
| 2 | `correlation_id` não retorna no response header | Rastreamento distribuído incompleto | `handler.ts:21` |
| 3 | `authLevel` hardcoded | Inflexibilidade por ambiente | `handler.ts:75` |

Nenhum dos três problemas é cosmético — todos têm impacto funcional real em produção ou no processo de desenvolvimento.
