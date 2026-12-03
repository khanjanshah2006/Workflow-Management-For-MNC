"""Change the shared password of the demo accounts only.

Touches exactly the accounts marked "live" in docs/testing/black-box/test-data/demo-accounts.json; every
other account (the team's own) is left alone. Nothing else in the database changes, so
test progress is kept (re-running the seed would reset the demo data instead).

Run from the repository root, with the backend's virtual environment:

    read -rs 'NEW_DEMO_PASSWORD?New demo password: ' && export NEW_DEMO_PASSWORD && echo
    DATABASE_URL=... backend/.venv/bin/python docs/testing/black-box/tools/set_demo_password.py

DATABASE_URL is the production session-pooler URL. Add --dry-run to only count the accounts.
"""
import json
import os
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "backend"))

from sqlalchemy import create_engine, text  # noqa: E402

from app.core.security import hash_password  # noqa: E402

PUBLIC = {"Password@123", "Admin@123"}


def main():
    dry = "--dry-run" in sys.argv
    url = os.environ.get("DATABASE_URL", "")
    new = os.environ.get("NEW_DEMO_PASSWORD", "")
    if not url:
        sys.exit("Set DATABASE_URL.")
    if not dry:
        if len(new) < 10:
            sys.exit("NEW_DEMO_PASSWORD must be at least 10 characters.")
        if new in PUBLIC:
            sys.exit("NEW_DEMO_PASSWORD must not be a public demo password.")
        rest = url.split("://", 1)[-1]
        db_password = rest.rsplit("@", 1)[0].split(":", 1)[-1] if "@" in rest else ""
        if db_password and new == db_password:
            sys.exit("NEW_DEMO_PASSWORD must not be the database password.")

    accounts = json.load(open(os.path.join(ROOT, "docs/testing/black-box/test-data/demo-accounts.json")))["accounts"]
    emails = [a["email"] for a in accounts if a.get("live", True)]
    engine_url = url.replace("postgresql://", "postgresql+psycopg2://", 1).replace("postgres://", "postgresql+psycopg2://", 1)
    engine = create_engine(engine_url)
    with engine.begin() as conn:
        found = [r[0] for r in conn.execute(
            text("select email from user_account where email in :emails").bindparams(
                __import__("sqlalchemy").bindparam("emails", expanding=True)), {"emails": emails})]
        missing = sorted(set(emails) - set(found))
        print(f"Demo accounts found: {len(found)} of {len(emails)}")
        if missing:
            print("Not in this database (skipped):", ", ".join(missing))
        if dry:
            return
        pw_hash = hash_password(new)
        stmt = text("update user_account set password_hash = :h, failed_login_count = 0, locked_until = null "
                    "where email in :emails").bindparams(__import__("sqlalchemy").bindparam("emails", expanding=True))
        n = conn.execute(stmt, {"h": pw_hash, "emails": found}).rowcount
    print(f"Password changed for {n} demo accounts. Team accounts were not touched.")


if __name__ == "__main__":
    main()
