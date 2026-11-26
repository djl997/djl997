"""Redraw the profile cards in assets/ from live GitHub + Packagist data.

Run: GH_TOKEN=... python3 scripts/build.py   (the nightly Action does this)

The cards animate with plain CSS inside the SVG (GitHub renders SVGs as <img>,
so no JS). Every animation starts from its end state's opposite with
fill-mode "backwards", so with prefers-reduced-motion the static card is complete.
"""
import base64
import json
import os
import textwrap
import urllib.request
from html import escape
from pathlib import Path

USER = "djl997"
FEATURED = 4  # package cards in README: the most installed packages whose repo isn't archived
OUT = Path(__file__).resolve().parent.parent / "assets"
RED = "#fd0201"
MONTHS = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()

# Colours sampled from the avatar: sky #a8dffd, pale #c7ecff, navy #123461, ink #040d1c.
THEMES = {
    "light": dict(bg="#c7ecff", sq="#a8dffd", deep="#a8dffd", line="#ffffff", fg="#123461", sub="#123461",
                  heat=["#e9f6ff", "#a8dffd", "#5a9fd8", "#123461", RED]),
    "dark": dict(bg="#040d1c", sq="#123461", deep="#0b2347", line="#a8dffd", fg="#ffffff", sub="#a8dffd",
                 heat=["#0b2347", "#1d4a80", "#4f8fd0", "#a8dffd", RED],
                 head=dict(bg="#123461", sq="#1d4a80", deep="#0b2347")),  # the header stays blue in dark mode too
}

# Fonts are ASCII subsets (SIL OFL, see assets/fonts/LICENSE.md), embedded so every
# viewer sees the same type: an SVG shown as <img> can't load anything external.
B64 = {n: base64.b64encode((OUT / "fonts" / f"{n}.woff2").read_bytes()).decode() for n in ("display", "mono")}
FACES = {
    "display": "@font-face{font-family:'Bricolage Grotesque';font-weight:800;src:url(data:font/woff2;base64,%s) format('woff2')}" % B64["display"],
    "mono": "@font-face{font-family:'Geist Mono';font-weight:400 600;src:url(data:font/woff2;base64,%s) format('woff2')}" % B64["mono"],
}
CSS = """
.d{font-family:'Bricolage Grotesque',-apple-system,'Segoe UI',Helvetica,Arial,sans-serif;font-weight:800}
.m{font-family:'Geist Mono',ui-monospace,SFMono-Regular,Menlo,Consolas,monospace}
.c{transform-box:fill-box;transform-origin:center}
.up{animation:up .8s cubic-bezier(.2,.8,.2,1) backwards}
.fade{animation:fade .6s ease-out backwards}
.pop{animation:pop .5s cubic-bezier(.2,.8,.2,1) backwards}
.land{animation:land 1s cubic-bezier(.34,1.56,.64,1) backwards}
.draw{stroke-dasharray:1;animation:draw 1.4s cubic-bezier(.6,0,.2,1) backwards}
.up,.fade,.pop,.land,.draw{animation-delay:var(--o)}
@keyframes up{from{opacity:0;transform:translateY(18px)}}
@keyframes fade{from{opacity:0}}
@keyframes pop{from{opacity:0;transform:scale(.2)}}
@keyframes land{from{opacity:0;transform:translate(80px,-80px) rotate(90deg) scale(.3)}}
@keyframes draw{from{stroke-dashoffset:1}}
@keyframes rise{from{transform:translateY(150px)}}
@keyframes type{from{clip-path:inset(0 100% 0 0)}}
@keyframes blink{50%{opacity:0}}
@media (prefers-reduced-motion:reduce){*{animation:none!important}}
"""


def at(s):
    return f' style="animation-delay:calc(var(--o) + {s:.2f}s)"'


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
    installs, pkgs = {}, {}  # repo name -> total installs / package names, so a renamed package counts towards its repo
    for name in names:
        p = get(f"https://packagist.org/packages/{name}.json")["package"]
        repo = p["repository"].rstrip("/").split("/")[-1]
        installs[repo] = installs.get(repo, 0) + p["downloads"]["total"]
        pkgs.setdefault(repo, []).append(name)
    active = {r["name"] for r in repos if not r["archived"]}
    featured = sorted((r for r in installs if r in active), key=installs.get, reverse=True)[:FEATURED]
    daily = {}  # repo name -> {date: installs}
    for repo in featured:
        for name in pkgs[repo]:
            s = get(f"https://packagist.org/packages/{name}/stats/all.json?average=daily")
            for d, v in zip(s["labels"], next(iter(s["values"].values()), [])):
                daily.setdefault(repo, {})[d] = daily.get(repo, {}).get(d, 0) + v
    q = '{user(login:"%s"){contributionsCollection{contributionCalendar{totalContributions weeks{contributionDays{contributionCount date weekday}}}}}}' % USER
    cal = get("https://api.github.com/graphql", {"query": q})["data"]["user"]["contributionsCollection"]["contributionCalendar"]
    return repos, installs, featured, daily, cal


def svg(w, h, label, t, body, fonts=("display", "mono"), frame=None, offset=0):
    """frame: "fill" paints the card blue, "border" outlines it, None leaves it transparent on the page.
    offset: seconds before this card starts animating, so the page plays top to bottom.
    An <img> SVG can't know when it scrolls into view, so this cascade is the closest we get."""
    css = "".join(FACES[f] for f in fonts) + "svg{--o:%ss}" % offset + CSS
    bg = {"fill": f'<rect width="{w}" height="{h}" fill="{t["bg"]}"/>',
          "border": f'<rect x="1" y="1" width="{w - 2}" height="{h - 2}" rx="15" fill="none" stroke="{t["sq"]}" stroke-width="2"/>'}.get(frame, "")
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img" aria-label="{escape(label)}">\n'
            f'<style>{css}</style>\n'
            f'<clipPath id="c"><rect width="{w}" height="{h}" rx="16"/></clipPath>\n'
            f'<g clip-path="url(#c)">{bg}\n{body}</g></svg>\n')


def kicker(x, y, text, t):
    return (f'<g class="fade"><rect x="{x}" y="{y - 12}" width="12" height="12" fill="{RED}"/>'
            f'<text class="m" x="{x + 22}" y="{y}" font-size="15" font-weight="600" letter-spacing="3" fill="{t["sub"]}">{escape(text.upper())}</text></g>\n')


def rrect(x, y, w, h, r):
    return (f"M{x + r},{y}H{x + w - r}A{r},{r} 0 0 1 {x + w},{y + r}V{y + h - r}A{r},{r} 0 0 1 {x + w - r},{y + h}"
            f"H{x + r}A{r},{r} 0 0 1 {x},{y + h - r}V{y + r}A{r},{r} 0 0 1 {x + r},{y}Z")


def header_card(t):
    t = {**t, **t.get("head", {})}
    x_logo = "M18.244 2.25h3.308l-7.227 8.26 8.502 11.24H16.17l-5.214-6.817L4.99 21.75H1.68l7.73-8.835L1.254 2.25H8.08l4.713 6.231zm-1.161 17.52h1.833L7.084 4.126H5.117z"
    body = (
        # the avatar's squares drop into place; the red one lands last
        f'<rect class="up" x="760" y="-50" width="250" height="250" rx="8" fill="{t["sq"]}"{at(.1)}/>'
        f'<rect class="up" x="930" y="130" width="230" height="230" rx="8" fill="{t["deep"]}"{at(.25)}/>'
        f'<path class="draw" pathLength="1" d="{rrect(830, 140, 150, 150, 8)}" fill="none" stroke="{t["line"]}" stroke-width="6"{at(.45)}/>'
        f'<rect class="c land" x="1000" y="36" width="120" height="120" rx="6" fill="{RED}"{at(.9)}/>\n'
        + kicker(72, 64, "Dirk Jan · Netherlands", t)
        + '<clipPath id="n"><rect x="0" y="80" width="760" height="160"/></clipPath>'
        f'<g clip-path="url(#n)"><text class="d" x="62" y="196" font-size="148" letter-spacing="-5" fill="{t["fg"]}" '
        f'style="animation:rise 1s cubic-bezier(.2,.8,.2,1) calc(var(--o) + .15s) backwards">djl997</text></g>\n'
        f'<text class="m up" x="72" y="262" font-size="19" fill="{t["sub"]}"{at(.5)}>Design-minded developer with an AI-powered workflow</text>\n'
        f'<g class="up"{at(.65)}><rect x="72" y="288" width="152" height="44" rx="22" fill="{t["sub"]}"/>'
        f'<path transform="translate(92 299) scale(0.92)" fill="{t["bg"]}" d="{x_logo}"/>'
        f'<text class="m" x="124" y="317" font-size="18" font-weight="600" fill="{t["bg"]}">@djl997</text></g>\n'
    )
    return svg(1200, 362, "djl997 - design-minded developer with an AI-powered workflow", t, body, frame="fill")


def whoami_card(t):
    rows = [
        ("name", "Dirk Jan, design-minded developer, Netherlands"),
        ("builds", "Laravel packages, Filament panels and Livewire apps"),
        ("stack", "Laravel · Filament · Livewire · Tailwind CSS · daisyUI"),
        ("flow", "AI-powered, with Claude Code in the loop"),
    ]
    # a 3x3 grid of squares on the right, one of them red, popping in on a diagonal
    body = "".join(
        f'<rect class="c pop" x="{1034 + c * 46}" y="{96 + r * 46}" width="38" height="38" rx="5" '
        f'fill="{RED if (r, c) == (0, 2) else t["sq"]}" opacity="{1 if (r, c) == (0, 2) or (r + c) % 2 == 0 else .55}"{at(.2 + (r + c) * .08)}/>'
        for r in range(3) for c in range(3))
    # type the command, print the output, leave a blinking red cursor
    body += (f'\n<text class="m" x="56" y="72" font-size="24" font-weight="600" fill="{RED}">$</text>'
             f'<text class="m" x="86" y="72" font-size="24" font-weight="600" fill="{t["fg"]}" '
             f'style="animation:type .6s steps(6,end) calc(var(--o) + .35s) backwards">whoami</text>\n')
    for i, (k, v) in enumerate(rows):
        y = 126 + i * 40
        body += (f'<g class="fade"{at(1.1 + i * .12)}><text class="m" x="56" y="{y}" font-size="19" fill="{t["sub"]}" opacity="0.7">{k}</text>'
                 f'<text class="m" x="190" y="{y}" font-size="19" fill="{t["fg"]}">{escape(v)}</text></g>\n')
    body += (f'<g class="fade"{at(1.75)}><text class="m" x="56" y="296" font-size="24" font-weight="600" fill="{RED}">$</text>'
             f'<rect x="86" y="276" width="13" height="25" fill="{RED}" style="animation:blink 1.1s steps(1) calc(var(--o) + 2.2s) infinite"/></g>\n')
    return svg(1200, 330, "whoami: " + "; ".join(f"{k}: {v}" for k, v in rows), t, body, fonts=("mono",), offset=.6)


def streaks(days):
    """(longest, current) runs of days with contributions; today may still be empty."""
    longest = run = 0
    for c in days:
        run = run + 1 if c else 0
        longest = max(longest, run)
    tail = days[:-1] if days and not days[-1] else days
    current = 0
    for c in reversed(tail):
        if not c:
            break
        current += 1
    return longest, current


def stats_card(t, stats, weeks):
    body = kicker(56, 64, "On GitHub & Packagist", t)
    for i, (value, label) in enumerate(stats):
        x = 56 + i * 280
        body += (f'<g class="up"{at(.1 + i * .08)}><text class="d" x="{x - 3}" y="146" font-size="72" letter-spacing="-1" fill="{t["fg"]}">{value:,}</text>'
                 f'<text class="m" x="{x}" y="178" font-size="15" fill="{t["sub"]}">{escape(label)}</text></g>\n')
    weeks = weeks[-53:]
    days = [d for w in weeks for d in w]
    counts = sorted(d["contributionCount"] for d in days if d["contributionCount"])
    # ponytail: quartile buckets like GitHub's own graph; the busiest days get the avatar red
    cuts = [counts[int(len(counts) * q)] for q in (0.25, 0.5, 0.9)] if counts else [1, 1, 1]
    pitch, x0, y0 = 1092 / 53, 56, 244
    last_month = None
    for wi, week in enumerate(weeks):
        month = int(week[0]["date"][5:7])
        if month != last_month and wi < 51:  # label a column where a new month starts
            if last_month is not None or week[0]["date"][8:] <= "07":
                body += f'<text class="m fade" x="{x0 + wi * pitch:.1f}" y="230" font-size="13" fill="{t["sub"]}" opacity="0.7"{at(.4)}>{MONTHS[month - 1]}</text>'
            last_month = month
        for d in week:
            c = d["contributionCount"]
            lvl = 0 if not c else 1 + sum(c > cut for cut in cuts)
            body += (f'<rect class="c pop" x="{x0 + wi * pitch:.1f}" y="{y0 + d["weekday"] * pitch:.1f}" width="16.6" height="16.6" rx="3" '
                     f'fill="{t["heat"][lvl]}"{at(.45 + (wi + d["weekday"]) * .014)}/>')
    longest, current = streaks([d["contributionCount"] for d in days])
    body += (f'\n<g class="fade"{at(1.4)}><text class="m" x="56" y="424" font-size="14" fill="{t["sub"]}">'
             f'longest streak <tspan fill="{t["fg"]}" font-weight="600">{longest} days</tspan>  ·  '
             f'current <tspan fill="{t["fg"]}" font-weight="600">{current} days</tspan></text>'
             f'<text class="m" x="998" y="424" font-size="14" fill="{t["sub"]}" text-anchor="end">less</text>'
             + "".join(f'<rect x="{1008 + i * 18}" y="411" width="14" height="14" rx="3" fill="{c}"/>' for i, c in enumerate(t["heat"]))
             + f'<text class="m" x="1144" y="424" font-size="14" fill="{t["sub"]}" text-anchor="end">more</text></g>\n')
    label = "On GitHub and Packagist: " + ", ".join(f"{v:,} {l}" for v, l in stats) + f"; longest streak {longest} days, current streak {current} days"
    return svg(1200, 456, label, t, body, offset=1.1)


def package_card(t, repo, installs, daily, offset):
    desc = (repo["description"] or "").replace("`", "")
    lines = textwrap.wrap(desc, 52, max_lines=2, placeholder="…")
    meta = f'★ {repo["stargazers_count"]}  ·  {installs:,} installs  ·  {repo["language"] or "PHP"}'
    body = f'<text class="d up" x="34" y="62" font-size="31" letter-spacing="-.5" fill="{t["fg"]}">{escape(repo["name"])}</text>\n'
    for i, line in enumerate(lines):
        body += f'<text class="m up" x="36" y="{98 + i * 25}" font-size="15" fill="{t["sub"]}"{at(.1)}>{escape(line)}</text>\n'
    days = sorted(daily.items())
    if days:
        # cumulative installs since the first release; the red square is today's total
        total, cum = 0, []
        for _, v in days:
            total += v
            cum.append(total)
        cum = cum[::max(1, len(cum) // 120)] + cum[-1:]
        x0, x1, top, base = 36, 556, 150, 208
        pts = [(x0 + (x1 - x0) * i / (len(cum) - 1 or 1), base - (base - top) * v / (cum[-1] or 1)) for i, v in enumerate(cum)]
        line = "M" + " L".join(f"{x:.1f},{y:.1f}" for x, y in pts)
        ex, ey = pts[-1]
        body += (f'<path class="fade" d="{line} L{x1},{base} L{x0},{base} Z" fill="{t["sq"]}"{at(.7)}/>'
                 f'<path class="draw" pathLength="1" d="{line}" fill="none" stroke="{t["fg"]}" stroke-width="2.5" stroke-linejoin="round"{at(.3)}/>'
                 f'<rect class="c pop" x="{ex - 6:.1f}" y="{ey - 6:.1f}" width="12" height="12" rx="2" fill="{RED}"{at(1.6)}/>\n'
                 f'<text class="m fade" x="564" y="246" font-size="13" fill="{t["sub"]}" opacity="0.7" text-anchor="end"{at(.4)}>'
                 f'since {MONTHS[int(days[0][0][5:7]) - 1]} {days[0][0][:4]}</text>\n')
    body += f'<text class="m fade" x="36" y="246" font-size="15" font-weight="600" fill="{t["fg"]}"{at(.4)}>{escape(meta)}</text>\n'
    return svg(600, 274, f'{repo["name"]}: {desc} {meta}', t, body, frame="border", offset=offset)


def write_block(marker, lines):
    """Replace the block between the <!-- marker:start/end --> comments in README.md."""
    readme = OUT.parent / "README.md"
    text = readme.read_text()
    start, end = f"<!-- {marker}:start -->", f"<!-- {marker}:end -->"
    if start not in text or end not in text:
        raise SystemExit(f"README.md is missing the {start} / {end} markers")
    head, rest = text.split(start, 1)
    readme.write_text(head + start + "\n" + "\n".join(lines) + "\n" + end + rest.split(end, 1)[1])


def latest_lines(repos, n=5):
    latest = sorted((r for r in repos if r["name"] != USER and not r["archived"]), key=lambda r: r["created_at"], reverse=True)[:n]
    return [f'- **[{r["name"]}]({r["html_url"]})**'
            + (f' · {r["description"].strip()}' if r["description"] else "")
            + f' · ★ {r["stargazers_count"]} · created {r["created_at"][:10]}'
            for r in latest]


def package_lines(featured, by_name):
    lines = ['<p align="center">']
    for name in featured:
        alt = escape(f'{name}: {(by_name[name]["description"] or "").replace("`", "").rstrip(".")}, with a chart of installs over time')
        lines.append(f'<a href="{by_name[name]["html_url"]}"><picture><source media="(prefers-color-scheme: dark)" srcset="assets/pkg-{name}-dark.svg">'
                     f'<img src="assets/pkg-{name}-light.svg" width="49%" alt="{alt}"></picture></a>')
    return lines + ["</p>"]


def main():
    assert streaks([1, 1, 0, 1, 1, 1, 0]) == (3, 3) and streaks([0, 1, 1]) == (2, 2) and streaks([]) == (0, 0)
    repos, installs, featured, daily, cal = fetch()
    by_name = {r["name"]: r for r in repos}
    write_block("latest-repos", latest_lines(repos))
    write_block("packages", package_lines(featured, by_name))
    for old in OUT.glob("pkg-*.svg"):  # cards of packages that dropped out (archived, overtaken)
        if old.stem.rsplit("-", 1)[0][4:] not in featured:
            old.unlink()
    stats = [
        (cal["totalContributions"], "contributions last year"),
        (sum(installs.values()), "Packagist installs"),
        (sum(r["stargazers_count"] for r in repos), "stars earned"),
        (len(installs), "open-source packages"),
    ]
    for mode, t in THEMES.items():
        (OUT / f"header-{mode}.svg").write_text(header_card(t))
        (OUT / f"stats-{mode}.svg").write_text(stats_card(t, stats, [w["contributionDays"] for w in cal["weeks"]]))
        (OUT / f"whoami-{mode}.svg").write_text(whoami_card(t))
        for i, name in enumerate(featured):
            (OUT / f"pkg-{name}-{mode}.svg").write_text(package_card(t, by_name[name], installs.get(name, 0), daily.get(name, {}), 1.7 + i * .15))


if __name__ == "__main__":
    main()
