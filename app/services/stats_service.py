"""
Сервис для получения статистики
"""
from app.db.models import Rule, Transaction, TransactionResult


def get_dashboard_stats(db):
    """Получить статистику для главной страницы"""
    total_rules = db.query(Rule).filter(Rule.active == True).count()
    total_transactions = db.query(Transaction).count()
    total_alerts = db.query(TransactionResult).filter(
        TransactionResult.final_decision == "ALERT"
    ).count()
    
    alert_rate = 0
    if total_transactions > 0:
        alert_rate = round((total_alerts / total_transactions) * 100, 1)
    
    return {
        "total_rules": total_rules,
        "total_transactions": total_transactions,
        "total_alerts": total_alerts,
        "alert_rate": alert_rate
    }
