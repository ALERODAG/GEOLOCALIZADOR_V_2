import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from app.models import Direccion


async def test_foreign_keys_enabled(session_factory):
    async with session_factory() as session:
        result = await session.execute(text("PRAGMA foreign_keys"))

    assert result.scalar_one() == 1


async def test_expected_tables_exist(test_engine):
    async with test_engine.connect() as connection:
        result = await connection.execute(
            text("SELECT name FROM sqlite_master WHERE type = 'table'")
        )
        tables = {row[0] for row in result}

    assert {
        "direcciones",
        "recorridos",
        "recorrido_direcciones",
        "cache_geografico",
        "cache_rutas",
    }.issubset(tables)


async def test_direccion_coordinate_constraint(session_factory):
    async with session_factory() as session:
        session.add(
            Direccion(
                nombre="Dirección inválida",
                direccion_original="Calle 1 # 2-3",
                latitud=120,
                longitud=-74.0,
                hash_dedupe="a" * 64,
            )
        )

        with pytest.raises(IntegrityError):
            await session.commit()
