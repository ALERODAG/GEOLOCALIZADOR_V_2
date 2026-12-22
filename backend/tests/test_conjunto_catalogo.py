import os
import time
from pathlib import Path

from openpyxl import Workbook, load_workbook

from app.schemas.direccion import DireccionCreate
from app.services.address_service import AddressService
from app.services.conjunto_catalogo import (
    ConjuntoCatalogoExcel,
    leer_conjuntos,
)
from app.services.conjunto_service import ConjuntoService
from app.services.geocoding_service import GeocodingService


def _crear_excel(ruta: Path) -> Path:
    wb = Workbook()
    ws = wb.active
    ws.append(["Etapa 1 (Centro)"])
    ws.append(["Alamo", "4.1, -74.1", None])
    ws.append(["Bambú", None, "detrás de miraflores"])
    ws.append(["Etapa 2 (Rotonda)"])
    ws.append(["Caobo", "4.2, -74.2", None])
    wb.save(ruta)
    wb.close()
    return ruta


def test_leer_conjuntos_desde_excel(tmp_path):
    ruta = _crear_excel(tmp_path / "conjuntos.xlsx")

    conjuntos = leer_conjuntos(ruta)

    assert len(conjuntos) == 3
    assert conjuntos[0]["nombre"] == "Alamo"
    assert conjuntos[0]["etapa"] == 1
    assert conjuntos[0]["etapa_nombre"] == "Centro"
    assert conjuntos[0]["latitud"] == 4.1
    assert conjuntos[0]["longitud"] == -74.1
    assert conjuntos[1]["referencia"] == "detrás de miraflores"
    assert conjuntos[2]["etapa"] == 2
    assert conjuntos[2]["etapa_nombre"] == "Rotonda"


def test_corrige_coordenada_conocida_de_caobo(tmp_path):
    ruta = tmp_path / "conjuntos.xlsx"
    wb = Workbook()
    ws = wb.active
    ws.append(["Etapa 10 (Rotonda)"])
    ws.append(["Caobo", "4.600592008979107, -74.21388204906259", None])
    wb.save(ruta)
    wb.close()

    conjuntos = leer_conjuntos(ruta)

    assert conjuntos[0]["latitud"] == 4.599833
    assert conjuntos[0]["longitud"] == -74.214684


def test_catalogo_busca_por_nombre_acentos_referencia_y_etapa(tmp_path):
    ruta = _crear_excel(tmp_path / "conjuntos.xlsx")
    catalogo = ConjuntoCatalogoExcel(ruta)

    items, total = catalogo.buscar(q="bambu")

    assert total == 1
    assert items[0].nombre == "Bambú"

    items, total = catalogo.buscar(q="miraflores")

    assert total == 1
    assert items[0].nombre == "Bambú"

    items, total = catalogo.buscar(etapa=1, limit=1)

    assert total == 2
    assert len(items) == 1
    assert items[0].etapa == 1


def test_catalogo_busca_numero_dicho_como_romano(tmp_path):
    ruta = tmp_path / "conjuntos.xlsx"
    wb = Workbook()
    ws = wb.active
    ws.append(["Etapa 2 (Nororiental)"])
    ws.append(["Gardenia II", None, None])
    ws.append(["Gardenia III", None, None])
    wb.save(ruta)
    wb.close()
    catalogo = ConjuntoCatalogoExcel(ruta)

    items, total = catalogo.buscar(q="gardenia dos")

    assert total == 1
    assert items[0].nombre == "Gardenia II"

    items, total = catalogo.buscar(q="gardenia 2")

    assert total == 1
    assert items[0].nombre == "Gardenia II"


def test_catalogo_corrige_transcripcion_aproximada(tmp_path):
    ruta = tmp_path / "conjuntos.xlsx"
    wb = Workbook()
    ws = wb.active
    ws.append(["Etapa 2 (Nororiental)"])
    ws.append(["Gardenia II", None, None])
    wb.save(ruta)
    wb.close()
    catalogo = ConjuntoCatalogoExcel(ruta)

    items, total = catalogo.buscar(q="gardemia dos")

    assert total == 1
    assert items[0].nombre == "Gardenia II"


def test_catalogo_obtiene_conjunto_por_nombre(tmp_path):
    ruta = _crear_excel(tmp_path / "conjuntos.xlsx")
    catalogo = ConjuntoCatalogoExcel(ruta)

    conjunto = catalogo.get_by_nombre("caobo")

    assert conjunto is not None
    assert conjunto.nombre == "Caobo"
    assert conjunto.latitud == 4.2
    assert conjunto.longitud == -74.2


def test_catalogo_recarga_cuando_cambia_el_excel(tmp_path):
    ruta = _crear_excel(tmp_path / "conjuntos.xlsx")
    catalogo = ConjuntoCatalogoExcel(ruta)

    assert catalogo.get_by_nombre("caobo").latitud == 4.2

    wb = load_workbook(ruta)
    ws = wb.active
    for fila in ws.iter_rows():
        if fila[0].value == "Caobo":
            fila[1].value = "4.3, -74.3"
    wb.save(ruta)
    wb.close()
    os.utime(ruta, (time.time() + 5, time.time() + 5))

    assert catalogo.get_by_nombre("caobo").latitud == 4.3


async def test_conjunto_service_usa_el_excel(tmp_path):
    ruta = _crear_excel(tmp_path / "conjuntos.xlsx")
    catalogo = ConjuntoCatalogoExcel(ruta)
    servicio = ConjuntoService(catalogo=catalogo)

    items, total = await servicio.buscar(None, q="caobo")

    assert total == 1
    assert items[0].nombre == "Caobo"


async def test_direccion_de_conjunto_sin_coordenadas_no_geocodifica(
    session,
    fake_providers,
    tmp_path,
):
    ruta = _crear_excel(tmp_path / "conjuntos.xlsx")
    catalogo = ConjuntoCatalogoExcel(ruta)
    servicio = AddressService(
        geocoding_service=GeocodingService(fake_providers.geocoder),
        conjunto_catalogo=catalogo,
    )

    direccion = await servicio.crear(
        session,
        DireccionCreate(
            nombre="Bambú",
            direccion_original="Bambú",
            pais="Colombia",
        ),
    )

    assert direccion.latitud is None
    assert direccion.longitud is None
    assert direccion.proveedor_geocodificacion == "catalogo_sin_coordenadas"
    assert direccion.identificador_geografico.startswith("conjunto:")
    assert fake_providers.geocoder.calls == 0


async def test_direccion_de_conjunto_usa_coordenadas_del_excel(
    session,
    fake_providers,
    tmp_path,
):
    ruta = _crear_excel(tmp_path / "conjuntos.xlsx")
    catalogo = ConjuntoCatalogoExcel(ruta)
    servicio = AddressService(
        geocoding_service=GeocodingService(fake_providers.geocoder),
        conjunto_catalogo=catalogo,
    )

    direccion = await servicio.crear(
        session,
        DireccionCreate(
            nombre="Caobo",
            direccion_original="Caobo",
            pais="Colombia",
        ),
    )

    assert direccion.latitud == 4.2
    assert direccion.longitud == -74.2
    assert direccion.proveedor_geocodificacion == "catalogo"
    assert fake_providers.geocoder.calls == 0
