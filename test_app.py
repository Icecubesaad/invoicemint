import os
from atexit import register
from pathlib import Path

_db_file = Path(__file__).with_name(".test-invoices.db")
_db_file.unlink(missing_ok=True)
register(lambda: _db_file.unlink(missing_ok=True))
os.environ["DB_PATH"] = str(_db_file)
from fastapi.testclient import TestClient
from app import app

client = TestClient(app)


def test_invoice_crud_totals_checksum():
    created = client.post("/api/invoices", json={"customer": "Acme", "description": "Design", "amount": 125.35, "due_date": "2026-12-31"})
    assert created.status_code == 201
    invoice_id = created.json()["id"]
    assert client.get(f"/api/invoices/{invoice_id}").json()["amount"] == 125.35
    updated = client.put(f"/api/invoices/{invoice_id}", json={"customer": "Acme Ltd", "description": "Phase two", "amount": 200, "due_date": "2027-01-15"})
    assert updated.status_code == 200 and updated.json()["amount"] == 200
    assert client.get("/api/totals").json() == {"invoice_count": 1, "total": 200}
    checksum = client.get("/api/checksum").json()
    assert len(checksum["checksum"]) == 64 and checksum == client.get("/api/checksum").json()
    assert client.get("/api/invoices").json()[0]["customer"] == "Acme Ltd"
    assert client.delete(f"/api/invoices/{invoice_id}").status_code == 204
    assert client.delete(f"/api/invoices/{invoice_id}").status_code == 404


def test_validation_health_and_html():
    assert client.get("/health").json()["status"] == "ok"
    invalid = client.post("/api/invoices", json={"customer": " ", "description": "x", "amount": -1, "due_date": "bad"})
    assert invalid.status_code == 422
    assert client.get("/").status_code == 200
