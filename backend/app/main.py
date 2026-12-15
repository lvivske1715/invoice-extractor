from fastapi import FastAPI

from app.api import documents, emails, extractions, health, review


def create_app() -> FastAPI:
    app = FastAPI(title="invoice-extractor")
    app.include_router(health.router)
    app.include_router(documents.router)
    app.include_router(emails.router)
    app.include_router(extractions.router)
    app.include_router(review.router)
    return app


app = create_app()
