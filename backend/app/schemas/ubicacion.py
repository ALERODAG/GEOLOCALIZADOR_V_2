from datetime import datetime

from pydantic import BaseModel, Field


class UbicacionInput(BaseModel):
    latitud: float = Field(ge=-90, le=90)
    longitud: float = Field(ge=-180, le=180)
    precision_metros: float | None = Field(default=None, ge=0)
    recorrido_id: int | None = None


class UbicacionOut(BaseModel):
    latitud: float
    longitud: float
    precision_metros: float | None = None
    recorrido_id: int | None = None
    actualizada_en: datetime
