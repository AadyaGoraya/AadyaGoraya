#!/usr/bin/env python3
"""Generate AadyaGoraya's cozy live pixel-art dev room + About + Stats SVGs."""

import base64
import datetime as dt
import html
import json
import os
import urllib.request
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CARDS_DIR = ROOT / "cards"
ASSETS_DIR = ROOT / "assets"
USERNAME = "AadyaGoraya"
IST = dt.timezone(dt.timedelta(hours=5, minutes=30))

# Exact midnight navy + warm espresso palette matching reference screenshot
CARD = "#0f141e"
BORDER = "#242c3e"
WALL = "#1b2235"
WALL_TOP = "#141a29"
FLOOR = "#231a15"
FLOOR_TRIM = "#33251d"
DESK_TOP = "#7b5638"
DESK_FRONT = "#5a3d27"
DESK_LEG = "#412b1c"
CREAM = "#edf2f7"
SAGE = "#79c0ff"
SAGE_BRIGHT = "#e6edf3"
SAGE_MUTED = "#8b949e"
SAGE_DIM = "#6e7681"
TERRA = "#f78166"
GOLD = "#f2c15c"
LAMP_GLOW = "#f6d379"

SERIF = "Georgia, 'Iowan Old Style', 'Palatino Linotype', serif"
SANS = "-apple-system, BlinkMacSystemFont, 'Segoe UI', Helvetica, Arial, sans-serif"
MONO = "ui-monospace, SFMono-Regular, 'SF Mono', Menlo, Consolas, monospace"

LANG_COLORS = {
    "HTML": "#f78166",
    "JavaScript": "#f2c15c",
    "Python": "#58a6ff",
    "TypeScript": "#3178c6",
    "Java": "#e07a5f",
    "CSS": "#a371f7",
    "Jupyter Notebook": "#ffa657",
    "SQL": "#56d4dd",
}


def esc(text: str) -> str:
    return html.escape(str(text), quote=True)


def fetch_json(url, data=None, headers=None, timeout=15):
    req = urllib.request.Request(url, data=data, headers=headers or {"User-Agent": "AadyaGoraya-room"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode())


def fetch_weather():
    """Live Bengaluru weather from Open-Meteo (with graceful fallback)."""
    url = (
        "https://api.open-meteo.com/v1/forecast"
        "?latitude=12.9716&longitude=77.5946"
        "&current=temperature_2m,weather_code,is_day"
        "&timezone=Asia%2FKolkata"
    )
    try:
        cur = fetch_json(url)["current"]
        return {
            "temp": round(float(cur.get("temperature_2m", 24))),
            "code": int(cur.get("weather_code", 2)),
            "is_day": int(cur.get("is_day", 1)),
        }
    except Exception:
        now = dt.datetime.now(IST)
        return {"temp": 24, "code": 2, "is_day": 1 if 6 <= now.hour < 18 else 0}


def weather_label(code: int, is_day: int) -> tuple[str, str]:
    if code in (95, 96, 99):
        return "STORM", "storm"
    if code in (51, 53, 55, 61, 63, 65, 80, 81, 82):
        return "RAIN", "rain"
    if code in (45, 48):
        return "FOG", "cloudy"
    if code in (1, 2, 3):
        return "CLOUDY" if code == 3 else "PARTLY CLOUDY", "cloudy"
    return ("CLEAR" if is_day else "CLEAR NIGHT"), "clear"


def fetch_github():
    token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
    if not token:
        raise RuntimeError("GITHUB_TOKEN is required to fetch live GitHub data.")

    query = """
    query($login: String!) {
      user(login: $login) {
        followers { totalCount }
        publicRepos: repositories(privacy: PUBLIC, isFork: false) { totalCount }
        contributionsCollection {
          totalPullRequestContributions
          contributionCalendar {
            totalContributions
            weeks {
              contributionDays { date contributionCount }
            }
          }
        }
        recentRepos: repositories(first: 12, privacy: PUBLIC, isFork: false, orderBy: {field: PUSHED_AT, direction: DESC}) {
          nodes {
            name
            defaultBranchRef {
              target {
                ... on Commit {
                  history(first: 3) {
                    nodes { messageHeadline committedDate }
                  }
                }
              }
            }
          }
        }
      }
    }
    """
    user_data = fetch_json(
        "https://api.github.com/graphql",
        data=json.dumps({"query": query, "variables": {"login": USERNAME}}).encode(),
        headers={
            "Authorization": f"bearer {token}",
            "Content-Type": "application/json",
            "User-Agent": "AadyaGoraya-room",
        },
        timeout=20,
    )["data"]["user"]

    repos = fetch_json(
        f"https://api.github.com/users/{USERNAME}/repos?per_page=100&type=owner",
        headers={
            "Authorization": f"bearer {token}",
            "Accept": "application/vnd.github+json",
            "User-Agent": "AadyaGoraya-room",
        },
        timeout=20,
    )
    return user_data, repos


def compute_stats(user_data):
    cal = user_data["contributionsCollection"]["contributionCalendar"]
    days = [d for w in cal["weeks"] for d in w["contributionDays"]]
    total = cal["totalContributions"]
    public_repos = user_data["publicRepos"]["totalCount"]
    active_days = sum(1 for d in days if d["contributionCount"] > 0)
    max_day = max(d["contributionCount"] for d in days) if days else 0

    longest = 0
    run = 0
    for d in days:
        if d["contributionCount"] > 0:
            run += 1
            longest = max(longest, run)
        else:
            run = 0

    return {
        "total": total,
        "repos": public_repos,
        "active": active_days,
        "max_day": max_day,
        "streak": longest,
        "followers": user_data["followers"]["totalCount"],
    }


def extract_commits(user_data, limit=7):
    commits = []
    for repo in user_data["recentRepos"]["nodes"]:
        rname = repo["name"]
        if rname.lower() == USERNAME.lower():
            continue  # Skip auto-refresh profile bot commits
        hist = ((repo.get("defaultBranchRef") or {}).get("target") or {}).get("history", {}).get("nodes", [])
        for h in hist:
            msg = (h.get("messageHeadline") or "").strip()
            if not msg:
                continue
            commits.append((h.get("committedDate", ""), rname, msg))
    commits.sort(key=lambda x: x[0], reverse=True)
    out = []
    for _, rname, msg in commits[:limit]:
        line = f"{rname}: {msg}"
        if len(line) > 30:
            line = line[:29].rstrip() + "…"
        out.append(line)
    return out or ["aadya-portfolio: ship portfolio", "MernNimbus: update cache", "distress-study: add evals"]


def avatar_data_uri():
    path = ASSETS_DIR / "goofy-avatar.jpg"
    if not path.exists():
        return ""
    return "data:image/jpeg;base64," + base64.b64encode(path.read_bytes()).decode("ascii")


def make_room_svg(weather, commits, lang_counts):
    W, H = 900, 326
    now = dt.datetime.now(IST)
    hour = now.hour
    minute = now.minute
    w_label, w_kind = weather_label(weather["code"], weather["is_day"])

    # Sky palette matching live Bengaluru time of day
    if not weather["is_day"] or hour >= 19 or hour < 5:
        sky_top, sky_bot = "#0e1522", "#1a2536"
        is_night = True
    elif hour >= 17 or hour < 7:
        sky_top, sky_bot = "#3c435a", "#b57458"
        is_night = False
    else:
        sky_top, sky_bot = ("#465863", "#73868e") if w_kind in ("cloudy", "rain", "storm") else ("#5884a4", "#9ec0cf")
        is_night = False

    # Window weather elements (window area: x=92..210, y=92..192)
    win_fx = []
    if is_night:
        for sx, sy, sr in [(108, 108, 1.4), (132, 122, 1), (158, 104, 1.3), (192, 118, 1.1), (174, 140, 1)]:
            win_fx.append(
                f'<circle cx="{sx}" cy="{sy}" r="{sr}" fill="{CREAM}" opacity="0.8">'
                f'<animate attributeName="opacity" values="0.85;0.25;0.85" dur="{2.6 + (sx % 3):.1f}s" repeatCount="indefinite"/></circle>'
            )
        # Crescent moon
        win_fx.append(f'<circle cx="178" cy="116" r="11" fill="#f3e9c8"/>')
        win_fx.append(f'<circle cx="183" cy="112" r="9.5" fill="{sky_top}"/>')
    else:
        # Sun glow
        sun_op = "0.55" if w_kind in ("cloudy", "rain", "storm") else "0.95"
        win_fx.append(f'<circle cx="180" cy="116" r="13" fill="#f6d88b" opacity="{sun_op}"/>')

    if w_kind in ("cloudy", "rain", "storm"):
        win_fx.append(f"""
      <g fill="{ '#cfd6d9' if not is_night else '#4b5666' }" opacity="0.72">
        <g>
          <animateTransform attributeName="transform" type="translate" values="-8 0;16 0;-8 0" dur="14s" repeatCount="indefinite"/>
          <rect x="100" y="122" width="46" height="14" rx="7"/>
          <rect x="112" y="114" width="24" height="12" rx="6"/>
        </g>
        <g>
          <animateTransform attributeName="transform" type="translate" values="10 0;-12 0;10 0" dur="18s" repeatCount="indefinite"/>
          <rect x="150" y="138" width="48" height="12" rx="6"/>
          <rect x="162" y="131" width="22" height="10" rx="5"/>
        </g>
      </g>""")

    if w_kind in ("rain", "storm"):
        for ri, rx in enumerate([108, 126, 144, 162, 180, 196]):
            delay = f"{ri * 0.22:.2f}s"
            win_fx.append(
                f'<rect x="{rx}" y="94" width="1.6" height="11" rx="0.8" fill="#a8c9de" opacity="0.75">'
                f'<animate attributeName="y" values="94;186" dur="0.95s" begin="{delay}" repeatCount="indefinite"/>'
                f'</rect>'
            )

    # Distant Bengaluru skyline silhouette inside window
    win_fx.append(
        '<path d="M92 192 V170 H108 V160 H122 V174 H136 V152 H152 V172 H166 V164 H182 V176 H198 V162 H210 V192 Z" '
        f'fill="{"#0c1118" if is_night else "#2c383a"}" opacity="0.85"/>'
    )

    # Wall clock angles (center cx=772, cy=88)
    min_angle = minute * 6
    hr_angle = (hour % 12) * 30 + minute * 0.5

    # Monitor scrolling commits (screen interior: x=382..556, y=132..204)
    term_lines = ["$ git log --oneline"] + commits
    scroll_items = term_lines + term_lines[:4]
    line_svg = []
    for i, txt in enumerate(scroll_items):
        is_cmd = txt.startswith("$ ")
        col = "#79c0ff" if is_cmd else "#b1bac4"
        line_svg.append(
            f'<text x="388" y="{146 + i * 13}" font-family="{MONO}" font-size="8.0" fill="{col}">{esc(txt)}</text>'
        )
    scroll_dist = len(term_lines) * 13

    # Bookshelf books (one book per real public repo language)
    shelf_books = []
    bx = 640
    top_langs = lang_counts.most_common(7)
    max_c = top_langs[0][1] if top_langs else 1
    for i, (lang, cnt) in enumerate(top_langs):
        bw = 14 if i == 0 else (12 if cnt >= 2 else 10)
        bh = 24 + int((cnt / max_c) * 18)
        col = LANG_COLORS.get(lang, SAGE)
        shelf_books.append(
            f'<rect x="{bx}" y="{186 - bh}" width="{bw}" height="{bh}" rx="1.5" fill="{col}">'
            f'<title>{esc(lang)}: {cnt} repos</title></rect>'
            f'<rect x="{bx + 2}" y="{186 - bh + 5}" width="{max(2, bw - 4)}" height="2" fill="#ffffff" opacity="0.35"/>'
        )
        bx += bw + 4

    # Extra decorative leaning book + plant pot on shelf
    if bx < 780:
        shelf_books.append(f'<rect x="{bx + 8}" y="172" width="16" height="14" rx="2" fill="#8e6c56"/>')
        shelf_books.append(f'<ellipse cx="{bx + 16}" cy="168" rx="10" ry="6" fill="#61855c"/>')

    # Ambient steam particles above mug (mug center x=594, y=206)
    steam_svg = ""
    for si, (sx, dur, delay) in enumerate([(590, 2.4, 0.0), (596, 2.8, 0.9), (601, 2.6, 1.6)]):
        steam_svg += (
            f'<rect x="{sx}" y="198" width="2.2" height="6" rx="1.1" fill="{CREAM}" opacity="0">'
            f'<animate attributeName="y" values="199;178" dur="{dur}s" begin="{delay}s" repeatCount="indefinite"/>'
            f'<animate attributeName="opacity" values="0;0.5;0" dur="{dur}s" begin="{delay}s" repeatCount="indefinite"/>'
            f'</rect>'
        )

    time_str = now.strftime("%I:%M %p IST").lstrip("0")

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" role="img" aria-label="Aadya's live cozy dev room">
  <defs>
    <clipPath id="roomClip"><rect x="0.75" y="0.75" width="{W-1.5}" height="{H-1.5}" rx="18"/></clipPath>
    <clipPath id="winClip"><rect x="92" y="92" width="118" height="100" rx="2"/></clipPath>
    <clipPath id="scrClip"><rect x="382" y="132" width="176" height="72" rx="2"/></clipPath>
    <linearGradient id="skyGrad" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stop-color="{sky_top}"/>
      <stop offset="100%" stop-color="{sky_bot}"/>
    </linearGradient>
    <radialGradient id="lampLight" cx="50%" cy="15%" r="85%">
      <stop offset="0%" stop-color="{LAMP_GLOW}" stop-opacity="0.34"/>
      <stop offset="100%" stop-color="{LAMP_GLOW}" stop-opacity="0"/>
    </radialGradient>
    <linearGradient id="wallGrad" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stop-color="{WALL_TOP}"/>
      <stop offset="100%" stop-color="{WALL}"/>
    </linearGradient>
  </defs>

  <g clip-path="url(#roomClip)">
    <!-- Wall & wooden floor -->
    <rect x="0" y="0" width="{W}" height="276" fill="url(#wallGrad)"/>
    <rect x="0" y="276" width="{W}" height="50" fill="{FLOOR}"/>
    <rect x="0" y="272" width="{W}" height="6" fill="{FLOOR_TRIM}"/>

    <!-- Subtle floorboard lines -->
    <line x1="0" y1="296" x2="{W}" y2="296" stroke="#28221c" stroke-width="1"/>
    <line x1="180" y1="278" x2="180" y2="296" stroke="#28221c" stroke-width="1"/>
    <line x1="460" y1="296" x2="460" y2="326" stroke="#28221c" stroke-width="1"/>
    <line x1="720" y1="278" x2="720" y2="296" stroke="#28221c" stroke-width="1"/>

    <!-- Window with live Bengaluru sky & weather -->
    <rect x="84" y="84" width="134" height="116" rx="4" fill="#232a3a" stroke="#364057" stroke-width="2"/>
    <g clip-path="url(#winClip)">
      <rect x="92" y="92" width="118" height="100" fill="url(#skyGrad)"/>
      {''.join(win_fx)}
    </g>
    <!-- Window mullions & sill -->
    <line x1="151" y1="92" x2="151" y2="192" stroke="#1d2332" stroke-width="3.5"/>
    <line x1="92" y1="142" x2="210" y2="142" stroke="#1d2332" stroke-width="3.5"/>
    <rect x="78" y="198" width="146" height="8" rx="2" fill="#3a4052"/>
    <!-- Quiet live weather caption under sill -->
    <text x="151" y="220" text-anchor="middle" font-family="{MONO}" font-size="8.5" letter-spacing="0.8" fill="{SAGE_DIM}">BLR · {weather["temp"]}°C · {w_label}</text>

    <!-- Wall Name Plaque -->
    <rect x="336" y="48" width="268" height="44" rx="5" fill="#e6edf3" stroke="#384256" stroke-width="3"/>
    <rect x="342" y="54" width="256" height="32" rx="2" fill="#f3f6fa"/>
    <text x="470" y="76" text-anchor="middle" font-family="{MONO}" font-size="18.5" font-weight="700" letter-spacing="2.4" fill="#0d1117">AADYA SINGH</text>

    <!-- Live IST Wall Clock -->
    <circle cx="772" cy="88" r="28" fill="#dfd9c5" stroke="#454d42" stroke-width="4"/>
    <circle cx="772" cy="88" r="2" fill="#22251f"/>
    <line x1="772" y1="65" x2="772" y2="69" stroke="#4e4b42" stroke-width="2"/>
    <line x1="772" y1="107" x2="772" y2="111" stroke="#4e4b42" stroke-width="2"/>
    <line x1="749" y1="88" x2="753" y2="88" stroke="#4e4b42" stroke-width="2"/>
    <line x1="791" y1="88" x2="795" y2="88" stroke="#4e4b42" stroke-width="2"/>
    <line x1="772" y1="88" x2="772" y2="73" stroke="#26231d" stroke-width="2.6" stroke-linecap="round" transform="rotate({hr_angle:.1f} 772 88)"/>
    <line x1="772" y1="88" x2="772" y2="68" stroke="{TERRA}" stroke-width="1.8" stroke-linecap="round" transform="rotate({min_angle:.1f} 772 88)"/>
    <text x="772" y="130" text-anchor="middle" font-family="{MONO}" font-size="8" letter-spacing="0.6" fill="{SAGE_DIM}">{esc(time_str)}</text>

    <!-- Bookshelf holding one book per language -->
    <rect x="628" y="186" width="194" height="10" rx="2" fill="{DESK_TOP}"/>
    <rect x="634" y="196" width="10" height="8" fill="{DESK_LEG}"/>
    <rect x="806" y="196" width="10" height="8" fill="{DESK_LEG}"/>
    {''.join(shelf_books)}

    <!-- Warm Lamp Glow Cone -->
    <polygon points="326,144 358,144 388,218 296,218" fill="url(#lampLight)"/>

    <!-- Wooden Desk -->
    <rect x="292" y="218" width="338" height="12" rx="2" fill="{DESK_TOP}"/>
    <rect x="298" y="230" width="326" height="6" fill="{DESK_FRONT}"/>
    <rect x="306" y="236" width="14" height="58" fill="{DESK_LEG}"/>
    <rect x="602" y="236" width="14" height="58" fill="{DESK_LEG}"/>

    <!-- Desk Lamp -->
    <rect x="320" y="212" width="32" height="6" rx="2" fill="#2e332d"/>
    <rect x="334" y="154" width="4" height="58" fill="#5b6156"/>
    <polygon points="322,154 356,154 348,136 330,136" fill="{GOLD}"/>
    <rect x="326" y="154" width="26" height="3" fill="#fff4d1"/>

    <!-- Monitor with scrolling REAL commits -->
    <rect x="462" y="206" width="16" height="12" fill="#2a3244"/>
    <rect x="444" y="214" width="52" height="4" rx="1" fill="#3a455c"/>
    <rect x="374" y="124" width="192" height="88" rx="6" fill="#262f42" stroke="#404c66" stroke-width="2"/>
    <rect x="382" y="132" width="176" height="72" rx="2" fill="#0d1320"/>
    <g clip-path="url(#scrClip)">
      <g>
        <animateTransform attributeName="transform" type="translate" from="0 0" to="0 -{scroll_dist}" dur="{max(10, len(term_lines) * 2.2):.1f}s" repeatCount="indefinite"/>
        {''.join(line_svg)}
      </g>
    </g>
    <!-- Subtle blinking status LED -->
    <circle cx="556" cy="208" r="1.6" fill="#58a6ff">
      <animate attributeName="opacity" values="1;0.3;1" dur="2s" repeatCount="indefinite"/>
    </circle>

    <!-- Ceramic Mug + rising steam -->
    {steam_svg}
    <rect x="584" y="202" width="20" height="16" rx="2" fill="{CREAM}"/>
    <rect x="604" y="205" width="5" height="9" rx="2" fill="none" stroke="{CREAM}" stroke-width="2.5"/>
    <rect x="584" y="202" width="20" height="3" fill="#6f4e37"/>

    <!-- Cozy Desk Chair -->
    <rect x="438" y="246" width="64" height="12" rx="4" fill="#353d37"/>
    <rect x="466" y="258" width="8" height="28" fill="#282f2a"/>
    <rect x="446" y="286" width="48" height="6" rx="3" fill="#282f2a"/>
    <rect x="446" y="292" width="6" height="6" rx="2" fill="#1c211d"/>
    <rect x="488" y="292" width="6" height="6" rx="2" fill="#1c211d"/>

    <!-- Potted pixel plant (between window and desk — zero overlap with weather label) -->
    <g transform="translate(36 0)">
      <rect x="196" y="254" width="38" height="30" rx="3" fill="#9a5c44"/>
      <rect x="192" y="248" width="46" height="8" rx="2" fill="#b46e52"/>
      <g>
        <rect x="213" y="220" width="4" height="28" fill="#4f744b"/>
        <rect x="196" y="226" width="18" height="9" rx="4" fill="#669160"/>
        <rect x="216" y="218" width="18" height="9" rx="4" fill="#77a370"/>
        <rect x="200" y="212" width="15" height="8" rx="4" fill="#5e8758"/>
        <animateTransform attributeName="transform" type="rotate" values="-1.5 215 248;1.5 215 248;-1.5 215 248" dur="5.5s" repeatCount="indefinite"/>
      </g>
    </g>

    <!-- Cute sleeping cream duck curled on the floor (right) -->
    <g transform="translate(716 266)">
      <ellipse cx="22" cy="14" rx="24" ry="12" fill="#f0e7d1"/>
      <circle cx="44" cy="6" r="10" fill="#f0e7d1"/>
      <path d="M52 5 L61 8 L52 11 Z" fill="#d9825b"/>
      <!-- Closed sleepy eye -->
      <path d="M44 5 Q47 8 50 5" stroke="#2c261f" stroke-width="1.6" fill="none" stroke-linecap="round"/>
      <!-- Folded wing -->
      <ellipse cx="20" cy="14" rx="12" ry="6" fill="#d9ceaf"/>
      <!-- Tiny sleeping Zzz -->
      <text x="58" y="-2" font-family="{MONO}" font-size="9" fill="{SAGE_MUTED}" opacity="0">z
        <animate attributeName="y" values="-2;-18" dur="3.2s" repeatCount="indefinite"/>
        <animate attributeName="opacity" values="0;0.85;0" dur="3.2s" repeatCount="indefinite"/>
      </text>
      <text x="65" y="-10" font-family="{MONO}" font-size="11" fill="{SAGE}" opacity="0">z
        <animate attributeName="y" values="-10;-28" dur="3.2s" begin="1.1s" repeatCount="indefinite"/>
        <animate attributeName="opacity" values="0;0.85;0" dur="3.2s" begin="1.1s" repeatCount="indefinite"/>
      </text>
    </g>
  </g>

  <rect x="0.75" y="0.75" width="{W-1.5}" height="{H-1.5}" rx="18" fill="none" stroke="{BORDER}" stroke-width="1.4"/>
</svg>
"""


def make_about_svg(stats):
    W, H = 900, 148
    av = avatar_data_uri()
    av_el = ""
    if av:
        av_el = f"""
  <clipPath id="avSq"><rect x="752" y="24" width="100" height="100" rx="16"/></clipPath>
  <rect x="748" y="20" width="108" height="108" rx="19" fill="#202621" stroke="{BORDER}" stroke-width="1.2"/>
  <image href="{av}" x="752" y="24" width="100" height="100" clip-path="url(#avSq)" preserveAspectRatio="xMidYMid slice"/>"""

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" role="img" aria-label="About Aadya Singh">
  <rect x="0.75" y="0.75" width="{W-1.5}" height="{H-1.5}" rx="16" fill="{CARD}" stroke="{BORDER}" stroke-width="1.2"/>
  <text x="42" y="38" font-family="{MONO}" font-size="10" letter-spacing="1.4" fill="#6fb981">&gt; ABOUT</text>
  <text x="42" y="68" font-family="{SANS}" font-size="23" font-weight="700" fill="{CREAM}">Aadya Singh</text>
  <text x="42" y="92" font-family="{SANS}" font-size="13.5" fill="{SAGE_MUTED}">CS undergrad at Scaler &amp; BITS Pilani — learning by building.</text>
  <text x="42" y="111" font-family="{SANS}" font-size="13" fill="#768390">Shipping web apps, exploring LLMs, and disappearing into fiction.</text>
  <text x="42" y="131" font-family="{MONO}" font-size="10" fill="{SAGE_DIM}">Bengaluru · Class of 2029 · {stats["repos"]} repositories · {stats["total"]} contributions</text>
  {av_el}
</svg>
"""


def make_stats_svg(stats):
    W, H = 900, 82
    items = [
        (str(stats["total"]), "CONTRIBUTIONS", CREAM),
        (str(stats["repos"]), "PUBLIC REPOS", CREAM),
        (str(stats["max_day"]), "BUSIEST DAY", CREAM),
        (f"{stats['streak']}D", "BEST STREAK", CREAM),
    ]
    cw = W / len(items)
    cells = []
    for i, (val, lbl, col) in enumerate(items):
        x = i * cw
        if i > 0:
            cells.append(f'<line x1="{x:.1f}" y1="18" x2="{x:.1f}" y2="{H-18}" stroke="{BORDER}" stroke-width="1"/>')
        cells.append(
            f'<text x="{x + 36:.1f}" y="44" font-family="{MONO}" font-size="26" font-weight="700" fill="{col}">{esc(val)}</text>'
            f'<text x="{x + 36:.1f}" y="62" font-family="{MONO}" font-size="9.5" letter-spacing="1.2" fill="{SAGE_DIM}">{esc(lbl)}</text>'
        )

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" role="img" aria-label="GitHub statistics">
  <rect x="0.75" y="0.75" width="{W-1.5}" height="{H-1.5}" rx="14" fill="{CARD}" stroke="{BORDER}" stroke-width="1.2"/>
  {''.join(cells)}
</svg>
"""


def heat_color(count: int) -> str:
    if count <= 0:
        return "#192130"
    if count <= 2:
        return "#1d4e78"
    if count <= 5:
        return "#3178c6"
    if count <= 10:
        return "#79c0ff"
    return "#f2c15c"  # warm lamp-gold peak days


def make_contrib_svg(user_data):
    """Animated midnight-navy contribution graph with a diagonal shimmer wave and tiny strolling duck."""
    W, H = 900, 186
    cal = user_data["contributionsCollection"]["contributionCalendar"]
    total = cal["totalContributions"]
    weeks = cal["weeks"][-53:]

    cell = 11.4
    gap = 3.5
    step = cell + gap
    start_x = 56
    start_y = 58

    cells = []
    months = []
    seen = set()
    for wi, w in enumerate(weeks):
        cx = start_x + wi * step
        wdays = w["contributionDays"]
        if wdays:
            d0 = dt.date.fromisoformat(wdays[0]["date"])
            mk = (d0.year, d0.month)
            if d0.day <= 7 and mk not in seen:
                seen.add(mk)
                months.append(
                    f'<text x="{cx:.1f}" y="{start_y - 9}" font-family="{MONO}" font-size="8.6" fill="{SAGE_DIM}">{d0.strftime("%b")}</text>'
                )
        for di, d in enumerate(wdays):
            cnt = d["contributionCount"]
            col = heat_color(cnt)
            cy = start_y + di * step
            if cnt > 0:
                delay = (wi * 0.11 + di * 0.09) % 4.5
                anim = (
                    f'<animate attributeName="opacity" values="1;0.58;1" '
                    f'dur="3.6s" begin="{delay:.2f}s" repeatCount="indefinite"/>'
                )
            else:
                anim = ""
            cells.append(
                f'<rect x="{cx:.1f}" y="{cy:.1f}" width="{cell}" height="{cell}" rx="2.6" fill="{col}">'
                f'<title>{d["date"]}: {cnt} contributions</title>{anim}</rect>'
            )

    # Legend
    lx = 748
    ramp = ["#192130", "#1d4e78", "#3178c6", "#79c0ff", "#f2c15c"]
    legend = [f'<text x="{lx - 29}" y="174" font-family="{MONO}" font-size="8" fill="{SAGE_DIM}">LESS</text>']
    for i, c in enumerate(ramp):
        legend.append(f'<rect x="{lx + i * 14}" y="166" width="10" height="10" rx="2" fill="{c}"/>')
    legend.append(f'<text x="{lx + 75}" y="174" font-family="{MONO}" font-size="8" fill="{SAGE_DIM}">MORE</text>')

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" role="img" aria-label="Animated GitHub contribution graph">
  <defs>
    <clipPath id="cgClip"><rect x="0.75" y="0.75" width="{W-1.5}" height="{H-1.5}" rx="14"/></clipPath>
    <linearGradient id="sweepGrad" x1="0" y1="0" x2="1" y2="0">
      <stop offset="0%" stop-color="#79c0ff" stop-opacity="0"/>
      <stop offset="50%" stop-color="#79c0ff" stop-opacity="0.16"/>
      <stop offset="100%" stop-color="#79c0ff" stop-opacity="0"/>
    </linearGradient>
  </defs>
  <g clip-path="url(#cgClip)">
    <rect x="0.75" y="0.75" width="{W-1.5}" height="{H-1.5}" rx="14" fill="{CARD}"/>
    <text x="42" y="32" font-family="{MONO}" font-size="10" letter-spacing="1.4" fill="#6fb981">&gt; CONTRIBUTIONS</text>
    <text x="858" y="32" text-anchor="end" font-family="{MONO}" font-size="9.5" fill="{SAGE_DIM}">{total} in the last 12 months</text>

    {''.join(months)}
    <text x="42" y="{start_y + 22}" text-anchor="end" font-family="{MONO}" font-size="8" fill="{SAGE_DIM}">M</text>
    <text x="42" y="{start_y + 52}" text-anchor="end" font-family="{MONO}" font-size="8" fill="{SAGE_DIM}">W</text>
    <text x="42" y="{start_y + 82}" text-anchor="end" font-family="{MONO}" font-size="8" fill="{SAGE_DIM}">F</text>
    {''.join(cells)}

    <!-- Soft ambient light sweep across the graph -->
    <rect x="-120" y="{start_y - 2}" width="110" height="104" fill="url(#sweepGrad)" pointer-events="none">
      <animate attributeName="x" values="-120;920;920" keyTimes="0;0.78;1" dur="7.5s" repeatCount="indefinite"/>
    </rect>

    <!-- Cute tiny cream duck strolling along the bottom rail -->
    <g transform="translate(0 164)">
      <g>
        <animateTransform attributeName="transform" type="translate" from="40 0" to="680 0" dur="22s" repeatCount="indefinite"/>
        <g>
          <animateTransform attributeName="transform" type="translate" values="0 0;0 -2;0 0" dur="0.75s" repeatCount="indefinite"/>
          <ellipse cx="0" cy="4" rx="8" ry="5.5" fill="#f0e7d1"/>
          <circle cx="6.5" cy="-1.5" r="4.5" fill="#f0e7d1"/>
          <path d="M10.5 -2.5 L15 -0.8 L10.5 0.6 Z" fill="#d9825b"/>
          <circle cx="7.8" cy="-2.2" r="0.9" fill="#181e28"/>
          <ellipse cx="-1" cy="4.2" rx="4.2" ry="2.2" fill="#d9ceaf"/>
        </g>
      </g>
    </g>

    {''.join(legend)}
  </g>
  <rect x="0.75" y="0.75" width="{W-1.5}" height="{H-1.5}" rx="14" fill="none" stroke="{BORDER}" stroke-width="1.2"/>
</svg>
"""


def main():
    CARDS_DIR.mkdir(parents=True, exist_ok=True)
    # Clean out previous card styles
    for old in ["hero.svg", "bento.svg", "flappy-duck.svg", "stack.svg", "projects.svg", "heatmap.svg", "analytics.svg", "shooter.svg"]:
        p = CARDS_DIR / old
        if p.exists():
            p.unlink()

    weather = fetch_weather()
    user_data, repos = fetch_github()
    stats = compute_stats(user_data)
    commits = extract_commits(user_data, limit=7)

    lang_counts = Counter()
    for r in repos:
        if not r.get("fork") and r.get("language"):
            lang_counts[r["language"]] += 1

    outputs = {
        "room.svg": make_room_svg(weather, commits, lang_counts),
        "about.svg": make_about_svg(stats),
        "stats.svg": make_stats_svg(stats),
        "contrib.svg": make_contrib_svg(user_data),
    }
    for name, content in outputs.items():
        (CARDS_DIR / name).write_text(content, encoding="utf-8")
        print(f"Wrote {name} ({len(content.encode('utf-8')) // 1024} KB)")


if __name__ == "__main__":
    main()
