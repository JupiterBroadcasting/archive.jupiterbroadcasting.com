"""
Show notes were scraped from old WordPress posts and feeds, and some scrapes kept junk: embeds without their
video id, raw HTML in link text, feed-link bars, shortcodes and UTF-8 text decoded as cp1252.
Fix a new failure by cleaning the episode body, not by adding an exception here.
"""
import json
import re
from pathlib import Path

SHOWS = Path(__file__).parents[1] / "content" / "show"
JUNK = {
    "link without a target": re.compile(r"\]\((https?://(www\.)?youtube\.com/watch\?v=|https?://)?( \"[^\"]*\")?\)"),
    "raw HTML as link text": re.compile(r"\[<(img|a|span|div)\b"),
    "feed-link bar": re.compile(r"(?i)\b(MP3|OGG|Video|iTunes|RSS) Feeds? ?\| ?(MP3|OGG|Video|iTunes|HD)"),
    "WordPress shortcode": re.compile(r"\[/?(caption|embed|audio|video|gallery|playlist|powerpress|wpvideo)( [^\]]*)?\](?!\()"),
    "mojibake": re.compile(r"Ã[\x80-\xbf©¨¢¤§«»]|â€|Ã¢|ï»¿|�"),
}


def _episodes():
    found = []
    for path in SHOWS.glob("*/[0-9]*.md"):
        text = path.read_text()
        front, end = json.JSONDecoder().raw_decode(text)
        found.append((f"{path.parent.name}/{path.name}", front, text[end:]))
    assert len(found) > 1000, f"episode content missing under {SHOWS}"
    return found


def test_show_notes_have_no_scrape_junk():
    bad = sorted(
        f"{name}: {kind}"
        for name, _, body in _episodes()
        for kind, pattern in JUNK.items()
        if pattern.search(body)
    )
    assert not bad


def test_titles_and_descriptions_have_no_mojibake():
    bad = sorted(
        f"{name}: {field}"
        for name, front, _ in _episodes()
        for field in ("title", "description")
        if JUNK["mojibake"].search(front.get(field) or "")
    )
    assert not bad
