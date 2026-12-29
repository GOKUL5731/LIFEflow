from uuid import uuid4

from fastapi.testclient import TestClient

from app.main import app


client = TestClient(app)


def auth_headers() -> dict[str, str]:
    email = f"{uuid4()}@example.com"
    client.post("/auth/register", json={"email": email, "password": "correct horse battery staple"})
    response = client.post("/auth/login", json={"email": email, "password": "correct horse battery staple"})
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def test_laptop_invoice_text_creates_expense_asset_and_warranty():
    headers = auth_headers()
    response = client.post(
        "/capture/share",
        json={"text": "Laptop invoice paid INR 82000 from Tech Store with 2 year warranty", "source_app": "manual-test"},
        headers=headers,
    )

    body = response.json()
    assert response.status_code == 200
    assert body["intent"] == "PURCHASE"
    assert body["created"] == ["expense", "asset", "warranty"]

    summary = client.get("/expenses/summary", headers=headers).json()
    assets = client.get("/assets", headers=headers).json()
    warranties = client.get("/warranties", headers=headers).json()

    assert summary["total"] == 82000
    assert summary["by_category"]["electronics"] == 82000
    assert assets[0]["name"] == "Laptop"
    assert warranties[0]["duration"] == "24 months"

