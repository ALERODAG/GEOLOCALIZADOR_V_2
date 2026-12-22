from __future__ import annotations

import json

from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database.base import utc_now
from app.models.correccion_calculo import CorreccionCalculo
from app.models.correccion_evento import CorreccionEvento
from app.models.recorrido_calculo import RecorridoCalculo
from app.utils.snapshot import hash_json


class CalculoRepository:
    async def add_calculo(
        self,
        session: AsyncSession,
        calculo: RecorridoCalculo,
    ) -> RecorridoCalculo:
        session.add(calculo)
        await session.flush()
        return calculo

    async def get_calculo(
        self,
        session: AsyncSession,
        calculo_id: int,
    ) -> RecorridoCalculo | None:
        stmt = select(RecorridoCalculo).where(RecorridoCalculo.id == calculo_id)
        return (await session.execute(stmt)).scalar_one_or_none()

    async def list_calculos(
        self,
        session: AsyncSession,
        recorrido_id: int,
    ) -> list[RecorridoCalculo]:
        stmt = (
            select(RecorridoCalculo)
            .where(RecorridoCalculo.recorrido_id == recorrido_id)
            .order_by(desc(RecorridoCalculo.id))
        )
        return list((await session.execute(stmt)).scalars().all())

    async def ultimo_calculo(
        self,
        session: AsyncSession,
        recorrido_id: int,
    ) -> RecorridoCalculo | None:
        stmt = (
            select(RecorridoCalculo)
            .where(
                RecorridoCalculo.recorrido_id == recorrido_id,
                RecorridoCalculo.tipo == "operativo",
            )
            .order_by(desc(RecorridoCalculo.id))
            .limit(1)
        )
        return (await session.execute(stmt)).scalar_one_or_none()

    async def add_correccion(
        self,
        session: AsyncSession,
        correccion: CorreccionCalculo,
    ) -> CorreccionCalculo:
        session.add(correccion)
        await session.flush()
        return correccion

    async def get_correccion(
        self,
        session: AsyncSession,
        correccion_id: int,
    ) -> CorreccionCalculo | None:
        stmt = select(CorreccionCalculo).where(
            CorreccionCalculo.id == correccion_id
        )
        return (await session.execute(stmt)).scalar_one_or_none()

    async def list_correcciones(
        self,
        session: AsyncSession,
        estado: str | None = None,
    ) -> list[CorreccionCalculo]:
        stmt = select(CorreccionCalculo)
        if estado is not None:
            stmt = stmt.where(CorreccionCalculo.estado == estado)
        stmt = stmt.order_by(desc(CorreccionCalculo.id))
        return list((await session.execute(stmt)).scalars().all())

    async def correccion_aplicada_para(
        self,
        session: AsyncSession,
        calculo_id: int,
    ) -> CorreccionCalculo | None:
        stmt = (
            select(CorreccionCalculo)
            .where(
                CorreccionCalculo.calculo_original_id == calculo_id,
                CorreccionCalculo.estado == "aplicada",
            )
            .limit(1)
        )
        return (await session.execute(stmt)).scalar_one_or_none()

    async def calculos_superados(
        self,
        session: AsyncSession,
        calculo_ids: list[int],
    ) -> set[int]:
        if not calculo_ids:
            return set()
        stmt = select(CorreccionCalculo.calculo_original_id).where(
            CorreccionCalculo.calculo_original_id.in_(calculo_ids),
            CorreccionCalculo.estado == "aplicada",
        )
        return set((await session.execute(stmt)).scalars().all())

    async def add_evento(
        self,
        session: AsyncSession,
        *,
        correccion_id: int,
        accion: str,
        actor: str,
        detalle: dict | None = None,
    ) -> CorreccionEvento:
        anterior = (
            await session.execute(
                select(CorreccionEvento)
                .where(CorreccionEvento.correccion_id == correccion_id)
                .order_by(desc(CorreccionEvento.id))
                .limit(1)
            )
        ).scalar_one_or_none()

        hash_anterior = anterior.hash_evento if anterior is not None else None
        fecha = utc_now()
        contenido = {
            "correccion_id": correccion_id,
            "accion": accion,
            "actor": actor,
            "detalle": detalle or {},
            "hash_anterior": hash_anterior,
        }
        evento = CorreccionEvento(
            correccion_id=correccion_id,
            accion=accion,
            actor=actor,
            detalle=json.dumps(detalle or {}, ensure_ascii=False),
            hash_anterior=hash_anterior,
            hash_evento=hash_json(contenido),
            creado_en=fecha,
        )
        session.add(evento)
        await session.flush()
        return evento

    async def list_eventos(
        self,
        session: AsyncSession,
        correccion_id: int,
    ) -> list[CorreccionEvento]:
        stmt = (
            select(CorreccionEvento)
            .where(CorreccionEvento.correccion_id == correccion_id)
            .order_by(CorreccionEvento.id)
        )
        return list((await session.execute(stmt)).scalars().all())
