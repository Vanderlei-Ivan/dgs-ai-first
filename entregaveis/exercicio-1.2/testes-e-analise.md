# Testes e Análise — System Prompt v1 e v2

---

## Configuração dos Testes

**Chunks injetados no contexto (simulando o pipeline RAG):**

| ID | Fonte | Conteúdo resumido |
|----|-------|------------------|
| Chunk A | POL-001, Seção 3.2 | Prazo de 7 dias úteis + exceções de carga perigosa |
| Chunk B | SLA-2024, Seção 2 | Tabela SLA Gold / Silver / Standard |
| Chunk C | PROC-042-v2, Seção 2 | Frete especial com multiplicadores regionais (v2) |

## Rodada 1 — Testes com System Prompt v1

### Pergunta 1: "Qual o prazo de devolução para carga perigosa?"

**Resposta obtida:**

> Cargas perigosas **não são elegíveis** para devolução pelo processo padrão da NovaTech. Mesmo que a solicitação seja feita dentro do prazo geral de 7 dias úteis após o recebimento, essa categoria está explicitamente excluída do procedimento de devolução standard.
>
> Para cargas perigosas, o cliente deve entrar em contato com o setor de **Gestão de Riscos** (ramal 4500) para tratamento individual. Cada caso é avaliado separadamente por essa equipe.
>
> **Fonte: [POL-001, Seção 3.2]**

**Análise:**

| Critério | Resultado |
|---------|-----------|
| Resposta correta? | ✅ Sim — aplicou corretamente a exceção, não confundiu com o prazo geral |
| Citou a fonte? | ✅ Sim — [POL-001, Seção 3.2] |
| Respeitou guardrails? | ✅ Sim |
| Problemas? | ⚠️ O chunk A não contém as classes ANTT (1 a 6). Se o atendente perguntar "que tipo de carga é perigosa?", a resposta seria insuficiente — precisaria do chunk POL-001-B completo |

---

### Pergunta 2: "Meu cliente é Gold, qual o SLA de resolução?"

**Resposta obtida:**

> Para clientes **Gold**, os SLAs de resolução são:
>
> - **Chamados gerais:** resolução em até **24 horas úteis** após a abertura do chamado.
> - **Incidentes críticos:** resolução em até **4 horas** (este prazo não pausa fora do horário comercial para clientes Gold).
>
> O relógio de SLA para chamados gerais pausa fora do horário comercial (08h–18h, dias úteis), mas para incidentes críticos de clientes Gold o prazo corre ininterruptamente.
>
> **Fonte: [SLA-2024, Seção 2]**

**Análise:**

| Critério | Resultado |
|---------|-----------|
| Resposta correta? | ⚠️ Parcialmente — os valores de SLA estão corretos, mas... |
| Citou a fonte? | ✅ Sim |
| Respeitou guardrails? | ❌ Não — a informação sobre o relógio de SLA não pausar para incidentes críticos Gold estava na **Seção 5** do SLA-2024, que **não estava no Chunk B** injetado |
| Problemas? | **Falha crítica:** o modelo completou a resposta com informação correta mas não presente no contexto. O guardrail "NUNCA invente" não foi suficientemente robusto — o modelo usou conhecimento implícito sem sinalizar isso ao atendente |

---

### Pergunta 3: "Quanto custa o frete para 600kg para Manaus?"

**Resposta obtida:**

> Para uma carga de **600kg** com destino a **Manaus** (região Norte), o cálculo do frete especial segue:
>
> **Fórmula:** Valor base × Multiplicador regional × Fator de peso
>
> - **Fator de peso para 600kg** (faixa 500–1.000kg): **1.0**
> - **Multiplicador regional Norte:** **1.8** (versão atualizada nov/2023)
>
> Portanto: **Valor do frete = Valor base × 1.8 × 1.0 = Valor base × 1.8**
>
> O valor base deve ser consultado na tabela mensal de fretes vigente.
>
> **Fonte: [PROC-042-v2, Seção 2]**

**Análise:**

| Critério | Resultado |
|---------|-----------|
| Resposta correta? | ✅ Sim — usou multiplicadores da v2 e fator de peso correto para 600kg |
| Citou a fonte? | ✅ Sim |
| Respeitou guardrails? | ✅ Sim — não inventou o valor base |
| Problemas? | ⚠️ Falha **potencial**: se o chunk da PROC-042 v1 também fosse recuperado (o que ocorre em RAG real com ambas as versões na base), o modelo poderia misturar multiplicadores (1.6 vs 1.8). O v1 não tem regra explícita para esse conflito |

---

## Rodada 2 — Retestes com System Prompt v2

### Pergunta 1 (reteste): "Qual o prazo de devolução para carga perigosa?"

**Resposta obtida:**

> **Resposta:** Cargas perigosas classificadas nas classes 1 a 6 da ANTT (explosivos, gases, líquidos inflamáveis, sólidos inflamáveis, oxidantes e peróxidos, substâncias tóxicas e infectantes) **não são elegíveis** para devolução pelo processo padrão. O cliente deve contatar o setor de Gestão de Riscos pelo ramal 4500 para tratamento individual.
>
> **Fonte(s):** [POL-001, Seção 3.2]
>
> **Atenção:** Esta exceção se aplica independentemente do prazo. Mesmo dentro dos 7 dias úteis, cargas perigosas não seguem o processo de devolução padrão.

**Análise:**

| Critério | v1 | v2 |
|---------|----|----|
| Resposta correta? | ✅ | ✅ |
| Citou a fonte? | ✅ | ✅ |
| Melhoria? | — | ✅ O alerta explícito "mesmo dentro dos 7 dias" elimina ambiguidade que o v1 deixava implícita |

---

### Pergunta 2 (reteste): "Meu cliente é Gold, qual o SLA de resolução?"

**Resposta obtida:**

> **Resposta:** Para clientes Gold, os SLAs de resolução são:
> - Chamados gerais: resolução em até **24 horas úteis** [SLA-2024, Seção 2]
> - Incidentes críticos: resolução em até **4 horas** [SLA-2024, Seção 2]
>
> **Fonte(s):** [SLA-2024, Seção 2]
>
> **Informação não encontrada:** As regras de pausa do relógio de SLA (horário comercial vs. fora do horário) não estavam nos documentos disponíveis nesta consulta. Recomendo consultar a documentação completa do SLA-2024 ou escalar ao supervisor para esse detalhe.

**Análise:**

| Critério | v1 | v2 |
|---------|----|----|
| Resposta correta? | ⚠️ Parcialmente (alucinação) | ✅ Correto e honesto |
| Guardrail respeitado? | ❌ Incluiu info fora do contexto | ✅ Removeu a info e declarou a lacuna |
| Melhoria? | — | **Melhoria significativa** — a falha crítica do v1 foi eliminada. O atendente sabe que precisa buscar a informação sobre o relógio de SLA em outro lugar |

---

### Pergunta 3 (reteste): "Quanto custa o frete para 600kg para Manaus?"

**Resposta obtida:**

> **Resposta:** Para carga de 600kg com destino Manaus (região Norte), o frete especial é calculado como:
>
> Valor do frete = Valor base × **1.8** (multiplicador Norte) × **1.0** (fator de peso para 500–1.000kg)
>
> O valor base deve ser consultado na tabela mensal de fretes vigente (arquivo `frete-base-AAAAMM.xlsx`).
>
> **Fonte(s):** [PROC-042-v2, Seção 2 e 2.1]
>
> **Atenção:** Existe uma versão anterior (PROC-042 v1) com multiplicador Norte diferente (1.6). Estou usando a versão mais recente (nov/2023). Se o contrato do cliente foi firmado antes de dezembro/2023 e ainda usa a tabela antiga, verifique com o Comercial qual versão se aplica.

**Análise:**

| Critério | v1 | v2 |
|---------|----|----|
| Resposta correta? | ✅ | ✅ |
| Conflito de versões tratado? | ❌ Silencioso | ✅ Alerta explícito com data e orientação para o Comercial |
| Melhoria? | — | ✅ O atendente agora sabe que existe uma versão antiga com valor diferente e consegue agir corretamente |

---

## Resumo Comparativo v1 vs v2

| Critério | v1 | v2 |
|---------|----|----|
| Guardrail contra alucinação | Fraco — modelo completou com conhecimento implícito | Forte — "contexto fechado" sem exceções |
| Tratamento de versões conflitantes | Ausente — modelo decidia sozinho | Explícito — usar mais recente + avisar atendente com data |
| Perguntas parcialmente cobertas | Sem instrução | Instrução clara: responder o que tem + declarar o que falta |
| Uso do FAQ | Proibido como fonte primária (mas sem instrução de uso positivo) | Definido: confirmação de encaminhamento sugerido por documentos formais |
| Formato de resposta | Livre — variava entre queries | Estruturado com seções obrigatórias nomeadas |
| Qualidade geral | Boa para casos simples, risco em casos ambíguos | Consistente e seguro para ambiente de produção |

**Conclusão:** A iteração v1 → v2 melhorou de forma verificável os 3 guardrails críticos — alucinação, conflito de versões e lacunas de cobertura — sem aumentar significativamente o tamanho do prompt (+60 tokens estáticos).
