import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

_WRITE_PRAGMAS = (
    "PRAGMA journal_mode=WAL;"
    "PRAGMA synchronous=NORMAL;"
    "PRAGMA foreign_keys=ON;"
    "PRAGMA busy_timeout=5000;"
)

_READ_PRAGMAS = (
    "PRAGMA query_only=ON;"
    "PRAGMA foreign_keys=ON;"
    "PRAGMA mmap_size=268435456;"
    "PRAGMA busy_timeout=2000;"
)

@contextmanager
def connect_write(db_path: Path | str) -> Iterator[sqlite3.Connection]:
    """Open a read-write SQLite WAL connection and commit/rollback + close on exit."""
    path = Path(db_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path)
    try:
        conn.row_factory = sqlite3.Row
        for pragma in _WRITE_PRAGMAS:
            conn.execute(pragma)
        yield conn
        conn.commit()
    except BaseException:
        conn.rollback()
        raise
    finally:
        conn.close()


@contextmanager
def connect_read(db_path: Path | str) -> Iterator[sqlite3.Connection]:
    """Open a strictly read-only SQLite connection and close it on exit."""
    resolved = Path(db_path).resolve()
    if not resolved.exists():
        raise FileNotFoundError(f"SQLite database not found: {resolved}")
    conn = sqlite3.connect(f"{resolved.as_uri()}?mode=ro", uri=True)
    try:
        conn.row_factory = sqlite3.Row
        for pragma in _READ_PRAGMAS:
            conn.execute(pragma)
        yield conn
    finally:
        conn.close()