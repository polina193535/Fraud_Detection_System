# app/tasks.py
import os
import traceback
from datetime import datetime
from decimal import Decimal
from typing import List, Dict, Any

from loguru import logger
from tenacity import retry, stop_after_attempt, wait_fixed

from app.db.db import SessionLocal
from app.db.models import Transaction, TransactionResult, TxStatus
from app.rules_engine import engine
from app.metrics import PROCESS_TIME, TX_PROCESSED, TX_ERRORS
from app.notifications import AlertDispatcher

# ----------------- Настройка глобального dispatcher (из env) -----------------
TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
TELEGRAM_CHAT_ID = os.getenv("TELEGRAM_CHAT_ID")

SMTP_HOST = os.getenv("SMTP_HOST")
SMTP_PORT = int(os.getenv("SMTP_PORT") or 0) if os.getenv("SMTP_PORT") else None
SMTP_USERNAME = os.getenv("SMTP_USERNAME")
SMTP_PASSWORD = os.getenv("SMTP_PASSWORD")
SMTP_FROM = os.getenv("SMTP_FROM")

dispatcher = AlertDispatcher(
    telegram_token=TELEGRAM_BOT_TOKEN,
    telegram_chat_id=TELEGRAM_CHAT_ID,
    smtp_conf={
        "host": SMTP_HOST,
        "port": SMTP_PORT,
        "username": SMTP_USERNAME,
        "password": SMTP_PASSWORD,
        "from": SMTP_FROM
    } if SMTP_HOST else None
)

# ----------------- Retry декоратор для уведомлений -----------------
@retry(stop=stop_after_attempt(3), wait=wait_fixed(5))
def send_alert(alert: dict):
    """Tenacity-wrapped send to retry transient errors."""
    dispatcher.send(alert)

# ----------------- Вспомогательные функции -----------------
def _append_notification_log(res: TransactionResult, channel: str, status: str, message: str, db_session):
    """
    Append a notification attempt record into TransactionResult.logs.notifications and persist.
    """
    try:
        logs = res.logs or {}
        notifs: List[Dict[str, Any]] = logs.get("notifications", [])
        notifs.append({
            "channel": channel,
            "status": status,
            "message": message,
            "ts": datetime.utcnow().isoformat() + "Z"
        })
        logs["notifications"] = notifs
        res.logs = logs
        db_session.add(res)
        db_session.commit()
    except Exception as e:
        # If logging to DB fails, don't interrupt main flow — just log locally.
        logger.exception({"event": "notification_log_failed", "error": str(e)})

def _already_notified(res: TransactionResult) -> bool:
    """Return True if there is at least one successful notification recorded."""
    if not res or not res.logs:
        return False
    notifs = res.logs.get("notifications", [])
    for n in notifs:
        if n.get("status") == "sent":
            return True
    return False

# ----------------- Основная функция обработки транзакции -----------------
def process_transaction(tx_id: str, correlation_id: str):
    log = logger.bind(correlation_id=correlation_id, tx_id=tx_id)

    # hot-reload правил (не падаем при ошибке)
    try:
        engine.reload()
    except Exception as e:
        log.warning({"event": "rules_reload_failed", "error": str(e)})

    db = SessionLocal()
    try:
        tx: Transaction = db.get(Transaction, tx_id)
        if not tx:
            log.error({"event": "tx_not_found"})
            return False

        # маркер processing
        tx.status = TxStatus.PROCESSING
        db.commit()

        # История для pattern-правил
        history = (
            db.query(Transaction)
            .filter(Transaction.from_account == tx.from_account, Transaction.timestamp < tx.timestamp)
            .order_by(Transaction.timestamp.desc())
            .limit(100)
            .all()
        )

        history_dicts = [
            {
                "id": str(h.id),
                "amount": float(h.amount) if h.amount is not None else 0.0,
                "timestamp": h.timestamp.isoformat() if h.timestamp else None,
                "from_account": h.from_account,
                "to_account": h.to_account,
            }
            for h in history
        ]

        tx_dict = {
            "id": str(tx.id),
            "amount": float(tx.amount) if tx.amount is not None else 0.0,
            "timestamp": tx.timestamp.isoformat() if tx.timestamp else None,
            "from_account": tx.from_account,
            "to_account": tx.to_account,
        }

        # Применяем правила и измеряем время
        with PROCESS_TIME.time():
            triggered = engine.apply_rules(tx_dict, history_dicts)

        log.info({"event": "triggered_rules", "triggered": triggered})

        decision = "ALERT" if triggered else "OK"

        # Извлекаем ml_score (первое совпадение)
        ml_score = None
        for hit in triggered:
            if isinstance(hit, dict) and "ml_score" in hit:
                try:
                    ml_score = Decimal(str(hit["ml_score"]))
                except Exception:
                    ml_score = None
                break

        # Сохраняем результат обработки транзакции
        res = TransactionResult(
            transaction_id=tx.id,
            triggered_rules=triggered,
            ml_score=ml_score,
            final_decision=decision,
        )
        db.add(res)
        # обновляем статус транзакции
        tx.status = TxStatus.ALERTED if decision == "ALERT" else TxStatus.PROCESSED
        db.commit()
        # refresh res (возможно добавлено в БД)
        db.refresh(res)

        # Отправляем уведомления ТОЛЬКО если ALERT и если ещё не отправляли (идемпотентность)
        if decision == "ALERT" and triggered:
            try:
                # проверяем есть ли уже успешная отправка (в дебаг-сценариях может быть >1 result)
                already = _already_notified(res)
                if already:
                    log.info({"event": "already_notified", "tx_id": tx.id})
                else:
                    # build payload in standard shape used by notifications module
                    alert_payload = {
                        "tx_id": str(tx.id),
                        "from_account": tx.from_account,
                        "to_account": tx.to_account,
                        "amount": float(tx.amount) if tx.amount is not None else 0.0,
                        "currency": tx.currency,
                        "timestamp": tx.timestamp.isoformat() if tx.timestamp else None,
                        "triggered_rules": triggered,
                        "ml_score": float(ml_score) if ml_score is not None else None,
                        "severity": "critical" if (ml_score and ml_score >= Decimal("0.9")) or float(tx.amount) > 100000 else "warning",
                        "correlation_id": correlation_id,
                        # emails optional; dispatcher will use default if missing
                    }

                    # Отправляем (retry обёртка)
                    try:
                        send_alert(alert_payload)
                        # пополняем лог успешной отправки в БД для аудита
                        _append_notification_log(res, "telegram", "sent", "ok", db)
                    except Exception as send_exc:
                        # логируем ошибку и сохраняем информацию в БД
                        msg = str(send_exc)
                        log.exception({"event": "notification_send_failed", "error": msg})
                        _append_notification_log(res, "telegram", "failed", msg, db)

            except Exception as e:
                # Любая ошибка при отправке/логировании уведомлений не должна ломать обработку транзакции
                log.exception({"event": "notification_outer_error", "error": str(e)})

        # Инкремент успешной обработки
        TX_PROCESSED.inc()

        # Логируем причины
        if triggered:
            reasons = [h.get("reason") or h.get("rule_name") for h in triggered if isinstance(h, dict)]
            if reasons:
                log.info({"event": "trigger_reasons", "reasons": reasons})

        log.info({"event": "processed", "decision": decision, "triggered_count": len(triggered)})
        return True

    except Exception as exc:
        TX_ERRORS.inc()
        db.rollback()
        log.exception({"event": "worker_error", "error": str(exc), "trace": traceback.format_exc()})
        return False

    finally:
        db.close()
