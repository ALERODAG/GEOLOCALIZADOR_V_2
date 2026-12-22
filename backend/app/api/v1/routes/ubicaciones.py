from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_recorrido_service
from app.core.exceptions import AppError
from app.database.connection import get_session
from app.schemas.ubicacion import UbicacionInput, UbicacionOut
from app.services.recorrido_service import RecorridoService

router = APIRouter(prefix="/ubicacion", tags=["ubicación"])


@router.post(
    "/actualizar",
    response_model=UbicacionOut,
    summary="Actualizar ubicación actual",
)
async def actualizar_ubicacion(
    data: UbicacionInput,
    session: AsyncSession = Depends(get_session),
    service: RecorridoService = Depends(get_recorrido_service),
) -> UbicacionOut:
    return await service.registrar_ubicacion(session, data)


@router.get(
    "/actual",
    response_model=UbicacionOut,
    summary="Consultar última ubicación",
)
async def obtener_ubicacion(
    recorrido_id: int | None = Query(None, ge=1),
    session: AsyncSession = Depends(get_session),
    service: RecorridoService = Depends(get_recorrido_service),
) -> UbicacionOut:
    ubicacion = await service.ubicacion_actual(session, recorrido_id)
    if ubicacion is None:
        raise AppError(
            404,
            "UBICACION_NO_DISPONIBLE",
            "Todavía no se ha registrado una ubicación.",
        )
    return ubicacion
