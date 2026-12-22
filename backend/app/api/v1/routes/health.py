import logging

from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.exceptions import AppError
from app.database.connection import get_session
from app.schemas.comun import HealthResponse

logger = logging.getLogger(__name__)
router = APIRouter()


@router.get(
    "/health",
    response_model=HealthResponse,
    summary="Estado del servicio",
    description="Comprueba que la aplicación y la base de datos SQLite respondan.",
)
async def health_check(session: AsyncSession = Depends(get_session)) -> HealthResponse:
    try:
        await session.execute(text("SELECT 1"))
    except Exception as exc:
        logger.exception("La base de datos no respondió en la comprobación de salud")
        raise AppError(
            status_code=503,
            code="BASE_DATOS_NO_DISPONIBLE",
            message="La base de datos no está disponible.",
        ) from exc

    settings = get_settings()
    return HealthResponse(
        estado="ok",
        base_datos="ok",
        version=settings.app_version,
    )
