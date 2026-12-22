from __future__ import annotations

import logging

from app.core.config import get_settings
from app.providers.base import AddressAIProvider, AddressSugerida, ProviderError
from app.utils.text import make_hash

logger = logging.getLogger(__name__)

CONFIANZA_MINIMA = 0.5


class IAGeocodingService:
    """Interpreta direcciones con IA para que un servicio de mapas las resuelva."""

    def __init__(self, provider: AddressAIProvider | None = None) -> None:
        self.provider = provider
        self.settings = get_settings()
        self._cache: dict[str, AddressSugerida] = {}

    @property
    def habilitado(self) -> bool:
        return self.provider is not None

    @property
    def name(self) -> str:
        return getattr(self.provider, "name", "gemini")

    def _bbox(self) -> tuple[float, float, float, float] | None:
        try:
            min_lon, min_lat, max_lon, max_lat = (
                float(valor.strip())
                for valor in self.settings.geocoding_bbox.split(",")
            )
        except (AttributeError, ValueError):
            return None
        return min_lon, min_lat, max_lon, max_lat

    def _coordenadas_validas(
        self,
        latitud: float | None,
        longitud: float | None,
    ) -> bool:
        if latitud is None or longitud is None:
            return False
        bbox = self._bbox()
        if bbox is None:
            return True
        min_lon, min_lat, max_lon, max_lat = bbox
        return min_lat <= latitud <= max_lat and min_lon <= longitud <= max_lon

    def _limpiar(self, sugerencia: AddressSugerida) -> AddressSugerida | None:
        normalizada = (sugerencia.direccion_normalizada or "").strip() or None
        confiable = sugerencia.confianza >= CONFIANZA_MINIMA
        if confiable and self._coordenadas_validas(
            sugerencia.latitud,
            sugerencia.longitud,
        ):
            latitud, longitud = sugerencia.latitud, sugerencia.longitud
        else:
            latitud = longitud = None

        if latitud is None and normalizada is None:
            return None
        return AddressSugerida(
            direccion_normalizada=normalizada,
            latitud=latitud,
            longitud=longitud,
            confianza=sugerencia.confianza,
        )

    async def resolver(
        self,
        direccion: str,
        ciudad: str | None = None,
        pais: str | None = None,
    ) -> AddressSugerida | None:
        if self.provider is None or not direccion.strip():
            return None

        clave = make_hash(direccion, ciudad or "", pais or "")
        if clave in self._cache:
            return self._cache[clave]

        try:
            sugerencia = await self.provider.geocodificar_direccion(
                direccion,
                ciudad,
                pais,
            )
        except ProviderError:
            logger.warning(
                "La geocodificación por IA no está disponible; se continúa sin ella."
            )
            return None

        if sugerencia is None:
            return None

        resultado = self._limpiar(sugerencia)
        if resultado is not None and (
            resultado.latitud is not None
            or resultado.direccion_normalizada is not None
        ):
            self._cache[clave] = resultado
        return resultado
