#!/usr/bin/env python3
"""Generate a responsive, emerald-themed GitHub contribution calendar SVG."""

from __future__ import annotations

import json
import os
import urllib.request
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from xml.sax.saxutils import escape

USERNAME = "Cyb3rVigil"
TOKEN = os.environ.get("GH_TOKEN") or os.environ.get("GITHUB_TOKEN")
if not TOKEN:
    raise SystemExit("GH_TOKEN or GITHUB_TOKEN is required")

TODAY = datetime.now(timezone.utc).date()
START = TODAY - timedelta(days=364)

QUERY = """
query($login: String!, $from: DateTime!, $to: DateTime!) {
  user(login: $login) {
    contributionsCollection(from: $from, to: $to) {
      contributionCalendar {
        totalContributions
        weeks {
          contributionDays {
            date
            contributionCount
          }
        }
      }
    }
  }
}
"""

payload = {
    "query": QUERY,
    "variables": {
        "login": USERNAME,
        "from": START.isoformat() + "T00:00:00Z",
        "to": TODAY.isoformat() + "T23:59:59Z",
    },
}
request = urllib.request.Request(
    "https://api.github.com/graphql",
    data=json.dumps(payload).encode("utf-8"),
    headers={
        "Authorization": f"Bearer {TOKEN}",
        "Content-Type": "application/json",
        "User-Agent": "Cyb3rVigil-profile-cards",
    },
)
with urllib.request.urlopen(request, timeout=30) as response:
    result = json.load(response)

if result.get("errors"):
    raise RuntimeError("GitHub GraphQL error: " + json.dumps(result["errors"]))

user = result.get("data", {}).get("user")
if not user:
    raise RuntimeError(f"GitHub did not return public user {USERNAME!r}")

calendar = user["contributionsCollection"]["contributionCalendar"]
weeks = calendar["weeks"]
days = [
    day
    for week in weeks
    for day in week["contributionDays"]
    if START.isoformat() <= day["date"] <= TODAY.isoformat()
]
days.sort(key=lambda item: item["date"])

if not days:
    raise RuntimeError("GitHub returned an empty contribution calendar")

total_contributions = int(calendar.get("totalContributions") or 0)
active_dates = {
    date.fromisoformat(item["date"])
    for item in days
    if int(item["contributionCount"]) > 0
}
active_days = len(active_dates)

# A streak remains current through yesterday when there is no contribution today.
cursor = TODAY if TODAY in active_dates else TODAY - timedelta(days=1)
current_streak = 0
while cursor in active_dates:
    current_streak += 1
    cursor -= timedelta(days=1)

longest_streak = 0
running_streak = 0
previous_date = None
for item in days:
    current_date = date.fromisoformat(item["date"])
    if int(item["contributionCount"]) > 0:
        running_streak = (
            running_streak + 1
            if previous_date == current_date - timedelta(days=1)
            else 1
        )
        longest_streak = max(longest_streak, running_streak)
        previous_date = current_date
    else:
        running_streak = 0
        previous_date = None

def level(count: int) -> str:
    if count == 0:
        return "#102019"
    if count <= 3:
        return "#0b4931"
    if count <= 6:
        return "#087a4c"
    if count <= 10:
        return "#12a86b"
    return "#36d995"

# GitHub-style calendar: weeks across columns, Monday first.
first_day = date.fromisoformat(days[0]["date"])
offset = first_day.weekday()
cell = 11
gap = 4
step = cell + gap
grid_x = 48
grid_y = 105
grid_height = 7 * step
rectangles = []
month_labels = []
seen_months = set()
max_column = 0

for item in days:
    current_date = date.fromisoformat(item["date"])
    column = ((current_date - first_day).days + offset) // 7
    row = current_date.weekday()
    max_column = max(max_column, column)
    x = grid_x + column * step
    y = grid_y + row * step
    count = int(item["contributionCount"])
    rectangles.append(
        f'<rect x="{x}" y="{y}" width="{cell}" height="{cell}" rx="2" '
        f'fill="{level(count)}"><title>{escape(item["date"])}: '
        f'{count} contributions</title></rect>'
    )

    month_key = (current_date.year, current_date.month)
    if current_date.day <= 7 and month_key not in seen_months:
        seen_months.add(month_key)
        month_labels.append(
            f'<text x="{x}" y="91" fill="#7fa994" '
            f'font-family="Arial,sans-serif" font-size="10">'
            f'{escape(current_date.strftime("%b"))}</text>'
        )

week_count = max_column + 1
grid_end_x = grid_x + week_count * step
divider_x = grid_end_x + 28
width = max(1160, divider_x + 290)
height = 270

# Compact two-column metric tiles to the right of the contribution calendar.
metric_tiles = []
metrics = [
    ("TOTAL CONTRIBUTIONS", f"{total_contributions:,}", 0, 0),
    ("ACTIVE DAYS", f"{active_days:,}", 1, 0),
    ("CURRENT STREAK", f"{current_streak:,} days", 0, 1),
    ("LONGEST STREAK", f"{longest_streak:,} days", 1, 1),
]
tile_width = 132
tile_height = 62
tile_gap_x = 13
tile_gap_y = 12
tile_start_x = divider_x + 18
tile_start_y = 95

for label, value, column, row in metrics:
    x = tile_start_x + column * (tile_width + tile_gap_x)
    y = tile_start_y + row * (tile_height + tile_gap_y)
    metric_tiles.append(
        f'<g>'
        f'<rect x="{x}" y="{y}" width="{tile_width}" height="{tile_height}" '
        f'rx="8" fill="#0b2118" stroke="#1c4d37"/>'
        f'<text x="{x + 12}" y="{y + 27}" fill="#d4ffeb" '
        f'font-family="Arial,sans-serif" font-size="20" font-weight="700">'
        f'{escape(value)}</text>'
        f'<text x="{x + 12}" y="{y + 47}" fill="#82b39b" '
        f'font-family="Arial,sans-serif" font-size="8.5" letter-spacing=".7">'
        f'{escape(label)}</text>'
        f'</g>'
    )

legend_y = grid_y + grid_height + 22
legend = []
legend_colors = ["#102019", "#0b4931", "#087a4c", "#12a86b", "#36d995"]
for index, color in enumerate(legend_colors):
    legend.append(
        f'<rect x="{grid_x + 38 + index * 15}" y="{legend_y - 9}" '
        f'width="10" height="10" rx="2" fill="{color}"/>'
    )

svg = f"""<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img" aria-labelledby="title desc">
<title id="title">Cyb3rVigil GitHub contribution activity</title>
<desc id="desc">Contribution calendar for the last 365 days. Total contributions: {total_contributions}. Active days: {active_days}. Current streak: {current_streak} days. Longest streak in the period: {longest_streak} days.</desc>
<defs>
  <linearGradient id="panel" x1="0" y1="0" x2="1" y2="1">
    <stop offset="0" stop-color="#08120e"/>
    <stop offset=".55" stop-color="#0c1e16"/>
    <stop offset="1" stop-color="#08120e"/>
  </linearGradient>
  <linearGradient id="line" x1="0" y1="0" x2="1" y2="0">
    <stop offset="0" stop-color="#174c35"/>
    <stop offset=".5" stop-color="#00b875"/>
    <stop offset="1" stop-color="#174c35"/>
  </linearGradient>
  <pattern id="grid" width="24" height="24" patternUnits="userSpaceOnUse">
    <path d="M24 0H0V24" fill="none" stroke="#a1ffe0" stroke-opacity=".025"/>
  </pattern>
</defs>
<rect x="1" y="1" width="{width - 2}" height="{height - 2}" rx="14" fill="url(#panel)" stroke="#1c4d37"/>
<rect x="1" y="1" width="{width - 2}" height="{height - 2}" rx="14" fill="url(#grid)"/>
<rect x="28" y="20" width="6" height="14" rx="2" fill="#36d995"/>
<text x="46" y="32" fill="#d4ffeb" font-family="Arial,sans-serif" font-size="14" font-weight="700" letter-spacing="1.4">CONTRIBUTION HISTORY</text>
<text x="{width - 28}" y="32" text-anchor="end" fill="#7fa994" font-family="monospace" font-size="10" letter-spacing=".8">LAST 365 DAYS · UPDATED {TODAY.isoformat()} UTC</text>
<path d="M28 49H{width - 28}" stroke="url(#line)" stroke-width="1"/>
<text x="10" y="{grid_y + 10}" fill="#7fa994" font-family="Arial,sans-serif" font-size="9">Mon</text>
<text x="10" y="{grid_y + 3 * step + 10}" fill="#7fa994" font-family="Arial,sans-serif" font-size="9">Wed</text>
<text x="10" y="{grid_y + 5 * step + 10}" fill="#7fa994" font-family="Arial,sans-serif" font-size="9">Fri</text>
{''.join(month_labels)}
{''.join(rectangles)}
<text x="{grid_x}" y="{legend_y}" fill="#7fa994" font-family="Arial,sans-serif" font-size="9">LESS</text>
{''.join(legend)}
<text x="{grid_x + 122}" y="{legend_y}" fill="#7fa994" font-family="Arial,sans-serif" font-size="9">MORE</text>
<line x1="{divider_x}" y1="70" x2="{divider_x}" y2="232" stroke="#1d4935"/>
{''.join(metric_tiles)}
<text x="28" y="250" fill="#5f977a" font-family="monospace" font-size="9" letter-spacing=".8">SOURCE: GITHUB CONTRIBUTION CALENDAR · GENERATED BY ACTIONS</text>
<text x="{width - 28}" y="250" text-anchor="end" fill="#5f977a" font-family="monospace" font-size="9" letter-spacing=".8">CYB3RVIGIL / ACTIVITY</text>
</svg>
"""

output = Path("profile/streak.svg")
output.parent.mkdir(parents=True, exist_ok=True)
output.write_text(svg, encoding="utf-8")
print(
    f"Generated {output} for {USERNAME}: total={total_contributions}, "
    f"active_days={active_days}, current_streak={current_streak}, "
    f"longest_streak_365d={longest_streak}"
)
