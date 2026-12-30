#!/usr/bin/env python3
"""Generate 3 clean, minimal sage-and-moss SVG cards for AadyaGoraya's GitHub profile."""

import base64
import datetime as dt
import html
import json
import os
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CARDS_DIR = ROOT / "cards"
ASSETS_DIR = ROOT / "assets"
USERNAME = "AadyaGoraya"

# Calm sage & deep moss editorial palette (matches aadya-portfolio-five.vercel.app)
CARD = "#171b16"
BORDER = "#2a3228"
RULE = "#252c23"
CREAM = "#f2efe6"
SAGE = "#bcc3ad"
SAGE_BRIGHT = "#d3dbc4"
SAGE_MUTED = "#899382"
SAGE_DIM = "#576252"
TERRA = "#d46a5f"
DUCK_BODY = "#f2ead6"
DUCK_WING = "#ddd2b7"
DUCK_BEAK = "#d9825b"
PIPE_FILL = "#3e4c37"
PIPE_CAP = "#506147"
PIPE_HI = "#677c5b"

SERIF = "Georgia, 'Iowan Old Style', 'Palatino Linotype', serif"
SANS = "-apple-system, BlinkMacSystemFont, 'Segoe UI', Helvetica, Arial, sans-serif"
MONO = "ui-monospace, SFMono-Regular, 'SF Mono', Menlo, Consolas, monospace"

HEAT_COLORS = ["#222820", "#42503a", "#6f845e", "#bcc3ad", "#d46a5f"]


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
    if token:
        query = """
        query($login: String!) {
          user(login: $login) {
            publicRepos: repositories(privacy: PUBLIC, isFork: false) { totalCount }
            contributionsCollection {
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
            return json.loads(resp.read().decode())["data"]["user"]

    # Fallback local snapshot if testing offline
    snap = ROOT / "scripts" / "_snapshot_user.json"
    if snap.exists():
        return json.loads(snap.read_text())["data"]["user"]
    raise RuntimeError("Set GITHUB_TOKEN to fetch live GitHub contribution data.")


def avatar_data_uri():
    path = ASSETS_DIR / "avatar-circle.jpg"
    if not path.exists():
        return ""
    return "data:image/jpeg;base64," + base64.b64encode(path.read_bytes()).decode("ascii")


def make_hero_svg():
    W, H = 900, 232
    av = avatar_data_uri()
    avatar_el = ""
    if av:
        avatar_el = f"""
  <circle cx="752" cy="116" r="78" fill="#21271f" stroke="{SAGE}" stroke-opacity="0.32" stroke-width="1.2"/>
  <clipPath id="avClip"><circle cx="752" cy="116" r="73"/></clipPath>
  <image href="{av}" x="679" y="43" width="146" height="146" clip-path="url(#avClip)" preserveAspectRatio="xMidYMid slice"/>"""

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" role="img" aria-label="Hey, I'm Aadya">
  <rect x="0.75" y="0.75" width="{W-1.5}" height="{H-1.5}" rx="18" fill="{CARD}" stroke="{BORDER}" stroke-width="1.2"/>
  <text x="52" y="54" font-family="{MONO}" font-size="10" letter-spacing="1.6" fill="{SAGE_MUTED}">BENGALURU · CLASS OF 2029</text>
  <text x="50" y="122" font-family="{SERIF}" font-size="54" fill="{CREAM}" letter-spacing="-0.8">Hey, I&#39;m <tspan font-style="italic" fill="{SAGE_BRIGHT}">Aadya.</tspan></text>
  <text x="52" y="158" font-family="{SANS}" font-size="14.5" fill="{SAGE_MUTED}">CS undergrad at Scaler &amp; BITS Pilani — learning by building.</text>
  <text x="52" y="182" font-family="{SANS}" font-size="13.5" fill="{SAGE_DIM}">Mostly shipping web apps, experimenting with LLMs, and disappearing into fiction.</text>
  {avatar_el}
</svg>
"""


def make_bento_svg(user_data):
    W, H = 900, 266
    cal = user_data["contributionsCollection"]["contributionCalendar"]
    total = cal["totalContributions"]
    weeks = cal["weeks"]
    days = [d for w in weeks for d in w["contributionDays"]]
    public_repos = user_data["publicRepos"]["totalCount"]
    active_days = sum(1 for d in days if d["contributionCount"] > 0)
    busiest = max(d["contributionCount"] for d in days) if days else 0

    # Clean spacious heatmap
    cell = 11.4
    gap = 3.5
    step = cell + gap
    start_x = 56
    start_y = 104

    cells = []
    months = []
    seen = set()
    for wi, w in enumerate(weeks[-53:]):
        cx = start_x + wi * step
        wdays = w["contributionDays"]
        if wdays:
            d0 = dt.date.fromisoformat(wdays[0]["date"])
            mk = (d0.year, d0.month)
            if d0.day <= 7 and mk not in seen:
                seen.add(mk)
                months.append(
                    f'<text x="{cx:.1f}" y="{start_y - 10}" font-family="{MONO}" font-size="8.8" fill="{SAGE_DIM}">{d0.strftime("%b")}</text>'
                )
        for di, d in enumerate(wdays):
            cnt = d["contributionCount"]
            col = HEAT_COLORS[heat_level(cnt)]
            cy = start_y + di * step
            cells.append(
                f'<rect x="{cx:.1f}" y="{cy:.1f}" width="{cell}" height="{cell}" rx="2.6" fill="{col}">'
                f'<title>{d["date"]}: {cnt}</title></rect>'
            )

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" role="img" aria-label="GitHub contributions and stack">
  <rect x="0.75" y="0.75" width="{W-1.5}" height="{H-1.5}" rx="18" fill="{CARD}" stroke="{BORDER}" stroke-width="1.2"/>

  <!-- Minimal top row -->
  <text x="52" y="50" font-family="{SERIF}" font-size="30" fill="{CREAM}">{total} contributions <tspan font-style="italic" fill="{SAGE_BRIGHT}">this year.</tspan></text>

  <g text-anchor="end">
    <text x="692" y="45" font-family="{SERIF}" font-size="24" fill="{CREAM}">{public_repos}</text>
    <text x="692" y="59" font-family="{MONO}" font-size="8.5" letter-spacing="0.9" fill="{SAGE_DIM}">REPOS</text>

    <text x="772" y="45" font-family="{SERIF}" font-size="24" fill="{TERRA}">{busiest}</text>
    <text x="772" y="59" font-family="{MONO}" font-size="8.5" letter-spacing="0.9" fill="{SAGE_DIM}">MAX DAY</text>

    <text x="848" y="45" font-family="{SERIF}" font-size="24" fill="{SAGE_BRIGHT}">{active_days}</text>
    <text x="848" y="59" font-family="{MONO}" font-size="8.5" letter-spacing="0.9" fill="{SAGE_DIM}">ACTIVE DAYS</text>
  </g>

  <line x1="52" y1="74" x2="848" y2="74" stroke="{RULE}" stroke-width="1"/>
  {''.join(months)}
  {''.join(cells)}

  <line x1="52" y1="220" x2="848" y2="220" stroke="{RULE}" stroke-width="1"/>
  <text x="52" y="244" font-family="{MONO}" font-size="9.5" letter-spacing="1.1" fill="{SAGE_DIM}">STACK</text>
  <text x="116" y="244" font-family="{SANS}" font-size="11.8" fill="{SAGE_MUTED}">Python · Java · TypeScript · JavaScript · Next.js 15 · React · Node.js · Express · MongoDB · PostgreSQL · Jest · Pytest · Cursor</text>
</svg>
"""


def make_flappy_duck_svg():
    """Minimal, cozy animated Flappy Duck gliding smoothly through sage pipes."""
    W, H = 900, 224
    dur = 8.0

    def pipe_pair(idx, gap_y, gap_h, delay):
        pw = 46
        cap_w = 54
        cap_h = 12
        top_h = gap_y - gap_h / 2
        bot_y = gap_y + gap_h / 2
        bot_h = H - 22 - bot_y
        return f"""
    <g>
      <animateTransform attributeName="transform" type="translate" from="960 0" to="-90 0" dur="{dur}s" begin="-{delay:.2f}s" repeatCount="indefinite"/>
      <!-- Top pipe -->
      <rect x="4" y="0" width="{pw}" height="{max(8, top_h - cap_h):.1f}" fill="{PIPE_FILL}" rx="2"/>
      <rect x="8" y="0" width="8" height="{max(8, top_h - cap_h):.1f}" fill="{PIPE_HI}" opacity="0.26"/>
      <rect x="0" y="{top_h - cap_h:.1f}" width="{cap_w}" height="{cap_h}" rx="4" fill="{PIPE_CAP}"/>
      <!-- Bottom pipe -->
      <rect x="4" y="{bot_y + cap_h:.1f}" width="{pw}" height="{max(8, bot_h - cap_h):.1f}" fill="{PIPE_FILL}" rx="2"/>
      <rect x="8" y="{bot_y + cap_h:.1f}" width="8" height="{max(8, bot_h - cap_h):.1f}" fill="{PIPE_HI}" opacity="0.26"/>
      <rect x="0" y="{bot_y:.1f}" width="{cap_w}" height="{cap_h}" rx="4" fill="{PIPE_CAP}"/>
    </g>"""

    # Pipe travel is 1050px in 8.0s (~131.25 px/s); duck sits at x=210 (arrives after ~750px -> 5.71s into each pipe's cycle)
    pipes_cfg = [
        (0, 108, 76, 0.0),   # gap centered at y=108
        (1, 86,  76, 2.0),   # higher gap
        (2, 126, 76, 4.0),   # lower gap
        (3, 100, 76, 6.0),   # mid gap
    ]
    pipes_svg = "".join(pipe_pair(*cfg) for cfg in pipes_cfg)

    # Compute exact duck y path synced to pass cleanly through every pipe gap center at x=210!
    # At t=0: pipe0 is at x=960, pipe1=697, pipe2=435, pipe3=172 (just passed!).
    # Exact times when each pipe center (x+27) crosses x=210:
    # pipe_x(t) = 960 - 1050 * ((t + delay) % 8) / 8
    # crossing when (t + delay) % 8 = (960 + 27 - 210) / 131.25 = 5.92s
    crossings = [
        (0.00, 102),
        (1.92, 126),  # pipe 2 (delay=4.0) -> (1.92+4)=5.92
        (2.45, 118),
        (3.92, 86),   # pipe 1 (delay=2.0) -> (3.92+2)=5.92
        (4.55, 96),
        (5.92, 108),  # pipe 0 (delay=0.0) -> 5.92
        (6.65, 112),
        (7.92, 100),  # pipe 3 (delay=6.0) -> (7.92+6)%8=5.92
        (8.00, 102),
    ]
    y_vals = ";".join(f"{y}" for _, y in crossings)
    y_kt = ";".join(f"{t/dur:.3f}" for t, _ in crossings)
    rot_vals = "0;10;-14;-10;8;4;-6;0;0"

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" role="img" aria-label="Flappy Duck animation">
  <defs>
    <clipPath id="gameClip">
      <rect x="0.75" y="0.75" width="{W-1.5}" height="{H-1.5}" rx="18"/>
    </clipPath>
    <linearGradient id="skyGrad" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stop-color="#191e18"/>
      <stop offset="100%" stop-color="#21281f"/>
    </linearGradient>
  </defs>

  <g clip-path="url(#gameClip)">
    <rect x="0" y="0" width="{W}" height="{H}" fill="url(#skyGrad)"/>

    <!-- Soft drifting sage clouds -->
    <g fill="{SAGE}" opacity="0.065">
      <g>
        <animateTransform attributeName="transform" type="translate" from="940 0" to="-220 0" dur="28s" repeatCount="indefinite"/>
        <rect x="0" y="42" width="120" height="22" rx="11"/>
        <rect x="26" y="30" width="64" height="20" rx="10"/>
      </g>
      <g>
        <animateTransform attributeName="transform" type="translate" from="940 0" to="-220 0" dur="36s" begin="-14s" repeatCount="indefinite"/>
        <rect x="0" y="88" width="96" height="18" rx="9"/>
        <rect x="18" y="79" width="52" height="16" rx="8"/>
      </g>
    </g>

    <!-- Scrolling moss pipes -->
    {pipes_svg}

    <!-- Subtle ground line -->
    <rect x="0" y="{H-22}" width="{W}" height="22" fill="#232b20"/>
    <line x1="0" y1="{H-22}" x2="{W}" y2="{H-22}" stroke="#394433" stroke-width="1.5"/>

    <!-- Minimal Flappy Duck gliding smoothly through pipe gaps -->
    <g transform="translate(210 0)">
      <g>
        <animateTransform attributeName="transform" type="translate"
          values="{';'.join(f'0 {y}' for _, y in crossings)}"
          keyTimes="{y_kt}" dur="{dur}s" calcMode="spline"
          keySplines="{';'.join('0.45 0 0.55 1' for _ in range(len(crossings)-1))}"
          repeatCount="indefinite"/>
        <g>
          <animateTransform attributeName="transform" type="rotate"
            values="{rot_vals}" keyTimes="{y_kt}" dur="{dur}s" repeatCount="indefinite"/>
          <!-- Duck tail tuft -->
          <path d="M-19 1 Q-25 -3 -22 -7 Q-18 -4 -14 -4 Z" fill="{DUCK_BODY}"/>
          <!-- Round cozy body -->
          <ellipse cx="-2" cy="3" rx="18" ry="13.5" fill="{DUCK_BODY}"/>
          <!-- Head -->
          <circle cx="11" cy="-7" r="10.5" fill="{DUCK_BODY}"/>
          <!-- Little crest feather -->
          <path d="M9 -17 Q6 -23 11 -21 Q13 -24 14 -17" fill="{DUCK_WING}"/>
          <!-- Beak -->
          <path d="M20 -9 L30 -6 L20 -2 Z" fill="{DUCK_BEAK}"/>
          <!-- Eye -->
          <circle cx="14.5" cy="-9" r="2.1" fill="#1b2019"/>
          <circle cx="15.2" cy="-9.7" r="0.7" fill="#ffffff"/>
          <!-- Rosy cheek -->
          <circle cx="12" cy="-3.5" r="2.3" fill="#df9fa9" opacity="0.55"/>
          <!-- Flapping wing -->
          <g transform="translate(-4 2)">
            <ellipse cx="0" cy="0" rx="9" ry="5.5" fill="{DUCK_WING}">
              <animateTransform attributeName="transform" type="rotate" values="-22;28;-22" dur="0.48s" repeatCount="indefinite"/>
            </ellipse>
          </g>
        </g>
      </g>
    </g>

    <!-- Quiet corner caption -->
    <text x="24" y="28" font-family="{MONO}" font-size="9.5" letter-spacing="1.4" fill="{SAGE_DIM}">FLAPPY DUCK</text>
    <text x="876" y="28" text-anchor="end" font-family="{MONO}" font-size="9.5" letter-spacing="1.2" fill="{SAGE_DIM}">NO BUGS WERE HARMED</text>
  </g>

  <rect x="0.75" y="0.75" width="{W-1.5}" height="{H-1.5}" rx="18" fill="none" stroke="{BORDER}" stroke-width="1.2"/>
</svg>
"""


def main():
    CARDS_DIR.mkdir(parents=True, exist_ok=True)
    # Remove old cluttered cards if present
    for old in ["stack.svg", "projects.svg", "heatmap.svg", "analytics.svg", "shooter.svg"]:
        p = CARDS_DIR / old
        if p.exists():
            p.unlink()

    user_data = fetch_live_data()
    outputs = {
        "hero.svg": make_hero_svg(),
        "bento.svg": make_bento_svg(user_data),
        "flappy-duck.svg": make_flappy_duck_svg(),
    }
    for name, content in outputs.items():
        (CARDS_DIR / name).write_text(content, encoding="utf-8")
        print(f"Wrote {name} ({len(content.encode('utf-8')) // 1024} KB)")


if __name__ == "__main__":
    main()
