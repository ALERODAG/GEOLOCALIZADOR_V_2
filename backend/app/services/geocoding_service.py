from __future__ import annotations

import logging

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.exceptions import AppError
from app.models.cache_geografico import CacheGeografico
from app.providers.base import GeocodeResult, GeocodingProvider, ProviderError
from app.providers.mapbox_provider import build_mapbox_geocoding_provider
from app.providers.base import AddressSugerida
from app.repositories.cache_repository import CacheRepository
from app.services.ia_geocoding_service import IAGeocodingService
from app.utils.text import make_hash, normalize_text

logger = logging.getLogger(__name__)


class GeocodingService:
    def __init__(
        self,
        provider: GeocodingProvider,
        cache_repository: CacheRepository | None = None,
        ia_service: IAGeocodingService | None = None,
    ) -> None:
        self.provider = provider
        self.cache = cache_repository or CacheRepository()
        self.ia = ia_service
        self.settings = get_settings()

    @classmethod
    def create(cls) -> "GeocodingService":
        provider = build_mapbox_geocoding_provider()
        return cls(provider=provider)

    @staticmethod
    def _query(direccion: str, ciudad: str | None, pais: str | None) -> str:
        return ", ".join(part for part in (direccion, ciudad, pais) if part)

    @staticmethod
    def _candidatos(ciudad: str | None, pais: str | None) -> list[str | None]:
        candidatos: list[str | None] = [ciudad]
        pais_normalizado = (pais or "").strip().lower()
        if not ciudad and pais_normalizado in ("", "colombia", "co"):
            candidatos.extend(["Soacha", "Bogotá"])
        return candidatos

    async def _geocodificar_proveedor(
        self,
        direccion: str,
        candidatos: list[str | None],
        pais: str | None,
        *,
        estricto: bool = True,
    ) -> GeocodeResult | None:
        for candidato in candidatos:
            try:
                resultado = await self.provider.geocode(direccion, candidato, pais)
            except ProviderError as exc:
                if estricto:
                    raise AppError(
                        status_code=502,
                        code="PROVEEDOR_GEOGRAFICO_NO_DISPONIBLE",
                        message="El servicio de geocodificación no está disponible.",
                    ) from exc
                logger.warning(
                    "No fue posible anclar la dirección con el mapa: %s",
                    exc,
                )
                return None
            if resultado is not None:
                return resultado
        return None

    @staticmethod
    def _parece_direccion(texto: str) -> bool:
        normalizado = normalize_text(texto)
        if any(caracter.isdigit() for caracter in normalizado):
            return True
        return any(
            palabra in normalizado
            for palabra in (
                "calle",
                "carrera",
                "cra",
                "cll",
                "avenida",
                "transversal",
                "diagonal",
            )
        )

    async def _anclar_con_mapa(
        self,
        direccion_original: str,
        sugerencia: AddressSugerida,
        candidatos: list[str | None],
        pais: str | None,
    ) -> GeocodeResult | None:
        normalizada = (sugerencia.direccion_normalizada or "").strip()
        if not normalizada:
            return None
        if normalize_text(normalizada) == normalize_text(direccion_original):
            return None
        return await self._geocodificar_proveedor(
            normalizada,
            candidatos,
            pais,
            estricto=False,
        )

    def _de_ia(
        self,
        sugerencia: AddressSugerida,
        consulta: str,
        ciudad: str | None,
        pais: str | None,
    ) -> GeocodeResult | None:
        if sugerencia.latitud is None or sugerencia.longitud is None:
            return None
        return GeocodeResult(
            direccion_normalizada=(
                sugerencia.direccion_normalizada or consulta
            ),
            latitud=sugerencia.latitud,
            longitud=sugerencia.longitud,
            proveedor=self.ia.name if self.ia is not None else "ia",
            ciudad=ciudad,
            pais=pais,
            confianza=sugerencia.confianza,
        )

    async def _desde_cache(
        self,
        session: AsyncSession,
        hash_consulta: str,
    ) -> CacheGeografico | None:
        proveedores = [self.provider.name]
        if (
            self.ia is not None
            and self.ia.habilitado
            and self.ia.name not in proveedores
        ):
            proveedores.append(self.ia.name)
        for proveedor in proveedores:
            cached = await self.cache.get_geocodificacion(
                session,
                hash_consulta,
                proveedor,
                self.settings.geocoding_cache_ttl_days,
            )
            if cached is not None:
                return cached
        return None

    async def geocodificar(
        self,
        session: AsyncSession,
        *,
        direccion: str,
        ciudad: str | None = None,
        pais: str | None = None,
    ) -> GeocodeResult:
        consulta = self._query(direccion, ciudad, pais)
        hash_consulta = make_hash(direccion, ciudad or "", pais or "")

        cached = await self._desde_cache(session, hash_consulta)
        if cached is not None:
            return GeocodeResult(
                direccion_normalizada=cached.direccion_normalizada or consulta,
                latitud=cached.latitud,
                longitud=cached.longitud,
                proveedor=cached.proveedor,
                ciudad=ciudad,
                pais=pais,
            )

        candidatos = self._candidatos(ciudad, pais)
        result = await self._geocodificar_proveedor(direccion, candidatos, pais)

        if result is None and self.ia is not None and self.ia.habilitado:
            sugerencia = await self.ia.resolver(direccion, ciudad, pais)
            if sugerencia is not None:
                anclado = await self._anclar_con_mapa(
                    direccion,
                    sugerencia,
                    candidatos,
                    pais,
                )
                de_ia = self._de_ia(sugerencia, consulta, ciudad, pais)
                if self._parece_direccion(direccion):
                    result = anclado or de_ia
                else:
                    result = de_ia or anclado

        if result is None:
            raise AppError(
                status_code=422,
                code="DIRECCION_NO_ENCONTRADA",
                message="No fue posible encontrar coordenadas para la dirección.",
                details=[consulta],
            )


        await self.cache.upsert_geocodificacion(
            session,
            hash_consulta=hash_consulta,
            direccion_consultada=consulta,
            direccion_normalizada=result.direccion_normalizada,
            latitud=result.latitud,
            longitud=result.longitud,
            proveedor=result.proveedor,
        )
        return result
