"""Tests for the recommendation rules, including every edge case."""
import pytest
from data_files import DATA, SKILLS, load_chats, load_coach_scores, read_json, scores_by_chat
from helpers import STARTERS, make_chats, make_scores, step
from recommend import TIE_BREAK_ORDER, recommend, recommend_all


def test_biggest_gap_is_recommended_with_the_reason_in_plain_words():
    r = step("DDDD", "DDPD", "NNND")
    assert (r["kind"], r["skill"], r["tie"]) == ("coach", "ownership", False)
    assert r["reason"] == ("Ownership was Not observed in 3 of 4 chats; Acknowledgement was Demonstrated in all; "
                           "Empathy was Demonstrated in most.")


@pytest.mark.parametrize("scores,skill", [
    (("NNDD", "DDDD", "DDDD"), "acknowledgement"),
    (("DDDD", "NNDD", "DDDD"), "empathy"),
    (("DDDD", "DDDD", "NNDD"), "ownership"),
    (("DDDD", "NDDD", "PPPD"), "ownership"),  # three Partly (3) outweigh one Not observed (2)
])
def test_each_skill_can_be_recommended(scores, skill):
    assert step(*scores)["skill"] == skill


def test_partly_only_reason_reads_well():
    assert step("DDDD", "DDDD", "PPPP")["reason"].startswith("Ownership was Partly in all 4 chats;")


def test_others_with_no_strong_chats_are_described_honestly():
    assert "Acknowledgement was Demonstrated in none; Empathy was Demonstrated in 1 of 4." in step("PPPP", "PPPD", "NNNN")["reason"]


# ---- ties ----

def test_tie_goes_first_to_the_skill_not_observed_more_often():
    r = step("DDDD", "PPDD", "NDDD")  # both gaps are 2
    assert r["skill"] == "ownership" and r["tie"]
    assert "Empathy had an equally big gap, but Ownership was Not observed more often" in r["reason"]


@pytest.mark.parametrize("scores,skill", [
    (("NDDD", "NDDD", "NDDD"), "acknowledgement"),
    (("DDDD", "NPDD", "PNDD"), "empathy"),
    (("NDDD", "DDDD", "DNDD"), "acknowledgement"),
])
def test_full_tie_uses_the_fixed_order_and_says_so(scores, skill):
    r = step(*scores)
    assert r["skill"] == skill and r["tie"]
    assert "fixed tie-break order (Acknowledgement, Empathy, Ownership)" in r["reason"]


def test_the_page_shows_the_same_tie_break_order_as_the_code():
    assert read_json(DATA / "rubric.json")["tie_break_order"] == TIE_BREAK_ORDER


# ---- all skills strong ----

def test_all_strong_means_maintain_with_one_stretch_skill():
    r = step("DDDD", "DDDD", "DPDD")
    assert (r["kind"], r["skill"]) == ("maintain", "ownership")
    assert "maintain strengths" in r["reason"] and "stretch" in r["starter"]


def test_perfect_scores_still_offer_one_stretch_skill():
    r = step("DDDD", "DDDD", "DDDD")
    assert (r["kind"], r["skill"]) == ("maintain", TIE_BREAK_ORDER[0])
    assert "fixed order" in r["reason"]


@pytest.mark.parametrize("empathy", ["DDDN", "DDPP", "DDP"])
def test_one_not_observed_or_too_many_partly_is_not_strong(empathy):
    full = "D" * len(empathy)
    r = step(full, empathy, full)
    assert (r["kind"], r["skill"]) == ("coach", "empathy")


# ---- too little data ----

@pytest.mark.parametrize("n,words", [(0, "No chats have"), (1, "Only 1 chat has"), (2, "Only 2 chats have")])
def test_fewer_than_three_chats_gives_no_recommendation(n, words):
    r = step("N" * n, "N" * n, "N" * n)
    assert (r["kind"], r["skill"], r["starter"], r["evidence"]) == ("too_little_data", None, None, [])
    assert r["reason"].startswith(words) and "At least 3" in r["reason"]


def test_three_chats_are_enough():
    assert step("DDD", "NND", "DDD")["skill"] == "empathy"


def test_unscored_chats_do_not_count():
    r = recommend("Robin", make_chats(4), make_scores("NN", "NN", "NN"), STARTERS)
    assert r["kind"] == "too_little_data" and r["chats_scored"] == 2


# ---- evidence and conversation starters ----

def test_evidence_is_weakest_first_and_leaves_out_demonstrated():
    r = step("DDDD", "PDNN", "DDDD")
    assert [(e["chat_id"], e["score"]) for e in r["evidence"]] == [("c3", "Not observed"), ("c4", "Not observed"), ("c1", "Partly")]


def test_starter_is_the_fixed_template_filled_in():
    template = STARTERS["coach"]["empathy"]["with_line"]
    expected = template.replace("{rep}", "Robin").replace("{topic}", "topic 3").replace("{line}", "A line.")
    assert step("DDDD", "PDNN", "DDDD")["starter"] == expected


def test_starter_works_without_an_evidence_line():
    assert step("DDDD", "NNNN", "DDDD", evidence=None)["starter"] == (
        STARTERS["coach"]["empathy"]["without_line"].replace("{rep}", "Robin").replace("{topic}", "topic 1"))


def test_a_quoted_line_with_braces_is_left_alone():
    assert "{rep} {topic}" in step("DDDD", "NNNN", "DDDD", evidence="{rep} {topic}")["starter"]


def test_every_skill_has_templates_with_the_right_blanks():
    for s in SKILLS:
        t = STARTERS["coach"][s]
        assert all(blank in t["with_line"] for blank in ("{rep}", "{topic}", "{line}"))
        assert "{line}" not in t["without_line"] and "{rep}" in STARTERS["maintain"][s]


def test_sample_reps_cover_each_skill_a_tie_and_a_strong_rep():
    chats = load_chats()
    recs = {r["rep"]: r for r in recommend_all(chats, scores_by_chat(load_coach_scores(chats)), STARTERS)}
    assert len(recs) == 6
    assert {r["skill"] for r in recs.values() if r["kind"] == "coach"} == set(SKILLS)
    assert any(r["tie"] for r in recs.values())
    assert any(r["kind"] == "maintain" for r in recs.values())
