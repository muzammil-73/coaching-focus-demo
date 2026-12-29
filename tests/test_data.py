"""Tests for the data files and the loader: accept every real file, refuse every broken one."""
import json
from collections import Counter

import pytest
from data_files import DATA, ROOT, SKILLS, chat_problems, load_chats, load_coach_scores, load_scores, read_json, score_problems
from stand_in_scorer import score_chats
from validate_data import coverage_problems

CHATS = load_chats()

# What each broken file should be caught for
BAD = {
    "bad_chats/bad_no_reply.json": "never replies",
    "bad_chats/bad_unknown_speaker.json": "'robot' is not one of",
    "bad_scores/bad_credit_without_evidence.json": "None is not of type 'string'",
    "bad_scores/bad_invented_quote.json": "the rep never wrote",
    "bad_scores/bad_missing_skill.json": "'ownership' is a required property",
    "bad_scores/bad_quotes_the_customer.json": "the rep never wrote",
    "bad_scores/bad_scored_twice.json": "scored more than once",
    "bad_scores/bad_unknown_chat.json": "no chat with this id",
    "bad_scores/bad_unknown_level.json": "'Good' is not one of",
}


@pytest.mark.parametrize("name", sorted(BAD))
def test_broken_data_fails_with_the_right_reason(name):
    data = read_json(DATA / name)
    problems = chat_problems(data) if name.startswith("bad_chats") else score_problems(data, CHATS)
    assert any(BAD[name] in p for p in problems), problems


def test_every_broken_file_has_an_expectation():
    assert {f"{p.parent.name}/{p.name}" for p in DATA.glob("bad_*/*.json")} == set(BAD)


def test_24_chats_from_6_reps_with_the_promised_variety():
    assert len(CHATS) == 24
    assert set(Counter(c["rep"] for c in CHATS).values()) == {4} and len({c["rep"] for c in CHATS}) == 6
    assert {"billing", "late_delivery", "cancellation", "angry_customer", "confused_customer"} <= {c["kind"] for c in CHATS}


def test_file_names_start_with_the_chat_id():
    for path in (DATA / "chats").glob("*.json"):
        assert path.name.startswith(read_json(path)["chat_id"] + "_")


def test_coach_scores_are_complete_and_labelled_as_samples():
    coach = load_coach_scores(CHATS)
    assert coverage_problems(CHATS, coach) == []
    assert "provisional sample anchors" in coach["note"]
    assert read_json(DATA / "rubric.json")["scale_label"] == "provisional sample anchors"
    assert sum("close_call" in row[s] for row in coach["results"] for s in SKILLS) >= 2


def test_incomplete_coach_scores_are_noticed():
    coach = load_coach_scores(CHATS)
    coach["results"].pop()
    assert coverage_problems(CHATS, coach) == ["c24: the coach has not scored this chat"]


def test_example_scorer_file_loads_and_is_up_to_date():
    path = ROOT / "examples" / "scorer_results_example.json"
    assert load_scores(path, CHATS) == score_chats(CHATS)


def test_not_observed_may_have_no_line():
    data = score_chats(CHATS[:1])
    data["results"][0]["empathy"] = {"score": "Not observed", "evidence": None, "reason": "Nothing found."}
    assert score_problems(data, CHATS) == []


def test_loader_lists_every_problem_at_once(tmp_path):
    data = score_chats(CHATS[:2])
    for row in data["results"]:
        row["empathy"]["evidence"] = "made up"
    path = tmp_path / "scores.json"
    path.write_text(json.dumps(data), encoding="utf-8")
    with pytest.raises(ValueError) as e:
        load_scores(path, CHATS)
    assert "c01 empathy" in str(e.value) and "c02 empathy" in str(e.value)


@pytest.mark.parametrize("text", ["not json", "[]", "{}", '{"scorer": "x", "scorer_type": "ai", "results": [1]}'])
def test_nonsense_files_are_refused(tmp_path, text):
    path = tmp_path / "scores.json"
    path.write_text(text, encoding="utf-8")
    with pytest.raises(ValueError):
        load_scores(path, CHATS)
