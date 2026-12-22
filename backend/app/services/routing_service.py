from __future__ import annotations

import asyncio
import logging

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.exceptions import AppError
from app.database.base import utc_now
from app.providers.base import (
    MatrixResult,
    ProviderError,
    RouteResult,
    RoutingProvider,
)
from app.providers.mapbox_provider import build_mapbox_routing_provider
from app.repositories.cache_repository import CacheRepository
from app.utils.text import make_hash, round_coord

logger = logging.getLogger(__name__)

OSRM_MAX_TABLE_COORDINATES = 90
TRAMOS_MATRIZ_MAX_COORDENADAS = 8
TRAMOS_MATRIZ_CONCURRENCIA = 10


class RoutingService:
    def __init__(
        self,
        provider: RoutingProvider,
        cache_repository: CacheRepository | None = None,
    ) -> None:
        self.provider = provider
        self.cache = cache_repository or CacheRepository()
        self.settings = get_settings()

    @classmethod
    def create(cls) -> "RoutingService":
        provider = build_mapbox_routing_provider()
        return cls(provider=provider)

    @staticmethod
    def _rounded(
        coordenadas: list[tuple[float, float]],
    ) -> list[tuple[float, float]]:
        return [
            (round_coord(lat), round_coord(lon))
            for lat, lon in coordenadas
        ]

    def _hash_tramo(
        self,
        origen: tuple[float, float],
        destino: tuple[float, float],
        perfil: str,
        estrategia: str = "matriz",
    ) -> str:
        partes = [
            f"{origen[0]:.5f}",
            f"{origen[1]:.5f}",
            f"{destino[0]:.5f}",
            f"{destino[1]:.5f}",
            perfil,
            self.provider.name,
        ]
        if estrategia != "matriz":
            partes.append(estrategia)
        return make_hash(*partes)

    async def obtener_matriz(
        self,
        session: AsyncSession,
        coordenadas: list[tuple[float, float]],
        perfil: str = "driving",
    ) -> MatrixResult:
        if not coordenadas:
            return MatrixResult([], [], self.provider.name)
        if len(coordenadas) == 1:
            return MatrixResult([[0.0]], [[0.0]], self.provider.name)

        rounded = self._rounded(coordenadas)
        hashes: dict[tuple[int, int], str] = {}
        all_hashes: list[str] = []
        for i in range(len(rounded)):
            for j in range(len(rounded)):
                if i == j:
                    continue
                key = self._hash_tramo(rounded[i], rounded[j], perfil)
                hashes[(i, j)] = key
                all_hashes.append(key)

        cached = await self.cache.get_tramos(
            session,
            all_hashes,
            self.settings.routes_cache_ttl_days,
        )

        if len(cached) == len(set(all_hashes)):
            return self._build_from_cache(rounded, hashes, cached)

        result = await self._solicitar_matriz(coordenadas, perfil)
        await self._guardar_tramos(session, rounded, hashes, cached, result, perfil)
        return result

    async def obtener_matriz_para_optimizacion(
        self,
        session: AsyncSession,
        coordenadas: list[tuple[float, float]],
        perfil: str = "driving",
        rapido: bool = False,
    ) -> MatrixResult:
        if not rapido and len(coordenadas) <= TRAMOS_MATRIZ_MAX_COORDENADAS:
            return await self.obtener_matriz_por_tramos(
                session,
                coordenadas,
                perfil,
            )
        return await self.obtener_matriz(session, coordenadas, perfil)

    async def obtener_matriz_por_tramos(
        self,
        session: AsyncSession,
        coordenadas: list[tuple[float, float]],
        perfil: str = "driving",
    ) -> MatrixResult:
        if not coordenadas:
            return MatrixResult([], [], self.provider.name)
        if len(coordenadas) == 1:
            return MatrixResult([[0.0]], [[0.0]], self.provider.name)

        rounded = self._rounded(coordenadas)
        hashes: dict[tuple[int, int], str] = {}
        all_hashes: list[str] = []
        for i in range(len(rounded)):
            for j in range(len(rounded)):
                if i == j:
                    continue
                key = self._hash_tramo(
                    rounded[i],
                    rounded[j],
                    perfil,
                    "tramos",
                )
                hashes[(i, j)] = key
                all_hashes.append(key)

        cached = await self.cache.get_tramos(
            session,
            all_hashes,
            self.settings.routes_cache_ttl_days,
        )
        valores: dict[str, tuple[float, float]] = {
            key: (
                float(row.distancia_metros),
                float(row.duracion_segundos),
            )
            for key, row in cached.items()
        }
        faltantes = [
            (i, j, key)
            for (i, j), key in hashes.items()
            if key not in valores
        ]
        if faltantes:
            nuevos = await self._solicitar_tramos(
                coordenadas,
                faltantes,
                perfil,
            )
            valores.update(nuevos)
            now = utc_now()
            rows = [
                {
                    "origen_latitud": rounded[i][0],
                    "origen_longitud": rounded[i][1],
                    "destino_latitud": rounded[j][0],
                    "destino_longitud": rounded[j][1],
                    "distancia_metros": int(round(nuevos[key][0])),
                    "duracion_segundos": int(round(nuevos[key][1])),
                    "proveedor": self.provider.name,
                    "perfil": perfil,
                    "hash_tramo": key,
                    "fecha_actualizacion": now,
                }
                for i, j, key in faltantes
                if key in nuevos
            ]
            await self.cache.upsert_tramos(session, rows)

        size = len(rounded)
        distances = [[0.0] * size for _ in range(size)]
        durations = [[0.0] * size for _ in range(size)]
        for (i, j), key in hashes.items():
            distances[i][j], durations[i][j] = valores[key]
        return MatrixResult(distances, durations, self.provider.name)

    async def _solicitar_tramos(
        self,
        coordenadas: list[tuple[float, float]],
        faltantes: list[tuple[int, int, str]],
        perfil: str,
    ) -> dict[str, tuple[float, float]]:
        semaforo = asyncio.Semaphore(TRAMOS_MATRIZ_CONCURRENCIA)

        async def solicitar(
            i: int,
            j: int,
            key: str,
        ) -> tuple[str, tuple[float, float]] | ProviderError:
            async with semaforo:
                try:
                    result = await self.provider.route(
                        [coordenadas[i], coordenadas[j]],
                        perfil,
                    )
                except ProviderError as exc:
                    return exc
                return key, (
                    float(int(round(result.distancia_metros))),
                    float(int(round(result.duracion_segundos))),
                )

        resultados = await asyncio.gather(
            *(solicitar(i, j, key) for i, j, key in faltantes),
            return_exceptions=True,
        )
        valores: dict[str, tuple[float, float]] = {}
        for item in resultados:
            if isinstance(item, ProviderError):
                raise AppError(
                    502,
                    "PROVEEDOR_RUTAS_NO_DISPONIBLE",
                    "El servicio de rutas no está disponible en este momento.",
                ) from item
            if isinstance(item, BaseException):
                raise item
            key, value = item
            valores[key] = value
        return valores

    def _build_from_cache(
        self,
        rounded: list[tuple[float, float]],
        hashes: dict[tuple[int, int], str],
        cached,
    ) -> MatrixResult:
        size = len(rounded)
        distances = [[0.0] * size for _ in range(size)]
        durations = [[0.0] * size for _ in range(size)]
        for (i, j), key in hashes.items():
            row = cached[key]
            distances[i][j] = float(row.distancia_metros)
            durations[i][j] = float(row.duracion_segundos)
        return MatrixResult(distances, durations, self.provider.name)

    async def _solicitar_matriz(
        self,
        coordenadas: list[tuple[float, float]],
        perfil: str,
    ) -> MatrixResult:
        try:
            if len(coordenadas) <= OSRM_MAX_TABLE_COORDINATES:
                return self._normalizar_matriz(
                    await self.provider.matrix(coordenadas, perfil)
                )
            return await self._solicitar_matriz_por_bloques(coordenadas, perfil)
        except ProviderError as exc:
            raise AppError(
                502,
                "PROVEEDOR_RUTAS_NO_DISPONIBLE",
                "El servicio de rutas no está disponible en este momento.",
            ) from exc

    async def _solicitar_matriz_por_bloques(
        self,
        coordenadas: list[tuple[float, float]],
        perfil: str,
    ) -> MatrixResult:
        size = len(coordenadas)
        distances = [[0.0] * size for _ in range(size)]
        durations = [[0.0] * size for _ in range(size)]
        estimada = False
        bloque = max(1, OSRM_MAX_TABLE_COORDINATES // 2)

        for inicio_filas in range(0, size, bloque):
            fin_filas = min(inicio_filas + bloque, size)
            filas = list(range(inicio_filas, fin_filas))
            for inicio_columnas in range(0, size, bloque):
                fin_columnas = min(inicio_columnas + bloque, size)
                columnas = list(range(inicio_columnas, fin_columnas))
                indices = list(dict.fromkeys(filas + columnas))
                posicion = {global_i: local_i for local_i, global_i in enumerate(indices)}
                matrix = self._normalizar_matriz(
                    await self.provider.matrix(
                        [coordenadas[indice] for indice in indices],
                        perfil,
                        fuentes=[posicion[indice] for indice in filas],
                        destinos=[posicion[indice] for indice in columnas],
                    )
                )
                estimada = estimada or matrix.estimada
                for local_i, global_i in enumerate(filas):
                    for local_j, global_j in enumerate(columnas):
                        distances[global_i][global_j] = matrix.distancias[local_i][local_j]
                        durations[global_i][global_j] = matrix.duraciones[local_i][local_j]

        return MatrixResult(distances, durations, self.provider.name, estimada)

    @staticmethod
    def _normalizar_matriz(matrix: MatrixResult) -> MatrixResult:
        distances = [
            [float(int(round(value))) for value in row]
            for row in matrix.distancias
        ]
        durations = [
            [float(int(round(value))) for value in row]
            for row in matrix.duraciones
        ]
        return MatrixResult(
            distances,
            durations,
            matrix.proveedor,
            matrix.estimada,
        )

    async def _guardar_tramos(
        self,
        session: AsyncSession,
        rounded: list[tuple[float, float]],
        hashes: dict[tuple[int, int], str],
        cached,
        result: MatrixResult,
        perfil: str,
    ) -> None:
        now = utc_now()
        rows: list[dict] = []
        for (i, j), key in hashes.items():
            if key in cached:
                continue
            rows.append(
                {
                    "origen_latitud": rounded[i][0],
                    "origen_longitud": rounded[i][1],
                    "destino_latitud": rounded[j][0],
                    "destino_longitud": rounded[j][1],
                    "distancia_metros": int(round(result.distancias[i][j])),
                    "duracion_segundos": int(round(result.duraciones[i][j])),
                    "proveedor": self.provider.name,
                    "perfil": perfil,
                    "hash_tramo": key,
                    "fecha_actualizacion": now,
                }
            )
        await self.cache.upsert_tramos(session, rows)

    async def obtener_ruta(
        self,
        coordenadas: list[tuple[float, float]],
        perfil: str = "driving",
    ) -> RouteResult:
        try:
            return await self.provider.route(coordenadas, perfil)
        except ProviderError as exc:
            raise AppError(
                502,
                "PROVEEDOR_RUTAS_NO_DISPONIBLE",
                "El servicio de rutas no está disponible en este momento.",
            ) from exc
