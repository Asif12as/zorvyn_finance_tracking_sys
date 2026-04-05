import os

os.environ.setdefault("DATABASE_URL", "sqlite:///./test_finance.db")
os.environ.setdefault("JWT_SECRET_KEY", "test-secret")

from fastapi.testclient import TestClient

from app.database.base import Base
from app.database.session import engine
from app.main import create_app


def _auth_headers(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def _register(client: TestClient, *, name: str, email: str, password: str) -> dict:
    res = client.post("/auth/register", json={"name": name, "email": email, "password": password})
    assert res.status_code == 201, res.text
    return res.json()


def _login(client: TestClient, *, email: str, password: str) -> str:
    res = client.post("/auth/login", json={"email": email, "password": password})
    assert res.status_code == 200, res.text
    return res.json()["access_token"]


def test_core_flows() -> None:
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)

    app = create_app()
    client = TestClient(app)

    admin_user = _register(
        client, name="Admin", email="admin@example.com", password="Password123!"
    )
    assert admin_user["role"] == "Admin"
    admin_token = _login(client, email="admin@example.com", password="Password123!")

    viewer_user = client.post(
        "/users",
        json={
            "name": "Viewer",
            "email": "viewer@example.com",
            "password": "Password123!",
            "role": "Viewer",
        },
        headers=_auth_headers(admin_token),
    )
    assert viewer_user.status_code == 201, viewer_user.text
    viewer_id = viewer_user.json()["id"]

    analyst_user = client.post(
        "/users",
        json={
            "name": "Analyst",
            "email": "analyst@example.com",
            "password": "Password123!",
            "role": "Analyst",
        },
        headers=_auth_headers(admin_token),
    )
    assert analyst_user.status_code == 201, analyst_user.text
    analyst_id = analyst_user.json()["id"]

    tx_payloads = [
        {
            "amount": 500.0,
            "type": "income",
            "category": "Salary",
            "date": "2026-01-10T10:00:00",
            "notes": "Admin income",
        },
        {
            "amount": 100.0,
            "type": "expense",
            "category": "Rent",
            "date": "2026-01-11T10:00:00",
            "notes": "Admin expense",
        },
        {
            "amount": 1000.0,
            "type": "income",
            "category": "Salary",
            "date": "2026-01-12T10:00:00",
            "notes": "Viewer income",
            "user_id": viewer_id,
        },
        {
            "amount": 200.0,
            "type": "expense",
            "category": "Food",
            "date": "2026-01-13T10:00:00",
            "notes": "Analyst expense",
            "user_id": analyst_id,
        },
    ]
    for p in tx_payloads:
        res = client.post("/transactions", json=p, headers=_auth_headers(admin_token))
        assert res.status_code == 201, res.text

    res = client.get("/analytics/summary", headers=_auth_headers(admin_token))
    assert res.status_code == 200, res.text
    summary = res.json()
    assert summary["total_income"] == 1500.0
    assert summary["total_expense"] == 300.0
    assert summary["balance"] == 1200.0
    assert len(summary["recent_transactions"]) == 4

    viewer_token = _login(client, email="viewer@example.com", password="Password123!")
    res = client.get("/transactions", headers=_auth_headers(viewer_token))
    assert res.status_code == 200, res.text
    assert res.json()["total"] == 1

    res = client.get("/transactions?category=Food", headers=_auth_headers(viewer_token))
    assert res.status_code == 403, res.text

    analyst_token = _login(client, email="analyst@example.com", password="Password123!")
    res = client.get("/transactions?type=expense", headers=_auth_headers(analyst_token))
    assert res.status_code == 200, res.text
    assert res.json()["total"] == 1

    res = client.get(
        "/analytics/category-breakdown?type=expense", headers=_auth_headers(analyst_token)
    )
    assert res.status_code == 200, res.text
    assert res.json()[0]["category"] == "Food"


def test_admin_users_requires_auth() -> None:
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)

    app = create_app()
    client = TestClient(app)

    res = client.get("/users")
    assert res.status_code == 401
