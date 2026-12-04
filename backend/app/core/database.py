from collections.abc import Generator

from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import Settings


class DatabaseManager:
    """Manages SQLAlchemy engine, session lifecycle, and safe connectivity probes."""

    def __init__(self, database_url: str) -> None:
        self.engine: Engine = create_engine(
            database_url,
            pool_pre_ping=True,
            future=True,
        )
        self.session_factory = sessionmaker(
            bind=self.engine,
            autoflush=False,
            autocommit=False,
            expire_on_commit=False,
            class_=Session,
        )

    def get_session(self) -> Generator[Session, None, None]:
        session = self.session_factory()
        try:
            yield session
            session.commit()
        except Exception:
            session.rollback()
            raise
        finally:
            session.close()

    def check_connectivity(self) -> tuple[bool, str]:
        """Run a lightweight PostgreSQL check without exposing connection strings."""
        try:
            with self.engine.connect() as conn:
                conn.execute(text("SELECT 1"))
            return True, "PostgreSQL connection verified."
        except SQLAlchemyError:
            return False, "PostgreSQL dependency unreachable."

    def dispose(self) -> None:
        self.engine.dispose()


def create_database_manager(settings: Settings) -> DatabaseManager:
    return DatabaseManager(settings.database_url)
