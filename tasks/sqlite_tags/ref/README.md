# notes

A tiny notes service on SQLite. No dependencies outside the standard library.

- `db.py` opens the database and keeps the schema up to date (`PRAGMA user_version`).
- `notes.py` is the data-access module (`create_note`, `get_note`, `list_notes`,
  `add_tag`, `remove_tag`, `notes_by_tag`, `tags_for`).
- `cli.py` is the command line: `python3 cli.py add "Title" "Body"`, `show ID`, `list [--tag TAG]`,
  `tag ID TAG [--remove]`.

The database file is `notes.db`, or whatever `NOTES_DB` points to. People already have
database files with real notes in them, so schema changes must go through `db.migrate()`.

Tests: `python3 -m unittest`
