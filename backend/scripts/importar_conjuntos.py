from __future__ import annotations

import argparse
import asyncio
import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

from app.database.connection import async_session_factory  # noqa: E402
from app.models.conjunto import Conjunto  # noqa: E402
from app.models.direccion import Direccion  # noqa: E402
from app.repositories.conjunto_repository import ConjuntoRepository  # noqa: E402
from app.services.address_service import AddressService  # noqa: E402
from app.services.conjunto_catalogo import (  # noqa: E402
    ARCHIVO_POR_DEFECTO,
    leer_conjuntos,
)
from sqlalchemy import select  # noqa: E402

PROVEEDORES_CATALOGO = ("catalogo", "catalogo_sin_coordenadas")


async def sincronizar_direcciones(session) -> int:
    conjuntos = list(
        (await session.execute(select(Conjunto))).scalars().all()
    )
    por_nombre = {
        conjunto.nombre_normalizado: conjunto
        for conjunto in conjuntos
        if conjunto.activo
    }

    direcciones = list(
        (
            await session.execute(
                select(Direccion).where(
                    Direccion.proveedor_geocodificacion.in_(
                        PROVEEDORES_CATALOGO
                    )
                )
            )
        )
        .scalars()
        .all()
    )

    actualizadas = 0
    for direccion in direcciones:
        nombre = AddressService._nombre_conjunto(direccion.direccion_original)
        conjunto = por_nombre.get(nombre)
        if (
            conjunto is None
            or conjunto.latitud is None
            or conjunto.longitud is None
        ):
            continue

        identificador = f"conjunto:{conjunto.id}"
        if (
            direccion.latitud == conjunto.latitud
            and direccion.longitud == conjunto.longitud
            and direccion.identificador_geografico == identificador
        ):
            continue

        direccion.latitud = conjunto.latitud
        direccion.longitud = conjunto.longitud
        direccion.direccion_normalizada = (
            f"Conjunto {conjunto.nombre}, Ciudad Verde, Soacha, Cundinamarca"
        )
        direccion.proveedor_geocodificacion = "catalogo"
        direccion.identificador_geografico = identificador
        direccion.ciudad = direccion.ciudad or "Soacha"
        direccion.departamento = direccion.departamento or "Cundinamarca"
        direccion.pais = direccion.pais or "Colombia"
        actualizadas += 1

    if actualizadas:
        await session.commit()
    return actualizadas


async def importar(conjuntos: list[dict]) -> tuple[int, int, int]:
    repository = ConjuntoRepository()
    creados = actualizados = 0

    async with async_session_factory() as session:
        for datos in conjuntos:
            existente = await repository.get_by_nombre_etapa(
                session,
                datos["nombre_normalizado"],
                datos["etapa"],
            )
            if existente is None:
                session.add(Conjunto(**datos))
                creados += 1
                continue

            existente.nombre = datos["nombre"]
            existente.etapa_nombre = datos["etapa_nombre"] or existente.etapa_nombre
            if datos["referencia"]:
                existente.referencia = datos["referencia"]
            if datos["latitud"] is not None and datos["longitud"] is not None:
                existente.latitud = datos["latitud"]
                existente.longitud = datos["longitud"]
            existente.activo = True
            actualizados += 1

        await session.commit()
        direcciones_actualizadas = await sincronizar_direcciones(session)

    return creados, actualizados, direcciones_actualizadas


async def main() -> None:
    parser = argparse.ArgumentParser(
        description="Importa el catalogo de conjuntos de Ciudad Verde."
    )
    parser.add_argument(
        "--archivo",
        type=Path,
        default=ARCHIVO_POR_DEFECTO,
        help="Ruta del archivo Excel de conjuntos.",
    )
    args = parser.parse_args()

    if not args.archivo.exists():
        raise SystemExit(f"No existe el archivo: {args.archivo}")

    conjuntos = leer_conjuntos(args.archivo)
    con_coordenadas = sum(
        1 for conjunto in conjuntos if conjunto["latitud"] is not None
    )
    print(f"Conjuntos leidos: {len(conjuntos)}")
    print(f"Con coordenadas en el Excel: {con_coordenadas}")

    creados, actualizados, direcciones_actualizadas = await importar(conjuntos)
    print(f"Creados: {creados}")
    print(f"Actualizados: {actualizados}")
    print(f"Direcciones actualizadas: {direcciones_actualizadas}")


if __name__ == "__main__":
    asyncio.run(main())
