#!/usr/bin/env python3
"""Books API. Run: python3 server.py [--host 127.0.0.1] [--port 8000]"""
import argparse
import json
import re
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit

from store import BookStore

STORE = BookStore()
BOOK_PATH = re.compile(r"/books/(\d+)")
MAX_BODY = 64 * 1024
DEFAULT_PER_PAGE = 20
MAX_PER_PAGE = 100


class ApiError(Exception):
    def __init__(self, status, message):
        super().__init__(message)
        self.status = status
        self.message = message


def validate_book(payload):
    """Check a create payload. Returns (title, author, year)."""
    if not isinstance(payload, dict):
        raise ApiError(400, "body must be a JSON object")
    title = payload.get("title")
    author = payload.get("author")
    year = payload.get("year")
    if not isinstance(title, str) or not title.strip():
        raise ApiError(400, "title is required")
    if not isinstance(author, str) or not author.strip():
        raise ApiError(400, "author is required")
    if year is not None and (not isinstance(year, int) or isinstance(year, bool)):
        raise ApiError(400, "year must be a whole number")
    return title.strip(), author.strip(), year


def positive_int(query, name):
    """Read a whole number >= 1 from the query string; None if it is absent."""
    if name not in query:
        return None
    try:
        value = int(query[name][-1])
    except ValueError:
        raise ApiError(400, f"{name} must be a whole number") from None
    if value < 1:
        raise ApiError(400, f"{name} must be 1 or more")
    return value


def select_books(books, query):
    """Apply the author filter, then paging. Returns (page of books, total matches)."""
    if "author" in query:
        wanted = query["author"][-1].strip().casefold()
        books = [book for book in books if book["author"].casefold() == wanted]
    total = len(books)
    page = positive_int(query, "page")
    per_page = positive_int(query, "per_page")
    if page is None and per_page is None:
        return books, total
    page = page or 1
    per_page = min(per_page or DEFAULT_PER_PAGE, MAX_PER_PAGE)
    start = (page - 1) * per_page
    return books[start:start + per_page], total


class Handler(BaseHTTPRequestHandler):
    server_version = "BooksAPI/0.3"

    # --- helpers -------------------------------------------------------
    def send_json(self, status, payload, headers=None):
        body = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        for name, value in (headers or {}).items():
            self.send_header(name, value)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def read_json(self):
        length = int(self.headers.get("Content-Length") or 0)
        if length <= 0:
            raise ApiError(400, "empty body")
        if length > MAX_BODY:
            raise ApiError(413, "body too large")
        try:
            return json.loads(self.rfile.read(length))
        except ValueError:
            raise ApiError(400, "body is not valid JSON") from None

    def dispatch(self, routes):
        try:
            routes()
        except ApiError as error:
            self.send_json(error.status, {"error": error.message})

    # --- routes --------------------------------------------------------
    def do_GET(self):
        self.dispatch(self.get_routes)

    def do_POST(self):
        self.dispatch(self.post_routes)

    def do_DELETE(self):
        self.dispatch(self.delete_routes)

    def route_path(self):
        return urlsplit(self.path).path.rstrip("/")

    def get_routes(self):
        path = self.route_path()
        if path == "/books":
            query = parse_qs(urlsplit(self.path).query)
            books, total = select_books(STORE.all(), query)
            self.send_json(200, books, {"X-Total-Count": str(total)})
            return
        match = BOOK_PATH.fullmatch(path)
        if match:
            book = STORE.get(int(match.group(1)))
            if book is None:
                raise ApiError(404, "book not found")
            self.send_json(200, book)
            return
        raise ApiError(404, "not found")

    def post_routes(self):
        if self.route_path() != "/books":
            raise ApiError(404, "not found")
        title, author, year = validate_book(self.read_json())
        self.send_json(201, STORE.add(title, author, year))

    def delete_routes(self):
        match = BOOK_PATH.fullmatch(self.route_path())
        if not match:
            raise ApiError(404, "not found")
        if not STORE.delete(int(match.group(1))):
            raise ApiError(404, "book not found")
        self.send_response(204)
        self.send_header("Content-Length", "0")
        self.end_headers()


def main():
    parser = argparse.ArgumentParser(description="Books API")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8000)
    args = parser.parse_args()
    server = ThreadingHTTPServer((args.host, args.port), Handler)
    print(f"listening on http://{args.host}:{args.port}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
