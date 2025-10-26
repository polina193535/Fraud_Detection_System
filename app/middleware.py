# app/middleware.py
import uuid
from starlette.middleware.base import BaseHTTPMiddleware
from fastapi import Request
from .logger import logger

class CorrelationIdMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        # Получаем из заголовка или генерируем новый
        corr = request.headers.get("X-Correlation-ID") or str(uuid.uuid4())
        # Создаём bound logger — каждый запрос получает свой логгер с correlation_id
        request.state.correlation_id = corr
        request.state.logger = logger.bind(correlation_id=corr)
        # Передаём заголовок в ответ
        response = await call_next(request)
        response.headers["X-Correlation-ID"] = corr
        return response
