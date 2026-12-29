from app.database.session import engine
from sqlalchemy import text

with engine.begin() as conn:
    conn.execute(text("ALTER TABLE obligations ADD COLUMN state VARCHAR"))