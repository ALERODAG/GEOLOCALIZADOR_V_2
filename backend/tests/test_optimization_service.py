from app.services import optimization_service as optimization_module
from app.services.optimization_service import OptimizationService


def matriz_lineal():
    distancias = [
        [0, 10, 20, 30],
        [10, 0, 10, 20],
        [20, 10, 0, 10],
        [30, 20, 10, 0],
    ]
    duraciones = [[value / 10 for value in row] for row in distancias]
    return distancias, duraciones


def test_optimiza_menor_distancia_y_orden():
    distancias, duraciones = matriz_lineal()
    service = OptimizationService()

    result = service.optimize(
        distancias,
        duraciones,
        modalidad="distancia",
        volver_origen=False,
        time_limit_seconds=1,
    )

    assert result.orden == [0, 1, 2]
    assert result.distancia_metros == 30
    assert result.duracion_segundos == 3


def test_optimiza_por_tiempo_cuando_difiere_de_distancia():
    distancias = [
        [0, 5, 10],
        [5, 0, 100],
        [10, 100, 0],
    ]
    duraciones = [
        [0, 100, 1],
        [100, 0, 1],
        [1, 1, 0],
    ]
    service = OptimizationService()

    result = service.optimize(
        distancias,
        duraciones,
        modalidad="tiempo",
        volver_origen=False,
        time_limit_seconds=1,
    )

    assert result.orden == [1, 0]
    assert result.duracion_segundos == 2


def test_regreso_al_origen_incrementa_total():
    distancias, duraciones = matriz_lineal()
    service = OptimizationService()

    abierto = service.optimize(
        distancias,
        duraciones,
        volver_origen=False,
        time_limit_seconds=1,
    )
    cerrado = service.optimize(
        distancias,
        duraciones,
        volver_origen=True,
        time_limit_seconds=1,
    )

    assert cerrado.distancia_metros == 60
    assert cerrado.distancia_metros > abierto.distancia_metros


def test_fallback_heuristica_si_ortools_no_esta(monkeypatch):
    monkeypatch.setattr(optimization_module, "ORTOOLS_AVAILABLE", False)
    size = 13
    base = [[0 if i == j else abs(i - j) * 10 for j in range(size)] for i in range(size)]
    service = OptimizationService()

    result = service.optimize(
        base,
        [[value / 10 for value in fila] for fila in base],
        volver_origen=False,
        time_limit_seconds=1,
    )

    assert result.heuristica is True
    assert sorted(result.orden) == list(range(size - 1))
