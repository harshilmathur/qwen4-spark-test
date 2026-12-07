# Books API

A small JSON API for the reading-club app. Standard library only, data in memory.

    python3 server.py --port 8000

## Endpoints

| Method | Path          | Result                                             |
|--------|---------------|----------------------------------------------------|
| GET    | `/books`      | `200`, JSON array of all books, oldest id first    |
| GET    | `/books/<id>` | `200`, one book; `404` if there is no such book    |
| POST   | `/books`      | `201`, the new book; `400` if the body is not valid |

A book looks like this:

    {"id": 3, "title": "Kindred", "author": "Octavia E. Butler", "year": 1979}

`title` and `author` are required for POST, `year` is optional.
Errors are JSON too: `{"error": "book not found"}`.

    curl localhost:8000/books
    curl localhost:8000/books/3
    curl -X POST localhost:8000/books -d '{"title": "Exhalation", "author": "Ted Chiang", "year": 2019}'
