from __future__ import annotations

import logging
from dataclasses import dataclass, field

logger = logging.getLogger(__name__)

try:
    from ortools.constraint_solver import pywrapcp, routing_enums_pb2

    ORTOOLS_AVAILABLE = True
except ImportError:  # pragma: no cover - depende del entorno
    ORTOOLS_AVAILABLE = False


@dataclass
class OptimizationResult:
    orden: list[int]
    distancia_metros: int
    duracion_segundos: int
    heuristica: bool = False
    advertencias: list[str] = field(default_factory=list)


class OptimizationService:
    def optimize(
        self,
        distancias: list[list[float]],
        duraciones: list[list[float]],
        *,
        modalidad: str = "distancia",
        volver_origen: bool = False,
        time_limit_seconds: int = 3,
        max_destinos: int = 200,
    ) -> OptimizationResult:
        if not distancias or len(distancias) != len(duraciones):
            raise ValueError("Las matrices de distancia y duración no son válidas.")

        destinos = len(distancias) - 1
        if destinos <= 0:
            return OptimizationResult([], 0, 0)

        if destinos > max_destinos:
            raise ValueError(
                f"El recorrido supera el máximo de {max_destinos} destinos."
            )

        if destinos <= 10:
            return self._optimize_exacto(
                distancias,
                duraciones,
                modalidad=modalidad,
                volver_origen=volver_origen,
            )

        if ORTOOLS_AVAILABLE:
            try:
                return self._optimize_with_ortools(
                    distancias,
                    duraciones,
                    modalidad=modalidad,
                    volver_origen=volver_origen,
                    time_limit_seconds=time_limit_seconds,
                )
            except Exception:
                logger.exception("OR-Tools falló; se usará la heurística de respaldo")

        return self._fallback(
            distancias,
            duraciones,
            modalidad=modalidad,
            volver_origen=volver_origen,
        )

    def _optimize_exacto(
        self,
        distancias: list[list[float]],
        duraciones: list[list[float]],
        *,
        modalidad: str,
        volver_origen: bool,
    ) -> OptimizationResult:
        total = len(distancias) - 1
        base = duraciones if modalidad == "tiempo" else distancias
        infinito = float("inf")
        estados = 1 << total
        coste = [[infinito] * total for _ in range(estados)]
        anterior = [[-1] * total for _ in range(estados)]

        for destino in range(total):
            coste[1 << destino][destino] = base[0][destino + 1]

        for mascara in range(estados):
            for destino in range(total):
                if not (mascara >> destino) & 1 or coste[mascara][destino] == infinito:
                    continue
                for siguiente in range(total):
                    if (mascara >> siguiente) & 1:
                        continue
                    nueva_mascara = mascara | (1 << siguiente)
                    valor = (
                        coste[mascara][destino]
                        + base[destino + 1][siguiente + 1]
                    )
                    if valor < coste[nueva_mascara][siguiente]:
                        coste[nueva_mascara][siguiente] = valor
                        anterior[nueva_mascara][siguiente] = destino

        completa = estados - 1
        if volver_origen:
            ultimo = min(
                range(total),
                key=lambda destino: coste[completa][destino] + base[destino + 1][0],
            )
        else:
            ultimo = min(range(total), key=lambda destino: coste[completa][destino])

        orden: list[int] = []
        mascara, destino = completa, ultimo
        while destino >= 0:
            orden.append(destino)
            predecesor = anterior[mascara][destino]
            mascara ^= 1 << destino
            destino = predecesor
        orden.reverse()

        distancia, duracion = self._calcular_totales(
            orden,
            distancias,
            duraciones,
            volver_origen=volver_origen,
        )
        return OptimizationResult(
            orden=orden,
            distancia_metros=int(round(distancia)),
            duracion_segundos=int(round(duracion)),
            heuristica=False,
        )

    def _optimize_with_ortools(
        self,
        distancias: list[list[float]],
        duraciones: list[list[float]],
        *,
        modalidad: str,
        volver_origen: bool,
        time_limit_seconds: int,
    ) -> OptimizationResult:
        size = len(distancias)
        destinos = size - 1
        base = duraciones if modalidad == "tiempo" else distancias

        num_nodes = size if volver_origen else size + 1
        end_node = 0 if volver_origen else size
        manager = pywrapcp.RoutingIndexManager(
            num_nodes,
            1,
            [0],
            [end_node],
        )
        routing = pywrapcp.RoutingModel(manager)

        def transit_callback(from_index: int, to_index: int) -> int:
            from_node = manager.IndexToNode(from_index)
            to_node = manager.IndexToNode(to_index)
            if not volver_origen and (from_node == size or to_node == size):
                return 0
            return int(round(base[from_node][to_node]))

        callback_index = routing.RegisterTransitCallback(transit_callback)
        routing.SetArcCostEvaluatorOfAllVehicles(callback_index)

        parameters = pywrapcp.DefaultRoutingSearchParameters()
        parameters.first_solution_strategy = (
            routing_enums_pb2.FirstSolutionStrategy.PATH_CHEAPEST_ARC
        )
        parameters.local_search_metaheuristic = (
            routing_enums_pb2.LocalSearchMetaheuristic.GUIDED_LOCAL_SEARCH
        )
        parameters.time_limit.FromSeconds(max(1, int(time_limit_seconds)))
        parameters.log_search = False

        solution = routing.SolveWithParameters(parameters)
        if solution is None:
            logger.warning("OR-Tools no encontró solución; se usará heurística")
            return self._fallback(
                distancias,
                duraciones,
                modalidad=modalidad,
                volver_origen=volver_origen,
            )

        order: list[int] = []
        index = routing.Start(0)
        while not routing.IsEnd(index):
            node = manager.IndexToNode(index)
            if 0 < node <= destinos:
                order.append(node - 1)
            index = solution.Value(routing.NextVar(index))

        if sorted(order) != list(range(destinos)):
            logger.warning("OR-Tools devolvió un orden incompleto; usando heurística")
            return self._fallback(
                distancias,
                duraciones,
                modalidad=modalidad,
                volver_origen=volver_origen,
            )

        distancia, duracion = self._calcular_totales(
            order,
            distancias,
            duraciones,
            volver_origen=volver_origen,
        )
        return OptimizationResult(
            orden=order,
            distancia_metros=int(round(distancia)),
            duracion_segundos=int(round(duracion)),
            heuristica=False,
        )

    def _fallback(
        self,
        distancias: list[list[float]],
        duraciones: list[list[float]],
        *,
        modalidad: str,
        volver_origen: bool,
    ) -> OptimizationResult:
        size = len(distancias)
        base = duraciones if modalidad == "tiempo" else distancias
        pendientes = set(range(1, size))
        order: list[int] = []
        current = 0

        while pendientes:
            siguiente = min(pendientes, key=lambda node: base[current][node])
            order.append(siguiente - 1)
            pendientes.remove(siguiente)
            current = siguiente

        order = self._mejorar_2opt(
            order,
            base,
            volver_origen=volver_origen,
        )
        distancia, duracion = self._calcular_totales(
            order,
            distancias,
            duraciones,
            volver_origen=volver_origen,
        )

        return OptimizationResult(
            orden=order,
            distancia_metros=int(round(distancia)),
            duracion_segundos=int(round(duracion)),
            heuristica=True,
            advertencias=[
                "Se utilizó una solución heurística; puede no ser óptima."
            ],
        )

    @staticmethod
    def _coste(
        order: list[int],
        base: list[list[float]],
        volver_origen: bool,
    ) -> float:
        path = [0] + [node + 1 for node in order]
        if volver_origen:
            path.append(0)
        return sum(base[path[i]][path[i + 1]] for i in range(len(path) - 1))

    def _mejorar_2opt(
        self,
        order: list[int],
        base: list[list[float]],
        *,
        volver_origen: bool,
    ) -> list[int]:
        if len(order) < 3:
            return order

        improved = True
        best_cost = self._coste(order, base, volver_origen)
        while improved:
            improved = False
            for i in range(len(order) - 1):
                for j in range(i + 1, len(order)):
                    candidate = order[:i] + list(reversed(order[i : j + 1])) + order[j + 1 :]
                    candidate_cost = self._coste(candidate, base, volver_origen)
                    if candidate_cost + 1e-9 < best_cost:
                        order = candidate
                        best_cost = candidate_cost
                        improved = True
                        break
                if improved:
                    break
        return order

    @staticmethod
    def _calcular_totales(
        order: list[int],
        distancias: list[list[float]],
        duraciones: list[list[float]],
        *,
        volver_origen: bool,
    ) -> tuple[float, float]:
        path = [0] + [node + 1 for node in order]
        if volver_origen:
            path.append(0)

        distancia = sum(
            distancias[path[i]][path[i + 1]] for i in range(len(path) - 1)
        )
        duracion = sum(
            duraciones[path[i]][path[i + 1]] for i in range(len(path) - 1)
        )
        return distancia, duracion
