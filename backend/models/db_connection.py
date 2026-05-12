"""
db_connection.py — Database connection abstraction layer.

Supports both SQLite (development/default) and PostgreSQL (production).
Set the DATABASE_URL environment variable to switch:

  SQLite (default):    DATABASE_URL=sqlite:///scansift_saas.db
  PostgreSQL:          DATABASE_URL=postgresql://user:pass@host:5432/scansift

The module exposes a single `get_connection()` context manager and a
`DB_BACKEND` constant ("sqlite" or "postgresql") so the rest of the
codebase can remain largely unchanged.

PostgreSQL notes:
  - Requires: pip install psycopg2-binary
  - Uses a simple thread-local connection pool (one connection per thread).
  - For high-concurrency production use, replace with psycopg2 connection
    pooling (e.g. psycopg2.pool.ThreadedConnectionPool) or SQLAlchemy.
  - Parameter placeholders differ: SQLite uses ?, PostgreSQL uses %s.
    All SQL in database.py uses ? — this module transparently rewrites
    them to %s when the PostgreSQL backend is active.
"""
import os
import sqlite3
import threading
from contextlib import contextmanager

DATABASE_URL: str = os.environ.get("DATABASE_URL", "")

# ── Detect backend ────────────────────────────────────────────────────────────
if DATABASE_URL.startswith("postgresql://") or DATABASE_URL.startswith("postgres://"):
    DB_BACKEND = "postgresql"
else:
    DB_BACKEND = "sqlite"

# ── SQLite path (used only when backend == sqlite) ────────────────────────────
_BASE_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
DB_PATH: str = os.environ.get(
    "SQLITE_PATH",
    os.path.join(_BASE_DIR, "scansift_saas.db")
)

# ── Thread-local PostgreSQL connections ───────────────────────────────────────
_pg_local = threading.local()


def _get_pg_conn():
    """Return (or create) a thread-local PostgreSQL connection."""
    import psycopg2
    import psycopg2.extras
    conn = getattr(_pg_local, "conn", None)
    if conn is None or conn.closed:
        url = DATABASE_URL.replace("postgres://", "postgresql://", 1)
        conn = psycopg2.connect(url)
        conn.autocommit = False
        _pg_local.conn = conn
    return conn


class _PgCursorWrapper:
    """
    Thin wrapper around a psycopg2 cursor that:
      1. Rewrites ? placeholders to %s.
      2. Exposes .fetchone() / .fetchall() returning sqlite3.Row-like dicts.
      3. Exposes .execute() / .executemany() / .executescript().
      4. Forwards lastrowid and rowcount.
    """
    def __init__(self, cursor):
        self._cur = cursor

    @staticmethod
    def _rewrite(sql: str) -> str:
        return sql.replace("?", "%s")

    def execute(self, sql, params=()):
        self._cur.execute(self._rewrite(sql), params)
        return self

    def executemany(self, sql, seq):
        self._cur.executemany(self._rewrite(sql), seq)
        return self

    def executescript(self, sql):
        # psycopg2 has no executescript; split on ; and run each statement
        for stmt in sql.split(";"):
            stmt = stmt.strip()
            if stmt:
                self._cur.execute(stmt)
        return self

    def fetchone(self):
        row = self._cur.fetchone()
        if row is None:
            return None
        cols = [d[0] for d in self._cur.description]
        return _DictRow(dict(zip(cols, row)))

    def fetchall(self):
        rows = self._cur.fetchall()
        if not rows:
            return []
        cols = [d[0] for d in self._cur.description]
        return [_DictRow(dict(zip(cols, r))) for r in rows]

    @property
    def lastrowid(self):
        return self._cur.lastrowid

    @property
    def rowcount(self):
        return self._cur.rowcount


class _DictRow(dict):
    """dict subclass that also supports index-based access (row[0])."""
    def __getitem__(self, key):
        if isinstance(key, int):
            return list(self.values())[key]
        return super().__getitem__(key)


class _PgConnWrapper:
    """Wraps a psycopg2 connection to look like sqlite3.Connection."""
    def __init__(self, conn):
        self._conn = conn

    def execute(self, sql, params=()):
        import psycopg2.extras
        cur = self._conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor)
        wrapper = _PgCursorWrapper(cur)
        wrapper.execute(sql, params)
        return wrapper

    def executemany(self, sql, seq):
        import psycopg2.extras
        cur = self._conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor)
        wrapper = _PgCursorWrapper(cur)
        wrapper.executemany(sql, seq)
        return wrapper

    def executescript(self, sql):
        import psycopg2.extras
        cur = self._conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor)
        wrapper = _PgCursorWrapper(cur)
        wrapper.executescript(sql)
        return wrapper

    def commit(self):
        self._conn.commit()

    def rollback(self):
        self._conn.rollback()

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        if exc_type:
            self._conn.rollback()
        else:
            self._conn.commit()
        return False


# ── Public API ────────────────────────────────────────────────────────────────

@contextmanager
def get_connection():
    """
    Context manager that yields a database connection.

    Usage (unchanged from the original SQLite-only code):
        with get_connection() as conn:
            conn.execute("SELECT ...")
    """
    if DB_BACKEND == "postgresql":
        pg_conn = _get_pg_conn()
        wrapper = _PgConnWrapper(pg_conn)
        try:
            yield wrapper
            pg_conn.commit()
        except Exception:
            pg_conn.rollback()
            raise
    else:
        # SQLite
        conn = sqlite3.connect(DB_PATH)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("PRAGMA foreign_keys=ON")
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()
