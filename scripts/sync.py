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
        wld = {k: s["record"].get(k, 0) for k in rec}
        ratings.append({"mode": mode, "rating": s["last"]["rating"], "provisional": False,
                        "games": sum(wld.values())})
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
