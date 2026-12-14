import logging
import os
from collections.abc import Iterator

from dotenv import load_dotenv
from fastapi import HTTPException
from sqlalchemy import create_engine, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session, declarative_base, sessionmaker

load_dotenv()

logger = logging.getLogger(__name__)
DATABASE_URL = os.getenv("DATABASE_URL")
Base = declarative_base()


def _build_engine():
    if not DATABASE_URL:
        logger.warning("DATABASE_URL is not configured; database routes are unavailable")
        return None
    if DATABASE_URL.startswith("postgresql://"):
        database_url = DATABASE_URL.replace("postgresql://", "postgresql+psycopg2://", 1)
    elif DATABASE_URL.startswith("postgresql+psycopg2://"):
        database_url = DATABASE_URL
    else:
        logger.error("DATABASE_URL must use PostgreSQL; no fallback database is configured")
        return None
    try:
        return create_engine(database_url, pool_pre_ping=True)
    except (ImportError, SQLAlchemyError, ValueError):
        logger.exception("Could not configure the PostgreSQL engine")
        return None


engine = _build_engine()
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def get_db() -> Iterator[Session]:
    if engine is None:
        raise HTTPException(status_code=503, detail="PostgreSQL is not configured")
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
        raise RuntimeError("PostgreSQL is not configured; set DATABASE_URL")
    try:
        Base.metadata.create_all(bind=engine)
    except SQLAlchemyError:
        logger.exception("Could not initialize PostgreSQL tables")
        raise


def check_database_connection() -> bool:
    if engine is None:
        return False
    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))
        return True
    except SQLAlchemyError:
        logger.exception("PostgreSQL health check failed")
        return False