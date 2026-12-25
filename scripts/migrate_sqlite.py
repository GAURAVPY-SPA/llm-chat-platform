"""Copy chat history from the old Flask/SQLite version (instance/history.db) into MySQL.

Run once after create_db.py:  python scripts/migrate_sqlite.py
Use --force to import even if MySQL already has chats.
"""
import json
import sqlite3
import sys
from datetime import datetime
from itertools import groupby
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))  # make `app` importable

from sqlalchemy import func, select  # noqa: E402

from app.database import SessionLocal, init_db  # noqa: E402
from app.models import Conversation, Message  # noqa: E402

SQLITE_FILE = ROOT / "instance" / "history.db"


def parse_time(value: str) -> datetime:
    # Old rows were saved as local time text: "2026-11-27 12:10:40"
    return datetime.strptime(value, "%Y-%m-%d %H:%M:%S").astimezone()


def main() -> None:
    if not SQLITE_FILE.exists():
        sys.exit(f"No old database found at {SQLITE_FILE}, nothing to migrate.")

    src = sqlite3.connect(SQLITE_FILE)
    src.row_factory = sqlite3.Row
    columns = {r["name"] for r in src.execute("PRAGMA table_info(history)")}
    rows = [dict(r) for r in src.execute("SELECT * FROM history ORDER BY id")]
    src.close()

    for row in rows:  # handle databases from older versions of the app
        row.setdefault("attachments", "[]")
        row["conversation_id"] = row.get("conversation_id") or row["id"]
        row.setdefault("interaction_id", None)
    rows.sort(key=lambda r: (r["conversation_id"], r["id"]))

    init_db()
    with SessionLocal() as db:
        existing = db.scalar(select(func.count(Conversation.id)))
        if existing and "--force" not in sys.argv:
            sys.exit(f"MySQL already has {existing} chat(s). Run with --force to import anyway.")

        chats = messages = 0
        for _, turns in groupby(rows, key=lambda r: r["conversation_id"]):
            turns = list(turns)
            conv = Conversation(
                title=turns[0]["prompt"][:200],
                created_at=parse_time(turns[0]["created_at"]),
                updated_at=parse_time(turns[-1]["created_at"]),
            )
            for t in turns:
                conv.messages.append(
                    Message(
                        prompt=t["prompt"],
                        answer=t["answer"],
                        model=t["model"],
                        attachments=json.loads(t["attachments"] or "[]"),
                        interaction_id=t["interaction_id"],
                        created_at=parse_time(t["created_at"]),
                    )
                )
                messages += 1
            db.add(conv)
            chats += 1
        db.commit()

    print(f"Imported {chats} chat(s) with {messages} message(s) from {SQLITE_FILE.name}"
          f" (old columns: {', '.join(sorted(columns))}).")


if __name__ == "__main__":
    main()
