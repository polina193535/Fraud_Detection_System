"""
API для метрик Prometheus
"""
from fastapi import APIRouter
from app.metrics import metrics_response

router = APIRouter(prefix="/metrics", tags=["metrics"])


@router.get("/prometheus")
def get_prometheus_metrics():
    """Raw Prometheus метрики для scraping"""
    return metrics_response()
