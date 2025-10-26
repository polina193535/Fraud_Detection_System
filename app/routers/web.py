"""
Web-интерфейс (главная страница, дашборды)
"""
from fastapi import APIRouter, Depends, Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates

from app.db.db import get_db
from app.services.stats_service import get_dashboard_stats

router = APIRouter(tags=["web"])
templates = Jinja2Templates(directory="app/templates")


@router.get("/", response_class=HTMLResponse)
def index(request: Request, db=Depends(get_db)):
    """Главная страница с навигацией и статистикой"""
    stats = get_dashboard_stats(db)
    return templates.TemplateResponse("index.html", {
        "request": request,
        "stats": stats
    })


@router.get("/metrics", response_class=HTMLResponse)
def metrics_dashboard(request: Request):
    """Дашборд с визуализацией метрик через Grafana"""
    return templates.TemplateResponse("metrics_dashboard.html", {
        "request": request
    })
