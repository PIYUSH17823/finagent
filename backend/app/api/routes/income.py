from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.schemas.ledger import IncomeAllocateRequest, IncomeAllocateResponse
from app.services import ledger_service

router = APIRouter(prefix="/income", tags=["Income"])


@router.post("/allocate", response_model=IncomeAllocateResponse, status_code=status.HTTP_201_CREATED)
def allocate_income(
    payload: IncomeAllocateRequest, db: Session = Depends(get_db)
) -> IncomeAllocateResponse:
    return ledger_service.allocate_income(db, payload)
