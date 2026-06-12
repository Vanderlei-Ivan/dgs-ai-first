# Plan — Query Endpoint

## Approach

Azure Function HTTP trigger que:
1. Recebe pergunta do atendente via POST /api/query
2. Converte pergunta em embedding via Azure OpenAI
3. Busca top-5 chunks no Azure AI Search
4. Monta prompt com chunks + system prompt + pergunta
   (respeitando context budget: ~4K system prompt + ~8K chunks + pergunta)
5. Envia ao GPT-4o e retorna resposta com source_document

## Technical Decisions

- TypeScript com Azure Functions v4
- Zod para validação de input/output
- Retry com exponential backoff para chamadas Azure
- Structured logging com pino

## Prior Decisions (cenário 1)

- Context budget definido na ADR-0002: ~4K system prompt + ~8K chunks (5 chunks de ~1.500 tokens)
- Documentos contraditórios tratados com metadado de vigência (ADR-0003) — priorizar versão mais recente
- System prompt versionado em /prompts/system-prompt.md
- Protótipo open-source (ChromaDB + sentence-transformers, Dev 1.3) validou a abordagem RAG — este código é a versão de produção com Azure

## File Structure (Anexo C)

```
src/functions/query/
├── handler.ts           # HTTP trigger Azure Functions v4
├── validator.ts         # Validação Zod de input/output
└── response-builder.ts  # Montagem da resposta com source_document

src/services/
├── search.ts            # Integração Azure AI Search
├── completion.ts        # Integração Azure OpenAI (embedding + chat)
└── prompt-builder.ts    # Montagem do prompt com chunks + budget

src/shared/
├── types.ts             # Tipos do domínio
├── config.ts            # Configuração de ambiente
├── logger.ts            # Logger pino
└── errors.ts            # Custom errors
```

## Dependencies

- Azure AI Search index populado (pipeline de ingestão)
- System prompt finalizado em /prompts/system-prompt.md
