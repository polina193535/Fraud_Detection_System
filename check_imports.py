#!/usr/bin/env python
"""Check imports in Docker container"""
import traceback
import sys

print("="*60)
print("🧪 ПРОВЕРКА ИМПОРТОВ")
print("="*60)

try:
    print("\n1. Импорт app.main...")
    from app.main import app
    print("   ✅ app.main импортируется")
    print(f"   Роутов: {len(app.routes)}")
except Exception as e:
    print(f"   ❌ ОШИБКА: {e}")
    print("\nПолный traceback:")
    traceback.print_exc()
    sys.exit(1)

print("\n✅ Все импорты работают!")
