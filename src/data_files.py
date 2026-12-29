"""Reads the project's data files and checks them.

A score file has the same format whether it comes from the coach, the stand-in scorer or an
outside scorer. It is checked two ways:
1. SHAPE: does it follow schemas/scores.schema.json?
2. CONSISTENCY: does it agree with the chats? The chat must exist, and every evidence line
   must really be something the rep wrote. A scorer that makes up a quote is refused.
"""
from __future__ import annotations

import json
from collections import Counter
from pathlib import Path

from jsonschema import Draft202012Validator

ROOT = Path(__file__).parent.parent
DATA = ROOT / "data"

SKILLS = ["acknowledgement", "empathy", "ownership"]
SKILL_NAMES = {s: s.capitalize() for s in SKILLS}
DEMONSTRATED, PARTLY, NOT_OBSERVED = LEVELS = ["Demonstrated", "Partly", "Not observed"]


def read_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def shape_problems(data, schema_name):
    validator = Draft202012Validator(read_json(ROOT / "schemas" / schema_name))
    return [f"{'/'.join(map(str, e.absolute_path)) or 'file'}: {e.message}"
            for e in sorted(validator.iter_errors(data), key=lambda e: list(map(str, e.absolute_path)))]


def chat_problems(chat):
    problems = shape_problems(chat, "chat.schema.json")
    if not problems and not any(m["from"] == "rep" for m in chat["messages"]):
        problems.append("the rep never replies, so there is nothing to score")
    return problems


def score_problems(data, chats):
    """Everything wrong with a score file. An empty list means it is fine."""
    problems = shape_problems(data, "scores.schema.json")
    if problems:
        return problems
    by_id = {c["chat_id"]: c for c in chats}
    counts = Counter(row["chat_id"] for row in data["results"])
    problems += [f"{chat_id}: scored more than once" for chat_id, n in counts.items() if n > 1]
    for row in data["results"]:
        chat = by_id.get(row["chat_id"])
        if chat is None:
            problems.append(f"{row['chat_id']}: there is no chat with this id")
            continue
        rep_lines = [m["text"] for m in chat["messages"] if m["from"] == "rep"]
        for skill in SKILLS:
            quote = row[skill]["evidence"]
            if quote is not None and not (quote.strip() and any(quote in line for line in rep_lines)):
                problems.append(f"{row['chat_id']} {skill}: the rep never wrote \"{quote}\"")
    return problems


def load_chats(folder=DATA / "chats"):
    """All chats in file-name order. Raises ValueError if any file is broken."""
    chats, problems = [], []
    for path in sorted(Path(folder).glob("*.json")):
        chat = read_json(path)
        problems += [f"{path.name}: {p}" for p in chat_problems(chat)]
        chats.append(chat)
    if not problems:
        ids = Counter(c["chat_id"] for c in chats)
        problems = [f"chat_id '{i}' is used by {n} files" for i, n in ids.items() if n > 1]
    if problems:
        raise ValueError("\n".join(problems))
    return chats


def load_scores(path, chats):
    """One score file, checked. Raises ValueError listing every problem found."""
    try:
        data = read_json(path)
    except json.JSONDecodeError as e:
        raise ValueError(f"not valid JSON: {e}") from None
    problems = score_problems(data, chats)
    if problems:
        raise ValueError("\n".join(problems))
    return data


def load_coach_scores(chats):
    return load_scores(DATA / "coach_scores.json", chats)


def scores_by_chat(data):
    """{chat_id: {skill: {score, evidence, reason}}}"""
    return {row["chat_id"]: {s: row[s] for s in SKILLS} for row in data["results"]}


def reps_in(chats):
    return list(dict.fromkeys(c["rep"] for c in chats))
