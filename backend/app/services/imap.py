import imaplib
import logging
from collections.abc import Iterator
from contextlib import contextmanager

from sqlalchemy.orm import Session

from app.config import settings
from app.services.mail import ingest_email

log = logging.getLogger(__name__)


class MailboxError(Exception):
    pass


class MailboxConfigError(MailboxError):
    pass


def _ok(response: tuple[str, list]) -> list:
    result, data = response
    if result != "OK":
        raise MailboxError(f"IMAP command failed: {result} {data!r}")
    return data


@contextmanager
def open_mailbox() -> Iterator[imaplib.IMAP4]:
    if not settings.imap_host:
        raise MailboxConfigError("IMAP_HOST is not set")
    imap_class = imaplib.IMAP4_SSL if settings.imap_ssl else imaplib.IMAP4
    connection = imap_class(settings.imap_host, settings.imap_port, timeout=settings.imap_timeout_s)
    with connection as imap:
        _ok(imap.login(settings.imap_user, settings.imap_password))
        _ok(imap.select(settings.imap_folder))
        yield imap


def _fetch(imap: imaplib.IMAP4, uid: bytes) -> bytes | None:
    data = _ok(imap.uid("FETCH", uid, "(BODY.PEEK[])"))
    return data[0][1] if data and isinstance(data[0], tuple) else None


def _ingest(session: Session, uid: bytes, raw: bytes) -> bool:
    if len(raw) > settings.max_email_mb * 1024 * 1024:
        log.warning("message %s is larger than %s MB, skipped", uid, settings.max_email_mb)
        return True
    try:
        result = ingest_email(session, raw)
    except Exception:
        session.rollback()
        log.exception("message %s could not be ingested, will retry", uid)
        return False
    log.info("message %s from %s: %d document(s)", uid, result.sender, len(result.documents))
    for skipped in result.skipped:
        log.warning("message %s: %s skipped: %s", uid, skipped.filename, skipped.reason)
    return True


def poll_mailbox(session: Session, imap: imaplib.IMAP4) -> int:
    [uids] = _ok(imap.uid("SEARCH", None, "UNSEEN"))
    handled = 0
    for uid in uids.split():
        raw = _fetch(imap, uid)
        if raw is None:
            log.warning("message %s disappeared before it was fetched", uid)
        elif _ingest(session, uid, raw):
            _ok(imap.uid("STORE", uid, "+FLAGS", "(\\Seen)"))
            handled += 1
    return handled
