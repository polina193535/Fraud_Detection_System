# app/metrics.py
import os
import shutil
from prometheus_client import Counter, Histogram, generate_latest, CONTENT_TYPE_LATEST, CollectorRegistry, REGISTRY
from prometheus_client import multiprocess, CollectorRegistry as DefaultRegistry
from starlette.responses import Response

# Функция для очистки старых метрик (вызывать при старте приложения)
def cleanup_metrics():
    """Очищает старые файлы метрик при старте приложения"""
    metrics_dir = os.environ.get("PROMETHEUS_MULTIPROC_DIR")
    if metrics_dir and os.path.exists(metrics_dir):
        # Удаляем все .db файлы (файлы метрик)
        for filename in os.listdir(metrics_dir):
            if filename.endswith('.db'):
                filepath = os.path.join(metrics_dir, filename)
                try:
                    os.remove(filepath)
                    print(f"🧹 Removed old metric file: {filename}")
                except Exception as e:
                    print(f"⚠️ Could not remove {filename}: {e}")

# Используем глобальный registry (важно для multiprocess режима)
# Создаем метрики с явным указанием registry
TX_RECEIVED = Counter("tx_received_total", "Total transactions received", registry=REGISTRY)
TX_PROCESSED = Counter("tx_processed_total", "Total transactions processed", registry=REGISTRY)
TX_ERRORS = Counter("tx_errors_total", "Total transaction processing errors", registry=REGISTRY)
PROCESS_TIME = Histogram("tx_process_seconds", "Time spent processing transaction", registry=REGISTRY)

# метрики уведомлений
NOTIFICATIONS_SENT = Counter("notifications_sent_total", "Successful alerts sent", ["channel"], registry=REGISTRY)
NOTIFICATIONS_FAILED = Counter("notifications_failed_total", "Failed alerts", ["channel"], registry=REGISTRY)

def metrics_response():
    """
    Возвращает метрики в формате Prometheus.
    Использует стандартный registry для простоты.
    """
    # Используем стандартный registry (работает с uvicorn --reload)
    payload = generate_latest(REGISTRY)
    return Response(payload, media_type=CONTENT_TYPE_LATEST)
