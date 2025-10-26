# app/db/models.py
import uuid
import enum
from typing import Optional, List, Dict
from decimal import Decimal
from datetime import datetime

from sqlalchemy import (
    func, Index, UniqueConstraint, ForeignKey,
    Enum, Boolean, Integer, Numeric, DateTime, String
)
from sqlalchemy.dialects.postgresql import UUID as PG_UUID, JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .db import Base


# ---------- Enums ----------
class RuleType(enum.Enum):
    THRESHOLD = "threshold"
    PATTERN = "pattern"
    COMPOSITE = "composite"
    ML = "ml"


class TxStatus(enum.Enum):
    RECEIVED = "RECEIVED"
    QUEUED = "QUEUED"
    PROCESSING = "PROCESSING"
    PROCESSED = "PROCESSED"
    ALERTED = "ALERTED"
    REVIEWED = "REVIEWED"
    FAILED = "FAILED"


def gen_uuid() -> str:
    return str(uuid.uuid4())


# ---------- Transactions ----------
class Transaction(Base):
    __tablename__ = "transactions"

    id: Mapped[str] = mapped_column(PG_UUID(as_uuid=False), primary_key=True, default=gen_uuid)
    correlation_id: Mapped[str] = mapped_column(
        PG_UUID(as_uuid=False), nullable=False, unique=True, default=gen_uuid
    )

    # поле external_id для идемпотентности
    external_id: Mapped[Optional[str]] = mapped_column(
        String(255),
        nullable=True,
        unique=True,
        doc="optional idempotency key from client",
    )

    amount: Mapped[Decimal] = mapped_column(Numeric(18, 2), nullable=False)
    currency: Mapped[str] = mapped_column(String(8), nullable=False, default="EUR")
    from_account: Mapped[str] = mapped_column(String(255), nullable=False)
    to_account: Mapped[str] = mapped_column(String(255), nullable=False)
    type: Mapped[str] = mapped_column(String(50), nullable=False)
    timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    status: Mapped[TxStatus] = mapped_column(
        Enum(TxStatus, name="txstatus_enum"), nullable=False, default=TxStatus.RECEIVED
    )
    raw_payload: Mapped[Optional[Dict]] = mapped_column(JSONB, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now()
    )

    results: Mapped[List["TransactionResult"]] = relationship(
        "TransactionResult", back_populates="transaction", cascade="all, delete-orphan"
    )

    __table_args__ = (
        Index("ix_transactions_timestamp", "timestamp"),
        UniqueConstraint("correlation_id", name="uq_transactions_correlation_id"),
        UniqueConstraint("external_id", name="uq_transactions_external_id"),
    )

# ---------- Transaction Results ----------
class TransactionResult(Base):
    __tablename__ = "transaction_results"

    id: Mapped[str] = mapped_column(PG_UUID(as_uuid=False), primary_key=True, default=gen_uuid)
    transaction_id: Mapped[str] = mapped_column(PG_UUID(as_uuid=False), ForeignKey("transactions.id", ondelete="CASCADE"), nullable=False)
    triggered_rules: Mapped[Optional[List[Dict]]] = mapped_column(JSONB, nullable=True)
    ml_score: Mapped[Optional[Decimal]] = mapped_column(Numeric(5, 4), nullable=True)
    final_decision: Mapped[Optional[str]] = mapped_column(String(20), nullable=True)
    logs: Mapped[Optional[Dict]] = mapped_column(JSONB, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())
    processed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())

    transaction: Mapped["Transaction"] = relationship("Transaction", back_populates="results")


# ---------- Rules ----------
class Rule(Base):
    __tablename__ = "rules"

    id: Mapped[str] = mapped_column(PG_UUID(as_uuid=False), primary_key=True, default=gen_uuid)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    type: Mapped[RuleType] = mapped_column(Enum(RuleType, name="ruletype_enum"), nullable=False)
    active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    params: Mapped[Dict] = mapped_column(JSONB, nullable=False, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now())

    audits: Mapped[List["RuleAudit"]] = relationship("RuleAudit", back_populates="rule", cascade="all, delete-orphan")


# ---------- Rule Audit ----------
class RuleAudit(Base):
    __tablename__ = "rule_audit"

    id: Mapped[str] = mapped_column(PG_UUID(as_uuid=False), primary_key=True, default=gen_uuid)
    rule_id: Mapped[str] = mapped_column(PG_UUID(as_uuid=False), ForeignKey("rules.id", ondelete="CASCADE"), nullable=False)
    changed_by: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    change_type: Mapped[str] = mapped_column(String(20), nullable=False)
    payload_before: Mapped[Optional[Dict]] = mapped_column(JSONB, nullable=True)
    payload_after: Mapped[Optional[Dict]] = mapped_column(JSONB, nullable=True)
    ts: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())

    rule: Mapped["Rule"] = relationship("Rule", back_populates="audits")
