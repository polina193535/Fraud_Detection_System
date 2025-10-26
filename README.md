# 🛡️ Fraud Detection System

Система анализа финансовых транзакций в режиме реального времени с обнаружением мошенничества на основе правил и машинного обучения.

---

## 🚀 Быстрый старт

### Запуск через Docker Compose

```bash
# Клонировать репозиторий
git clone https://git.codenrock.com/it-one-cup-code-analyst-1568/cnrprod1760717702-team-89285/repozitorij-dlya-raboty-7408/-/tree/master

cd fraud-detection-system

# Скопировать .env (опционально)
cp .env.example .env

# Запустить все сервисы
docker-compose up --build
```

### Доступ к сервисам

| Сервис | URL 
|--------|---
| ⚙️Админ-панель | http://localhost:8000
| 📋 API Docs | http://localhost:8000/docs
| 📊 Grafana | http://localhost:3000

---

## 📡 Основное API

### Создание транзакции

```bash
POST /transactions
```

**Пример:**

```bash
curl -X POST http://localhost:8000/transactions \
  -H "Content-Type: application/json" \
  -d '{
    "amount": 150000,
    "currency": "EUR",
    "from_account": "USER_001",
    "to_account": "SHOP_999",
    "type": "transfer"
  }'
```

**Ответ:**
```json
{
  "transaction_id": "uuid...",
  "correlation_id": "uuid...",
  "job_id": "uuid..."
}
```

---

## 🔧 Типы правил

| Тип | Описание | Пример параметров |
|-----|----------|-------------------|
| **Threshold** | Сравнение с порогом | `{"field": "amount", "op": ">", "threshold": 100000}` |
| **Pattern** | Серия операций | `{"count": 3, "window_sec": 120, "threshold": 1000}` |
| **ML** | Машинное обучение | `{"threshold": 0.7, "model_path": "..."}` |
| **Composite** | Комбинация правил | `{"operator": "AND", "rules": ["id1", "id2"]}` |

---

## 🛠️ Управление

### Админ-панель

- **Правила:** http://localhost:8000/admin/rules
- **Транзакции:** http://localhost:8000/admin/transactions
- **Результаты:** http://localhost:8000/admin/results
- **Загрузка ML:** http://localhost:8000/admin/models/upload

### Экспорт данных

- CSV транзакций: http://localhost:8000/admin/export/transactions.csv
- CSV правил: http://localhost:8000/admin/export/rules.csv

---

## 📊 Мониторинг

### Grafana дашборд

1. Откройте http://localhost:3000 (admin/admin)
2. Выберите **"Fraud Detection Dashboard"**
3. Просматривайте метрики в реальном времени

### Prometheus метрики

```
tx_received_total         - полученные транзакции
tx_processed_total        - обработанные транзакции
tx_errors_total           - ошибки обработки
notifications_sent_total  - отправленные уведомления
```

---

## 🔔 Настройка уведомлений

### Telegram

```env
TELEGRAM_BOT_TOKEN=your_token
TELEGRAM_CHAT_ID=your_chat_id
```

### Email

```env
SMTP_HOST=smtp.gmail.com
SMTP_PORT=587
SMTP_USERNAME=your_email@gmail.com
SMTP_PASSWORD=your_app_password
ALERT_EMAIL=recipient@example.com
```

---

## 📦 Структура проекта

```
app/
├── main.py                    # ✅ FastAPI приложение (точка входа, подключение роутеров)
├── api/                       # ✅ REST API эндпоинты
│   ├── transactions.py        #    POST /transactions
│   └── metrics.py             #    GET /metrics/prometheus
├── routers/                   # ✅ Веб-интерфейс (HTML страницы)
│   ├── web.py                 #    GET / (главная), GET /metrics (дашборд)
│   └── admin/                 #    Админ-панель
│       ├── rules.py           #    Управление правилами
│       ├── transactions.py    #    Просмотр транзакций
│       ├── models.py          #    Загрузка ML-моделей
│       └── exports.py         #    Экспорт в CSV
├── services/                  # ✅ Бизнес-логика
│   ├── stats_service.py       #    Статистика для дашборда
│   └── transaction_service.py #    Создание транзакций
├── core/                      # ✅ Конфигурация и зависимости
│   ├── config.py              #    Redis, Queue
│   └── dependencies.py        #    get_logger, get_correlation_id
├── utils/                     # ✅ Утилиты
│   └── audit.py               #    Аудит изменений правил
├── db/                        # ✅ Модели БД и миграции
│   ├── db.py                  #    SQLAlchemy engine, session
│   ├── models.py              #    Transaction, Rule, RuleAudit
│   └── migrations/            #    Alembic миграции
├── templates/                 # ✅ Jinja2 HTML-шаблоны
│   ├── index.html
│   ├── rules_list.html
│   ├── transactions.html
│   ├── results.html
│   └── ...
├── static/                    # ✅ ML-модели (.pkl файлы)
│   └── fraud_model_v*.pkl
├── rules_engine.py            # ✅ Движок правил (Threshold, Pattern, ML, Composite)
├── tasks.py                   # ✅ Фоновая обработка (RQ worker)
├── notifications.py           # ✅ Отправка уведомлений (Telegram, Email)
├── metrics.py                 # ✅ Prometheus метрики
├── logger.py                  # ✅ Структурированное логирование (loguru)
├── middleware.py              # ✅ Correlation ID middleware
├── schemas.py                 # ✅ Pydantic схемы валидации
├── worker.py                  # ✅ RQ worker runner
└── seed_rules.py              # ✅ Инициализация правил при старте Уведомления

docker-compose.yml         # Оркестрация
Dockerfile                 # Образ приложения
```

---

## 🔑 Ключевые возможности

✅ **Модульная архитектура** — легко расширять  
✅ **Hot-reload** — обновление правил без перезапуска  
✅ **Аудит** — история всех изменений  
✅ **Идемпотентность** — защита от дубликатов  
✅ **Трассируемость** — correlation_id везде  
✅ **ML интеграция** — загрузка моделей через UI  

---

## 🧪 Тестирование

**Отправка транзакций через curl:**

```bash
for i in {1..10}; do
  curl -X POST http://localhost:8000/transactions \
    -H "Content-Type: application/json" \
    -d "{\"amount\": $((RANDOM%100000+1000)), \"currency\": \"EUR\", \"from_account\": \"USER_$i\", \"to_account\": \"SHOP\", \"type\": \"payment\"}"
done
```

**Через Swagger UI:**

1. http://localhost:8000/docs
2. `POST /transactions` → Try it out
3. Execute

---

## 🐳 Docker команды

```bash
# Запуск
docker-compose up -d

# Логи
docker-compose logs -f app

# Перезапуск
docker-compose restart app worker

# Остановка
docker-compose down
```

---

## 🛡️ Технологии

- **Backend:** Python 3.11, FastAPI
- **БД:** PostgreSQL, Redis
- **Очередь:** RQ (Redis Queue)
- **ML:** scikit-learn
- **Мониторинг:** Prometheus, Grafana
- **DevOps:** Docker, Docker Compose

---