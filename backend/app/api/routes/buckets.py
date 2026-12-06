from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import get_current_user
from app.models.user import User
from app.schemas.ledger import BucketCreate, BucketOut, BucketUpdate, TransferRequest
from app.services import ledger_service

router = APIRouter(prefix="/buckets", tags=["Buckets"])


@router.get("", response_model=list[BucketOut])
def get_buckets(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[BucketOut]:
    buckets = ledger_service.list_buckets(db, current_user.id)
    return [ledger_service.to_bucket_out(b) for b in buckets]


@router.post("", response_model=BucketOut, status_code=status.HTTP_201_CREATED)
def create_bucket(
    payload: BucketCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> BucketOut:
    bucket = ledger_service.create_bucket(db, payload, current_user.id)
    return ledger_service.to_bucket_out(bucket)


@router.patch("/{bucket_id}", response_model=BucketOut)
def update_bucket(
    bucket_id: str,
    payload: BucketUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> BucketOut:
    bucket = ledger_service.update_bucket(db, bucket_id, payload, current_user.id)
    return ledger_service.to_bucket_out(bucket)


@router.delete("/{bucket_id}")
def delete_bucket(
    bucket_id: str,
    transfer_to_bucket_id: str | None = Query(default=None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> dict:
    return ledger_service.delete_bucket(
        db,
        bucket_id=bucket_id,
        user_id=current_user.id,
        transfer_to_bucket_id=transfer_to_bucket_id,
    )


@router.post("/transfer", response_model=list[BucketOut])
def transfer_between_buckets(
    payload: TransferRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[BucketOut]:
    return ledger_service.transfer_between_buckets(db, payload, current_user.id)
