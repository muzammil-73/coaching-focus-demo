"""Check the data files before using them.

    python src/validate_data.py                     # the chats and the coach's scores
    python src/validate_data.py my_scores.json      # an outside scorer's results
"""
from __future__ import annotations

import sys

from data_files import SKILLS, load_chats, load_coach_scores, load_scores


def coverage_problems(chats, coach):
    """The coach's file is the reference, so it must be complete: every chat, every evidence line."""
    scored = {row["chat_id"]: row for row in coach["results"]}
    missing = [f"{c['chat_id']}: the coach has not scored this chat" for c in chats if c["chat_id"] not in scored]
    return missing + [f"{i} {s}: the coach's score needs an evidence line"
                      for i, row in scored.items() for s in SKILLS if row[s]["evidence"] is None]


def main(paths):
    try:
        chats = load_chats()
        print(f"OK  {len(chats)} chats")
        problems = coverage_problems(chats, load_coach_scores(chats))
        if problems:
            raise ValueError("\n".join(problems))
        print("OK  the coach's scores")
        for path in paths:
            print(f"OK  {path}: {len(load_scores(path, chats)['results'])} chats scored")
    except (OSError, ValueError) as e:
        print(f"PROBLEMS FOUND\n{e}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
