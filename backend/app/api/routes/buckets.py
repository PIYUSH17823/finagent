from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.schemas.ledger import BucketCreate, BucketOut, BucketUpdate, TransferRequest
from app.services import ledger_service

router = APIRouter(prefix="/buckets", tags=["Buckets"])


@router.get("", response_model=list[BucketOut])
def get_buckets(db: Session = Depends(get_db)) -> list[BucketOut]:
    buckets = ledger_service.list_buckets(db)
    return [ledger_service.to_bucket_out(b) for b in buckets]


@router.post("", response_model=BucketOut, status_code=status.HTTP_201_CREATED)
def create_bucket(payload: BucketCreate, db: Session = Depends(get_db)) -> BucketOut:
    bucket = ledger_service.create_bucket(db, payload)
    return ledger_service.to_bucket_out(bucket)


@router.patch("/{bucket_id}", response_model=BucketOut)
def update_bucket(
    bucket_id: str, payload: BucketUpdate, db: Session = Depends(get_db)
) -> BucketOut:
    bucket = ledger_service.update_bucket(db, bucket_id, payload)
    return ledger_service.to_bucket_out(bucket)


@router.post("/transfer", response_model=list[BucketOut])
def transfer_between_buckets(
    payload: TransferRequest, db: Session = Depends(get_db)
) -> list[BucketOut]:
    return ledger_service.transfer_between_buckets(db, payload)
