"""Shared by the tests: tiny made-up score sets, written as letters (D, P, N)."""
from data_files import DATA, DEMONSTRATED, NOT_OBSERVED, PARTLY, SKILLS, read_json
from recommend import recommend

LETTERS = {"D": DEMONSTRATED, "P": PARTLY, "N": NOT_OBSERVED}
STARTERS = read_json(DATA / "conversation_starters.json")


def make_scores(acknowledgement, empathy, ownership, evidence="A line."):
    """make_scores("DDDD", "PNDD", "NNNP") -> scores for chats c1 to c4"""
    columns = zip(acknowledgement, empathy, ownership)
    return {f"c{i}": {s: {"score": LETTERS[x], "evidence": evidence, "reason": f"Reason {i}."}
                      for s, x in zip(SKILLS, row)} for i, row in enumerate(columns, 1)}


def make_chats(n, rep="Robin"):
    return [{"chat_id": f"c{i}", "rep": rep, "topic": f"topic {i}"} for i in range(1, n + 1)]


def step(acknowledgement, empathy, ownership, **kw):
    return recommend("Robin", make_chats(len(empathy)), make_scores(acknowledgement, empathy, ownership, **kw), STARTERS)
