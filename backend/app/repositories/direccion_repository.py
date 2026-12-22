from __future__ import annotations

from sqlalchemy import func, or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.direccion import Direccion
from app.models.recorrido import Recorrido
from app.models.recorrido_direccion import RecorridoDireccion


class DireccionRepository:
    async def list(
        self,
        session: AsyncSession,
        *,
        page: int = 1,
        limit: int = 50,
        q: str | None = None,
        activo: bool | None = True,
    ) -> tuple[list[Direccion], int]:
        filters = []
        if activo is not None:
            filters.append(Direccion.activo.is_(activo))
        if q:
            pattern = f"%{q.strip()}%"
            filters.append(
                or_(
                    Direccion.nombre.ilike(pattern),
                    Direccion.direccion_original.ilike(pattern),
                    Direccion.direccion_normalizada.ilike(pattern),
                    Direccion.ciudad.ilike(pattern),
                )
            )

        count_stmt = select(func.count(Direccion.id))
        data_stmt = select(Direccion)
        if filters:
            count_stmt = count_stmt.where(*filters)
            data_stmt = data_stmt.where(*filters)

        total = int((await session.execute(count_stmt)).scalar_one())
        data_stmt = (
            data_stmt.order_by(Direccion.fecha_actualizacion.desc())
            .offset((page - 1) * limit)
            .limit(limit)
        )
        items = list((await session.execute(data_stmt)).scalars().all())
        return items, total

    async def get(
        self,
        session: AsyncSession,
        direccion_id: int,
        *,
        include_inactive: bool = False,
    ) -> Direccion | None:
        stmt = select(Direccion).where(Direccion.id == direccion_id)
        if not include_inactive:
            stmt = stmt.where(Direccion.activo.is_(True))
        return (await session.execute(stmt)).scalar_one_or_none()

    async def get_many(
        self,
        session: AsyncSession,
        ids: list[int],
        *,
        include_inactive: bool = False,
    ) -> list[Direccion]:
        if not ids:
            return []
        stmt = select(Direccion).where(Direccion.id.in_(ids))
        if not include_inactive:
            stmt = stmt.where(Direccion.activo.is_(True))
        return list((await session.execute(stmt)).scalars().all())

    async def get_by_hash(
        self,
        session: AsyncSession,
        hash_dedupe: str,
        *,
        include_inactive: bool = True,
    ) -> Direccion | None:
        stmt = select(Direccion).where(Direccion.hash_dedupe == hash_dedupe)
        if not include_inactive:
            stmt = stmt.where(Direccion.activo.is_(True))
        return (await session.execute(stmt)).scalar_one_or_none()

    async def add(self, session: AsyncSession, direccion: Direccion) -> Direccion:
        session.add(direccion)
        await session.flush()
        return direccion

    async def quitar_de_recorridos(
        self, session: AsyncSession, direccion_id: int
    ) -> list[int]:
        stmt = select(RecorridoDireccion).where(
            RecorridoDireccion.direccion_id == direccion_id
        )
        filas = list((await session.execute(stmt)).scalars().all())
        recorridos = {fila.recorrido_id for fila in filas}
        for fila in filas:
            await session.delete(fila)
        if recorridos:
            await session.flush()
            await session.execute(
                update(Recorrido)
                .where(Recorrido.id.in_(recorridos))
                .values(version=Recorrido.version + 1)
            )
        return sorted(recorridos)

    async def tiene_recorrido_activo(
        self, session: AsyncSession, direccion_id: int
    ) -> bool:
        stmt = (
            select(func.count(RecorridoDireccion.id))
            .join(Recorrido, Recorrido.id == RecorridoDireccion.recorrido_id)
            .where(
                RecorridoDireccion.direccion_id == direccion_id,
                Recorrido.estado.in_(
                    ["borrador", "planificado", "en_curso", "pausado"]
                ),
            )
        )
        return int((await session.execute(stmt)).scalar_one()) > 0
