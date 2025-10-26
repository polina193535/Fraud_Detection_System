"""
Админ-панель: экспорт данных
"""
import json
import csv
from io import StringIO
from fastapi import APIRouter, Depends, Request
from fastapi.responses import StreamingResponse

from app.db.db import get_db
from app.db.models import Transaction, Rule
from app.core.dependencies import get_logger

router = APIRouter(prefix="/admin/export", tags=["admin-export"])


@router.get("/transactions.csv")
def export_transactions_csv(request: Request, db=Depends(get_db)):
    """Экспорт транзакций в CSV"""
    log = get_logger(request)
    txs = db.query(Transaction).all()
    output = StringIO()
    writer = csv.writer(output)

    # headers
    writer.writerow([
        "id", "correlation_id", "external_id", "amount", "currency",
        "from_account", "to_account", "type", "status", "timestamp",
        "created_at", "final_decision", "ml_score", "triggered_rules"
    ])

    for tx in txs:
        triggered_rules = ""
        final_decision = ""
        ml_score = ""

        if tx.results:
            result = tx.results[0]
            final_decision = result.final_decision or ""
            ml_score = str(result.ml_score) if result.ml_score else ""
            if result.triggered_rules:
                triggered_rules = "; ".join([
                    r.get("rule_name", "") for r in result.triggered_rules
                ])

        writer.writerow([
            tx.id, tx.correlation_id, tx.external_id or "", tx.amount, tx.currency,
            tx.from_account, tx.to_account, tx.type, tx.status.name, tx.timestamp,
            tx.created_at, final_decision, ml_score, triggered_rules
        ])

    output.seek(0)
    log.info({"event": "export_transactions", "count": len(txs)})
    return StreamingResponse(
        iter([output.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=transactions.csv"}
    )


@router.get("/rules.csv")
def export_rules_csv(request: Request, db=Depends(get_db)):
    """Экспорт правил в CSV"""
    log = get_logger(request)
    rules = db.query(Rule).all()
    output = StringIO()
    writer = csv.writer(output)

    writer.writerow([
        "id", "name", "type", "active", "params", "created_at", "updated_at"
    ])

    for rule in rules:
        writer.writerow([
            rule.id, rule.name, rule.type.name, rule.active,
            json.dumps(rule.params), rule.created_at, rule.updated_at
        ])

    output.seek(0)
    log.info({"event": "export_rules", "count": len(rules)})
    return StreamingResponse(
        iter([output.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=rules.csv"}
    )
