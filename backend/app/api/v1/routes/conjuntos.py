from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import (
    geocoding_provider,
    get_conjunto_catalogo,
    get_ia_conjuntos_service,
)
from app.database.connection import get_session
from app.providers.base import GeocodingProvider
from app.schemas.conjunto import ConjuntoLista, ConjuntoOut
from app.services.conjunto_catalogo import ConjuntoCatalogoExcel
from app.services.conjunto_service import ConjuntoService
from app.services.geocoding_service import GeocodingService
from app.services.ia_conjuntos_service import IAConjuntosService

router = APIRouter(prefix="/conjuntos", tags=["conjuntos"])


def get_conjunto_service(
    catalogo: ConjuntoCatalogoExcel | None = Depends(get_conjunto_catalogo),
    ia: IAConjuntosService | None = Depends(get_ia_conjuntos_service),
    provider: GeocodingProvider = Depends(geocoding_provider),
) -> ConjuntoService:
    return ConjuntoService(
        catalogo=catalogo,
        ia=ia,
        geocoding=GeocodingService(provider),
    )


@router.get("", response_model=ConjuntoLista, summary="Buscar conjuntos")
async def buscar_conjuntos(
    q: str | None = Query(None, max_length=150),
    etapa: int | None = Query(None, ge=1, le=99),
    limit: int = Query(20, ge=1, le=200),
    session: AsyncSession = Depends(get_session),
    service: ConjuntoService = Depends(get_conjunto_service),
) -> ConjuntoLista:
    items, total = await service.buscar(
        session,
        q=q,
        etapa=etapa,
        limit=limit,
    )
    return ConjuntoLista(
        items=[ConjuntoOut.model_validate(item) for item in items],
        total=total,
        limit=limit,
        etapa=etapa,
    )
