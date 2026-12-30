#!/usr/bin/env python3
"""Generate cohesive, animated sage-and-moss editorial SVG profile cards for AadyaGoraya."""

import base64
import datetime as dt
import html
import json
import os
import urllib.request
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CARDS_DIR = ROOT / "cards"
ASSETS_DIR = ROOT / "assets"
USERNAME = "AadyaGoraya"

# Palette — mirrors aadya-portfolio-five.vercel.app
BG = "#161a15"
CARD = "#1c211b"
CARD_ALT = "#222820"
BORDER = "#313a2f"
BORDER_SOFT = "#283026"
CREAM = "#f2efe6"
SAGE = "#bcc3ad"
SAGE_BRIGHT = "#d2dac3"
SAGE_MUTED = "#8e9886"
SAGE_DIM = "#5d6857"
TERRA = "#d46a5f"
BLUSH = "#df9fa9"
GOLD = "#d9c27a"

SERIF = "Georgia, 'Iowan Old Style', 'Palatino Linotype', serif"
SANS = "-apple-system, BlinkMacSystemFont, 'Segoe UI', Helvetica, Arial, sans-serif"
MONO = "ui-monospace, SFMono-Regular, 'SF Mono', Menlo, Consolas, monospace"

# 5-step sage-to-terracotta heatmap ramp
HEAT_COLORS = ["#242a22", "#47563f", "#738862", "#bcc3ad", "#d46a5f"]


def esc(text: str) -> str:
    return html.escape(str(text), quote=True)


def heat_level(count: int) -> int:
    if count <= 0:
        return 0
    if count <= 2:
        return 1
    if count <= 5:
        return 2
    if count <= 10:
        return 3
    return 4


def fetch_live_data():
    token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
    snap_user = ROOT / "scripts" / "_snapshot_user.json"
    snap_repos = ROOT / "scripts" / "_snapshot_repos.json"

    if token:
        query = """
        query($login: String!) {
          user(login: $login) {
            login
            publicRepos: repositories(privacy: PUBLIC, isFork: false) { totalCount }
            followers { totalCount }
            contributionsCollection {
              totalCommitContributions
              totalPullRequestContributions
              totalIssueContributions
              contributionCalendar {
                totalContributions
                weeks {
                  contributionDays { date contributionCount }
                }
              }
            }
          }
        }
        """
        req = urllib.request.Request(
            "https://api.github.com/graphql",
            data=json.dumps({"query": query, "variables": {"login": USERNAME}}).encode(),
            headers={
                "Authorization": f"bearer {token}",
                "Content-Type": "application/json",
                "User-Agent": "AadyaGoraya-profile-cards",
            },
        )
        with urllib.request.urlopen(req, timeout=20) as resp:
            user_data = json.loads(resp.read().decode())["data"]["user"]

        rreq = urllib.request.Request(
            f"https://api.github.com/users/{USERNAME}/repos?per_page=100&type=owner",
            headers={
                "Authorization": f"bearer {token}",
                "Accept": "application/vnd.github+json",
                "User-Agent": "AadyaGoraya-profile-cards",
            },
        )
        with urllib.request.urlopen(rreq, timeout=20) as resp:
            repos_data = json.loads(resp.read().decode())
        return user_data, repos_data

    if snap_user.exists() and snap_repos.exists():
        user_data = json.loads(snap_user.read_text())["data"]["user"]
        repos_data = json.loads(snap_repos.read_text())
        return user_data, repos_data

    raise RuntimeError("No GITHUB_TOKEN env var and no local snapshot JSON found.")


def compute_streaks(days):
    longest = 0
    run = 0
    longest_range = ("", "")
    run_start = ""
    for d in days:
        if d["contributionCount"] > 0:
            if run == 0:
                run_start = d["date"]
            run += 1
            if run > longest:
                longest = run
                longest_range = (run_start, d["date"])
        else:
            run = 0

    # Current streak counting backwards from today (allowing today to be 0 if yesterday was active)
    current = 0
    idx = len(days) - 1
    if idx >= 0 and days[idx]["contributionCount"] == 0:
        idx -= 1
    while idx >= 0 and days[idx]["contributionCount"] > 0:
        current += 1
        idx -= 1

    return current, longest, longest_range


def avatar_data_uri():
    path = ASSETS_DIR / "avatar-circle.jpg"
    if not path.exists():
        return ""
    b64 = base64.b64encode(path.read_bytes()).decode("ascii")
    return f"data:image/jpeg;base64,{b64}"


def svg_card_defs(extra=""):
    return f"""
  <defs>
    <linearGradient id="cardBg" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0%" stop-color="#1e241d"/>
      <stop offset="100%" stop-color="#151914"/>
    </linearGradient>
    <radialGradient id="sageGlow" cx="85%" cy="35%" r="55%">
      <stop offset="0%" stop-color="#bcc3ad" stop-opacity="0.14"/>
      <stop offset="100%" stop-color="#bcc3ad" stop-opacity="0"/>
    </radialGradient>
    <radialGradient id="terraGlow" cx="10%" cy="90%" r="48%">
      <stop offset="0%" stop-color="#d46a5f" stop-opacity="0.09"/>
      <stop offset="100%" stop-color="#d46a5f" stop-opacity="0"/>
    </radialGradient>
    <pattern id="dotGrid" width="22" height="22" patternUnits="userSpaceOnUse">
      <circle cx="1.5" cy="1.5" r="0.85" fill="#bcc3ad" fill-opacity="0.075"/>
    </pattern>
    {extra}
  </defs>"""


def make_hero_svg():
    av = avatar_data_uri()
    W, H = 900, 300
    phrases = [
        "→ building real things &amp; figuring it out as I go",
        "→ shipping Well-Being @ SST &amp; NIMBUS",
        "→ The Neighbourhood or Gracie Abrams. No in-between.",
        "→ reading &amp; disappearing into a fictional universe",
        "→ trying things I&#39;m probably underqualified for",
    ]
    phrase_nodes = []
    dur = 17.5
    slot = dur / len(phrases)
    for i, ph in enumerate(phrases):
        if i == 0:
            t_hold = (slot - 0.55) / dur
            t_out = slot / dur
            values = "1;1;0;0;1"
            kt = f"0;{t_hold:.3f};{t_out:.3f};0.975;1"
            init_op = "1"
        else:
            t_start = (i * slot) / dur
            t_in = (i * slot + 0.55) / dur
            t_hold = ((i + 1) * slot - 0.55) / dur
            t_out = ((i + 1) * slot) / dur
            values = "0;0;1;1;0;0"
            kt = f"0;{t_start:.3f};{t_in:.3f};{t_hold:.3f};{t_out:.3f};1"
            init_op = "0"
        phrase_nodes.append(
            f'<text x="64" y="218" font-family="{MONO}" font-size="12.5" fill="{SAGE_BRIGHT}" opacity="{init_op}">'
            f'{ph}'
            f'<animate attributeName="opacity" values="{values}" keyTimes="{kt}" dur="{dur}s" repeatCount="indefinite"/>'
            f'</text>'
        )

    avatar_block = ""
    if av:
        avatar_block = f"""
  <g>
    <circle cx="728" cy="150" r="102" fill="#232a21" stroke="{SAGE}" stroke-opacity="0.35" stroke-width="1.5"/>
    <circle cx="728" cy="150" r="112" fill="none" stroke="{SAGE}" stroke-opacity="0.16" stroke-dasharray="4 6" stroke-width="1">
      <animateTransform attributeName="transform" type="rotate" from="0 728 150" to="360 728 150" dur="42s" repeatCount="indefinite"/>
    </circle>
    <clipPath id="avClip">
      <circle cx="728" cy="150" r="95"/>
    </clipPath>
    <image href="{av}" x="633" y="55" width="190" height="190" clip-path="url(#avClip)" preserveAspectRatio="xMidYMid slice"/>
  </g>"""

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" role="img" aria-label="Hey, I'm Aadya">
  {svg_card_defs()}
  <rect x="0.75" y="0.75" width="{W-1.5}" height="{H-1.5}" rx="20" fill="url(#cardBg)" stroke="{BORDER}" stroke-width="1.5"/>
  <rect x="1" y="1" width="{W-2}" height="{H-2}" rx="20" fill="url(#dotGrid)"/>
  <rect x="1" y="1" width="{W-2}" height="{H-2}" rx="20" fill="url(#sageGlow)"/>
  <rect x="1" y="1" width="{W-2}" height="{H-2}" rx="20" fill="url(#terraGlow)"/>

  <!-- Corner mono labels -->
  <circle cx="48" cy="42" r="3.5" fill="{TERRA}">
    <animate attributeName="opacity" values="1;0.35;1" dur="2.8s" repeatCount="indefinite"/>
  </circle>
  <text x="60" y="46" font-family="{MONO}" font-size="10.5" letter-spacing="1.6" fill="{SAGE_MUTED}">AADYA SINGH · BENGALURU · CLASS OF 2029</text>

  <!-- Main editorial serif title -->
  <text x="46" y="118" font-family="{SERIF}" font-size="54" fill="{CREAM}" letter-spacing="-0.8">Hey, I&#39;m <tspan font-style="italic" fill="{SAGE_BRIGHT}">Aadya.</tspan></text>

  <!-- Calm human subtitle -->
  <text x="48" y="152" font-family="{SANS}" font-size="14.5" fill="#d0d4c9">CS undergrad at Scaler School of Technology &amp; BITS Pilani.</text>
  <text x="48" y="174" font-family="{SANS}" font-size="14.5" fill="{SAGE_MUTED}">Shipping web apps, poking at LLM distress evals, and learning by building.</text>

  <!-- Animated cycling status pill -->
  <rect x="46" y="196" width="510" height="34" rx="17" fill="#232921" stroke="{BORDER}" stroke-width="1"/>
  {''.join(phrase_nodes)}

  <!-- Subtle bottom metadata chips -->
  <rect x="46" y="248" width="132" height="26" rx="13" fill="#222820" stroke="{BORDER_SOFT}"/>
  <text x="112" y="265" text-anchor="middle" font-family="{MONO}" font-size="10" fill="{SAGE_BRIGHT}" letter-spacing="0.6">55-MEMBER LEAD</text>

  <rect x="188" y="248" width="150" height="26" rx="13" fill="#222820" stroke="{BORDER_SOFT}"/>
  <text x="263" y="265" text-anchor="middle" font-family="{MONO}" font-size="10" fill="{SAGE_BRIGHT}" letter-spacing="0.6">GDG DEVFEST VOL.</text>

  <rect x="348" y="248" width="138" height="26" rx="13" fill="#222820" stroke="{BORDER_SOFT}"/>
  <text x="417" y="265" text-anchor="middle" font-family="{MONO}" font-size="10" fill="{BLUSH}" letter-spacing="0.6">PEER RESPONDER</text>

  <!-- Floating playful sparkles around avatar -->
  <g fill="{GOLD}">
    <path d="M622 68 l3 7 7 3 -7 3 -3 7 -3 -7 -7 -3 7 -3 z" opacity="0.9">
      <animateTransform attributeName="transform" type="scale" values="1;1.22;1" additive="sum" dur="3.4s" repeatCount="indefinite"/>
      <animate attributeName="opacity" values="0.9;0.45;0.9" dur="3.4s" repeatCount="indefinite"/>
    </path>
  </g>
  <g fill="{BLUSH}">
    <path d="M844 102 l2.2 5.2 5.2 2.2 -5.2 2.2 -2.2 5.2 -2.2 -5.2 -5.2 -2.2 5.2 -2.2 z" opacity="0.85">
      <animate attributeName="opacity" values="0.85;0.3;0.85" dur="4.1s" repeatCount="indefinite"/>
    </path>
  </g>
  <circle cx="826" cy="236" r="4" fill="{SAGE}" opacity="0.7">
    <animate attributeName="cy" values="236;228;236" dur="4.8s" repeatCount="indefinite"/>
  </circle>

  {avatar_block}
</svg>
"""


def make_stack_svg():
    W, H = 900, 268
    groups = [
        ("LANGUAGES", [
            ("Python", "#7ca36c"), ("Java", "#d46a5f"), ("TypeScript", "#85a8c4"),
            ("JavaScript", "#d9c27a"), ("SQL", "#9aa896"), ("HTML / CSS", "#df9fa9"),
        ]),
        ("FRAMEWORKS & UI", [
            ("Next.js 15", "#f2efe6"), ("React", "#8cc0cf"), ("Node.js", "#8fb379"),
            ("Express.js", "#bcc3ad"), ("Tailwind CSS", "#85b6be"), ("ShadCN UI", "#d5d8ce"),
            ("Recharts", "#d48a7e"),
        ]),
        ("DATABASES & APIS", [
            ("MongoDB", "#7ea872"), ("PostgreSQL", "#84a4c4"), ("MySQL", "#c9aa76"),
            ("REST APIs", "#bcc3ad"), ("JWT Auth", "#d46a5f"), ("Zod", "#8ba2cf"),
        ]),
        ("TOOLS, TESTING & AI", [
            ("Git / GitHub", "#e08774"), ("Vercel", "#f2efe6"), ("Jest", "#c97a82"),
            ("Pytest", "#85a8c4"), ("ESLint", "#a694cf"), ("Vite", "#d9c27a"),
            ("Cursor", "#c8d3b5"), ("AI Agents & LLMs", "#df9fa9"),
        ]),
    ]

    rows_svg = []
    y = 92
    for label, items in groups:
        rows_svg.append(
            f'<text x="44" y="{y + 18}" font-family="{MONO}" font-size="9.5" letter-spacing="1.2" fill="{SAGE_MUTED}">{esc(label)}</text>'
        )
        x = 186
        for name, dot in items:
            pw = max(62, int(len(name) * 6.55 + 24))
            rows_svg.append(
                f'<rect x="{x}" y="{y}" width="{pw}" height="28" rx="8" fill="#232921" stroke="{BORDER_SOFT}" stroke-width="1"/>'
                f'<circle cx="{x + 11}" cy="{y + 14}" r="3.2" fill="{dot}"/>'
                f'<text x="{x + 19}" y="{y + 18}" font-family="{SANS}" font-size="11.2" fill="{CREAM}">{esc(name)}</text>'
            )
            x += pw + 7
        y += 41

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" role="img" aria-label="Tech stack">
  {svg_card_defs()}
  <rect x="0.75" y="0.75" width="{W-1.5}" height="{H-1.5}" rx="20" fill="url(#cardBg)" stroke="{BORDER}" stroke-width="1.5"/>
  <rect x="1" y="1" width="{W-2}" height="{H-2}" rx="20" fill="url(#dotGrid)"/>
  <text x="44" y="38" font-family="{MONO}" font-size="10" letter-spacing="1.6" fill="{SAGE_MUTED}">// TECH ARSENAL</text>
  <text x="856" y="38" text-anchor="end" font-family="{MONO}" font-size="10" letter-spacing="1.2" fill="{SAGE_DIM}">{sum(len(g[1]) for g in groups)} TOOLS</text>
  <text x="44" y="68" font-family="{SERIF}" font-size="30" fill="{CREAM}">Tools I <tspan font-style="italic" fill="{SAGE_BRIGHT}">build with.</tspan></text>
  <line x1="44" y1="80" x2="856" y2="80" stroke="{BORDER_SOFT}" stroke-width="1"/>
  {''.join(rows_svg)}
</svg>
"""


def make_projects_svg():
    W, H = 900, 224
    cards = [
        {
            "idx": "01",
            "title": "Well-Being @ SST",
            "tag": "NEXT.JS 15 · TS",
            "desc1": "Campus mental health portal adopted",
            "desc2": "under Scaler Innovation Labs.",
            "metric": "~300 visitors · 17 worksheets",
            "accent": BLUSH,
        },
        {
            "idx": "02",
            "title": "NIMBUS",
            "tag": "MERN · JEST",
            "desc1": "Weather-aware mood playlists with",
            "desc2": "caching, Canvas FX &amp; forecasts.",
            "metric": "145 tracks · 13 Jest tests",
            "accent": GOLD,
        },
        {
            "idx": "03",
            "title": "LLM Eval Pipeline",
            "tag": "PYTHON · PYTEST",
            "desc1": "Explicit vs. indirect student distress",
            "desc2": "across local 3B models &amp; judge.",
            "metric": "180 outputs · p = 0.003",
            "accent": SAGE_BRIGHT,
        },
    ]

    inner = []
    cw = 262
    gap = 16
    start_x = 41
    for i, c in enumerate(cards):
        x = start_x + i * (cw + gap)
        inner.append(
            f'<rect x="{x}" y="86" width="{cw}" height="114" rx="14" fill="#222820" stroke="{BORDER}" stroke-width="1"/>'
            f'<circle cx="{x + 20}" cy="108" r="3.2" fill="{c["accent"]}"/>'
            f'<text x="{x + 30}" y="112" font-family="{MONO}" font-size="9.5" letter-spacing="1" fill="{SAGE_MUTED}">{c["idx"]} · {c["tag"]}</text>'
            f'<text x="{x + 17}" y="138" font-family="{SERIF}" font-size="22" fill="{CREAM}">{esc(c["title"])}</text>'
            f'<text x="{x + 17}" y="157" font-family="{SANS}" font-size="11.2" fill="#bfc6b8">{c["desc1"]}</text>'
            f'<text x="{x + 17}" y="172" font-family="{SANS}" font-size="11.2" fill="#bfc6b8">{c["desc2"]}</text>'
            f'<text x="{x + 17}" y="191" font-family="{MONO}" font-size="9.5" fill="{c["accent"]}">{esc(c["metric"])}</text>'
        )

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" role="img" aria-label="Featured projects">
  {svg_card_defs()}
  <rect x="0.75" y="0.75" width="{W-1.5}" height="{H-1.5}" rx="20" fill="url(#cardBg)" stroke="{BORDER}" stroke-width="1.5"/>
  <rect x="1" y="1" width="{W-2}" height="{H-2}" rx="20" fill="url(#dotGrid)"/>
  <text x="44" y="38" font-family="{MONO}" font-size="10" letter-spacing="1.6" fill="{SAGE_MUTED}">// SELECTED WORK</text>
  <text x="856" y="38" text-anchor="end" font-family="{MONO}" font-size="10" letter-spacing="1.2" fill="{SAGE_DIM}">LINKS BELOW ↓</text>
  <text x="44" y="68" font-family="{SERIF}" font-size="30" fill="{CREAM}">Three things I&#39;ve <tspan font-style="italic" fill="{SAGE_BRIGHT}">built &amp; shipped.</tspan></text>
  {''.join(inner)}
</svg>
"""


def make_heatmap_svg(weeks, total_contribs):
    W, H = 900, 214
    cell = 11.6
    gap = 3.2
    step = cell + gap
    start_x = 58
    start_y = 94

    cells = []
    month_labels = []
    seen_months = set()
    for wi, w in enumerate(weeks[-53:]):
        cx = start_x + wi * step
        days = w["contributionDays"]
        if days:
            d0 = dt.date.fromisoformat(days[0]["date"])
            mkey = (d0.year, d0.month)
            if d0.day <= 7 and mkey not in seen_months:
                seen_months.add(mkey)
                month_labels.append(
                    f'<text x="{cx:.1f}" y="{start_y - 10}" font-family="{MONO}" font-size="9" fill="{SAGE_DIM}">{d0.strftime("%b")}</text>'
                )
        for di, d in enumerate(days):
            cnt = d["contributionCount"]
            lvl = heat_level(cnt)
            color = HEAT_COLORS[lvl]
            cy = start_y + di * step
            anim = ""
            if lvl >= 3:
                delay = (wi % 12) * 0.28
                anim = f'<animate attributeName="opacity" values="1;0.68;1" dur="3.6s" begin="{delay:.2f}s" repeatCount="indefinite"/>'
            cells.append(
                f'<rect x="{cx:.1f}" y="{cy:.1f}" width="{cell}" height="{cell}" rx="2.6" fill="{color}">'
                f'<title>{d["date"]}: {cnt} contributions</title>{anim}</rect>'
            )

    # Legend
    lx = 746
    legend = [f'<text x="{lx - 28}" y="198" font-family="{MONO}" font-size="8.5" fill="{SAGE_DIM}">LESS</text>']
    for i, c in enumerate(HEAT_COLORS):
        legend.append(f'<rect x="{lx + i * 14}" y="190" width="10" height="10" rx="2" fill="{c}"/>')
    legend.append(f'<text x="{lx + 75}" y="198" font-family="{MONO}" font-size="8.5" fill="{SAGE_DIM}">MORE</text>')

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" role="img" aria-label="GitHub contribution heatmap">
  {svg_card_defs()}
  <rect x="0.75" y="0.75" width="{W-1.5}" height="{H-1.5}" rx="20" fill="url(#cardBg)" stroke="{BORDER}" stroke-width="1.5"/>
  <rect x="1" y="1" width="{W-2}" height="{H-2}" rx="20" fill="url(#dotGrid)"/>
  <text x="44" y="36" font-family="{MONO}" font-size="10" letter-spacing="1.6" fill="{SAGE_MUTED}">// CONTRIBUTION CYCLE</text>
  <rect x="742" y="21" width="116" height="22" rx="11" fill="#232a21" stroke="{BORDER_SOFT}"/>
  <circle cx="755" cy="32" r="3" fill="{SAGE_BRIGHT}">
    <animate attributeName="opacity" values="1;0.3;1" dur="2.4s" repeatCount="indefinite"/>
  </circle>
  <text x="765" y="35.5" font-family="{MONO}" font-size="8.5" letter-spacing="0.8" fill="{SAGE_BRIGHT}">AUTO-UPDATED</text>
  <text x="44" y="66" font-family="{SERIF}" font-size="29" fill="{CREAM}">Every commit, <tspan font-style="italic" fill="{SAGE_BRIGHT}">in sage.</tspan></text>
  <text x="856" y="65" text-anchor="end" font-family="{MONO}" font-size="11" fill="{SAGE_MUTED}">{total_contribs} contributions · last 12 mo</text>
  {''.join(month_labels)}
  <text x="42" y="{start_y + 23}" text-anchor="end" font-family="{MONO}" font-size="8.5" fill="{SAGE_DIM}">M</text>
  <text x="42" y="{start_y + 53}" text-anchor="end" font-family="{MONO}" font-size="8.5" fill="{SAGE_DIM}">W</text>
  <text x="42" y="{start_y + 83}" text-anchor="end" font-family="{MONO}" font-size="8.5" fill="{SAGE_DIM}">F</text>
  {''.join(cells)}
  {''.join(legend)}
</svg>
"""


def make_analytics_svg(user_data, repos_data, days):
    W, H = 900, 286
    total = user_data["contributionsCollection"]["contributionCalendar"]["totalContributions"]
    public_repos = user_data["publicRepos"]["totalCount"]
    active_days = sum(1 for d in days if d["contributionCount"] > 0)
    busiest = max(d["contributionCount"] for d in days) if days else 0
    current_streak, longest_streak, _ = compute_streaks(days)

    # Monthly bar aggregation (last 12 months)
    monthly = defaultdict(int)
    for d in days:
        ym = d["date"][:7]
        monthly[ym] += d["contributionCount"]
    months = sorted(monthly.keys())[-12:]
    mvals = [monthly[m] for m in months]
    max_m = max(mvals) if mvals and max(mvals) > 0 else 1

    bars_svg = []
    chart_x, chart_y, chart_h = 44, 134, 108
    bar_w, bar_gap = 26, 11
    for i, m in enumerate(months):
        val = monthly[m]
        bh = max(4 if val > 0 else 2, (val / max_m) * chart_h)
        bx = chart_x + i * (bar_w + bar_gap)
        by = chart_y + chart_h - bh
        is_peak = val == max_m and val > 0
        fill = TERRA if is_peak else (SAGE_BRIGHT if val > 0 else "#2a3128")
        mlabel = dt.date.fromisoformat(m + "-01").strftime("%b")[0:3]
        bars_svg.append(
            f'<rect x="{bx}" y="{by:.1f}" width="{bar_w}" height="{bh:.1f}" rx="5" fill="{fill}">'
            f'<title>{m}: {val}</title></rect>'
        )
        if is_peak:
            bars_svg.append(
                f'<text x="{bx + bar_w/2:.1f}" y="{by - 6:.1f}" text-anchor="middle" font-family="{MONO}" font-size="9" fill="{TERRA}">{val}</text>'
            )
        bars_svg.append(
            f'<text x="{bx + bar_w/2:.1f}" y="{chart_y + chart_h + 15}" text-anchor="middle" font-family="{MONO}" font-size="8.5" fill="{SAGE_DIM}">{mlabel}</text>'
        )

    # Top languages by non-fork public repo count
    lang_counts = Counter()
    for r in repos_data:
        if not r.get("fork") and r.get("language"):
            lang_counts[r["language"]] += 1
    top_langs = lang_counts.most_common(5)
    total_lang = sum(c for _, c in top_langs) or 1
    lang_colors = {
        "HTML": "#df9fa9",
        "JavaScript": "#d9c27a",
        "Python": "#7ca36c",
        "TypeScript": "#85a8c4",
        "Java": "#d46a5f",
        "CSS": "#b4a3d6",
        "Jupyter Notebook": "#d9a066",
    }
    lang_svg = []
    ly = 132
    for name, cnt in top_langs:
        pct = cnt / total_lang
        bw = max(6, pct * 318)
        repo_word = "repo" if cnt == 1 else "repos"
        col = lang_colors.get(name, SAGE)
        lang_svg.append(
            f'<text x="536" y="{ly + 11}" font-family="{SANS}" font-size="11.5" fill="{CREAM}">{esc(name)}</text>'
            f'<text x="854" y="{ly + 11}" text-anchor="end" font-family="{MONO}" font-size="9.5" fill="{SAGE_MUTED}">{cnt} {repo_word} · {int(round(pct*100))}%</text>'
            f'<rect x="536" y="{ly + 18}" width="318" height="6" rx="3" fill="#272e25"/>'
            f'<rect x="536" y="{ly + 18}" width="{bw:.1f}" height="6" rx="3" fill="{col}"/>'
        )
        ly += 30

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" role="img" aria-label="GitHub analytics and streaks">
  {svg_card_defs()}
  <rect x="0.75" y="0.75" width="{W-1.5}" height="{H-1.5}" rx="20" fill="url(#cardBg)" stroke="{BORDER}" stroke-width="1.5"/>
  <rect x="1" y="1" width="{W-2}" height="{H-2}" rx="20" fill="url(#dotGrid)"/>

  <text x="44" y="36" font-family="{MONO}" font-size="10" letter-spacing="1.6" fill="{SAGE_MUTED}">// MOMENTUM &amp; SIGNALS</text>
  <text x="44" y="66" font-family="{SERIF}" font-size="29" fill="{CREAM}">{total} contributions <tspan font-style="italic" fill="{SAGE_BRIGHT}">&amp; counting.</tspan></text>

  <!-- Right-top metric strip -->
  <g font-family="{MONO}" text-anchor="end">
    <text x="615" y="54" font-family="{SERIF}" font-size="26" fill="{CREAM}">{public_repos}</text>
    <text x="615" y="68" font-size="8.5" letter-spacing="0.8" fill="{SAGE_DIM}">PUBLIC REPOS</text>

    <text x="700" y="54" font-family="{SERIF}" font-size="26" fill="{CREAM}">{longest_streak}d</text>
    <text x="700" y="68" font-size="8.5" letter-spacing="0.8" fill="{SAGE_DIM}">BEST STREAK</text>

    <text x="780" y="54" font-family="{SERIF}" font-size="26" fill="{TERRA}">{busiest}</text>
    <text x="780" y="68" font-size="8.5" letter-spacing="0.8" fill="{SAGE_DIM}">BUSIEST DAY</text>

    <text x="856" y="54" font-family="{SERIF}" font-size="26" fill="{SAGE_BRIGHT}">{active_days}</text>
    <text x="856" y="68" font-size="8.5" letter-spacing="0.8" fill="{SAGE_DIM}">ACTIVE DAYS</text>
  </g>

  <line x1="44" y1="88" x2="856" y2="88" stroke="{BORDER_SOFT}" stroke-width="1"/>
  <line x1="504" y1="106" x2="504" y2="262" stroke="{BORDER_SOFT}" stroke-width="1"/>

  <text x="44" y="114" font-family="{MONO}" font-size="9.5" letter-spacing="1.2" fill="{SAGE_MUTED}">MONTHLY CADENCE</text>
  <line x1="44" y1="{chart_y + chart_h}" x2="480" y2="{chart_y + chart_h}" stroke="{BORDER_SOFT}" stroke-width="1"/>
  {''.join(bars_svg)}

  <text x="536" y="114" font-family="{MONO}" font-size="9.5" letter-spacing="1.2" fill="{SAGE_MUTED}">REPOS BY LANGUAGE (CURRENT: {current_streak}D STREAK)</text>
  {''.join(lang_svg)}
</svg>
"""


def make_shooter_svg(weeks):
    """Animated retro starfighter blasting Aadya's real GitHub contribution blocks."""
    W, H = 900, 236
    cell = 11.5
    gap = 3.2
    step = cell + gap
    start_x = 58
    start_y = 58

    # Stars in the dark moss sky
    stars = []
    for i in range(42):
        sx = (i * 197 + 31) % (W - 40) + 20
        sy = (i * 89 + 19) % (H - 40) + 20
        sr = 0.7 + (i % 3) * 0.45
        op = 0.18 + (i % 4) * 0.1
        stars.append(f'<circle cx="{sx}" cy="{sy}" r="{sr:.2f}" fill="{SAGE_BRIGHT}" opacity="{op:.2f}"/>')

    # Real active contribution blocks
    blocks = []
    targets_x = []
    for wi, w in enumerate(weeks[-53:]):
        cx = start_x + wi * step
        for di, d in enumerate(w["contributionDays"]):
            cnt = d["contributionCount"]
            if cnt > 0:
                lvl = heat_level(cnt)
                col = HEAT_COLORS[lvl]
                cy = start_y + di * step
                if len(targets_x) < 12 and wi % 3 == 0:
                    targets_x.append((cx + cell / 2, cy + cell / 2))
                blocks.append(
                    f'<rect x="{cx:.1f}" y="{cy:.1f}" width="{cell}" height="{cell}" rx="2.4" fill="{col}">'
                    f'<animate attributeName="opacity" values="1;1;0.18;1" dur="9s" begin="{(wi * 0.14 + di * 0.08):.2f}s" repeatCount="indefinite"/>'
                    f'</rect>'
                )

    # Pick patrol positions across real commit columns
    ship_xs = [t[0] for t in targets_x] if targets_x else [220, 450, 680, 450]
    ship_vals = ";".join(f"{x - 450:.1f},0" for x in (ship_xs + [ship_xs[0]]))

    # Laser bolts fired straight up from the moving ship (same synchronized transform!)
    lasers = []
    for li in range(3):
        delay = f"{li * 0.45:.2f}s"
        lasers.append(
            f'<rect x="-1.5" y="-26" width="3" height="14" rx="1.5" fill="{TERRA if li == 1 else GOLD}" opacity="0">'
            f'<animate attributeName="y" values="-18;-146;-146" dur="1.35s" begin="{delay}" repeatCount="indefinite"/>'
            f'<animate attributeName="opacity" values="0;1;0.9;0" keyTimes="0;0.08;0.85;1" dur="1.35s" begin="{delay}" repeatCount="indefinite"/>'
            f'</rect>'
        )

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" role="img" aria-label="Animated contribution shooter game">
  {svg_card_defs()}
  <rect x="0.75" y="0.75" width="{W-1.5}" height="{H-1.5}" rx="20" fill="#121611" stroke="{BORDER}" stroke-width="1.5"/>
  {''.join(stars)}
  <text x="44" y="34" font-family="{MONO}" font-size="9.5" letter-spacing="1.5" fill="{SAGE_MUTED}">// COMMIT INVADERS</text>
  <text x="856" y="34" text-anchor="end" font-family="{MONO}" font-size="9.5" letter-spacing="1" fill="{SAGE_DIM}">PLAYING ON REAL CONTRIBUTIONS</text>
  {''.join(blocks)}
  <!-- Crisp pixel-inspired starfighter with synchronized lasers -->
  <g transform="translate(450 198)">
    <g>
      <animateTransform attributeName="transform" type="translate" values="{ship_vals}" dur="9s" repeatCount="indefinite"/>
      {''.join(lasers)}
      <polygon points="0,-12 5,-2 13,5 13,9 5,6 0,9 -5,6 -13,9 -13,5 -5,-2" fill="{SAGE_BRIGHT}"/>
      <rect x="-2" y="-5" width="4" height="6" rx="1" fill="{TERRA}"/>
      <rect x="-3" y="9" width="6" height="4" rx="2" fill="{GOLD}">
        <animate attributeName="height" values="4;8;4" dur="0.35s" repeatCount="indefinite"/>
      </rect>
    </g>
  </g>
</svg>
"""


def main():
    CARDS_DIR.mkdir(parents=True, exist_ok=True)
    user_data, repos_data = fetch_live_data()
    weeks = user_data["contributionsCollection"]["contributionCalendar"]["weeks"]
    days = [d for w in weeks for d in w["contributionDays"]]
    total_contribs = user_data["contributionsCollection"]["contributionCalendar"]["totalContributions"]

    outputs = {
        "hero.svg": make_hero_svg(),
        "stack.svg": make_stack_svg(),
        "projects.svg": make_projects_svg(),
        "heatmap.svg": make_heatmap_svg(weeks, total_contribs),
        "analytics.svg": make_analytics_svg(user_data, repos_data, days),
        "shooter.svg": make_shooter_svg(weeks),
    }
    for name, content in outputs.items():
        path = CARDS_DIR / name
        path.write_text(content, encoding="utf-8")
        print(f"Wrote {name} ({len(content.encode('utf-8')) // 1024} KB)")


if __name__ == "__main__":
    main()
