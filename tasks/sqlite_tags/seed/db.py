"""SQLite connection and schema for the notes service.

The database file is taken from the environment variable NOTES_DB (default: notes.db in the
current directory). The schema version is kept in PRAGMA user_version; migrate() brings any
older database up to SCHEMA_VERSION when a connection is opened.
"""

import os
import sqlite3

SCHEMA_VERSION = 1


def db_path():
    return os.environ.get("NOTES_DB", "notes.db")


def connect(path=None):
    """Open the database (creating the file and schema if needed) and return a connection."""
    conn = sqlite3.connect(path or db_path())
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    migrate(conn)
    return conn


def schema_version(conn):
    return conn.execute("PRAGMA user_version").fetchone()[0]


def migrate(conn):
    """Apply the schema steps this database has not seen yet."""
    version = schema_version(conn)
    if version < 1:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS notes (
                id         INTEGER PRIMARY KEY AUTOINCREMENT,
                title      TEXT NOT NULL,
                body       TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL
            )
            """
        )
        conn.execute("PRAGMA user_version = 1")
        conn.commit()
