"""
Estratégias de chunking por tipo de documento.

Princípio: chunking semântico por seção, não por tamanho fixo.
Perguntas do atendente são específicas e operacionais ("qual o prazo?",
"qual o multiplicador?"). Um chunk autocontido com uma seção completa
responde a pergunta sem depender de chunks adjacentes.

Tipos de chunking implementados:
- split_by_section : documentos estruturados (POL, PROC, SLA) — chunk por heading Markdown
- split_faq_by_item: FAQ — chunk por par pergunta-resposta
"""

import re


def split_by_section(text: str, doc_id: str) -> list[dict]:
    """
    Divide o texto em chunks a cada heading Markdown (## ou ###).
    O heading é incluído no início de cada chunk para que ele seja
    autocontido — sem precisar do chunk anterior para entender o contexto.
    Chunks com menos de 50 caracteres (headings vazios) são descartados.
    """
    lines = text.split("\n")
    chunks: list[dict] = []
    current_heading = ""
    current_section = ""
    current_lines: list[str] = []
    section_counter = 0

    for line in lines:
        if re.match(r"^#{1,3} ", line):
            if current_lines:
                content = (current_heading + "\n" + "\n".join(current_lines)).strip()
                if len(content) > 50:
                    section_counter += 1
                    chunks.append({
                        "chunk_id": f"{doc_id}-SEC{section_counter:02d}",
                        "doc_id": doc_id,
                        "section": current_section,
                        "content": content,
                    })
            current_heading = line
            current_section = line.lstrip("#").strip()
            current_lines = []
        else:
            current_lines.append(line)

    if current_lines:
        content = (current_heading + "\n" + "\n".join(current_lines)).strip()
        if len(content) > 50:
            section_counter += 1
            chunks.append({
                "chunk_id": f"{doc_id}-SEC{section_counter:02d}",
                "doc_id": doc_id,
                "section": current_section,
                "content": content,
            })

    return chunks


def split_faq_by_item(text: str, doc_id: str) -> list[dict]:
    """
    Divide o FAQ em chunks por item (### Item N).
    Mantém pergunta + resposta juntas no mesmo chunk — são semanticamente
    inseparáveis e a pergunta ajuda o retrieval a encontrar o item certo.
    """
    items = re.split(r"(?=### Item \d+)", text)
    chunks: list[dict] = []

    for i, item in enumerate(items):
        item = item.strip()
        if not item or len(item) < 50:
            continue
        heading_match = re.match(r"### (Item \d+.*?)(?:\n|$)", item)
        section = heading_match.group(1) if heading_match else f"Item {i}"
        chunks.append({
            "chunk_id": f"{doc_id}-ITEM{i:02d}",
            "doc_id": doc_id,
            "section": section,
            "content": item,
        })

    return chunks


def chunk_document(text: str, doc_id: str) -> list[dict]:
    """
    Ponto de entrada único: seleciona a estratégia de chunking pelo doc_id.
    Adicionar um novo tipo de documento: registrar a condição aqui.
    """
    if doc_id == "FAQ":
        return split_faq_by_item(text, doc_id)
    return split_by_section(text, doc_id)
