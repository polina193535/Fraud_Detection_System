# app/db/db.py
import os
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, scoped_session, DeclarativeBase
from dotenv import load_dotenv

load_dotenv()

DB_USER = os.getenv("POSTGRES_USER", "postgres")
DB_PASSWORD = os.getenv("POSTGRES_PASSWORD", "postgres")
DB_HOST = os.getenv("POSTGRES_HOST", "localhost")
DB_PORT = os.getenv("POSTGRES_PORT", "5432")
DB_NAME = os.getenv("POSTGRES_DB", "fraud_db")

DATABASE_URL = os.getenv(
    "DATABASE_URL",
    f"postgresql+psycopg2://{DB_USER}:{DB_PASSWORD}@{DB_HOST}:{DB_PORT}/{DB_NAME}"
)

# Создаём SQLAlchemy Engine
engine = create_engine(
    DATABASE_URL,
    echo=False,            # True для отладки SQL
    pool_pre_ping=True     # проверка соединения перед использованием
)

# Создаём сессии
# Обычная фабрика сессий
SessionLocal = sessionmaker(
    autocommit=False,
    autoflush=False,
    bind=engine
)

# Для воркеров / многопоточности (scoped_session)
SessionScoped = scoped_session(SessionLocal)

# Базовый класс для моделей
class Base(DeclarativeBase):
    pass

# FastAPI зависимость для эндпоинтов
def get_db():
    """
    Используется как dependency в FastAPI:
        @app.get("/transactions")
        def read_transactions(db: Session = Depends(get_db)):
            ...
    """
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
