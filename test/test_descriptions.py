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


# the original publisher's own ellipsis: YouTube or the feed ends the same way
AUTHORED_ELLIPSIS = {"bsd-now/0101.md", "tech-talk-today/0267.md"} | _las(355)
# no surviving copy of the full text was found
UNRECOVERED_ELLIPSIS = _las(11, 20, 21, 22, 34, 36, 38, 40, 41, 47, 48, 51, 58)
# at a length cap without closing punctuation; no source continues the stored ending
UNVERIFIED_AT_CAP = (
    _las(97, 99, 100, 352, 359)
    | {"coder-radio/0131.md", "coder-radio/0267.md", "jupiter-at-nite/0007.md", "scibyte/0126.md"}
    | {"stoked/0129.md", "stoked/0136.md", "techsnap/0071.md"}
)
# the original post is only feed links and show-note links, so there is no summary to restore
UNRECOVERED_JUNK = {"unfilter/0212.md"}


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
