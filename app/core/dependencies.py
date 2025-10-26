"""
Зависимости для FastAPI endpoints
"""
import uuid
from fastapi import Request
from app.logger import logger


def get_logger(request: Request):
    """Получить logger из request state или глобальный"""
    return getattr(request.state, "logger", logger)


def get_correlation_id(request: Request) -> str:
    """Получить или сгенерировать correlation ID"""
    return request.headers.get("X-Correlation-ID") or str(uuid.uuid4())


def gen_corr() -> str:
    """Генерация correlation ID"""
    return str(uuid.uuid4())
