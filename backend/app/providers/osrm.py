import logging

import httpx

from app.providers.base import MatrixResult, ProviderError, RouteLeg, RouteResult
from app.utils.geo import haversine_m

logger = logging.getLogger(__name__)


class OSRMRoutingProvider:
    name = "osrm"

    def __init__(self, base_url: str) -> None:
        self._client = httpx.AsyncClient(
            base_url=base_url.rstrip("/"),
            timeout=httpx.Timeout(20.0),
        )

    @staticmethod
    def _coordinates(coordenadas: list[tuple[float, float]]) -> str:
        return ";".join(f"{lon:.7f},{lat:.7f}" for lat, lon in coordenadas)

    async def matrix(
        self,
        coordenadas: list[tuple[float, float]],
        perfil: str = "driving",
        fuentes: list[int] | None = None,
        destinos: list[int] | None = None,
    ) -> MatrixResult:
        if not coordenadas:
            return MatrixResult([], [], self.name)

        indices_fuentes = list(fuentes) if fuentes is not None else list(
            range(len(coordenadas))
        )
        indices_destinos = list(destinos) if destinos is not None else list(
            range(len(coordenadas))
        )
        url = f"/table/v1/{perfil}/{self._coordinates(coordenadas)}"
        params = {"annotations": "distance,duration"}
        if fuentes is not None:
            params["sources"] = ";".join(str(indice) for indice in indices_fuentes)
        if destinos is not None:
            params["destinations"] = ";".join(
                str(indice) for indice in indices_destinos
            )
        try:
            response = await self._client.get(url, params=params)
            response.raise_for_status()
        except httpx.HTTPError as exc:
            logger.warning("Error consultando OSRM table: %s", exc)
            raise ProviderError("No fue posible calcular la matriz con OSRM.") from exc

        data = response.json()
        if data.get("code") != "Ok":
            raise ProviderError(
                f"OSRM respondió con código {data.get('code', 'desconocido')}."
            )

        distances = data.get("distances")
        durations = data.get("durations")
        if not distances or not durations:
            raise ProviderError("OSRM no devolvió una matriz válida.")

        matrix_distances: list[list[float]] = []
        matrix_durations: list[list[float]] = []
        estimated = False

        for local_i, i in enumerate(indices_fuentes):
            distance_row: list[float] = []
            duration_row: list[float] = []
            for local_j, j in enumerate(indices_destinos):
                distance = distances[local_i][local_j]
                duration = durations[local_i][local_j]
                if distance is None or duration is None:
                    estimated = True
                    distance = haversine_m(
                        coordenadas[i][0],
                        coordenadas[i][1],
                        coordenadas[j][0],
                        coordenadas[j][1],
                    ) * 1.35
                    duration = distance / 11.0
                distance_row.append(float(distance))
                duration_row.append(float(duration))
            matrix_distances.append(distance_row)
            matrix_durations.append(duration_row)

        return MatrixResult(
            distancias=matrix_distances,
            duraciones=matrix_durations,
            proveedor=self.name,
            estimada=estimated,
        )

    async def route(
        self,
        coordenadas: list[tuple[float, float]],
        perfil: str = "driving",
    ) -> RouteResult:
        if len(coordenadas) < 2:
            return RouteResult(0, 0, None, [], self.name)

        url = f"/route/v1/{perfil}/{self._coordinates(coordenadas)}"
        try:
            response = await self._client.get(
                url,
                params={
                    "overview": "full",
                    "geometries": "geojson",
                    "steps": "false",
                },
            )
            response.raise_for_status()
        except httpx.HTTPError as exc:
            logger.warning("Error consultando OSRM route: %s", exc)
            raise ProviderError("No fue posible calcular la ruta con OSRM.") from exc

        data = response.json()
        if data.get("code") != "Ok" or not data.get("routes"):
            raise ProviderError(
                f"OSRM respondió con código {data.get('code', 'desconocido')}."
            )

        route = data["routes"][0]
        legs = [
            RouteLeg(
                distancia_metros=int(round(leg.get("distance", 0))),
                duracion_segundos=int(round(leg.get("duration", 0))),
            )
            for leg in route.get("legs", [])
        ]
        return RouteResult(
            distancia_metros=int(round(route.get("distance", 0))),
            duracion_segundos=int(round(route.get("duration", 0))),
            geometria=route.get("geometry"),
            tramos=legs,
            proveedor=self.name,
        )

    async def aclose(self) -> None:
        await self._client.aclose()
