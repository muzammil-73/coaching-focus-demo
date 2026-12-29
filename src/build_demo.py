"""Builds the demo: one self-contained HTML file with no network access.

    python src/build_demo.py                                   # writes docs/index.html
    python src/build_demo.py --scorer-file my_scores.json      # adds another scorer's results
    python src/build_demo.py --export-chats chats.json         # the chats, to feed to a scorer

All scoring, recommending and comparing happens here, in Python. The page only displays it.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from calibrate import calibrate  # noqa: E402
from data_files import DATA, LEVELS, ROOT, SKILLS, load_chats, load_coach_scores, load_scores, read_json, scores_by_chat  # noqa: E402
from recommend import MIN_CHATS, recommend_all  # noqa: E402
from stand_in_scorer import FLAWS, score_chats  # noqa: E402

TEMPLATE = Path(__file__).parent / "page_template.html"
PLACEHOLDER = "__DEMO_DATA__"


def built_in_scorers(chats):
    """The stand-in, then one flawed copy per planted bug."""
    out = [score_chats(chats)]
    out += [score_chats(chats, [flaw], name=f"Broken on purpose: {what}") for flaw, what in FLAWS.items()]
    return out


def make_page_data(chats, coach, scorers, rubric, starters):
    coach_scores = scores_by_chat(coach)
    out = {
        "skills": SKILLS, "levels": LEVELS, "min_chats": MIN_CHATS, "rubric": rubric, "chats": chats,
        "coach": {"name": coach["scorer"], "note": coach.get("note", ""), "scores": coach_scores,
                  "recommendations": recommend_all(chats, coach_scores, starters)},
        "scorers": [],
    }
    for s in scorers:
        scores = scores_by_chat(s)
        out["scorers"].append({"name": s["scorer"], "type": s["scorer_type"], "note": s.get("note", ""), "scores": scores,
                               "recommendations": recommend_all(chats, scores, starters),
                               "calibration": calibrate(chats, coach_scores, scores, starters)})
    return out


def render(page_data):
    """Put the data into the template. Escaping '<' means no text can break out of the script tag."""
    text = json.dumps(page_data, ensure_ascii=False, separators=(",", ":"))
    text = text.replace("<", "\\u003c").replace("\u2028", "\\u2028").replace("\u2029", "\\u2029")
    template = TEMPLATE.read_text(encoding="utf-8")
    if template.count(PLACEHOLDER) != 1:
        raise ValueError(f"the template must contain {PLACEHOLDER} exactly once")
    return template.replace(PLACEHOLDER, text)


def build(scorer_file=None):
    chats = load_chats()
    scorers = built_in_scorers(chats)
    if scorer_file:
        scorers.insert(0, load_scores(scorer_file, chats))  # first, so the page opens on it
    return render(make_page_data(chats, load_coach_scores(chats), scorers, read_json(DATA / "rubric.json"),
                                 read_json(DATA / "conversation_starters.json")))


def main():
    p = argparse.ArgumentParser(description="Build the coaching focus demo page.")
    p.add_argument("--scorer-file", help="another scorer's results (see examples/scorer_results_example.json)")
    p.add_argument("--export-chats", metavar="PATH", help="write the chats, without any scores, to a file and stop")
    p.add_argument("--out", default=str(ROOT / "docs" / "index.html"), help="where to write the page")
    args = p.parse_args()
    if args.export_chats:
        chats = [{"chat_id": c["chat_id"], "messages": c["messages"]} for c in load_chats()]
        Path(args.export_chats).write_text(json.dumps(chats, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        print(f"Wrote {len(chats)} chats to {args.export_chats}")
        return
    try:
        html = build(args.scorer_file)
    except (OSError, ValueError) as e:
        sys.exit(f"Could not build the page:\n{e}")
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(html, encoding="utf-8")
    print(f"Wrote {out} ({len(html) // 1024} KB). Double-click it to open the demo.")


if __name__ == "__main__":
    main()
