import os
from dataclasses import dataclass
from functools import lru_cache

try:
    from dotenv import load_dotenv

    load_dotenv()
except ImportError:  # pragma: no cover
    pass


@dataclass(frozen=True)
class Settings:
    database_url: str
    supabase_url: str
    jwt_secret: str
    service_key: str
    storage_bucket: str
    cors_origins: list
    upload_dir: str
    tz_offset_minutes: int
    auto_create_tables: bool
    max_upload_mb: int


@lru_cache
def get_settings() -> Settings:
    env = os.environ.get
    origins = [o.strip() for o in env("CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173").split(",") if o.strip()]
    return Settings(
        database_url=env("DATABASE_URL", "sqlite:///./stockpilot_dev.db"),
        supabase_url=env("SUPABASE_URL", "").rstrip("/"),
        jwt_secret=env("SUPABASE_JWT_SECRET", ""),
        service_key=env("SUPABASE_SERVICE_KEY", ""),
        storage_bucket=env("SUPABASE_STORAGE_BUCKET", "product-images"),
        cors_origins=origins,
        upload_dir=env("UPLOAD_DIR", "./uploads"),
        tz_offset_minutes=int(env("TZ_OFFSET_MINUTES", "330")),
        auto_create_tables=env("AUTO_CREATE_TABLES", "false").lower() == "true",
        max_upload_mb=int(env("MAX_UPLOAD_MB", "3")),
    )
