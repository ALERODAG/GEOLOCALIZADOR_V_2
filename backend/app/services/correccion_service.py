from __future__ import annotations

import json
import logging
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import AppError
from app.core.reglas import version_de_regla
from app.database.base import utc_now
from app.models.correccion_calculo import CorreccionCalculo
from app.models.correccion_evento import CorreccionEvento
from app.models.recorrido import Recorrido
from app.models.recorrido_calculo import RecorridoCalculo
from app.repositories.calculo_repository import CalculoRepository
from app.repositories.recorrido_repository import RecorridoRepository
from app.schemas.correccion import (
    CalculoLista,
    CalculoOut,
    CalculoResumen,
    CorreccionCreate,
    CorreccionDetalleOut,
    CorreccionLista,
    CorreccionOut,
    CorreccionResumen,
    EventoOut,
)
from app.services.optimization_service import OptimizationResult, OptimizationService
from app.utils.snapshot import descomprimir_json, hash_json

logger = logging.getLogger(__name__)


def _cargar_json(value: str | None, default: Any) -> Any:
    if not value:
        return default
    try:
        return json.loads(value)
    except (TypeError, ValueError):
        return default


class CorreccionService:
    def __init__(
        self,
        *,
        repository: CalculoRepository | None = None,
        recorrido_repository: RecorridoRepository | None = None,
        optimization_service: OptimizationService | None = None,
    ) -> None:
        self.repository = repository or CalculoRepository()
        self.recorridos = recorrido_repository or RecorridoRepository()
        self.optimization = optimization_service or OptimizationService()

    async def _get_recorrido(
        self,
        session: AsyncSession,
        recorrido_id: int,
    ) -> Recorrido:
        recorrido = await self.recorridos.get(session, recorrido_id)
        if recorrido is None:
            raise AppError(404, "RECORRIDO_NO_ENCONTRADO", "El recorrido no existe.")
        return recorrido

    async def listar_calculos(
        self,
        session: AsyncSession,
        recorrido_id: int,
    ) -> CalculoLista:
        await self._get_recorrido(session, recorrido_id)
        calculos = await self.repository.list_calculos(session, recorrido_id)
        superados = await self.repository.calculos_superados(
            session, [calculo.id for calculo in calculos]
        )
        items = [
            self._calculo_resumen(calculo, calculo.id in superados)
            for calculo in calculos
        ]
        return CalculoLista(items=items, total=len(items))

    async def obtener_calculo(
        self,
        session: AsyncSession,
        recorrido_id: int,
        calculo_id: int,
    ) -> CalculoOut:
        await self._get_recorrido(session, recorrido_id)
        calculo = await self.repository.get_calculo(session, calculo_id)
        if calculo is None or calculo.recorrido_id != recorrido_id:
            raise AppError(404, "CALCULO_NO_ENCONTRADO", "El cálculo no existe.")
        superado = await self.repository.correccion_aplicada_para(
            session, calculo.id
        )
        return self._calculo_out(calculo, superado is not None)

    async def proponer(
        self,
        session: AsyncSession,
        recorrido_id: int,
        data: CorreccionCreate,
    ) -> CorreccionOut:
        recorrido = await self._get_recorrido(session, recorrido_id)

        if data.calculo_id is not None:
            calculo = await self.repository.get_calculo(session, data.calculo_id)
            if calculo is None or calculo.recorrido_id != recorrido_id:
                raise AppError(404, "CALCULO_NO_ENCONTRADO", "El cálculo no existe.")
        else:
            calculo = await self.repository.ultimo_calculo(session, recorrido_id)
            if calculo is None:
                raise AppError(
                    404,
                    "CALCULO_NO_ENCONTRADO",
                    "El recorrido aún no tiene cálculos registrados.",
                )

        ya_corregido = await self.repository.correccion_aplicada_para(
            session, calculo.id
        )
        if ya_corregido is not None:
            raise AppError(
                409,
                "CALCULO_YA_CORREGIDO",
                "El cálculo ya tiene una corrección aplicada.",
                [{"correccion_id": ya_corregido.id}],
            )

        matriz = descomprimir_json(calculo.matriz_snapshot)
        if not isinstance(matriz, dict) or "distancias" not in matriz:
            raise AppError(
                409,
                "SNAPSHOT_INCOMPLETO",
                "El cálculo no tiene la matriz necesaria para recalcularse.",
            )

        regla_original = _cargar_json(calculo.regla_config, {})
        regla_corregida = dict(regla_original)
        for campo in (
            "modalidad",
            "volver_origen",
            "time_limit_segundos",
            "max_destinos",
        ):
            valor = getattr(data, campo)
            if valor is not None:
                regla_corregida[campo] = valor

        resultado_original = self._optimizar(
            matriz,
            regla_original,
        )
        resultado_corregido = self._optimizar(
            matriz,
            regla_corregida,
        )

        destinos = _cargar_json(calculo.destinos_snapshot, [])
        direccion_ids = [item["direccion_id"] for item in destinos]
        orden_registrado = _cargar_json(calculo.orden_resultante, [])
        orden_recalculado_original = [
            direccion_ids[indice] for indice in resultado_original.orden
        ]
        orden_corregido = [
            direccion_ids[indice] for indice in resultado_corregido.orden
        ]

        diff = {
            "orden_registrado": orden_registrado,
            "orden_recalculado_regla_original": orden_recalculado_original,
            "orden_corregido": orden_corregido,
            "distancia_registrada_antes": calculo.distancia_total,
            "distancia_recalculada_antes": resultado_original.distancia_metros,
            "distancia_despues": resultado_corregido.distancia_metros,
            "tiempo_registrado_antes": calculo.tiempo_estimado,
            "tiempo_recalculado_antes": resultado_original.duracion_segundos,
            "tiempo_despues": resultado_corregido.duracion_segundos,
            "delta_distancia": (
                resultado_corregido.distancia_metros
                - resultado_original.distancia_metros
            ),
            "delta_tiempo": (
                resultado_corregido.duracion_segundos
                - resultado_original.duracion_segundos
            ),
            "campos_modificados": sorted(
                campo
                for campo in regla_corregida
                if regla_corregida.get(campo) != regla_original.get(campo)
            ),
        }

        corregido = RecorridoCalculo(
            recorrido_id=calculo.recorrido_id,
            recorrido_nombre=calculo.recorrido_nombre,
            version=calculo.version,
            tipo="correccion",
            regla_version=version_de_regla(regla_corregida),
            regla_config=json.dumps(regla_corregida, ensure_ascii=False),
            algoritmo_version=str(regla_corregida.get("algoritmo_version", "")),
            proveedor_matriz=calculo.proveedor_matriz,
            perfil=calculo.perfil,
            modalidad=regla_corregida.get("modalidad", calculo.modalidad),
            volver_origen=bool(
                regla_corregida.get("volver_origen", calculo.volver_origen)
            ),
            time_limit_segundos=int(
                regla_corregida.get(
                    "time_limit_segundos", calculo.time_limit_segundos
                )
            ),
            max_destinos=int(
                regla_corregida.get("max_destinos", calculo.max_destinos)
            ),
            coordenadas_decimales=calculo.coordenadas_decimales,
            origen_latitud=calculo.origen_latitud,
            origen_longitud=calculo.origen_longitud,
            destinos_snapshot=calculo.destinos_snapshot,
            matriz_hash=calculo.matriz_hash,
            matriz_snapshot=calculo.matriz_snapshot,
            matriz_estimada=calculo.matriz_estimada,
            orden_resultante=json.dumps(orden_corregido, ensure_ascii=False),
            distancia_total=resultado_corregido.distancia_metros,
            tiempo_estimado=resultado_corregido.duracion_segundos,
            proveedor_ruta=calculo.proveedor_ruta,
            ruta_estimada=True,
            geometria=None,
            tramos=None,
            advertencias=json.dumps(
                [
                    "Cálculo corregido a partir del snapshot; "
                    "no se recalculó la geometría."
                ],
                ensure_ascii=False,
            ),
            hash_insumos=calculo.hash_insumos,
            hash_resultado=hash_json(
                {
                    "orden": orden_corregido,
                    "distancia": resultado_corregido.distancia_metros,
                    "tiempo": resultado_corregido.duracion_segundos,
                    "heuristica": resultado_corregido.heuristica,
                }
            ),
            creado_por=data.solicitado_por,
        )
        await self.repository.add_calculo(session, corregido)

        correccion = CorreccionCalculo(
            recorrido_id=recorrido.id,
            calculo_original_id=calculo.id,
            calculo_corregido_id=corregido.id,
            estado="propuesta",
            motivo=data.motivo,
            observaciones=data.observaciones,
            regla_original=json.dumps(regla_original, ensure_ascii=False),
            regla_corregida=json.dumps(regla_corregida, ensure_ascii=False),
            diff=json.dumps(diff, ensure_ascii=False),
            solicitado_por=data.solicitado_por,
            fecha_solicitud=utc_now(),
        )
        await self.repository.add_correccion(session, correccion)
        await self.repository.add_evento(
            session,
            correccion_id=correccion.id,
            accion="propuesta",
            actor=data.solicitado_por,
            detalle={
                "calculo_original_id": calculo.id,
                "calculo_corregido_id": corregido.id,
                "campos_modificados": diff["campos_modificados"],
            },
        )
        await session.commit()
        return self._correccion_out(correccion)

    def _optimizar(
        self,
        matriz: dict[str, Any],
        regla: dict[str, Any],
    ) -> OptimizationResult:
        try:
            return self.optimization.optimize(
                matriz["distancias"],
                matriz["duraciones"],
                modalidad=regla.get("modalidad", "distancia"),
                volver_origen=bool(regla.get("volver_origen", False)),
                time_limit_seconds=int(regla.get("time_limit_segundos", 3)),
                max_destinos=int(regla.get("max_destinos", 200)),
            )
        except ValueError as exc:
            raise AppError(422, "REGLA_INVALIDA", str(exc)) from exc

    async def listar(
        self,
        session: AsyncSession,
        estado: str | None = None,
    ) -> CorreccionLista:
        correcciones = await self.repository.list_correcciones(session, estado)
        items = [self._correccion_resumen(item) for item in correcciones]
        return CorreccionLista(items=items, total=len(items))

    async def obtener(
        self,
        session: AsyncSession,
        correccion_id: int,
    ) -> CorreccionDetalleOut:
        correccion = await self._get_correccion(session, correccion_id)
        eventos = await self.repository.list_eventos(session, correccion.id)
        base = self._correccion_out(correccion)
        return CorreccionDetalleOut(
            **base.model_dump(),
            eventos=[self._evento_out(evento) for evento in eventos],
        )

    async def aprobar(
        self,
        session: AsyncSession,
        correccion_id: int,
        *,
        actor: str,
        observaciones: str | None = None,
    ) -> CorreccionOut:
        correccion = await self._get_correccion(session, correccion_id)
        self._exigir_estado(correccion, {"propuesta"})
        correccion.estado = "aprobada"
        correccion.aprobado_por = actor
        correccion.fecha_aprobacion = utc_now()
        self._agregar_observaciones(correccion, observaciones)
        await self.repository.add_evento(
            session,
            correccion_id=correccion.id,
            accion="aprobada",
            actor=actor,
            detalle={"observaciones": observaciones},
        )
        await session.commit()
        return self._correccion_out(correccion)

    async def rechazar(
        self,
        session: AsyncSession,
        correccion_id: int,
        *,
        actor: str,
        motivo: str | None = None,
    ) -> CorreccionOut:
        correccion = await self._get_correccion(session, correccion_id)
        self._exigir_estado(correccion, {"propuesta", "aprobada"})
        correccion.estado = "rechazada"
        self._agregar_observaciones(correccion, motivo)
        await self.repository.add_evento(
            session,
            correccion_id=correccion.id,
            accion="rechazada",
            actor=actor,
            detalle={"motivo": motivo},
        )
        await session.commit()
        return self._correccion_out(correccion)

    async def aplicar(
        self,
        session: AsyncSession,
        correccion_id: int,
        *,
        actor: str,
        observaciones: str | None = None,
    ) -> CorreccionOut:
        correccion = await self._get_correccion(session, correccion_id)
        self._exigir_estado(correccion, {"aprobada"})

        aplicada = await self.repository.correccion_aplicada_para(
            session, correccion.calculo_original_id
        )
        if aplicada is not None and aplicada.id != correccion.id:
            raise AppError(
                409,
                "CALCULO_YA_CORREGIDO",
                "Ya existe otra corrección aplicada para este cálculo.",
                [{"correccion_id": aplicada.id}],
            )

        correccion.estado = "aplicada"
        correccion.aplicado_por = actor
        correccion.fecha_aplicacion = utc_now()
        self._agregar_observaciones(correccion, observaciones)
        await self.repository.add_evento(
            session,
            correccion_id=correccion.id,
            accion="aplicada",
            actor=actor,
            detalle={
                "calculo_original_id": correccion.calculo_original_id,
                "calculo_corregido_id": correccion.calculo_corregido_id,
            },
        )
        await session.commit()
        return self._correccion_out(correccion)

    async def revertir(
        self,
        session: AsyncSession,
        correccion_id: int,
        *,
        actor: str,
        motivo: str | None = None,
    ) -> CorreccionOut:
        correccion = await self._get_correccion(session, correccion_id)
        self._exigir_estado(correccion, {"aplicada"})
        correccion.estado = "revertida"
        correccion.revertido_por = actor
        correccion.fecha_reversion = utc_now()
        self._agregar_observaciones(correccion, motivo)
        await self.repository.add_evento(
            session,
            correccion_id=correccion.id,
            accion="revertida",
            actor=actor,
            detalle={"motivo": motivo},
        )
        await session.commit()
        return self._correccion_out(correccion)

    async def _get_correccion(
        self,
        session: AsyncSession,
        correccion_id: int,
    ) -> CorreccionCalculo:
        correccion = await self.repository.get_correccion(session, correccion_id)
        if correccion is None:
            raise AppError(
                404,
                "CORRECCION_NO_ENCONTRADA",
                "La corrección no existe.",
            )
        return correccion

    @staticmethod
    def _exigir_estado(correccion: CorreccionCalculo, permitidos: set[str]) -> None:
        if correccion.estado not in permitidos:
            raise AppError(
                409,
                "TRANSICION_INVALIDA",
                f"La corrección está en estado '{correccion.estado}'.",
                [{"estados_permitidos": sorted(permitidos)}],
            )

    @staticmethod
    def _agregar_observaciones(
        correccion: CorreccionCalculo,
        texto: str | None,
    ) -> None:
        if not texto:
            return
        if correccion.observaciones:
            correccion.observaciones = f"{correccion.observaciones}\n{texto}"
        else:
            correccion.observaciones = texto

    def _calculo_resumen(
        self,
        calculo: RecorridoCalculo,
        superado: bool,
    ) -> CalculoResumen:
        return CalculoResumen(
            id=calculo.id,
            recorrido_id=calculo.recorrido_id,
            recorrido_nombre=calculo.recorrido_nombre,
            version=calculo.version,
            tipo=calculo.tipo,
            regla_version=calculo.regla_version,
            modalidad=calculo.modalidad,
            volver_origen=calculo.volver_origen,
            distancia_total=calculo.distancia_total,
            tiempo_estimado=calculo.tiempo_estimado,
            proveedor_ruta=calculo.proveedor_ruta,
            ruta_estimada=calculo.ruta_estimada,
            superado=superado,
            creado_en=calculo.creado_en,
            creado_por=calculo.creado_por,
        )

    def _calculo_out(
        self,
        calculo: RecorridoCalculo,
        superado: bool,
    ) -> CalculoOut:
        resumen = self._calculo_resumen(calculo, superado)
        return CalculoOut(
            **resumen.model_dump(),
            algoritmo_version=calculo.algoritmo_version,
            regla_config=_cargar_json(calculo.regla_config, {}),
            proveedor_matriz=calculo.proveedor_matriz,
            perfil=calculo.perfil,
            time_limit_segundos=calculo.time_limit_segundos,
            max_destinos=calculo.max_destinos,
            coordenadas_decimales=calculo.coordenadas_decimales,
            origen_latitud=calculo.origen_latitud,
            origen_longitud=calculo.origen_longitud,
            destinos=_cargar_json(calculo.destinos_snapshot, []),
            matriz_hash=calculo.matriz_hash,
            matriz_disponible=bool(calculo.matriz_snapshot),
            matriz_estimada=calculo.matriz_estimada,
            orden_resultante=_cargar_json(calculo.orden_resultante, []),
            advertencias=_cargar_json(calculo.advertencias, []),
            hash_insumos=calculo.hash_insumos,
            hash_resultado=calculo.hash_resultado,
        )

    def _correccion_resumen(
        self,
        correccion: CorreccionCalculo,
    ) -> CorreccionResumen:
        return CorreccionResumen(
            id=correccion.id,
            recorrido_id=correccion.recorrido_id,
            calculo_original_id=correccion.calculo_original_id,
            calculo_corregido_id=correccion.calculo_corregido_id,
            estado=correccion.estado,
            motivo=correccion.motivo,
            solicitado_por=correccion.solicitado_por,
            aprobado_por=correccion.aprobado_por,
            aplicado_por=correccion.aplicado_por,
            revertido_por=correccion.revertido_por,
            fecha_solicitud=correccion.fecha_solicitud,
            fecha_aprobacion=correccion.fecha_aprobacion,
            fecha_aplicacion=correccion.fecha_aplicacion,
            fecha_reversion=correccion.fecha_reversion,
        )

    def _correccion_out(
        self,
        correccion: CorreccionCalculo,
    ) -> CorreccionOut:
        resumen = self._correccion_resumen(correccion)
        return CorreccionOut(
            **resumen.model_dump(),
            observaciones=correccion.observaciones,
            regla_original=_cargar_json(correccion.regla_original, {}),
            regla_corregida=_cargar_json(correccion.regla_corregida, {}),
            diff=_cargar_json(correccion.diff, {}),
        )

    def _evento_out(self, evento: CorreccionEvento) -> EventoOut:
        return EventoOut(
            id=evento.id,
            accion=evento.accion,
            actor=evento.actor,
            detalle=_cargar_json(evento.detalle, {}),
            hash_anterior=evento.hash_anterior,
            hash_evento=evento.hash_evento,
            creado_en=evento.creado_en,
        )
