from __future__ import annotations

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.recorrido import Recorrido
from app.models.recorrido_direccion import RecorridoDireccion


def _recorrido_options():
    return (
        selectinload(Recorrido.destinos).selectinload(RecorridoDireccion.direccion),
    )


class RecorridoRepository:
    async def list(self, session: AsyncSession) -> list[Recorrido]:
        stmt = (
            select(Recorrido)
            .options(*_recorrido_options())
            .order_by(Recorrido.fecha_actualizacion.desc())
        )
        return list((await session.execute(stmt)).scalars().all())

    async def get(
        self,
        session: AsyncSession,
        recorrido_id: int,
    ) -> Recorrido | None:
        stmt = (
            select(Recorrido)
            .options(*_recorrido_options())
            .where(Recorrido.id == recorrido_id)
            .execution_options(populate_existing=True)
        )
        return (await session.execute(stmt)).scalar_one_or_none()

    async def add(self, session: AsyncSession, recorrido: Recorrido) -> Recorrido:
        session.add(recorrido)
        await session.flush()
        return recorrido

    async def delete(self, session: AsyncSession, recorrido: Recorrido) -> None:
        await session.delete(recorrido)

    async def get_destino(
        self,
        session: AsyncSession,
        recorrido_id: int,
        direccion_id: int,
    ) -> RecorridoDireccion | None:
        stmt = select(RecorridoDireccion).where(
            RecorridoDireccion.recorrido_id == recorrido_id,
            RecorridoDireccion.direccion_id == direccion_id,
        )
        return (await session.execute(stmt)).scalar_one_or_none()

    async def max_orden(self, session: AsyncSession, recorrido_id: int) -> int:
        stmt = select(func.max(RecorridoDireccion.orden_visita)).where(
            RecorridoDireccion.recorrido_id == recorrido_id
        )
        return int((await session.execute(stmt)).scalar_one() or 0)

    async def add_destino(
        self,
        session: AsyncSession,
        destino: RecorridoDireccion,
    ) -> RecorridoDireccion:
        session.add(destino)
        await session.flush()
        return destino
