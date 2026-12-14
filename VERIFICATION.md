# Independent verification

1. Install `requirements.txt` in a clean Python environment and run `pytest -q`.
2. Start `uvicorn app:app --host 0.0.0.0 --port 8000` with `DB_PATH=/tmp/invoices.db`.
3. Confirm `GET /health` returns `status: ok`.
4. Create an invoice, read it by ID, update it, confirm `/api/totals`, and compare repeated `/api/checksum` responses. Delete it and confirm a second delete returns 404.
5. Open `/`, submit a valid invoice, restart with the same `DB_PATH`, and confirm the invoice remains.
6. For container verification, supply a temporary Dockerfile outside this app directory.
