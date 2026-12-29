"""Compares a scorer with the coach, to help a coach judge whether the scorer can be trusted.

For each skill it reports:
  agreement  : how often both gave exactly the same score
  baseline   : how often you would match the coach by always giving the coach's commonest
               score. A scorer that does no better than this has shown you nothing.
  higher     : how often the scorer was more generous than the coach
  lower      : how often it was stricter
  opposite   : how often one said Demonstrated and the other said Not observed

It also counts the reps whose next coaching step would change if you used the scorer.
Only chats scored by both are compared. The rest are counted as "not scored".
"""
from __future__ import annotations

from data_files import DEMONSTRATED, NOT_OBSERVED, PARTLY, SKILLS
from recommend import recommend_all

RANK = {NOT_OBSERVED: 0, PARTLY: 1, DEMONSTRATED: 2}


def reading(m):
    """One plain sentence about a skill, chosen by fixed rules."""
    if m["compared"] == 0:
        return "Nothing to compare."
    if m["agreed"] == m["compared"]:
        return "Matched the coach every time."
    if m["higher"] and not m["lower"]:
        lean = "Every miss was too generous."
    elif m["lower"] and not m["higher"]:
        lean = "Every miss was too strict."
    elif m["higher"] >= 2 * m["lower"]:
        lean = "Mostly too generous."
    elif m["lower"] >= 2 * m["higher"]:
        lean = "Mostly too strict."
    else:
        lean = "Misses in both directions."
    if m["agreed"] <= m["baseline"]:
        lean += " No better than always giving the same score."
    return lean


def skill_metrics(pairs):
    """pairs: [(coach score, scorer score)] for one skill"""
    coach = [c for c, _ in pairs]
    m = {"compared": len(pairs),
         "agreed": sum(c == s for c, s in pairs),
         "baseline": max((coach.count(level) for level in RANK), default=0),
         "higher": sum(RANK[s] > RANK[c] for c, s in pairs),
         "lower": sum(RANK[s] < RANK[c] for c, s in pairs),
         "opposite": sum(abs(RANK[s] - RANK[c]) == 2 for c, s in pairs)}
    return {**m, "reading": reading(m)}


def disagreements(chats, coach, scorer):
    out = []
    for chat in chats:
        a, b = coach.get(chat["chat_id"]), scorer.get(chat["chat_id"])
        if a and b:
            out += [{"chat_id": chat["chat_id"], "rep": chat["rep"], "topic": chat["topic"], "skill": s,
                     "coach": a[s], "scorer": b[s]}
                    for s in SKILLS if a[s]["score"] != b[s]["score"]]
    return out


def compare_steps(coach_recs, scorer_recs):
    """Rep by rep: is the next coaching step the same?

    "changed" means the scorer points at something else. "no_answer" means one side had too
    few scored chats to say anything, which is a gap in the data rather than a wrong answer.
    "skipped" is how many of the rep's chats the scorer left out, since that alone can change a step.
    """
    out = []
    for a, b in zip(coach_recs, scorer_recs):
        if (a["kind"] == "too_little_data") != (b["kind"] == "too_little_data"):
            status = "no_answer"
        else:
            status = "same" if (a["kind"], a["skill"]) == (b["kind"], b["skill"]) else "changed"
        out.append({"rep": a["rep"], "status": status, "skipped": a["chats_scored"] - b["chats_scored"],
                    "coach": {"kind": a["kind"], "skill": a["skill"]},
                    "scorer": {"kind": b["kind"], "skill": b["skill"]}})
    return out


def calibrate(chats, coach, scorer, starters):
    both = [c["chat_id"] for c in chats if c["chat_id"] in coach and c["chat_id"] in scorer]
    steps = compare_steps(recommend_all(chats, coach, starters), recommend_all(chats, scorer, starters))
    return {
        "chats": len(chats),
        "compared": len(both),
        "skills": {s: skill_metrics([(coach[i][s]["score"], scorer[i][s]["score"]) for i in both]) for s in SKILLS},
        "disagreements": disagreements(chats, coach, scorer),
        "steps": steps,
        "changed": sum(s["status"] == "changed" for s in steps),
        "no_answer": sum(s["status"] == "no_answer" for s in steps),
    }
