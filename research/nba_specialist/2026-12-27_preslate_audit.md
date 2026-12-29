# NBA Pre-Slate Audit — 2026-12-27 (Sun, PT)

**Run:** 12:49–1:10 PM PT (routine "Daily NBA Pre-Slate Audit & Forward Logger").
**Mode:** Paper only. No bets, no DB touches (`audit.db_touches = 0`), no git-tracked source edits, nothing placed or sent.
**Context:** CLAUDE.md HARD OVERRIDE (Dec 27 12:36 PM PT): **RESEARCH ONLY — no live Kalshi bets, no live model/production changes.** Fifteen live `D27_PROT_*` combos (≈$41.76 total stake) were placed 12:21–12:35 PM PT, just before the override. All 15 carry `prebet_audit_verdict: BLOCK` with `owner_requested: true`. This audit grades their NBA legs for information only. They can't be changed.
**Sources:** NBA Official Injury Report 3:45 PM ET edition (**12:45 PM PT**), NBA.com daily lineups, RotoWire, ESPN, DK via ESPN scoreboard. Forecast `data/predictions/nba_2026-12-27.json` (generated **11:15:55 AM PT**; 00:01 version also on file). No slate-planner leg pool exists for Dec 27.

---

## 1. Slate summary (12 games; 11 in logger scope)

| Tip (PT) | Matchup | DK home spread / total | Kalshi 50%-implied | B2B | Blowout / script risk |
|---|---|---|---|---|---|
| 3:00 | WSH @ CLE | CLE -10.5 / 227.5 | -10.17 / 227.9 | WSH | **High**: CLE vs B2B dog |
| 3:00 | CHA @ MIA | MIA -10.5 / 216.5 | -10.33 / 216.3 | CHA | **High**: CHA without Knueppel, Coby White, Reid |
| 3:00 | BKN @ NY | NY -10.5 / 212.5 | -10.39 / 212.3 | BKN | **High**: lowest total |
| 3:00 | MIL @ ORL | ORL -8.5 / 221.5 | -8.5 / 222.0 | ORL | Moderate-high |
| 3:00 | UTAH @ SAC | SAC +2.5 / 234.5 | +2.88 / 234.6 | UTAH | Low; highest total |
| 4:00 | POR @ DET | DET -1.5 / 218.5 | — / 218.3 | POR, DET | Low; both teams short-handed |
| 4:00 | ATL @ SA | SA -4.5 / 219.5 | -3.83 / 218.7 | ATL | Low-moderate; SA without Wemby + Fox |
| 5:00 | IND @ DEN | DEN -11.5 / 231.5 | -11.67 / 231.6 | IND (at altitude) | **Highest**: IND without Siakam, Nesmith, Haliburton |
| 5:30 | MIN @ GS | GS +1.5 / 230.5 | — / 230.3 | — | Low; MIN without Edwards, GS without Butler + Porzingis |
| 6:00 | PHI @ LAC | LAC +9.5 / 220.5 | +9.4 / 221.9 | LAC | **High**: PHI road favorite, Embiid doubtful |
| 6:00 | MEM @ LAL | LAL -2.5 / 222.5 | -2.61 / 222.7 | MEM (stays in LA) | Low; **Luka doubtful** |

**Back-to-backs (played Dec 26):** WSH, CHA, BKN, ORL, UTAH, POR, DET, ATL, IND, LAC and MEM. That is 11 of 22 teams. IND plays the second night at altitude after UTAH. Five games have spreads of 8.5 or more, and in four of them the underdog is on a B2B, so starter-minute and garbage-time risk is high. That favors NO/unders on starters over YES/overs.

## 2. Forward pregame logger (12:45 PM PT slot)

`python3 log_pregame.py --date 2026-12-27` → **PASS**: `errors: []`, `db_touches: 0`, 11 of 12 games in scope. All checkpoints are adhoc (the first tip is about 130 min out).

| File (`forward_logger/logs/2026-12-27/`) | Rows |
|---|---|
| injuries.jsonl | 284 (118 official PDF rows, all dates) |
| lineups.jsonl | 389 (110 expected starters, 0 confirmed yet) |
| lines.jsonl | 22 (11 DK + 11 Kalshi 50%-implied) |
| cond_proj.jsonl | 520 (10 Q/D absences) |
| ladder.jsonl | 3,672 (all raw-modeled; mid_40_60 620, alt_70_95 1,094; 458 games in history store) |

**Still needed today:** the T-90/T-60/T-30/T-5 loop (`--max-minutes-to-tip 100`) from about 1:20 PM PT, and `grade_slate.py --date 2026-12-27` after MEM@LAL/PHI@LAC go final. Dec 26 is ungraded too (`grade_slate.py --date 2026-12-26`).

## 3. Injuries, lineups and usage shifts

**Key official 12:45 PM PT statuses:** LAL **Luka DOUBTFUL**; PHI **Embiid DOUBTFUL**; DEN DeRozan OUT, Hachimura DOUBTFUL; MIN **Edwards**, DiVincenzo, Shannon, Hyland OUT, Kuminga Q; IND **Siakam**, **Nesmith**, Haliburton OUT, McConnell + Furphy Q; SA **Wembanyama**, **Fox**, Keldon OUT, **Castle Q** (expected starter); GS Butler, Porzingis, Moody, Melton OUT, Curry PROBABLE; ORL Banchero + Franz OUT, KPJ Q; ATL Jalen Johnson, McCollum, Kispert OUT; DET Cade, Duren, Collins OUT; POR Lillard + Sharpe OUT; UTAH **Nurkic now OUT** (was Q Dec 26); CHA Knueppel, Coby White, Reid OUT; MIL Turner, Kuzma, Jaquez OUT; SAC Keegan Murray OUT; NY Shamet Q; WSH Kyshawn George OUT, Will Riley Q.
**Not yet on the official report (LAC, MEM):** per ESPN/RotoWire, LAC has Beal OUT, **Garland Q/DTD** (NBA.com still lists him as an expected starter), and I. Jackson and J. Miller out. MEM has Jerome, GG Jackson and K. Lopez OUT, with Post Q/OUT.

**Conditional "if ruled out" (cond_proj PTS mean base → if out):**
- **Luka sits:** Reaves 24.0→27.5, Grimes 11.9→13.7, Kessler 10.5→12.1, Sexton 9.6→11.0.
- **Embiid sits:** Maxey 22.8→24.5, J. Brown 18.2→19.6, LeBron 18.3→19.7.
- **Castle sits:** Harper 19.0→21.1, Vassell 12.6→14.0.
- **Kuminga sits:** LaMelo 21.0→22.8, Dosunmu 17.1→18.6, McDaniels 16.5→17.9.
- **Garland sits:** Ingram 14.5→15.7 (small, because the model already treats LAC as Beal-less).
- **Hachimura sits:** J. Murray 25.1→26.5, Jokic 20.8→21.9.

## 4. Candidate leg audit

**Universe: 916 NBA legs.** That is 211 NBA legs on today's 15 filled tickets (166 matched to the logger ladder via the PROT→base ticker, 45 spread/PRA/game legs off-ladder) plus 705 other "highly rated" ladder legs (cal_p ≥ 0.80 and ask 0.70–0.95).
**Verdicts:** **KEEP 770 · DROP 144 · SWAP 2.** The main DROP reasons are the low-alt-YES ≥15% miss-rate drop flag (95), a raw model-vs-market gap >10 pts (67), a player on the official OUT list (2) and cal under the 0.80 floor (5).
**Calibrated cal_p vs ask >10 pts: 0.** Every >10-pt gap (69 legs) is raw vs ask. The logger's alt-ladder cal_p sits within about 4 pts of the market on all of them, so none of this is a verified edge.

### Pattern in today's raw gaps
Most gaps are **raw well below market on YES legs** for players whose usage rises with a star out. Examples: Grimes PTS 10+ YES (raw .59 vs .90; Luka doubtful), Reaves PTS 20+ YES (.64 vs .85), Nembhard/Oubre/Zubac PTS 10+ YES (.62–.68 vs .85–.88; Siakam + Nesmith OUT) and Harper PTS 15+ / REB 4+ / AST 4+ YES (.64–.68 vs .85–.91; Wemby + Fox OUT, Castle Q). This is the same "vacated usage not redistributed in the raw mean" pattern seen Dec 25 (LAL) and Dec 26 (LAC). It should not be read as fade signals. Jokic REB 8+ YES (raw .62 vs .85, hist miss 31%) is the exception: DEN -11.5 blowout risk caps his minutes.

### >10-pt gaps where the model is ABOVE market (NO legs)
| Game | Leg | Ask | Raw | Cal | Hist miss (n) | Why | Verdict |
|---|---|---|---|---|---|---|---|
| MIL@ORL | Vucevic 3PT 3+ NO | .83 | .94 | .84 | 8% (26) | Bench/low-3PA role in model (18.6 proj min); market prices stretch-5 volume | **SWAP** → 3PT 4+ NO @ .94 (raw .98, hist 0%) |
| MEM@LAL | Grimes AST 6+ NO | .79 | .91 | .81 | 10% (29) | Luka doubtful → Grimes is secondary handler; market prices it | **SWAP** → AST 8+ NO @ .95 (raw .98, hist 3%) |
| PHI@LAC | Ingram PTS 25+ NO | .80 | .91 | .81 | 8% (13) | Beal OUT/Garland Q → #1 option; repeats Dec 26 (market right on usage) | DROP |
| PHI@LAC | Ingram 3PT 3+ NO | .81 | .95 | — | 15% (13) | Same role. Small sample | SWAP → 3PT 4+ NO @ .93 |
| BKN@NY | Trey Murphy III 3PT 5+ NO | .83 | .94 | .93 | 10% (21) | B2B road dog; volume shooter; cal also +10 (borderline) | DROP (gap), watch |
| ATL@SA | Carter Bryant 3PT 3+ NO | .80 | .89 | .91 | 9% (33) | SA thin wings (Wemby/Fox/Keldon OUT); cal +11 | SWAP → 3PT 4+ NO @ .93 |

### Filled-ticket legs (informational; tickets are live and can't be changed)
- **211 NBA legs on 15 tickets → KEEP 161 · DROP 50** (counted per ticket, 121 leg-slots). DROP reasons: low-alt-YES flag 35, raw gap 8, cal floor 5, OUT 2. No filled leg's price moved ≥5c between fill and 12:45 PM PT.
- **Siakam PTS 15+ YES and Nesmith PTS 10+ YES (both on D27_PROT_B_500X) are on players OFFICIALLY OUT.** Both are **PROTECTED** (`KXNBAPTSPROT`) legs: DNP resolves to the pregame fair price, so the ticket is not lost, but those legs add nothing. Their fill receipts say `injury_status: Not listed`, so the placer's injury join missed them (a bug for the placer owner).
- **Castle (Q)** sits on 9 filled legs across 7 tickets (3PT 1+ ×6, PTS 10+, AST 4+). These are protected too, so a DNP resolves fair.
- **Biggest concentration risk with the low-alt drop flag:** Konan Niederhäuser REB 2+ YES (10 tickets, hist miss 25%, n=8), Kel'el Ware REB 6+ YES (9 tickets, 31%), Sabonis REB 8+ YES (8 tickets, 18%), Kris Murray REB 2+ YES (6 tickets, **43%**; same leg flagged Dec 26), Holiday AST 2+ YES and Keyonte George 3PT 1+ YES (5 each).
- **WATCH (11 filled legs lose >5 pts if a Q/D mate sits):** Jokic AST 6+ YES (3 tickets; Hachimura), McDaniels AST 2+ YES (3; Kuminga), Kessler REB 8+ YES (Luka), LeBron AST 4+ YES (Embiid) and others. Full list in the appendix.

Full 916-row table: `audit_2026-12-27/appendix_legs.md` (+ `audit_legs.csv`, `audit_legs_verdicts.json`). Scripts: `audit_2026-12-27/{ctx,audit}.py` (read-only inputs).

## 5. Action items (for Grok Bot / Slate Planner; no messages sent)
1. Research-only override is in force, so no new live tickets. For paper waves: skip the low-alt-YES drop legs above, and skip LAC/LAL "primary option" NO legs at 79–81c (use the higher rungs).
2. Bug for the placer owner (fast_parlay_placer): injury join tagged official-OUT Siakam/Nesmith as "Not listed" at 12:22 PM PT. It's harmless here only because the markets were PROT. All 15 tickets also went through with `prebet_audit_verdict: BLOCK`.
3. Recheck Luka, Embiid, Castle, Kuminga, Garland, KPJ and Hachimura at the 1:30/3:45 PM PT reports. LAL/PHI/SA/MIN WATCH legs lose edge if those players sit.
4. Five spreads are 8.5 or wider with B2B dogs, so prefer starter NO/unders. Avoid overs on DEN/CLE/MIA/NY starters.
5. No verified actionable edge (0 calibrated gaps >10 pts). The OUT legs on live tickets are protected (fair-price resolution) and can't be changed, so there's no urgent swap and no agent message was sent.
