import asyncio

import httpx

from app.core.config import get_settings


async def main():
    token = get_settings().mapbox_access_token
    if not token:
        raise SystemExit("MAPBOX_ACCESS_TOKEN no está configurado en el archivo .env")
    async with httpx.AsyncClient(base_url="https://api.mapbox.com", timeout=12) as c:
        try:
            r = await c.get(
                "/geocoding/v5/mapbox.places/Ciudad%20Verde.json",
                params={"access_token": token, "limit": 1},
            )
            print("STATUS", r.status_code)
            print(r.text[:300])
        except Exception as exc:  # noqa: BLE001
            print("ERROR", type(exc).__name__, exc)


asyncio.run(main())
