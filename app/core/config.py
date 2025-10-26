"""
Конфигурация приложения и глобальные зависимости
"""
import os
from redis import Redis
from rq import Queue

# Redis / RQ configuration
redis_client = Redis(
    host=os.getenv("REDIS_HOST", "localhost"),
    port=int(os.getenv("REDIS_PORT", "6379"))
)

task_queue = Queue("transactions", connection=redis_client)
