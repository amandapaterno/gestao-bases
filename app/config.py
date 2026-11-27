import os
from functools import lru_cache
from pydantic_settings import BaseSettings

class Settings(BaseSettings):
    DATABASE_URL: str = os.getenv(
        "DATABASE_URL",
        "postgresql+psycopg2://portalcustos:senha_forte_mudar@db:5432/portalcustos"
    )
    SECRET_KEY: str = os.getenv("SECRET_KEY", "chave_secreta_mudar_32_caracteres_ou_mais")
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 480
    UPLOAD_DIR: str = "uploads"
    ALLOWED_BASES: list = ["CD", "TECA", "ADM"]
    ADMIN_EMAIL: str = os.getenv("ADMIN_EMAIL", "admin@suaempresa.com")
    ADMIN_PASSWORD: str = os.getenv("ADMIN_PASSWORD", "Mudar123!")

@lru_cache()
def get_settings():
    return Settings()
