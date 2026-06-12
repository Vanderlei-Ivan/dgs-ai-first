import { app, HttpRequest, HttpResponseInit, InvocationContext } from "@azure/functions";
import pino from "pino";
import { randomUUID } from "node:crypto";
import {
  QueryErrorResponse,
  QuerySuccessResponse,
  validateQueryRequest,
} from "./validator";

const logger = pino({
  level: process.env.LOG_LEVEL ?? "info",
  base: undefined,
  messageKey: "message",
});

function getCorrelationId(request: HttpRequest): string {
  const headerCorrelationId = request.headers.get("x-correlation-id");
  return headerCorrelationId && headerCorrelationId.length > 0 ? headerCorrelationId : randomUUID();
}

function buildJsonResponse(status: number, body: QueryErrorResponse | QuerySuccessResponse): HttpResponseInit {
  return {
    status,
    jsonBody: body,
    headers: {
      "content-type": "application/json",
    },
  };
}

function buildBadRequest(details: string[]): QueryErrorResponse {
  return {
    error: {
      code: "INVALID_REQUEST",
      message: "Invalid request body",
      details,
    },
  };
}

async function queryHandler(request: HttpRequest, context: InvocationContext): Promise<HttpResponseInit> {
  const correlationId = getCorrelationId(request);
  const requestLogger = logger.child({
    correlation_id: correlationId,
    operation: "query_http_trigger",
    invocation_id: context.invocationId,
  });

  requestLogger.info({ method: request.method, url: request.url }, "request_received");

  let payload: unknown;

  try {
    payload = await request.json();
  } catch {
    requestLogger.warn("invalid_json_body");
    return buildJsonResponse(400, buildBadRequest(["body: invalid JSON"]));
  }

  const validationResult = validateQueryRequest(payload);

  if (!validationResult.success) {
    requestLogger.warn({ errors: validationResult.errors }, "request_validation_failed");
    return buildJsonResponse(400, buildBadRequest(validationResult.errors));
  }

  requestLogger.info("request_validation_succeeded");

  return buildJsonResponse(200, {
    answer: `Query accepted: ${validationResult.data.question}`,
  });
}

app.http("query", {
  methods: ["POST"],
  authLevel: "function",
  route: "query",
  handler: queryHandler,
});
