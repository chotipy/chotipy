"""Make the profile README cards: stats, top languages, streak and activity graph.

Runs inside GitHub Actions (standard library only). Needs GITHUB_TOKEN and GH_USER
in the environment. Writes profile/stats.svg, profile/top-langs.svg,
profile/streak.svg and profile/activity.svg.
The stats, languages and streak cards have no background: hot pink accents and grey
text, readable on GitHub's light and dark themes.
A token that belongs to the user also counts their private repositories' languages;
the default Actions token sees public repositories only.
Run locally with --demo to draw the cards from made-up numbers.
"""
import datetime as dt
import json
import os
import random
import sys
import urllib.request
from pathlib import Path

OUT = Path("profile")
PINK, HOT, PALE, BG, PLUM, ORANGE, SOFT = "#FF6FAE", "#E8508E", "#FFF5F9", "#FFF0F6", "#6B3A5B", "#FF9F43", "#FFC9DE"
FONT = "'Nunito', 'Quicksand', 'Segoe UI', Ubuntu, Arial, sans-serif"
GREY = "#808080"  # mid grey: readable on white and on GitHub's dark background
PINKS = ["#E8508E", "#EE77A8", "#F39BC0", "#F7BCD5", "#C23A73", "#9E2E5E"]

PROFILE_QUERY = """query($login: String!) {
  user(login: $login) {
    pullRequests { totalCount }
    issues { totalCount }
    repositoriesContributedTo(first: 1, contributionTypes: [COMMIT, PULL_REQUEST, ISSUE, REPOSITORY]) { totalCount }
    contributionsCollection { totalCommitContributions }
    repositories(ownerAffiliations: OWNER, isFork: false, first: 100) {
      nodes { stargazerCount languages(first: 10) { edges { size node { name } } } }
    }
  }
}"""
HIDDEN_LANGS = {"Jupyter Notebook"}  # notebook outputs swamp every other language by size

QUERY = """query($login: String!, $from: DateTime!, $to: DateTime!) {
  user(login: $login) {
    createdAt
    contributionsCollection(from: $from, to: $to) {
      contributionCalendar { weeks { contributionDays { date contributionCount } } }
    }
  }
}"""


def gql(token, variables, query=QUERY):
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=json.dumps({"query": query, "variables": variables}).encode(),
        headers={"Authorization": f"bearer {token}", "Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req) as r:
        data = json.load(r)
    if "errors" in data:
        raise SystemExit(f"GitHub API error: {data['errors']}")
    return data["data"]["user"]


def fetch_days(user, token):
    today = dt.datetime.now(dt.timezone.utc)
    first = gql(token, {"login": user, "from": (today - dt.timedelta(days=365)).isoformat(), "to": today.isoformat()})
    start_year = int(first["createdAt"][:4])
    days = {}
    for year in range(start_year, today.year + 1):
        frm = dt.datetime(year, 1, 1, tzinfo=dt.timezone.utc)
        to = min(dt.datetime(year, 12, 31, 23, 59, 59, tzinfo=dt.timezone.utc), today)
        u = gql(token, {"login": user, "from": frm.isoformat(), "to": to.isoformat()})
        for w in u["contributionsCollection"]["contributionCalendar"]["weeks"]:
            for d in w["contributionDays"]:
                days[d["date"]] = d["contributionCount"]
    return dict(sorted(days.items()))


def demo_days():
    random.seed(7)
    start = dt.date.today() - dt.timedelta(days=500)
    return {str(start + dt.timedelta(days=i)): (random.choice([0, 0, 1, 2, 3, 5, 8]) if i % 9 else 0)
            for i in range(501)}


def fmt(d):
    return dt.date.fromisoformat(d).strftime("%b %-d, %Y")


def short(d):
    return dt.date.fromisoformat(d).strftime("%b %-d")


def streaks(days):
    dates = list(days)
    total = sum(days.values())
    longest, lstart, lend = 0, None, None
    run, rstart = 0, None
    for d in dates:
        if days[d] > 0:
            if run == 0:
                rstart = d
            run += 1
            if run > longest:
                longest, lstart, lend = run, rstart, d
        else:
            run = 0
    # current streak: today may still be empty without breaking it
    cur, cend, cstart = 0, None, None
    idx = len(dates) - 1
    if idx >= 0 and days[dates[idx]] == 0:
        idx -= 1
    while idx >= 0 and days[dates[idx]] > 0:
        cur += 1
        cend = cend or dates[idx]
        cstart = dates[idx]
        idx -= 1
    return total, dates[0], (cur, cstart, cend), (longest, lstart, lend)


def heart_path(x, y, s):
    return (f"M{x} {y + s * .3} C{x} {y - s * .2} {x - s * .6} {y - s * .2} {x - s * .6} {y + s * .25} "
            f"C{x - s * .6} {y + s * .6} {x} {y + s * .85} {x} {y + s} "
            f"C{x} {y + s * .85} {x + s * .6} {y + s * .6} {x + s * .6} {y + s * .25} "
            f"C{x + s * .6} {y - s * .2} {x} {y - s * .2} {x} {y + s * .3} Z")


def streak_svg(total, since, cur, longest):
    W, H = 495, 195
    c, cs, ce = cur
    l, ls, le = longest
    cur_range = f"{short(cs)} - {short(ce)}" if c else "start one today!"
    long_range = f"{short(ls)} - {short(le)}" if l else "-"
    col = [82, 247, 412]

    def stat(x, num, label, sub, delay):
        return (f'<g class="in" style="animation-delay:{delay}s">'
                f'<text x="{x}" y="92" class="num">{num}</text>'
                f'<text x="{x}" y="125" class="lbl">{label}</text>'
                f'<text x="{x}" y="147" class="sub">{sub}</text></g>')
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" role="img" aria-label="{total} total contributions, current streak {c} days, longest streak {l} days">
<style>
  text {{ font-family: {FONT}; text-anchor: middle; }}
  .num {{ font-size: 30px; font-weight: 800; fill: {HOT}; }}
  .big {{ font-size: 32px; font-weight: 800; fill: {HOT}; }}
  .lbl {{ font-size: 14px; font-weight: 700; fill: {GREY}; }}
  .sub {{ font-size: 11px; fill: {GREY}; }}
  .in {{ animation: in .8s ease-out both; }}
  @keyframes in {{ from {{ opacity: 0; transform: translateY(10px); }} to {{ opacity: 1; transform: none; }} }}
  .ring {{ stroke-dasharray: 251; stroke-dashoffset: 251; animation: draw 1.4s .3s ease-out forwards; }}
  @keyframes draw {{ to {{ stroke-dashoffset: 0; }} }}
  .beat {{ transform-origin: {col[1]}px 31px; animation: beat 1.2s ease-in-out infinite; }}
  @keyframes beat {{ 0%,100% {{ transform: scale(1); }} 15% {{ transform: scale(1.25); }} 30% {{ transform: scale(1); }} }}
</style>
<line x1="165" y1="40" x2="165" y2="155" stroke="{HOT}" stroke-opacity=".25" stroke-width="2"/>
<line x1="330" y1="40" x2="330" y2="155" stroke="{HOT}" stroke-opacity=".25" stroke-width="2"/>
{stat(col[0], total, "Total Contributions", f"{fmt(since)} - Present", 0)}
<circle cx="{col[1]}" cy="80" r="40" fill="none" stroke="{HOT}" stroke-opacity=".2" stroke-width="6"/>
<circle class="ring" cx="{col[1]}" cy="80" r="40" fill="none" stroke="{HOT}" stroke-width="6" stroke-linecap="round" transform="rotate(-90 {col[1]} 80)"/>
<path class="beat" d="{heart_path(col[1], 24, 16)}" fill="{HOT}"/>
<g class="in" style="animation-delay:.2s">
  <text x="{col[1]}" y="92" class="big">{c}</text>
  <text x="{col[1]}" y="145" class="lbl" style="fill:{HOT}">Current Streak</text>
  <text x="{col[1]}" y="165" class="sub">{cur_range}</text>
</g>
{stat(col[2], l, "Longest Streak", long_range, .4)}
</svg>"""


def activity_svg(days, n=31):
    W, H = 900, 300
    L, R, T, B = 60, 30, 60, 50
    items = list(days.items())[-n:]
    vals = [v for _, v in items]
    top = max(4, max(vals))
    top = top + (-top % 4)
    pw, ph = W - L - R, H - T - B
    pts = [(L + i * pw / (len(vals) - 1), T + ph - v / top * ph) for i, v in enumerate(vals)]

    def smooth(p):
        d = f"M{p[0][0]:.1f} {p[0][1]:.1f}"
        for i in range(1, len(p)):
            x0, y0 = p[i - 1]
            x1, y1 = p[i]
            mx = (x0 + x1) / 2
            d += f" C{mx:.1f} {y0:.1f} {mx:.1f} {y1:.1f} {x1:.1f} {y1:.1f}"
        return d
    line = smooth(pts)
    area = line + f" L{pts[-1][0]:.1f} {T + ph} L{pts[0][0]:.1f} {T + ph} Z"
    grid = ""
    for k in range(5):
        y = T + ph - k * ph / 4
        grid += (f'<line x1="{L}" y1="{y:.1f}" x2="{W - R}" y2="{y:.1f}" stroke="{SOFT}" stroke-dasharray="4 6"/>'
                 f'<text x="{L - 12}" y="{y + 4:.1f}" class="ax" text-anchor="end">{int(top * k / 4)}</text>')
    xl = ""
    for i, (d, _) in enumerate(items):
        if i % 5 == 0 or i == len(items) - 1:
            xl += f'<text x="{pts[i][0]:.1f}" y="{H - 22}" class="ax" text-anchor="middle">{short(d)}</text>'
    dots = "".join(
        f'<circle cx="{x:.1f}" cy="{y:.1f}" r="4.5" fill="{ORANGE}" stroke="{BG}" stroke-width="2" class="dot" '
        f'style="animation-delay:{0.3 + i * 1.6 / len(pts):.2f}s"/>' for i, (x, y) in enumerate(pts))
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" role="img" aria-label="Contribution activity over the last {n} days">
<defs>
  <linearGradient id="fill" x1="0" y1="0" x2="0" y2="1">
    <stop offset="0" stop-color="{PINK}" stop-opacity=".45"/><stop offset="1" stop-color="{PINK}" stop-opacity="0"/>
  </linearGradient>
</defs>
<style>
  text {{ font-family: {FONT}; }}
  .ttl {{ font-size: 18px; font-weight: 800; fill: {PLUM}; }}
  .ax {{ font-size: 11px; fill: #A0708F; }}
  .line {{ stroke-dasharray: 3000; stroke-dashoffset: 3000; animation: draw 2.2s ease-out forwards; }}
  @keyframes draw {{ to {{ stroke-dashoffset: 0; }} }}
  .area {{ opacity: 0; animation: fade 1s 1.4s ease-out forwards; }}
  @keyframes fade {{ to {{ opacity: 1; }} }}
  .dot {{ opacity: 0; animation: pop .4s ease-out forwards; transform-box: fill-box; transform-origin: center; }}
  @keyframes pop {{ from {{ opacity: 0; transform: scale(0); }} to {{ opacity: 1; transform: scale(1); }} }}
</style>
<rect x="1.5" y="1.5" width="{W - 3}" height="{H - 3}" rx="16" fill="{BG}" stroke="{SOFT}" stroke-width="3"/>
<text x="{W / 2}" y="36" class="ttl" text-anchor="middle">my last {n} days of coding</text>
<path d="{heart_path(W / 2 + 128, 22, 14)}" fill="{PINK}"/>
{grid}{xl}
<path class="area" d="{area}" fill="url(#fill)"/>
<path class="line" d="{line}" fill="none" stroke="{PINK}" stroke-width="3.5" stroke-linecap="round"/>
{dots}
</svg>"""


def fetch_profile(user, token):
    u = gql(token, {"login": user}, PROFILE_QUERY)
    langs = {}
    for repo in u["repositories"]["nodes"]:
        for e in repo["languages"]["edges"]:
            langs[e["node"]["name"]] = langs.get(e["node"]["name"], 0) + e["size"]
    stats = [
        ("Total stars", sum(r["stargazerCount"] for r in u["repositories"]["nodes"])),
        ("Commits (last year)", u["contributionsCollection"]["totalCommitContributions"]),
        ("Pull requests", u["pullRequests"]["totalCount"]),
        ("Issues", u["issues"]["totalCount"]),
        ("Contributed to (last year)", u["repositoriesContributedTo"]["totalCount"]),
    ]
    return stats, langs


def demo_profile():
    return ([("Total stars", 12), ("Commits (last year)", 313), ("Pull requests", 19), ("Issues", 3),
             ("Contributed to (last year)", 4)],
            {"Swift": 900000, "Python": 60000, "Java": 7000, "HTML": 6000, "JavaScript": 5000, "CSS": 4000})


def stats_svg(stats):
    W, H = 495, 195
    commits = dict(stats)["Commits (last year)"]
    rows = "".join(
        f'<g transform="translate(30 {68 + i * 25})"><circle cx="4" cy="-5" r="4" fill="{HOT}"/>'
        f'<text x="20" y="0" class="lbl">{k}</text><text x="300" y="0" class="val">{v}</text></g>'
        for i, (k, v) in enumerate(stats))
    offset = 251 - 251 * min(1, commits / 400)
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" role="img" aria-label="GitHub stats: {', '.join(f'{k} {v}' for k, v in stats)}">
<style>
  text {{ font-family: {FONT}; }}
  .ttl {{ font-size: 18px; font-weight: 800; fill: {HOT}; }}
  .lbl {{ font-size: 14px; font-weight: 700; fill: {GREY}; }}
  .val {{ font-size: 14px; font-weight: 800; fill: {HOT}; }}
</style>
<text x="30" y="38" class="ttl">GitHub stats</text>
{rows}
<g transform="translate(415 100)">
  <circle r="40" fill="none" stroke="{HOT}" stroke-opacity=".2" stroke-width="6"/>
  <circle r="40" fill="none" stroke="{HOT}" stroke-width="6" stroke-linecap="round" stroke-dasharray="251" stroke-dashoffset="{offset:.0f}" transform="rotate(-90)"/>
  <text y="-2" text-anchor="middle" style="font-size:22px;font-weight:800;fill:{HOT}">{commits}</text>
  <text y="16" text-anchor="middle" style="font-size:11px;fill:{GREY}">commits</text>
</g>
</svg>"""


def langs_svg(langs, n=6):
    W, H = 495, 195
    top = sorted(((k, v) for k, v in langs.items() if k not in HIDDEN_LANGS), key=lambda kv: -kv[1])[:n]
    total = sum(v for _, v in top) or 1
    bar, x = "", 30.0
    for i, (_, v) in enumerate(top):
        w = 435 * v / total
        bar += f'<rect x="{x:.2f}" y="56" width="{max(w, 2):.2f}" height="10" fill="{PINKS[i]}"/>'
        x += w
    legend = "".join(
        f'<g transform="translate({30 + (i % 2) * 220} {98 + (i // 2) * 28})"><circle cx="5" cy="-4" r="5" fill="{PINKS[i]}"/>'
        f'<text x="18" y="0" class="lbl">{k} <tspan class="pct">{100 * v / total:.1f}%</tspan></text></g>'
        for i, (k, v) in enumerate(top))
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" role="img" aria-label="Most used languages: {', '.join(f'{k} {100 * v / total:.1f}%' for k, v in top)}">
<style>
  text {{ font-family: {FONT}; }}
  .ttl {{ font-size: 18px; font-weight: 800; fill: {HOT}; }}
  .lbl {{ font-size: 13px; font-weight: 700; fill: {GREY}; }}
  .pct {{ font-weight: 400; }}
</style>
<text x="30" y="38" class="ttl">Most used languages</text>
<clipPath id="bar"><rect x="30" y="56" width="435" height="10" rx="5"/></clipPath>
<g clip-path="url(#bar)">{bar}</g>
{legend}
</svg>"""


def main():
    if "--demo" in sys.argv:
        days = demo_days()
        stats, langs = demo_profile()
    else:
        user, token = os.environ["GH_USER"], os.environ["GITHUB_TOKEN"]
        days = fetch_days(user, token)
        stats, langs = fetch_profile(user, token)
    total, since, cur, longest = streaks(days)
    OUT.mkdir(exist_ok=True)
    (OUT / "stats.svg").write_text(stats_svg(stats))
    (OUT / "top-langs.svg").write_text(langs_svg(langs))
    (OUT / "streak.svg").write_text(streak_svg(total, since, cur, longest))
    (OUT / "activity.svg").write_text(activity_svg(days))
    print(f"total={total} current={cur[0]} longest={longest[0]}")


if __name__ == "__main__":
    main()
