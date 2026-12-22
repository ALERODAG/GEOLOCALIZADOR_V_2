from __future__ import annotations

from datetime import timedelta

from sqlalchemy import select
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.database.base import utc_now
from app.models.cache_geografico import CacheGeografico
from app.models.cache_rutas import CacheRutas


class CacheRepository:
    async def get_geocodificacion(
        self,
        session: AsyncSession,
        hash_consulta: str,
        proveedor: str,
        ttl_days: int,
    ) -> CacheGeografico | None:
        cutoff = utc_now() - timedelta(days=ttl_days)
        stmt = select(CacheGeografico).where(
            CacheGeografico.hash_consulta == hash_consulta,
            CacheGeografico.proveedor == proveedor,
            CacheGeografico.fecha_consulta >= cutoff,
        )
        return (await session.execute(stmt)).scalar_one_or_none()

    async def upsert_geocodificacion(
        self,
        session: AsyncSession,
        *,
        hash_consulta: str,
        direccion_consultada: str,
        direccion_normalizada: str,
        latitud: float,
        longitud: float,
        proveedor: str,
    ) -> None:
        stmt = sqlite_insert(CacheGeografico).values(
            hash_consulta=hash_consulta,
            direccion_consultada=direccion_consultada,
            direccion_normalizada=direccion_normalizada,
            latitud=latitud,
            longitud=longitud,
            proveedor=proveedor,
            fecha_consulta=utc_now(),
        )
        stmt = stmt.on_conflict_do_update(
            index_elements=["hash_consulta", "proveedor"],
            set_={
                "direccion_consultada": direccion_consultada,
                "direccion_normalizada": direccion_normalizada,
                "latitud": latitud,
                "longitud": longitud,
                "fecha_consulta": utc_now(),
            },
        )
        await session.execute(stmt)

    async def get_tramos(
        self,
        session: AsyncSession,
        hashes: list[str],
        ttl_days: int,
    ) -> dict[str, CacheRutas]:
        if not hashes:
            return {}

        cutoff = utc_now() - timedelta(days=ttl_days)
        result: dict[str, CacheRutas] = {}
        for start in range(0, len(hashes), 500):
            chunk = hashes[start : start + 500]
            stmt = select(CacheRutas).where(
                CacheRutas.hash_tramo.in_(chunk),
                CacheRutas.fecha_actualizacion >= cutoff,
            )
            for row in (await session.execute(stmt)).scalars().all():
                result[row.hash_tramo] = row
        return result

    async def upsert_tramos(
        self,
        session: AsyncSession,
        rows: list[dict],
    ) -> None:
        if not rows:
            return

        now = utc_now()
        for start in range(0, len(rows), 200):
            chunk = rows[start : start + 200]
            stmt = sqlite_insert(CacheRutas).values(chunk)
            stmt = stmt.on_conflict_do_update(
                index_elements=["hash_tramo"],
                set_={
                    "distancia_metros": stmt.excluded.distancia_metros,
                    "duracion_segundos": stmt.excluded.duracion_segundos,
                    "proveedor": stmt.excluded.proveedor,
                    "perfil": stmt.excluded.perfil,
                    "fecha_actualizacion": now,
                },
            )
            await session.execute(stmt)
