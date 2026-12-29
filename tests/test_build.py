"""Tests for the page: it builds, is self-contained, and holds the right data."""
import json
import re
import subprocess
import sys

import pytest
from build_demo import build, render
from data_files import ROOT, load_chats, read_json
from stand_in_scorer import FLAWS, score_chats

HTML = build()


def page_data(html):
    return json.loads(re.search(r'<script type="application/json" id="data">(.*?)</script>', html, re.S).group(1))


def run_cli(*args):
    return subprocess.run([sys.executable, str(ROOT / "src" / "build_demo.py"), *args],
                          capture_output=True, text=True, encoding="utf-8")


def test_committed_page_is_up_to_date():
    assert (ROOT / "docs" / "index.html").read_text(encoding="utf-8") == HTML, "run: python src/build_demo.py"


def test_page_needs_no_network():
    assert not re.search(r"https?://|@import|url\(|<link|<img|<iframe|\ssrc=|fetch\(|XMLHttpRequest|sendBeacon|WebSocket", HTML)
    assert "default-src 'none'" in HTML  # the browser itself blocks any request


def test_page_stores_nothing():
    assert not re.search(r"localStorage|sessionStorage|indexedDB|document\.cookie", HTML)


def test_page_holds_everything():
    d = page_data(HTML)
    assert len(d["chats"]) == 24 and len(d["coach"]["recommendations"]) == 6
    assert len(d["scorers"]) == 1 + len(FLAWS)
    assert "not an AI" in d["scorers"][0]["name"] and all("not an AI" in s["note"] for s in d["scorers"])


def test_page_says_so_when_there_is_no_line():
    assert '"No matching line found in this chat"' in HTML


def test_imported_scorer_is_shown_first(tmp_path):
    data = {**score_chats(load_chats()), "scorer": "My scorer", "scorer_type": "other"}
    path = tmp_path / "mine.json"
    path.write_text(json.dumps(data), encoding="utf-8")
    done = run_cli("--scorer-file", str(path), "--out", str(tmp_path / "page.html"))
    assert done.returncode == 0, done.stderr
    assert page_data((tmp_path / "page.html").read_text(encoding="utf-8"))["scorers"][0]["name"] == "My scorer"


def test_broken_scorer_file_is_refused_with_a_clear_message(tmp_path):
    done = run_cli("--scorer-file", str(ROOT / "data" / "bad_scores" / "bad_invented_quote.json"), "--out", str(tmp_path / "x.html"))
    assert done.returncode != 0 and "the rep never wrote" in done.stderr and "Traceback" not in done.stderr
    assert not (tmp_path / "x.html").exists()


def test_text_cannot_break_out_of_the_data_block():
    nasty = {"x": "</script><script>alert(1)</script>"}
    assert page_data(render(nasty)) == nasty


def test_exported_chats_do_not_give_away_scores_or_reps(tmp_path):
    assert run_cli("--export-chats", str(tmp_path / "chats.json")).returncode == 0
    chats = read_json(tmp_path / "chats.json")
    assert len(chats) == 24 and all(set(c) == {"chat_id", "messages"} for c in chats)


@pytest.mark.parametrize("path", [p for p in ROOT.rglob("*") if p.is_file()
                                  and not {".git", ".venv", "venv", "env", "__pycache__", ".pytest_cache"} & set(p.parts)
                                  and p.name != ".DS_Store"], ids=lambda p: p.name)
def test_no_file_contains_a_personal_path(path):
    assert "/" + "Users/" not in path.read_text(encoding="utf-8")
