# archive.jupiterbroadcasting.com

Every episode of the retired Jupiter Broadcasting shows (`active = false`): Linux Action Show, TechSNAP, BSD Now,
Coder Radio, Linux Action News, Self-Hosted, Unfilter, and 21 more. Current shows live in
[jupiterbroadcasting.com](https://github.com/goodwinlabs/jupiterbroadcasting.com), which 301s every old
`/show/<retired-show>/…` URL here.

> Proof of concept in the `goodwinlabs` forks. Upstream, replace `goodwinlabs` with `JupiterBroadcasting` in `go.mod`,
> `config.toml` and the workflows.

## How it's put together

| Piece | Where it comes from |
|---|---|
| Layouts, CSS/JS, fonts, favicons, logos | [jb-hugo-theme](https://github.com/goodwinlabs/jb-hugo-theme), a Hugo Module (pinned in `go.mod`) |
| Shows, episodes, show art, sponsors they mention | This repo (`content/show/`, `static/images/shows/`, `content/sponsors/`) |
| People pages and avatars | This repo (`content/people/`, `static/images/{people,hosts,guests}`), copied from the main site |

Differences from the main site are params in `config.toml`: `shows_active = false` (home slider and `/show/` list
retired shows), `support_url` (Support button goes to the main site's membership page) and `home_subtitle`.
The nav links back to the main site for current shows, live and membership.

## Timeline

`/timeline/` works out each archive show's first and last episode, breaks (60+ days between consecutively numbered
episodes) and host changes (hosts with 10+ episodes, or half of a show shorter than 20) from the episodes.

Each archive show page shows the same events for that show, under "Show history". This needs a jb-hugo-theme whose
show page calls `partial "show/history.html"`; with an older theme the section is left out and
`test/e2e/test_show_history.py` fails.

Everything else goes in `data/timeline.json`:

```json
{
  "current_shows": [
    { "slug": "linux-unplugged", "title": "LINUX Unplugged", "start": "YYYY-MM-DD" }
  ],
  "moved_shows": [{ "show": "<archive slug>", "url": "https://…" }],
  "events": [
    { "date": "YYYY-MM-DD", "show": "<slug>", "text": "What changed" }
  ]
}
```

- `current_shows`: shows still on the main site. `slug` is the show's folder name there. A blank `start` hides the
  start event. Optional `hosts` lists the original hosts by username.
- `events`: anything the archive's episodes can't show, such as renames, spin-offs, the reason a show ended, or current
  show history. `show` is an archive or current-show slug. `type` is `note` (default), `break`, `return`,
  `host-join` or `host-leave` (a break needs two entries: `break` and `return`); add `host` (username) to link a person. An unknown slug or type, or a bad date, fails the build.
- `moved_shows`: archive shows that carried on outside Jupiter Broadcasting. Their last episode is marked "Left JB".
  `url` (optional) links to the show's website. For a show that came back and has since stopped, add `until`, the date
  of its last episode elsewhere.
- `hidden_host_leaves`: `"<show>/<username>"` entries that hide a derived "Host leaves" event. Coder Radio's last
  archived episode wasn't a real episode, so Michael didn't leave before the end.
- Current show events are a snapshot of the main-site episodes (through November 2026) and don't update themselves.
- Jupiter EXTRAS is a special case: it publishes irregularly, so it gets no breaks.

## Development

Requires Docker. Hugo fetches the modules on first run (Go is in the Hugo image).

    make dev          # serve with the theme pinned in go.mod
    make dev-theme    # serve against ../jb-hugo-theme with live reload (THEME_DIR to override)

Clone the theme next to this repo for `make dev-theme`:

```text
jb-hugo-theme/
jupiterbroadcasting.com/
archive.jupiterbroadcasting.com/
```

## Tests

    make dev-tests    # terminal 1: serve with every page pre-rendered
    make tests        # terminal 2

CI (`.github/workflows/e2e.yml`) runs the suite against the production nginx container.

## Updates and releases

- All PRs merge into `develop`; Render builds previews. Production ships from `main` through a `develop → main`
  release PR.
- `.github/workflows/theme-bump.yml` pins the newest theme `develop` commit and opens a PR into
  `develop`: on `repository_dispatch` from the theme repo, hourly, or by hand.
- The theme pin in a release is the exact commit previewed on `develop`.
