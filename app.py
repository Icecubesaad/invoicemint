import hashlib
import json
import os
import sqlite3
from contextlib import closing
from datetime import date
from decimal import Decimal
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel, Field, field_validator

BASE = Path(__file__).resolve().parent
DB_PATH = Path(os.getenv("DB_PATH", "data/invoices.db"))
if not DB_PATH.is_absolute():
    DB_PATH = BASE / DB_PATH
DB_PATH.parent.mkdir(parents=True, exist_ok=True)
app = FastAPI(title="InvoiceMint", version="1.0.0")
templates = Jinja2Templates(directory=str(BASE / "templates"))


def connect():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    with closing(connect()) as db:
        db.execute("CREATE TABLE IF NOT EXISTS invoices (id INTEGER PRIMARY KEY, customer TEXT NOT NULL, description TEXT NOT NULL, amount_cents INTEGER NOT NULL CHECK(amount_cents > 0), due_date TEXT NOT NULL, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP)")
        db.commit()


init_db()


class InvoiceInput(BaseModel):
    customer: str = Field(min_length=1, max_length=120)
    description: str = Field(min_length=1, max_length=240)
    amount: float = Field(gt=0, le=10000000)
    due_date: date

    @field_validator("customer", "description")
    @classmethod
    def trim_required(cls, value):
        value = value.strip()
        if not value:
            raise ValueError("must not be blank")
        return value


def serialize(row):
    result = dict(row)
    result["amount"] = result.pop("amount_cents") / 100
    return result


def find_invoice(invoice_id):
    with closing(connect()) as db:
        row = db.execute("SELECT * FROM invoices WHERE id = ?", (invoice_id,)).fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail=f"Invoice {invoice_id} was not found")
    return serialize(row)


@app.get("/health")
def health():
    with closing(connect()) as db:
        db.execute("SELECT 1")
    return {"status": "ok", "service": "InvoiceMint"}


@app.get("/api/invoices")
def list_invoices():
    with closing(connect()) as db:
        rows = db.execute("SELECT * FROM invoices ORDER BY id").fetchall()
    return [serialize(row) for row in rows]


@app.post("/api/invoices", status_code=201)
def create_invoice(payload: InvoiceInput):
    cents = int((Decimal(str(payload.amount)) * 100).quantize(Decimal("1")))
    with closing(connect()) as db:
        cursor = db.execute("INSERT INTO invoices(customer, description, amount_cents, due_date) VALUES (?, ?, ?, ?)", (payload.customer, payload.description, cents, payload.due_date.isoformat()))
        db.commit()
        row = db.execute("SELECT * FROM invoices WHERE id = ?", (cursor.lastrowid,)).fetchone()
    return serialize(row)


@app.get("/api/invoices/{invoice_id}")
def read_invoice(invoice_id: int):
    return find_invoice(invoice_id)


@app.put("/api/invoices/{invoice_id}")
def update_invoice(invoice_id: int, payload: InvoiceInput):
    cents = int((Decimal(str(payload.amount)) * 100).quantize(Decimal("1")))
    with closing(connect()) as db:
        cursor = db.execute("UPDATE invoices SET customer=?, description=?, amount_cents=?, due_date=? WHERE id=?", (payload.customer, payload.description, cents, payload.due_date.isoformat(), invoice_id))
        if cursor.rowcount == 0:
            raise HTTPException(status_code=404, detail=f"Invoice {invoice_id} was not found")
        db.commit()
        row = db.execute("SELECT * FROM invoices WHERE id = ?", (invoice_id,)).fetchone()
    return serialize(row)


@app.delete("/api/invoices/{invoice_id}", status_code=204)
def delete_invoice(invoice_id: int):
    with closing(connect()) as db:
        cursor = db.execute("DELETE FROM invoices WHERE id = ?", (invoice_id,))
        if cursor.rowcount == 0:
            raise HTTPException(status_code=404, detail=f"Invoice {invoice_id} was not found")
        db.commit()


@app.get("/api/totals")
def totals():
    with closing(connect()) as db:
        row = db.execute("SELECT COUNT(*) AS count, COALESCE(SUM(amount_cents), 0) AS cents FROM invoices").fetchone()
    return {"invoice_count": row["count"], "total": row["cents"] / 100}


@app.get("/api/checksum")
def checksum():
    rows = list_invoices()
    canonical = json.dumps(rows, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return {"algorithm": "sha256", "checksum": hashlib.sha256(canonical.encode()).hexdigest(), "invoice_count": len(rows)}


@app.get("/", response_class=HTMLResponse)
def home(request: Request):
    return templates.TemplateResponse(request=request, name="index.html", context={"invoices": list_invoices(), "totals": totals()})


@app.post("/invoices")
async def create_from_form(request: Request):
    form = await request.form()
    try:
        payload = InvoiceInput(customer=form.get("customer", ""), description=form.get("description", ""), amount=float(form.get("amount", "")), due_date=form.get("due_date", ""))
    except (ValueError, TypeError) as exc:
        raise HTTPException(status_code=422, detail=f"Invalid invoice: {exc}") from exc
    create_invoice(payload)
    return RedirectResponse(url="/", status_code=303)
