#!/usr/bin/env python3
"""Weekly chess sync: run sync.py, commit+push data/chess.json, email a Mailpit report."""
import html
import json
import os
import smtplib
import subprocess
import sys
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
DATA = os.path.join(ROOT, "data", "chess.json")
sys.path.insert(0, HERE)
import sync  # noqa: E402

MAIL_FROM = "manav-chess@madhur.co.in"
MAIL_TO = "ahuja.madhur@gmail.com"
RES = {"W": "Win", "L": "Loss", "D": "Draw"}
RES_COLOR = {"W": "#81c995", "L": "#f28b82", "D": "#9aa0a6"}

def _ratings(d):
    out = {}
    for plat, p in (d.get("platforms") or {}).items():
        for r in p.get("ratings", []):
            out[(plat, r["mode"])] = r["rating"]
    return out

def diff_report(old, new):
    old, new = old or {}, new or {}
    o, n = _ratings(old), _ratings(new)
    rating_changes = [{"platform": p, "mode": m, "old": o.get((p, m)), "new": v}
                      for (p, m), v in n.items() if o.get((p, m)) != v]
    seen = {g["url"] for g in old.get("recent", [])}
    new_games = [g for g in new.get("recent", []) if g["url"] not in seen]
    record_delta = {}
    for plat, p in (new.get("platforms") or {}).items():
        nr = p.get("record", {})
        orr = ((old.get("platforms") or {}).get(plat) or {}).get("record", {})
        d = {k: nr.get(k, 0) - orr.get(k, 0) for k in ("win", "loss", "draw")}
        if any(d.values()):
            record_delta[plat] = d
    strip = lambda d: {k: v for k, v in d.items() if k != "updated"}
    changed = strip(old) != strip(new)
    return {"changed": changed, "rating_changes": rating_changes,
            "new_games": new_games, "record_delta": record_delta}

def render_report(report, push_failed=False):
    e = html.escape
    games, rc = report["new_games"], report["rating_changes"]
    subject = f"Manav chess weekly: {len(games)} new games, {len(rc)} rating changes"
    banner = ""
    if push_failed:
        banner = ('<div style="background:#5c1f1f;color:#f28b82;padding:10px 14px;border-radius:8px;'
                  'font-weight:bold;margin-bottom:16px">PUSH FAILED - data/chess.json committed locally only</div>')
    rows = "".join(
        f'<tr><td style="padding:6px 10px;color:{RES_COLOR[g["result"]]};font-weight:bold">{RES[g["result"]]}</td>'
        f'<td style="padding:6px 10px">{e(str(g["opponent"]))}</td>'
        f'<td style="padding:6px 10px">{e(str(g["time_class"]))}</td>'
        f'<td style="padding:6px 10px"><a style="color:#8ab4f8" href="{e(g["url"])}">view</a></td></tr>'
        for g in games) or '<tr><td style="padding:6px 10px;color:#9aa0a6">No new games</td></tr>'
    rcs = "".join(f'<li>{e(c["platform"])} {e(c["mode"])}: {e(str(c["old"]))} &rarr; {e(str(c["new"]))}</li>'
                  for c in rc) or "<li>No rating changes</li>"
    body = (f'<div style="background:#202124;color:#e8eaed;font-family:sans-serif;padding:24px">{banner}'
            f'<h2 style="margin-top:0">Manav chess weekly</h2><h3>Rating changes</h3><ul>{rcs}</ul>'
            f'<h3>New games</h3><table style="border-collapse:collapse;color:#e8eaed">{rows}</table></div>')
    return subject, body

def render_text(report, push_failed=False):
    lines = ["PUSH FAILED" if push_failed else "Manav chess weekly", "", "Rating changes:"]
    lines += [f"  {c['platform']} {c['mode']}: {c['old']} -> {c['new']}" for c in report["rating_changes"]] or ["  none"]
    lines += ["", "New games:"]
    lines += [f"  {RES[g['result']]} vs {g['opponent']} ({g['time_class']}) {g['url']}" for g in report["new_games"]] or ["  none"]
    return "\n".join(lines)

def send_mail(subject, html_body, text):
    msg = MIMEMultipart("alternative")
    msg["Subject"], msg["From"], msg["To"] = subject, MAIL_FROM, MAIL_TO
    msg.attach(MIMEText(text, "plain", "utf-8"))
    msg.attach(MIMEText(html_body, "html", "utf-8"))
    with smtplib.SMTP("localhost", 1025, timeout=30) as s:
        s.send_message(msg)

def _load():
    try:
        with open(DATA) as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}

def _git(*args):
    subprocess.run(["git", *args], cwd=ROOT, check=True)

def main():
    old = _load()
    sync.main()
    new = _load()
    report = diff_report(old, new)
    if not report["changed"]:
        print("no changes")
        return 0
    n = len(report["new_games"])
    push_failed = False
    if not os.environ.get("NO_PUSH"):
        try:
            _git("add", "data/chess.json")
            _git("commit", "-m", f"chore: weekly chess sync ({n} new games)")
            _git("push")
        except subprocess.CalledProcessError as ex:
            print(f"git failed: {ex}", file=sys.stderr)
            push_failed = True
    subject, body = render_report(report, push_failed)
    try:
        send_mail(subject, body, render_text(report, push_failed))
    except Exception as ex:
        print(f"mail failed: {ex}", file=sys.stderr)
        return 1
    return 1 if push_failed else 0

if __name__ == "__main__":
    sys.exit(main())
