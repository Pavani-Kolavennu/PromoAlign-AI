import logging
import os
from collections.abc import Iterator
from pathlib import Path

from dotenv import load_dotenv
from fastapi import HTTPException
from sqlalchemy import URL, create_engine, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session, declarative_base, sessionmaker

PROJECT_ROOT = Path(__file__).resolve().parents[1]
load_dotenv(PROJECT_ROOT / ".env")

logger = logging.getLogger(__name__)
DEFAULT_DATABASE_PATH = PROJECT_ROOT / "backend" / "promoalign.db"
DEFAULT_DATABASE_URL = URL.create("sqlite", database=str(DEFAULT_DATABASE_PATH))
DATABASE_URL = os.getenv("DATABASE_URL") or DEFAULT_DATABASE_URL
Base = declarative_base()


def _build_engine():
    database_url = DATABASE_URL
    if isinstance(database_url, str) and database_url.startswith("postgresql://"):
        database_url = database_url.replace("postgresql://", "postgresql+psycopg2://", 1)
    if isinstance(database_url, str) and database_url.startswith("postgresql+psycopg2://"):
        connect_args = {}
    elif str(database_url).startswith("sqlite:"):
        connect_args = {"check_same_thread": False}
    else:
        logger.error("DATABASE_URL must use SQLite or PostgreSQL")
        return None
    try:
        return create_engine(database_url, pool_pre_ping=True, connect_args=connect_args)
    except (ImportError, SQLAlchemyError, ValueError):
        logger.exception("Could not configure the database engine")
        return None


engine = _build_engine()
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def get_db() -> Iterator[Session]:
    if engine is None:
        raise HTTPException(status_code=503, detail="Database is not configured")
    db = SessionLocal()
    try:
        yield db
    except SQLAlchemyError as exc:
        db.rollback()
        logger.exception("Database request failed")
        raise HTTPException(status_code=503, detail="Database operation failed") from exc
    finally:
        db.close()


def initialize_database() -> None:
    if engine is None:
        raise RuntimeError("Database is not configured; set DATABASE_URL")
    try:
        Base.metadata.create_all(bind=engine)
        from sqlalchemy import inspect

        columns = {column["name"] for column in inspect(engine).get_columns("promotions")}
        migrations = {
            "target_segment": "VARCHAR(128)",
            "expected_revenue": "FLOAT",
            "expected_profit": "FLOAT",
        }
        with engine.begin() as connection:
            for name, sql_type in migrations.items():
                if name not in columns:
                    connection.execute(text(f"ALTER TABLE promotions ADD COLUMN {name} {sql_type}"))
    except SQLAlchemyError:
        logger.exception("Could not initialize database tables")
        raise


def check_database_connection() -> bool:
    if engine is None:
        return False
    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))
        return True
    except SQLAlchemyError:
        logger.exception("Database health check failed")
        return False