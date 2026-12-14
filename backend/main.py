import logging
from contextlib import asynccontextmanager
from typing import AsyncIterator

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy.exc import SQLAlchemyError

from .database import SessionLocal, check_database_connection, engine, initialize_database
from .routes import campaigns, customers, dashboard, inventory, products, recommendations
from .schemas import HealthResponse
from .services.csv_loader import import_csv_data

APPLICATION_NAME = "PromoAlign AI"
logger = logging.getLogger(__name__)
logging.basicConfig(level=logging.INFO)


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    if engine is None:
        logger.error("Startup continuing without PostgreSQL; configure DATABASE_URL to enable data routes")
    else:
        try:
            initialize_database()
            with SessionLocal() as db:
                import_csv_data(db)
        except SQLAlchemyError:
            logger.exception("Database startup or CSV import failed; the API will remain available")
        except RuntimeError:
            logger.exception("Database startup could not proceed; the API will remain available")
    yield


app = FastAPI(title=APPLICATION_NAME, version="1.0.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

for route_module in (dashboard, products, inventory, customers, recommendations, campaigns):
    app.include_router(route_module.router)


@app.exception_handler(SQLAlchemyError)
async def database_error_handler(_: Request, exc: SQLAlchemyError) -> JSONResponse:
    logger.error("Unhandled database error: %s", exc, exc_info=True)
    return JSONResponse(status_code=503, content={"detail": "Database operation failed"})


@app.get("/")
def root() -> dict[str, str]:
    return {"application_name": APPLICATION_NAME, "message": "PromoAlign AI backend"}


@app.get("/api/health", response_model=HealthResponse)
def health() -> HealthResponse:
    database_ok = check_database_connection()
    return HealthResponse(
        status="healthy" if database_ok else "degraded",
        application_name=APPLICATION_NAME,
        database_status="connected" if database_ok else "unavailable",
    )