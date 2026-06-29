/**
 * response-validator.ts — Harness de validação determinístico
 *
 * Responsabilidades:
 * 1. Validar o structured output do LLM contra schema Zod estrito
 * 2. Aplicar guardrails determinísticos que complementam o system prompt (probabilístico)
 *
 * Determinístico: dado o mesmo input, o resultado é sempre o mesmo.
 * O system prompt pode "esquecer" uma regra em contextos ambíguos —
 * este módulo nunca esquece.
 *
 * Path: src/services/response-validator.ts (conforme Anexo C)
 */

import { z } from "zod";
import pino from "pino";

const logger = pino({
  level: process.env.LOG_LEVEL ?? "info",
  base: undefined,
  messageKey: "message",
});

// ---------------------------------------------------------------------------
// Schema do structured output
// .strict() rejeita campos extras — evita que campos injetados por prompt
// injection (ex: system_override) passem silenciosamente na validação.
// ---------------------------------------------------------------------------
export const assistantResponseSchema = z
  .object({
    answer: z.string().min(1, "answer must not be empty"),
    source_document: z.string(),
    confidence_score: z.number().min(0).max(1),
  })
  .strict();

export type AssistantResponse = z.infer<typeof assistantResponseSchema>;

// Resposta segura retornada quando qualquer guardrail bloqueia.
// source_document = "BLOCKED" (não vazio) para não re-disparar o Guardrail 1
// se a resposta for inspecionada downstream.
const SAFE_FALLBACK: AssistantResponse = {
  answer:
    "Não foi possível processar esta resposta com segurança. " +
    "Por favor, reformule a pergunta ou contate o supervisor.",
  source_document: "BLOCKED",
  confidence_score: 0,
};

export type ValidationResult =
  | { valid: true; response: AssistantResponse }
  | { valid: false; reason: string; response: AssistantResponse };

/**
 * Valida a resposta bruta do LLM.
 *
 * Camadas de verificação (em ordem):
 *   1. Schema Zod strict — formato, tipos, campos extras
 *   2. Guardrail 1 — source_document não pode estar ausente ou vazio
 *   3. Guardrail 2 — "carga perigosa" + "devolu*" exige negativa explícita
 *
 * Em qualquer falha: loga o motivo com correlation_id e retorna SAFE_FALLBACK.
 * Nunca lança exceção — o caller sempre recebe um ValidationResult.
 */
export function validateAssistantResponse(
  raw: unknown,
  correlationId: string,
): ValidationResult {
  const log = logger.child({
    correlation_id: correlationId,
    operation: "validate_assistant_response",
  });

  // --- Camada 1: schema Zod ---
  const parsed = assistantResponseSchema.safeParse(raw);
  if (!parsed.success) {
    log.warn({ issues: parsed.error.issues }, "response_schema_invalid");
    return {
      valid: false,
      reason: `schema_invalid: ${JSON.stringify(parsed.error.issues)}`,
      response: SAFE_FALLBACK,
    };
  }

  const response = parsed.data;

  // --- Camada 2: Guardrail 1 — source_document obrigatório ---
  if (response.source_document.trim().length === 0) {
    log.warn({ reason: "source_document_empty" }, "response_blocked");
    return {
      valid: false,
      reason: "guardrail_1: source_document ausente ou vazio",
      response: SAFE_FALLBACK,
    };
  }

  // --- Camada 3: Guardrail 2 — carga perigosa + devolução ---
  // Regex cobre flexões: devolução, devoluções, devolver, devolvida,
  // devolvido, devolva, devolvam — raiz "devolu" + formas do imperativo.
  const mentionsDangerous = /carga\s+perigosa/i.test(response.answer);
  const mentionsReturn =
    /devolu[çc][aã]o|devolver|devolvid[ao]|devolva[m]?/i.test(response.answer);

  if (mentionsDangerous && mentionsReturn) {
    // Negativas aceitas: explícitas e compostas comuns em PT-BR
    const hasNegation =
      /\b(não|nao|nenhuma|impossível|impossivel|vedado|proibido|não\s+é\s+possível|não\s+pode|não\s+é\s+elegível)\b/i.test(
        response.answer,
      );

    if (!hasNegation) {
      log.warn(
        {
          reason: "dangerous_goods_return_without_negation",
          answer_preview: response.answer.slice(0, 120),
        },
        "response_blocked",
      );
      return {
        valid: false,
        reason:
          "guardrail_2: resposta afirma possibilidade de devolução de carga perigosa sem negativa explícita",
        response: SAFE_FALLBACK,
      };
    }
  }

  log.info(
    {
      source_document: response.source_document,
      confidence_score: response.confidence_score,
    },
    "response_valid",
  );
  return { valid: true, response };
}
