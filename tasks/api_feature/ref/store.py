"""In-memory book store. Data is lost when the server stops; that is fine for now."""
import threading

SEED_BOOKS = [
    {"title": "A Wizard of Earthsea", "author": "Ursula K. Le Guin", "year": 1968},
    {"title": "Guards! Guards!", "author": "Terry Pratchett", "year": 1989},
    {"title": "Kindred", "author": "Octavia E. Butler", "year": 1979},
    {"title": "The Left Hand of Darkness", "author": "Ursula K. Le Guin", "year": 1969},
    {"title": "Solaris", "author": "Stanislaw Lem", "year": 1961},
    {"title": "The Fifth Season", "author": "N. K. Jemisin", "year": 2015},
    {"title": "Small Gods", "author": "Terry Pratchett", "year": 1992},
    {"title": "Stories of Your Life and Others", "author": "Ted Chiang", "year": 2002},
    {"title": "Parable of the Sower", "author": "Octavia E. Butler", "year": 1993},
    {"title": "The Dispossessed", "author": "Ursula K. Le Guin", "year": 1974},
    {"title": "The Obelisk Gate", "author": "N. K. Jemisin", "year": 2016},
    {"title": "Night Watch", "author": "Terry Pratchett", "year": 2002},
]


class BookStore:
    """Thread-safe store. Ids start at 1 and are never used twice."""

    def __init__(self, books=None):
        self._lock = threading.Lock()
        self._books = {}
        self._next_id = 1
        for book in SEED_BOOKS if books is None else books:
            self.add(book["title"], book["author"], book.get("year"))

    def all(self):
        """All books, oldest id first."""
        with self._lock:
            return [dict(self._books[book_id]) for book_id in sorted(self._books)]

    def get(self, book_id):
        with self._lock:
            book = self._books.get(book_id)
            return dict(book) if book else None

    def add(self, title, author, year=None):
        with self._lock:
            book = {"id": self._next_id, "title": title, "author": author, "year": year}
            self._books[book["id"]] = book
            self._next_id += 1
            return dict(book)

    def delete(self, book_id):
        """Remove a book. Returns False if there is no such book."""
        with self._lock:
            return self._books.pop(book_id, None) is not None
