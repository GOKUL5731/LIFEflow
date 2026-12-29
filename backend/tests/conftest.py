import os
import tempfile
from pathlib import Path
import pytest

# TestClient and the main thread must see the same database. Keep all test
# data out of the user's wallet, including when launched from an IDE.
_workspace = tempfile.TemporaryDirectory(prefix="lifeflow-tests-", ignore_cleanup_errors=True)
_root = Path(_workspace.name)
os.environ["DATABASE_URL"] = f"sqlite:///{(_root / 'wallet.db').as_posix()}"
os.environ["STORAGE_ROOT"] = str(_root / "storage")
os.environ["ENCRYPTION_KEY_FILE"] = str(_root / "keys" / "vault.key")
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.database.base import Base
from app.models import *  # noqa: F403  — registers all tables


def pytest_sessionfinish(session, exitstatus):
    from app.database.session import engine
    engine.dispose()
    _workspace.cleanup()


@pytest.fixture()
def db_session():
    """
    Creates a fresh in-memory SQLite database for every test function,
    so tests are fully isolated and never touch the real DB.
    """
    engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False})
    Base.metadata.create_all(bind=engine)
    Session = sessionmaker(bind=engine)
    session = Session()
    try:
        yield session
    finally:
        session.close()
        Base.metadata.drop_all(bind=engine)
