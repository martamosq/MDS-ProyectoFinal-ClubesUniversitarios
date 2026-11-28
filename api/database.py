import os
from dotenv import load_dotenv
import psycopg
from psycopg.rows import dict_row

load_dotenv()


def _get_required_env(name: str) -> str:
    value = os.getenv(name)
    if not value:
        raise RuntimeError(f"Falta la variable de entorno obligatoria: {name}")
    return value


def get_connection():
    return psycopg.connect(
        host=_get_required_env("POSTGRES_API_DB_HOST"),
        port=int(os.getenv("POSTGRES_API_DB_PORT", "5432")),
        dbname=_get_required_env("POSTGRES_API_DB"),
        user=_get_required_env("POSTGRES_API_USER"),
        password=_get_required_env("POSTGRES_API_PASSWORD"),
        connect_timeout=5,
        row_factory=dict_row,
    )