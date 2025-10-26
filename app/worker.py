import os
import sys
from redis import Redis
from rq import Queue, Connection, SimpleWorker
from rq.timeouts import BaseDeathPenalty

# Добавляем корень проекта в PYTHONPATH
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

# Заглушка для таймаутов (для Windows)
class NoOpDeathPenalty(BaseDeathPenalty):
    def setup_death_penalty(self):
        pass

    def cancel_death_penalty(self):
        pass

# Кастомный воркер для Windows
class WindowsWorker(SimpleWorker):
    death_penalty_class = NoOpDeathPenalty

listen = ["transactions"]
redis_conn = Redis(host=os.getenv("REDIS_HOST","localhost"), port=int(os.getenv("REDIS_PORT", "6379")))

if __name__ == "__main__":
    # Очищаем старые метрики перед запуском worker'а
    from app.metrics import cleanup_metrics
    cleanup_metrics()
    print("✅ Worker started, metrics cleaned")
    
    with Connection(redis_conn):
        worker = WindowsWorker(list(map(Queue, listen)))
        worker.work()