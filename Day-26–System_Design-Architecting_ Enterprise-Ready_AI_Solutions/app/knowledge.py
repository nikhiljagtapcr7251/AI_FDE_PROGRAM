import json
from pathlib import Path
from typing import TypedDict


class KnowledgeDocument(TypedDict):
    source_id: str
    title: str
    version: str
    content: str


DATA_PATH = Path(__file__).resolve().parents[1] / "data" / "knowledge_base.json"


def load_knowledge() -> list[KnowledgeDocument]:
    with DATA_PATH.open(encoding="utf-8") as data_file:
        documents: list[KnowledgeDocument] = json.load(data_file)
    return documents


def retrieve_documents(
    query: str, limit: int = 3
) -> list[tuple[KnowledgeDocument, int]]:
    query_terms = set(query.casefold().split())
    scored: list[tuple[KnowledgeDocument, int]] = []
    for document in load_knowledge():
        searchable = f"{document['title']} {document['content']}".casefold()
        score = sum(term in searchable for term in query_terms if len(term) > 2)
        if score:
            scored.append((document, score))
    scored.sort(key=lambda result: (-result[1], result[0]["source_id"]))
    return scored[:limit]
