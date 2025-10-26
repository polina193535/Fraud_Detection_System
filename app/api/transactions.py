"""
API для работы с транзакциями
"""
from fastapi import APIRouter, Depends, Request
from app.db.db import get_db
from app.schemas import TransactionIn, TransactionOut
from app.core.dependencies import get_correlation_id
from app.services.transaction_service import create_transaction

router = APIRouter(prefix="/transactions", tags=["transactions"])


@router.post("", response_model=TransactionOut, status_code=202)
def create_transaction_endpoint(
    payload: TransactionIn, 
    request: Request, 
    db=Depends(get_db)
):
    """Создать новую транзакцию для проверки"""
    correlation_id = get_correlation_id(request)
    return create_transaction(payload, correlation_id, db)
