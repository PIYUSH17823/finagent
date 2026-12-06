from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import get_current_user
from app.models.user import User
from app.schemas.ledger import IncomeAllocateRequest, IncomeAllocateResponse
from app.services import ledger_service

router = APIRouter(prefix="/income", tags=["Income"])


@router.post("/allocate", response_model=IncomeAllocateResponse, status_code=status.HTTP_201_CREATED)
def allocate_income(
    payload: IncomeAllocateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> IncomeAllocateResponse:
    return ledger_service.allocate_income(db, payload, current_user.id)
