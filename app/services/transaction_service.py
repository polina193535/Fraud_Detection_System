"""
Сервис для работы с транзакциями
"""
import uuid
from datetime import datetime, timezone
from fastapi import HTTPException
from sqlalchemy import select

from app.db.models import Transaction as TxModel
from app.core.config import task_queue
from app.metrics import TX_RECEIVED


def create_transaction(payload, correlation_id: str, db):
    """Создать транзакцию и поставить в очередь на обработку"""
    # Инкрементируем метрику при каждом приеме транзакции
    TX_RECEIVED.inc()

    now = datetime.now(timezone.utc)
    
    # Проверка timestamp
    if not payload.timestamp:
        transaction_time = now
    else:
        if payload.timestamp > now:
            raise HTTPException(
                status_code=400, 
                detail="timestamp must not be in the future"
            )
        transaction_time = payload.timestamp

    # idempotency: external_id uniqueness
    if getattr(payload, "external_id", None):
        existing = db.execute(
            select(TxModel).where(TxModel.external_id == payload.external_id)
        ).scalar_one_or_none()
        if existing:
            raise HTTPException(
                status_code=409, 
                detail="Duplicate external_id"
            )

    # create DB record
    tx = TxModel(
        correlation_id=correlation_id,
        external_id=getattr(payload, "external_id", None),
        amount=payload.amount,
        currency=payload.currency,
        from_account=payload.from_account,
        to_account=payload.to_account,
        type=payload.type,
        timestamp=transaction_time,
    )
    db.add(tx)
    db.commit()
    db.refresh(tx)

    # enqueue: worker will receive (tx_id, correlation_id)
    job = task_queue.enqueue(
        "app.tasks.process_transaction", 
        tx.id, 
        correlation_id, 
        job_timeout=300
    )

    return {
        "transaction_id": tx.id,
        "correlation_id": correlation_id,
        "job_id": job.id
    }
