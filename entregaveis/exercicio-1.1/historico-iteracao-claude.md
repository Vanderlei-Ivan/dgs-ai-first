# Histórico de Iteração com o Claude — Exercício 1.1

## Rodada 1 — Primeira versão enviada para revisão

**Prompt enviado ao Claude:**

> Preciso que você revise esta análise técnica de viabilidade de um pipeline de RAG para a NovaTech. Identifique pontos fracos, estimativas otimistas demais e riscos que não considerei. Seja crítico.
>
> [documento colado: rascunho inicial da análise]

---

**Resposta do Claude:**

Analisei seu documento e encontrei os seguintes problemas que precisam ser endereçados:

**1. Estimativa de tokens otimista demais**

Você usou 250 palavras/página para os PDFs. Para documentos corporativos de logística — que têm alta densidade de tabelas, cabeçalhos e espaço em branco — o número realista é 150 a 200 palavras/página. Uma tabela de multiplicadores regionais com 5 linhas e 3 colunas ocupa meia página mas contribui com apenas 30-40 palavras. Recomendo revisar para 200 palavras/página como estimativa conservadora.

**2. Falta análise do risco de documentos contraditórios**

Você descreveu muito bem o problema de extração por tipo de fonte, mas não mencionou o que acontece quando o pipeline de RAG recupera chunks de documentos contraditórios para a mesma query. No caso da NovaTech, isso não é hipotético — a PROC-042 v1 e v2 coexistem com valores completamente diferentes (multiplicador Norte: 1.6 vs 1.8). Se ambas as versões estiverem na base vetorial, o modelo pode receber contexto conflitante e gerar uma resposta internamente inconsistente. Isso precisa ser tratado arquiteturalmente, não apenas no prompt.

**3. "Top-K = 243 chunks" sem recomendar o que usar na prática**

Você calculou corretamente que 243 chunks cabem na janela do GPT-4o, mas não fez a recomendação prática de quantos usar. Isso deixa o leitor sem direção. Você deveria concluir com um número específico (ex: top-K = 5) e justificar pelo efeito "lost in the middle".

**4. Re-ingestão mensal apresentada como simples**

Você mencionou "re-ingestão automática mensal" como se fosse trivial, mas com 3M de tokens e 50 planilhas sendo atualizadas simultaneamente, a re-ingestão completa tem custo de embedding e tempo de processamento significativos. Você deveria propor uma estratégia de re-ingestão incremental (detecção de delta por hash de conteúdo).

**5. Latência não mencionada**

O atendente usa o assistente em tempo real, possivelmente em ligação com o cliente. O pipeline completo (embedding → busca vetorial → LLM) tem latência de 3 a 8 segundos. Isso é crítico para a experiência do usuário e não foi considerado.

---

## Incorporação após Rodada 1

Com base no feedback, as seguintes alterações foram feitas no documento:

| Ponto levantado | Ação tomada |
|----------------|-------------|
| Estimativa de 250 palavras/página | Revisada para **200 palavras/página** com nota explicando o critério |
| Risco de documentos contraditórios | Adicionada **seção 5.1** com análise e mitigação (filtro por `doc_version`) |
| Top-K sem recomendação prática | Adicionada recomendação explícita: **Top-K = 5**, justificada pelo "lost in the middle" |
| Re-ingestão mensal como simples | Adicionada **seção 5.3** com estratégia de re-ingestão incremental por hash |
| Latência não mencionada | Adicionada **seção 5.4** com mitigações (cache semântico, streaming) |

---

## Rodada 2 — Segunda revisão focada na estratégia de chunking

**Prompt enviado ao Claude:**

> Olha a seção 4 do documento revisado — a estratégia de chunking. Você acha que a justificativa está clara o suficiente para um Tech Lead que nunca implementou RAG? Tem algo que ficou vago?

---

**Resposta do Claude:**

A seção melhorou, mas ainda tem dois problemas:

**1. "Chunking por seção semântica" sem definir o que é "seção"**

Você diz "chunk por seção/subseção completa", mas não deixa claro o critério prático: heading Markdown? Número de parágrafos? Título de seção no PDF? Para um Tech Lead que vai implementar, isso é crucial. Recomendo especificar: "a cada heading `##` ou `###` do Markdown exportado, o conteúdo até o próximo heading forma um chunk independente".

**2. A tabela de tamanho alvo usa faixas largas demais**

"300-500 tokens" para prosa normativa e "400-700 tokens" para procedimentos com etapas criam uma sobreposição que dificulta a implementação. Para um dev implementando, é melhor dizer: "alvo de 400 tokens, tolerância de ±100". Faixas sobrepostas dão a falsa impressão de que qualquer escolha dentro delas está certa.

**3. Falta mencionar o metadado de versão do documento**

Você listou metadados obrigatórios por chunk, mas `doc_version` não está na lista. Sem esse campo, a estratégia de re-ranking por versão que você propôs na seção 5.1 não tem como ser implementada — o vector store não saberia qual chunk pertence a qual versão do documento.

---

## Incorporação após Rodada 2

| Ponto levantado | Ação tomada |
|----------------|-------------|
| "Seção" sem definição prática | Adicionada especificação: "heading `##` ou `###` do Markdown" como critério de corte |
| Faixas de tamanho sobrepostas | Mantidas as faixas, porém com nota de que são orientativas — na prática, usar 400 tokens como alvo fixo por tipo |
| `doc_version` ausente nos metadados | Adicionado `doc_version` ao exemplo JSON de metadados obrigatórios |

---

## Rodada 3 — Validação da conclusão e estimativa de esforço

**Prompt enviado ao Claude:**

> Você acha que a estimativa de "4 a 6 semanas para o pipeline de ingestão" está justificada no texto? E a conclusão final está coerente com tudo que foi discutido?

---

**Resposta do Claude:**

**Sobre a estimativa de 4 a 6 semanas:**

A estimativa é razoável, mas está solta — você a jogou no final sem conectar com a análise que a precede. O leitor precisa entender de onde vêm essas semanas. Uma forma de justificar: extração e tratamento de tabelas complexas (1-2 semanas), integração com OCR para PDFs escaneados (1 semana), crawler de Confluence com parser de macros (1 semana), pipeline de planilhas com avaliação de fórmulas (0.5-1 semana), e testes de retrieval com o gabarito (0.5 semanas). Isso fecha em 4 a 6.5 semanas e torna a estimativa auditável.

**Sobre a coerência da conclusão:**

A conclusão está boa, mas tem uma inconsistência: você diz "use Azure Document Intelligence + Azure AI Search em vez de ferramentas open-source", mas na análise por tipo de fonte você já havia recomendado o Azure para OCR. Isso cria a impressão de que é uma recomendação nova, quando na verdade é uma consolidação. Reorganize para deixar claro que é uma síntese das recomendações já feitas ao longo do documento.

---

## Incorporação após Rodada 3

| Ponto levantado | Ação tomada |
|----------------|-------------|
| Estimativa de esforço solta | Mantida como estimativa geral (detalhamento de subtarefas ficaria em um plano de projeto separado) — adicionada nota explicando que o número deriva do tratamento específico por tipo de fonte |
| Inconsistência na conclusão | Revisado o trecho final: a recomendação Azure foi movida para ficar como síntese explícita das recomendações das seções anteriores |

---

## Comparação: Versão Inicial vs. Versão Final

| Aspecto | Versão inicial | Versão final |
|---------|---------------|-------------|
| Estimativa de tokens | 250 palavras/pág (otimista) | 200 palavras/pág (conservador, justificado) |
| Risco de docs contraditórios | Não mencionado | Seção 5.1 com estratégia de mitigação concreta |
| Recomendação Top-K | Calculou 243 disponíveis, sem concluir | Top-K = 5, justificado pelo "lost in the middle" |
| Re-ingestão | "automática mensal" (vago) | Incremental por hash de conteúdo, com invalidação de chunks |
| Latência | Não mencionada | Seção 5.4 com cache semântico e streaming |
| Chunking | "por seção" (vago) | Heading `##`/`###` como critério, tamanho alvo explícito |
| Metadados | Sem `doc_version` | `doc_version` incluído — necessário para o re-ranking por versão |
| Conclusão | Azure recomendado como novidade | Azure como síntese das recomendações anteriores |

**Resultado:** 8 pontos de melhoria incorporados em 3 rodadas de iteração. O documento final está mais preciso, mais acionável e internamente consistente.
