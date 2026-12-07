#!/usr/bin/env python3
"""Check for the api_feature task: python3 check.py <workspace_dir>

Starts `python3 server.py --port <free port>` in a temp copy of the workspace
and calls the API. The paged/filtered list may be a plain JSON array or an
object that wraps one array (for example {"items": [...], "total": 13}).
"""
import http.client
import json
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from urllib.parse import quote

START_TIMEOUT = 15
CALL_TIMEOUT = 5


def free_port():
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


class Api:
    def __init__(self, port):
        self.port = port

    def call(self, method, path, body=None):
        """Returns (status, parsed JSON or None). Status 0 = no HTTP answer."""
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=CALL_TIMEOUT)
        try:
            headers = {}
            data = None
            if body is not None:
                data = json.dumps(body).encode("utf-8")
                headers = {"Content-Type": "application/json", "Content-Length": str(len(data))}
            conn.request(method, path, body=data, headers=headers)
            resp = conn.getresponse()
            raw = resp.read()
            try:
                parsed = json.loads(raw) if raw else None
            except ValueError:
                parsed = None
            return resp.status, parsed
        except (OSError, http.client.HTTPException):
            return 0, None
        finally:
            conn.close()

    def items(self, path):
        """GET a list endpoint. Returns the list of books, or None."""
        status, body = self.call("GET", path)
        if status != 200:
            return None
        if isinstance(body, list):
            return body
        if isinstance(body, dict):
            lists = {k: v for k, v in body.items() if isinstance(v, list)}
            for key in ("items", "books", "data", "results"):
                if key in lists:
                    return lists[key]
            if len(lists) == 1:
                return next(iter(lists.values()))
        return None


def ids(books):
    try:
        return [b["id"] for b in books]
    except (TypeError, KeyError):
        return None


def guarded(checks, name, func, notes):
    try:
        checks[name] = bool(func())
    except Exception as exc:  # wrong shapes count as a failed check
        checks[name] = False
        notes.append(f"{name}: {type(exc).__name__}: {exc}")


def run_checks(api, checks, notes):
    state = {}

    def old_behaviour():
        status, books = api.call("GET", "/books")
        if status != 200 or not isinstance(books, list) or len(books) != 12:
            return False
        fields_ok = all(set(b) >= {"id", "title", "author", "year"} for b in books)
        first_ok = books[0]["id"] == 1 and books[0]["title"] == "A Wizard of Earthsea"
        s3, b3 = api.call("GET", "/books/3")
        s404, _ = api.call("GET", "/books/999")
        sbad, _ = api.call("POST", "/books", {"title": "No author"})
        snew, new = api.call("POST", "/books", {"title": "Exhalation", "author": "Ted Chiang", "year": 2019})
        status, after = api.call("GET", "/books")
        state["all_ids"] = ids(after) if isinstance(after, list) else None
        state["new_id"] = new.get("id") if isinstance(new, dict) else None
        return (fields_ok and first_ok and ids(books) == sorted(ids(books))
                and s3 == 200 and b3["id"] == 3 and b3["title"] == "Kindred"
                and s404 == 404 and sbad == 400
                and snew == 201 and new["title"] == "Exhalation" and isinstance(new["id"], int)
                and status == 200 and isinstance(after, list) and len(after) == 13
                and after[-1]["title"] == "Exhalation")

    def pagination():
        all_ids = state["all_ids"]
        pages = [api.items(f"/books?page={n}&per_page=5") for n in (1, 2, 3)]
        if any(p is None for p in pages):
            return False
        big = api.items("/books?page=1&per_page=50")
        return ([len(p) for p in pages] == [5, 5, 3]
                and ids(pages[0]) + ids(pages[1]) + ids(pages[2]) == all_ids
                and ids(big) == all_ids
                and ids(api.items("/books?per_page=4&page=2")) == all_ids[4:8])

    def author_filter():
        pratchett = api.items("/books?author=" + quote("Terry Pratchett"))
        lower = api.items("/books?author=" + quote("terry pratchett"))
        chiang = api.items("/books?author=" + quote("Ted Chiang"))
        nobody = api.items("/books?author=" + quote("Nobody Atall"))
        return (len(pratchett) == 3 and all(b["author"] == "Terry Pratchett" for b in pratchett)
                and ids(pratchett) == [2, 7, 12] and ids(lower) == [2, 7, 12]
                and len(chiang) == 2 and state["new_id"] in ids(chiang)
                and nobody == [])

    def author_with_paging():
        le_guin = quote("Ursula K. Le Guin")
        first = api.items(f"/books?author={le_guin}&page=1&per_page=2")
        second = api.items(f"/books?author={le_guin}&page=2&per_page=2")
        return ids(first) == [1, 4] and ids(second) == [10]

    def delete():
        status, _ = api.call("DELETE", "/books/2")
        gone, _ = api.call("GET", "/books/2")
        s_all, books = api.call("GET", "/books")
        pratchett = api.items("/books?author=" + quote("Terry Pratchett"))
        other, book3 = api.call("GET", "/books/3")
        return (status in (200, 204) and gone == 404
                and s_all == 200 and isinstance(books, list) and len(books) == 12
                and 2 not in ids(books) and ids(pratchett) == [7, 12]
                and other == 200 and book3["id"] == 3)

    def delete_missing():
        again, _ = api.call("DELETE", "/books/2")
        never, _ = api.call("DELETE", "/books/999")
        s_all, books = api.call("GET", "/books")
        return again == 404 and never == 404 and s_all == 200 and len(books) == 12

    guarded(checks, "old_behaviour_kept", old_behaviour, notes)
    guarded(checks, "pagination", pagination, notes)
    guarded(checks, "author_filter", author_filter, notes)
    guarded(checks, "author_with_paging", author_with_paging, notes)
    guarded(checks, "delete", delete, notes)
    guarded(checks, "delete_missing_is_404", delete_missing, notes)

    # Optional (reported in notes only): bad paging values do not kill the request.
    bad = [api.call("GET", p)[0] for p in ("/books?page=abc&per_page=5", "/books?page=0&per_page=-1")]
    alive = api.call("GET", "/books")[0] == 200
    optional = all(0 < status < 500 for status in bad) and alive
    notes.append(f"optional bad_paging_values_handled={optional} (statuses {bad})")


def main():
    workspace = Path(sys.argv[1]).resolve()
    checks = {"server_starts": False, "old_behaviour_kept": False, "pagination": False,
              "author_filter": False, "author_with_paging": False, "delete": False,
              "delete_missing_is_404": False}
    notes = []
    with tempfile.TemporaryDirectory(prefix="api_feature_") as tmp:
        work = Path(tmp) / "work"
        shutil.copytree(workspace, work, ignore=shutil.ignore_patterns("__pycache__", ".git"))
        if not (work / "server.py").is_file():
            notes.append("server.py not found")
        else:
            port = free_port()
            env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1", PYTHONUNBUFFERED="1")
            proc = subprocess.Popen(
                [sys.executable, "server.py", "--port", str(port)], cwd=work, env=env,
                stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            try:
                api = Api(port)
                deadline = time.time() + START_TIMEOUT
                while time.time() < deadline and proc.poll() is None:
                    if api.call("GET", "/books")[0] != 0:
                        checks["server_starts"] = True
                        break
                    time.sleep(0.1)
                if checks["server_starts"]:
                    run_checks(api, checks, notes)
                else:
                    notes.append("server did not answer on --port")
            finally:
                proc.terminate()
                try:
                    proc.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    proc.kill()
                    proc.wait(timeout=5)

    ok = all(checks.values())
    print(json.dumps({"pass": ok, "checks": checks, "notes": "; ".join(notes)}))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
