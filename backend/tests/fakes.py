from app.providers.base import (
    AddressSugerida,
    ConjuntoSugerido,
    GeocodeResult,
    MatrixResult,
    ProviderError,
    RouteLeg,
    RouteResult,
)
from app.utils.geo import haversine_m


class FakeGeocodingProvider:
    name = "fake"

    def __init__(self) -> None:
        self.calls = 0
        self.error = False
        self.empty = False
        self.requires_city = False
        self.forced_result: GeocodeResult | None = None
        self.resolver_solo: str | None = None

    async def geocode(
        self,
        direccion: str,
        ciudad: str | None = None,
        pais: str | None = None,
    ) -> GeocodeResult | None:
        self.calls += 1
        if self.error:
            raise ProviderError("fallo simulado de geocodificación")
        if self.empty and not (
            self.resolver_solo
            and self.resolver_solo.lower() in direccion.lower()
        ):
            return None
        if self.requires_city and not ciudad:
            return None
        if self.forced_result is not None:
            return self.forced_result


        seed = sum(ord(char) for char in f"{direccion}{ciudad}{pais}")
        latitud = 4.60 + (seed % 80) / 1000
        longitud = -74.10 + ((seed // 80) % 80) / 1000
        return GeocodeResult(
            direccion_normalizada=f"{direccion}, {ciudad or ''}".strip(", "),
            latitud=latitud,
            longitud=longitud,
            proveedor=self.name,
            identificador=f"fake-{seed}",
            ciudad=ciudad,
            departamento="Cundinamarca",
            pais=pais or "Colombia",
        )

    async def aclose(self) -> None:
        return None


class FakeCatalogAIProvider:
    name = "gemini"

    def __init__(self) -> None:
        self.consultas: list[str] = []
        self.sugerencias: list[ConjuntoSugerido] = []
        self.error = False
        self.geocode_consultas: list[tuple[str, str | None, str | None]] = []
        self.geocode_result: AddressSugerida | None = None
        self.geocode_error = False

    async def buscar_conjuntos(
        self,
        consulta: str,
        limite: int = 8,
    ) -> list[ConjuntoSugerido]:
        self.consultas.append(consulta)
        if self.error:
            raise ProviderError("fallo simulado de IA")
        return self.sugerencias[:limite]

    async def geocodificar_direccion(
        self,
        direccion: str,
        ciudad: str | None = None,
        pais: str | None = None,
    ) -> AddressSugerida | None:
        self.geocode_consultas.append((direccion, ciudad, pais))
        if self.geocode_error:
            raise ProviderError("fallo simulado de IA de geocodificación")
        return self.geocode_result

    async def aclose(self) -> None:
        return None


class FakeRoutingProvider:
    name = "fake"

    def __init__(self) -> None:
        self.matrix_calls = 0
        self.route_calls = 0
        self.fail_matrix = False
        self.fail_route = False

    async def matrix(
        self,
        coordenadas: list[tuple[float, float]],
        perfil: str = "driving",
        fuentes: list[int] | None = None,
        destinos: list[int] | None = None,
    ) -> MatrixResult:
        self.matrix_calls += 1
        if self.fail_matrix:
            raise ProviderError("fallo simulado de matriz")

        indices_fuentes = list(fuentes) if fuentes is not None else list(
            range(len(coordenadas))
        )
        indices_destinos = list(destinos) if destinos is not None else list(
            range(len(coordenadas))
        )
        distances = [[0.0] * len(indices_destinos) for _ in indices_fuentes]
        durations = [[0.0] * len(indices_destinos) for _ in indices_fuentes]
        for local_i, i in enumerate(indices_fuentes):
            for local_j, j in enumerate(indices_destinos):
                if i == j:
                    continue
                distance = haversine_m(
                    coordenadas[i][0],
                    coordenadas[i][1],
                    coordenadas[j][0],
                    coordenadas[j][1],
                ) * 1.2
                distances[local_i][local_j] = distance
                durations[local_i][local_j] = distance / 12.0
        return MatrixResult(distances, durations, self.name)

    async def route(
        self,
        coordenadas: list[tuple[float, float]],
        perfil: str = "driving",
    ) -> RouteResult:
        self.route_calls += 1
        if self.fail_route:
            raise ProviderError("fallo simulado de ruta")
        if len(coordenadas) < 2:
            return RouteResult(0, 0, None, [], self.name)

        legs = []
        total_distance = 0.0
        total_duration = 0.0
        for i in range(len(coordenadas) - 1):
            distance = (
                haversine_m(
                    coordenadas[i][0],
                    coordenadas[i][1],
                    coordenadas[i + 1][0],
                    coordenadas[i + 1][1],
                )
                * 1.2
            )
            duration = distance / 12.0
            total_distance += distance
            total_duration += duration
            legs.append(
                RouteLeg(
                    distancia_metros=int(round(distance)),
                    duracion_segundos=int(round(duration)),
                )
            )

        geometry = {
            "type": "LineString",
            "coordinates": [[lon, lat] for lat, lon in coordenadas],
        }
        return RouteResult(
            distancia_metros=int(round(total_distance)),
            duracion_segundos=int(round(total_duration)),
            geometria=geometry,
            tramos=legs,
            proveedor=self.name,
        )

    async def aclose(self) -> None:
        return None
