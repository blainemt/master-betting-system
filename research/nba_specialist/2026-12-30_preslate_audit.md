# NBA Pre-Slate Audit — 2026-12-30 (Wed, PT)

**Run:** 12:54–1:05 PM PT (routine "Daily NBA Pre-Slate Audit & Forward Logger"). Paper only. No bets, no DB touches (logger `audit.db_touches = 0`), no git-tracked source edits, nothing sent.
**Sources:** NBA Official Injury Report 3:45 PM ET edition (12:45 PM PT), NBA.com daily lineups/RotoWire (all starters *expected*, none confirmed yet), ESPN, DK via ESPN scoreboard, Kalshi ladder. Forecast `data/predictions/nba_2026-12-30.json` (generated 4:33 AM PT).
**Forward logger:** captured 12:54 PM PT (slot 12:50). 6/6 games, 146 injury rows, 210 lineup rows, 12 line rows, 404 conditional projections, 2,440 ladder legs (392 mid 40–60c, 702 alt 70–95c), errors 0.
**Rule context:** 85% per-leg floor (Blaine, Dec 30 8:34 AM PT). 19 NBA-containing combo fills already on file for today (D30_AM / MAX / RERUN / TRUEMAX / GB214_LIVE, ~$49.97 stake), 43 distinct NBA legs.

## 1. Slate

| Tip (PT) | Matchup | DK home spread / total | Kalshi 50%-implied | B2B | Blowout / script risk |
|---|---|---|---|---|---|
| 4:00 | NO @ DET | DET -9.5 / 217.5 | -9.62 / 217.8 | — | Moderate-high: DET favored even without Cade |
| 4:30 | WSH @ TOR | TOR -8.5 / 218.5 | -8.38 / 217.9 | — | Moderate-high: TOR without Kawhi + Barnes |
| 5:00 | BOS @ CHI | CHI +12.5 / 225.5 | +12.6 / 227.1 | **CHI** | **Highest**: B2B home dog by 12.5 |
| 6:00 | PHI @ PHX | PHX +4.5 / 221.5 | +4.12 / 221.8 | **PHI** | Low-moderate. PHI is without Embiid, LeBron and Hukporti |
| 6:00 | NY @ UTAH | UTAH +5.5 / 224.5 | +5.12 / 224.7 | — | Low-moderate |
| 7:00 | HOU @ GS | GS +7.5 / 222.5 | +7.94 / 222.0 | **HOU** | Moderate-high: GS is gutted |

The DK numbers and Kalshi's implied lines agree within 0.5 points on every spread, and on every total except BOS@CHI (+1.5 on Kalshi). The market has priced the injury news.

## 2. Injuries / lineups that matter (official 12:45 PM PT)
- **GS:** Curry, Butler, Draymond, Porzingis, Melton and Moody are OUT. Payton II and Will Richard (expected starter) are Q. The expected starters are Podziemski, Richard, Santos, Lendeborg and Bassey, so a thin rotation carries the usage.
- **PHI:** Embiid, LeBron and Hukporti are OUT. Maxey and Brown get the usage, and Bona and Barlow start up front. PHI also played @SAC Dec 29.
- **DET:** Cade, John Collins, Prince and Onyenso are OUT. **Duren is Q (official) but ESPN lists him OUT, and he is still an expected starter.** If he sits, Ausar and Paul Reed get more rebounds and minutes.
- **NO:** Bey is OUT. **MPJ is Q (expected starter).** If he sits, Zion, Green and Fears get more usage (cond_proj logged).
- **TOR:** Kawhi, Barnes and TJD are OUT. **Quickley (expected starter) and Bittle are Q.**
- **UTAH:** Peterson, Nurkic, Josh Green and Hepburn are OUT; Hayes is Q. **NY:** McBride and Diawara are OUT. **PHX:** Brooks, Mark Williams and Peat are OUT. **BOS:** Devin Carter is OUT. **CHI:** Jalen Smith is OUT; Claxton and Collins are probable.
- **Data note:** the sources disagree on which team Anthony Davis and Draymond/Porzingis/Moody belong to. The official PDF has AD under WSH; ESPN and RotoWire have him under GS, and the reverse holds for the other three. All four are OUT either way, so availability doesn't change. The team tag needs a manual check before any teammate-usage feature uses it.

## 3. Candidate-leg audit (script: `audit_2026-12-30/audit.py`; full table: `audit_2026-12-30/appendix_legs.md`)
Pool: 500 legs. That is every ladder leg with cal_p ≥ 0.80 and ask 0.70–0.95, plus all 43 filled NBA legs. Verdicts: **KEEP 431 / DROP 65 / SWAP 4**. There are 42 legs with a gap over 10 points and 44 WATCH legs that lose their edge if a Q/DTD teammate sits.

**Filled legs (43): all KEEP, no OUT/DOUBTFUL player, no >10-pt gap.**
- Six player props, all PROT: Trae AST 4+ Y, KAT AST 2+ Y, Durant REB 2+ Y, Fears AST 2+ Y, Ausar REB 4+ Y and Lendeborg REB 4+ Y. Raw is within 3 points of the ask on each.
- 37 game legs: spread NO alts, team-total YES floors and 1H/1Q spread NO. At fill, cal_p sat about 1–2 points below side ask (e.g. GSW 95+ YES: ask 0.90, cal 0.879). That is thin or zero edge after the fee, not a gap.
- **Concentration watch:**
  - GSW team total 95+ YES is on 13 tickets and HOU not to win by 23+ on 11. Both depend on depleted GS. The line already prices the outs: GS implied about 107.5, so 95 is 12.5 points of cushion.
  - CHI 96+ YES (10 tickets) and BOS not to win by 28+ (8 tickets) both carry the B2B and 12.5-point blowout script. These are correlated with each other in opposite directions, which partly hedges.
- **Lineup-dependent fills:**
  - Ausar REB 4+ Y gains if Duren sits.
  - Fears AST 2+ Y is neutral-to-up if MPJ sits.
  - Lendeborg REB 4+ Y holds or gains if Richard or Payton sit.

**>10-pt model-vs-market gaps (none filled). Main reasons:**
- **Low alt YES overpriced by market vs model + history** (DROP):
  - Jaylen Brown PTS 15+ Y: ask 0.87, raw 0.59, hist miss 24%. PHI is on a B2B, but Brown's usage should go up with Embiid and LeBron out, so the model may be stale on his role. Still DROP on the hist-miss flag.
  - Maxey PTS 20+ Y: raw 0.61 vs ask 0.83, hist miss 34%.
  - Ayton REB 4+ Y: raw 0.61 vs ask 0.87, hist miss 40%. Minutes are volatile (proj 25).
  - Edgecombe PTS 10+ Y: raw 0.64 vs ask 0.84.
  - Bassey REB 6+ Y: raw 0.66 vs ask 0.84. He is a new GS starter, so his role is untested.
  - Coulibaly and Walter REB 2+ Y.
  - Reed Sheppard PTS 5+ Y: HOU B2B, bench role.
  - Tre Johnson PTS 5+ Y.
- **CHI B2B/blowout NO legs:** Okoro REB 6+ N, Giddey AST 12+ N, Tre Jones PTS 20+ N and Caleb Wilson PTS 20+ N. In each, the market is richer than raw, and the extra minutes CHI starters get from the blowout favor the NO side less than the market assumes. DROP.
- **SWAP** (raw above the market on NO; move up to a safer rung that passes the hist-miss ≤10% gate):
  - Ayton REB 10+ N @ 0.79 → **REB 12+ N @ 0.92** (raw 0.98, 0% miss)
  - Marcus Smart AST 6+ N → **AST 8+ N @ 0.95**
  - Smart PTS 15+ N → **PTS 20+ N @ 0.95**
  - Shamet 3PT 4+ N → **3PT 5+ N @ 0.93**

**Cleanest KEEPs** (ask 0.85–0.92, raw within 5 points, hist miss ≤5%, no Q-teammate exposure): Paul Reed REB 12+ N (0.88), Bassey AST 4+ N (0.86), Brandon Williams AST 6+ N (0.88), RJ Barrett AST 8+ N (0.87), Paul Reed PTS 20+ N (0.89), Niang AST 4+ N (0.90), KAT 3PT 4+ N (0.91), Shamet 3PT 1+ Y (0.86), Edgecombe PTS 25+ N (0.91), Dybantsa PTS 30+ N (0.90), Powell PTS 10+ Y (0.91), Giddey AST 4+ Y (0.91), Trae PTS 30+ N (0.91), Dejounte Murray AST 8+ N (0.92). The edge is small (cal minus ask is about +0.3 to +0.6 points), so these are floor-quality legs, not mispricings.

## 4. Verdict / escalation
No verified actionable edge, no urgent swap on a filled leg, and no bug. The logger and audit ran cleanly. No messages sent.
**Recheck before tip:** official reports at 1:30 and 3:30 PM PT (Duren, MPJ, Quickley, Will Richard, Hayes), and confirmed starters. The forward logger supports T-90 to T-5 captures with `--max-minutes-to-tip 100`.
