#!/usr/bin/env python3
"""Generate a GitHub contribution activity card as a self-contained SVG."""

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
    raise RuntimeError("GitHub did not return the requested public user")

weeks = user["contributionsCollection"]["contributionCalendar"]["weeks"]
days = [
    day
    for week in weeks
    for day in week["contributionDays"]
    if START.isoformat() <= day["date"] <= TODAY.isoformat()
]
days.sort(key=lambda item: item["date"])

active_dates = {
    date.fromisoformat(item["date"])
    for item in days
    if item["contributionCount"] > 0
}

# If no contribution has been made today, a live streak is measured through yesterday.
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
    if item["contributionCount"] > 0:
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
        return "#161b22"
    if count <= 3:
        return "#0e4429"
    if count <= 6:
        return "#006d32"
    if count <= 10:
        return "#26a641"
    return "#39d353"

# Arrange the 365-day calendar as GitHub-style weekly columns.
first_day = date.fromisoformat(days[0]["date"])
offset = first_day.weekday()  # Monday = first row
cell = 10
gap = 4
step = cell + gap
grid_x = 34
grid_y = 92
grid_width = 53 * step
grid_height = 7 * step
rectangles = []

for item in days:
    current_date = date.fromisoformat(item["date"])
    column = ((current_date - first_day).days + offset) // 7
    row = current_date.weekday()
    x = grid_x + column * step
    y = grid_y + row * step
    count = int(item["contributionCount"])
    rectangles.append(
        f'<rect x="{x}" y="{y}" width="{cell}" height="{cell}" rx="2" '
        f'fill="{level(count)}"><title>{escape(item["date"])}: '
        f'{count} contributions</title></rect>'
    )

week_count = len({((date.fromisoformat(item["date"]) - first_day).days + offset) // 7 for item in days})
right_x = grid_x + max(week_count, 1) * step + 22
width = max(900, right_x + 24)
height = 222

svg = f"""<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">
<rect width="100%" height="100%" rx="14" fill="#0d1117" stroke="#24352e"/>
<text x="30" y="34" fill="#00e68a" font-family="Arial,sans-serif" font-size="16" font-weight="700">GITHUB CONTRIBUTION ACTIVITY</text>
<text x="30" y="55" fill="#8b949e" font-family="Arial,sans-serif" font-size="11">{USERNAME} · LAST 365 DAYS · UPDATED {TODAY.isoformat()} UTC</text>
<text x="4" y="{grid_y + 12}" fill="#8b949e" font-family="Arial,sans-serif" font-size="9">Mon</text>
<text x="4" y="{grid_y + 3 * step + 12}" fill="#8b949e" font-family="Arial,sans-serif" font-size="9">Wed</text>
<text x="4" y="{grid_y + 5 * step + 12}" fill="#8b949e" font-family="Arial,sans-serif" font-size="9">Fri</text>
{''.join(rectangles)}
<text x="{grid_x}" y="{grid_y + grid_height + 14}" fill="#8b949e" font-family="Arial,sans-serif" font-size="10">Less</text>
<rect x="{grid_x + 35}" y="{grid_y + grid_height + 5}" width="10" height="10" rx="2" fill="#161b22"/>
<rect x="{grid_x + 49}" y="{grid_y + grid_height + 5}" width="10" height="10" rx="2" fill="#0e4429"/>
<rect x="{grid_x + 63}" y="{grid_y + grid_height + 5}" width="10" height="10" rx="2" fill="#006d32"/>
<rect x="{grid_x + 77}" y="{grid_y + grid_height + 5}" width="10" height="10" rx="2" fill="#26a641"/>
<rect x="{grid_x + 91}" y="{grid_y + grid_height + 5}" width="10" height="10" rx="2" fill="#39d353"/>
<text x="{grid_x + 108}" y="{grid_y + grid_height + 14}" fill="#8b949e" font-family="Arial,sans-serif" font-size="10">More</text>
<line x1="{right_x - 5}" y1="77" x2="{right_x - 5}" y2="194" stroke="#24352e"/>
<text x="{right_x + 18}" y="111" fill="#f0f6fc" font-family="Arial,sans-serif" font-size="34" font-weight="700">{current_streak}</text>
<text x="{right_x + 20}" y="130" fill="#8b949e" font-family="Arial,sans-serif" font-size="10">CURRENT STREAK · DAYS</text>
<text x="{right_x + 18}" y="166" fill="#f0f6fc" font-family="Arial,sans-serif" font-size="25" font-weight="700">{longest_streak}</text>
<text x="{right_x + 20}" y="183" fill="#8b949e" font-family="Arial,sans-serif" font-size="10">LONGEST · LAST 365 DAYS</text>
</svg>
"""

output = Path("profile/streak.svg")
output.parent.mkdir(parents=True, exist_ok=True)
output.write_text(svg, encoding="utf-8")
print(f"Generated {output} for {USERNAME}: current={current_streak}, longest_365d={longest_streak}")
