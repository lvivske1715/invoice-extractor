from fastapi import FastAPI

from app.api import documents, health


def create_app() -> FastAPI:
    app = FastAPI(title="invoice-extractor")
    app.include_router(health.router)
    app.include_router(documents.router)
    return app


app = create_app()
