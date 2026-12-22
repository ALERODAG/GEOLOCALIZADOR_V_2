from pathlib import Path

from openpyxl import Workbook

from app.providers.base import ConjuntoSugerido
from app.schemas.direccion import DireccionCreate
from app.services.address_service import AddressService
from app.services.conjunto_catalogo import ConjuntoCatalogoExcel
from app.services.conjunto_service import ConjuntoService
from app.services.geocoding_service import GeocodingService
from app.services.ia_conjuntos_service import IAConjuntosService
from tests.fakes import FakeCatalogAIProvider


def _crear_excel(ruta: Path) -> Path:
    wb = Workbook()
    ws = wb.active
    ws.append(["Etapa 1 (Centro)"])
    ws.append(["Caobo", "4.2, -74.2", None])
    wb.save(ruta)
    wb.close()
    return ruta


def _servicio_ia(*sugerencias: ConjuntoSugerido):
    provider = FakeCatalogAIProvider()
    provider.sugerencias = list(sugerencias)
    return IAConjuntosService(provider), provider


async def test_mapea_sugerencias_y_exige_coordenadas():
    servicio, _ = _servicio_ia(
        ConjuntoSugerido(
            nombre="Gardenia II",
            etapa=3,
            etapa_nombre="Rotonda",
            latitud=4.61,
            longitud=-74.12,
            confianza=0.8,
        )
    )

    item = await servicio.resolver_con_coordenadas("gardenia dos")

    assert item is not None
    assert item.nombre == "Gardenia II"
    assert item.etapa == 3
    assert item.origen == "gemini"
    assert item.confianza == 0.8


async def test_sin_coordenadas_no_resuelve_pero_si_sugiere():
    servicio, _ = _servicio_ia(
        ConjuntoSugerido(nombre="Gardenia II", confianza=0.4)
    )

    items = await servicio.buscar_items("gardenia dos")
    resuelto = await servicio.resolver_con_coordenadas("gardenia dos")

    assert len(items) == 1
    assert resuelto is None


async def test_cachea_consultas_repetidas():
    servicio, provider = _servicio_ia(
        ConjuntoSugerido(nombre="Caobo", latitud=4.2, longitud=-74.2)
    )

    await servicio.buscar_items("caobo")
    await servicio.buscar_items("caobo")

    assert provider.consultas == ["caobo"]


async def test_conjunto_service_usa_ia_si_el_excel_no_tiene_resultados(tmp_path):
    catalogo = ConjuntoCatalogoExcel(_crear_excel(tmp_path / "conjuntos.xlsx"))
    ia, _ = _servicio_ia(
        ConjuntoSugerido(
            nombre="Orquídea",
            etapa=4,
            latitud=4.63,
            longitud=-74.14,
            confianza=0.7,
        )
    )
    servicio = ConjuntoService(catalogo=catalogo, ia=ia)

    items, total = await servicio.buscar(None, q="orquidea")

    assert total == 1
    assert items[0].nombre == "Orquídea"
    assert items[0].origen == "gemini"


async def test_conjunto_service_ancla_con_coordenadas_del_mapa(
    session,
    fake_providers,
    tmp_path,
):
    catalogo = ConjuntoCatalogoExcel(_crear_excel(tmp_path / "conjuntos.xlsx"))
    ia, _ = _servicio_ia(
        ConjuntoSugerido(nombre="Orquídea", etapa=4, confianza=0.7)
    )
    servicio = ConjuntoService(
        catalogo=catalogo,
        ia=ia,
        geocoding=GeocodingService(fake_providers.geocoder),
    )

    items, total = await servicio.buscar(session, q="orquidea")

    assert total == 1
    assert items[0].nombre == "Orquídea"
    assert items[0].latitud is not None
    assert items[0].longitud is not None


async def test_conjunto_service_prefiere_coordenadas_del_excel(
    session,
    fake_providers,
    tmp_path,
):
    catalogo = ConjuntoCatalogoExcel(_crear_excel(tmp_path / "conjuntos.xlsx"))
    ia, _ = _servicio_ia(
        ConjuntoSugerido(nombre="Caobo", etapa=1, confianza=0.6)
    )
    servicio = ConjuntoService(
        catalogo=catalogo,
        ia=ia,
        geocoding=GeocodingService(fake_providers.geocoder),
    )

    items, total = await servicio.buscar(session, q="zzz caobo")

    assert total == 1
    assert items[0].origen == "catalogo"
    assert items[0].latitud == 4.2
    assert items[0].longitud == -74.2


async def test_conjunto_service_conserva_coordenadas_de_ia_para_lugares(
    session,
    fake_providers,
    tmp_path,
):
    catalogo = ConjuntoCatalogoExcel(_crear_excel(tmp_path / "conjuntos.xlsx"))
    ia, _ = _servicio_ia(
        ConjuntoSugerido(
            nombre="Centro Comercial Mercurio",
            latitud=4.5786,
            longitud=-74.2163,
            confianza=0.9,
        )
    )
    servicio = ConjuntoService(
        catalogo=catalogo,
        ia=ia,
        geocoding=GeocodingService(fake_providers.geocoder),
    )

    items, total = await servicio.buscar(session, q="centro comercial mercurio")

    assert total == 1
    assert items[0].etapa == 0
    assert items[0].latitud == 4.5786
    assert items[0].longitud == -74.2163
    assert items[0].referencia is not None


async def test_address_service_no_consulta_ia_de_conjuntos_para_lugares(
    session,
    fake_providers,
):
    ia, provider = _servicio_ia(
        ConjuntoSugerido(nombre="Mercurio", latitud=1.0, longitud=1.0)
    )
    servicio = AddressService(
        geocoding_service=GeocodingService(fake_providers.geocoder),
        ia_conjuntos=ia,
    )

    direccion = await servicio.crear(
        session,
        DireccionCreate(
            nombre="Centro Comercial Mercurio",
            direccion_original="Centro Comercial Mercurio",
            pais="Colombia",
        ),
    )

    assert provider.consultas == []
    assert direccion.proveedor_geocodificacion == fake_providers.geocoder.name


async def test_address_service_usa_coordenadas_de_ia(
    session,
    fake_providers,
    tmp_path,
):
    catalogo = ConjuntoCatalogoExcel(_crear_excel(tmp_path / "conjuntos.xlsx"))
    ia, _ = _servicio_ia(
        ConjuntoSugerido(
            nombre="Orquídea",
            etapa=4,
            latitud=4.63,
            longitud=-74.14,
            confianza=0.7,
        )
    )
    servicio = AddressService(
        geocoding_service=GeocodingService(fake_providers.geocoder),
        conjunto_catalogo=catalogo,
        ia_conjuntos=ia,
    )

    direccion = await servicio.crear(
        session,
        DireccionCreate(
            nombre="Orquídea",
            direccion_original="Orquídea",
            pais="Colombia",
        ),
    )

    assert direccion.latitud == 4.63
    assert direccion.longitud == -74.14
    assert direccion.proveedor_geocodificacion == "gemini"
    assert fake_providers.geocoder.calls == 0
