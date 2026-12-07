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


def _clean_tag(tag):
    tag = (tag or "").strip().lower()
    if not tag:
        raise ValueError("a tag needs a name")
    return tag


def add_tag(note_id, tag):
    """Put `tag` on a note. Adding the same tag twice is fine. Raises NoteNotFound."""
    tag = _clean_tag(tag)
    with closing(db.connect()) as conn:
        if conn.execute("SELECT 1 FROM notes WHERE id = ?", (note_id,)).fetchone() is None:
            raise NoteNotFound("no note with id %s" % note_id)
        conn.execute("INSERT OR IGNORE INTO tags (name) VALUES (?)", (tag,))
        tag_id = conn.execute("SELECT id FROM tags WHERE name = ?", (tag,)).fetchone()["id"]
        conn.execute("INSERT OR IGNORE INTO note_tags (note_id, tag_id) VALUES (?, ?)", (note_id, tag_id))
        conn.commit()


def remove_tag(note_id, tag):
    """Take `tag` off a note. Returns True if the note had the tag."""
    tag = _clean_tag(tag)
    with closing(db.connect()) as conn:
        cur = conn.execute(
            "DELETE FROM note_tags WHERE note_id = ? AND tag_id = (SELECT id FROM tags WHERE name = ?)",
            (note_id, tag),
        )
        # do not keep tags that are on no note
        conn.execute("DELETE FROM tags WHERE id NOT IN (SELECT tag_id FROM note_tags)")
        conn.commit()
        return cur.rowcount > 0


def notes_by_tag(tag):
    """Return the notes that have `tag`, as dicts, oldest first."""
    tag = _clean_tag(tag)
    with closing(db.connect()) as conn:
        rows = conn.execute(
            """
            SELECT notes.* FROM notes
            JOIN note_tags ON note_tags.note_id = notes.id
            JOIN tags ON tags.id = note_tags.tag_id
            WHERE tags.name = ?
            ORDER BY notes.id
            """,
            (tag,),
        ).fetchall()
    return [_to_dict(row) for row in rows]


def tags_for(note_id):
    """Return the tag names of a note, sorted."""
    with closing(db.connect()) as conn:
        rows = conn.execute(
            """
            SELECT tags.name FROM tags
            JOIN note_tags ON note_tags.tag_id = tags.id
            WHERE note_tags.note_id = ?
            ORDER BY tags.name
            """,
            (note_id,),
        ).fetchall()
    return [row["name"] for row in rows]
