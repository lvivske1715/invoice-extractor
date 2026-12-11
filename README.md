# invoice-extractor

Extracts structured data from invoices received by email or as PDF files, validates it and sends unclear cases to a manual review queue.

## Stack

Python, FastAPI, PostgreSQL, SQLAlchemy, Alembic, React

## Run locally

```bash
cp .env.example .env
docker compose up -d db
cd backend
python -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
alembic upgrade head
uvicorn app.main:app --reload --port 18000
```

## Tests

```bash
cd backend
ruff check .
pytest
```
