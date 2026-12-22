from collections.abc import Awaitable, Callable

from fastapi import APIRouter, Depends, Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_recorrido_service
from app.core.exceptions import AppError
from app.database.connection import get_session
from app.schemas.recorrido import (
    AccionRecorrido,
    AgregarDestinoRequest,
    MarcarVisitadoRequest,
    OptimizarRequest,
    RecorridoCreate,
    RecorridoLista,
    RecorridoOut,
    RecorridoUpdate,
    RutaOut,
)
from app.services.recorrido_service import RecorridoService

router = APIRouter(prefix="/recorridos", tags=["recorridos"])


async def _con_fallback(
    call: Callable[[], Awaitable[RutaOut]],
    *,
    session: AsyncSession,
    recorrido_id: int,
    service: RecorridoService,
) -> RutaOut:
    try:
        return await call()
    except AppError as exc:
        if exc.code != "PROVEEDOR_RUTAS_NO_DISPONIBLE":
            raise
        recorrido = await service.obtener(session, recorrido_id)
        if not recorrido.geometria:
            raise
        return await service.ruta_con_advertencia(
            session,
            recorrido_id,
            exc.message,
        )


@router.post(
    "",
    response_model=RecorridoOut,
    status_code=201,
    summary="Crear recorrido",
)
async def crear_recorrido(
    data: RecorridoCreate,
    session: AsyncSession = Depends(get_session),
    service: RecorridoService = Depends(get_recorrido_service),
) -> RecorridoOut:
    return await service.crear(session, data)


@router.get("", response_model=RecorridoLista, summary="Listar recorridos")
async def listar_recorridos(
    session: AsyncSession = Depends(get_session),
    service: RecorridoService = Depends(get_recorrido_service),
) -> RecorridoLista:
    items = await service.listar(session)
    return RecorridoLista(items=items, total=len(items))


@router.get(
    "/{recorrido_id}",
    response_model=RecorridoOut,
    summary="Obtener recorrido",
)
async def obtener_recorrido(
    recorrido_id: int,
    session: AsyncSession = Depends(get_session),
    service: RecorridoService = Depends(get_recorrido_service),
) -> RecorridoOut:
    return await service.obtener_out(session, recorrido_id)


@router.put(
    "/{recorrido_id}",
    response_model=RecorridoOut,
    summary="Actualizar recorrido",
)
async def actualizar_recorrido(
    recorrido_id: int,
    data: RecorridoUpdate,
    session: AsyncSession = Depends(get_session),
    service: RecorridoService = Depends(get_recorrido_service),
) -> RecorridoOut:
    return await service.actualizar(session, recorrido_id, data)


@router.delete(
    "/{recorrido_id}",
    status_code=204,
    summary="Eliminar recorrido",
)
async def eliminar_recorrido(
    recorrido_id: int,
    session: AsyncSession = Depends(get_session),
    service: RecorridoService = Depends(get_recorrido_service),
) -> Response:
    await service.eliminar(session, recorrido_id)
    return Response(status_code=204)


@router.post(
    "/{recorrido_id}/optimizar",
    response_model=RutaOut,
    summary="Optimizar recorrido",
)
async def optimizar_recorrido(
    recorrido_id: int,
    data: OptimizarRequest | None = None,
    session: AsyncSession = Depends(get_session),
    service: RecorridoService = Depends(get_recorrido_service),
) -> RutaOut:
    payload = data or OptimizarRequest()
    return await _con_fallback(
        lambda: service.optimizar(
            session,
            recorrido_id,
            ubicacion=payload.ubicacion,
            version_esperada=payload.version_esperada,
        ),
        session=session,
        recorrido_id=recorrido_id,
        service=service,
    )


@router.post(
    "/{recorrido_id}/agregar-destino",
    response_model=RutaOut,
    summary="Agregar destino a un recorrido",
)
async def agregar_destino(
    recorrido_id: int,
    data: AgregarDestinoRequest,
    session: AsyncSession = Depends(get_session),
    service: RecorridoService = Depends(get_recorrido_service),
) -> RutaOut:
    return await _con_fallback(
        lambda: service.agregar_destino(
            session,
            recorrido_id,
            data.direccion_id,
            ubicacion=data.ubicacion,
            version_esperada=data.version_esperada,
        ),
        session=session,
        recorrido_id=recorrido_id,
        service=service,
    )


@router.delete(
    "/{recorrido_id}/destinos/{direccion_id}",
    response_model=RutaOut,
    summary="Eliminar destino de un recorrido",
)
async def eliminar_destino(
    recorrido_id: int,
    direccion_id: int,
    data: AccionRecorrido | None = None,
    session: AsyncSession = Depends(get_session),
    service: RecorridoService = Depends(get_recorrido_service),
) -> RutaOut:
    payload = data or AccionRecorrido()
    return await _con_fallback(
        lambda: service.eliminar_destino(
            session,
            recorrido_id,
            direccion_id,
            ubicacion=payload.ubicacion,
            version_esperada=payload.version_esperada,
        ),
        session=session,
        recorrido_id=recorrido_id,
        service=service,
    )


@router.post(
    "/{recorrido_id}/marcar-visitado",
    response_model=RutaOut,
    summary="Marcar destino como visitado",
)
async def marcar_visitado(
    recorrido_id: int,
    data: MarcarVisitadoRequest,
    session: AsyncSession = Depends(get_session),
    service: RecorridoService = Depends(get_recorrido_service),
) -> RutaOut:
    return await _con_fallback(
        lambda: service.marcar_visitado(
            session,
            recorrido_id,
            data.direccion_id,
            ubicacion=data.ubicacion,
            version_esperada=data.version_esperada,
        ),
        session=session,
        recorrido_id=recorrido_id,
        service=service,
    )


@router.post(
    "/{recorrido_id}/recalcular",
    response_model=RutaOut,
    summary="Recalcular recorrido desde la ubicación actual",
)
async def recalcular_recorrido(
    recorrido_id: int,
    data: OptimizarRequest | None = None,
    session: AsyncSession = Depends(get_session),
    service: RecorridoService = Depends(get_recorrido_service),
) -> RutaOut:
    payload = data or OptimizarRequest()
    return await _con_fallback(
        lambda: service.optimizar(
            session,
            recorrido_id,
            ubicacion=payload.ubicacion,
            version_esperada=payload.version_esperada,
            rapido=True,
        ),
        session=session,
        recorrido_id=recorrido_id,
        service=service,
    )


@router.get(
    "/{recorrido_id}/ruta",
    response_model=RutaOut,
    summary="Obtener ruta actual",
)
async def obtener_ruta(
    recorrido_id: int,
    session: AsyncSession = Depends(get_session),
    service: RecorridoService = Depends(get_recorrido_service),
) -> RutaOut:
    return await service.obtener_ruta(session, recorrido_id)
