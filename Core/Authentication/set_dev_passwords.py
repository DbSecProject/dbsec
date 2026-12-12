"""One-off dev script: give the five seed users a known password.

The schema seeds placeholder bytes, so nobody can log in until this runs.
Run from the repository root:

    python -m Core.Authentication.set_dev_passwords
"""

import pyodbc

from Core.Authentication import db
from Core.Authentication.password_hasher import hash_password

SEED_USERS = ("admin01", "instructor01", "ta01", "student01", "guest01")
DEMO_PASSWORD = "devpass123"  # dev-only value, not a real credential


def main():
    try:
        conn = pyodbc.connect(
            db.config_value("dev_connection_string"), autocommit=True
        )
    except pyodbc.Error as error:
        print("Could not connect:", db.friendly_error(error))
        raise SystemExit(1)

    try:
        cursor = conn.cursor()
        try:
            for username in SEED_USERS:
                password_hash = hash_password(DEMO_PASSWORD)
                cursor.execute(
                    "UPDATE dbo.USERS SET [Password] = ? WHERE Username = ?",
                    password_hash,
                    username,
                )
                if cursor.rowcount == 0:
                    print(f"Warning: user {username!r} was not found.")
        finally:
            cursor.close()
    except pyodbc.Error as error:
        print("Update failed:", db.friendly_error(error))
        raise SystemExit(1)
    finally:
        conn.close()

    print("Seed users updated.")
    print("Demo password:", DEMO_PASSWORD)


if __name__ == "__main__":
    main()
