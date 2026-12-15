import argparse
import logging
import time

from sqlalchemy.exc import SQLAlchemyError

from app.config import settings
from app.db import SessionLocal
from app.services.llm import LLMConfigError, get_llm_client
from app.services.processing import process_pending

log = logging.getLogger("app.worker")


def main() -> None:
    parser = argparse.ArgumentParser(description="Extract data from received documents.")
    parser.add_argument("--once", action="store_true", help="process pending documents and exit")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    logging.getLogger("httpx").setLevel(logging.WARNING)

    try:
        client = get_llm_client()
    except LLMConfigError as exc:
        raise SystemExit(f"worker is not configured: {exc}") from exc

    try:
        while True:
            try:
                with SessionLocal() as session:
                    processed = process_pending(session, client)
            except SQLAlchemyError as exc:
                log.error("processing failed: %s", exc)
                processed = 0
            if args.once:
                return
            if not processed:
                time.sleep(settings.worker_poll_interval_s)
    finally:
        client.close()


if __name__ == "__main__":
    main()
