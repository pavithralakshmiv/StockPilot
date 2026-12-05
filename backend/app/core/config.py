

import os
from dotenv import load_dotenv

load_dotenv()


class Settings:
    def __init__(self):
        self.database_url = os.getenv("DATABASE_URL")
        self.jwt_secret = os.getenv("SUPABASE_JWT_SECRET")

        self.supabase_url = os.getenv("SUPABASE_URL")
        self.supabase_publishable_key = os.getenv(
            "SUPABASE_PUBLISHABLE_KEY"
        )

        self.cors_origins = [
            origin
            for origin in os.getenv(
                "CORS_ORIGINS",
                "http://localhost:5173"
            ).split(",")
            if origin
        ]


settings = Settings()
