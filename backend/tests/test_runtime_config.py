import pytest
from app.config import Settings


def test_production_requires_secret():
    with pytest.raises(ValueError, match="JWT_SECRET"):
        Settings(environment="production", jwt_secret="dev-change-me")
    assert Settings(environment="staging", jwt_secret="x" * 32).environment == "staging"
