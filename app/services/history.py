"""Chat history, stored in a local SQLite database file.

Each row is one turn (question + answer). Turns are grouped into conversations by
`conversation_id`, which is the id of the conversation's first turn.
"""
import json
import sqlite3
from contextlib import closing
from datetime import datetime


class HistoryService:
    def __init__(self, db_path: str):
        self.db_path = db_path
        with closing(self._connect()) as conn, conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS history (
                    id              INTEGER PRIMARY KEY AUTOINCREMENT,
                    prompt          TEXT NOT NULL,
                    answer          TEXT NOT NULL,
                    model           TEXT NOT NULL,
                    created_at      TEXT NOT NULL,
                    attachments     TEXT NOT NULL DEFAULT '[]',
                    conversation_id INTEGER,
                    interaction_id  TEXT
                )
                """
            )
            # Upgrade databases created by earlier versions of the app.
            columns = {row["name"] for row in conn.execute("PRAGMA table_info(history)")}
            if "attachments" not in columns:
                conn.execute("ALTER TABLE history ADD COLUMN attachments TEXT NOT NULL DEFAULT '[]'")
            if "conversation_id" not in columns:
                conn.execute("ALTER TABLE history ADD COLUMN conversation_id INTEGER")
            if "interaction_id" not in columns:
                conn.execute("ALTER TABLE history ADD COLUMN interaction_id TEXT")
            # Older single questions become one-turn conversations.
            conn.execute("UPDATE history SET conversation_id = id WHERE conversation_id IS NULL")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_history_conv ON history (conversation_id)")

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    # ---------- write ----------

    def add(
        self,
        prompt: str,
        answer: str,
        model: str,
        attachments: list[str] | None = None,
        conversation_id: int | None = None,
        interaction_id: str | None = None,
    ) -> tuple[int, int]:
        """Save one turn. Starts a new conversation when `conversation_id` is None.

        Returns (turn_id, conversation_id).
        """
        with closing(self._connect()) as conn, conn:
            cur = conn.execute(
                """INSERT INTO history
                   (prompt, answer, model, created_at, attachments, conversation_id, interaction_id)
                   VALUES (?, ?, ?, ?, ?, ?, ?)""",
                (
                    prompt,
                    answer,
                    model,
                    datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                    json.dumps(attachments or []),
                    conversation_id,
                    interaction_id,
                ),
            )
            turn_id = cur.lastrowid
            if conversation_id is None:
                conversation_id = turn_id
                conn.execute("UPDATE history SET conversation_id = ? WHERE id = ?", (turn_id, turn_id))
        return turn_id, conversation_id

    def delete_conversation(self, conversation_id: int) -> None:
        with closing(self._connect()) as conn, conn:
            conn.execute("DELETE FROM history WHERE conversation_id = ?", (conversation_id,))

    def clear(self) -> None:
        with closing(self._connect()) as conn, conn:
            conn.execute("DELETE FROM history")

    # ---------- read ----------

    def conversation(self, conversation_id: int) -> list[dict]:
        """All turns of one conversation, oldest first."""
        with closing(self._connect()) as conn:
            rows = conn.execute(
                "SELECT * FROM history WHERE conversation_id = ? ORDER BY id", (conversation_id,)
            ).fetchall()
        return [self._to_dict(r) for r in rows]

    def conversations(self, limit: int = 50) -> list[dict]:
        """Conversation list for the sidebar, most recently active first."""
        with closing(self._connect()) as conn:
            rows = conn.execute(
                """
                SELECT h.conversation_id                AS id,
                       first.prompt                     AS title,
                       MAX(h.created_at)                AS updated_at,
                       COUNT(*)                         AS turns,
                       GROUP_CONCAT(h.prompt, ' ')      AS search_text
                FROM history h
                JOIN history first ON first.id = h.conversation_id
                GROUP BY h.conversation_id
                ORDER BY MAX(h.id) DESC
                LIMIT ?
                """,
                (limit,),
            ).fetchall()
        return [dict(r) for r in rows]

    def last_turn(self, conversation_id: int) -> dict | None:
        with closing(self._connect()) as conn:
            row = conn.execute(
                "SELECT * FROM history WHERE conversation_id = ? ORDER BY id DESC LIMIT 1",
                (conversation_id,),
            ).fetchone()
        return self._to_dict(row) if row else None

    @staticmethod
    def _to_dict(row: sqlite3.Row) -> dict:
        item = dict(row)
        item["attachments"] = json.loads(item.get("attachments") or "[]")
        return item
