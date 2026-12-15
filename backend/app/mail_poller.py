import argparse
import imaplib
import logging
import time

from app.config import settings
from app.db import SessionLocal
from app.services.imap import MailboxConfigError, MailboxError, open_mailbox, poll_mailbox

log = logging.getLogger("app.mail_poller")


def poll_once() -> int:
    with open_mailbox() as imap, SessionLocal() as session:
        return poll_mailbox(session, imap)


def main() -> None:
    parser = argparse.ArgumentParser(description="Ingest invoice PDFs from an IMAP mailbox.")
    parser.add_argument("--once", action="store_true", help="poll one time and exit")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")

    while True:
        try:
            processed = poll_once()
        except MailboxConfigError as exc:
            raise SystemExit(f"mail poller is not configured: {exc}") from exc
        except (OSError, imaplib.IMAP4.error, MailboxError) as exc:
            log.error("mailbox poll failed: %s", exc)
            if args.once:
                raise SystemExit(1) from exc
        else:
            log.info("poll finished, %d message(s) processed", processed)
        if args.once:
            return
        time.sleep(settings.imap_poll_interval_s)


if __name__ == "__main__":
    main()
