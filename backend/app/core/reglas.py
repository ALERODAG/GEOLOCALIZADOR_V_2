from __future__ import annotations

from typing import Any

from app.utils.snapshot import hash_json

ALGORITHM_VERSION = "1"
COORDENADAS_DECIMALES = 5


def construir_regla(
    *,
    modalidad: str,
    volver_origen: bool,
    proveedor: str,
    perfil: str = "driving",
    time_limit_segundos: int,
    max_destinos: int,
    rapido: bool = False,
    app_version: str | None = None,
    algoritmo_version: str = ALGORITHM_VERSION,
    coordenadas_decimales: int = COORDENADAS_DECIMALES,
) -> dict[str, Any]:
    return {
        "algoritmo": "optimizacion-rutas",
        "algoritmo_version": algoritmo_version,
        "app_version": app_version,
        "modalidad": modalidad,
        "volver_origen": volver_origen,
        "proveedor": proveedor,
        "perfil": perfil,
        "time_limit_segundos": time_limit_segundos,
        "max_destinos": max_destinos,
        "rapido": rapido,
        "coordenadas_decimales": coordenadas_decimales,
    }


def version_de_regla(regla: dict[str, Any]) -> str:
    algoritmo = regla.get("algoritmo_version", ALGORITHM_VERSION)
    return f"v{algoritmo}-{hash_json(regla)[:12]}"
