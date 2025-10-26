from pydantic import BaseModel, Field, field_validator
from typing import Optional
from datetime import datetime, timezone
from decimal import Decimal

class TransactionIn(BaseModel):
    external_id: Optional[str] = Field(None, max_length=255)
    amount: Decimal = Field(gt=0, max_digits=18, decimal_places=2)
    currency: str = Field("EUR", min_length=3, max_length=8)
    from_account: str = Field(..., min_length=1, max_length=255)
    to_account: str = Field(..., min_length=1, max_length=255)
    type: str = Field(..., min_length=1, max_length=50)
    timestamp: Optional[datetime] = Field(None, description="Transaction time. If not provided, current time will be used")
    
    @field_validator('timestamp')
    @classmethod
    def validate_timestamp(cls, v):
        if v and v.tzinfo is None:
            # Если timezone не указан, считаем UTC
            return v.replace(tzinfo=timezone.utc)
        return v

# ✅ Добавляем схему для ответа API
class TransactionOut(BaseModel):
    transaction_id: str = Field(..., description="Unique transaction ID")
    correlation_id: str = Field(..., description="Correlation ID for tracking")
    job_id: str = Field(..., description="Background job ID for processing")
    
    class Config:
        # Пример ответа для Swagger
        json_schema_extra = {
            "example": {
                "transaction_id": "tx_123456789",
                "correlation_id": "corr_abcdef123",
                "job_id": "job_xyz789"
            }
        }