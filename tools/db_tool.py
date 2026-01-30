"""
DB Tool - Simple SQLite-backed conversation memory
Stores all user and assistant messages persistently in memory.db
"""
import sqlite3
from datetime import datetime
from pathlib import Path
from typing import List, Dict, Any

DB_PATH = Path("memory.db")

class DBTool:
    def __init__(self, db_path: str = None):
        self.db_path = DB_PATH if db_path is None else Path(db_path)
        self._init_db()

    def _init_db(self):
        conn = sqlite3.connect(self.db_path)
        cur = conn.cursor()
        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS messages (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                timestamp TEXT NOT NULL,
                role TEXT NOT NULL,
                content TEXT NOT NULL
            )
            """
        )
        conn.commit()
        conn.close()

    def save_message(self, role: str, content: str) -> Dict[str, Any]:
        try:
            conn = sqlite3.connect(self.db_path)
            cur = conn.cursor()
            cur.execute(
                "INSERT INTO messages (timestamp, role, content) VALUES (?, ?, ?)",
                (datetime.utcnow().isoformat(), role, content)
            )
            conn.commit()
            rowid = cur.lastrowid
            conn.close()
            return {"success": True, "id": rowid}
        except Exception as e:
            return {"success": False, "error": str(e)}

    def load_messages(self, limit: int = None) -> List[Dict[str, Any]]:
        conn = sqlite3.connect(self.db_path)
        cur = conn.cursor()
        q = "SELECT id, timestamp, role, content FROM messages ORDER BY id ASC"
        if limit:
            q += f" LIMIT {int(limit)}"
        cur.execute(q)
        rows = cur.fetchall()
        conn.close()
        return [{"id": r[0], "timestamp": r[1], "role": r[2], "content": r[3]} for r in rows]

    def clear_messages(self) -> Dict[str, Any]:
        try:
            conn = sqlite3.connect(self.db_path)
            cur = conn.cursor()
            cur.execute("DELETE FROM messages")
            conn.commit()
            conn.close()
            return {"success": True}
        except Exception as e:
            return {"success": False, "error": str(e)}
