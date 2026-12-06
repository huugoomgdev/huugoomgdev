"""Generate a simple monthly contribution bar chart (activity.svg) for a GitHub profile README.

Reads the user's contribution calendar from the GitHub GraphQL API. Private contributions
are included when "Private contributions" is enabled in the profile settings.

Usage (GitHub Actions):  GITHUB_TOKEN=... USERNAME=... python3 activity_graph.py
Local preview with fake data:  python3 activity_graph.py --sample
"""

import json
import os
import sys
import urllib.request
from collections import OrderedDict
from datetime import date

OUTPUT = "activity.svg"
MONTH_NAMES = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]

QUERY = """
query($login: String!) {
  user(login: $login) {
    contributionsCollection {
      contributionCalendar {
        weeks { contributionDays { date contributionCount } }
      }
    }
  }
}
"""

# Colours chosen to read well on both GitHub's light and dark themes (transparent background).
BAR = "#2f81f7"
MUTED = "#7d8590"
FONT = "-apple-system, BlinkMacSystemFont, 'Segoe UI', Helvetica, Arial, sans-serif"


def fetch_days(username, token):
    body = json.dumps({"query": QUERY, "variables": {"login": username}}).encode()
    request = urllib.request.Request(
        "https://api.github.com/graphql",
        data=body,
        headers={
            "Authorization": f"bearer {token}",
            "Content-Type": "application/json",
            "User-Agent": "activity-graph",
        },
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        payload = json.load(response)
    if payload.get("errors"):
        raise RuntimeError(payload["errors"])
    weeks = payload["data"]["user"]["contributionsCollection"]["contributionCalendar"]["weeks"]
    return {d["date"]: d["contributionCount"] for w in weeks for d in w["contributionDays"]}


def last_12_months(days):
    """Return an ordered {(year, month): total} for the 12 months ending in the latest month."""
    latest = max(date.fromisoformat(d) for d in days)
    months = OrderedDict()
    year, month = latest.year, latest.month
    for _ in range(12):
        months[(year, month)] = 0
        month -= 1
        if month == 0:
            year, month = year - 1, 12
    months = OrderedDict(reversed(list(months.items())))
    for day, count in days.items():
        d = date.fromisoformat(day)
        if (d.year, d.month) in months:
            months[(d.year, d.month)] += count
    return months


def render(months):
    width, height = 800, 210
    top, baseline = 58, 172
    plot_height = baseline - top
    slot = width / len(months)
    bar_width = slot * 0.56
    peak = max(max(months.values()), 1)

    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
        f'viewBox="0 0 {width} {height}" role="img" aria-label="Contributions per month, last 12 months">',
        f'<g font-family="{FONT}">',
        f'<text x="0" y="20" font-size="16" font-weight="600" fill="{MUTED}">Contributions per month</text>',
        f'<text x="{width}" y="20" font-size="12" fill="{MUTED}" text-anchor="end">last 12 months</text>',
        f'<line x1="0" y1="{baseline + 0.5}" x2="{width}" y2="{baseline + 0.5}" '
        f'stroke="{MUTED}" stroke-opacity="0.35"/>',
    ]

    for i, ((year, month), count) in enumerate(months.items()):
        cx = slot * i + slot / 2
        x = cx - bar_width / 2
        if count > 0:
            h = max(plot_height * count / peak, 6)
            y = baseline - h
            parts.append(
                f'<rect x="{x:.1f}" y="{y:.1f}" width="{bar_width:.1f}" height="{h:.1f}" rx="5" fill="{BAR}"/>'
            )
            parts.append(
                f'<text x="{cx:.1f}" y="{y - 7:.1f}" font-size="12" font-weight="600" '
                f'fill="{MUTED}" text-anchor="middle">{count}</text>'
            )
        else:
            parts.append(
                f'<rect x="{x:.1f}" y="{baseline - 3}" width="{bar_width:.1f}" height="3" rx="1.5" '
                f'fill="{MUTED}" fill-opacity="0.35"/>'
            )
        label = MONTH_NAMES[month - 1]
        if month == 1 or i == 0:
            label += f" {str(year)[2:]}"
        parts.append(
            f'<text x="{cx:.1f}" y="{baseline + 22}" font-size="12" fill="{MUTED}" '
            f'text-anchor="middle">{label}</text>'
        )

    parts += ["</g>", "</svg>"]
    return "\n".join(parts) + "\n"


def sample_days(kind):
    """Fake calendars for local previews."""
    from datetime import timedelta

    today = date(2026, 12, 6)
    days = {(today - timedelta(days=n)).isoformat(): 0 for n in range(372)}
    if kind == "sparse":
        days["2026-12-06"] = 4
        days["2026-12-05"] = 3
    else:
        import random

        random.seed(4)
        for day in days:
            if random.random() < 0.35:
                days[day] = random.randint(1, 6)
    return days


def main():
    if "--sample" in sys.argv:
        kind = "sparse" if "--sparse" in sys.argv else "busy"
        days = sample_days(kind)
        output = sys.argv[-1] if sys.argv[-1].endswith(".svg") else OUTPUT
    else:
        username = os.environ["USERNAME"]
        token = os.environ["GITHUB_TOKEN"]
        days = fetch_days(username, token)
        output = OUTPUT
    svg = render(last_12_months(days))
    with open(output, "w", encoding="utf-8") as fh:
        fh.write(svg)
    print(f"Wrote {output}")


if __name__ == "__main__":
    main()
