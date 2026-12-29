"""Decides which ONE skill to coach a rep on next, and says why in plain words.

The rules, in order:

1. Fewer than 3 scored chats: no recommendation. That is too little to see a pattern.
2. A skill is STRONG if it was never Not observed and was Demonstrated in at least 3 of every
   4 chats. If all three are strong: maintain strengths, and offer the weakest as a stretch.
3. Otherwise, coach the skill with the biggest gap.
   Gap = 2 for each Not observed + 1 for each Partly.
4. Ties: the skill that was Not observed more often goes first. If that is equal too, use the
   fixed order Acknowledgement, Empathy, Ownership (the order they are needed in a chat).

The rules look only at scores. They do not know or care who gave them, so the same code
runs on the coach's scores and on a scorer's. Nothing here is AI.
"""
from __future__ import annotations

from data_files import DEMONSTRATED, NOT_OBSERVED, PARTLY, SKILL_NAMES, SKILLS

MIN_CHATS = 3
TIE_BREAK_ORDER = ["acknowledgement", "empathy", "ownership"]
GAP_POINTS = {NOT_OBSERVED: 2, PARTLY: 1, DEMONSTRATED: 0}


def join_words(items):
    items = list(items)
    return items[0] if len(items) == 1 else f"{', '.join(items[:-1])} and {items[-1]}"


def count_levels(rows, skill):
    scores = [row[skill]["score"] for row in rows]
    return {level: scores.count(level) for level in GAP_POINTS}


def gap(counts):
    return sum(GAP_POINTS[level] * n for level, n in counts.items())


def is_strong(counts):
    total = sum(counts.values())
    return counts[NOT_OBSERVED] == 0 and counts[DEMONSTRATED] * 4 >= total * 3


def rank_skills(counts):
    """Biggest gap first, with ties settled by rule 4."""
    return sorted(SKILLS, key=lambda s: (-gap(counts[s]), -counts[s][NOT_OBSERVED], TIE_BREAK_ORDER.index(s)))


def times_seen(level, n, total):
    return f"{level} in {'all' if n == total else n} {'' if n == total else 'of '}{total} chats"


def describe_gap(skill, c, total):
    """'Ownership was Not observed in 3 of 4 chats and Partly in 1'"""
    if c[NOT_OBSERVED]:
        also = f" and Partly in {c[PARTLY]}" if c[PARTLY] else ""
        return f"{SKILL_NAMES[skill]} was {times_seen(NOT_OBSERVED, c[NOT_OBSERVED], total)}{also}"
    return f"{SKILL_NAMES[skill]} was {times_seen(PARTLY, c[PARTLY], total)}"


def describe_others(skills, counts, total):
    """'Acknowledgement and Empathy were Demonstrated in most'"""
    groups = {}
    for s in skills:
        n = counts[s][DEMONSTRATED]
        phrase = ("in all" if n == total else "in most" if n * 2 > total
                  else f"in {n} of {total}" if n else "in none")
        groups.setdefault(phrase, []).append(SKILL_NAMES[s])
    return "; ".join(f"{join_words(names)} {'were' if len(names) > 1 else 'was'} Demonstrated {phrase}"
                     for phrase, names in groups.items())


def tie_sentence(top, counts):
    """How a tie was settled, or '' if there was none."""
    same_gap = [s for s in SKILLS if s != top and gap(counts[s]) == gap(counts[top])]
    if not same_gap:
        return ""
    names = join_words(SKILL_NAMES[s] for s in same_gap)
    if all(counts[s][NOT_OBSERVED] < counts[top][NOT_OBSERVED] for s in same_gap):
        return f" {names} had an equally big gap, but {SKILL_NAMES[top]} was Not observed more often, so it goes first."
    order = ", ".join(SKILL_NAMES[s] for s in TIE_BREAK_ORDER)
    return f" {names} had an equally big gap. The fixed tie-break order ({order}) puts {SKILL_NAMES[top]} first."


def fill(template, **values):
    """Plain find-and-replace. No text is generated."""
    out = template
    for key in ("rep", "topic", "line"):  # line goes last: it is the only text we did not write
        out = out.replace("{" + key + "}", values.get(key) or "")
    return out


def recommend(rep, chats, scores, starters):
    """The next coaching step for one rep.

    chats    : this rep's chats
    scores   : {chat_id: {skill: {score, evidence, reason}}} from any source
    starters : data/conversation_starters.json
    """
    scored = [c for c in chats if c["chat_id"] in scores]
    rows = [scores[c["chat_id"]] for c in scored]
    total = len(rows)
    counts = {s: count_levels(rows, s) for s in SKILLS}
    result = {"rep": rep, "kind": "too_little_data", "skill": None, "chats_scored": total,
              "counts": counts, "evidence": [], "starter": None, "tie": False}
    if total < MIN_CHATS:
        have = "No chats have" if total == 0 else "Only 1 chat has" if total == 1 else f"Only {total} chats have"
        result["reason"] = (f"{have} been scored for {rep}. At least {MIN_CHATS} are needed before a pattern "
                            "means anything, so there is no recommendation yet.")
        return result

    top = rank_skills(counts)[0]
    # The lines to talk about, weakest first
    lines = sorted(({"chat_id": c["chat_id"], "topic": c["topic"], **row[top]} for c, row in zip(scored, rows)),
                   key=lambda line: -GAP_POINTS[line["score"]])
    result["skill"] = top

    if all(is_strong(counts[s]) for s in SKILLS):
        weakest = ("Every skill was Demonstrated in every chat, so the stretch skill comes from the fixed order."
                   if gap(counts[top]) == 0 else
                   f"{SKILL_NAMES[top]} is the stretch skill because it was Partly in {counts[top][PARTLY]} of {total}."
                   + tie_sentence(top, counts))
        return {**result, "kind": "maintain", "evidence": lines,
                "reason": f"All three skills are strong across {total} chats, so maintain strengths. {weakest}",
                "starter": fill(starters["maintain"][top], rep=rep)}

    tie = tie_sentence(top, counts)
    first = lines[0]
    template = starters["coach"][top]["with_line" if first["evidence"] else "without_line"]
    return {**result, "kind": "coach", "tie": bool(tie),
            "reason": f"{describe_gap(top, counts[top], total)}; "
                      f"{describe_others([s for s in SKILLS if s != top], counts, total)}.{tie}",
            "evidence": [line for line in lines if line["score"] != DEMONSTRATED],
            "starter": fill(template, rep=rep, topic=first["topic"], line=first["evidence"])}


def recommend_all(chats, scores, starters):
    """One recommendation per rep, in the order the reps appear in the chats."""
    by_rep = {}
    for c in chats:
        by_rep.setdefault(c["rep"], []).append(c)
    return [recommend(rep, own, scores, starters) for rep, own in by_rep.items()]
