import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.v1.routes import health
from app.api.v1.router import api_router
from app.core.config import get_settings
from app.core.exceptions import register_exception_handlers
from app.core.logging import configure_logging
from app.core.middleware import RequestIdMiddleware
from app.database.connection import check_database, engine
from app.providers.registry import close_providers

logger = logging.getLogger(__name__)
settings = get_settings()


@asynccontextmanager
async def lifespan(_app: FastAPI):
    configure_logging()
    settings.data_dir.mkdir(parents=True, exist_ok=True)

    try:
        await check_database()
        logger.info("Conexión a SQLite verificada en %s", settings.database_url)
    except Exception:
        logger.exception("No fue posible conectar con SQLite al iniciar")
        raise

    yield

    try:
        await close_providers()
    except Exception:
        logger.exception("No fue posible cerrar los proveedores externos")
    await engine.dispose()
    logger.info("Conexión a SQLite cerrada")


app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    description=(
        "API para la gestión de direcciones, optimización de rutas y "
        "actualización dinámica durante el recorrido."
    ),
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["X-Request-ID"],
)
app.add_middleware(RequestIdMiddleware)

register_exception_handlers(app)

app.include_router(health.router, tags=["salud"])
app.include_router(api_router, prefix=settings.api_v1_prefix)


@app.get("/", tags=["raíz"], include_in_schema=False)
async def root() -> dict[str, str]:
    return {
        "nombre": settings.app_name,
        "version": settings.app_version,
        "documentacion": "/docs",
    }
