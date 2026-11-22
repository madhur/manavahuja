# Chess Portfolio Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Replace the placeholder site with a chess-themed dark portfolio for Manav, fed by an auto-syncing Lichess + Chess.com data file.

**Architecture:** A stdlib-only Python script normalises both platforms' public APIs into `data/chess.json`. A static page (HTML/CSS/vanilla JS) renders that JSON plus hand-edited `data/achievements.json`. A scheduled GitHub Action runs the script and pushes changes.

**Tech Stack:** Python 3 (stdlib, unittest), vanilla JS, GitHub Actions, GitHub Pages.

## Global Constraints

- Lichess user: `manav_ahuja` (API returns username `Manav_ahuja`). Chess.com user: `manavahuja25`.
- Never publish: Lichess bio/location ("Burger avenue"), Chess.com handle `tuffkidfr`.
- Hero text: "Manav Ahuja" / "Age 11 · One World International School · Bengaluru".
- No build step; no Bootstrap/jQuery CDN. Python stdlib only. Send User-Agent `manavahuja-portfolio-sync`.
- API/network failure keeps last good data and exits 0.
- `CNAME` and `manavahuja.jpg` stay untouched.

---

### Task 1: Sync script (normalisers + fetch + tests)

**Files:**
- Create: `scripts/sync.py`, `tests/test_sync.py`
- Create (output): `data/chess.json`

**Interfaces:**
- Produces: `norm_lichess_game(raw: dict, me: str) -> dict`, `norm_chesscom_game(raw: dict, me: str) -> dict`, `lichess_summary(user: dict) -> dict`, `chesscom_summary(stats: dict) -> dict`, `merge_recent(*lists, limit=10) -> list`, `main() -> int`.
- Game dict shape: `{platform, url, date (ISO UTC), opponent, opponent_rating (int|None), color ("white"|"black"), result ("W"|"L"|"D"), time_class, opening (str|None)}`.
- Summary shape: `{profile_url, ratings: [{mode, rating, games, provisional}], record: {win, loss, draw}}`.

- [ ] **Step 1: Write failing tests**

```python
# tests/test_sync.py
import os, sys, unittest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts"))
import sync

LI = {"id": "abc", "createdAt": 1700000000000, "speed": "rapid", "winner": "white",
      "status": "mate", "opening": {"name": "Italian Game"},
      "players": {"white": {"user": {"name": "Manav_ahuja"}, "rating": 1160},
                  "black": {"user": {"name": "rival"}, "rating": 1200}}}
CC = {"url": "https://www.chess.com/game/live/1", "end_time": 1700000000, "time_class": "rapid",
      "white": {"username": "manavahuja25", "result": "checkmated", "rating": 1100},
      "black": {"username": "foe", "result": "win", "rating": 1120},
      "pgn": '[ECOUrl "https://www.chess.com/openings/Sicilian-Defense-Open"]'}

class T(unittest.TestCase):
    def test_lichess_loss_and_win(self):
        g = sync.norm_lichess_game(LI, "manav_ahuja")
        self.assertEqual((g["result"], g["color"], g["opponent"]), ("W", "white", "rival"))
        self.assertEqual(g["url"], "https://lichess.org/abc")
        self.assertEqual(g["opening"], "Italian Game")
        LI2 = dict(LI, winner="black")
        self.assertEqual(sync.norm_lichess_game(LI2, "manav_ahuja")["result"], "L")
        LI3 = {k: v for k, v in LI.items() if k != "winner"}
        self.assertEqual(sync.norm_lichess_game(LI3, "manav_ahuja")["result"], "D")

    def test_chesscom(self):
        g = sync.norm_chesscom_game(CC, "manavahuja25")
        self.assertEqual((g["result"], g["color"], g["opponent"]), ("L", "white", "foe"))
        self.assertEqual(g["opening"], "Sicilian Defense Open")
        self.assertTrue(g["date"].startswith("2023-11-14"))

    def test_merge(self):
        a = [{"date": "2024-01-02T00:00:00Z"}, {"date": "2024-01-01T00:00:00Z"}]
        b = [{"date": "2024-01-03T00:00:00Z"}]
        m = sync.merge_recent(a, b, limit=2)
        self.assertEqual([x["date"][:10] for x in m], ["2024-01-03", "2024-01-02"])

    def test_lichess_summary_hides_profile(self):
        u = {"username": "Manav_ahuja", "url": "https://lichess.org/@/Manav_ahuja",
             "perfs": {"rapid": {"games": 20, "rating": 1161, "prov": False},
                       "blitz": {"games": 0, "rating": 1500, "prov": True}},
             "count": {"win": 31, "loss": 33, "draw": 1},
             "profile": {"location": "secret"}}
        s = sync.lichess_summary(u)
        self.assertEqual(s["ratings"], [{"mode": "rapid", "rating": 1161, "games": 20, "provisional": False}])
        self.assertNotIn("secret", str(s))
        self.assertEqual(s["record"], {"win": 31, "loss": 33, "draw": 1})

    def test_chesscom_summary(self):
        st = {"chess_rapid": {"last": {"rating": 1117}, "record": {"win": 5, "loss": 4, "draw": 1}},
              "chess_daily": {"last": {"rating": 889}, "record": {"win": 21, "loss": 25, "draw": 1}},
              "tactics": {"highest": {"rating": 1500}}}
        s = sync.chesscom_summary(st)
        self.assertEqual({r["mode"] for r in s["ratings"]}, {"rapid", "daily"})
        self.assertEqual(s["record"], {"win": 26, "loss": 29, "draw": 2})

if __name__ == "__main__":
    unittest.main()
```

- [ ] **Step 2: Run to verify failure**

Run: `python3 -m unittest tests.test_sync -v` (from repo root; add empty `tests/__init__.py` if needed)
Expected: ERROR — `No module named 'sync'`.

- [ ] **Step 3: Implement `scripts/sync.py`**

```python
#!/usr/bin/env python3
"""Sync Manav's Lichess + Chess.com data into data/chess.json (stdlib only)."""
import json, os, re, sys, urllib.request, urllib.error
from datetime import datetime, timezone

LICHESS_USER = "manav_ahuja"
CHESSCOM_USER = "manavahuja25"
UA = "manavahuja-portfolio-sync"
OUT = os.path.join(os.path.dirname(__file__), "..", "data", "chess.json")
CC_MODES = ["rapid", "blitz", "bullet", "daily"]
CC_WIN = {"win"}
CC_DRAW = {"agreed", "repetition", "stalemate", "insufficient", "50move", "timevsinsufficient"}


def iso(ts):
    return datetime.fromtimestamp(ts, tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def norm_lichess_game(raw, me):
    p = raw["players"]
    color = "white" if (p["white"].get("user") or {}).get("name", "").lower() == me.lower() else "black"
    opp = p["black" if color == "white" else "white"]
    winner = raw.get("winner")
    result = "D" if winner is None else ("W" if winner == color else "L")
    return {"platform": "lichess", "url": "https://lichess.org/" + raw["id"],
            "date": iso(raw["createdAt"] / 1000),
            "opponent": (opp.get("user") or {}).get("name") or "Anonymous",
            "opponent_rating": opp.get("rating"), "color": color, "result": result,
            "time_class": raw.get("speed"), "opening": (raw.get("opening") or {}).get("name")}


def norm_chesscom_game(raw, me):
    color = "white" if raw["white"]["username"].lower() == me.lower() else "black"
    mine, opp = raw[color], raw["black" if color == "white" else "white"]
    r = mine["result"]
    result = "W" if r in CC_WIN else ("D" if r in CC_DRAW else "L")
    m = re.search(r'\[ECOUrl "[^"]*/openings/([^"]+)"\]', raw.get("pgn", ""))
    opening = m.group(1).replace("-", " ") if m else None
    return {"platform": "chesscom", "url": raw["url"], "date": iso(raw["end_time"]),
            "opponent": opp["username"], "opponent_rating": opp.get("rating"),
            "color": color, "result": result, "time_class": raw.get("time_class"),
            "opening": opening}


def lichess_summary(user):
    ratings = [{"mode": k, "rating": v["rating"], "games": v["games"], "provisional": bool(v.get("prov"))}
               for k, v in user.get("perfs", {}).items() if v.get("games", 0) > 0 and k != "puzzle"]
    ratings.sort(key=lambda r: -r["games"])
    c = user.get("count", {})
    return {"profile_url": user.get("url", "https://lichess.org/@/" + LICHESS_USER), "ratings": ratings,
            "record": {"win": c.get("win", 0), "loss": c.get("loss", 0), "draw": c.get("draw", 0)}}


def chesscom_summary(stats):
    ratings, rec = [], {"win": 0, "loss": 0, "draw": 0}
    for mode in CC_MODES:
        s = stats.get("chess_" + mode)
        if not s:
            continue
        ratings.append({"mode": mode, "rating": s["last"]["rating"], "provisional": False,
                        "games": sum(s["record"].values())})
        for k in rec:
            rec[k] += s["record"].get(k, 0)
    return {"profile_url": "https://www.chess.com/member/" + CHESSCOM_USER, "ratings": ratings, "record": rec}


def merge_recent(*lists, limit=10):
    allg = [g for l in lists for g in l]
    return sorted(allg, key=lambda g: g["date"], reverse=True)[:limit]


def get(url, accept="application/json"):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": accept})
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.read().decode()


def fetch_lichess():
    user = json.loads(get("https://lichess.org/api/user/" + LICHESS_USER))
    out = lichess_summary(user)
    body = get(f"https://lichess.org/api/games/user/{user['username']}?max=10&opening=true",
               "application/x-ndjson")
    out["recent"] = [norm_lichess_game(json.loads(l), LICHESS_USER) for l in body.splitlines() if l.strip()]
    return out


def fetch_chesscom():
    out = chesscom_summary(json.loads(get(f"https://api.chess.com/pub/player/{CHESSCOM_USER}/stats")))
    archives = json.loads(get(f"https://api.chess.com/pub/player/{CHESSCOM_USER}/games/archives"))["archives"]
    games = []
    for url in reversed(archives[-3:]):
        games += json.loads(get(url)).get("games", [])
    out["recent"] = merge_recent([norm_chesscom_game(g, CHESSCOM_USER) for g in games
                                  if "white" in g and "end_time" in g])
    return out


def main():
    try:
        with open(OUT) as f:
            data = json.load(f)
    except (OSError, ValueError):
        data = {"platforms": {}}
    for name, fn in (("lichess", fetch_lichess), ("chesscom", fetch_chesscom)):
        try:
            data["platforms"][name] = fn()
        except Exception as e:  # keep last good data for this platform
            print(f"[warn] {name} sync failed: {e}", file=sys.stderr)
    data["recent"] = merge_recent(*(p.get("recent", []) for p in data["platforms"].values()))
    data["updated"] = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "w") as f:
        json.dump(data, f, indent=2)
    return 0


if __name__ == "__main__":
    sys.exit(main())
```

- [ ] **Step 4: Run tests, expect PASS**

Run: `python3 -m unittest tests.test_sync -v`

- [ ] **Step 5: Run live and debug the Lichess games 404**

Run: `python3 scripts/sync.py && python3 -c "import json;d=json.load(open('data/chess.json'));print(len(d['recent']), list(d['platforms']))"`
Expected: both platforms present. If a `[warn] lichess` 404 appears, try variants (`/api/games/user/Manav_ahuja`, `https://lichess.org/games/export/Manav_ahuja`, add `?rated=true`, drop `opening`) and fix `fetch_lichess`. Do not move on until Lichess recent games load or the cause is documented.

- [ ] **Step 6: Commit**

```bash
git add scripts tests data
git commit -m "feat: add Lichess/Chess.com sync script with tests"
```

---

### Task 2: Portfolio page

**Files:**
- Modify (replace): `index.html`
- Create: `assets/style.css`, `assets/app.js`, `data/achievements.json`

**Interfaces:**
- Consumes: `data/chess.json` (Task 1 shape: `{updated, platforms:{lichess,chesscom}, recent[]}`), `data/achievements.json` = `[{"title","date","event","description","image"?}]`.

- [ ] **Step 1: `data/achievements.json`** — one entry: `{"title":"Add your first trophy here","date":"","event":"Edit data/achievements.json","description":"Placeholder — replace with a real award.","placeholder":true}`. `app.js` shows a "More trophies coming soon" empty state if the list is empty and tags placeholder entries with a "sample" badge.

- [ ] **Step 2: `index.html`** — semantic markup, `<title>Manav Ahuja — Chess</title>`, viewport meta, links `assets/style.css`, `<script src="assets/app.js" defer>`. Sections with ids: `#hero` (img `manavahuja.jpg`, `<h1>Manav Ahuja</h1>`, tagline "Age 11 · One World International School · Bengaluru", profile buttons for Lichess/Chess.com from JSON), `#ratings`, `#record`, `#matches`, `#trophies`, footer `#updated`. No Bootstrap/jQuery.

- [ ] **Step 3: `assets/style.css`** — dark charcoal `#1b1d1f` background, board greens `#769656`/`#eeeed2` accents, CSS `repeating-conic-gradient` checkerboard at ~4% opacity on hero, card grid (`grid-template-columns: repeat(auto-fit,minmax(160px,1fr))`), W/L/D chips (green/red/grey), W/D/L stacked bar, table collapses to stacked cards under 600px, `prefers-reduced-motion` respected.

- [ ] **Step 4: `assets/app.js`** — `fetch` both JSON files; render with `textContent`/DOM APIs (never `innerHTML` with API data, as opponent names are untrusted). Ratings cards labelled "Mode · Platform", provisional shown with `?`. Combined W/D/L bar sums both platforms. Matches table: date, opponent (+rating), colour, result chip, time class, opening, "View" link (`rel="noopener"`). Footer "Last updated: <local date>". Every section has an empty-state message on missing/failed fetch.

- [ ] **Step 5: Verify in browser**

Run: `python3 -m http.server 8000` then open `http://localhost:8000` (use the Chrome tools to screenshot at 1280px and 390px width). Check: all sections render with real data, no console errors, no bio/location/`tuffkidfr` text anywhere (`grep -ri "tuffkidfr\|burger" index.html assets data` returns nothing).

- [ ] **Step 6: Commit**

```bash
git add index.html assets data/achievements.json
git commit -m "feat: chess-themed portfolio page"
```

---

### Task 3: Weekly local sync + Mailpit report (replaces GitHub Action)

Decision (user): run weekly on this machine via the existing systemd setup, not GitHub Actions. Existing convention: `~/.config/systemd/user/everyweek.timer` (Sat 00:00) -> `everyweek.service` -> `/home/madhur/scripts/every_week.sh`, which calls `run_with_notification "<cmd>" "<label>" "<category>"` (sourced from `/home/madhur/scripts/notify_wrapper.sh`). Digest scripts email via Mailpit (SMTP localhost:1025, From `<name>@madhur.co.in`, To `ahuja.madhur@gmail.com`; see `/home/madhur/scripts/firefly_digest.py` for the style, and its dark HTML template). Do NOT create a new timer; reuse everyweek.

**Files:**
- Create: `scripts/weekly_sync.py` (stdlib only), `tests/test_weekly_sync.py`
- Modify: `/home/madhur/scripts/every_week.sh` (append ONE `run_with_notification` line, matching the style of the "Digest -> Mailpit" lines)

**Interfaces:**
- Consumes: `sync.main()` and the `data/chess.json` shape from Task 1.
- Produces: `diff_report(old: dict, new: dict) -> dict` returning `{changed: bool, rating_changes: [{platform, mode, old, new}], new_games: [game dicts], record_delta: {platform: {win, loss, draw}}}`; `render_report(report: dict) -> tuple[str, str]` (subject, html body); `send_mail(subject, html, text) -> None` via `smtplib` to `localhost:1025`; `main() -> int`.

Behaviour of `main()`: load old `data/chess.json` (empty if missing) -> run `sync.main()` -> diff old/new ignoring `updated` -> if unchanged: log "no changes", send NO mail, exit 0 -> if changed: `git add data/chess.json`, commit `chore: weekly chess sync (<n> new games)`, `git push`, then send the report email (subject `Manav chess weekly: <n> new games, <k> rating changes`, plain-text alternative included, new games listed with W/L/D, opponent, time class, link). If git push fails: still send the email with a visible "PUSH FAILED" banner and exit 1 so run_with_notification alerts. Mail send failure: print to stderr, exit 1. Never include Lichess bio/location or `tuffkidfr`.

- [ ] **Step 1: Write failing tests** for `diff_report` (rating change detected, new games = in new but not in old by `url`, unchanged data -> `changed False`, `updated` ignored) and `render_report` (subject counts, HTML escapes opponent names such as `<b>x</b>`).
- [ ] **Step 2: Run, verify fail:** `python3 -m unittest tests.test_weekly_sync -v`
- [ ] **Step 3: Implement** `scripts/weekly_sync.py` per the interface (git via `subprocess.run(..., cwd=repo_root, check=True)`; escape with `html.escape`).
- [ ] **Step 4: Run tests, verify pass**, plus all of `python3 -m unittest discover tests`.
- [ ] **Step 5: Dry run.** Temporarily delete `data/chess.json`, run `python3 scripts/weekly_sync.py` with env `NO_PUSH=1` (script must honour it by skipping `git push` only, and committing nothing) and confirm an email lands in Mailpit (check the Mailpit web UI / API; find its port with `ss -ltnp | grep mailpit` or `docker ps`, since only SMTP 1025 was seen listening). Run again immediately: expect "no changes" and no second email.
- [ ] **Step 6: Wire into systemd convention.** Append to `/home/madhur/scripts/every_week.sh` next to the other Mailpit digests:
  `run_with_notification "/usr/bin/python3 /home/madhur/gitpersonal/manavahuja/scripts/weekly_sync.py" "Manav Chess Sync → Mailpit" "monitoring"`
  Verify with `bash -n /home/madhur/scripts/every_week.sh`. Do NOT trigger `everyweek.service` itself (it runs many unrelated jobs).
- [ ] **Step 7: Commit** `scripts/weekly_sync.py tests/test_weekly_sync.py` (do not push).

## Self-Review
- Spec coverage: data sources (T1), achievements + page sections + privacy rules (T2), weekly local sync + Mailpit report + failure tolerance (T1 `main`, T3). Lichess 404 debugging is T1 Step 5.
- Types: normaliser names and the game/summary shapes match across T1 and T2.
- Note: the pre-existing uncommitted change to `index.html` is overwritten by Task 2; that's intended.
