# Pre-flight checklist (read-only; never blocks placement)
Run: `python3 research/preflight/preflight.py ticket <placed_*.json>` | `pool <pool.json>` | `dabble <slip.json>` (~5-20s each; free sources only).
Writes research/preflight/<date>_<ticket>.md. Verdicts: PASS, PASS* (some checks UNVERIFIED), CAUTION, SWAP, DROP.
Checks per leg: (1) game tipped / tips <8 min; (2) ESPN injuries NBA/NHL (Out/IR/Susp = DROP, DTD/Q = CAUTION); (3) teammate role shift (ROLE_WATCH in script: MEM Grant/Coward/Pippen Q, ATL Dort/McCollum/bigs out, SA Harris/Kornet out; update by hand from the 30-min official NBA report ak-static.cms.nba.com/referee/injury/Injury-Report_<date>_<hh_mmPM ET>.pdf);
(4) NHL goalies via DailyFaceoff (Confirmed/Likely, sv%), ESPN probables as fallback; points-NO vs opp goalie sv%<.890 and points-YES vs >.915 = CAUTION; (5) Kalshi public market status (inactive/suspended = DROP) and live side ask vs ticket ask (>+3c = stale); (6) cal_use under ticket floor, raw-vs-cal gap >10 pts; (7) correlation_rules.json BP1/BP2/BP4/BP5 (tickets) and DP1/DP2/DP3 (Dabble slips); (8) NBA YES prop CLV weakness (Kalshi NBA props CLV -0.56 pts n=751; Dabble NBA -1.1 pts n=86); (9) NCAAB has no injury/lineup feed -> always UNVERIFIED.
Not yet automated: TOI/minutes trend, Edge Scout bull/bear flag join (research/edge_scout/bullbear_<date>.jsonl), NHL confirmed skater lineups (DailyFaceoff lines), NCAAB injuries.

## Reject log
`research/preflight/REJECT_LOG.jsonl`: one JSON line per flagged leg (DROP / SWAP / CAUTION) with date, ticket_or_slip, leg, market, verdict, reason, swap_suggested, swapped (true/false/null=unknown), flagged_at (from `date`). preflight.py appends automatically on every run (dedupes on ticket+leg+verdict). Lines added by hand for backfill carry `"backfill": true`.
Verdict rule: a leg with any check that could not run is PASS* (never plain PASS); UNVERIFIED flags are shown in the report.
NOTE 3:38 PM PT: preflight.py was truncated to 0 bytes (a bad in-place edit); rebuilt 3:40 PM PT from its __pycache__ bytecode plus the prior version. Rebuilt copy adds `staged` mode.

## Before-fill candidates gate (CoS-030, added Dec 9 2026)
`python3 research/preflight/preflight.py candidates <legs.json|TICKER[:side] ...> [--floor F] [--tag WAVE] [--nolog]`
Per-leg gate verdict KEEP / SWAP / UNMODELED with a one-line reason; ~3 s; writes <date>_candidates_<tag>.md and appends rejects to REJECT_LOG.jsonl (not for --nolog or RETRO tags). Live_ingame legs and NFL props = UNMODELED. Late or never-received waves are logged in STATUS.md and get *_RETRO.md verdict files.
Safe edits only: cp to .bak, edit a temp copy, compile it, then mv it into place.

## Update Dec 9 2026 ~1:00 AM PT: UNMODELED for price-only legs + two Dec 8 grading CAUTIONs
- UNMODELED: in `candidates`, `ticket` and `pool` modes, any leg with no calibrated model p (p_source = market_fallback, or no cal_use/model_p/p at all = price-only) gets verdict UNMODELED instead of KEEP or PASS*. It is UNVERIFIED and never counted as KEEP. A DROP-level problem (player Out, market inactive, already tipped) still shows as DROP/SWAP. Legs that carry a builder model p (p_source model / model_rerun) are treated as modeled (cal_use = that p, noted INFO).
- CAUTION "NCAAB overs 32% miss Dec 8, no injury feed": every NCAAB game-total Over (KXNCAAMBTOTAL, side yes).
- CAUTION "NHL pts NO 26% miss Dec 8 (cal X < 0.80)": NHL points NO legs (KXNHLPTS, side no) whose calibrated p is below 0.80.
- Backups of preflight.py: preflight.py.bak (12:50 AM), preflight.py.bak.pre_retrologfix.0055, preflight.py.bak.pre_unmodeled.0057, preflight.py.bak.pre_bp5fix.*.

- [Coach 2026-12-09 3:27 PM PT] DEC09A's staged pre-flight checked 0 of 7 legs (all CBB; staged mode is NBA/NHL only), and LEDGER reported it as "no FAIL". Mark such tickets PREFLIGHT_NOT_RUN, or extend staged mode to CBB legs (line move since pool build, quote age, injury). Checked next coaching run.
