# Exercício 1.1 — Análise de Viabilidade Técnica

## Contexto
Assistente de IA para equipe de atendimento da NovaTech, integrado ao Microsoft Teams + SharePoint.  
Base documental: ~800 PDFs (SharePoint) + ~400 páginas wiki (Confluence) + ~50 planilhas de rede.

---

## 1. Análise por Tipo de Fonte

### 1.1 PDFs com Tabelas Complexas (15+ colunas) e Fluxogramas como Imagens

**Desafio para o pipeline de RAG:**  
Parsers convencionais de PDF (pypdf, pdfminer) "achatam" tabelas em texto linear, perdendo a relação entre cabeçalho e célula. Uma tabela de multiplicadores regionais com 15 colunas, ao ser extraída linearmente, gera texto como `"Sul 1.2 1.3 Sudeste 1.0 1.1..."` — sem contexto de qual coluna pertence a qual versão de tabela. Fluxogramas embutidos como imagens (JPEG/PNG dentro do PDF) são completamente ignorados por parsers de texto; o chunk fica com um buraco silencioso onde estava o diagrama de fluxo.

**Impacto na qualidade das respostas:**  
- Chunks de tabelas achatadas geram embeddings imprecisos: semanticamente parecem falar de múltiplas coisas ao mesmo tempo, prejudicando o retrieval por similaridade.
- Um chunk que capturou metade de uma tabela (cabeçalhos de colunas sem dados, ou dados sem cabeçalhos) pode ser recuperado para uma query mas ser completamente inútil para gerar a resposta.
- Fluxogramas ausentes significam que processos com etapas condicionais (ex: "se carga perigosa → ramo X, senão → ramo Y") ficam sem representação na base.

**Estratégia de tratamento:**  
1. **Extração de tabelas:** Usar `pdfplumber` (detecta bounding boxes de células) + conversão para Markdown estruturado. Cada tabela vira um chunk independente com metadados: `{doc_id, seção, tipo: "tabela", n_colunas}`.
2. **Fluxogramas:** Azure Document Intelligence (modelo de layout) ou GPT-4V para descrever o diagrama em texto. A descrição textual é ingerida como chunk com metadado `{tipo: "diagrama_descrito"}`.
3. **Chunking de tabelas:** manter a tabela inteira como chunk único, replicando cabeçalhos em cada chunk se a tabela for grande demais (sliding window com header fixo).

---

### 1.2 PDFs Escaneados (OCR Necessário)

**Desafio para o pipeline de RAG:**  
O texto extraído via OCR contém erros proporcionais à qualidade da digitalização: caracteres confundidos (0/O, 1/l, rn/m), palavras com hifenização incorreta, acentos perdidos. Esses erros se propagam para os embeddings — um chunk com "prazo de 7 (sete) dias uteis" e outro com "prazo de 7 (sete) dias uteis" podem ter embeddings próximos, mas "prazo de 7 dias (seite) uteis" (OCR ruim) fica deslocado no espaço vetorial.

**Impacto na qualidade das respostas:**  
- Retrieval prejudicado: o chunk correto pode não ser recuperado para a query do usuário porque os embeddings ficam em regiões diferentes do espaço vetorial.
- Resposta com dados errados: se o OCR leu "R$ 500.00" em vez de "R$ 500.000", o assistente cita o valor errado com confiança total.

**Estratégia de tratamento:**  
1. Usar **Azure Document Intelligence** (Read API) — qualidade OCR superior ao Tesseract para documentos corporativos em português.
2. Pós-processamento: normalização de acentos, remoção de caracteres inválidos, detecção de quebras de palavra incorretas.
3. Implementar **score de confiança OCR** por chunk (Azure retorna confidence score por palavra). Chunks com score médio < 0.85 são flaggeados nos metadados e o assistente inclui aviso de baixa confiança na resposta.
4. Para documentos críticos (POL, PROC), validação humana antes da ingestão.

---

### 1.3 Wiki Confluence com Links Internos e Macros Customizadas

**Desafio para o pipeline de RAG:**  
Links internos criam dependências implícitas não capturadas pelo chunking simples. Se um chunk contém "Para detalhes, veja [[Procedimento de Escalação]]", o chunk recuperado está incompleto sem o conteúdo da página linkada. Macros customizadas do Confluence (info panels, expanders, tabelas dinâmicas) renderizam como XML/código bruto ao exportar via API REST, poluindo o texto ingerido.

**Impacto na qualidade das respostas:**  
- O assistente responde com informação parcial, sem saber que está incompleta ("Para detalhes, consulte o procedimento X" — mas o procedimento X não estava no chunk recuperado).
- Macros que geraram ruído XML nos chunks produzem embeddings distorcidos; o chunk aparece em resultados irrelevantes.

**Estratégia de tratamento:**  
1. **Crawler recursivo:** ao processar uma página, seguir links internos e criar um "super-chunk" de contexto agrupando página principal + páginas referenciadas diretamente.
2. **Parser de macros:** mapear macros customizadas usadas e implementar parsers específicos (ex: `info-panel` → texto simples prefixado com `[NOTA]`). Macros não mapeadas são removidas do texto antes do chunking.
3. **Metadados de dependência:** armazenar no vector store quais chunks são "filhos" de qual página pai, para permitir recuperação em cascata quando necessário.
4. **Re-ingestão incremental:** usar a API do Confluence para detectar páginas modificadas (campo `version.when`) e re-ingerir apenas o delta.

---

### 1.4 Planilhas com Fórmulas Interdependentes

**Desafio para o pipeline de RAG:**  
Planilhas de cálculo de frete com fórmulas como `=VLOOKUP(região, TabelaMultiplicadores, 2, FALSE)` exportam como o texto da fórmula (inútil) ou como valor calculado no momento da exportação (pode estar desatualizado). Dependências entre abas são invisíveis: a planilha "frete-base-202401.xlsx" pode depender de valores de "parametros-gerais.xlsx".

**Impacto na qualidade das respostas:**  
- Se a planilha foi ingerida com valores de janeiro e o usuário pergunta em março (após atualização), o assistente responde com dados defasados sem nenhum aviso.
- Fórmulas exportadas como texto são completamente inúteis como contexto RAG.

**Estratégia de tratamento:**  
1. **Avaliação antes da extração:** usar `openpyxl` + `xlwings` (ou Excel COM automation no Windows) para calcular e extrair os valores finais das células, não as fórmulas.
2. **Timestamp de extração nos metadados:** `{data_ingestao: "2024-01-15", fonte: "frete-base-202401.xlsx"}`. O assistente inclui esse timestamp na resposta quando citar planilhas.
3. **Re-ingestão automática mensal** via pipeline agendado, sincronizado com o ciclo de atualização da NovaTech.
4. **Converter tabelas de referência** (multiplicadores, SLAs, tarifas) em chunks Markdown estruturados, mais estáveis que células de planilha.

---

## 2. Estimativa de Tamanho da Base em Tokens

| Fonte | Quantidade | Palavras estimadas | Tokens (~1/0.75) |
|-------|------------|-------------------|------------------|
| PDFs SharePoint | 800 docs × 10 pág × 200 palavras/pág* | 1.600.000 palavras | ~2.133.333 tokens |
| Wiki Confluence | 400 páginas × 1.500 palavras/pág | 600.000 palavras | ~800.000 tokens |
| Planilhas | 50 planilhas × ~500 células com valor | 25.000 palavras | ~33.333 tokens |
| **Total** | | **~2.225.000 palavras** | **~2.966.666 tokens** |

> *Nota: Usei 200 palavras/página (não 250) como estimativa conservadora para documentos de logística, que têm alta densidade de tabelas, cabeçalhos e espaço em branco. Documentos técnicos com muitas tabelas frequentemente têm menos palavras por página que documentação narrativa.

**Conclusão:** A base tem ~3 milhões de tokens — impossível caber em qualquer janela de contexto atual. RAG é arquiteturalmente necessário, não opcional.

---

## 3. Análise de Orçamento de Contexto

**Parâmetros:**
- GPT-4o: 128.000 tokens de janela de contexto
- System prompt + instruções estáticas: ~2.000 tokens
- Histórico de conversa (estimativa para chat contínuo): ~3.000 tokens
- Pergunta atual do usuário: ~100 tokens
- Resposta gerada (reserva): ~1.000 tokens

**Disponível para chunks RAG:** 128.000 - 2.000 - 3.000 - 100 - 1.000 = **~121.900 tokens**

**Chunks de 500 tokens:** 121.900 / 500 = **~243 chunks teóricos por query**

### Por que NÃO usar todos os 243 chunks disponíveis?

O efeito **"lost in the middle"** (Anthropic/Stanford, 2023) demonstra empiricamente que LLMs prestam significativamente menos atenção ao conteúdo posicionado no meio de contextos longos. Em testes, modelos com 20+ chunks de contexto frequentemente ignoram informações críticas posicionadas nos chunks centrais, mesmo que sejam os mais relevantes.

**Impacto prático para a NovaTech:**
- Recuperar 20 chunks para "qual o prazo de devolução?" significa que 18 deles são ruído concorrendo por atenção com os 2 chunks realmente relevantes (POL-001-A e POL-001-B).
- Contexto mais longo = maior custo de inferência (tokens de entrada são cobrados) + maior latência.
- Perguntas do atendente são tipicamente específicas e pontuais — precisam de 3-5 chunks precisos, não 50 chunks aproximados.

**Recomendação:** Top-K = **5 chunks** por query, posicionados imediatamente antes da pergunta do usuário no prompt (não no início do system prompt, onde estariam "longe" da query).

---

## 4. Estratégia de Chunking Recomendada

### Princípio Guia
O tipo de pergunta que o atendente fará é **específica e operacional**: "qual o prazo?", "qual o multiplicador para X?", "o cliente Y pode devolver?". Essas perguntas precisam de chunks que contenham **a regra completa e autocontida**, não fragmentos que façam referência a outras seções.

### Estratégia por Tipo de Conteúdo

| Tipo | Estratégia | Tamanho alvo | Overlap |
|------|-----------|-------------|---------|
| Prosa normativa (POL, PROC seções narrativas) | Chunking por seção/subseção completa | 300-500 tokens | 50 tokens do heading |
| Tabelas (multiplicadores, SLAs, tarifas) | Chunk inteiro da tabela + contexto do heading | Tabela inteira (pode ser > 500 tokens) | Sem overlap |
| Listas de exceções/regras | Manter lista unificada no chunk (não quebrar itens) | 200-600 tokens | 30 tokens do contexto anterior |
| FAQ (item Q&A) | Um chunk por par pergunta-resposta | 100-300 tokens | Sem overlap |
| Procedimentos com etapas numeradas | Manter sequência completa de etapas no chunk | 400-700 tokens | 50 tokens |

### Metadados Obrigatórios por Chunk
```json
{
  "chunk_id": "POL-001-B",
  "doc_id": "POL-001",
  "doc_version": "3.1",
  "doc_date": "2024-01-15",
  "section": "3.2",
  "chunk_type": "exceptions_list",
  "doc_authority": "normativo",
  "source_file": "POL-001-politica-devolucao.pdf"
}
```

### Por que essa estratégia mitiga "lost in the middle"?
- Chunks autocontidos (sem referências a "seção X" para completar o sentido) permitem usar menos chunks por query.
- Com 3-5 chunks bem definidos, todos ficam no início ou no final do contexto — fora da "zona de sombra" do meio.
- Chunks menores e mais específicos aumentam a precisão do retrieval (embedding mais focado semanticamente).

---

## 5. Riscos Adicionais Identificados (Iteração de Revisão)

> *Esta seção incorpora pontos fracos identificados na revisão crítica da análise.*

### 5.1 Risco de Documentos Contraditórios no Mesmo Retrieval
A NovaTech tem documentos coexistentes com versões conflitantes (PROC-042 v1 e v2). O pipeline de RAG pode recuperar chunks de ambas as versões para a mesma query ("frete especial para Norte"), gerando resposta contraditória ou misturando multiplicadores de versões diferentes (1.6 vs 1.8 para Norte).

**Mitigação:** Implementar filtro de versão nos metadados. Se dois chunks do mesmo `doc_id` e `section` forem recuperados, priorizar o de maior `doc_version`. Adicionar regra no system prompt: "quando houver chunks de versões diferentes do mesmo documento, sempre use a versão mais recente".

### 5.2 Documentos Sem Cobertura (Gaps de Conhecimento)
Perguntas sobre frete padrão (< 500kg), seguro de carga, e processo de carga danificada não têm documentos formais na base. O assistente pode "alucinar" respostas baseado no FAQ informal (não validado) ou em conhecimento geral.

**Mitigação:** Implementar threshold de score de similaridade. Se o chunk mais relevante tiver score < 0.75, o assistente deve responder "não encontrei documentação formal sobre esse assunto" em vez de tentar responder com o que tem.

### 5.3 Custo Real de Re-ingestão Mensal
Com 3M de tokens e ~50 planilhas sendo atualizadas mensalmente, a re-ingestão completa gera custo de embedding significativo. A estimativa de "re-ingestão simples" é otimista.

**Mitigação:** Implementar detecção de delta (hash do conteúdo do documento). Re-ingerir apenas documentos cujo hash mudou. Estratégia de invalidação de chunks no vector store: ao re-ingerir um documento, deletar todos os chunks com aquele `doc_id` antes de inserir os novos.

### 5.4 Latência para o Atendente
O pipeline completo (embedding da query → busca vetorial → LLM) tem latência de 3-8 segundos dependendo da implementação. Se o atendente está em ligação com o cliente, 8 segundos de espera é muito.

**Mitigação:** Cache de embeddings de queries frequentes. Pre-compute de respostas para as perguntas mais comuns do FAQ (cache semântico). Streaming da resposta do LLM para o usuário ver o texto sendo gerado em tempo real.

---

## Conclusão

A viabilidade técnica é **confirmada**, mas com complexidade maior do que uma implementação de RAG padrão:

- A diversidade de fontes exige estratégias de extração diferentes por tipo (não é só "jogar todos os PDFs no LangChain").
- O conflito de versões de documentos precisa ser tratado arquiteturalmente, não apenas no prompt.
- A estratégia de chunking por seção completa, com metadados ricos, é essencial para a qualidade do retrieval.
- Top-K = 5 chunks por query, posicionados imediatamente antes da pergunta, é o design correto para mitigar "lost in the middle".
- A integração com Microsoft 365 E3 existente sugere usar Azure Document Intelligence + Azure AI Search (vector store nativo do ecossistema) em vez de ferramentas open-source, reduzindo overhead operacional.

**Estimativa de esforço para o pipeline de ingestão:** 4-6 semanas de desenvolvimento (maior que o usual) devido à necessidade de tratamento específico para cada tipo de fonte.
