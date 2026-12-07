"""Database engine, tuned connection pooling, SQLite WAL pragmas, session factory & SQL query profiler."""

from __future__ import annotations

import time
from contextlib import contextmanager
from typing import Dict, Generator

from sqlalchemy import create_engine, event
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from backend.app.core.config import get_settings


def build_engine(database_url: str | None = None) -> Engine:
    """Create SQLAlchemy engine with tuned pooling for PostgreSQL or concurrency pragmas for SQLite."""
    settings = get_settings()
    url = database_url or settings.database_url
    is_sqlite = url.startswith("sqlite")
    kwargs: Dict[str, object] = {
        "echo": settings.sql_echo,
        "pool_pre_ping": True,
    }
    if is_sqlite:
        kwargs["connect_args"] = {"check_same_thread": False, "timeout": 15}
    else:
        kwargs["pool_size"] = settings.db_pool_size
        kwargs["max_overflow"] = settings.db_max_overflow
        kwargs["pool_timeout"] = settings.db_pool_timeout
        kwargs["pool_recycle"] = settings.db_pool_recycle

    eng = create_engine(url, **kwargs)
    if is_sqlite:

        @event.listens_for(eng, "connect")
        def _enable_sqlite_pragmas(dbapi_conn, _conn_record):
            cursor = dbapi_conn.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.execute("PRAGMA journal_mode=WAL")
            cursor.execute("PRAGMA synchronous=NORMAL")
            cursor.close()

    return eng


engine = build_engine()
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine, class_=Session)


def get_db() -> Generator[Session, None, None]:
    """Yield a database session per request and ensure cleanup."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


@contextmanager
def track_sql_queries(target_engine: Engine) -> Generator[Dict[str, float | int], None, None]:
    """Measure executed SQL query count and wall-clock latency within a code block."""
    stats: Dict[str, float | int] = {"query_count": 0, "elapsed_ms": 0.0}

    def _before_exec(_conn, _cursor, _stmt, _params, _ctx, _many):
        stats["query_count"] = int(stats["query_count"]) + 1

    event.listen(target_engine, "before_cursor_execute", _before_exec)
    t0 = time.perf_counter()
    try:
        yield stats
    finally:
        stats["elapsed_ms"] = round((time.perf_counter() - t0) * 1000.0, 2)
        event.remove(target_engine, "before_cursor_execute", _before_exec)
