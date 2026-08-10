from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.core.config import settings
from app.core.exceptions import (
    general_exception_handler,
    http_exception_handler,
    validation_exception_handler,
)
from app.core.logger import logger
from app.database.init_db import create_database
from api.statement import router as statement_router
from api.prices import router as prices_router


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("Starting StatGen API...")
    create_database()
    logger.info("Database Ready")
    yield
    logger.info("Stopping StatGen API...")


app = FastAPI(
    title=settings.APP_NAME,
    version=settings.VERSION,
    lifespan=lifespan,
    description="AI Powered Bank Statement Generator",
)

app.include_router(statement_router)
app.include_router(prices_router)
app.mount("/static", StaticFiles(directory=Path(__file__).parent / "static"), name="static")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.add_exception_handler(StarletteHTTPException, http_exception_handler)
app.add_exception_handler(RequestValidationError, validation_exception_handler)
app.add_exception_handler(Exception, general_exception_handler)


@app.get("/")
async def home():
    return FileResponse(Path(__file__).parent / "static" / "index.html")


@app.get("/styles.css", include_in_schema=False)
async def styles():
    return FileResponse(Path(__file__).parent / "static" / "styles.css")


@app.get("/app.js", include_in_schema=False)
async def scripts():
    return FileResponse(Path(__file__).parent / "static" / "app.js")


@app.get("/health")
async def health():
    return {
        "success": True,
        "status": "Healthy",
    }
