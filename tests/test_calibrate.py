"""Tests for the agreement numbers, and the most important ones:
every bug we can plant in the stand-in scorer must be REVEALED by the calibration.
"""
import pytest
from calibrate import calibrate, skill_metrics
from data_files import DEMONSTRATED as D, NOT_OBSERVED as N, PARTLY as P
from data_files import load_chats, load_coach_scores, scores_by_chat
from helpers import STARTERS, make_chats, make_scores
from stand_in_scorer import FLAWS, StandInScorer, score_chats

CHATS = load_chats()
COACH = scores_by_chat(load_coach_scores(CHATS))


def check(*flaws):
    return calibrate(CHATS, COACH, scores_by_chat(score_chats(CHATS, flaws)), STARTERS)


NORMAL = check()


def steps(result):
    return {s["rep"]: (s["scorer"]["kind"], s["scorer"]["skill"]) for s in result["steps"]}


# ---- the numbers ----

def test_agreement_counts_by_hand():
    m = skill_metrics([(D, D), (D, P), (N, D), (P, N), (D, D)])
    assert {k: m[k] for k in ("compared", "agreed", "baseline", "higher", "lower", "opposite")} == {
        "compared": 5, "agreed": 2, "baseline": 3, "higher": 1, "lower": 2, "opposite": 1}


@pytest.mark.parametrize("pairs,words", [
    ([], "Nothing to compare."),
    ([(D, D), (N, N)], "Matched the coach every time."),
    ([(D, D), (N, N), (P, P), (N, P)], "Every miss was too generous."),
    ([(D, D), (N, N), (P, P), (D, P)], "Every miss was too strict."),
    ([(D, D), (N, D), (P, D)], "Every miss was too generous. No better than always giving the same score."),
])
def test_plain_reading(pairs, words):
    assert skill_metrics(pairs)["reading"] == words


def test_a_scorer_that_copies_the_coach_agrees_fully():
    c = calibrate(CHATS, COACH, COACH, STARTERS)
    assert c["changed"] == c["no_answer"] == 0 and c["disagreements"] == []
    assert all(m["agreed"] == 24 for m in c["skills"].values())


def test_disagreements_show_both_scores_and_both_lines():
    chats, coach = make_chats(3), make_scores("DDD", "DDD", "NDD", evidence="coach line")
    c = calibrate(chats, coach, make_scores("DDD", "DDD", "DDD", evidence="scorer line"), STARTERS)
    (d,) = c["disagreements"]
    assert (d["chat_id"], d["skill"], d["coach"]["score"], d["scorer"]["score"]) == ("c1", "ownership", N, D)
    assert (d["coach"]["evidence"], d["scorer"]["evidence"]) == ("coach line", "scorer line")
    assert c["changed"] == 1  # coach ownership -> maintain strengths


def test_disagreement_that_does_not_change_the_step_is_not_counted():
    c = calibrate(make_chats(4), make_scores("DDDD", "DDDD", "NNNN"), make_scores("DDDD", "DDDD", "NNNP"), STARTERS)
    assert len(c["disagreements"]) == 1 and c["changed"] == 0


def test_missing_chats_are_reported_and_not_called_wrong_answers():
    c = calibrate(make_chats(4), make_scores("DDDD", "DDDD", "NNNN"), make_scores("DD", "DD", "NN"), STARTERS)
    assert (c["compared"], c["chats"], c["changed"], c["no_answer"]) == (2, 4, 0, 1)
    assert c["steps"][0]["skipped"] == 2


# ---- the stand-in and its planted bugs ----

def test_the_unbroken_stand_in_is_imperfect_but_never_opposite():
    assert all(m["agreed"] < 24 and m["opposite"] == 0 for m in NORMAL["skills"].values())


# flaw -> (skill where it must show, direction of the misses)
SHOWS_IN = {
    "sorry_is_empathy": [("empathy", "higher")],
    "next_step_is_ownership": [("ownership", "higher")],
    "politeness_is_acknowledgement": [("acknowledgement", "higher")],
    "empathy_needs_exact_words": [("empathy", "lower")],
    "mixes_up_empathy_and_ownership": [("empathy", "higher"), ("empathy", "lower"), ("ownership", "higher"), ("ownership", "lower")],
    "everything_is_great": [("empathy", "higher"), ("ownership", "higher")],
}


@pytest.mark.parametrize("flaw", sorted(SHOWS_IN))
def test_each_planted_bug_shows_in_the_right_skill_and_direction(flaw):
    broken = check(flaw)
    for skill, direction in SHOWS_IN[flaw]:
        now, before = broken["skills"][skill], NORMAL["skills"][skill]
        assert now["agreed"] < before["agreed"], "agreement did not drop"
        assert now[direction] > before[direction], f"no rise in '{direction}'"
        assert now["opposite"] > before["opposite"], "no complete opposites"


def test_scorer_that_skips_chats_shows_as_missing_coverage():
    broken = check("skips_chats_about_money")
    assert broken["compared"] < 24 and broken["no_answer"] >= 1


@pytest.mark.parametrize("flaw", sorted(FLAWS))
def test_each_planted_bug_changes_a_recommendation(flaw):
    broken = check(flaw)
    assert steps(broken) != steps(NORMAL), "nobody's next step changed"
    assert broken["changed"] + broken["no_answer"] > NORMAL["changed"] + NORMAL["no_answer"]


def test_every_planted_bug_has_an_expectation():
    assert set(FLAWS) == set(SHOWS_IN) | {"skips_chats_about_money"}


def test_credit_for_any_sorry_moves_farid_from_empathy_to_ownership():
    assert steps(NORMAL)["Farid"] == ("coach", "empathy")
    assert steps(check("sorry_is_empathy"))["Farid"] == ("coach", "ownership")


def test_scoring_everything_as_great_matches_the_baseline_exactly():
    """This is why the baseline is on the page: 17 of 24 can sound good and mean nothing."""
    broken = check("everything_is_great")
    assert all(m["agreed"] == m["baseline"] for m in broken["skills"].values())
    assert {kind for kind, _ in steps(broken).values()} == {"maintain"}


def test_the_scorer_sees_only_the_messages(monkeypatch):
    seen = []
    monkeypatch.setattr(StandInScorer, "score", lambda self, messages: seen.append(messages))
    score_chats(CHATS)
    assert len(seen) == 24 and all(set(m) == {"from", "text"} for messages in seen for m in messages)


def test_the_scorer_never_quotes_an_unrelated_line():
    """Not observed means nothing matched, so there is no line. The page says so instead."""
    for row in score_chats(CHATS)["results"]:
        for skill in ("acknowledgement", "empathy", "ownership"):
            assert (row[skill]["evidence"] is None) == (row[skill]["score"] == N)


def test_unknown_flaw_is_refused():
    with pytest.raises(ValueError):
        StandInScorer(["no_such_bug"])
