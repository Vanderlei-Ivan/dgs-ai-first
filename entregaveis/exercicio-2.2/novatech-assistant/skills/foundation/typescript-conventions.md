# Foundation Skill: TypeScript Conventions

**Versão:** 1.0 | **Criado por:** Tech Lead | **Camada:** Foundation

## Contexto

Esta skill define as convenções TypeScript obrigatórias para **todo código gerado no projeto NovaTech Assistant**. É a base de todas as outras skills — nenhum código deve ser produzido sem seguir estas regras.

Stack: TypeScript 5.x com `strict: true` no `tsconfig.json`, Azure Functions v4, Node.js 20.x.

Esta skill é ativada sempre que um agente (Copilot, Claude Code) recebe instruções como:
- "siga as convenções TypeScript do projeto"
- "crie com padrões NovaTech"
- "gere código TypeScript para este projeto"

---

## Regras prescritivas

1. **Sem `any`** — nunca use `any`. Use `unknown` quando o tipo é incerto e faça type guard explícito.
2. **Tipos de retorno explícitos** — toda função deve declarar o tipo de retorno, incluindo funções `async`.
3. **Sem `!` (non-null assertion)** — faça type guard ou trate `undefined`/`null` explicitamente com `if` ou `throw`.
4. **Sem `console.log`** — use o logger pino de `src/shared/logger.ts`. Proibido em qualquer arquivo do projeto.
5. **Sem `require()` dinâmico** — use `import` estático com tipagem explícita.
6. **Sem `catch (e: any)`** — capture erros como `unknown` e faça type check com `instanceof`.
7. **Sem `throw "string"`** — sempre lance instâncias de `Error` ou classes de `src/shared/errors.ts`.
8. **Contratos com Zod** — use Zod para validar dados externos (HTTP, Azure SDK, env vars) e derive tipos com `z.infer<>`.
9. **Nomes descritivos** — sem abreviações obscuras, sem `data`, `info`, `result` como único nome de variável.
10. **Igualdade estrita** — sempre `===`, nunca `==`.

---

## Exemplos DO/DON'T

### Tipagem: sem `any`

```typescript
// ✅ DO — tipo unknown com parse Zod
async function queryHandler(request: HttpRequest): Promise<HttpResponseInit> {
  const payload: unknown = await request.json();
  const validated = queryRequestSchema.parse(payload);
  return buildResponse(200, { answer: validated.question });
}

// ❌ DON'T — Copilot gera isso por padrão sem guidance
async function queryHandler(request: any): Promise<any> {
  const payload = await request.json();
  return { status: 200, body: payload };
}
```

---

### Tipo de retorno explícito em funções async

```typescript
// ✅ DO
async function generateEmbedding(text: string): Promise<number[]> {
  const response = await openAIClient.getEmbeddings(deploymentName, [text]);
  return response.data[0].embedding;
}

// ❌ DON'T — tipo de retorno implícito `Promise<any>`
async function generateEmbedding(text: string) {
  const response = await openAIClient.getEmbeddings(deploymentName, [text]);
  return response.data[0].embedding;
}
```

---

### Error handling: sem `catch (e: any)`

```typescript
// ✅ DO
try {
  await searchClient.search(query);
} catch (error: unknown) {
  if (error instanceof RestError && error.statusCode === 429) {
    throw new AzureThrottleError("azure_ai_search", error);
  }
  throw new UnexpectedError("search_chunks", error);
}

// ❌ DON'T — Copilot frequentemente gera isso
try {
  await searchClient.search(query);
} catch (e: any) {
  console.log("Search failed:", e.message);
  throw e;
}
```

---

### Logging: apenas pino, nunca console

```typescript
// ✅ DO
import { logger } from "../../shared/logger";

const childLogger = logger.child({
  correlation_id: correlationId,
  operation: "search_chunks",
});
childLogger.info({ chunks_found: results.length }, "search_completed");

// ❌ DON'T — proibido no projeto
console.log("search completed, found", results.length, "chunks");
console.error("Error:", error);
```

---

### Non-null assertion: sempre type guard explícito

```typescript
// ✅ DO
const endpoint = process.env.AZURE_SEARCH_ENDPOINT;
if (!endpoint) {
  throw new ConfigurationError("AZURE_SEARCH_ENDPOINT is required");
}
const client = new SearchClient(endpoint, indexName, credential);

// ❌ DON'T — Copilot frequentemente usa ! para "resolver" undefined
const client = new SearchClient(
  process.env.AZURE_SEARCH_ENDPOINT!,
  indexName,
  credential,
);
```

---

### Contratos: Zod com `z.infer<>`, não interfaces manuais

```typescript
// ✅ DO — validação em runtime + tipo derivado automaticamente
import { z } from "zod";

export const chunkSchema = z.object({
  content: z.string(),
  source_document: z.string(),
  vigencia: z.string().datetime(),
  score: z.number().min(0).max(1),
});

export type Chunk = z.infer<typeof chunkSchema>;

// ❌ DON'T — interface TypeScript não valida em runtime
export interface Chunk {
  content: string;
  source_document: string;
  vigencia: string;
  score: number;
}
// dados externos nunca são confiáveis sem parse
const chunk = azureResponse as Chunk;
```

---

### Throw: sempre instâncias de Error

```typescript
// ✅ DO
import { InvalidInputError } from "../../shared/errors";

if (question.trim().length === 0) {
  throw new InvalidInputError("question must not be empty");
}

// ❌ DON'T — string não é Error, perde stack trace
if (question.trim().length === 0) {
  throw "question must not be empty";
}
```

---

## Anti-padrões que LLMs geram sem esta skill

A tabela abaixo lista o que o Copilot produz por padrão e o que deve ser gerado com esta skill ativa:

| Anti-padrão | O que Copilot gera | O que deve ser gerado |
|-------------|-------------------|----------------------|
| `as any` | `return result as any` | Type guard + retorno tipado |
| `Promise<any>` | `async function foo(): Promise<any>` | `Promise<ConcreteType>` explícito |
| `catch (e: any)` | `catch (e: any) { console.log(e) }` | `catch (error: unknown)` + `instanceof` |
| Non-null `!` | `process.env.VAR!` | Validação explícita + `throw ConfigurationError` |
| `console.log` | `console.log("debug:", val)` | `logger.debug({ val }, "event_name")` |
| `require()` dinâmico | `const mod = require(path)` | `import mod from "module"` estático |
| Throw string | `throw "invalid input"` | `throw new InvalidInputError("msg")` |
| Cast sem parse | `payload as QueryRequest` | `queryRequestSchema.parse(payload)` |
| Nome genérico | `const data = await search()` | `const searchResult = await searchChunks()` |
| Interface sem runtime | `interface Chunk { ... }` + cast | `z.object({...})` + `z.infer<>` |
| `==` em vez de `===` | `if (status == 200)` | `if (status === 200)` |
| Retorno implícito | `async function foo() { ... }` | `async function foo(): Promise<T> { ... }` |
