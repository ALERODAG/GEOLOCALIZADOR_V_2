from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class ConjuntoOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    nombre: str
    nombre_normalizado: str
    etapa: int
    etapa_nombre: str | None = None
    referencia: str | None = None
    latitud: float | None = None
    longitud: float | None = None
    activo: bool
    fecha_creacion: datetime
    fecha_actualizacion: datetime
    origen: str | None = None
    confianza: float | None = None


class ConjuntoLista(BaseModel):
    items: list[ConjuntoOut]
    total: int
    limit: int
    etapa: int | None = Field(default=None)
