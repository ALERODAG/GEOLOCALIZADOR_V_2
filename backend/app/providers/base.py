from dataclasses import dataclass, field
from typing import Protocol


class ProviderError(Exception):
    """Error de comunicación o respuesta de un proveedor externo."""


@dataclass(frozen=True)
class GeocodeResult:
    direccion_normalizada: str
    latitud: float
    longitud: float
    proveedor: str
    identificador: str | None = None
    ciudad: str | None = None
    departamento: str | None = None
    pais: str | None = None
    confianza: float | None = None


@dataclass(frozen=True)
class AddressSugerida:
    direccion_normalizada: str | None = None
    latitud: float | None = None
    longitud: float | None = None
    confianza: float = 0.0


@dataclass(frozen=True)
class ConjuntoSugerido:
    nombre: str
    etapa: int | None = None
    etapa_nombre: str | None = None
    referencia: str | None = None
    latitud: float | None = None
    longitud: float | None = None
    confianza: float = 0.0


@dataclass
class MatrixResult:
    distancias: list[list[float]]
    duraciones: list[list[float]]
    proveedor: str
    estimada: bool = False


@dataclass
class RouteLeg:
    distancia_metros: int
    duracion_segundos: int


@dataclass
class RouteResult:
    distancia_metros: int
    duracion_segundos: int
    geometria: dict | None
    tramos: list[RouteLeg] = field(default_factory=list)
    proveedor: str = "osrm"


class GeocodingProvider(Protocol):
    name: str

    async def geocode(
        self,
        direccion: str,
        ciudad: str | None = None,
        pais: str | None = None,
    ) -> GeocodeResult | None: ...

    async def aclose(self) -> None: ...


class CatalogAIProvider(Protocol):
    name: str

    async def buscar_conjuntos(
        self,
        consulta: str,
        limite: int = 8,
    ) -> list[ConjuntoSugerido]: ...

    async def aclose(self) -> None: ...


class AddressAIProvider(Protocol):
    name: str

    async def geocodificar_direccion(
        self,
        direccion: str,
        ciudad: str | None = None,
        pais: str | None = None,
    ) -> AddressSugerida | None: ...

    async def aclose(self) -> None: ...


class RoutingProvider(Protocol):
    name: str

    async def matrix(
        self,
        coordenadas: list[tuple[float, float]],
        perfil: str = "driving",
        fuentes: list[int] | None = None,
        destinos: list[int] | None = None,
    ) -> MatrixResult: ...

    async def route(
        self,
        coordenadas: list[tuple[float, float]],
        perfil: str = "driving",
    ) -> RouteResult: ...

    async def aclose(self) -> None: ...
