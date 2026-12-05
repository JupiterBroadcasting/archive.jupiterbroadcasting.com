"""
Old feeds and import scripts cut episode descriptions, either adding an ellipsis or stopping at a fixed length,
and some scrapes stored page furniture in place of a summary.
Fix a new failure by restoring the real text, not by extending these lists.
"""
import json
import re
from pathlib import Path

SHOWS = Path(__file__).parents[1] / "content" / "show"
ELLIPSIS = re.compile(r"(\.\.\.|…|\[…\]|\[\.\.\.\]|&hellip;|&#8230;)[\s\"'”’)\]]*$")
CAPS = {160, 253, 254, 255}
JUNK = re.compile(
    r"(?i)(MP3|OGG|Video|iTunes|RSS) Feeds?\b ?[|:]|\| ?(MP3|OGG|Video|iTunes) Feed|MUSIC CREDIT|</?(span|p|br|div)\b"
    r"|&(amp|nbsp|quot|#\d+);|﻿|support the network on patreon|related posts|show feeds and social networks"
    r"|^(headlines|this episode was brought to you by|support unfilter)\W*$"
)


def _las(*numbers):
    return {f"linux-action-show/{n:04d}.md" for n in numbers}


# the original publisher's own ellipsis: YouTube and the original post end the same way
AUTHORED_ELLIPSIS = {"bsd-now/0101.md"} | _las(355)
# no surviving copy of the full text was found
UNRECOVERED_ELLIPSIS = _las(47, 48, 51, 58)
# at a length cap without closing punctuation; no source continues the stored ending
UNVERIFIED_AT_CAP = set()
UNRECOVERED_JUNK = set()


def _descriptions():
    found = {}
    for path in SHOWS.glob("*/*.md"):
        text = path.read_text().lstrip()
        if path.name == "_index.md" or not text.startswith("{"):
            continue
        description = json.JSONDecoder().raw_decode(text)[0].get("description") or ""
        found[f"{path.parent.name}/{path.name}"] = description.rstrip()
    assert len(found) > 1000, f"episode content missing under {SHOWS}"
    return found.items()


def test_no_description_ends_in_an_ellipsis():
    cut = {name for name, text in _descriptions() if ELLIPSIS.search(text)}
    assert not sorted(cut - AUTHORED_ELLIPSIS - UNRECOVERED_ELLIPSIS)


def test_no_description_stops_at_a_length_cap():
    cut = {
        name
        for name, text in _descriptions()
        if len(text) in CAPS and text[-1] not in ".!?\"'”’)" and not ELLIPSIS.search(text)
    }
    assert not sorted(cut - UNVERIFIED_AT_CAP)


def test_no_description_is_scraped_page_furniture():
    junk = {name for name, text in _descriptions() if JUNK.search(text)}
    assert not sorted(junk - UNRECOVERED_JUNK)
