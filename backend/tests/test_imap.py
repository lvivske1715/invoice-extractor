from pathlib import Path

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import settings
from app.models import Document
from app.services import imap as imap_service
from app.services.imap import MailboxConfigError, MailboxError, open_mailbox, poll_mailbox
from app.services.mail import EmailIngestResult
from tests.conftest import make_pdf
from tests.test_emails import PDF, make_email


class FakeIMAP:
    def __init__(self, messages: dict[bytes, bytes]) -> None:
        self.messages = messages
        self.seen: set[bytes] = set()

    def uid(self, command: str, *args: object) -> tuple[str, list]:
        if command == "SEARCH":
            unseen = [uid for uid in self.messages if uid not in self.seen]
            return "OK", [b" ".join(unseen)]
        uid = args[0]
        assert isinstance(uid, bytes)
        if command == "FETCH":
            raw = self.messages[uid]
            return "OK", [(b"%s (UID %s BODY[] {%d}" % (uid, uid, len(raw)), raw), b")"]
        if command == "STORE":
            assert args[1:] == ("+FLAGS", "(\\Seen)")
            self.seen.add(uid)
            return "OK", [b""]
        raise AssertionError(command)


def documents_from(session: Session, sender: str) -> list[Document]:
    return list(session.scalars(select(Document).where(Document.sender == sender)))


def test_poll_ingests_unseen_messages(session: Session, storage_dir: Path) -> None:
    imap = FakeIMAP(
        {
            b"1": make_email(("m1.pdf", make_pdf("Invoice M-1"), PDF), sender="a@imap.test"),
            b"2": make_email(sender="a@imap.test"),
        }
    )

    assert poll_mailbox(session, imap) == 2

    assert imap.seen == {b"1", b"2"}
    [document] = documents_from(session, "a@imap.test")
    assert (document.filename, document.source) == ("m1.pdf", "email")
    assert poll_mailbox(session, imap) == 0


def test_failed_message_stays_unseen(
    session: Session, storage_dir: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    bad = make_email(("m2.pdf", make_pdf("Invoice M-2"), PDF), sender="b@imap.test")
    good = make_email(("m3.pdf", make_pdf("Invoice M-3"), PDF), sender="b@imap.test")
    ingest = imap_service.ingest_email

    def flaky_ingest(session: Session, raw: bytes) -> EmailIngestResult:
        if raw == bad:
            raise RuntimeError("disk full")
        return ingest(session, raw)

    monkeypatch.setattr(imap_service, "ingest_email", flaky_ingest)
    imap = FakeIMAP({b"1": bad, b"2": good})

    assert poll_mailbox(session, imap) == 1

    assert imap.seen == {b"2"}
    assert [d.filename for d in documents_from(session, "b@imap.test")] == ["m3.pdf"]


def test_too_large_message_is_marked_seen_without_ingesting(
    session: Session, storage_dir: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(settings, "max_email_mb", 0)
    imap = FakeIMAP({b"7": make_email(("m4.pdf", make_pdf("M-4"), PDF), sender="c@imap.test")})

    assert poll_mailbox(session, imap) == 1

    assert imap.seen == {b"7"}
    assert documents_from(session, "c@imap.test") == []


def test_message_deleted_before_fetch_is_ignored(session: Session) -> None:
    class EmptyFetchIMAP(FakeIMAP):
        def uid(self, command: str, *args: object) -> tuple[str, list]:
            if command == "FETCH":
                return "OK", [None]
            return super().uid(command, *args)

    imap = EmptyFetchIMAP({b"9": b""})

    assert poll_mailbox(session, imap) == 0
    assert imap.seen == set()


def test_failed_search_raises(session: Session) -> None:
    class BrokenIMAP:
        def uid(self, command: str, *args: object) -> tuple[str, list]:
            return "NO", [b"mailbox unavailable"]

    with pytest.raises(MailboxError):
        poll_mailbox(session, BrokenIMAP())


def test_open_mailbox_requires_host(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "imap_host", "")
    with pytest.raises(MailboxConfigError), open_mailbox():
        pass
