"""
Админ-панель: управление правилами
"""
import json
from fastapi import APIRouter, Depends, Request, Form, HTTPException
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates

from app.db.db import get_db
from app.db.models import Rule, RuleType
from app.core.dependencies import get_logger
from app.utils.audit import create_audit_record
from app.rules_engine import engine as rules_engine

router = APIRouter(prefix="/admin/rules", tags=["admin-rules"])
templates = Jinja2Templates(directory="app/templates")


@router.get("", response_class=HTMLResponse)
def list_rules(request: Request, db=Depends(get_db)):
    """Список всех правил"""
    log = get_logger(request)
    rules = db.query(Rule).order_by(Rule.created_at.desc()).all()
    log.debug({"event": "admin_rules_view", "count": len(rules)})
    return templates.TemplateResponse("rules_list.html", {
        "request": request,
        "rules": rules
    })


@router.post("/reload")
def reload_rules(request: Request):
    """Перезагрузить правила из БД"""
    log = get_logger(request)
    rules_engine.reload()
    log.info({"event": "rules_reloaded", "count": len(rules_engine.rules)})
    return {"status": "reloaded", "count": len(rules_engine.rules)}


@router.get("/new", response_class=HTMLResponse)
def new_rule_form(request: Request):
    """Форма создания нового правила"""
    return templates.TemplateResponse("rule_form.html", {
        "request": request,
        "rule": None
    })


@router.post("/new", response_class=HTMLResponse)
def create_rule(
    request: Request,
    name: str = Form(...),
    type: str = Form(...),
    params: str = Form(...),
    active: bool = Form(False),
    db=Depends(get_db)
):
    """Создать новое правило"""
    log = get_logger(request)
    try:
        params_dict = json.loads(params)
        rule = Rule(
            name=name,
            type=RuleType[type.upper()],
            active=active,
            params=params_dict
        )
        db.add(rule)
        db.commit()
        db.refresh(rule)

        # Audit
        create_audit_record(db, rule.id, "CREATE", payload_after={
            "name": name,
            "type": type,
            "active": active,
            "params": params_dict
        })
        db.commit()

        # Автоматически перезагружаем правила
        rules_engine.reload()

        log.info({"event": "rule_created", "rule_id": rule.id, "name": rule.name})
        return templates.TemplateResponse("rule_form.html", {
            "request": request,
            "rule": rule,
            "message": "Rule created successfully!"
        })
    except Exception as e:
        log.exception({"event": "rule_create_error", "error": str(e)})
        return templates.TemplateResponse("rule_form.html", {
            "request": request,
            "rule": None,
            "message": f"Error: {str(e)}"
        })


@router.get("/{rule_id}/edit", response_class=HTMLResponse)
def edit_rule_form(rule_id: str, request: Request, db=Depends(get_db)):
    """Форма редактирования правила"""
    rule = db.query(Rule).filter_by(id=rule_id).first()
    if not rule:
        raise HTTPException(status_code=404, detail="Rule not found")
    return templates.TemplateResponse("rule_form.html", {
        "request": request,
        "rule": rule
    })


@router.post("/{rule_id}/edit", response_class=HTMLResponse)
def update_rule(
    rule_id: str,
    request: Request,
    name: str = Form(...),
    type: str = Form(...),
    params: str = Form(...),
    active: bool = Form(False),
    db=Depends(get_db)
):
    """Обновить правило"""
    log = get_logger(request)
    rule = db.query(Rule).filter_by(id=rule_id).first()
    if not rule:
        raise HTTPException(status_code=404, detail="Rule not found")

    try:
        old_payload = {
            "name": rule.name,
            "type": rule.type.name,
            "active": rule.active,
            "params": rule.params
        }

        params_dict = json.loads(params)
        rule.name = name
        rule.type = RuleType[type.upper()]
        rule.active = active
        rule.params = params_dict

        new_payload = {
            "name": name,
            "type": type,
            "active": active,
            "params": params_dict
        }

        create_audit_record(db, rule.id, "UPDATE", old_payload, new_payload)
        db.commit()

        # Автоматически перезагружаем правила
        rules_engine.reload()

        log.info({"event": "rule_updated", "rule_id": rule.id})

        return templates.TemplateResponse("rule_form.html", {
            "request": request,
            "rule": rule,
            "message": "Rule updated successfully!"
        })
    except Exception as e:
        log.exception({"event": "rule_update_error", "rule_id": rule_id, "error": str(e)})
        return templates.TemplateResponse("rule_form.html", {
            "request": request,
            "rule": rule,
            "message": f"Error: {str(e)}"
        })


@router.get("/{rule_id}/toggle")
def toggle_rule(rule_id: str, request: Request, db=Depends(get_db)):
    """Включить/выключить правило"""
    log = get_logger(request)
    rule = db.query(Rule).filter_by(id=rule_id).first()
    if not rule:
        raise HTTPException(status_code=404, detail="Rule not found")

    old_status = rule.active
    rule.active = not rule.active

    create_audit_record(
        db, rule.id, "TOGGLE",
        {"active": old_status},
        {"active": rule.active}
    )
    db.commit()

    rules_engine.reload()
    log.info({"event": "rule_toggled", "rule_id": rule.id, "new_active": rule.active})
    return RedirectResponse("/admin/rules", status_code=303)


@router.get("/{rule_id}/delete")
def delete_rule(rule_id: str, request: Request, db=Depends(get_db)):
    """Удалить правило"""
    log = get_logger(request)
    rule = db.query(Rule).filter_by(id=rule_id).first()
    if not rule:
        raise HTTPException(status_code=404, detail="Rule not found")

    create_audit_record(db, rule.id, "DELETE", payload_before={
        "name": rule.name,
        "type": rule.type.name,
        "active": rule.active,
        "params": rule.params
    })
    db.delete(rule)
    db.commit()

    rules_engine.reload()
    log.info({"event": "rule_deleted", "rule_id": rule.id})
    return RedirectResponse("/admin/rules", status_code=303)


@router.get("/list/json")
def list_rules_json(db=Depends(get_db)):
    """Возвращает список активных правил для использования в UI"""
    rules = db.query(Rule).filter(
        Rule.active == True,
        Rule.type != RuleType.COMPOSITE
    ).all()
    return {
        "rules": [
            {
                "id": r.id,
                "name": r.name,
                "type": r.type.name
            }
            for r in rules
        ]
    }
