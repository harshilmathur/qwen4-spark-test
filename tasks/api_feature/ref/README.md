# Books API

A small JSON API for the reading-club app. Standard library only, data in memory.

    python3 server.py --port 8000

## Endpoints

| Method | Path          | Result                                             |
|--------|---------------|----------------------------------------------------|
| GET    | `/books`      | `200`, JSON array of all books, oldest id first    |
| GET    | `/books/<id>` | `200`, one book; `404` if there is no such book    |
| POST   | `/books`      | `201`, the new book; `400` if the body is not valid |
| DELETE | `/books/<id>` | `204`, no body; `404` if there is no such book      |

### List options

`GET /books` takes these optional query parameters. Without them the answer is the full array, as before.

- `author`: only books by this author (full name, case does not matter).
- `page`, `per_page`: one page of the result. `page` starts at 1. If only one of the two is given,
  the other defaults to `page=1` / `per_page=20`. `per_page` is capped at 100. Bad values give `400`.

The filter is applied first, then paging. The header `X-Total-Count` has the number of matches before paging.

    curl 'localhost:8000/books?author=terry%20pratchett&page=1&per_page=2'
    curl -X DELETE localhost:8000/books/3

A book looks like this:

    {"id": 3, "title": "Kindred", "author": "Octavia E. Butler", "year": 1979}

`title` and `author` are required for POST, `year` is optional.
Errors are JSON too: `{"error": "book not found"}`.

    curl localhost:8000/books
    curl localhost:8000/books/3
    curl -X POST localhost:8000/books -d '{"title": "Exhalation", "author": "Ted Chiang", "year": 2019}'
