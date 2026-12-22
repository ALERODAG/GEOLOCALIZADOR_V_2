import math
from collections.abc import Iterable, Sequence

EARTH_RADIUS_M = 6_371_000.0


def haversine_m(
    lat1: float,
    lon1: float,
    lat2: float,
    lon2: float,
) -> float:
    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    delta_phi = math.radians(lat2 - lat1)
    delta_lambda = math.radians(lon2 - lon1)

    a = (
        math.sin(delta_phi / 2) ** 2
        + math.cos(phi1) * math.cos(phi2) * math.sin(delta_lambda / 2) ** 2
    )
    return 2 * EARTH_RADIUS_M * math.atan2(math.sqrt(a), math.sqrt(1 - a))


def _project(lat: float, lon: float, lat0: float) -> tuple[float, float]:
    x = math.radians(lon) * math.cos(math.radians(lat0)) * EARTH_RADIUS_M
    y = math.radians(lat) * EARTH_RADIUS_M
    return x, y


def distance_to_segment_m(
    lat: float,
    lon: float,
    start: tuple[float, float],
    end: tuple[float, float],
) -> float:
    lat0 = (start[0] + end[0]) / 2
    px, py = _project(lat, lon, lat0)
    ax, ay = _project(start[0], start[1], lat0)
    bx, by = _project(end[0], end[1], lat0)

    dx, dy = bx - ax, by - ay
    if dx == 0 and dy == 0:
        return math.hypot(px - ax, py - ay)

    t = ((px - ax) * dx + (py - ay) * dy) / (dx * dx + dy * dy)
    t = max(0.0, min(1.0, t))
    closest_x = ax + t * dx
    closest_y = ay + t * dy
    return math.hypot(px - closest_x, py - closest_y)


def distance_to_polyline_m(
    lat: float,
    lon: float,
    polyline: Sequence[Sequence[float]],
) -> float | None:
    if len(polyline) < 2:
        if len(polyline) == 1:
            return haversine_m(lat, lon, polyline[0][0], polyline[0][1])
        return None

    minimum = float("inf")
    for index in range(len(polyline) - 1):
        start = (polyline[index][0], polyline[index][1])
        end = (polyline[index + 1][0], polyline[index + 1][1])
        minimum = min(minimum, distance_to_segment_m(lat, lon, start, end))
    return minimum


def geojson_to_latlon(geojson: dict | None) -> list[list[float]]:
    if not geojson:
        return []

    coordinates = geojson.get("coordinates", [])
    if geojson.get("type") == "LineString":
        return [[point[1], point[0]] for point in coordinates if len(point) >= 2]

    if geojson.get("type") == "MultiLineString":
        result: list[list[float]] = []
        for line in coordinates:
            result.extend([point[1], point[0]] for point in line if len(point) >= 2)
        return result

    return []


def path_length_m(points: Iterable[Sequence[float]]) -> float:
    points = list(points)
    return sum(
        haversine_m(points[i][0], points[i][1], points[i + 1][0], points[i + 1][1])
        for i in range(len(points) - 1)
    )
