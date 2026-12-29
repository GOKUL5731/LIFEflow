from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.append(str(ROOT / "backend"))

from app.database.session import SessionLocal  # noqa: E402
from app.models import Document, Source, Task, User  # noqa: E402


db = SessionLocal()
user = db.query(User).filter(User.email == "demo@lifeflow.example.com").first()
if user:
    db.query(Task).filter(Task.owner_id == user.id).delete()
    db.query(Document).filter(Document.owner_id == user.id).delete()
    db.query(Source).filter(Source.owner_id == user.id).delete()
    db.delete(user)
    db.commit()
print("Cleared demo data.")
