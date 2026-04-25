import os
import sqlite3
import json
from datetime import datetime, timezone


class PatternStore:
    def __init__(self, db_path: str):
        self.db_path = db_path

    def init_db(self) -> None:
        parent = os.path.dirname(self.db_path)
        if parent:
            os.makedirs(parent, exist_ok=True)
        with sqlite3.connect(self.db_path, check_same_thread=False) as conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS patterns (
                    id          INTEGER PRIMARY KEY AUTOINCREMENT,
                    setup_json  TEXT NOT NULL,
                    action      TEXT NOT NULL,
                    entry_price REAL NOT NULL,
                    exit_price  REAL,
                    outcome     TEXT,
                    pnl_pct     REAL,
                    created_at  TEXT NOT NULL,
                    closed_at   TEXT
                )
            """)
            conn.execute("PRAGMA journal_mode=WAL")
            conn.commit()

    def save_snapshot(self, setup: dict, action: str, entry_price: float) -> int:
        with sqlite3.connect(self.db_path, check_same_thread=False) as conn:
            cur = conn.execute(
                """INSERT INTO patterns (setup_json, action, entry_price, created_at)
                   VALUES (?, ?, ?, ?)""",
                (json.dumps(setup), action, entry_price,
                 datetime.now(tz=timezone.utc).isoformat()),
            )
            conn.commit()
            return cur.lastrowid

    def close_pattern(self, pattern_id: int, exit_price: float) -> None:
        with sqlite3.connect(self.db_path, check_same_thread=False) as conn:
            row = conn.execute(
                "SELECT action, entry_price FROM patterns WHERE id = ?",
                (pattern_id,)
            ).fetchone()
            if not row:
                return
            action, entry_price = row
            pnl_pct = ((exit_price - entry_price) / entry_price) * 100
            if action == "SELL":
                pnl_pct = -pnl_pct
            outcome = "win" if pnl_pct > 0 else "loss"
            conn.execute(
                """UPDATE patterns SET exit_price=?, outcome=?, pnl_pct=?, closed_at=?
                   WHERE id=?""",
                (exit_price, outcome, pnl_pct,
                 datetime.now(tz=timezone.utc).isoformat(), pattern_id),
            )
            conn.commit()

    def get_similar(self, setup: dict, limit: int = 5) -> list[dict]:
        with sqlite3.connect(self.db_path, check_same_thread=False) as conn:
            conn.row_factory = sqlite3.Row
            rows = conn.execute(
                """SELECT * FROM patterns WHERE outcome IS NOT NULL
                   ORDER BY created_at DESC LIMIT ?""",
                (limit * 4,),
            ).fetchall()

        results = []
        for row in rows:
            stored = json.loads(row["setup_json"])
            score = sum(
                1 for k, v in setup.items()
                if k in stored
                and isinstance(stored[k], (int, float))
                and isinstance(v, (int, float))
                and (abs(float(stored[k]) - float(v)) / ((abs(float(v)) + abs(float(stored[k]))) / 2 + 1e-9)) < 0.1
            )
            results.append((score, dict(row)))

        results.sort(key=lambda x: x[0], reverse=True)
        return [r for _, r in results[:limit]]
