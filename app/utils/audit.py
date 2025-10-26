"""
Утилиты для аудита
"""
from app.db.models import RuleAudit


def create_audit_record(db, rule_id: str, change_type: str, 
                        payload_before=None, payload_after=None, 
                        changed_by="admin"):
    """Создать запись аудита для правила"""
    audit = RuleAudit(
        rule_id=rule_id,
        changed_by=changed_by,
        change_type=change_type,
        payload_before=payload_before,
        payload_after=payload_after
    )
    db.add(audit)
    return audit
