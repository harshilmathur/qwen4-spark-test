"""Data access for notes. Every function opens its own short-lived connection."""

from contextlib import closing
from datetime import datetime, timezone

import db


class NoteNotFound(LookupError):
    pass


def _now():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _to_dict(row):
    return {"id": row["id"], "title": row["title"], "body": row["body"], "created_at": row["created_at"]}


def create_note(title, body=""):
    """Store a note and return its id."""
    title = (title or "").strip()
    if not title:
        raise ValueError("a note needs a title")
    with closing(db.connect()) as conn:
        cur = conn.execute(
            "INSERT INTO notes (title, body, created_at) VALUES (?, ?, ?)",
            (title, body or "", _now()),
        )
        conn.commit()
        return cur.lastrowid


def get_note(note_id):
    """Return one note as a dict. Raises NoteNotFound."""
    with closing(db.connect()) as conn:
        row = conn.execute("SELECT * FROM notes WHERE id = ?", (note_id,)).fetchone()
    if row is None:
        raise NoteNotFound("no note with id %s" % note_id)
    return _to_dict(row)


def list_notes():
    """Return all notes as dicts, oldest first."""
    with closing(db.connect()) as conn:
        rows = conn.execute("SELECT * FROM notes ORDER BY id").fetchall()
    return [_to_dict(row) for row in rows]
