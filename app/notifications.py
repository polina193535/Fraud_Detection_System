# app/notifications.py
import os
import json
import hashlib
import smtplib
from email.mime.text import MIMEText
from typing import Dict, Optional
from loguru import logger
import requests
from redis import Redis
from tenacity import retry, stop_after_attempt, wait_fixed, retry_if_exception_type
from jinja2 import Template
from app.metrics import NOTIFICATIONS_SENT, NOTIFICATIONS_FAILED

# Настройка из env (можно подключить через pydantic/Settings)
# Поддерживаем оба варианта названий переменных для совместимости
TELEGRAM_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN") or os.getenv("TELEGRAM_TOKEN")
TELEGRAM_CHAT_ID = os.getenv("TELEGRAM_CHAT_ID")
SMTP_HOST = os.getenv("SMTP_HOST")
SMTP_PORT = int(os.getenv("SMTP_PORT") or 587)
SMTP_USERNAME = os.getenv("SMTP_USERNAME")
SMTP_PASSWORD = os.getenv("SMTP_PASSWORD")
SMTP_FROM = os.getenv("SMTP_FROM")
APP_BASE_URL = os.getenv("APP_BASE_URL", "http://localhost:8000")
# Используем правильный Redis URL для worker
REDIS_HOST = os.getenv("REDIS_HOST", "localhost")
REDIS_PORT = os.getenv("REDIS_PORT", "6379")
REDIS_URL = os.getenv("REDIS_URL", f"redis://{REDIS_HOST}:{REDIS_PORT}/1")
DEDUP_TTL = int(os.getenv("DEDUP_TTL_SECONDS", "300"))

# минимальный уровень для каналов (debug<info<warning<critical)
LEVEL_ORDER = {"debug": 10, "info": 20, "warning": 30, "critical": 40}
MIN_LEVEL_TELEGRAM = os.getenv("NOTIFY_MIN_LEVEL_TELEGRAM", "info")
MIN_LEVEL_EMAIL = os.getenv("NOTIFY_MIN_LEVEL_EMAIL", "info")

redis = Redis.from_url(REDIS_URL)

# Простейшие шаблоны 
DEFAULT_TEMPLATES = {
    "telegram": (
        "ALERT!\n"
        "TX: {{ tx_id }}\n"
        "Account: {{ from_account }} -> {{ to_account }}\n"
        "Amount: {{ amount }} {{ currency }}\n"
        "Time: {{ timestamp }}\n"
        "Severity: {{ severity }}\n"
        "{% if triggered_rules %}Rules:\n{% for r in triggered_rules %}- {{ r.rule_name }}: {{ r.reason }}{% if r.ml_score %} (ml={{ '%.3f'|format(r.ml_score) }}){% endif %}\n{% endfor %}{% endif %}\n"
        "Link: {{ link }}"
    ),
    "email": (
        "<h3>Alert: transaction {{ tx_id }}</h3>"
        "<p><b>From:</b> {{ from_account }} — <b>To:</b> {{ to_account }}</p>"
        "<p><b>Amount:</b> {{ amount }} {{ currency }}</p>"
        "<p><b>Time:</b> {{ timestamp }}</p>"
        "<p><b>Severity:</b> {{ severity }}</p>"
        "{% if triggered_rules %}<ul>{% for r in triggered_rules %}<li><b>{{ r.rule_name }}</b>: {{ r.reason }}{% if r.ml_score %} (ml={{ '%.3f'|format(r.ml_score) }}){% endif %}</li>{% endfor %}</ul>{% endif %}"
        "<p><a href='{{ link }}'>Open transaction</a></p>"
    )
}

def _render_template(template_str: str, ctx: dict) -> str:
    try:
        t = Template(template_str)
        return t.render(**ctx)
    except Exception as e:
        logger.exception("Template render error: {}", e)
        # fallback to JSON
        return json.dumps(ctx, ensure_ascii=False, default=str)

def _dedup_key(channel: str, alert: Dict) -> str:
    """
    create a deterministic key: channel + correlation_id OR hash of payload
    """
    corr = alert.get("correlation_id")
    if corr:
        base = f"{corr}"
    else:
        base = json.dumps(alert, sort_keys=True, default=str)
    h = hashlib.sha1(base.encode("utf-8")).hexdigest()
    return f"notify:dedup:{channel}:{h}"

def _should_send(channel: str, severity: str) -> bool:
    lvl = LEVEL_ORDER.get(severity, 20)
    if channel == "telegram":
        return lvl >= LEVEL_ORDER.get(MIN_LEVEL_TELEGRAM, 20)
    if channel == "email":
        return lvl >= LEVEL_ORDER.get(MIN_LEVEL_EMAIL, 20)
    return True

class AlertDispatcher:
    def __init__(self, telegram_token: Optional[str] = TELEGRAM_TOKEN, telegram_chat_id: Optional[str] = TELEGRAM_CHAT_ID,
                 smtp_conf: Optional[dict] = None, templates: Optional[dict] = None):
        self.telegram_token = telegram_token
        self.telegram_chat_id = telegram_chat_id
        self.smtp_conf = smtp_conf or {
            "host": SMTP_HOST,
            "port": SMTP_PORT,
            "username": SMTP_USERNAME,
            "password": SMTP_PASSWORD,
            "from": SMTP_FROM
        }
        self.templates = templates or DEFAULT_TEMPLATES

    def send(self, alert: dict):
        """
        Main entry: dispatch alert to channels according to severity and dedup.
        alert: dict with keys listed earlier
        """
        severity = alert.get("severity", "info")
        channels = []

        # decide channels — you can make this configurable from DB per alert type
        if self.telegram_token and self.telegram_chat_id and _should_send("telegram", severity):
            channels.append(("telegram", self._send_telegram))
        if self.smtp_conf.get("host") and _should_send("email", severity):
            channels.append(("email", self._send_email))

        for name, fn in channels:
            try:
                key = _dedup_key(name, alert)
                if redis.get(key):
                    logger.info("Skipping duplicate alert", channel=name, correlation=alert.get("correlation_id"))
                    continue
                fn(alert)
                # set dedup key
                redis.setex(key, DEDUP_TTL, 1)
                # increment success metric
                NOTIFICATIONS_SENT.labels(channel=name).inc()
                logger.info("Notification sent", channel=name, tx=alert.get("tx_id"))
            except Exception as e:
                # increment failure metric
                NOTIFICATIONS_FAILED.labels(channel=name).inc()
                logger.exception("Failed to send alert via {}: {}", name, e)

    # Retry wrapping around low-level send functions
    @retry(stop=stop_after_attempt(3), wait=wait_fixed(2), retry=retry_if_exception_type(Exception))
    def _send_telegram(self, alert: dict):
        if not self.telegram_token or not self.telegram_chat_id:
            logger.warning("Telegram not configured")
            return
        # Build template context
        ctx = {
            "link": f"{APP_BASE_URL}/admin/transactions/{alert.get('tx_id')}",
            **alert
        }
        text = _render_template(self.templates.get("telegram", DEFAULT_TEMPLATES["telegram"]), ctx)
        url = f"https://api.telegram.org/bot{self.telegram_token}/sendMessage"
        # use text param (not json) for proper escaping; parse_mode not used (keep plain text)
        resp = requests.post(url, data={"chat_id": self.telegram_chat_id, "text": text}, timeout=5)
        try:
            resp.raise_for_status()
        except Exception as e:
            # Telegram can return helpful migration hints — log them
            logger.error("Telegram API error: {} {}", resp.status_code, resp.text)
            raise

    @retry(stop=stop_after_attempt(3), wait=wait_fixed(2), retry=retry_if_exception_type(Exception))
    def _send_email(self, alert: dict):
        if not self.smtp_conf.get("host"):
            logger.warning("SMTP not configured")
            return
        ctx = {
            "link": f"{APP_BASE_URL}/admin/transactions/{alert.get('tx_id')}",
            **alert
        }
        html = _render_template(self.templates.get("email", DEFAULT_TEMPLATES["email"]), ctx)
        subject = f"[ALERT] Transaction {alert.get('tx_id')} - {alert.get('severity','info').upper()}"

        msg = MIMEText(html, "html", "utf-8")
        msg["Subject"] = subject
        msg["From"] = self.smtp_conf.get("from")
        to = alert.get("notify_emails") or [self.smtp_conf.get("from")]
        if isinstance(to, str):
            to = [to]
        msg["To"] = ", ".join(to)

        # send
        s = smtplib.SMTP(self.smtp_conf.get("host"), int(self.smtp_conf.get("port") or SMTP_PORT), timeout=10)
        try:
            s.ehlo()
            if self.smtp_conf.get("username"):
                s.starttls()
                s.login(self.smtp_conf.get("username"), self.smtp_conf.get("password"))
            s.sendmail(self.smtp_conf.get("from"), to, msg.as_string())
        finally:
            s.quit()
