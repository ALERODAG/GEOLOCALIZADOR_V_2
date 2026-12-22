from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field

from app.schemas.recorrido import Modalidad

EstadoCorreccion = Literal[
    "propuesta",
    "aprobada",
    "aplicada",
    "rechazada",
    "revertida",
]
TipoCalculo = Literal["operativo", "correccion"]


class CalculoResumen(BaseModel):
    id: int
    recorrido_id: int | None
    recorrido_nombre: str
    version: int
    tipo: TipoCalculo
    regla_version: str
    modalidad: Modalidad
    volver_origen: bool
    distancia_total: int
    tiempo_estimado: int
    proveedor_ruta: str | None = None
    ruta_estimada: bool
    superado: bool = False
    creado_en: datetime
    creado_por: str


class CalculoOut(CalculoResumen):
    algoritmo_version: str
    regla_config: dict[str, Any]
    proveedor_matriz: str
    perfil: str
    time_limit_segundos: int
    max_destinos: int
    coordenadas_decimales: int
    origen_latitud: float
    origen_longitud: float
    destinos: list[dict[str, Any]] = Field(default_factory=list)
    matriz_hash: str
    matriz_disponible: bool
    matriz_estimada: bool
    orden_resultante: list[int] = Field(default_factory=list)
    advertencias: list[str] = Field(default_factory=list)
    hash_insumos: str
    hash_resultado: str


class CalculoLista(BaseModel):
    items: list[CalculoResumen]
    total: int


class CorreccionCreate(BaseModel):
    motivo: str = Field(min_length=5, max_length=2000)
    calculo_id: int | None = None
    modalidad: Modalidad | None = None
    volver_origen: bool | None = None
    time_limit_segundos: int | None = Field(default=None, ge=1, le=120)
    max_destinos: int | None = Field(default=None, ge=1, le=2000)
    solicitado_por: str = Field(default="usuario", min_length=1, max_length=100)
    observaciones: str | None = Field(default=None, max_length=2000)


class ActorRequest(BaseModel):
    actor: str = Field(default="usuario", min_length=1, max_length=100)
    observaciones: str | None = Field(default=None, max_length=2000)


class RechazoRequest(ActorRequest):
    motivo: str | None = Field(default=None, max_length=2000)


class CorreccionResumen(BaseModel):
    id: int
    recorrido_id: int | None
    calculo_original_id: int
    calculo_corregido_id: int | None
    estado: EstadoCorreccion
    motivo: str
    solicitado_por: str
    aprobado_por: str | None = None
    aplicado_por: str | None = None
    revertido_por: str | None = None
    fecha_solicitud: datetime
    fecha_aprobacion: datetime | None = None
    fecha_aplicacion: datetime | None = None
    fecha_reversion: datetime | None = None


class EventoOut(BaseModel):
    id: int
    accion: str
    actor: str
    detalle: dict[str, Any] = Field(default_factory=dict)
    hash_anterior: str | None = None
    hash_evento: str
    creado_en: datetime


class CorreccionOut(CorreccionResumen):
    observaciones: str | None = None
    regla_original: dict[str, Any]
    regla_corregida: dict[str, Any]
    diff: dict[str, Any]


class CorreccionDetalleOut(CorreccionOut):
    eventos: list[EventoOut] = Field(default_factory=list)


class CorreccionLista(BaseModel):
    items: list[CorreccionResumen]
    total: int
