"""Database connection and stored-procedure helpers.

The app only calls the procedures from the project contract.
Procedure names come from code and every parameter is a ? placeholder.
"""

import configparser
import re
from pathlib import Path

import pyodbc

# EXECUTE AS does not work correctly with pyodbc connection pooling.
pyodbc.pooling = False

CONFIG_PATH = Path(__file__).resolve().parents[2] / "config.ini"

# Fixed mapping: role name -> database user. Nothing else is accepted.
ROLE_USERS = {
    "Admin": "AdminUser",
    "Instructor": "InstructorUser",
    "TA": "TAUser",
    "Student": "StudentUser",
    "Guest": "GuestUser",
}


def config_value(key):
    """Return one value from the [database] section of config.ini."""
    if not CONFIG_PATH.is_file():
        raise RuntimeError(
            f"{CONFIG_PATH} was not found. "
            "Copy config.example.ini to config.ini and fill it in."
        )

    parser = configparser.ConfigParser()
    parser.read(CONFIG_PATH, encoding="utf-8")

    try:
        value = parser.get("database", key).strip()
    except (configparser.NoSectionError, configparser.NoOptionError):
        raise RuntimeError(f"Missing [database] {key} in {CONFIG_PATH}.") from None

    if not value:
        raise RuntimeError(f"[database] {key} in {CONFIG_PATH} is empty.")
    return value


def connect():
    """Connect as the low-privilege app account (before switching to a role)."""
    return pyodbc.connect(config_value("connection_string"), autocommit=True)


def switch_to_role(conn, role):
    """Run EXECUTE AS USER for a known role; raise ValueError for anything else."""
    db_user = ROLE_USERS.get(role)
    if db_user is None:
        raise ValueError(f"Unknown role: {role!r}")

    cursor = conn.cursor()
    try:
        # Safe to format: db_user is a value from the fixed dictionary above.
        cursor.execute(f"EXECUTE AS USER = '{db_user}'")
    finally:
        cursor.close()


def call_proc(conn, name, *params, schema="dbo"):
    """Run a stored procedure with ? placeholders and return rows, or [] if no result set."""
    if schema not in ("dbo", "sec"):
        raise ValueError(f"Unknown schema: {schema!r}")
    placeholders = ", ".join("?" for _ in params)
    sql = f"EXEC {schema}.{name}" + (f" {placeholders}" if placeholders else "")

    cursor = conn.cursor()
    try:
        cursor.execute(sql, params)
        if cursor.description is None:
            return []
        return list(cursor.fetchall())
    finally:
        cursor.close()


def friendly_error(error):
    """Pull the readable SQL Server message out of a pyodbc.Error."""
    text = str(error.args[1]) if len(error.args) > 1 else str(error)

    marker = "[SQL Server]"
    if marker in text:
        text = text.split(marker, 1)[1]

    # Drop the trailing ODBC call name, for example " (SQLExecDirectW)".
    text = re.sub(r"\s*\(SQL[A-Za-z]*\)\s*$", "", text)
    return text.strip() or "Database error."
