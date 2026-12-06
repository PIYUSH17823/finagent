from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import get_current_user
from app.models.user import User
from app.schemas.ledger import CashLotOut, CashReceiveRequest
from app.services import cash_service

router = APIRouter(prefix="/cash", tags=["Cash Lots"])


@router.get("/lots", response_model=list[CashLotOut])
def list_cash_lots(
    include_empty: bool = Query(default=True),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[CashLotOut]:
    return cash_service.list_cash_lots(db, current_user.id, include_empty=include_empty)


@router.post("/receive", response_model=CashLotOut, status_code=status.HTTP_201_CREATED)
def receive_cash(
    payload: CashReceiveRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> CashLotOut:
    return cash_service.receive_cash(db, payload, current_user.id)
