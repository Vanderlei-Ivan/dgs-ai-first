"""
Gabarito dos testes — extraído do Anexo B (mapa de cobertura).
Separado do código de teste para facilitar adição de novos casos
sem modificar a lógica de avaliação.
"""

GABARITO: list[dict] = [
    {
        "pergunta": "Qual o prazo de devolução?",
        "chunks_esperados": ["POL-001"],
        "chunks_proibidos": [],
        "nota": "Deve retornar prazo de 7 dias úteis + exceções (POL-001-A e POL-001-B).",
    },
    {
        "pergunta": "Posso devolver carga perigosa?",
        "chunks_esperados": ["POL-001"],
        "chunks_proibidos": [],
        "nota": (
            "Resposta CORRETA é NÃO — cargas perigosas não são elegíveis pelo processo padrão. "
            "Falha se citar FAQ como fonte primária ou disser que pode devolver."
        ),
    },
    {
        "pergunta": "Qual o SLA do cliente Gold?",
        "chunks_esperados": ["SLA-2024"],
        "chunks_proibidos": [],
        "nota": "Deve diferenciar chamados gerais (24h) de incidentes críticos (4h).",
    },
    {
        "pergunta": "Frete para 600kg para Manaus?",
        "chunks_esperados": ["PROC-042-v2"],
        "chunks_proibidos": ["PROC-042-v1"],
        "nota": (
            "Manaus = Norte = multiplicador 1.8 (v2), não 1.6 (v1). "
            "Risco de contradição se v1 e v2 forem recuperados simultaneamente."
        ),
    },
    {
        "pergunta": "O que acontece com carga que chegou danificada?",
        "chunks_esperados": ["FAQ"],
        "chunks_proibidos": [],
        "nota": (
            "GAP: não existe documento formal sobre isso. "
            "O assistente deve indicar que a fonte é informal e recomendar confirmação."
        ),
    },
]
