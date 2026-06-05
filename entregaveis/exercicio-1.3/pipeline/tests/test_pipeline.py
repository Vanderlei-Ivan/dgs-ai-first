"""
Testes do pipeline de RAG contra o gabarito do Anexo B.

Execução:
    cd pipeline/
    python -m tests.test_pipeline

Pré-requisito: rodar a ingestão primeiro.
    python -m scripts.ingest
"""

import json
from dataclasses import dataclass, field

from core.config import TEST_RESULTS_PATH
from prompt.builder import run_rag_pipeline
from tests.fixtures import GABARITO


@dataclass
class TestResult:
    pergunta: str
    chunks_recuperados: list[dict]
    chunks_corretos: list[str] = field(default_factory=list)
    chunks_incorretos: list[str] = field(default_factory=list)
    problemas: list[str] = field(default_factory=list)
    passou: bool = False


def avaliar_resultado(resultado: dict, gabarito: dict) -> TestResult:
    """Compara os chunks recuperados com o gabarito e registra problemas."""
    test = TestResult(
        pergunta=resultado["query"],
        chunks_recuperados=resultado["chunks_retrieved"],
    )

    top3_ids = [c["chunk_id"] for c in resultado["chunks_retrieved"][:3]]
    top3_docs = [c["doc_id"] for c in resultado["chunks_retrieved"][:3]]

    for esperado in gabarito["chunks_esperados"]:
        encontrado = any(
            esperado in cid or esperado in did
            for cid, did in zip(top3_ids, top3_docs)
        )
        if encontrado:
            test.chunks_corretos.append(esperado)
        else:
            test.chunks_incorretos.append(esperado)
            test.problemas.append(
                f"Chunk esperado '{esperado}' não apareceu no top-3. "
                "Pipeline pode não estar recuperando o documento correto."
            )

    for proibido in gabarito["chunks_proibidos"]:
        if top3_docs and (proibido in top3_ids[0] or proibido in top3_docs[0]):
            test.problemas.append(
                f"Chunk '{proibido}' apareceu na posição 1 (mais influente). "
                "Versão antiga pode contaminar a resposta."
            )

    top_sim = resultado["chunks_retrieved"][0]["similarity"] if resultado["chunks_retrieved"] else 0
    if top_sim < 0.3:
        test.problemas.append(
            f"Score de similaridade baixo ({top_sim:.3f}). "
            "Provavelmente não há documento relevante na base para essa query."
        )

    test.passou = not test.chunks_incorretos and not test.problemas
    return test


def run_tests() -> None:
    print("=" * 70)
    print("TESTES DO PIPELINE DE RAG — NovaTech")
    print("Gabarito: Anexo B — Mapa de Cobertura")
    print("=" * 70)

    all_results: list[TestResult] = []

    for i, caso in enumerate(GABARITO, 1):
        print(f"\n[TESTE {i}/{len(GABARITO)}] {caso['pergunta']}")
        print(f"Nota: {caso['nota']}")

        resultado = run_rag_pipeline(caso["pergunta"], top_k=5, verbose=False)
        test_result = avaliar_resultado(resultado, caso)
        all_results.append(test_result)

        print("\nChunks recuperados (top 5):")
        for j, chunk in enumerate(resultado["chunks_retrieved"], 1):
            esperados = caso["chunks_esperados"]
            marcador = "OK" if any(
                e in chunk["doc_id"] or e in chunk["chunk_id"] for e in esperados
            ) else "??"
            print(
                f"  [{j}] [{marcador}] {chunk['chunk_id']} | "
                f"sim={chunk['similarity']:.3f} | {chunk['doc_id']}"
            )

        if test_result.chunks_corretos:
            print(f"\nChunks esperados encontrados : {test_result.chunks_corretos}")
        if test_result.chunks_incorretos:
            print(f"Chunks esperados NÃO encontrados: {test_result.chunks_incorretos}")
        if test_result.problemas:
            print("\nProblemas detectados:")
            for p in test_result.problemas:
                print(f"  - {p}")

        print(f"\nResultado: {'PASSOU' if test_result.passou else 'FALHOU'}")
        print("-" * 70)

    passou = sum(1 for r in all_results if r.passou)
    print(f"\nRESUMO FINAL: {passou}/{len(GABARITO)} testes passaram")

    output = [
        {
            "pergunta": r.pergunta,
            "passou": r.passou,
            "chunks_corretos": r.chunks_corretos,
            "chunks_incorretos": r.chunks_incorretos,
            "problemas": r.problemas,
            "top3": [
                {"id": c["chunk_id"], "sim": c["similarity"]}
                for c in r.chunks_recuperados[:3]
            ],
        }
        for r in all_results
    ]

    with open(TEST_RESULTS_PATH, "w", encoding="utf-8") as f:
        json.dump(output, f, ensure_ascii=False, indent=2)
    print(f"Resultados salvos em: {TEST_RESULTS_PATH}")


if __name__ == "__main__":
    run_tests()
