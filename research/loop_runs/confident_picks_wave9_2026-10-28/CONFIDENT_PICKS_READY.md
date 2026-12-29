# Confident picks — system readiness (2026-10-28 PT)

## Verdict
**SYSTEM READY / TONIGHT EMPTY / LIVE SNIPE NOT-READY**

The 89% / 90¢ / 15pt / confirmed-starter pipeline is built, tested, and visible in the app. No Kalshi orders are placed by this system. Live sniping still needs Blaine’s explicit yes on exact legs, price, and amount.

## What is built
- `engine/placeable.py` + `/placeable` — scores Kalshi ladder (YES/NO, props/game) under unchanged `parlay_rules.admit`
- HC paper 2–4 leg tickets from frozen placeable/lists (`/hc`)
- Accept-time freshness + `research/live_snipe/dry_run.py` + shadow scanner (`SHADOW.md`)
- cal89 / scarcity / NHL unders reports under `research/cal89/`
- `scripts/confident_picks_rebuild.py` offline board rebuild
- Home/Status “Confident picks status” panel
- NHL confirmed-participation gate + RotoWire NHL lines parser (projected until explicit skater confirmation)
- Streamlit twin rule copy (local commits on betting-streamlit)

## Algorithm evidence (do not relax rules to force tickets)
- Pregame Model ≥89 pick-log hit ~72% (n=50); official lists ~91% (n=100); joint 89∩90∩15∩starter **n=0** graded
- NBA PROP YES: max model at ask≤90¢ ≈ **87.5%** → structurally scarce under 89∩90
- NHL points unders: can clear 89∩90 numerically; need confirmed skater lines; graded joint filter still empty
- Live replay can admit more legs than pregame but archive lacks freshness proof → **NOT-READY to snipe**

## Tonight 2026-10-28
- Placeable model89∩ask90 ≈ 30–32 legs (mostly NHL points unders)
- Admitted **0** — no confirmed NHL skater lineup evidence (RotoWire markers today are goalie-only; skaters projected)
- Paper tickets **0**
- Capture projected NHL rows for visibility; they do **not** satisfy admit()

## When tickets can appear
1. Recorder captures `status=confirmed` NHL skaters (or NBA confirmed fives) before tip
2. Rebuild: `python3 scripts/confident_picks_rebuild.py --date YYYY-MM-DD [--write-placeable]`
3. Check `/placeable` and `/hc` for PAPER tickets only
4. Live: only after multi-night evidence + Blaine’s exact-leg permission

## Operator
- App :8787 — restart after pulls (`ensure_running` does not hot-reload)
- `bash scripts/smoke_app.sh http://127.0.0.1:8787`
- Never push; never place Kalshi orders from automation
