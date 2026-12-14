# InvoiceMint

A compact invoice ledger with a Jinja screen and JSON API. It uses SQLite and synthetic demo records only.

## Run locally

```sh
python -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt
uvicorn app:app --reload
```

Open http://localhost:8000. Run tests with `pytest -q`.

## Configuration

`DB_PATH` selects the SQLite file. It defaults to `data/invoices.db` relative to this app; the containing directory is created automatically.

## API

`GET /health`, `GET/POST /api/invoices`, `GET/PUT/DELETE /api/invoices/{id}`, `GET /api/totals`, and deterministic `GET /api/checksum`. Invoice bodies require a nonblank customer and description, a positive amount, and an ISO due date. Missing invoices return 404; invalid data returns 422.

## Packaging note

The source intentionally contains no Dockerfile. A separate temporary Dockerfile can be used for build verification.
