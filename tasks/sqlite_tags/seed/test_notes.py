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


if __name__ == "__main__":
    unittest.main()
