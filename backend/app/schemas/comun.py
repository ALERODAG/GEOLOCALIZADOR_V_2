from typing import Any

from pydantic import BaseModel, Field


class ErrorDetail(BaseModel):
    codigo: str
    mensaje: str
    detalles: list[Any] = Field(default_factory=list)
    request_id: str | None = None


class ErrorResponse(BaseModel):
    error: ErrorDetail


class HealthResponse(BaseModel):
    estado: str
    base_datos: str
    version: str
