"""
Скрипт для инициализации правил в базе данных.
Запускается автоматически при старте docker-compose.
"""
from app.db.db import SessionLocal
from app.db.models import Rule, RuleType
import sys


def seed_rules():
    """Добавляет базовые правила в БД, если их еще нет."""
    db = SessionLocal()
    
    try:
        # Проверяем, есть ли уже правила
        existing_rules = db.query(Rule).count()
        
        if existing_rules > 0:
            print(f"✅ Правила уже существуют в БД ({existing_rules} шт.), пропускаем инициализацию")
            return
        
        print("📋 Инициализация правил...")
        
        # Threshold rule - большая транзакция
        r1 = Rule(
            name="Big Transaction",
            type=RuleType.THRESHOLD,
            active=True,
            params={"field": "amount", "op": ">", "threshold": 100000}
        )
        
        # Pattern rule - частые мелкие переводы
        r2 = Rule(
            name="Rapid Small Transfers",
            type=RuleType.PATTERN,
            active=True,
            params={"field": "amount", "count": 3, "window_sec": 120, "threshold": 1000}
        )
        
        # ML rule - машинное обучение
        r3 = Rule(
            name="ML Fraud Detector",
            type=RuleType.ML,
            active=True,
            params={"threshold": 0.7}
        )
        
        # Добавляем все правила
        db.add_all([r1, r2, r3])
        db.commit()
        
        print(f"✅ Добавлено правил: {len([r1, r2, r3])}")
        print(f"   - {r1.name} (ID: {r1.id})")
        print(f"   - {r2.name} (ID: {r2.id})")
        print(f"   - {r3.name} (ID: {r3.id})")
        
    except Exception as e:
        print(f"❌ Ошибка при инициализации правил: {e}")
        db.rollback()
        sys.exit(1)
    finally:
        db.close()


if __name__ == "__main__":
    seed_rules()
