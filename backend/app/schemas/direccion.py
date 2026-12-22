from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, model_validator


class DireccionBase(BaseModel):
    nombre: str = Field(min_length=1, max_length=150)
    direccion_original: str = Field(min_length=3, max_length=500)
    ciudad: str | None = Field(default=None, max_length=120)
    departamento: str | None = Field(default=None, max_length=120)
    pais: str | None = Field(default=None, max_length=80)
    latitud: float | None = Field(default=None, ge=-90, le=90)
    longitud: float | None = Field(default=None, ge=-180, le=180)
    observaciones: str | None = None


class DireccionCreate(DireccionBase):
    @model_validator(mode="after")
    def validar_coordenadas(self):
        if (self.latitud is None) != (self.longitud is None):
            raise ValueError("Latitud y longitud deben enviarse juntas.")
        return self


class DireccionUpdate(BaseModel):
    nombre: str | None = Field(default=None, min_length=1, max_length=150)
    direccion_original: str | None = Field(default=None, min_length=3, max_length=500)
    ciudad: str | None = Field(default=None, max_length=120)
    departamento: str | None = Field(default=None, max_length=120)
    pais: str | None = Field(default=None, max_length=80)
    latitud: float | None = Field(default=None, ge=-90, le=90)
    longitud: float | None = Field(default=None, ge=-180, le=180)
    observaciones: str | None = None

    @model_validator(mode="after")
    def validar_coordenadas(self):
        if (self.latitud is None) != (self.longitud is None):
            raise ValueError("Latitud y longitud deben enviarse juntas.")
        return self


class DireccionOut(DireccionBase):
    model_config = ConfigDict(from_attributes=True)

    id: int
    direccion_normalizada: str | None = None
    identificador_geografico: str | None = None
    proveedor_geocodificacion: str | None = None
    hash_dedupe: str
    activo: bool
    fecha_creacion: datetime
    fecha_actualizacion: datetime


class DireccionLista(BaseModel):
    items: list[DireccionOut]
    total: int
    page: int
    limit: int


class DireccionResumen(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    nombre: str
    direccion_original: str
    latitud: float | None
    longitud: float | None
