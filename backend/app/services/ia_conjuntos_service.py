from __future__ import annotations

import logging
from datetime import datetime

from app.providers.base import CatalogAIProvider, ConjuntoSugerido, ProviderError
from app.services.conjunto_catalogo import (
    ConjuntoCatalogoItem,
    id_estable,
)
from app.utils.text import normalize_text

logger = logging.getLogger(__name__)

MINIMO_CARACTERES = 3


class IAConjuntosService:
    """Resuelve conjuntos que no están en el catálogo Excel usando un modelo de IA."""

    def __init__(self, provider: CatalogAIProvider | None = None) -> None:
        self.provider = provider
        self._cache: dict[str, list[ConjuntoCatalogoItem]] = {}

    @property
    def habilitado(self) -> bool:
        return self.provider is not None

    async def buscar_items(
        self,
        consulta: str,
        limit: int = 8,
    ) -> list[ConjuntoCatalogoItem]:
        texto = normalize_text(consulta)
        if self.provider is None or len(texto) < MINIMO_CARACTERES:
            return []

        clave = f"{texto}|{limit}"
        if clave in self._cache:
            return self._cache[clave]

        try:
            sugerencias = await self.provider.buscar_conjuntos(consulta, limit)
        except ProviderError:
            logger.warning(
                "La búsqueda por IA no está disponible; se continúa sin ella."
            )
            return []

        items = [
            self._a_item(sugerencia)
            for sugerencia in sugerencias[:limit]
            if sugerencia.nombre.strip()
        ]
        if items:
            self._cache[clave] = items
        return items

    async def resolver_con_coordenadas(
        self,
        consulta: str,
    ) -> ConjuntoCatalogoItem | None:
        items = await self.buscar_items(consulta, limit=3)
        for item in items:
            if item.latitud is not None and item.longitud is not None:
                return item
        return None

    @staticmethod
    def _a_item(sugerencia: ConjuntoSugerido) -> ConjuntoCatalogoItem:
        nombre = sugerencia.nombre.strip()
        normalizado = normalize_text(nombre)
        etapa = sugerencia.etapa or 0
        ahora = datetime.now()
        return ConjuntoCatalogoItem(
            id=id_estable(normalizado, etapa),
            nombre=nombre,
            nombre_normalizado=normalizado,
            etapa=etapa,
            etapa_nombre=sugerencia.etapa_nombre,
            referencia=sugerencia.referencia,
            latitud=sugerencia.latitud,
            longitud=sugerencia.longitud,
            activo=True,
            fecha_creacion=ahora,
            fecha_actualizacion=ahora,
            origen="gemini",
            confianza=sugerencia.confianza,
        )
