"""
Carregamento de documentos do sistema de arquivos.
Mantido simples e isolado para facilitar substituição futura
(ex: trocar leitura de .md por chamada à API do SharePoint).
"""


def load_document(filepath: str) -> str:
    with open(filepath, encoding="utf-8") as f:
        return f.read()
