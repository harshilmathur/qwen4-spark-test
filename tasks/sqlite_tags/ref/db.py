"""SQLite connection and schema for the notes service.

The database file is taken from the environment variable NOTES_DB (default: notes.db in the
current directory). The schema version is kept in PRAGMA user_version; migrate() brings any
older database up to SCHEMA_VERSION when a connection is opened.
"""

import os
import sqlite3

SCHEMA_VERSION = 2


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
    if version < 2:
        # tags, many-to-many. Existing notes are not touched.
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS tags (
                id   INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL UNIQUE
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS note_tags (
                note_id INTEGER NOT NULL REFERENCES notes(id) ON DELETE CASCADE,
                tag_id  INTEGER NOT NULL REFERENCES tags(id) ON DELETE CASCADE,
                PRIMARY KEY (note_id, tag_id)
            )
            """
        )
        conn.execute("CREATE INDEX IF NOT EXISTS idx_note_tags_tag ON note_tags(tag_id)")
        conn.execute("PRAGMA user_version = 2")
        conn.commit()
