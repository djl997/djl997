"""Redraw the profile cards in assets/ from live GitHub + Packagist data.

Run: GH_TOKEN=... python3 scripts/build.py   (the nightly Action does this)
"""
import json
import os
import textwrap
import urllib.request
from html import escape
from pathlib import Path

USER = "djl997"
FEATURED = [  # order shown in README, keep in sync with the cards there
    "blade-shortcuts",
    "laravel-search-query-builder",
    "laravel-actor-is-active",
    "laravel-maintenance-scheduler",
]
OUT = Path(__file__).resolve().parent.parent / "assets"
SANS = "-apple-system, BlinkMacSystemFont, 'Segoe UI', Helvetica, Arial, sans-serif"
MONO = "ui-monospace, SFMono-Regular, Menlo, Consolas, monospace"
RED = "#fd0201"

# Colours sampled from the avatar: sky #a8dffd, pale #c7ecff, navy #123461, ink #040d1c.
THEMES = {
    "light": dict(bg="#c7ecff", sq="#a8dffd", line="#ffffff", fg="#123461", sub="#123461",
                  heat=["#e9f6ff", "#a8dffd", "#5a9fd8", "#123461", RED]),
    "dark": dict(bg="#040d1c", sq="#123461", line="#a8dffd", fg="#ffffff", sub="#a8dffd",
                 heat=["#0b2347", "#1d4a80", "#4f8fd0", "#a8dffd", RED]),
}


def get(url, data=None):
    headers = {"User-Agent": "profile-cards"}
    token = os.environ.get("GH_TOKEN") or os.environ.get("GITHUB_TOKEN")
    if token and "api.github.com" in url:
        headers["Authorization"] = f"Bearer {token}"
    body = json.dumps(data).encode() if data else None
    with urllib.request.urlopen(urllib.request.Request(url, body, headers), timeout=30) as r:
        return json.load(r)


def fetch():
    repos = [r for r in get(f"https://api.github.com/users/{USER}/repos?per_page=100") if not r["fork"]]
    names = get(f"https://packagist.org/packages/list.json?vendor={USER}")["packageNames"]
    installs = {}  # repo name -> installs, so a renamed package counts towards its repo
    for name in names:
        p = get(f"https://packagist.org/packages/{name}.json")["package"]
        repo = p["repository"].rstrip("/").split("/")[-1]
        installs[repo] = installs.get(repo, 0) + p["downloads"]["total"]
    q = '{user(login:"%s"){contributionsCollection{contributionCalendar{totalContributions weeks{contributionDays{contributionCount}}}}}}' % USER
    cal = get("https://api.github.com/graphql", {"query": q})["data"]["user"]["contributionsCollection"]["contributionCalendar"]
    return repos, installs, cal


def svg(w, h, label, t, body):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img" aria-label="{escape(label)}">\n'
            f'<clipPath id="c"><rect width="{w}" height="{h}" rx="16"/></clipPath>\n'
            f'<g clip-path="url(#c)"><rect width="{w}" height="{h}" fill="{t["bg"]}"/>\n{body}</g></svg>\n')


def kicker(x, y, text, t):
    return (f'<rect x="{x}" y="{y - 12}" width="12" height="12" fill="{RED}"/>'
            f'<text x="{x + 22}" y="{y}" font-family="{SANS}" font-size="16" font-weight="700" letter-spacing="2" fill="{t["sub"]}">{escape(text.upper())}</text>\n')


def stats_card(t, stats, weeks):
    body = kicker(56, 56, "On GitHub & Packagist", t)
    for i, (value, label) in enumerate(stats):
        x = 56 + i * 280
        body += (f'<text x="{x}" y="122" font-family="{SANS}" font-size="52" font-weight="800" letter-spacing="-1" fill="{t["fg"]}">{value:,}</text>'
                 f'<text x="{x + 2}" y="152" font-family="{SANS}" font-size="18" fill="{t["sub"]}">{escape(label)}</text>\n')
    counts = sorted(c for w in weeks for c in w if c)
    # ponytail: quartile buckets like GitHub's own graph; the busiest days get the avatar red
    cuts = [counts[int(len(counts) * q)] for q in (0.25, 0.5, 0.9)] if counts else [1, 1, 1]
    for wi, week in enumerate(weeks[-53:]):
        for di, c in enumerate(week):
            lvl = 0 if not c else 1 + sum(c > cut for cut in cuts)
            body += f'<rect x="{56 + wi * 20.8:.1f}" y="{190 + di * 20.8:.1f}" width="16" height="16" rx="3" fill="{t["heat"][lvl]}"/>'
    return svg(1200, 360, "On GitHub and Packagist: " + ", ".join(f"{v:,} {l}" for v, l in stats), t, body + "\n")


def whoami_card(t):
    rows = [
        ("name", "Dirk Jan, design-minded developer, Netherlands"),
        ("builds", "Laravel packages, Filament panels and Livewire apps"),
        ("stack", "Laravel · Filament · Livewire · Tailwind CSS · daisyUI"),
        ("flow", "AI-powered, with Claude Code in the loop"),
    ]
    body = (f'<rect x="1040" y="-40" width="200" height="200" rx="8" fill="{t["sq"]}"/>'
            f'<rect x="1080" y="150" width="80" height="80" rx="6" fill="{RED}"/>\n'
            f'<text x="56" y="70" font-family="{MONO}" font-size="24" font-weight="700" fill="{t["fg"]}"><tspan fill="{RED}">$</tspan> whoami</text>\n')
    for i, (k, v) in enumerate(rows):
        y = 122 + i * 40
        body += (f'<text x="56" y="{y}" font-family="{MONO}" font-size="20" fill="{t["sub"]}" opacity="0.75">{k}</text>'
                 f'<text x="180" y="{y}" font-family="{MONO}" font-size="20" fill="{t["fg"]}">{escape(v)}</text>\n')
    return svg(1200, 300, "whoami: " + "; ".join(f"{k}: {v}" for k, v in rows), t, body)


def package_card(t, repo, installs):
    desc = (repo["description"] or "").replace("`", "")
    lines = textwrap.wrap(desc, 46, max_lines=2, placeholder="…")
    meta = f'★ {repo["stargazers_count"]}  ·  {installs:,} installs  ·  {repo["language"] or "PHP"}'
    body = (f'<rect x="500" y="-30" width="120" height="120" rx="8" fill="{t["sq"]}"/>'
            f'<rect x="540" y="28" width="36" height="36" rx="4" fill="{RED}"/>\n'
            f'<text x="36" y="66" font-family="{SANS}" font-size="28" font-weight="800" fill="{t["fg"]}">{escape(repo["name"])}</text>\n')
    for i, line in enumerate(lines):
        body += f'<text x="36" y="{108 + i * 28}" font-family="{SANS}" font-size="19" fill="{t["sub"]}">{escape(line)}</text>\n'
    body += f'<text x="36" y="196" font-family="{SANS}" font-size="17" font-weight="600" fill="{t["fg"]}">{escape(meta)}</text>\n'
    return svg(600, 230, f'{repo["name"]}: {desc} {meta}', t, body)


def write_latest(repos, n=5):
    """Replace the block between the latest-repos markers in README.md."""
    latest = sorted((r for r in repos if r["name"] != USER), key=lambda r: r["created_at"], reverse=True)[:n]
    lines = [f'- **[{r["name"]}]({r["html_url"]})**'
             + (f' · {r["description"].strip()}' if r["description"] else "")
             + f' · ★ {r["stargazers_count"]} · created {r["created_at"][:10]}'
             for r in latest]
    readme = OUT.parent / "README.md"
    text = readme.read_text()
    start, end = "<!-- latest-repos:start -->", "<!-- latest-repos:end -->"
    if start not in text or end not in text:
        raise SystemExit(f"README.md is missing the {start} / {end} markers")
    head, rest = text.split(start, 1)
    readme.write_text(head + start + "\n" + "\n".join(lines) + "\n" + end + rest.split(end, 1)[1])


def main():
    repos, installs, cal = fetch()
    write_latest(repos)
    by_name = {r["name"]: r for r in repos}
    weeks = [[d["contributionCount"] for d in w["contributionDays"]] for w in cal["weeks"]]
    stats = [
        (cal["totalContributions"], "contributions last year"),
        (sum(installs.values()), "Packagist installs"),
        (sum(r["stargazers_count"] for r in repos), "stars earned"),
        (len(installs), "open-source packages"),
    ]
    for mode, t in THEMES.items():
        (OUT / f"stats-{mode}.svg").write_text(stats_card(t, stats, weeks))
        (OUT / f"whoami-{mode}.svg").write_text(whoami_card(t))
        for name in FEATURED:
            (OUT / f"pkg-{name}-{mode}.svg").write_text(package_card(t, by_name[name], installs.get(name, 0)))


if __name__ == "__main__":
    main()
