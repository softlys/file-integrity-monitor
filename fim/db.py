import sqlite3
from datetime import datetime, timezone
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS baseline (
    path TEXT PRIMARY KEY,
    hash TEXT NOT NULL,
    size INTEGER NOT NULL,
    mtime REAL NOT NULL,
    first_seen TEXT NOT NULL,
    last_verified TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    timestamp TEXT NOT NULL,
    path TEXT NOT NULL,
    event_type TEXT NOT NULL,
    old_hash TEXT,
    new_hash TEXT,
    severity TEXT NOT NULL
);
"""


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


class FIMDatabase:
    def __init__(self, db_path: str | Path):
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._conn = sqlite3.connect(self.db_path)
        self._conn.row_factory = sqlite3.Row
        self._conn.executescript(SCHEMA)
        self._conn.commit()

    def upsert_baseline(self, path: str, hash_: str, size: int, mtime: float) -> None:
        existing = self.get_baseline(path)
        first_seen = existing["first_seen"] if existing else now_iso()
        self._conn.execute(
            """
            INSERT INTO baseline (path, hash, size, mtime, first_seen, last_verified)
            VALUES (?, ?, ?, ?, ?, ?)
            ON CONFLICT(path) DO UPDATE SET
                hash=excluded.hash, size=excluded.size, mtime=excluded.mtime,
                last_verified=excluded.last_verified
            """,
            (path, hash_, size, mtime, first_seen, now_iso()),
        )
        self._conn.commit()

    def get_baseline(self, path: str) -> sqlite3.Row | None:
        cur = self._conn.execute("SELECT * FROM baseline WHERE path = ?", (path,))
        return cur.fetchone()

    def get_all_baseline_paths(self) -> set[str]:
        cur = self._conn.execute("SELECT path FROM baseline")
        return {row["path"] for row in cur.fetchall()}

    def delete_baseline(self, path: str) -> None:
        self._conn.execute("DELETE FROM baseline WHERE path = ?", (path,))
        self._conn.commit()

    def add_event(
        self, path: str, event_type: str, severity: str, old_hash: str | None = None, new_hash: str | None = None
    ) -> None:
        self._conn.execute(
            "INSERT INTO events (timestamp, path, event_type, old_hash, new_hash, severity) VALUES (?, ?, ?, ?, ?, ?)",
            (now_iso(), path, event_type, old_hash, new_hash, severity),
        )
        self._conn.commit()

    def get_recent_events(self, limit: int = 100) -> list[sqlite3.Row]:
        cur = self._conn.execute("SELECT * FROM events ORDER BY id DESC LIMIT ?", (limit,))
        return cur.fetchall()

    def close(self) -> None:
        self._conn.close()
