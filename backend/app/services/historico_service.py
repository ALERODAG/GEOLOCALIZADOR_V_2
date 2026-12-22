from __future__ import annotations

import json
import logging

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.reglas import construir_regla, version_de_regla
from app.models.recorrido_calculo import RecorridoCalculo
from app.providers.base import MatrixResult
from app.repositories.calculo_repository import CalculoRepository
from app.schemas.ubicacion import UbicacionInput
from app.services.optimization_service import OptimizationResult
from app.utils.snapshot import comprimir_json, hash_json

logger = logging.getLogger(__name__)
settings = get_settings()


class HistoricoService:
    def __init__(self, repository: CalculoRepository | None = None) -> None:
        self.repository = repository or CalculoRepository()

    async def registrar_calculo(
        self,
        session: AsyncSession,
        *,
        recorrido,
        origen: UbicacionInput,
        pendientes: list,
        orden_previo: dict[int, int],
        matriz: MatrixResult,
        resultado: OptimizationResult,
        ordenados: list,
        distancia: int,
        duracion: int,
        proveedor_ruta: str | None,
        ruta_estimada: bool,
        geometria: dict | None,
        tramos: list,
        advertencias: list[str],
        rapido: bool = False,
        creado_por: str = "sistema",
    ) -> RecorridoCalculo | None:
        if not settings.historico_habilitado:
            return None

        try:
            regla = construir_regla(
                modalidad=recorrido.modalidad,
                volver_origen=recorrido.volver_origen,
                proveedor=matriz.proveedor,
                time_limit_segundos=settings.optimization_time_limit_seconds,
                max_destinos=settings.optimization_max_destinos,
                rapido=rapido,
                app_version=settings.app_version,
            )
            matriz_payload = {
                "distancias": matriz.distancias,
                "duraciones": matriz.duraciones,
            }
            matriz_hash = hash_json(matriz_payload)
            destinos = [
                {
                    "direccion_id": destino.direccion_id,
                    "nombre": (
                        destino.direccion.nombre if destino.direccion else None
                    ),
                    "latitud": (
                        destino.direccion.latitud if destino.direccion else None
                    ),
                    "longitud": (
                        destino.direccion.longitud if destino.direccion else None
                    ),
                    "orden_visita_previo": orden_previo.get(
                        destino.direccion_id, destino.orden_visita
                    ),
                    "estado_visita": destino.estado_visita,
                }
                for destino in pendientes
            ]
            orden_resultante = [destino.direccion_id for destino in ordenados]

            hash_insumos = hash_json(
                {
                    "origen": [origen.latitud, origen.longitud],
                    "destinos": [
                        [item["direccion_id"], item["latitud"], item["longitud"]]
                        for item in destinos
                    ],
                    "matriz_hash": matriz_hash,
                    "regla": regla,
                }
            )
            hash_resultado = hash_json(
                {
                    "orden": orden_resultante,
                    "distancia": distancia,
                    "tiempo": duracion,
                    "proveedor_ruta": proveedor_ruta,
                    "ruta_estimada": ruta_estimada,
                    "heuristica": resultado.heuristica,
                }
            )

            calculo = RecorridoCalculo(
                recorrido_id=recorrido.id,
                recorrido_nombre=recorrido.nombre,
                version=recorrido.version,
                tipo="operativo",
                regla_version=version_de_regla(regla),
                regla_config=json.dumps(regla, ensure_ascii=False),
                algoritmo_version=str(regla["algoritmo_version"]),
                proveedor_matriz=matriz.proveedor,
                perfil="driving",
                modalidad=recorrido.modalidad,
                volver_origen=recorrido.volver_origen,
                time_limit_segundos=settings.optimization_time_limit_seconds,
                max_destinos=settings.optimization_max_destinos,
                coordenadas_decimales=int(regla["coordenadas_decimales"]),
                origen_latitud=origen.latitud,
                origen_longitud=origen.longitud,
                destinos_snapshot=json.dumps(destinos, ensure_ascii=False),
                matriz_hash=matriz_hash,
                matriz_snapshot=comprimir_json(matriz_payload),
                matriz_estimada=matriz.estimada,
                orden_resultante=json.dumps(
                    orden_resultante, ensure_ascii=False
                ),
                distancia_total=distancia,
                tiempo_estimado=duracion,
                proveedor_ruta=proveedor_ruta,
                ruta_estimada=ruta_estimada,
                geometria=(
                    json.dumps(geometria, ensure_ascii=False)
                    if geometria is not None
                    else None
                ),
                tramos=(
                    json.dumps(tramos, ensure_ascii=False) if tramos else None
                ),
                advertencias=json.dumps(advertencias, ensure_ascii=False),
                hash_insumos=hash_insumos,
                hash_resultado=hash_resultado,
                creado_por=creado_por,
            )

            async with session.begin_nested():
                await self.repository.add_calculo(session, calculo)
            return calculo
        except Exception:
            logger.exception("No fue posible registrar el cálculo histórico")
            return None
