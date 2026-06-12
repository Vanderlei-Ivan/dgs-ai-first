# Exercício 2.3 — Árvore de Skills: NovaTech Assistant

> Hierarquia: Foundation (convenções globais) → Domain (padrões por camada) → Artifact (receitas de geração).
> Estrutura de pastas conforme Anexo C: `/skills/foundation/`, `/skills/domain/`, `/skills/artifact/`.

---

## Foundation — Convenções globais

Skills base consumidas por todas as outras. Qualquer código gerado no projeto pressupõe estas regras.

| Skill | Arquivo | Frase-ativação (agente reconhece) | Cria | Consome | Agentes | Frequência |
|-------|---------|-----------------------------------|------|---------|---------|------------|
| TypeScript Conventions | `foundation/typescript-conventions.md` | "siga as convenções TypeScript do projeto" / "crie com padrões NovaTech" | Tech Lead | Dev Pleno, Dev Sênior, QA | Copilot, Claude Code | **Toda** geração de código — base de tudo |
| Error Handling | `foundation/error-handling.md` | "trate erros conforme o padrão" / "adicione error handling" | Tech Lead | Dev Pleno, Dev Sênior | Copilot, Claude Code | Toda geração com chamadas externas |
| Project Structure | `foundation/project-structure.md` | "organize conforme a estrutura do projeto" / "qual o path correto para X" | Tech Lead | Dev Pleno, Dev Sênior, Product Specialist | Copilot, Claude Code | Criação de novos arquivos ou módulos |

---

## Domain — Padrões por camada

Skills que definem como cada camada do sistema é estruturada. Referenciam as Foundation skills como base.

| Skill | Arquivo | Frase-ativação (agente reconhece) | Cria | Consome | Agentes | Frequência |
|-------|---------|-----------------------------------|------|---------|---------|------------|
| Azure Functions Endpoint | `domain/azure-functions-endpoint.md` | "crie um endpoint Azure Functions" / "adicione um novo endpoint" | Dev Sênior | Dev Pleno | Copilot | Alta — múltiplos endpoints ao longo do projeto |
| Azure AI Search Integration | `domain/azure-ai-search-integration.md` | "integre com o Azure AI Search" / "faça uma busca semântica" | Dev Sênior | Dev Pleno | Copilot | Média — usada nos endpoints RAG |
| Testing Patterns | `domain/testing-patterns.md` | "crie testes para X" / "adicione cobertura de testes" / "escreva os testes de integração" | QA | Dev Pleno, Dev Sênior | Copilot, Claude Code | Alta — todo endpoint tem testes associados |
| React Components | `domain/react-components.md` | "crie um componente React" / "adicione um card de resposta" / "crie o formulário de feedback" | Dev Sênior | Dev Pleno | Copilot | Média — painel web |
| SDD Spec Template | `domain/sdd-spec-template.md` | "escreva o requirements.md para X" / "crie a spec de produto do módulo Y" | Product Specialist | Product Specialist, Delivery Manager | Claude Cowork | Alta — uma spec por módulo do projeto |

---

## Artifact — Receitas de geração

Skills que encapsulam o passo a passo completo para gerar um artefato específico. Referenciam Foundation + Domain como pré-requisitos.

| Skill | Arquivo | Frase-ativação (agente reconhece) | Cria | Consome | Agentes | Frequência |
|-------|---------|-----------------------------------|------|---------|---------|------------|
| Create RAG Endpoint | `artifact/create-rag-endpoint.md` | "crie um endpoint RAG completo para X" / "implemente o endpoint de Y seguindo o padrão RAG" | Dev Sênior | Dev Pleno | Copilot | Alta — padrão recorrente em todos os módulos |
| Create Integration Test | `artifact/create-integration-test.md` | "crie os testes de integração para o endpoint X" / "adicione coverage de integração" | QA | Dev Pleno, Dev Sênior | Copilot | Alta — um conjunto de testes por endpoint |
| Create React Card | `artifact/create-react-card.md` | "crie um card React para exibir X" / "adicione o card de resposta do assistente" | Dev Sênior | Dev Pleno | Copilot | Média — painel web |
| Create ADR | `artifact/create-adr.md` | "registre a decisão de X em um ADR" / "documente a decisão arquitetural sobre Y" | Tech Lead | Tech Lead, Dev Sênior | Claude Code | Baixa — decisões arquiteturais pontuais |
| Create SDD Tasks | `artifact/create-sdd-tasks.md` | "quebre o plan.md em tasks atômicas" / "gere o tasks.md para o módulo X" | Dev Sênior | Dev Pleno | Claude, Copilot | Alta — uma por módulo do projeto |

---

## Mapa de responsabilidade por papel

| Papel | Cria | Consome |
|-------|------|---------|
| **Tech Lead** | typescript-conventions, error-handling, project-structure, create-adr | Todas as skills |
| **Dev Sênior** | azure-functions-endpoint, azure-ai-search-integration, react-components, create-rag-endpoint, create-react-card, create-sdd-tasks | Todas as skills |
| **Dev Pleno** | — | typescript-conventions, error-handling, project-structure, azure-functions-endpoint, azure-ai-search-integration, testing-patterns, react-components, create-rag-endpoint, create-integration-test, create-react-card, create-sdd-tasks |
| **QA** | testing-patterns, create-integration-test | typescript-conventions, testing-patterns, create-integration-test |
| **Product Specialist** | sdd-spec-template | project-structure, sdd-spec-template |
| **Delivery Manager** | — | sdd-spec-template |

---

## Hierarquia de dependências

```
Foundation
├── typescript-conventions   ← base de tudo, referenciada por todas as outras
├── error-handling           ← referencia typescript-conventions
└── project-structure        ← referencia typescript-conventions

Domain
├── azure-functions-endpoint ← referencia typescript-conventions + error-handling
├── azure-ai-search-integration ← referencia typescript-conventions + error-handling
├── testing-patterns         ← referencia typescript-conventions + project-structure
├── react-components         ← referencia typescript-conventions
└── sdd-spec-template        ← independente (domínio de produto, não de código)

Artifact
├── create-rag-endpoint      ← referencia azure-functions-endpoint + azure-ai-search-integration
├── create-integration-test  ← referencia testing-patterns + azure-functions-endpoint
├── create-react-card        ← referencia react-components
├── create-adr               ← independente (documentação)
└── create-sdd-tasks         ← referencia sdd-spec-template
```

> **Skill mais importante:** `foundation/typescript-conventions.md` — é o único pré-requisito transitivo de todas as outras skills de código. Sem ela, qualquer geração de código pode introduzir `any`, `console.log`, ou erros de tipagem que o Copilot produz por padrão.
