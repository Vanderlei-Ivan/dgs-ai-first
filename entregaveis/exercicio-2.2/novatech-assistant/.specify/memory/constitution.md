<!--
Sync Impact Report
- Version change: N/A -> 1.0.0
- Modified principles:
	- Principle 1 -> I. Stack e Fronteiras Arquiteturais
	- Principle 2 -> II. Contratos e Validacao Estrita com Zod
	- Principle 3 -> III. Observabilidade e Correlacao de Requisicoes
	- Principle 4 -> IV. Resiliencia Azure com Retry Exponencial
	- Principle 5 -> V. Qualidade, Tipagem e Testes
- Added sections:
	- Restricoes Tecnicas e Estruturais
	- Workflow, Quality Gates e Definicao de Pronto
- Removed sections:
	- Nenhuma
- Templates requiring updates:
	- ✅ .specify/templates/plan-template.md
	- ✅ .specify/templates/spec-template.md
	- ✅ .specify/templates/tasks-template.md
- Follow-up TODOs:
	- TODO(BOOTSTRAP_STRUCTURE): Criar e versionar as pastas obrigatorias src/functions/, src/services/, src/shared/, specs/, skills/.
	- TODO(SYSTEM_PROMPT_FILE): Criar e versionar prompts/system-prompt.md.
-->

# NovaTech Assistant Constitution

## Core Principles

### I. Stack e Fronteiras Arquiteturais
O backend MUST ser implementado em TypeScript usando Azure Functions v4. Integracoes de busca semantica MUST usar Azure AI Search e geracao/resposta MUST usar Azure OpenAI GPT-4o. Mudancas arquiteturais que removam ou substituam esta stack exigem emenda formal da constituicao.

### II. Contratos e Validacao Estrita com Zod
Todo input e output de funcoes, servicos e endpoints MUST ter schema Zod explicito. Dados externos (HTTP, filas, Azure SDK, variaveis de ambiente) MUST ser validados antes de uso. Contratos quebrados MUST falhar de forma controlada com erro tipado e log estruturado.

### III. Observabilidade e Correlacao de Requisicoes
Logging em producao MUST usar pino; uso de console.log e similares e proibido. Logs MUST ser estruturados (JSON) e incluir correlation ID em toda cadeia de chamada (entrada HTTP, servicos internos e chamadas Azure). Qualquer erro MUST registrar contexto minimo de operacao sem vazar segredo.

### IV. Resiliencia Azure com Retry Exponencial
Chamadas a servicos Azure (AI Search, OpenAI, storage e correlatos) MUST implementar retry com exponential backoff para falhas transientes, com limite de tentativas, jitter e timeout. Operacoes nao idempotentes MUST ter salvaguardas explicitas para evitar duplicidade.

### V. Qualidade, Tipagem e Testes
Codigo MUST ser TypeScript estrito, sem uso de any e sem imports dinamicos sem tipagem. Testes MUST usar Vitest para validar fluxos principais, validacao de contratos e cenarios de erro/retry. Toda entrega MUST manter build, lint e testes verdes.

## Restricoes Tecnicas e Estruturais

- Estrutura de pastas do projeto MUST conter e preservar: src/functions/, src/services/, src/shared/, specs/, skills/.
- O system prompt MUST ser versionado em prompts/system-prompt.md e alteracoes MUST registrar impacto funcional na especificacao/tarefas da feature.
- Bibliotecas ou padroes que violem tipagem estrita, observabilidade estruturada ou validacao por schema nao podem ser introduzidos.
- **Context budget (ADR-0002)**: O prompt enviado ao GPT-4o MUST respeitar o limite de ~4K tokens para o system prompt, ~8K tokens para chunks RAG (maximo 5 chunks de ~1.500 tokens cada), pergunta do usuario e historico limitado a 3 turnos. Implementacoes que ignorarem este budget violam decisao arquitetural ratificada.
- **Documentos contraditorios (ADR-0003)**: Quando o pipeline de RAG retornar chunks de versoes diferentes do mesmo documento, o assistente MUST priorizar a versao com metadado de vigencia mais recente. Documentos obsoletos MUST ser marcados com metadado, nao excluidos do indice. O system prompt MUST conter instrucao explicita sobre este comportamento.

## Workflow, Quality Gates e Definicao de Pronto

- Todo plano de implementacao MUST declarar como atende cada principio desta constituicao.
- Toda task list MUST incluir tarefas explicitas para: schemas Zod, logging pino com correlation ID, estrategia de retry exponencial e testes Vitest.
- Todo PR MUST incluir checklist de conformidade constitucional e evidencias (trechos de codigo, testes e logs de validacao).
- Mudancas que introduzam risco de quebra de contrato MUST incluir estrategia de migracao e plano de rollback.

## Governance

Esta constituicao prevalece sobre praticas informais do repositorio. Emendas MUST ser propostas em PR dedicado com justificativa, impacto em templates e plano de adocao. Politica de versao: MAJOR para mudancas incompativeis de principio/governanca; MINOR para novo principio ou expansao material de obrigacoes; PATCH para clarificacoes sem alteracao normativa. Toda revisao tecnica MUST verificar conformidade com esta constituicao antes de aprovar merge.

**Version**: 1.0.0 | **Ratified**: 2026-06-12 | **Last Amended**: 2026-06-12
