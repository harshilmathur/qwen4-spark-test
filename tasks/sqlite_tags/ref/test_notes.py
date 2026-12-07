import os
import tempfile
import unittest

import notes


class NotesTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.old = os.environ.get("NOTES_DB")
        os.environ["NOTES_DB"] = os.path.join(self.tmp.name, "test.db")

    def tearDown(self):
        if self.old is None:
            os.environ.pop("NOTES_DB", None)
        else:
            os.environ["NOTES_DB"] = self.old
        self.tmp.cleanup()

    def test_create_and_get(self):
        note_id = notes.create_note("Shopping", "milk, eggs")
        note = notes.get_note(note_id)
        self.assertEqual(note["title"], "Shopping")
        self.assertEqual(note["body"], "milk, eggs")
        self.assertTrue(note["created_at"].endswith("Z"))

    def test_list_is_oldest_first(self):
        notes.create_note("first")
        notes.create_note("second")
        self.assertEqual([n["title"] for n in notes.list_notes()], ["first", "second"])

    def test_title_is_required(self):
        with self.assertRaises(ValueError):
            notes.create_note("   ")

    def test_missing_note(self):
        with self.assertRaises(notes.NoteNotFound):
            notes.get_note(12345)

    def test_tags_are_many_to_many(self):
        a = notes.create_note("a")
        b = notes.create_note("b")
        notes.add_tag(a, "work")
        notes.add_tag(b, "work")
        notes.add_tag(a, "home")
        self.assertEqual([n["id"] for n in notes.notes_by_tag("work")], [a, b])
        self.assertEqual([n["id"] for n in notes.notes_by_tag("home")], [a])
        self.assertEqual(notes.tags_for(a), ["home", "work"])

    def test_add_tag_twice_and_remove(self):
        a = notes.create_note("a")
        notes.add_tag(a, "work")
        notes.add_tag(a, "work")
        self.assertEqual(len(notes.notes_by_tag("work")), 1)
        self.assertTrue(notes.remove_tag(a, "work"))
        self.assertFalse(notes.remove_tag(a, "work"))
        self.assertEqual(notes.notes_by_tag("work"), [])

    def test_tag_on_missing_note(self):
        with self.assertRaises(notes.NoteNotFound):
            notes.add_tag(999, "work")

    def test_old_database_is_migrated(self):
        import sqlite3
        conn = sqlite3.connect(os.environ["NOTES_DB"])
        conn.execute("CREATE TABLE notes (id INTEGER PRIMARY KEY AUTOINCREMENT, title TEXT NOT NULL,"
                     " body TEXT NOT NULL DEFAULT '', created_at TEXT NOT NULL)")
        conn.execute("INSERT INTO notes (title, body, created_at) VALUES ('old', 'kept', '2025-01-01T00:00:00Z')")
        conn.execute("PRAGMA user_version = 1")
        conn.commit()
        conn.close()
        notes.add_tag(1, "legacy")
        self.assertEqual(notes.get_note(1)["body"], "kept")
        self.assertEqual([n["title"] for n in notes.notes_by_tag("legacy")], ["old"])


if __name__ == "__main__":
    unittest.main()
