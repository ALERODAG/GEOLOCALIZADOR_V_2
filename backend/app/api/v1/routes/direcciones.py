from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_address_service
from app.database.connection import get_session
from app.schemas.direccion import (
    DireccionCreate,
    DireccionLista,
    DireccionOut,
    DireccionUpdate,
)
from app.services.address_service import AddressService

router = APIRouter(prefix="/direcciones", tags=["direcciones"])


async def _listar(
    *,
    session: AsyncSession,
    service: AddressService,
    page: int,
    limit: int,
    q: str | None,
    activo: bool | None,
) -> DireccionLista:
    items, total = await service.listar(
        session,
        page=page,
        limit=limit,
        q=q,
        activo=activo,
    )
    return DireccionLista(
        items=[DireccionOut.model_validate(item) for item in items],
        total=total,
        page=page,
        limit=limit,
    )


@router.get("", response_model=DireccionLista, summary="Listar direcciones")
async def listar_direcciones(
    page: int = Query(1, ge=1),
    limit: int = Query(50, ge=1, le=200),
    q: str | None = Query(None, max_length=200),
    activo: bool | None = True,
    session: AsyncSession = Depends(get_session),
    service: AddressService = Depends(get_address_service),
) -> DireccionLista:
    return await _listar(
        session=session,
        service=service,
        page=page,
        limit=limit,
        q=q,
        activo=activo,
    )


@router.get("/buscar", response_model=DireccionLista, summary="Buscar direcciones")
async def buscar_direcciones(
    q: str = Query(..., min_length=1, max_length=200),
    page: int = Query(1, ge=1),
    limit: int = Query(50, ge=1, le=200),
    session: AsyncSession = Depends(get_session),
    service: AddressService = Depends(get_address_service),
) -> DireccionLista:
    return await _listar(
        session=session,
        service=service,
        page=page,
        limit=limit,
        q=q,
        activo=True,
    )


@router.get(
    "/{direccion_id}",
    response_model=DireccionOut,
    summary="Obtener dirección",
)
async def obtener_direccion(
    direccion_id: int,
    session: AsyncSession = Depends(get_session),
    service: AddressService = Depends(get_address_service),
) -> DireccionOut:
    direccion = await service.obtener(session, direccion_id)
    return DireccionOut.model_validate(direccion)


@router.post(
    "",
    response_model=DireccionOut,
    status_code=201,
    summary="Registrar dirección",
)
async def crear_direccion(
    data: DireccionCreate,
    session: AsyncSession = Depends(get_session),
    service: AddressService = Depends(get_address_service),
) -> DireccionOut:
    direccion = await service.crear(session, data)
    return DireccionOut.model_validate(direccion)


@router.put(
    "/{direccion_id}",
    response_model=DireccionOut,
    summary="Actualizar dirección",
)
async def actualizar_direccion(
    direccion_id: int,
    data: DireccionUpdate,
    session: AsyncSession = Depends(get_session),
    service: AddressService = Depends(get_address_service),
) -> DireccionOut:
    direccion = await service.actualizar(session, direccion_id, data)
    return DireccionOut.model_validate(direccion)


@router.delete(
    "",
    status_code=204,
    summary="Eliminar todas las direcciones",
)
async def eliminar_todas_las_direcciones(
    session: AsyncSession = Depends(get_session),
    service: AddressService = Depends(get_address_service),
) -> Response:
    await service.limpiar(session)
    return Response(status_code=204)


@router.delete(
    "/{direccion_id}",
    status_code=204,
    summary="Eliminar dirección",
)
async def eliminar_direccion(
    direccion_id: int,
    session: AsyncSession = Depends(get_session),
    service: AddressService = Depends(get_address_service),
) -> Response:
    await service.eliminar(session, direccion_id)
    return Response(status_code=204)
