from openpyxl import Workbook

from app.schemas.direccion import DireccionCreate
from app.services.address_service import AddressService
from app.services.conjunto_catalogo import ConjuntoCatalogoExcel
from app.services.geocoding_service import GeocodingService
from app.utils.geo import haversine_m

CAOBO_REFERENCIA = (4.599833, -74.214684)
ORIGEN = (4.61, -74.11)


def _excel_caobo(ruta):
    wb = Workbook()
    ws = wb.active
    ws.append(["Etapa 10 (Rotonda)"])
    ws.append(["Caobo", "4.600592008979107, -74.21388204906259", None])
    wb.save(ruta)
    wb.close()
    return ruta


def _servicio(fake_providers, catalogo=None):
    return AddressService(
        geocoding_service=GeocodingService(fake_providers.geocoder),
        conjunto_catalogo=catalogo,
    )


async def test_precision_coordenadas_del_catalogo(session, fake_providers, tmp_path):
    catalogo = ConjuntoCatalogoExcel(_excel_caobo(tmp_path / "conjuntos.xlsx"))
    direccion = await _servicio(fake_providers, catalogo).crear(
        session,
        DireccionCreate(
            nombre="Caobo",
            direccion_original="Caobo",
            pais="Colombia",
        ),
    )

    error = haversine_m(
        direccion.latitud,
        direccion.longitud,
        *CAOBO_REFERENCIA,
    )

    print(f"[precision] error coordenada Caobo: {error:.3f} m")
    assert (direccion.latitud, direccion.longitud) == CAOBO_REFERENCIA
    assert error < 1.0
    assert fake_providers.geocoder.calls == 0


async def test_precision_geocodificacion(session, fake_providers):
    servicio = _servicio(fake_providers)
    direccion = await servicio.crear(
        session,
        DireccionCreate(
            nombre="Casa",
            direccion_original="Calle 10 # 20-30",
            ciudad="Bogotá",
            pais="Colombia",
        ),
    )
    referencia = await fake_providers.geocoder.geocode(
        "Calle 10 # 20-30", "Bogotá", "Colombia"
    )

    error = haversine_m(
        direccion.latitud,
        direccion.longitud,
        referencia.latitud,
        referencia.longitud,
    )

    print(f"[precision] error geocodificación: {error:.3f} m")
    assert error < 0.5
    assert 4.4 < direccion.latitud < 4.8
    assert -74.4 < direccion.longitud < -73.8


def test_precision_calculo_de_distancias():
    referencia_grado_latitud = 111194.93
    error = abs(
        haversine_m(0.0, 0.0, 1.0, 0.0) - referencia_grado_latitud
    )

    print(f"[precision] error en 1° de latitud: {error:.3f} m")
    assert error < 1.0


async def test_precision_orden_por_distancia(session, fake_providers):
    servicio = _servicio(fake_providers)
    coordenadas = [
        (4.70, -74.20),
        (4.6101, -74.1101),
        (4.63, -74.13),
    ]
    for nombre, (latitud, longitud) in zip(
        ["Lejos", "Cerca", "Medio"], coordenadas
    ):
        await servicio.crear(
            session,
            DireccionCreate(
                nombre=nombre,
                direccion_original=nombre,
                latitud=latitud,
                longitud=longitud,
            ),
        )

    distancias = sorted(
        haversine_m(*ORIGEN, latitud, longitud)
        for latitud, longitud in coordenadas
    )

    print(f"[precision] distancias ordenadas: {[round(d, 1) for d in distancias]}")
    assert distancias[0] < 50
    assert distancias[0] < distancias[1] < distancias[2]
