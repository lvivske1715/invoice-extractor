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

## Automatic processing

The worker extracts data from every new document (uploaded or received by email) and sends unclear cases to the review queue:

- invoices that fail validation;
- possible duplicates: the same invoice number from the same vendor (matched by tax ID, or by name when there is no tax ID);
- documents without text, such as scanned PDFs.

`docker compose up -d` starts the worker. To run it locally, from `backend/`, use `python -m app.worker`: it checks for new documents every `WORKER_POLL_INTERVAL_S` seconds. With `--once` it processes pending documents and exits.

Failed extractions are not retried automatically; use Extract in the interface.

## Eval

`backend/evals/cases` holds 25 labeled invoices: two PDFs and 23 invoice texts in different languages, layouts, currencies and number formats. Each `name.pdf` or `name.txt` has the expected result in `name.json`.

From `backend/`, `python -m evals` extracts every case with the configured model and prints a report: field accuracy, invoices extracted without mistakes, how many would go to review, tokens, and every mismatch. Options: `--min-accuracy 0.9` fails below 90%, `--report FILE` appends the report to a file.

The Eval workflow in GitHub Actions runs on every change to the prompt, the invoice schema or the cases, and shows the report in the run summary. It needs the `ANTHROPIC_API_KEY` repository secret (or `OPENAI_API_KEY` with the `LLM_PROVIDER=openai` variable); the `LLM_MODEL` and `EVAL_MIN_ACCURACY` variables override the defaults (`claude-haiku-5-5`, 0.9).

## Web interface

With Docker, `docker compose up -d` serves the interface at http://localhost:18080.

For development, run the API as above and then:

```bash
cd frontend
npm install
npm run dev
```

Vite serves the interface at http://localhost:5173 and proxies `/api` to the API at `API_URL` (default `http://localhost:18000`).

The interface lists documents, uploads PDFs and `.eml` files, runs extraction and shows the result, and lets a reviewer approve (as is or with corrections) or reject items in the review queue.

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

cd frontend
npm run lint
npm test
```
