import re
import tomllib
import xml.etree.ElementTree as ET
from pathlib import Path
from urllib.parse import urljoin

from playwright.sync_api import APIRequestContext

from episode_data import CONTENT_SHOW

REPO = Path(__file__).parents[2]
SHOWS = sorted(d.name for d in CONTENT_SHOW.iterdir() if (d / "_index.md").exists())


def _text(api: APIRequestContext, path: str) -> str:
    response = api.get(path)
    assert response.status == 200, f"{path} returned {response.status}"
    return response.text()


def test_show_links_resolve(api_request_context: APIRequestContext):
    """
    A show's link icons never point at a page the archive doesn't have (e.g. the main site's /membership)
    """
    broken = []
    for show in SHOWS:
        front_matter = tomllib.loads((CONTENT_SHOW / show / "_index.md").read_text().split("+++")[1])
        for name, link in front_matter.get("links", {}).items():
            url = link.get("url", "")
            if url.startswith("/") and api_request_context.get(url).status != 200:
                broken.append(f"{show}.{name}: {url}")
    assert not broken, broken


def test_episode_link_without_scheme(api_request_context: APIRequestContext):
    hrefs = re.findall(r'href="?([^" >]*view-source-code\.com[^" >]*)', _text(api_request_context, "/show/coder-radio/25/"))
    assert hrefs and all(h.startswith("http") for h in hrefs), hrefs


def test_directory_redirect_is_relative(api_request_context: APIRequestContext):
    """
    An absolute Location would send visitors to http:// behind a TLS proxy
    """
    response = api_request_context.get("/show/coder-radio", max_redirects=0)
    assert response.status == 301
    location = response.headers["location"]
    assert "//" not in location, location
    assert urljoin("/show/coder-radio", location) == "/show/coder-radio/"


def test_robots_txt(api_request_context: APIRequestContext):
    lines = _text(api_request_context, "/robots.txt").splitlines()
    assert "User-agent: *" in lines
    assert "Disallow: /" not in lines
    assert any(re.match(r"Sitemap: \S*/sitemap\.xml$", line) for line in lines), lines


def test_render_deploys_are_not_indexed():
    """
    Render only serves develop and PR previews; production is the nginx image
    """
    render = (REPO / "render.yaml").read_text()
    assert re.search(r"headers:\n\s+- path: /\*\n\s+name: X-Robots-Tag\n\s+value: noindex\n", render)


def test_llms_txt_describes_the_archive(api_request_context: APIRequestContext):
    text = _text(api_request_context, "/llms.txt")
    assert text.startswith("# Jupiter Broadcasting Archive\n")
    assert "linux-unplugged" not in text, "LINUX Unplugged isn't in the archive"
    assert "no longer in the site navigation" not in text

    links = re.findall(r"\]\(([^)]+)\)", text)
    paths = {re.sub(r"^https?://[^/]+", "", link) for link in links if "feeds." not in link and "/rss" not in link}
    missing = [s for s in SHOWS if f"/show/{s}/llms.txt" not in paths]
    assert not missing, f"shows missing from llms.txt: {missing}"
    local = [p for p in paths if p.startswith("/")]
    broken = [p for p in local if api_request_context.get(p).status != 200]
    assert not broken, broken


def test_home_feed_is_limited(api_request_context: APIRequestContext):
    items = ET.fromstring(_text(api_request_context, "/index.xml")).findall("channel/item")
    assert 0 < len(items) <= 100, f"{len(items)} items"


def test_removed_links_stay_restored():
    """
    Links are never removed: a dead one gets a web.archive.org copy, or stays as it was
    """
    expected = {
        "coder-radio/0021.md": "[Surface released](https://web.archive.org/web/",
        "rover-log/0001.md": "http://bit.ly/jbroadtrip",
        "bsd-now/0331.md": "bsd-0331.mp4",
        "linux-action-show/0095.md": "http://blip.tv/file/get/Jupiterbroadcasting-RETROASUSNukesNetbookLinuxS10e05791.mp4",
        "unfilter/0059.md": 'http://www.youtube.com/watch?v=9Gla0kEKhp8',
    }
    missing = [f for f, link in expected.items() if link not in (CONTENT_SHOW / f).read_text()]
    assert not missing, missing


def test_docker_build_ignores_local_hugo_output():
    """
    Hugo doesn't empty public/, so a local one would put stale pages in the production image
    """
    ignored = (REPO / ".dockerignore").read_text().splitlines() if (REPO / ".dockerignore").exists() else []
    assert {"public", "resources/_gen"} <= set(ignored)
