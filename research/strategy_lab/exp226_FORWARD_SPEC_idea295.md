# Exp 226 IDEA-295 / scout #236 forward shadow spec (frozen 4:06 AM PT Dec 9 2026). PAPER ONLY; never live; no ticket change.
Construction identical to exp226_SPEC_idea295.md (early = largest lead >= 8h, late = smallest lead <= 3h, both books bid > 0 and <= 6c wide, late ask in [0.70, 0.99), e = y - a - 0.07a(1-a) at the late ask, unique (ticker, side)).
Forward window: tip date PT >= 2026-12-09 (no Dec 9 leg had tipped at freeze; the retro used Dec 3-8 only).
Arms: FADED d <= -4c; FLAT -2 < d < 2; STEAMED d >= +4c; F2 -4 < d <= -2.
ONE LOOK when FADED has >= 300 legs, >= 120 games, >= 14 dates. PASS needs ALL: FADED e > 0 with game-clustered 95% CI lower > 0 AND date-clustered CI lower > 0; FADED - FLAT > 0 with game CI lower > 0; leg-level slope of e on bin centre < 0 with game CI upper < 0; Holm over {FADED e, FADED-FLAT, slope} at .05 (bootstrap p). Kill early (descriptive flag, no verdict) never; report state each cycle.
Script: exp226_idea295_forward.py ledger (appends exp226_idea295_forward_log.jsonl; writes exp226_idea295_LOOK_DONE.json at the look; never a second verdict).
