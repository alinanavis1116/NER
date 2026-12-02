"""Application settings (environment variables / .env)."""
from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = "postgresql+psycopg2://ner:ner@localhost:5432/ner"
    cors_origins: str = "*"  # comma separated list, or *
    upload_dir: str = "uploads"
    max_upload_mb: int = 5

    # GPS devices must send this in the X-API-Key header when set (leave empty to disable)
    gps_api_key: str = ""

    weather_mode: str = "live"  # live (Open-Meteo, auto-fallback) | simulated
    weather_ttl_seconds: int = 900

    risk_refresh_seconds: int = 60
    simulate_gps: bool = True  # move demo vehicles; set false when real GPS devices report
    sim_tick_seconds: int = 5
    sim_speedup: float = 120.0  # 1 real second = this many simulated seconds of driving

    osrm_url: str = ""  # e.g. http://osrm:5000 (self-hosted) - refreshes corridor geometry
    modal_inference_url: str = ""  # optional Modal endpoint serving the risk model
    seed_on_start: bool = True


@lru_cache
def get_settings() -> Settings:
    return Settings()
