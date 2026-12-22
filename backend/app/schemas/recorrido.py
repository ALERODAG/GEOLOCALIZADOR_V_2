from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.direccion import DireccionResumen
from app.schemas.ubicacion import UbicacionInput

Modalidad = Literal["distancia", "tiempo"]
EstadoRecorrido = Literal[
    "borrador",
    "planificado",
    "en_curso",
    "pausado",
    "finalizado",
    "cancelado",
]
EstadoVisita = Literal["pendiente", "visitado", "omitido"]


class RecorridoCreate(BaseModel):
    nombre: str = Field(min_length=1, max_length=150)
    latitud_origen: float = Field(ge=-90, le=90)
    longitud_origen: float = Field(ge=-180, le=180)
    direccion_ids: list[int] = Field(min_length=1, max_length=200)
    modalidad: Modalidad = "distancia"
    volver_origen: bool = False


class RecorridoUpdate(BaseModel):
    nombre: str | None = Field(default=None, min_length=1, max_length=150)
    modalidad: Modalidad | None = None
    volver_origen: bool | None = None
    estado: EstadoRecorrido | None = None


class AccionRecorrido(BaseModel):
    ubicacion: UbicacionInput | None = None
    version_esperada: int | None = None


class OptimizarRequest(AccionRecorrido):
    pass


class AgregarDestinoRequest(AccionRecorrido):
    direccion_id: int


class MarcarVisitadoRequest(AccionRecorrido):
    direccion_id: int


class DestinoOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    direccion_id: int
    nombre: str
    direccion_original: str
    latitud: float | None
    longitud: float | None
    orden_visita: int
    estado_visita: EstadoVisita
    fecha_visita: datetime | None = None


class RecorridoResumen(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    nombre: str
    estado: EstadoRecorrido
    modalidad: Modalidad
    volver_origen: bool
    latitud_origen: float
    longitud_origen: float
    distancia_total: int
    tiempo_estimado: int
    version: int
    fecha_creacion: datetime
    fecha_actualizacion: datetime
    fecha_finalizacion: datetime | None = None


class RecorridoOut(RecorridoResumen):
    destinos: list[DestinoOut]
    ultima_latitud: float | None = None
    ultima_longitud: float | None = None
    ultima_ubicacion_en: datetime | None = None


class TramoOut(BaseModel):
    distancia_metros: int
    duracion_segundos: int


class DestinoRutaOut(BaseModel):
    direccion_id: int
    nombre: str
    direccion_original: str
    latitud: float
    longitud: float
    orden_visita: int
    estado_visita: EstadoVisita
    es_siguiente: bool = False


class RutaOut(BaseModel):
    recorrido_id: int
    version: int
    estado: EstadoRecorrido
    modalidad: Modalidad
    volver_origen: bool
    latitud_origen: float
    longitud_origen: float
    distancia_total: int
    tiempo_estimado: int
    geometria: dict | None = None
    tramos: list[TramoOut] = Field(default_factory=list)
    destinos: list[DestinoRutaOut] = Field(default_factory=list)
    siguiente_destino: DestinoRutaOut | None = None
    proveedor_ruta: str | None = None
    ruta_estimada: bool = False
    advertencias: list[str] = Field(default_factory=list)
    stale: bool = False
    actualizado_en: datetime


class RecorridoLista(BaseModel):
    items: list[RecorridoResumen]
    total: int
