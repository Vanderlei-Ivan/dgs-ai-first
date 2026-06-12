# Exercício 2.1 — Mapeamento de MCP Servers: NovaTech Assistant

## Visão geral

O projeto `db1/novatech-assistant` consome 5 serviços externos que os agentes de IA (Claude Code, GitHub Copilot) precisam acessar. A tabela abaixo resume o mapeamento — o detalhamento por server está nas seções seguintes.

| Server | Tipo | Existe como público? | Consome |
|--------|------|----------------------|---------|
| `github` | Repositório de código | Sim — `@modelcontextprotocol/server-github` (oficial) | Dev, Tech Lead |
| `azure-ai-search` | Base vetorial de documentos | Não — custom a construir | Dev, QA |
| `azure-openai` | Modelo de geração e embeddings | Não — custom a construir | Dev, QA |
| `azure-devops` | Boards e tracking | Parcial — servidor comunitário (avaliar antes de usar) | DM, QA, Dev, PS |
| `confluence` | Documentação de negócio (NovaTech) | Parcial — servidor comunitário | Dev, PS |

> **Ponto de partida:** A configuração base do Anexo C já traz `github` e `filesystem` como exemplo mínimo. Os 4 servers restantes (AI Search, OpenAI, DevOps, Confluence) são adicionados neste exercício.

---

## Server 1: GitHub

**Package:** `@modelcontextprotocol/server-github` (servidor oficial do MCP — pronto para uso)

### O que expõe

| Tipo | Item | Descrição |
|------|------|-----------|
| **Tool** | `get_file_contents` | Ler conteúdo de arquivo do repositório |
| **Tool** | `push_files` | Commitar um ou mais arquivos |
| **Tool** | `create_pull_request` | Abrir PR com título, body e branch |
| **Tool** | `create_issue` / `update_issue` | Gerenciar issues de desenvolvimento |
| **Tool** | `search_code` | Buscar padrão de código no repositório |
| **Tool** | `create_branch` | Criar branch a partir de um ref |
| **Resource** | Conteúdo do repositório | Arquivos e histórico de `db1/novatech-assistant` |
| **Resource** | PRs e issues ativos | Estado atual do trabalho do time |

### Quem consome

- **Desenvolvedores (Claude Code / Copilot):** leitura de código ao navegar contexto, criação de PRs, busca de padrões.
- **Tech Lead (Claude Code):** revisão de PRs, consulta a histórico de decisões.

### Permissões mínimas (Least Privilege)

Usar **Fine-Grained Personal Access Token (PAT)** com escopo restrito ao repositório `db1/novatech-assistant`:

| Permissão | Nível | Justificativa |
|-----------|-------|---------------|
| `Contents` | Read & Write | Ler arquivos e abrir commits/PRs |
| `Pull Requests` | Write | Criar e comentar PRs |
| `Issues` | Write | Criar e atualizar issues de desenvolvimento |
| `Metadata` | Read | Obrigatório para qualquer fine-grained PAT |

**Não conceder:** `Administration`, `Secrets`, `Actions` (CI/CD), `Webhooks`, `Packages`, acesso a qualquer outro repositório.

---

## Server 2: Azure AI Search

**Package:** Custom — `@novatech/mcp-azure-ai-search` (a ser desenvolvido pelo time)

Não existe servidor MCP público oficial para Azure AI Search. O time precisa desenvolver um servidor custom que wrapa o SDK `@azure/search-documents` do Node.js.

### O que expõe

| Tipo | Item | Descrição |
|------|------|-----------|
| **Tool** | `search_documents` | Executar query semântica/vetorial no índice (params: `query`, `top`, `filter`) |
| **Tool** | `get_document` | Recuperar documento completo por `id` |
| **Tool** | `index_document` | Indexar documento no índice (apenas pipeline de ingestão) |
| **Tool** | `list_indexes` | Listar índices disponíveis |
| **Resource** | Schema do índice `novatech-docs` | Campos, tipos e configuração do índice |
| **Resource** | Estatísticas do índice | Contagem de documentos por categoria |
| **Prompt** | `debug_retrieval` | Template: dado uma pergunta, exibir os top-5 chunks retornados com score |

### Quem consome

- **Desenvolvedores:** testar queries de retrieval ao implementar o query endpoint; depurar resultados inesperados.
- **QA:** validar que os chunks corretos são recuperados para as perguntas do golden set.

### Permissões mínimas (Least Privilege)

| Permissão | Nível | Justificativa |
|-----------|-------|---------------|
| Índice `novatech-docs-dev` | `search:read` | Queries de retrieval durante dev/testes |
| Índice `novatech-docs-dev` | `index:write` | Necessário apenas para o pipeline de ingestão em dev |
| Índice `novatech-docs-staging` e `*-prod` | **Sem acesso** | MCP não acessa ambientes de staging/produção |

Usar **Query Key** (não Admin Key) para operações de leitura. A Admin Key só deve ser necessária para o `index_document` — usar Secret separado.

---

## Server 3: Azure OpenAI

**Package:** Custom — `@novatech/mcp-azure-openai` (a ser desenvolvido pelo time)

Não existe servidor MCP público oficial para Azure OpenAI. Alternativa: usar um servidor HTTP genérico que wrapa a REST API — porém um server custom oferece melhor controle de quais deployments são expostos.

### O que expõe

| Tipo | Item | Descrição |
|------|------|-----------|
| **Tool** | `create_completion` | Enviar prompt ao GPT-4o e receber resposta textual |
| **Tool** | `create_embedding` | Gerar vetor de embedding de um texto |
| **Tool** | `count_tokens` | Contar tokens de um texto (utilitário, não faz chamada ao Azure) |
| **Resource** | Deployments disponíveis | Lista de modelos configurados no recurso Azure OpenAI de dev |
| **Resource** | Configuração atual | Model, temperature, max_tokens, API version |
| **Prompt** | `test_rag_prompt` | Template: monta prompt com system prompt + chunks simulados + pergunta para teste manual |

### Quem consome

- **Desenvolvedores:** testar o system prompt com chunks reais antes de integrar; depurar respostas inesperadas.
- **QA:** executar perguntas do golden set contra o endpoint de completions para avaliar qualidade das respostas.

### Permissões mínimas (Least Privilege)

| Permissão | Nível | Justificativa |
|-----------|-------|---------------|
| Deployment `gpt-4o-novatech-dev` | Inference (uso via API Key de dev) | Geração de completions |
| Deployment `text-embedding-ada-002-novatech-dev` | Inference | Geração de embeddings |
| Qualquer deployment em staging/prod | **Sem acesso** | MCP usa apenas ambiente de desenvolvimento |
| Azure OpenAI Studio (management plane) | **Sem acesso** | Não é necessário criar ou modificar deployments |

Usar **API Key de escopo de recurso** do recurso Azure OpenAI de desenvolvimento — nunca a key de produção. Aplicar **rate limit** na configuração do MCP server para evitar consumo excessivo de tokens durante uso interativo.

---

## Server 4: Azure DevOps

**Package:** Servidor comunitário — avaliar `@modelcontextprotocol/server-azure-devops` ou equivalente antes de usar. A Microsoft não mantém um servidor oficial MCP para Azure DevOps. Alternativa segura: desenvolver um server custom mínimo com apenas as tools necessárias.

### O que expõe

| Tipo | Item | Descrição |
|------|------|-----------|
| **Tool** | `get_work_item` | Buscar work item por ID (User Story, Task, Bug) |
| **Tool** | `list_work_items` | Listar work items por sprint, estado ou assignee |
| **Tool** | `create_work_item` | Criar User Story, Task ou Bug no projeto |
| **Tool** | `update_work_item` | Atualizar estado, assignee, estimativa ou comentário |
| **Tool** | `get_current_sprint` | Informações do sprint ativo (start, end, items) |
| **Resource** | Backlog do projeto `NovaTech-Assistant` | Épicos, User Stories e Bugs não alocados |
| **Resource** | Definition of Done | Critérios de aceite do time |

### Quem consome

- **Delivery Manager (Claude):** tracking de progresso do sprint, identificação de bloqueios.
- **QA (Claude Cowork):** criar bugs e vinculá-los a User Stories.
- **Desenvolvedores (Copilot / Claude Code):** consultar tasks da sprint ativa; atualizar status de tasks.
- **Product Specialist (Claude Cowork):** consultar backlog ao escrever specs.

### Permissões mínimas (Least Privilege)

Usar **Personal Access Token (PAT) do Azure DevOps** com escopo restrito ao projeto `NovaTech-Assistant`:

| Permissão | Nível | Justificativa |
|-----------|-------|---------------|
| `Work Items` | Read & Write | Criar, consultar e atualizar work items |
| `Project and Team` | Read | Obter informações de sprint e estrutura do projeto |
| Pipelines CI/CD | **Sem acesso** | Pipelines são gerenciados pelo Tech Lead, não por agentes |
| Repositórios (via DevOps) | **Sem acesso** | Repositório é acessado exclusivamente via GitHub MCP |
| Outros projetos da organização DB1 | **Sem acesso** | Escopo restrito a `NovaTech-Assistant` |

---

## Server 5: Confluence

**Package:** Servidor comunitário — `@modelcontextprotocol/server-confluence` ou equivalente da Atlassian. Avaliar servidor oficial da Atlassian se disponível; caso contrário, considerar custom com apenas as tools necessárias.

### O que expõe

| Tipo | Item | Descrição |
|------|------|-----------|
| **Tool** | `search_pages` | Buscar páginas por palavra-chave no espaço `NT-DOCS` |
| **Tool** | `get_page` | Recuperar conteúdo completo de uma página por ID ou título |
| **Tool** | `list_spaces` | Listar espaços disponíveis (para navegação) |
| **Resource** | Espaço `NT-DOCS` | Documentação de negócio da NovaTech (POLs, PROCs, SLAs) |
| **Resource** | Página de glossário | Termos do domínio de logística da NovaTech |

**Importante:** Nenhuma tool de escrita é exposta. O Confluence da NovaTech é **somente leitura** via MCP.

### Quem consome

- **Desenvolvedores (Claude Code):** consultar documentação de domínio ao implementar regras de negócio (ex: verificar fórmula do frete especial antes de implementar lógica de cálculo).
- **Product Specialist (Claude Cowork):** referenciar documentação oficial ao escrever `requirements.md` das specs.

### Permissões mínimas (Least Privilege)

| Permissão | Nível | Justificativa |
|-----------|-------|---------------|
| Espaço `NT-DOCS` | Read-only (`space.read`) | Documentação da NovaTech para contexto de desenvolvimento |
| Outros espaços (DB1, outros clientes) | **Sem acesso** | Principle of least privilege — outros clientes não são escopo |
| `pages.write` / `pages.delete` | **Sem acesso** | Agentes não devem modificar documentação do cliente |
| `attachments.write` | **Sem acesso** | Não necessário |

Usar **API Token de serviço** (não credencial pessoal de um funcionário) com escopo mínimo. Revisar trimestralmente se o token ainda está ativo e se o escopo de acesso é o correto.

---

## Resumo de decisões: público vs. custom

| Server | Decisão | Justificativa |
|--------|---------|---------------|
| GitHub | Usar servidor público oficial | Mantido pela equipe do MCP; amplamente testado |
| Azure AI Search | Construir custom | Não existe servidor público confiável; o time controla o schema |
| Azure OpenAI | Construir custom | Controle sobre quais deployments são expostos; rate limiting customizado |
| Azure DevOps | Avaliar servidor comunitário + fallback custom | Sem servidor oficial; usar comunitário só após auditoria de segurança |
| Confluence | Avaliar servidor comunitário + fallback custom | Sem servidor oficial; dados sensíveis exigem revisão cuidadosa |

> **Regra geral adotada:** Para serviços que expõem dados sensíveis do cliente NovaTech (Confluence) ou credenciais de produção (Azure AI Search, Azure OpenAI), preferir servidor custom onde o time tem controle total sobre o que é exposto. Usar servidores públicos/comunitários apenas para serviços de desenvolvimento (GitHub) ou após auditoria explícita do código-fonte.
