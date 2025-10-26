# app/main.py
"""
Главная точка входа приложения.
Подключает роутеры и middleware.
"""
from fastapi import FastAPI

from app.logger import logger
from app.middleware import CorrelationIdMiddleware
from app.metrics import cleanup_metrics

# Импортируем роутеры
from app.api.transactions import router as transactions_router
from app.api.metrics import router as metrics_router
from app.routers.web import router as web_router
from app.routers.admin.rules import router as admin_rules_router
from app.routers.admin.transactions import router as admin_transactions_router
from app.routers.admin.exports import router as admin_exports_router
from app.routers.admin.models import router as admin_models_router

# Создаем приложение
app = FastAPI(title="Fraud Detection API")

# Регистрируем middleware
app.add_middleware(CorrelationIdMiddleware)

# Startup event: очистка старых метрик
@app.on_event("startup")
def startup_event():
    """Очищаем старые файлы метрик при старте приложения"""
    cleanup_metrics()
    logger.info("✅ Application started, metrics cleaned")

# Подключаем роутеры
app.include_router(web_router)  # / и /metrics (web UI)
app.include_router(transactions_router)  # /transactions
app.include_router(metrics_router)  # /metrics/prometheus
app.include_router(admin_rules_router)  # /admin/rules/*
app.include_router(admin_transactions_router)  # /admin/transactions/*, /admin/results
app.include_router(admin_exports_router)  # /admin/export/*
app.include_router(admin_models_router)  # /admin/models/*
