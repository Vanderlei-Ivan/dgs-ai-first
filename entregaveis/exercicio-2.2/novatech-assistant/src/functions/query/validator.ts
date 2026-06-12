import { z } from "zod";

export const queryRequestSchema = z.object({
  question: z.string().min(1, "'question' must contain at least 1 character"),
});

export type QueryRequest = z.infer<typeof queryRequestSchema>;

export const querySuccessResponseSchema = z.object({
  answer: z.string(),
});

export type QuerySuccessResponse = z.infer<typeof querySuccessResponseSchema>;

export const queryErrorResponseSchema = z.object({
  error: z.object({
    code: z.literal("INVALID_REQUEST"),
    message: z.string(),
    details: z.array(z.string()).optional(),
  }),
});

export type QueryErrorResponse = z.infer<typeof queryErrorResponseSchema>;

export type QueryValidationResult =
  | { success: true; data: QueryRequest }
  | { success: false; errors: string[] };

export function validateQueryRequest(payload: unknown): QueryValidationResult {
  const parsed = queryRequestSchema.safeParse(payload);

  if (!parsed.success) {
    return {
      success: false,
      errors: parsed.error.issues.map((issue) => {
        const fieldPath = issue.path.join(".");
        return fieldPath.length > 0 ? `${fieldPath}: ${issue.message}` : issue.message;
      }),
    };
  }

  return {
    success: true,
    data: parsed.data,
  };
}
