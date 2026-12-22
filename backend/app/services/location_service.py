import asyncio
from datetime import datetime

from app.database.base import utc_now
from app.schemas.ubicacion import UbicacionOut

GLOBAL_KEY = 0


class LocationService:
    def __init__(self) -> None:
        self._locations: dict[int, UbicacionOut] = {}
        self._lock = asyncio.Lock()

    async def actualizar(
        self,
        *,
        latitud: float,
        longitud: float,
        precision_metros: float | None,
        recorrido_id: int | None,
    ) -> UbicacionOut:
        location = UbicacionOut(
            latitud=latitud,
            longitud=longitud,
            precision_metros=precision_metros,
            recorrido_id=recorrido_id,
            actualizada_en=utc_now(),
        )
        async with self._lock:
            self._locations[GLOBAL_KEY] = location
            if recorrido_id is not None:
                self._locations[recorrido_id] = location
        return location

    async def obtener(self, recorrido_id: int | None = None) -> UbicacionOut | None:
        async with self._lock:
            return self._locations.get(
                recorrido_id if recorrido_id is not None else GLOBAL_KEY
            )

    async def limpiar(self, recorrido_id: int) -> None:
        async with self._lock:
            self._locations.pop(recorrido_id, None)

    def obtener_sincrono(self, recorrido_id: int | None = None) -> UbicacionOut | None:
        return self._locations.get(
            recorrido_id if recorrido_id is not None else GLOBAL_KEY
        )


location_service = LocationService()
