from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.append(str(ROOT / "backend"))

from app.auth.security import hash_password  # noqa: E402
from app.database.base import Base  # noqa: E402
from app.database.session import SessionLocal, engine  # noqa: E402
from app.models import Document, Source, Task, User  # noqa: E402
from app.storage.filesystem import sha256_bytes  # noqa: E402


Base.metadata.create_all(bind=engine)
db = SessionLocal()
email = "demo@lifeflow.example.com"
user = db.query(User).filter(User.email == email).first()
if user is None:
    user = User(email=email, password_hash=hash_password("demo-password"))
    db.add(user)
    db.flush()

source = Source(owner_id=user.id, source_type="MANUAL", original_name="DEMO seed", metadata_json={"demo": True})
db.add(source)
db.flush()

demo_text = "DEMO Certificate. Certificate ID: DEMO-AWS-001 issued by LIFEflow Demo Academy."
storage_dir = ROOT / "backend" / "storage" / user.id / "originals"
storage_dir.mkdir(parents=True, exist_ok=True)
path = storage_dir / "demo-certificate.txt"
path.write_text(demo_text, encoding="utf-8")

doc = Document(
    owner_id=user.id,
    title="DEMO Certificate",
    type="Certificate",
    category="Certificate",
    original_path=str(path),
    mime_type="text/plain",
    ocr_text=demo_text,
    metadata_json={"demo": True, "extracted_fields": {"certificate_id": "DEMO-AWS-001"}},
    confidence=0.95,
    hash=sha256_bytes(demo_text.encode("utf-8")),
    source_id=source.id,
)
task = Task(owner_id=user.id, title="DEMO Project Task", description="Clearly labeled demo task", source_id=source.id, confidence=1.0)
db.add_all([doc, task])
db.commit()
print("Seeded demo data for demo@lifeflow.example.com")
