from sqlalchemy.orm import Session

from app.models import Document, Memory, Task, User
from app.services.document_memory import search_memory


def lexical_search(db: Session, user: User, query: str) -> list[dict]:
    terms = set(query.lower().split())
    results: list[dict] = []
    for doc in db.query(Document).filter(Document.owner_id == user.id).all():
        haystack = f"{doc.title} {doc.ocr_text}".lower()
        score = sum(1 for term in terms if term in haystack)
        if score:
            results.append({"type": "document", "id": doc.id, "title": doc.title, "score": score, "source": doc.source_id})
    for memory in db.query(Memory).filter(Memory.owner_id == user.id).all():
        haystack = f"{memory.title} {memory.body}".lower()
        score = sum(1 for term in terms if term in haystack)
        if score:
            results.append({"type": "memory", "id": memory.id, "title": memory.title, "score": score, "source": memory.source_id})
    for task in db.query(Task).filter(Task.owner_id == user.id).all():
        haystack = f"{task.title} {task.description}".lower()
        score = sum(1 for term in terms if term in haystack)
        if score:
            results.append({"type": "task", "id": task.id, "title": task.title, "score": score, "source": task.source_id})
    drive_results = search_memory(db, user, query, limit=20)
    seen = {(item["type"], item["id"]) for item in results}
    for item in drive_results:
        key = (item["type"], item["id"])
        if key not in seen:
            results.append(item)
            seen.add(key)
    return sorted(results, key=lambda item: item["score"], reverse=True)
