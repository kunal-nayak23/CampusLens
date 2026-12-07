from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    """Shared declarative base. Avoid SQLite-only column types so a later
    PostgreSQL migration is mostly a connection-string change (+ Alembic)."""
