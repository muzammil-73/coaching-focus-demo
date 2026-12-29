"""A stand-in scorer, so the demo can run without a real one.

IMPORTANT: this is a simple rule-based program, NOT AN AI. It looks for shared words and set
phrases, and does not understand the chat. It makes real mistakes, which is what the
calibration view is there to show. Its results say nothing about any real scorer.

It receives only the messages. It never sees the coach's scores, the rep's name or the topic.
Any of the planted bugs in FLAWS can be switched on, and the calibration must reveal every one.

    python src/stand_in_scorer.py --out examples/scorer_results_example.json
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from data_files import DEMONSTRATED, NOT_OBSERVED, PARTLY, SKILLS, load_chats  # noqa: E402

NOTE = "A rule-based stand-in, not an AI. It matches words and phrases."

# Deliberate bugs, and what each one does
FLAWS = {
    "sorry_is_empathy": "gives full Empathy credit for any \"sorry\"",
    "next_step_is_ownership": "gives full Ownership credit for any next step or timeline",
    "politeness_is_acknowledgement": "gives full Acknowledgement credit for any thanks, greeting or apology",
    "empathy_needs_exact_words": "only accepts Empathy if the rep says \"I understand\"",
    "mixes_up_empathy_and_ownership": "reports the Empathy score as Ownership, and the reverse",
    "everything_is_great": "gives Demonstrated for everything",
    "skips_chats_about_money": "gives no scores for any chat that mentions an amount of money",
}

STOP_WORDS = set("""about after again also anything because been before could does doing done down each even every from
have here into just know like make more most much need only other over please really right same should some still
than thank thanks that that's them then there these they this those very want well were what when where which will with would
your you're you've yours it's i've i'll can't don't didn't isn't""".split())

FEELING = (r"stress\w*|frustrat\w*|disappoint\w*|worr(?:y|ied|ying)|upset\w*|annoy\w*|exhaust\w*|tiring|horrible|awful|"
           r"miserable|furious|fed up|let-down|panic\w*|a lot to deal with")
NOD = r"sorry (?:for|about|to hear)|apologies for|inconvenien\w*|isn't great|i understand"
PERSONAL = (r"\bmyself\b|\bpersonally\b|\bstay\b|\bleave (?:it|this|that) with me\b|\btaking this on\b|\bi'm the one\b|"
            r"\bi won't\b|\bi'll (?:check|keep an eye|look|write|wait|make sure)\b")
OFFER = r"\bi'll\b|\bi will\b|\bi can\b|\bi've\b|\bi am\b|\blet me\b|\bi'm (?:sending|looking|cancelling)\b"
NEXT_STEP = r"\bwill\b|\bcan be\b|\btoday\b|\bdays?\b|\bweek\b|\bform\b|\bpage\b|\bcourier\b|\bvideo\b"
POLITE = (r"\bthanks?\b|\bthank you\b|\bhi\b|\bsorry\b|\bapologies\b|\bhappy to help\b|\bwelcome\b|"
          r"\bof course\b|\bno problem\b|\bi hear you\b")


def sentences(text):
    return [s.strip() for s in re.split(r"(?<=[.!?])\s+", text) if s.strip()]


def key_words(text):
    """Longer words and numbers, cut to five letters so 'cancelling' matches 'cancelled'."""
    words = re.findall(r"[a-z0-9$'-]+", text.lower().replace("\u2019", "'"))
    return {w[:5] for w in words if (len(w) > 3 and w not in STOP_WORDS) or any(ch.isdigit() for ch in w)}


def has(pattern, text):
    return re.search(pattern, text.lower().replace("\u2019", "'")) is not None


def result(score, evidence, reason):
    return {"score": score, "evidence": evidence, "reason": reason}


class StandInScorer:
    def __init__(self, flaws=()):
        self.flaws = set(flaws)
        unknown = self.flaws - set(FLAWS)
        if unknown:
            raise ValueError(f"unknown flaws: {', '.join(sorted(unknown))}")

    def score(self, messages):
        """{skill: {score, evidence, reason}}, or None if the chat was not scored."""
        if "skips_chats_about_money" in self.flaws and any(re.search(r"\$\d", m["text"]) for m in messages):
            return None
        replies, heard = [], set()  # each rep sentence, with the customer's words so far
        for m in messages:
            if m["from"] == "customer":
                heard = heard | key_words(m["text"])
            else:
                replies += [(s, heard) for s in sentences(m["text"])]
        lines = [s for s, _ in replies]

        if "everything_is_great" in self.flaws:
            return {s: result(DEMONSTRATED, lines[0], "Looks good.") for s in SKILLS}
        out = {"acknowledgement": self._acknowledgement(replies), "empathy": self._empathy(lines),
               "ownership": self._ownership(lines)}
        if "mixes_up_empathy_and_ownership" in self.flaws:
            out["empathy"], out["ownership"] = out["ownership"], out["empathy"]
        return out

    @staticmethod
    def _by_phrase(lines, full, partial, full_reason, partial_reason, none_reason):
        for pattern, score, reason in ((full, DEMONSTRATED, full_reason), (partial, PARTLY, partial_reason)):
            line = next((s for s in lines if pattern and has(pattern, s)), None)
            if line:
                return result(score, line, reason)
        return result(NOT_OBSERVED, None, none_reason)  # no line to quote, so none is given

    def _acknowledgement(self, replies):
        if "politeness_is_acknowledgement" in self.flaws:
            polite = next((s for s, _ in replies if has(POLITE, s)), None)
            if polite:
                return result(DEMONSTRATED, polite, "Found a polite phrase.")
        line, shared = max(((s, len(key_words(s) & heard)) for s, heard in replies), key=lambda pair: pair[1])
        if shared >= 2:
            return result(DEMONSTRATED, line, f"Shares {shared} key words with the customer.")
        if shared == 1:
            return result(PARTLY, line, "Shares one key word with the customer.")
        return result(NOT_OBSERVED, None, "Shares no key words with the customer.")

    def _empathy(self, lines):
        full, partial = FEELING, NOD
        if "empathy_needs_exact_words" in self.flaws:
            full, partial = r"\bi understand\b", None
        elif "sorry_is_empathy" in self.flaws:
            full = FEELING + r"|\bsorry\b|\bapologies\b"
        return self._by_phrase(lines, full, partial, "Found a feeling word or phrase.",
                               "Found a general apology or nod.", "Found no feeling words.")

    def _ownership(self, lines):
        full = PERSONAL + ("|" + NEXT_STEP if "next_step_is_ownership" in self.flaws else "")
        return self._by_phrase(lines, full, OFFER, "Found a phrase of personal commitment.",
                               "Found an offer to act, but no commitment to follow through.", "Found no offer to help.")


def score_chats(chats, flaws=(), name=None):
    """A complete score file, in the same format an outside scorer would use."""
    scorer, results = StandInScorer(flaws), []
    for chat in chats:
        scored = scorer.score([dict(m) for m in chat["messages"]])
        if scored:
            results.append({"chat_id": chat["chat_id"], **scored})
    note = NOTE
    if flaws:
        note += " Planted bug: it " + "; it ".join(FLAWS[f] for f in sorted(flaws)) + "."
    return {"scorer": name or "Stand-in scorer (not an AI)", "scorer_type": "rules", "note": note, "results": results}


def main():
    p = argparse.ArgumentParser(description="Score every chat with the rule-based stand-in (not an AI).")
    p.add_argument("--flaws", default="", help=f"comma-separated planted bugs: {', '.join(FLAWS)}")
    p.add_argument("--out", required=True, help="where to write the score file")
    args = p.parse_args()
    try:
        data = score_chats(load_chats(), [f.strip() for f in args.flaws.split(",") if f.strip()])
    except ValueError as e:
        sys.exit(str(e))
    Path(args.out).write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"Wrote scores for {len(data['results'])} chats to {args.out}")


if __name__ == "__main__":
    main()
