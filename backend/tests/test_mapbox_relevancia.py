from app.providers.mapbox_provider import _coincidencia_relevante


def test_rechaza_resultado_sin_relacion():
    assert not _coincidencia_relevante(
        "Rotonda San Maron",
        "centro comercial mercurio",
    )


def test_rechaza_coincidencia_solo_generica():
    assert not _coincidencia_relevante("Parque", "parque principal soacha")


def test_acepta_coincidencia_con_numero_de_direccion():
    assert _coincidencia_relevante("Calle 45", "Calle 45 # 7-12")


def test_acepta_nombre_propio():
    assert _coincidencia_relevante("Gardenia II", "gardenia dos")
