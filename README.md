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

## Email ingestion

PDF attachments of incoming emails become documents with `source = email` and the sender's address.

- `POST /emails` takes a raw email file (`.eml`) and stores its PDF attachments.
- The mail poller reads unseen messages from an IMAP mailbox, stores their PDF attachments and marks the messages as seen. Set `IMAP_HOST`, `IMAP_USER`, `IMAP_PASSWORD` (and optionally `IMAP_FOLDER`) in `.env`, then run:

```bash
docker compose --profile mail up -d
# or once, from backend/
python -m app.mail_poller --once
```

Use a dedicated mailbox: every unseen message in the folder is processed. For Gmail, enable IMAP and use an app password.

## Tests

```bash
cd backend
ruff check .
pytest
```
