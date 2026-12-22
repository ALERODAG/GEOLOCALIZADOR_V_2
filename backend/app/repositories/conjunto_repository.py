from __future__ import annotations

from sqlalchemy import case, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.conjunto import Conjunto
from app.utils.text import (
    normalize_text,
    patrones_busqueda,
    variantes_numericas,
)


class ConjuntoRepository:
    async def search(
        self,
        session: AsyncSession,
        *,
        q: str | None = None,
        etapa: int | None = None,
        limit: int = 20,
    ) -> tuple[list[Conjunto], int]:
        filters = [Conjunto.activo.is_(True)]
        if etapa is not None:
            filters.append(Conjunto.etapa == etapa)

        normalized = normalize_text(q) if q else ""
        variantes = variantes_numericas(normalized) if normalized else []
        if normalized:
            condiciones = []
            if len(variantes) > 1:
                for variante in variantes:
                    condiciones.extend(
                        Conjunto.nombre_normalizado.ilike(patron)
                        for patron in patrones_busqueda(variante)
                    )
            else:
                condiciones.append(
                    Conjunto.nombre_normalizado.ilike(f"%{normalized}%")
                )
            condiciones.append(Conjunto.referencia.ilike(f"%{normalized}%"))
            filters.append(or_(*condiciones))

        count_stmt = select(func.count(Conjunto.id)).where(*filters)

        order = [Conjunto.etapa.asc(), Conjunto.nombre.asc()]
        if variantes:
            order.insert(
                0,
                case(
                    (
                        or_(
                            *[
                                Conjunto.nombre_normalizado.like(f"{variante}%")
                                for variante in variantes
                            ]
                        ),
                        0,
                    ),
                    else_=1,
                ),
            )

        data_stmt = (
            select(Conjunto)
            .where(*filters)
            .order_by(*order)
            .limit(limit)
        )

        total = int((await session.execute(count_stmt)).scalar_one())
        items = list((await session.execute(data_stmt)).scalars().all())
        return items, total

    async def get(
        self,
        session: AsyncSession,
        conjunto_id: int,
        *,
        include_inactive: bool = False,
    ) -> Conjunto | None:
        stmt = select(Conjunto).where(Conjunto.id == conjunto_id)
        if not include_inactive:
            stmt = stmt.where(Conjunto.activo.is_(True))
        return (await session.execute(stmt)).scalar_one_or_none()

    async def get_by_nombre_etapa(
        self,
        session: AsyncSession,
        nombre_normalizado: str,
        etapa: int,
    ) -> Conjunto | None:
        stmt = select(Conjunto).where(
            Conjunto.nombre_normalizado == nombre_normalizado,
            Conjunto.etapa == etapa,
        )
        return (await session.execute(stmt)).scalar_one_or_none()

    async def get_by_nombre(
        self,
        session: AsyncSession,
        nombre_normalizado: str,
    ) -> Conjunto | None:
        stmt = (
            select(Conjunto)
            .where(
                Conjunto.nombre_normalizado == nombre_normalizado,
                Conjunto.activo.is_(True),
            )
            .order_by(Conjunto.etapa.asc())
            .limit(1)
        )
        return (await session.execute(stmt)).scalar_one_or_none()
