from collections.abc import Generator

from sqlalchemy import create_engine, inspect, text
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.core.config import settings

connect_args = (
    {"check_same_thread": False} if settings.DATABASE_URL.startswith("sqlite") else {}
)

engine = create_engine(
    settings.DATABASE_URL,
    connect_args=connect_args,
    echo=settings.DEBUG,
)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


class Base(DeclarativeBase):
    """Base class for all SQLAlchemy ORM models."""


def ensure_document_columns(target_engine=engine) -> None:
    """Idempotently add new OCR/error columns to existing SQLite documents tables."""
    inspector = inspect(target_engine)
    if not inspector.has_table("documents"):
        return

    existing_cols = {col["name"] for col in inspector.get_columns("documents")}
    migrations = {
        "extraction_method": "VARCHAR(30)",
        "ocr_status": "VARCHAR(50) NOT NULL DEFAULT 'not_required'",
        "ocr_duration_ms": "FLOAT",
        "ocr_confidence": "FLOAT",
        "error_message": "TEXT",
    }
    with target_engine.begin() as conn:
        for col_name, col_ddl in migrations.items():
            if col_name not in existing_cols:
                conn.execute(
                    text(f"ALTER TABLE documents ADD COLUMN {col_name} {col_ddl}")
                )


def get_db() -> Generator[Session, None, None]:
    """Yield a database session and ensure it is closed after the request."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
