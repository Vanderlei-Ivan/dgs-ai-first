/**
 * feedback/handler.ts — Endpoint de feedback do atendente
 *
 * Reescrito a partir do código gerado pelo Copilot após revisão crítica.
 * Correções aplicadas: Zod, pino, import estático, sem logar dados pessoais,
 * try/catch no Cosmos, authLevel explícito, JSON response, InvocationContext.
 *
 * Path: src/functions/feedback/handler.ts (conforme Anexo C)
 */

import { app, HttpRequest, HttpResponseInit, InvocationContext } from "@azure/functions";
import { CosmosClient } from "@azure/cosmos";
import { z } from "zod";
import pino from "pino";
import { randomUUID } from "node:crypto";

const logger = pino({
  level: process.env.LOG_LEVEL ?? "info",
  base: undefined,
  messageKey: "message",
});

// Schema de validação — sem any, sem cast
// attendantEmail intencionalmente ausente: dado pessoal que não deve
// ser armazenado nem logado (AGENTS.md + LGPD)
const feedbackRequestSchema = z.object({
  queryId: z.string().min(1, "'queryId' is required"),
  rating: z
    .number()
    .int("'rating' must be an integer")
    .min(1, "'rating' must be at least 1")
    .max(5, "'rating' must be at most 5"),
  comment: z.string().max(2000, "'comment' must be at most 2000 characters").optional(),
});

type FeedbackRequest = z.infer<typeof feedbackRequestSchema>;

// Singleton: cliente Cosmos criado uma vez por cold start, não por request
const cosmosConnectionString = process.env.COSMOS_CONNECTION_STRING;
if (!cosmosConnectionString) {
  throw new Error("COSMOS_CONNECTION_STRING environment variable is required");
}
const cosmosContainer = new CosmosClient(cosmosConnectionString)
  .database("novatech")
  .container("feedbacks");

function getCorrelationId(request: HttpRequest): string {
  const header = request.headers.get("x-correlation-id");
  return header && header.length > 0 ? header : randomUUID();
}

export async function feedbackHandler(
  request: HttpRequest,
  context: InvocationContext,
): Promise<HttpResponseInit> {
  const correlationId = getCorrelationId(request);
  const log = logger.child({
    correlation_id: correlationId,
    operation: "feedback_http_trigger",
    invocation_id: context.invocationId,
  });

  log.info({ method: request.method }, "request_received");

  let payload: unknown;
  try {
    payload = await request.json();
  } catch {
    log.warn("invalid_json_body");
    return {
      status: 400,
      jsonBody: {
        error: { code: "INVALID_REQUEST", message: "Invalid JSON body" },
      },
      headers: {
        "content-type": "application/json",
        "x-correlation-id": correlationId,
      },
    };
  }

  const parsed = feedbackRequestSchema.safeParse(payload);
  if (!parsed.success) {
    log.warn({ issues: parsed.error.issues }, "request_validation_failed");
    return {
      status: 400,
      jsonBody: {
        error: {
          code: "INVALID_REQUEST",
          message: "Invalid request body",
          details: parsed.error.issues.map(
            (issue) =>
              `${issue.path.join(".") || "body"}: ${issue.message}`,
          ),
        },
      },
      headers: {
        "content-type": "application/json",
        "x-correlation-id": correlationId,
      },
    };
  }

  const feedbackData: FeedbackRequest & { id: string; timestamp: string } = {
    id: randomUUID(),
    timestamp: new Date().toISOString(),
    ...parsed.data,
  };

  try {
    await cosmosContainer.items.create(feedbackData);
  } catch (error: unknown) {
    log.error(
      { cosmos_error: error instanceof Error ? error.message : String(error) },
      "cosmos_write_failed",
    );
    return {
      status: 500,
      jsonBody: {
        error: { code: "INTERNAL_ERROR", message: "Failed to save feedback" },
      },
      headers: {
        "content-type": "application/json",
        "x-correlation-id": correlationId,
      },
    };
  }

  // Apenas campos não-pessoais no log — nunca e-mail, nome ou dados do atendente
  log.info(
    {
      feedback_id: feedbackData.id,
      query_id: feedbackData.queryId,
      rating: feedbackData.rating,
    },
    "feedback_saved",
  );

  return {
    status: 201,
    jsonBody: { id: feedbackData.id },
    headers: {
      "content-type": "application/json",
      "x-correlation-id": correlationId,
    },
  };
}

app.http("feedback", {
  methods: ["POST"],
  authLevel: "function",
  route: "feedback",
  handler: feedbackHandler,
});
