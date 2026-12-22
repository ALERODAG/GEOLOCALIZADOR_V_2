from __future__ import annotations

from dataclasses import replace

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import AppError
from app.models.conjunto import Conjunto
from app.repositories.conjunto_repository import ConjuntoRepository
from app.services.conjunto_catalogo import (
    ConjuntoCatalogoExcel,
    ConjuntoCatalogoItem,
)
from app.services.geocoding_service import GeocodingService
from app.services.ia_conjuntos_service import IAConjuntosService


class ConjuntoService:
    def __init__(
        self,
        repository: ConjuntoRepository | None = None,
        catalogo: ConjuntoCatalogoExcel | None = None,
        ia: IAConjuntosService | None = None,
        geocoding: GeocodingService | None = None,
    ) -> None:
        self.repository = repository or ConjuntoRepository()
        self.catalogo = catalogo
        self.ia = ia
        self.geocoding = geocoding

    async def buscar(
        self,
        session: AsyncSession,
        *,
        q: str | None = None,
        etapa: int | None = None,
        limit: int = 20,
    ) -> tuple[list[Conjunto | ConjuntoCatalogoItem], int]:
        if self.catalogo is not None and self.catalogo.disponible:
            items, total = self.catalogo.buscar(q=q, etapa=etapa, limit=limit)
        else:
            items, total = await self.repository.search(
                session,
                q=q,
                etapa=etapa,
                limit=limit,
            )

        if total == 0 and q and self.ia is not None and self.ia.habilitado:
            sugeridos = await self.ia.buscar_items(q, limit=limit)
            if etapa is not None:
                sugeridos = [
                    item for item in sugeridos if item.etapa == etapa
                ]
            sugeridos = await self._anclar(session, sugeridos)
            if sugeridos:
                return sugeridos, len(sugeridos)

        return items, total

    async def _anclar(
        self,
        session: AsyncSession,
        sugeridos: list[ConjuntoCatalogoItem],
    ) -> list[ConjuntoCatalogoItem]:
        anclados: list[ConjuntoCatalogoItem] = []
        for item in sugeridos:
            exacto = self._buscar_en_excel(item.nombre_normalizado)
            if exacto is not None:
                anclados.append(exacto)
                continue

            if self.geocoding is not None:
                es_conjunto = item.etapa >= 1
                consulta = (
                    f"Conjunto {item.nombre}"
                    if es_conjunto
                    else f"{item.nombre}, Soacha, Cundinamarca"
                )
                try:
                    geo = await self.geocoding.geocodificar(
                        session,
                        direccion=consulta,
                        ciudad="Soacha",
                        pais="Colombia",
                    )
                except AppError:
                    geo = None
                if geo is not None:
                    usa_mapa = (
                        es_conjunto
                        or item.latitud is None
                        or item.longitud is None
                    )
                    item = replace(
                        item,
                        latitud=geo.latitud if usa_mapa else item.latitud,
                        longitud=geo.longitud if usa_mapa else item.longitud,
                        referencia=(
                            item.referencia or geo.direccion_normalizada
                        ),
                    )
            anclados.append(item)
        return anclados

    def _buscar_en_excel(
        self,
        nombre_normalizado: str,
    ) -> ConjuntoCatalogoItem | None:
        if self.catalogo is None or not self.catalogo.disponible:
            return None
        nombre = nombre_normalizado
        for prefijo in ("conjunto residencial ", "conjunto "):
            if nombre.startswith(prefijo):
                nombre = nombre[len(prefijo):]
                break
        return self.catalogo.get_by_nombre(nombre)
