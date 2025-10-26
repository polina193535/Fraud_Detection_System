"""
Админ-панель: просмотр транзакций
"""
from fastapi import APIRouter, Depends, Request, HTTPException
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates

from app.db.db import get_db
from app.db.models import Transaction, TransactionResult

router = APIRouter(prefix="/admin", tags=["admin-transactions"])
templates = Jinja2Templates(directory="app/templates")


@router.get("/transactions", response_class=HTMLResponse)
def list_transactions(request: Request, db=Depends(get_db)):
    """Список транзакций"""
    txs = db.query(Transaction).order_by(Transaction.created_at.desc()).limit(100).all()
    return templates.TemplateResponse("transactions.html", {
        "request": request,
        "transactions": txs
    })


@router.get("/transactions/{tx_id}", response_class=HTMLResponse)
def transaction_detail(tx_id: str, request: Request, db=Depends(get_db)):
    """Детали транзакции"""
    tx = db.query(Transaction).filter_by(id=tx_id).first()
    if not tx:
        raise HTTPException(status_code=404, detail="Transaction not found")
    return templates.TemplateResponse("transaction_detail.html", {
        "request": request,
        "tx": tx
    })


@router.get("/results", response_class=HTMLResponse)
def list_results(request: Request, db=Depends(get_db)):
    """Список результатов обработки"""
    results = db.query(TransactionResult).order_by(
        TransactionResult.processed_at.desc()
    ).limit(100).all()
    return templates.TemplateResponse("results.html", {
        "request": request,
        "results": results
    })
