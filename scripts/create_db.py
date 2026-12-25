"""Create the MySQL database named in DATABASE_URL (if missing) and its tables.

Run once:  python scripts/create_db.py
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))  # make `app` importable

from sqlalchemy import create_engine, text  # noqa: E402
from sqlalchemy.engine import make_url  # noqa: E402

from app.config import get_settings  # noqa: E402


def main() -> None:
    url = make_url(get_settings().database_url)
    if not url.drivername.startswith("mysql"):
        sys.exit(f"DATABASE_URL is not a MySQL URL: {url.drivername}")
    db_name = url.database

    # Connect to the MySQL server without choosing a database, to create ours.
    admin = create_engine(url.set(database=""))
    try:
        with admin.connect() as conn:
            exists = conn.scalar(
                text("SELECT 1 FROM information_schema.schemata WHERE schema_name = :n"), {"n": db_name}
            )
            if exists:
                print(f"Database '{db_name}' already exists.")
            else:
                quoted = conn.dialect.identifier_preparer.quote_identifier(db_name)
                conn.execute(
                    text(f"CREATE DATABASE {quoted} CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci")
                )
                print(f"Created database '{db_name}'.")
    except Exception as e:
        msg = str(e).splitlines()[0]
        if "Access denied" in msg:
            sys.exit("Access denied: check the user and password in DATABASE_URL (.env).")
        sys.exit(f"Could not connect to MySQL (is WAMP running?): {msg}")
    finally:
        admin.dispose()

    from app.database import init_db

    init_db()
    print("Tables are ready: conversations, messages.")


if __name__ == "__main__":
    main()
