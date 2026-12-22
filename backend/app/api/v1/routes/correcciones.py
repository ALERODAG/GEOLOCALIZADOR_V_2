from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_correccion_service
from app.database.connection import get_session
from app.schemas.correccion import (
    ActorRequest,
    CalculoLista,
    CalculoOut,
    CorreccionCreate,
    CorreccionDetalleOut,
    CorreccionLista,
    CorreccionOut,
    EstadoCorreccion,
    RechazoRequest,
)
from app.services.correccion_service import CorreccionService

recorridos_router = APIRouter(prefix="/recorridos", tags=["historico"])
correcciones_router = APIRouter(prefix="/correcciones", tags=["historico"])


@recorridos_router.get(
    "/{recorrido_id}/calculos",
    response_model=CalculoLista,
    summary="Listar cálculos históricos de un recorrido",
)
async def listar_calculos(
    recorrido_id: int,
    session: AsyncSession = Depends(get_session),
    service: CorreccionService = Depends(get_correccion_service),
) -> CalculoLista:
    return await service.listar_calculos(session, recorrido_id)


@recorridos_router.get(
    "/{recorrido_id}/calculos/{calculo_id}",
    response_model=CalculoOut,
    summary="Obtener un cálculo histórico",
)
async def obtener_calculo(
    recorrido_id: int,
    calculo_id: int,
    session: AsyncSession = Depends(get_session),
    service: CorreccionService = Depends(get_correccion_service),
) -> CalculoOut:
    return await service.obtener_calculo(session, recorrido_id, calculo_id)


@recorridos_router.post(
    "/{recorrido_id}/correcciones",
    response_model=CorreccionOut,
    status_code=201,
    summary="Proponer una corrección de un cálculo histórico",
)
async def proponer_correccion(
    recorrido_id: int,
    data: CorreccionCreate,
    session: AsyncSession = Depends(get_session),
    service: CorreccionService = Depends(get_correccion_service),
) -> CorreccionOut:
    return await service.proponer(session, recorrido_id, data)


@correcciones_router.get(
    "",
    response_model=CorreccionLista,
    summary="Listar correcciones",
)
async def listar_correcciones(
    estado: EstadoCorreccion | None = None,
    session: AsyncSession = Depends(get_session),
    service: CorreccionService = Depends(get_correccion_service),
) -> CorreccionLista:
    return await service.listar(session, estado)


@correcciones_router.get(
    "/{correccion_id}",
    response_model=CorreccionDetalleOut,
    summary="Obtener una corrección con su bitácora",
)
async def obtener_correccion(
    correccion_id: int,
    session: AsyncSession = Depends(get_session),
    service: CorreccionService = Depends(get_correccion_service),
) -> CorreccionDetalleOut:
    return await service.obtener(session, correccion_id)


@correcciones_router.post(
    "/{correccion_id}/aprobar",
    response_model=CorreccionOut,
    summary="Aprobar una corrección propuesta",
)
async def aprobar_correccion(
    correccion_id: int,
    data: ActorRequest,
    session: AsyncSession = Depends(get_session),
    service: CorreccionService = Depends(get_correccion_service),
) -> CorreccionOut:
    return await service.aprobar(
        session,
        correccion_id,
        actor=data.actor,
        observaciones=data.observaciones,
    )


@correcciones_router.post(
    "/{correccion_id}/rechazar",
    response_model=CorreccionOut,
    summary="Rechazar una corrección",
)
async def rechazar_correccion(
    correccion_id: int,
    data: RechazoRequest,
    session: AsyncSession = Depends(get_session),
    service: CorreccionService = Depends(get_correccion_service),
) -> CorreccionOut:
    return await service.rechazar(
        session,
        correccion_id,
        actor=data.actor,
        motivo=data.motivo,
    )


@correcciones_router.post(
    "/{correccion_id}/aplicar",
    response_model=CorreccionOut,
    summary="Aplicar una corrección aprobada",
)
async def aplicar_correccion(
    correccion_id: int,
    data: ActorRequest,
    session: AsyncSession = Depends(get_session),
    service: CorreccionService = Depends(get_correccion_service),
) -> CorreccionOut:
    return await service.aplicar(
        session,
        correccion_id,
        actor=data.actor,
        observaciones=data.observaciones,
    )


@correcciones_router.post(
    "/{correccion_id}/revertir",
    response_model=CorreccionOut,
    summary="Revertir una corrección aplicada",
)
async def revertir_correccion(
    correccion_id: int,
    data: RechazoRequest,
    session: AsyncSession = Depends(get_session),
    service: CorreccionService = Depends(get_correccion_service),
) -> CorreccionOut:
    return await service.revertir(
        session,
        correccion_id,
        actor=data.actor,
        motivo=data.motivo,
    )
