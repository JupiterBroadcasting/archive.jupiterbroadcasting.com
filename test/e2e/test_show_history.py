"""
Needs a jb-hugo-theme that calls partial "show/history.html" from the show page layout.
"""
from collections import Counter

from pytest import mark
from playwright.sync_api import Page, Playwright, expect

from test_timeline import SHOWS

pytestmark = mark.only_browser("chromium")


def _entries(page: Page, selector: str) -> list[tuple]:
    """
    (date, type, host) of each matched event; a history event takes its date from its point
    """
    return [
        tuple(entry)
        for entry in page.locator(selector).evaluate_all(
            """els => els.map(e => [
                (e.querySelector('time') || e.closest('.show-history-point').querySelector('time')).getAttribute('datetime'),
                e.dataset.type,
                e.dataset.host || '',
            ])"""
        )
    ]


def _boxes(page: Page) -> list[dict]:
    return [point.bounding_box() for point in page.locator(".show-history-point").all()]


def _no_page_overflow(page: Page) -> bool:
    return page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")


def test_every_show_page_has_the_same_events_as_the_timeline(page: Page):
    page.goto("/timeline/")
    expected = {slug: _entries(page, f'.timeline-event[data-show="{slug}"]') for slug in SHOWS}
    for slug in SHOWS:
        page.goto(f"/show/{slug}/")
        assert Counter(_entries(page, ".show-history-event")) == Counter(expected[slug]), slug
        points = page.locator(".show-history-point time").evaluate_all("els => els.map(e => e.getAttribute('datetime'))")
        assert points == sorted({date for date, *_ in expected[slug]}), f"{slug}: one point per date, oldest first"


def test_same_day_events_share_one_point_with_the_most_significant_dot(page: Page):
    page.goto("/show/coder-radio/")
    first = page.locator(".show-history-point").first
    expect(first).to_have_attribute("data-type", "start")
    expect(first.locator("time")).to_have_text("Jun 9, 2012")
    last = page.locator(".show-history-point").last
    expect(last).to_have_attribute("data-type", "moved")
    expect(last.locator('a[href="https://coder.show"]')).to_have_text("show website")

    page.goto("/show/user-error/")
    counts = page.locator(".show-history-point").evaluate_all(
        "els => els.map(e => e.querySelectorAll('.show-history-event').length)"
    )
    assert max(counts) > 1


def test_history_sits_between_the_hosts_and_the_episodes(page: Page):
    page.goto("/show/coder-radio/")
    expect(page.get_by_role("heading", name="Show history")).to_be_visible()
    hosts = page.locator(".host-list").bounding_box()
    history = page.locator(".show-history").bounding_box()
    episodes = page.locator(".episode-list").bounding_box()
    assert hosts["y"] + hosts["height"] <= history["y"]
    assert history["y"] + history["height"] <= episodes["y"]
    expect(page.locator("[data-pagefind-body] .show-history")).to_have_count(0)


def test_history_stays_on_later_episode_pages(page: Page):
    page.goto("/show/linux-action-show/page/2/")
    expect(page.locator(".show-history")).to_have_count(1)


@mark.parametrize("url", ["/show/", "/show/coder-radio/guests/"])
def test_no_history_outside_a_show_page(page: Page, url: str):
    page.goto(url)
    expect(page.locator(".show-history")).to_have_count(0)


def test_long_history_scrolls_inside_itself_on_desktop(page: Page):
    page.set_viewport_size({"width": 1300, "height": 900})
    page.goto("/show/linux-action-show/")
    first, second, *_ = _boxes(page)
    assert second["x"] > first["x"] and second["y"] == first["y"]
    scroller = page.get_by_role("region", name="Show history")
    expect(scroller).to_have_attribute("tabindex", "0")
    assert scroller.evaluate("e => e.scrollWidth > e.clientWidth")
    assert _no_page_overflow(page)


def test_scrollbar_is_a_slim_styled_bar(playwright: Playwright, base_url: str):
    # Playwright hides scrollbars by default, which would leave nothing to measure
    browser = playwright.chromium.launch(ignore_default_args=["--hide-scrollbars"])
    page = browser.new_page(base_url=base_url, viewport={"width": 1300, "height": 900})
    page.goto("/show/linux-action-show/")
    assert page.locator(".show-history-scroll").evaluate("e => e.offsetHeight - e.clientHeight") == 8
    browser.close()

    # Firefox has no ::-webkit-scrollbar, so it needs the standard properties
    browser = playwright.firefox.launch()
    page = browser.new_page(base_url=base_url)
    page.goto("/show/linux-action-show/")
    # headless Firefox reports scrollbar-width "none" for everything, so only the colour can be checked
    colour = page.locator(".show-history-scroll").evaluate("e => getComputedStyle(e).scrollbarColor")
    assert colour.startswith("rgb(86, 97, 116)")
    browser.close()


def test_short_history_is_one_row_that_fits(page: Page):
    page.set_viewport_size({"width": 1300, "height": 900})
    page.goto("/show/howto-linux/")
    first, second = _boxes(page)
    assert second["x"] > first["x"] and second["y"] == first["y"]
    assert page.locator(".show-history-scroll").evaluate("e => e.scrollWidth <= e.clientWidth")


def test_history_stacks_on_mobile(page: Page):
    page.set_viewport_size({"width": 390, "height": 800})
    page.goto("/show/linux-action-show/")
    boxes = _boxes(page)
    assert len({box["x"] for box in boxes}) == 1
    assert [box["y"] for box in boxes] == sorted(box["y"] for box in boxes)
    assert _no_page_overflow(page)


def test_chips_use_the_timeline_colours(page: Page):
    script = """els => els.map(e => [e.dataset.type, getComputedStyle(e.querySelector('.tag')).backgroundColor])"""
    page.goto("/timeline/")
    expected = dict(page.locator(".timeline-event").evaluate_all(script))
    page.goto("/show/coder-radio/")
    actual = page.locator(".show-history-event").evaluate_all(script)
    assert actual and all(expected[kind] == colour for kind, colour in actual)
    dots = page.locator(".show-history-point").evaluate_all(
        "els => els.map(e => [e.dataset.type, getComputedStyle(e, '::after').backgroundColor])"
    )
    assert all(expected[kind] == colour for kind, colour in dots)
