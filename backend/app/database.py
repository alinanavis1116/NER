"""SQLAlchemy engine/session set-up for PostgreSQL + PostGIS."""
import logging
import time

from sqlalchemy import create_engine, text
from sqlalchemy.orm import DeclarativeBase, sessionmaker

from .config import get_settings

log = logging.getLogger("ner.db")

engine = create_engine(get_settings().database_url, pool_pre_ping=True, pool_size=10, max_overflow=10)
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


class Base(DeclarativeBase):
    pass


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_db(retries: int = 20, delay: float = 2.0) -> None:
    """Enable PostGIS and create tables. Retries while the database container starts."""
    from . import models  # noqa: F401  (registers tables)

    last: Exception | None = None
    for attempt in range(1, retries + 1):
        try:
            with engine.begin() as conn:
                conn.execute(text("CREATE EXTENSION IF NOT EXISTS postgis"))
            Base.metadata.create_all(engine)
            return
        except Exception as exc:  # database not ready yet
            last = exc
            log.warning("Database not ready (attempt %s/%s): %s", attempt, retries, exc)
            time.sleep(delay)
    raise RuntimeError(f"Could not initialise database: {last}")
