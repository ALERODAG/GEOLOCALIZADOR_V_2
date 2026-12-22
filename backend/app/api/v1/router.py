from fastapi import APIRouter

from app.api.v1.routes import (
    conjuntos,
    correcciones,
    direcciones,
    health,
    recorridos,
    ubicaciones,
)

api_router = APIRouter()
api_router.include_router(health.router, tags=["salud"])
api_router.include_router(direcciones.router)
api_router.include_router(conjuntos.router)
api_router.include_router(ubicaciones.router)
api_router.include_router(recorridos.router)
api_router.include_router(correcciones.recorridos_router)
api_router.include_router(correcciones.correcciones_router)

__all__ = ["api_router"]
