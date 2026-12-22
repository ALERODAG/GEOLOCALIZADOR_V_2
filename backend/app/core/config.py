from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parents[2]
DEFAULT_DATA_DIR = BASE_DIR / "data"
DEFAULT_DATABASE_URL = (
    f"sqlite+aiosqlite:///{(DEFAULT_DATA_DIR / 'geolocalizacion.db').as_posix()}"
)


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=BASE_DIR / ".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    app_name: str = "Sistema Web de Optimización de Rutas Residenciales"
    app_version: str = "0.1.0"
    environment: str = "development"
    debug: bool = False
    api_v1_prefix: str = "/api/v1"
    log_level: str = "INFO"

    database_url: str = DEFAULT_DATABASE_URL
    sqlite_busy_timeout_ms: int = 5000

    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    geocoding_provider: str = "mapbox"
    routing_provider: str = "mapbox"
    mapbox_access_token: str = ""
    nominatim_url: str = "https://nominatim.openstreetmap.org"
    nominatim_user_agent: str = "sistema-rutas-personal/0.1"
    osrm_url: str = "https://router.project-osrm.org"
    google_maps_api_key: str | None = None

    geocoding_proximity: str = "-74.10,4.62"
    geocoding_bbox: str = "-74.35,4.45,-73.95,4.85"

    conjuntos_source: str = "excel"
    conjuntos_excel_path: str = (
        r"D:\DESARROLLO_DE_SOFTWARE\app_navegacion\consjuntos.xlsx"
    )

    gemini_enabled: bool = True
    gemini_api_key: str = ""
    gemini_model: str = "gemini-3.5-flash-lite"
    gemini_timeout_seconds: int = 20
    gemini_max_sugerencias: int = 8

    optimization_time_limit_seconds: int = 3
    optimization_max_destinos: int = 200
    desviacion_umbral_metros: int = 120
    recalc_min_interval_seconds: int = 25
    geocoding_cache_ttl_days: int = 180
    routes_cache_ttl_days: int = 60
    historico_habilitado: bool = True

    @property
    def data_dir(self) -> Path:
        return DEFAULT_DATA_DIR

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def is_sqlite(self) -> bool:
        return self.database_url.startswith("sqlite")


@lru_cache
def get_settings() -> Settings:
    return Settings()
