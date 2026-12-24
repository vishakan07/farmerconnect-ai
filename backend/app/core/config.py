from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_name: str = "FarmerConnect AI"
    app_env: str = "development"
    api_v1_prefix: str = "/api/v1"
    secret_key: str = "change-me-in-prod-use-env"
    access_token_expire_minutes: int = 60
    refresh_token_expire_days: int = 7

    # Default to SQLite for zero-dependency local runs; set DATABASE_URL to Postgres/PostGIS in prod.
    database_url: str = "sqlite:///./storage/farmerconnect.db"

    redis_url: str = "redis://localhost:6379/0"
    cors_origins: str = "http://localhost:3000,http://127.0.0.1:3000"

    upload_dir: str = "./storage/uploads"
    max_upload_mb: int = 5

    osrm_base_url: str = "https://router.project-osrm.org"
    agmarknet_api_key: str = ""
    weather_api_key: str = ""

    @property
    def cors_origins_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


settings = Settings()
