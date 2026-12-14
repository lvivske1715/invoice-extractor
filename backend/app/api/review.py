from typing import Annotated

from fastapi import APIRouter, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import SessionDep
from app.models import ReviewItem, ReviewStatus
from app.schemas import ApproveRequest, RejectRequest, ReviewItemDetail, ReviewItemOut
from app.services.review import (
    InvalidCorrectionError,
    ReviewItemClosedError,
    approve,
    reject,
)

router = APIRouter(prefix="/review-items", tags=["review"])


def get_item_or_404(session: Session, item_id: int, *, lock: bool = False) -> ReviewItem:
    item = session.get(ReviewItem, item_id, with_for_update=lock)
    if item is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "review item not found")
    return item


@router.get("", response_model=list[ReviewItemOut])
def list_review_items(
    session: SessionDep,
    status_: Annotated[ReviewStatus | None, Query(alias="status")] = ReviewStatus.OPEN,
    document_id: int | None = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> list[ReviewItem]:
    query = select(ReviewItem).order_by(ReviewItem.id).limit(limit).offset(offset)
    if status_ is not None:
        query = query.where(ReviewItem.status == status_)
    if document_id is not None:
        query = query.where(ReviewItem.document_id == document_id)
    return list(session.scalars(query))


@router.get("/{item_id}", response_model=ReviewItemDetail)
def get_review_item(item_id: int, session: SessionDep) -> ReviewItem:
    return get_item_or_404(session, item_id)


@router.post("/{item_id}/approve", response_model=ReviewItemOut)
def approve_review_item(
    item_id: int, session: SessionDep, body: ApproveRequest | None = None
) -> ReviewItem:
    body = body or ApproveRequest()
    item = get_item_or_404(session, item_id, lock=True)
    try:
        return approve(session, item, body.invoice, body.note)
    except ReviewItemClosedError as exc:
        raise HTTPException(status.HTTP_409_CONFLICT, str(exc)) from exc
    except InvalidCorrectionError as exc:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT,
            {"message": "corrected invoice is not valid", "issues": exc.issues},
        ) from exc


@router.post("/{item_id}/reject", response_model=ReviewItemOut)
def reject_review_item(
    item_id: int, session: SessionDep, body: RejectRequest | None = None
) -> ReviewItem:
    body = body or RejectRequest()
    item = get_item_or_404(session, item_id, lock=True)
    try:
        return reject(session, item, body.note)
    except ReviewItemClosedError as exc:
        raise HTTPException(status.HTTP_409_CONFLICT, str(exc)) from exc
