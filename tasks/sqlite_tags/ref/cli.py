#!/usr/bin/env python3
"""Command line for the notes service.

    python3 cli.py add "Title" ["Body text"]
    python3 cli.py show ID
    python3 cli.py list [--tag TAG]
    python3 cli.py tag ID TAG [--remove]

The database file comes from NOTES_DB (default notes.db).
"""

import argparse
import sys

import notes


def cmd_add(args):
    note_id = notes.create_note(args.title, args.body)
    print("created note %d" % note_id)
    return 0


def cmd_show(args):
    try:
        note = notes.get_note(args.id)
    except notes.NoteNotFound as exc:
        print("error: %s" % exc, file=sys.stderr)
        return 1
    print("#%d %s" % (note["id"], note["title"]))
    print("created: %s" % note["created_at"])
    tags = notes.tags_for(note["id"])
    if tags:
        print("tags: %s" % ", ".join(tags))
    if note["body"]:
        print()
        print(note["body"])
    return 0


def cmd_list(args):
    found = notes.notes_by_tag(args.tag) if args.tag else notes.list_notes()
    for note in found:
        print("%4d  %s" % (note["id"], note["title"]))
    return 0


def cmd_tag(args):
    try:
        if args.remove:
            if notes.remove_tag(args.id, args.tag):
                print("removed tag %s from note %d" % (args.tag, args.id))
            else:
                print("note %d does not have tag %s" % (args.id, args.tag))
        else:
            notes.add_tag(args.id, args.tag)
            print("tagged note %d with %s" % (args.id, args.tag))
    except notes.NoteNotFound as exc:
        print("error: %s" % exc, file=sys.stderr)
        return 1
    return 0


def build_parser():
    parser = argparse.ArgumentParser(prog="cli.py", description="Tiny notes service")
    sub = parser.add_subparsers(dest="command", required=True)

    p_add = sub.add_parser("add", help="create a note")
    p_add.add_argument("title")
    p_add.add_argument("body", nargs="?", default="")
    p_add.set_defaults(func=cmd_add)

    p_show = sub.add_parser("show", help="print one note")
    p_show.add_argument("id", type=int)
    p_show.set_defaults(func=cmd_show)

    p_list = sub.add_parser("list", help="list all notes")
    p_list.add_argument("--tag", help="only notes with this tag")
    p_list.set_defaults(func=cmd_list)

    p_tag = sub.add_parser("tag", help="put a tag on a note")
    p_tag.add_argument("id", type=int)
    p_tag.add_argument("tag")
    p_tag.add_argument("--remove", action="store_true", help="take the tag off instead")
    p_tag.set_defaults(func=cmd_tag)
    return parser


def main(argv=None):
    args = build_parser().parse_args(argv)
    try:
        return args.func(args)
    except ValueError as exc:
        print("error: %s" % exc, file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
