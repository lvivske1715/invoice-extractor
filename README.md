# invoice-extractor

Extracts structured data from invoices received by email or uploaded as PDF files. A language model reads each invoice and returns the fields as structured output, the code checks dates, amounts and IDs, and every unclear case goes to a manual review queue with the reason. A labeled eval set measures extraction accuracy in CI on every prompt change.

![Documents](docs/images/documents.png)

## Features

- **Input**: PDF upload, `.eml` upload and an IMAP mailbox poller; PDF attachments of emails become documents.
- **Extraction**: Claude or OpenAI with a strict JSON schema (structured output); the prompt has a version stored with every run.
- **Validation in code**: required fields, ISO 4217 currency, due date after invoice date, `quantity × unit_price = amount`, line items sum to the subtotal, `subtotal + tax = total`.
- **Review queue**: invalid invoices, possible duplicates and documents without text wait for a reviewer, who approves them (as is or corrected) or rejects them.
- **Duplicate protection**: the same file is stored once (SHA-256); the same invoice number from the same vendor (by tax ID, or by name) is flagged.
- **Retries**: timeouts, rate limits and server errors are retried with exponential backoff (`LLM_MAX_ATTEMPTS`).
- **Run log**: every extraction attempt is saved with provider, model, prompt version, status, attempts, tokens, latency and error.
- **Automatic processing**: a worker extracts new documents in the background; several workers can run in parallel.
- **Eval**: 25 labeled invoices and an accuracy report, run by GitHub Actions on every prompt change.

## How it works

```mermaid
flowchart LR
    A[Email / IMAP] --> C[Document]
    B[PDF upload] --> C
    C -->|text from PDF| D[Worker]
    D -->|structured output| E[LLM]
    E --> F{Validation and<br/>duplicate check}
    F -->|ok| G[Extracted]
    F -->|issues| H[Review queue]
    C -->|no text| H
    H -->|approve| I[Approved]
    H -->|reject| J[Rejected]
```

1. A document is stored once per file hash, and its text is extracted from the PDF.
2. The worker sends the text to the model with the invoice JSON schema; failed calls are retried, and each call is logged as a run.
3. The result is validated and checked for duplicates. A clean invoice becomes `extracted`; otherwise a review item is opened with the list of issues.
4. A reviewer sees the document text next to the extracted invoice and approves it, corrects it or rejects it.

## Screenshots

Extracted invoice with its runs (model, attempts, tokens, latency):

![Document](docs/images/document.png)

Review queue with the reason for each item:

![Review queue](docs/images/review-queue.png)

Review of an invalid invoice: document text on the left, editable invoice on the right:

![Review item](docs/images/review-item.png)

## Eval results

`claude-haiku-5-5`, prompt `invoice-v1`, 25 invoices in 10 languages:

| Metric | Result |
| --- | --- |
| Field accuracy | 99.0% |
| Invoices without mistakes | 22 / 25 |
| Failed extractions | 0 |
| Tokens per run | ~45k in / ~10k out |

Full report with every mismatch: [backend/evals/REPORT.md](backend/evals/REPORT.md). The same report in the GitHub Actions run summary:

![Eval summary](docs/images/eval-summary.png)

## Stack

- Backend: Python 3.12, FastAPI, SQLAlchemy 2, Alembic, PostgreSQL 16, pypdf
- LLM: Claude API (Anthropic SDK) or OpenAI API
- Frontend: React 19, TypeScript, Vite
- Infrastructure: Docker Compose, nginx, GitHub Actions

## Quick start

Requires Docker and an Anthropic (or OpenAI) API key.

```bash
cp .env.example .env
```

Set the key in `.env`:

```bash
LLM_PROVIDER=anthropic
LLM_MODEL=claude-haiku-5-5
ANTHROPIC_API_KEY=your-key
```

For OpenAI, set `LLM_PROVIDER=openai`, `LLM_MODEL=gpt-4o-mini` and `OPENAI_API_KEY`.

```bash
docker compose up -d
```

- Interface: http://localhost:18080
- API documentation (Swagger): http://localhost:18000/docs

Upload a PDF or an `.eml` file in the interface; the worker extracts it within a few seconds.

## Local development

Backend:

```bash
docker compose up -d db
cd backend
python -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
alembic upgrade head
uvicorn app.main:app --reload --port 18000
```

Worker, in another terminal from `backend/`:

```bash
python -m app.worker
```

It checks for new documents every `WORKER_POLL_INTERVAL_S` seconds; `--once` processes pending documents and exits. Failed extractions are not retried automatically; use Extract again in the interface.

Frontend:

```bash
cd frontend
npm install
npm run dev
```

Vite serves the interface at http://localhost:5173 and proxies `/api` to `API_URL` (default `http://localhost:18000`).

## Email ingestion

- `POST /emails` takes a raw email (`.eml`) and stores its PDF attachments with the sender's address.
- The mail poller reads unseen messages from an IMAP mailbox, stores their PDF attachments and marks the messages as seen. Set `IMAP_HOST`, `IMAP_USER`, `IMAP_PASSWORD` and optionally `IMAP_FOLDER` in `.env`, then run `docker compose --profile mail up -d`, or `python -m app.mail_poller --once` from `backend/`.

Use a dedicated mailbox: every unseen message in the folder is processed. For Gmail, enable IMAP and use an app password.

## API

| Method | Path | Description |
| --- | --- | --- |
| `POST` | `/documents` | Upload a PDF |
| `GET` | `/documents` | List documents |
| `GET` | `/documents/{id}` | Document with its text |
| `POST` | `/documents/{id}/extract` | Extract now (also used to retry) |
| `GET` | `/documents/{id}/extractions` | Extraction results |
| `GET` | `/documents/{id}/runs` | Run log |
| `POST` | `/emails` | Upload an `.eml` file |
| `GET` | `/review-items` | Review queue, filtered by status and document |
| `GET` | `/review-items/{id}` | Review item with document and extraction |
| `POST` | `/review-items/{id}/approve` | Approve, optionally with a corrected invoice |
| `POST` | `/review-items/{id}/reject` | Reject |
| `GET` | `/health` | Health check |

## Eval

`backend/evals/cases` holds 25 labeled invoices: two PDFs and 23 invoice texts in Ukrainian, English, German, Polish, French, Spanish, Italian, Czech, Dutch and Japanese, with different currencies, number formats and layouts (broken columns, two pages, missing invoice number, no tax, discounts, prices including VAT, an invoice in an email body). Each `name.pdf` or `name.txt` has the expected result in `name.json`.

From `backend/`:

```bash
python -m evals
python -m evals --min-accuracy 0.9 --report evals/REPORT.md
```

The report shows accuracy per field, invoices extracted without mistakes, how many would go to review, tokens, and every mismatch. Strings are compared ignoring case, spaces and punctuation; amounts are compared as numbers.

The Eval workflow in GitHub Actions runs on every change to the prompt (`llm.py`), the invoice schema (`invoice.py`) or the cases, shows the report in the run summary and fails below 90%. It needs the `ANTHROPIC_API_KEY` repository secret (or `OPENAI_API_KEY` with the `LLM_PROVIDER=openai` variable); the `LLM_MODEL` and `EVAL_MIN_ACCURACY` variables override the defaults (`claude-haiku-5-5`, 0.9).

## Configuration

All settings are read from `.env`; see `.env.example`.

| Variable | In `.env.example` | Description |
| --- | --- | --- |
| `LLM_PROVIDER`, `LLM_MODEL` | `anthropic`, `claude-haiku-5-5` | Model used for extraction |
| `ANTHROPIC_API_KEY`, `OPENAI_API_KEY` | | API key of the provider |
| `LLM_MAX_ATTEMPTS`, `LLM_RETRY_DELAY_S` | `3`, `1` | Retries and first backoff delay |
| `LLM_TIMEOUT_S` | `60` | Timeout of one model call |
| `LLM_MAX_INPUT_CHARS` | `50000` | Longer documents go to review |
| `MAX_UPLOAD_MB`, `MAX_EMAIL_MB` | `20`, `40` | Upload limits |
| `WORKER_POLL_INTERVAL_S` | `5` | How often the worker checks for new documents |
| `IMAP_*` | | Mailbox for the mail poller |
| `API_PORT`, `WEB_PORT`, `POSTGRES_PORT` | `18000`, `18080`, `55432` | Ports on the host |

## Project structure

```text
backend/
  app/
    api/          HTTP endpoints
    services/     extraction, LLM clients, validation, duplicates, review, email, PDF
    worker.py     background extraction
    mail_poller.py
  alembic/        database migrations
  evals/          eval cases, scoring and report
  tests/
frontend/
  src/pages/      documents, document, review queue, review item
docs/images/      screenshots
```

## Tests

```bash
cd backend
ruff check .
ruff format --check .
pytest

cd frontend
npm run lint
npm run typecheck
npm test
```

The CI workflow runs these checks, applies and reverts the migrations, checks that the models match them and builds both Docker images.

## Notes

The application is meant for local or internal use and has no authentication; put it behind an authenticating proxy before exposing it to the internet.
