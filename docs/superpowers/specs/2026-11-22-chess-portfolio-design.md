# Manav Ahuja Chess Portfolio — Design

## Goal
Replace the placeholder `index.html` on manavahuja.com (GitHub Pages, static, no build) with a chess-themed dark portfolio for Manav (age 11, One World International School, Bengaluru) showing ratings, recent matches and awards, kept fresh automatically.

## Data sources
- Lichess user `manav_ahuja` (public API, no auth): profile/perfs/counts, recent games (ndjson). Known issue: `/api/games/user` returned 404 during probing; debug in implementation (User-Agent, `Accept`, params, lowercase vs `Manav_ahuja`). Trophies: none yet; slot hidden when empty.
- Chess.com user `manavahuja25` (public API, send a descriptive User-Agent): `/stats`, monthly `/games/YYYY/MM` for recent games.
- `data/achievements.json`: hand-edited offline awards (title, date, event, description, optional image). Ships with one clearly marked placeholder.

## Components
1. `scripts/sync.py` (stdlib only): fetches both platforms, normalises to `data/chess.json` = `{updated, platforms:{lichess,chesscom}:{profile_url, ratings[], record{win,loss,draw}, recent[]}}`. Recent game: opponent, result (W/L/D), color, time control, opening (if available), date, URL. On per-platform failure keeps that platform's previous data. Never emits bio, location, or second Chess.com handle.
2. `index.html` + `assets/style.css` + `assets/app.js`: static page, fetches `data/chess.json` and `data/achievements.json`. Sections: hero (photo, name, "Age 11 · One World International School · Bengaluru"), ratings cards (provisional marked, platform labelled), W/D/L bar, recent matches (merged, newest first, last 10, linked), trophy cabinet, footer with "Last updated". Dark charcoal/green board palette, subtle checkerboard texture, responsive. Empty states for every section. Remove Bootstrap CDN dependency.
3. `.github/workflows/sync.yml`: cron every 6h + manual dispatch; runs sync, commits `data/chess.json` and pushes only on change; `contents: write` permission.

## Error handling
Network/API errors: log, keep last good data, exit 0 so Pages stays intact. Malformed JSON: skip and keep old.

## Testing
Unit tests for normalisation functions using saved sample API payloads (`tests/`); manual browser check of the page at desktop and mobile widths; run script once against live APIs.

## Out of scope
Rating-history graphs, game replays, custom domain changes.
