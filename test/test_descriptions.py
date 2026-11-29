"""
Old feeds and import scripts cut episode descriptions, either adding an ellipsis or stopping at 255 characters.
Fix a new failure by restoring the full text, not by extending these lists.
"""
import json
import re
from pathlib import Path

SHOWS = Path(__file__).parents[1] / "content" / "show"
ELLIPSIS = re.compile(r"(\.\.\.|…|\[…\]|\[\.\.\.\]|&hellip;|&#8230;)[\s\"'”’)\]]*$")


def _las(*numbers):
    return {f"linux-action-show/{n:04d}.md" for n in numbers}


# the original publisher's own ellipsis: YouTube or the feed ends the same way
AUTHORED_ELLIPSIS = {"bsd-now/0101.md", "tech-talk-today/0267.md"} | _las(355)
# no surviving copy of the full text was found
UNRECOVERED_ELLIPSIS = _las(11, 20, 21, 22, 34, 36, 38, 40, 41, 47, 48, 51, 58)
# 253-255 characters without closing punctuation; no source matched the stored text exactly
UNVERIFIED_AT_CAP = (
    _las(97, 98, 99, 100, 107, 154, 197, 310, 352, 359, 374, 393, 407)
    | {f"coder-radio/{n:04d}.md" for n in (69, 86, 116, 131, 143, 150, 195, 204, 267, 269)}
    | {"tech-talk-today/0156.md", "user-error/0016.md"}
)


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


def test_no_description_stops_at_the_feed_length_cap():
    cut = {
        name
        for name, text in _descriptions()
        if 253 <= len(text) <= 255 and text[-1] not in ".!?\"'”’)" and not ELLIPSIS.search(text)
    }
    assert not sorted(cut - UNVERIFIED_AT_CAP)
