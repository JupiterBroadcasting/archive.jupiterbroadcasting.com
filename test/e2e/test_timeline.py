import json
from datetime import date
from pathlib import Path

from pytest import fixture, mark
from playwright.sync_api import Page, expect

from episode_data import CONTENT_SHOW, META_FILES, load_episode

CURATED = json.loads((Path(__file__).parents[2] / "data/timeline.json").read_text())

pytestmark = mark.only_browser("chromium")


def _episodes(show_dir: Path) -> list[tuple[str, str]]:
    episodes = (load_episode(p) for p in show_dir.glob("*.md") if p.name not in META_FILES)
    return sorted((e.data["date"][:10], e.number) for e in episodes)


SHOWS: dict[str, list[tuple[str, str]]] = {
    d.name: eps for d in sorted(CONTENT_SHOW.iterdir()) if d.is_dir() and (eps := _episodes(d))
}


@fixture(autouse=True)
def setup(page: Page):
    page.goto("/timeline/")


def _events(page: Page, **data: str) -> list[tuple[str, str]]:
    """
    (show, date) of every timeline event matching the data-* filters
    """
    selector = ".timeline-event" + "".join(f'[data-{k}="{v}"]' for k, v in data.items())
    return page.locator(selector).evaluate_all(
        "els => els.map(e => [e.dataset.show, e.querySelector('time').getAttribute('datetime')])"
    )


def test_every_archive_show_has_first_and_last_episode(page: Page):
    for kinds, index in ((["start"], 0), (["end", "moved"], -1)):
        actual = [tuple(e) for kind in kinds for e in _events(page, type=kind) if e[0] in SHOWS]
        assert sorted(actual) == sorted((slug, eps[index][0]) for slug, eps in SHOWS.items())


def test_shows_that_left_jb_are_marked_separately(page: Page):
    shows = sorted(show for show, _ in _events(page, type="moved"))
    assert shows == ["ask-noah-show", "bsd-now", "coder-radio", "unfilter"]
    for moved in CURATED["moved_shows"]:
        row = page.locator(f'.timeline-event[data-type="moved"][data-show="{moved["show"]}"]')
        expect(row.locator(".tag")).to_have_text("Left JB")
        expect(row.get_by_text("show website")).to_have_count(1 if "url" in moved else 0)
        if "url" in moved:
            expect(row.locator(f'a[href="{moved["url"]}"]')).to_have_count(1)
        if "until" not in moved:
            expect(row).to_contain_text("still running outside Jupiter Broadcasting")
    unfilter = page.locator('.timeline-event[data-type="moved"][data-show="unfilter"]')
    expect(unfilter).to_contain_text("later returned outside Jupiter Broadcasting and ran until February 2024")


def test_breaks_need_a_long_gap_and_consecutive_episode_numbers(page: Page):
    gaps = [
        (slug, a_date, b_date)
        for slug, eps in SHOWS.items()
        for (a_date, a), (b_date, b) in zip(eps, eps[1:])
        if (date.fromisoformat(b_date) - date.fromisoformat(a_date)).days >= 60
        and a.isdigit() and b.isdigit() and int(b) == int(a) + 1
    ]
    # the start of a break and the return are separate entries, each on its own date
    for kind, index in (("break", 1), ("return", 2)):
        actual = sorted(tuple(e) for e in _events(page, type=kind) if e[0] in SHOWS)
        assert actual == sorted((gap[0], gap[index]) for gap in gaps)
    assert ["coder-radio", "2019-09-16"] in _events(page, type="break")
    assert ["coder-radio", "2020-08-25"] in _events(page, type="return")


def test_end_of_a_show_is_labelled_show_ends(page: Page):
    labels = page.locator('.timeline-event[data-type="end"] .tag').all_inner_texts()
    assert labels and set(labels) == {"Show ends"}


def test_every_chip_is_filled_with_its_dot_colour(page: Page):
    chips = page.locator(".timeline-event").evaluate_all(
        """els => els.map(e => [
            e.dataset.type,
            getComputedStyle(e.querySelector('.tag')).backgroundColor,
            getComputedStyle(e, '::after').backgroundColor,
            getComputedStyle(e.querySelector('.tag')).color,
        ])"""
    )
    assert {(kind, chip) for kind, chip, dot, _ in chips if chip != dot} == set()
    assert {text for *_, text in chips} == {"rgb(10, 11, 12)"}


def test_events_alternate_around_a_central_line_and_stack_on_mobile(page: Page):
    events = page.locator(".timeline-year").filter(has=page.get_by_role("heading", name="2009")).locator(".timeline-event")

    page.set_viewport_size({"width": 1300, "height": 900})
    first, second = events.nth(0).bounding_box(), events.nth(1).bounding_box()
    assert abs((first["x"] + first["width"]) - second["x"]) < 2, "neighbours sit on opposite sides of the line"
    assert second["y"] > first["y"], "reading order stays top to bottom"

    page.set_viewport_size({"width": 390, "height": 800})
    first, second = events.nth(0).bounding_box(), events.nth(1).bounding_box()
    assert first["x"] == second["x"]
    assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")


def test_host_changes_skip_brief_appearances(page: Page):
    assert _events(page, type="host-join", show="techsnap", host="wes") == [["techsnap", "2017-01-10"]]
    assert _events(page, type="host-leave", show="techsnap", host="allanjude") == [["techsnap", "2017-01-05"]]
    # original hosts don't "join", and hosts present at the end don't "leave"
    assert _events(page, type="host-join", show="techsnap", host="chris") == []
    assert _events(page, type="host-leave", show="techsnap", host="wes") == []
    # 3 episodes of 300
    assert _events(page, show="linux-action-news", host="drew-devore") == []
    # hidden in data/timeline.json: Michael only missed the closing announcement, which wasn't a real episode
    assert _events(page, type="host-leave", show="coder-radio", host="michael") == []
    assert len(_events(page, type="host-leave", show="coder-radio", host="wes")) == 1


def test_events_are_in_date_order_under_their_year(page: Page):
    dates = [d for _, d in _events(page)]
    assert dates and dates == sorted(dates)
    for year in page.locator(".timeline-year").all():
        heading = year.locator("h2").inner_text().strip()
        for time in year.locator("time").all():
            assert time.get_attribute("datetime").startswith(heading)


def test_curated_current_shows_and_events(page: Page):
    """
    data/timeline.json: current shows appear once they have a start date, curated events always do
    """
    for show in CURATED["current_shows"]:
        expected = [[show["slug"], show["start"]]] if show["start"] else []
        assert _events(page, type="start", show=show["slug"]) == expected
    for event in CURATED["events"]:
        selector = f'.timeline-event[data-type="{event.get("type", "note")}"][data-show="{event["show"]}"]'
        if "host" in event:
            selector += f'[data-host="{event["host"]}"]'
        row = page.locator(selector).filter(has=page.locator(f'time[datetime="{event["date"]}"]'))
        expect(row.filter(has_text=event["text"])).to_have_count(1)


def test_current_show_history(page: Page):
    assert _events(page, type="break", show="the-launch") == [["the-launch", "2024-03-05"]]
    assert _events(page, type="return", show="the-launch") == [["the-launch", "2025-02-12"]]
    # a special case: it publishes irregularly, so its long gaps aren't breaks
    assert _events(page, type="break", show="jupiter-extras") == []
    assert _events(page, type="host-join", show="the-launch", host="angela-fisher") == [["the-launch", "2025-02-12"]]
    row = page.locator('.timeline-event[data-type="host-leave"][data-show="linux-unplugged"][data-host="chzbacon"]')
    expect(row.locator('a[href="/hosts/chzbacon/"]')).to_have_text("chzbacon")
    expect(row.locator(".tag")).to_have_text("Host leaves")
    start = page.locator('.timeline-event[data-type="start"][data-show="linux-unplugged"]')
    expect(start).to_contain_text("hosted by Chris Fisher and Wes Payne")
