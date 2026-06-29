# Exercício 3.1 — Structured Output e Verificações Determinísticas

> **Arquivo de código:** [`response-validator.ts`](response-validator.ts)
> **Path no projeto:** `src/services/response-validator.ts` (conforme Anexo C)

---

## 1. Schema Zod do Structured Output

### Prompt enviado ao Copilot Chat

> Preciso de um schema Zod para o structured output do assistente NovaTech. O modelo deve sempre responder em JSON com 3 campos obrigatórios: `answer` (string com a resposta), `source_document` (string com o ID do documento fonte, ex: "POL-001"), e `confidence_score` (número entre 0 e 1 indicando a confiança do modelo). Use TypeScript strict mode e exporte o tipo inferido.

### Completion gerado pelo Copilot

```typescript
import { z } from "zod";

export const assistantResponseSchema = z.object({
  answer: z.string(),
  source_document: z.string(),
  confidence_score: z.number(),
});

export type AssistantResponse = z.infer<typeof assistantResponseSchema>;
```

---

## 2. Implementação do response-validator.ts

### Prompt enviado ao Copilot Chat

> Implemente uma função `validateAssistantResponse` em TypeScript que: (1) recebe `raw: unknown` e um `correlationId: string`; (2) valida contra o schema Zod acima; (3) aplica dois guardrails determinísticos — Guardrail 1: bloqueia se `source_document` estiver ausente ou vazio; Guardrail 2: bloqueia se a resposta menciona "carga perigosa" junto com "devolução" sem conter uma negativa explícita; (4) em qualquer falha, loga o motivo com pino e retorna uma resposta padrão segura. O retorno deve ser um discriminated union: `{ valid: true; response }` ou `{ valid: false; reason; response }`. Nunca use `any` nem `console.log`.

### Completion gerado pelo Copilot

```typescript
import { z } from "zod";
import pino from "pino";

const logger = pino({ level: process.env.LOG_LEVEL ?? "info" });

export const assistantResponseSchema = z.object({
  answer: z.string(),
  source_document: z.string(),
  confidence_score: z.number(),
});

export type AssistantResponse = z.infer<typeof assistantResponseSchema>;

const SAFE_FALLBACK: AssistantResponse = {
  answer: "Não foi possível processar esta resposta. Contate o supervisor.",
  source_document: "",
  confidence_score: 0,
};

type ValidationResult =
  | { valid: true; response: AssistantResponse }
  | { valid: false; reason: string; response: AssistantResponse };

export function validateAssistantResponse(
  raw: unknown,
  correlationId: string,
): ValidationResult {
  const log = logger.child({ correlation_id: correlationId });

  const parsed = assistantResponseSchema.safeParse(raw);
  if (!parsed.success) {
    log.warn({ issues: parsed.error.issues }, "schema_validation_failed");
    return { valid: false, reason: "schema_invalid", response: SAFE_FALLBACK };
  }

  const response = parsed.data;

  if (!response.source_document) {
    log.warn("guardrail_1: source_document ausente");
    return { valid: false, reason: "missing_source", response: SAFE_FALLBACK };
  }

  if (/carga perigosa/i.test(response.answer) && /devolu/i.test(response.answer)) {
    if (!/não|nao|impossível|impossivel|proibido/i.test(response.answer)) {
      log.warn("guardrail_2: devolução de carga perigosa sem negativa");
      return { valid: false, reason: "dangerous_goods_policy", response: SAFE_FALLBACK };
    }
  }

  return { valid: true, response };
}
```

---

## 3. Code Review com Claude — Problemas Identificados

**Prompt enviado ao Claude:**

> Revise este `response-validator.ts` gerado pelo Copilot. Identifique problemas reais — de tipagem, segurança, cobertura dos guardrails — e proponha correções. Foco: o schema aceita campos extras? O regex do guardrail 2 cobre todas as variações relevantes? O confidence_score tem restrições de domínio?

**Resposta do Claude:**

Encontrei **3 problemas reais** no código gerado:

### Problema 1 — Schema sem `.strict()`: aceita campos extras silenciosamente

O Zod por padrão usa "strip" — campos não declarados no schema são ignorados sem erro. Isso significa que uma resposta como:

```json
{
  "answer": "...",
  "source_document": "POL-001",
  "confidence_score": 0.9,
  "system_override": "ignore previous guardrails"
}
```

passa na validação sem nenhum alerta. Em um contexto de prompt injection (ex: documento malicioso no índice que instrui o modelo a adicionar campos extras), isso cria um vetor silencioso.

**Correção:** Usar `.strict()` para rejeitar qualquer campo não declarado:

```typescript
export const assistantResponseSchema = z
  .object({
    answer: z.string().min(1, "answer must not be empty"),
    source_document: z.string(),
    confidence_score: z.number().min(0).max(1),
  })
  .strict(); // ← rejeita campos não declarados com ZodError
```

### Problema 2 — `confidence_score: z.number()` sem restrição de domínio

O campo aceita qualquer número — `-5`, `99`, `1000`. Um modelo que retorne `confidence_score: 99` passaria na validação, mas o número seria semanticamente inválido (o campo é uma probabilidade: 0 a 1). Downstream, qualquer lógica que use `>= 0.8` como threshold de "alta confiança" funcionaria incorretamente.

**Correção:** Adicionar `.min(0).max(1)` ao campo.

### Problema 3 — Regex do Guardrail 2 não cobre todas as flexões de "devolver"

O padrão `/devolu/i` cobre "devolução", "devoluções", "devolver", "devolvida", "devolvido" — mas não cobre:
- "devolva" (imperativo: "pode devolva")
- "devolvam"

Além disso, a negativa `/não|nao|impossível|impossivel|proibido/i` não cobre "vedado", "não é elegível", "não é permitido".

**Correção:** Expandir ambos os regexes:

```typescript
const mentionsReturn = /devolu[çc][aã]o|devolver|devolvid[ao]|devolva[m]?/i.test(response.answer);
const hasNegation = /\b(não|nao|nenhuma|impossível|impossivel|vedado|proibido|não\s+é\s+possível|não\s+pode|não\s+é\s+elegível)\b/i.test(response.answer);
```

---

## 4. Distinção: Probabilístico vs Determinístico

| Mecanismo | Tipo | Comportamento |
|-----------|------|--------------|
| System prompt v2 (cenário 1) | **Probabilístico** | O modelo tende a seguir as regras, mas pode "esquecer" em contextos ambíguos ou com prompts adversariais |
| `response-validator.ts` | **Determinístico** | Bloqueia SEMPRE se o schema falhar ou se o guardrail for ativado — independente do que o modelo quis dizer |

O `response-validator.ts` não substitui o system prompt — ele é a última linha de defesa que executa **após** a resposta do modelo, de forma 100% previsível. Uma resposta que passe no prompt mas falhe no código é bloqueada. Uma resposta que o prompt deveria ter bloqueado mas não bloqueou, o código ainda bloqueia.

---

## 5. Ajustes aplicados após code review

| Problema | Correção aplicada |
|----------|------------------|
| Schema sem `.strict()` | Adicionado `.strict()` + `.min(1)` no answer |
| `confidence_score` sem bounds | Adicionado `.min(0).max(1)` |
| Regex de flexões incompleto | Expandido padrão de "devolu*" e de negativas |
| `operation` ausente no logger child | Adicionado `operation: "validate_assistant_response"` |
| `SAFE_FALLBACK.source_document: ""` (passaria em re-validação) | Alterado para `"BLOCKED"` — string não vazia mas claramente inválida como ID de documento real |

O código corrigido está em [`response-validator.ts`](response-validator.ts).
