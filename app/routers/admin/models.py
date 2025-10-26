"""
Админ-панель: управление ML моделями
"""
import os
from fastapi import APIRouter, Depends, Request, Form, UploadFile, File
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates

from app.db.db import get_db
from app.core.dependencies import get_logger
from app.rules_engine import MLRule, engine as rules_engine

router = APIRouter(prefix="/admin/models", tags=["admin-models"])
templates = Jinja2Templates(directory="app/templates")


@router.get("/upload", response_class=HTMLResponse)
def model_upload_form(request: Request):
    """Страница для загрузки ML-модели"""
    return templates.TemplateResponse("model_upload.html", {
        "request": request,
        "message": None
    })


@router.post("/upload", response_class=HTMLResponse)
async def upload_ml_model(
    request: Request,
    file: UploadFile = File(...),
    version: str = Form(...),
    db=Depends(get_db)
):
    """Загрузка ML-модели"""
    log = get_logger(request)

    try:
        # Валидация файла
        if not file.filename:
            return templates.TemplateResponse("model_upload.html", {
                "request": request,
                "message": "❌ Error: No file selected"
            })

        if not file.filename.endswith('.pkl'):
            return templates.TemplateResponse("model_upload.html", {
                "request": request,
                "message": "❌ Error: Only .pkl files are allowed"
            })

        # Валидация версии
        if not version or not version.replace('.', '').isdigit():
            return templates.TemplateResponse("model_upload.html", {
                "request": request,
                "message": "❌ Error: Invalid version format (expected: 1.0, 2.1, etc.)"
            })

        # Сохраняем файл
        file_path = f"app/static/fraud_model_v{version}.pkl"

        # Создаем директорию если не существует
        os.makedirs("app/static", exist_ok=True)

        # Читаем и сохраняем файл
        content = await file.read()
        if len(content) == 0:
            return templates.TemplateResponse("model_upload.html", {
                "request": request,
                "message": "❌ Error: Uploaded file is empty"
            })

        with open(file_path, "wb") as f:
            f.write(content)

        # Очищаем кеш моделей
        MLRule._model_cache.clear()

        # Перезагружаем правила
        rules_engine.reload()

        log.info({
            "event": "ml_model_uploaded",
            "version": version,
            "path": file_path,
            "size_bytes": len(content)
        })

        return templates.TemplateResponse("model_upload.html", {
            "request": request,
            "message": f"✅ Model v{version} uploaded successfully! ({len(content)} bytes). Rules reloaded."
        })

    except Exception as e:
        log.exception({"event": "ml_model_upload_error", "error": str(e)})
        return templates.TemplateResponse("model_upload.html", {
            "request": request,
            "message": f"❌ Error: {str(e)}"
        })
