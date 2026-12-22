from __future__ import annotations

import json
import logging

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.exceptions import AppError
from app.database.base import utc_now
from app.models.recorrido import Recorrido
from app.models.recorrido_direccion import RecorridoDireccion
from app.repositories.direccion_repository import DireccionRepository
from app.repositories.recorrido_repository import RecorridoRepository
from app.schemas.recorrido import (
    DestinoOut,
    DestinoRutaOut,
    RecorridoCreate,
    RecorridoOut,
    RecorridoResumen,
    RecorridoUpdate,
    RutaOut,
    TramoOut,
)
from app.schemas.ubicacion import UbicacionInput, UbicacionOut
from app.services.historico_service import HistoricoService
from app.services.location_service import LocationService
from app.services.optimization_service import OptimizationService
from app.services.routing_service import RoutingService

logger = logging.getLogger(__name__)
settings = get_settings()


class RecorridoService:
    def __init__(
        self,
        *,
        repository: RecorridoRepository | None = None,
        direccion_repository: DireccionRepository | None = None,
        routing_service: RoutingService,
        optimization_service: OptimizationService | None = None,
        location_service: LocationService,
        historico_service: HistoricoService | None = None,
    ) -> None:
        self.repository = repository or RecorridoRepository()
        self.direcciones = direccion_repository or DireccionRepository()
        self.routing = routing_service
        self.optimization = optimization_service or OptimizationService()
        self.location = location_service
        self.historico = historico_service or HistoricoService()

    @staticmethod
    def _check_version(recorrido: Recorrido, version_esperada: int | None) -> None:
        if version_esperada is not None and version_esperada != recorrido.version:
            raise AppError(
                409,
                "VERSION_DESACTUALIZADA",
                "El recorrido fue modificado por otra operación. Recarga e intenta de nuevo.",
                [{"version_actual": recorrido.version}],
            )

    @staticmethod
    def _check_activo(recorrido: Recorrido) -> None:
        if recorrido.estado in {"finalizado", "cancelado"}:
            raise AppError(
                409,
                "RECORRIDO_CERRADO",
                "El recorrido ya está finalizado o cancelado.",
            )

    async def crear(
        self,
        session: AsyncSession,
        data: RecorridoCreate,
    ) -> RecorridoOut:
        ids = list(dict.fromkeys(data.direccion_ids))
        direcciones = await self.direcciones.get_many(session, ids)
        encontradas = {direccion.id: direccion for direccion in direcciones}
        faltantes = [direccion_id for direccion_id in ids if direccion_id not in encontradas]
        if faltantes:
            raise AppError(
                404,
                "DIRECCION_NO_ENCONTRADA",
                "Una o más direcciones no existen o están inactivas.",
                faltantes,
            )

        sin_coordenadas = [
            direccion.id
            for direccion in direcciones
            if direccion.latitud is None or direccion.longitud is None
        ]
        if sin_coordenadas:
            raise AppError(
                422,
                "DIRECCION_SIN_COORDENADAS",
                "Todas las direcciones deben tener coordenadas.",
                sin_coordenadas,
            )

        recorrido = Recorrido(
            nombre=data.nombre,
            latitud_origen=data.latitud_origen,
            longitud_origen=data.longitud_origen,
            modalidad=data.modalidad,
            volver_origen=data.volver_origen,
            estado="borrador",
        )
        await self.repository.add(session, recorrido)

        for orden, direccion_id in enumerate(ids, start=1):
            session.add(
                RecorridoDireccion(
                    recorrido_id=recorrido.id,
                    direccion_id=direccion_id,
                    orden_visita=orden,
                    estado_visita="pendiente",
                )
            )

        await session.commit()
        recorrido = await self.repository.get(session, recorrido.id)
        if recorrido is None:
            raise AppError(500, "ERROR_INTERNO", "No fue posible crear el recorrido.")
        return self._to_recorrido_out(recorrido)

    async def listar(self, session: AsyncSession) -> list[RecorridoResumen]:
        recorridos = await self.repository.list(session)
        return [
            RecorridoResumen.model_validate(recorrido) for recorrido in recorridos
        ]

    async def obtener(self, session: AsyncSession, recorrido_id: int) -> Recorrido:
        recorrido = await self.repository.get(session, recorrido_id)
        if recorrido is None:
            raise AppError(404, "RECORRIDO_NO_ENCONTRADO", "El recorrido no existe.")
        return recorrido

    async def obtener_out(
        self,
        session: AsyncSession,
        recorrido_id: int,
    ) -> RecorridoOut:
        return self._to_recorrido_out(await self.obtener(session, recorrido_id))

    async def actualizar(
        self,
        session: AsyncSession,
        recorrido_id: int,
        data: RecorridoUpdate,
    ) -> RecorridoOut:
        recorrido = await self.obtener(session, recorrido_id)
        cambios = data.model_dump(exclude_unset=True)

        nuevo_estado = cambios.get("estado")
        if nuevo_estado is not None and nuevo_estado != recorrido.estado:
            self._validar_transicion(recorrido.estado, nuevo_estado)
            recorrido.estado = nuevo_estado
            if nuevo_estado in {"finalizado", "cancelado"}:
                recorrido.fecha_finalizacion = utc_now()
            elif nuevo_estado == "en_curso":
                recorrido.fecha_finalizacion = None

        for campo in ("nombre", "modalidad", "volver_origen"):
            if campo in cambios and cambios[campo] is not None:
                setattr(recorrido, campo, cambios[campo])

        await session.commit()
        recorrido = await self.repository.get(session, recorrido.id)
        if recorrido is None:
            raise AppError(500, "ERROR_INTERNO", "No fue posible actualizar el recorrido.")
        return self._to_recorrido_out(recorrido)

    @staticmethod
    def _validar_transicion(actual: str, nuevo: str) -> None:
        if actual in {"finalizado", "cancelado"}:
            raise AppError(
                409,
                "TRANSICION_INVALIDA",
                f"No se puede cambiar un recorrido {actual}.",
            )
        permitidas = {
            "borrador": {"planificado", "en_curso", "cancelado"},
            "planificado": {"en_curso", "cancelado"},
            "en_curso": {"pausado", "finalizado", "cancelado"},
            "pausado": {"en_curso", "finalizado", "cancelado"},
        }
        if nuevo not in permitidas.get(actual, set()):
            raise AppError(
                409,
                "TRANSICION_INVALIDA",
                f"Transición no permitida: {actual} -> {nuevo}.",
            )

    async def eliminar(self, session: AsyncSession, recorrido_id: int) -> None:
        recorrido = await self.obtener(session, recorrido_id)
        if recorrido.estado == "en_curso":
            raise AppError(
                409,
                "RECORRIDO_EN_CURSO",
                "Finaliza o pausa el recorrido antes de eliminarlo.",
            )
        await self.repository.delete(session, recorrido)
        await session.commit()

    async def optimizar(
        self,
        session: AsyncSession,
        recorrido_id: int,
        *,
        ubicacion: UbicacionInput | None = None,
        version_esperada: int | None = None,
        rapido: bool = False,
    ) -> RutaOut:
        recorrido = await self.obtener(session, recorrido_id)
        self._check_version(recorrido, version_esperada)
        self._check_activo(recorrido)

        origen = await self._resolver_origen(recorrido, ubicacion)
        pendientes = self._pendientes(recorrido)

        if not pendientes:
            recorrido.distancia_total = 0
            recorrido.tiempo_estimado = 0
            recorrido.geometria = None
            recorrido.tramos = None
            recorrido.advertencias = "[]"
            recorrido.ruta_estimada = False
            recorrido.latitud_origen = origen.latitud
            recorrido.longitud_origen = origen.longitud
            recorrido.version += 1
            if recorrido.estado == "borrador":
                recorrido.estado = "planificado"
            await session.commit()
            return self._to_ruta_out(recorrido)

        coordenadas = [(origen.latitud, origen.longitud)] + [
            (destino.direccion.latitud, destino.direccion.longitud)
            for destino in pendientes
        ]
        matriz = await self.routing.obtener_matriz_para_optimizacion(
            session,
            coordenadas,
            rapido=rapido,
        )

        resultado = self.optimization.optimize(
            matriz.distancias,
            matriz.duraciones,
            modalidad=recorrido.modalidad,
            volver_origen=recorrido.volver_origen,
            time_limit_seconds=settings.optimization_time_limit_seconds,
            max_destinos=settings.optimization_max_destinos,
        )

        orden_previo = {
            destino.direccion_id: destino.orden_visita for destino in pendientes
        }
        ordenados = [pendientes[indice] for indice in resultado.orden]
        for orden, destino in enumerate(ordenados, start=1):
            destino.orden_visita = orden

        advertencias = list(resultado.advertencias)
        coordenadas_ruta = [(origen.latitud, origen.longitud)] + [
            (destino.direccion.latitud, destino.direccion.longitud)
            for destino in ordenados
        ]
        if recorrido.volver_origen:
            coordenadas_ruta.append((origen.latitud, origen.longitud))

        geometria_anterior = recorrido.geometria
        tramos_anteriores = recorrido.tramos
        ruta_proveedor = None
        tramos = []
        geometria = None
        stale = False
        distancia = resultado.distancia_metros
        duracion = resultado.duracion_segundos
        proveedor = matriz.proveedor
        estimada = matriz.estimada or resultado.heuristica

        try:
            route_result = await self.routing.obtener_ruta(coordenadas_ruta)
            ruta_proveedor = route_result.proveedor
            geometria = route_result.geometria
            tramos = [
                {
                    "distancia_metros": tramo.distancia_metros,
                    "duracion_segundos": tramo.duracion_segundos,
                }
                for tramo in route_result.tramos
            ]
            distancia = route_result.distancia_metros or distancia
            duracion = route_result.duracion_segundos or duracion
            proveedor = route_result.proveedor
        except AppError as exc:
            logger.warning("No se obtuvo geometría de ruta: %s", exc.message)
            advertencias.append(
                "La geometría de la ruta no está disponible; se conservan las métricas."
            )
            stale = True

        recorrido.latitud_origen = origen.latitud
        recorrido.longitud_origen = origen.longitud
        recorrido.distancia_total = int(round(distancia))
        recorrido.tiempo_estimado = int(round(duracion))
        recorrido.geometria = (
            json.dumps(geometria, ensure_ascii=False)
            if geometria
            else geometria_anterior
        )
        recorrido.tramos = (
            json.dumps(tramos, ensure_ascii=False) if tramos else tramos_anteriores
        )
        recorrido.advertencias = json.dumps(advertencias, ensure_ascii=False)
        recorrido.proveedor_ruta = ruta_proveedor or proveedor
        recorrido.ruta_estimada = estimada
        recorrido.version += 1
        if recorrido.estado == "borrador":
            recorrido.estado = "planificado"

        if ubicacion is not None:
            recorrido.ultima_latitud = ubicacion.latitud
            recorrido.ultima_longitud = ubicacion.longitud
            recorrido.ultima_ubicacion_en = utc_now()

        await self.historico.registrar_calculo(
            session,
            recorrido=recorrido,
            origen=origen,
            pendientes=pendientes,
            orden_previo=orden_previo,
            matriz=matriz,
            resultado=resultado,
            ordenados=ordenados,
            distancia=recorrido.distancia_total,
            duracion=recorrido.tiempo_estimado,
            proveedor_ruta=recorrido.proveedor_ruta,
            ruta_estimada=recorrido.ruta_estimada,
            geometria=geometria,
            tramos=tramos,
            advertencias=advertencias,
            rapido=rapido,
        )

        await session.commit()
        return self._to_ruta_out(recorrido, stale=stale)

    async def agregar_destino(
        self,
        session: AsyncSession,
        recorrido_id: int,
        direccion_id: int,
        *,
        ubicacion: UbicacionInput | None = None,
        version_esperada: int | None = None,
    ) -> RutaOut:
        recorrido = await self.obtener(session, recorrido_id)
        self._check_version(recorrido, version_esperada)
        self._check_activo(recorrido)

        direccion = await self.direcciones.get(session, direccion_id)
        if direccion is None:
            raise AppError(404, "DIRECCION_NO_ENCONTRADA", "La dirección no existe.")
        if direccion.latitud is None or direccion.longitud is None:
            raise AppError(
                422,
                "DIRECCION_SIN_COORDENADAS",
                "La dirección no tiene coordenadas.",
            )

        existente = await self.repository.get_destino(
            session, recorrido_id, direccion_id
        )
        if existente is not None:
            raise AppError(
                409,
                "DESTINO_YA_AGREGADO",
                "La dirección ya pertenece a este recorrido.",
            )

        orden = await self.repository.max_orden(session, recorrido_id) + 1
        await self.repository.add_destino(
            session,
            RecorridoDireccion(
                recorrido_id=recorrido_id,
                direccion_id=direccion_id,
                orden_visita=orden,
                estado_visita="pendiente",
            ),
        )
        await session.commit()
        return await self.optimizar(
            session,
            recorrido_id,
            ubicacion=ubicacion,
            rapido=True,
        )

    async def eliminar_destino(
        self,
        session: AsyncSession,
        recorrido_id: int,
        direccion_id: int,
        *,
        ubicacion: UbicacionInput | None = None,
        version_esperada: int | None = None,
    ) -> RutaOut:
        recorrido = await self.obtener(session, recorrido_id)
        self._check_version(recorrido, version_esperada)
        self._check_activo(recorrido)

        destino = await self.repository.get_destino(session, recorrido_id, direccion_id)
        if destino is None:
            raise AppError(
                404,
                "DESTINO_NO_ENCONTRADO",
                "La dirección no pertenece a este recorrido.",
            )

        await session.delete(destino)
        await session.commit()

        pendientes = self._pendientes(await self.obtener(session, recorrido_id))
        if pendientes:
            return await self.optimizar(
                session,
                recorrido_id,
                ubicacion=ubicacion,
                rapido=True,
            )

        recorrido = await self.obtener(session, recorrido_id)
        recorrido.distancia_total = 0
        recorrido.tiempo_estimado = 0
        recorrido.geometria = None
        recorrido.tramos = None
        recorrido.advertencias = "[]"
        recorrido.version += 1
        if recorrido.estado == "en_curso":
            recorrido.estado = "finalizado"
            recorrido.fecha_finalizacion = utc_now()
        await session.commit()
        return self._to_ruta_out(recorrido)

    async def marcar_visitado(
        self,
        session: AsyncSession,
        recorrido_id: int,
        direccion_id: int,
        *,
        ubicacion: UbicacionInput | None = None,
        version_esperada: int | None = None,
    ) -> RutaOut:
        recorrido = await self.obtener(session, recorrido_id)
        self._check_version(recorrido, version_esperada)
        self._check_activo(recorrido)

        destino = await self.repository.get_destino(session, recorrido_id, direccion_id)
        if destino is None:
            raise AppError(
                404,
                "DESTINO_NO_ENCONTRADO",
                "La dirección no pertenece a este recorrido.",
            )

        if destino.estado_visita != "visitado":
            destino.estado_visita = "visitado"
            destino.fecha_visita = utc_now()
            await session.commit()

        recorrido = await self.obtener(session, recorrido_id)
        pendientes = self._pendientes(recorrido)
        if not pendientes:
            if recorrido.estado != "cancelado":
                recorrido.estado = "finalizado"
                recorrido.fecha_finalizacion = utc_now()
                recorrido.version += 1
                await session.commit()
            return self._to_ruta_out(recorrido)

        return await self.optimizar(
            session,
            recorrido_id,
            ubicacion=ubicacion,
            rapido=True,
        )

    async def obtener_ruta(
        self,
        session: AsyncSession,
        recorrido_id: int,
    ) -> RutaOut:
        return self._to_ruta_out(await self.obtener(session, recorrido_id))

    async def ruta_con_advertencia(
        self,
        session: AsyncSession,
        recorrido_id: int,
        mensaje: str,
    ) -> RutaOut:
        recorrido = await self.obtener(session, recorrido_id)
        return self._to_ruta_out(
            recorrido,
            advertencias_extra=[mensaje],
            stale=True,
        )

    async def registrar_ubicacion(
        self,
        session: AsyncSession,
        data: UbicacionInput,
    ) -> UbicacionOut:
        if data.recorrido_id is not None:
            recorrido = await self.repository.get(session, data.recorrido_id)
            if recorrido is None:
                raise AppError(404, "RECORRIDO_NO_ENCONTRADO", "El recorrido no existe.")
            recorrido.ultima_latitud = data.latitud
            recorrido.ultima_longitud = data.longitud
            recorrido.ultima_ubicacion_en = utc_now()
            await session.commit()

        return await self.location.actualizar(
            latitud=data.latitud,
            longitud=data.longitud,
            precision_metros=data.precision_metros,
            recorrido_id=data.recorrido_id,
        )

    async def ubicacion_actual(
        self,
        session: AsyncSession,
        recorrido_id: int | None = None,
    ) -> UbicacionOut | None:
        location = await self.location.obtener(recorrido_id)
        if location is not None:
            return location

        if recorrido_id is None:
            return None

        recorrido = await self.repository.get(session, recorrido_id)
        if (
            recorrido is not None
            and recorrido.ultima_latitud is not None
            and recorrido.ultima_longitud is not None
        ):
            return UbicacionOut(
                latitud=recorrido.ultima_latitud,
                longitud=recorrido.ultima_longitud,
                recorrido_id=recorrido.id,
                actualizada_en=recorrido.ultima_ubicacion_en or utc_now(),
            )
        return None

    async def _resolver_origen(
        self,
        recorrido: Recorrido,
        ubicacion: UbicacionInput | None,
    ) -> UbicacionInput:
        if ubicacion is not None:
            return ubicacion

        memoria = await self.location.obtener(recorrido.id)
        if memoria is not None:
            return UbicacionInput(
                latitud=memoria.latitud,
                longitud=memoria.longitud,
                precision_metros=memoria.precision_metros,
                recorrido_id=recorrido.id,
            )

        if (
            recorrido.ultima_latitud is not None
            and recorrido.ultima_longitud is not None
        ):
            return UbicacionInput(
                latitud=recorrido.ultima_latitud,
                longitud=recorrido.ultima_longitud,
                recorrido_id=recorrido.id,
            )

        return UbicacionInput(
            latitud=recorrido.latitud_origen,
            longitud=recorrido.longitud_origen,
            recorrido_id=recorrido.id,
        )

    @staticmethod
    def _pendientes(recorrido: Recorrido) -> list[RecorridoDireccion]:
        return sorted(
            (
                destino
                for destino in recorrido.destinos
                if destino.estado_visita == "pendiente"
                and destino.direccion is not None
                and destino.direccion.latitud is not None
                and destino.direccion.longitud is not None
            ),
            key=lambda destino: destino.orden_visita,
        )

    def _to_recorrido_out(self, recorrido: Recorrido) -> RecorridoOut:
        destinos = []
        for destino in sorted(recorrido.destinos, key=lambda item: item.orden_visita):
            direccion = destino.direccion
            destinos.append(
                DestinoOut(
                    direccion_id=destino.direccion_id,
                    nombre=direccion.nombre if direccion else "",
                    direccion_original=(
                        direccion.direccion_original if direccion else ""
                    ),
                    latitud=direccion.latitud if direccion else None,
                    longitud=direccion.longitud if direccion else None,
                    orden_visita=destino.orden_visita,
                    estado_visita=destino.estado_visita,
                    fecha_visita=destino.fecha_visita,
                )
            )

        return RecorridoOut(
            id=recorrido.id,
            nombre=recorrido.nombre,
            estado=recorrido.estado,
            modalidad=recorrido.modalidad,
            volver_origen=recorrido.volver_origen,
            latitud_origen=recorrido.latitud_origen,
            longitud_origen=recorrido.longitud_origen,
            distancia_total=recorrido.distancia_total,
            tiempo_estimado=recorrido.tiempo_estimado,
            version=recorrido.version,
            fecha_creacion=recorrido.fecha_creacion,
            fecha_actualizacion=recorrido.fecha_actualizacion,
            fecha_finalizacion=recorrido.fecha_finalizacion,
            destinos=destinos,
            ultima_latitud=recorrido.ultima_latitud,
            ultima_longitud=recorrido.ultima_longitud,
            ultima_ubicacion_en=recorrido.ultima_ubicacion_en,
        )

    def _to_ruta_out(
        self,
        recorrido: Recorrido,
        *,
        advertencias_extra: list[str] | None = None,
        stale: bool = False,
    ) -> RutaOut:
        geometria = self._load_json(recorrido.geometria, None)
        tramos_data = self._load_json(recorrido.tramos, [])
        advertencias = self._load_json(recorrido.advertencias, [])
        advertencias = list(advertencias) + list(advertencias_extra or [])

        destinos: list[DestinoRutaOut] = []
        siguiente: DestinoRutaOut | None = None
        for destino in sorted(recorrido.destinos, key=lambda item: item.orden_visita):
            direccion = destino.direccion
            if (
                direccion is None
                or direccion.latitud is None
                or direccion.longitud is None
            ):
                continue
            item = DestinoRutaOut(
                direccion_id=destino.direccion_id,
                nombre=direccion.nombre,
                direccion_original=direccion.direccion_original,
                latitud=direccion.latitud,
                longitud=direccion.longitud,
                orden_visita=destino.orden_visita,
                estado_visita=destino.estado_visita,
                es_siguiente=False,
            )
            destinos.append(item)
            if siguiente is None and destino.estado_visita == "pendiente":
                item.es_siguiente = True
                siguiente = item

        tramos = [
            TramoOut(**tramo)
            for tramo in tramos_data
            if isinstance(tramo, dict)
        ]

        return RutaOut(
            recorrido_id=recorrido.id,
            version=recorrido.version,
            estado=recorrido.estado,
            modalidad=recorrido.modalidad,
            volver_origen=recorrido.volver_origen,
            latitud_origen=recorrido.latitud_origen,
            longitud_origen=recorrido.longitud_origen,
            distancia_total=recorrido.distancia_total,
            tiempo_estimado=recorrido.tiempo_estimado,
            geometria=geometria if isinstance(geometria, dict) else None,
            tramos=tramos,
            destinos=destinos,
            siguiente_destino=siguiente,
            proveedor_ruta=recorrido.proveedor_ruta,
            ruta_estimada=recorrido.ruta_estimada,
            advertencias=advertencias,
            stale=stale,
            actualizado_en=recorrido.fecha_actualizacion,
        )

    @staticmethod
    def _load_json(value: str | None, default):
        if not value:
            return default
        try:
            return json.loads(value)
        except (TypeError, ValueError):
            return default
