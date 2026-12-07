#!/usr/bin/env python3
"""A small command-line notes tool. Data lives in notes.json in the current directory.

  python3 notes.py add "buy milk" --tag home --tag shopping
  python3 notes.py list [--tag home]
  python3 notes.py search milk
  python3 notes.py done 2
  python3 notes.py delete 2
"""
import argparse
import json
import os
import sys
import tempfile

DATA_FILE = "notes.json"


def load():
    if not os.path.exists(DATA_FILE):
        return {"next_id": 1, "notes": []}
    try:
        with open(DATA_FILE, encoding="utf-8") as handle:
            data = json.load(handle)
    except (OSError, ValueError) as exc:
        sys.exit(f"cannot read {DATA_FILE}: {exc}")
    data.setdefault("notes", [])
    data.setdefault("next_id", max((n["id"] for n in data["notes"]), default=0) + 1)
    return data


def save(data):
    # Write to a temp file first, so a crash does not leave half a file.
    fd, tmp_path = tempfile.mkstemp(dir=".", prefix=".notes-", suffix=".tmp")
    with os.fdopen(fd, "w", encoding="utf-8") as handle:
        json.dump(data, handle, indent=2)
        handle.write("\n")
    os.replace(tmp_path, DATA_FILE)


def show(notes):
    if not notes:
        print("no notes")
        return
    for note in notes:
        mark = "x" if note["done"] else " "
        tags = "  " + " ".join("#" + tag for tag in note["tags"]) if note["tags"] else ""
        print(f"{note['id']:>3} [{mark}] {note['text']}{tags}")


def find(data, note_id):
    for note in data["notes"]:
        if note["id"] == note_id:
            return note
    return None


def cmd_add(args):
    data = load()
    tags = []
    for tag in args.tag or []:
        tag = tag.strip().lower()
        if tag and tag not in tags:
            tags.append(tag)
    note = {"id": data["next_id"], "text": args.text, "tags": tags, "done": False}
    data["next_id"] += 1
    data["notes"].append(note)
    save(data)
    print(f"added note {note['id']}")
    return 0


def cmd_list(args):
    notes = load()["notes"]
    if args.tag:
        wanted = args.tag.strip().lower()
        notes = [n for n in notes if wanted in n["tags"]]
    show(notes)
    return 0


def cmd_search(args):
    needle = args.text.lower()
    show([n for n in load()["notes"] if needle in n["text"].lower()])
    return 0


def cmd_done(args):
    data = load()
    note = find(data, args.id)
    if note is None:
        print(f"no note with id {args.id}", file=sys.stderr)
        return 1
    note["done"] = True
    save(data)
    print(f"note {args.id} is done")
    return 0


def cmd_delete(args):
    data = load()
    note = find(data, args.id)
    if note is None:
        print(f"no note with id {args.id}", file=sys.stderr)
        return 1
    data["notes"].remove(note)
    save(data)
    print(f"deleted note {args.id}")
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(description="Small notes tool")
    sub = parser.add_subparsers(dest="command", required=True)

    p_add = sub.add_parser("add", help="add a note")
    p_add.add_argument("text")
    p_add.add_argument("--tag", "-t", action="append", help="tag (repeat for more)")
    p_add.set_defaults(func=cmd_add)

    p_list = sub.add_parser("list", help="list notes")
    p_list.add_argument("--tag", "-t", help="only notes with this tag")
    p_list.set_defaults(func=cmd_list)

    p_search = sub.add_parser("search", help="search note text")
    p_search.add_argument("text")
    p_search.set_defaults(func=cmd_search)

    p_done = sub.add_parser("done", help="mark a note as done")
    p_done.add_argument("id", type=int)
    p_done.set_defaults(func=cmd_done)

    p_delete = sub.add_parser("delete", help="delete a note")
    p_delete.add_argument("id", type=int)
    p_delete.set_defaults(func=cmd_delete)

    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
