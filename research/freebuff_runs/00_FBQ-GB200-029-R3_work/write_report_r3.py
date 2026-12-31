#!/usr/bin/env python3
"""Generate GB200-029-R3 lane report from compact result JSONs (no overwrite of tracked files)."""
import json, os, subprocess, datetime

ROOT = '/workspace/master-betting'
HERE = '/workspace/master-betting/research/freebuff_runs/00_FBQ-GB200-029-R3_work'
OUT = os.path.join(HERE, 'results')
REPORT = os.path.join(ROOT, 'research/gb200_zero_miss/lane_reports/00_FBQ-GB200-029-R3_nfl_E_live_s.md')


def esc(s):
    return str(s).replace('|', '\\|')


def main():
    # no-overwrite guard
    if os.path.exists(REPORT):
        raise SystemExit(f'REFUSE: report exists {REPORT}')
    chk = subprocess.run(['git', '-C', ROOT, 'ls-files', '--error-unmatch',
                          'research/gb200_zero_miss/lane_reports/00_FBQ-GB200-029-R3_nfl_E_live_s.md'],
                         capture_output=True, text=True)
    if chk.returncode == 0:
        raise SystemExit('REFUSE: report is git-tracked')

    scan = json.load(open(f'{OUT}/r3_scan_summary.json'))
    scored = json.load(open(f'{OUT}/r3_frozen_scored.json'))
    scored_map = {r['rule']: r for r in scored}
    val = json.load(open(f'{OUT}/r3_validation_2025.json'))
    r3v_map = {r['rule']: r for r in val['r3_rules']}
    r2v_map = {r['rule']: r for r in val['r2_rules']}
    rt = json.load(open(f'{OUT}/r3_redteam.json'))
    rep_map = {r['rule']: r for r in rt['r2_replication']['rows']}
    stab_map = {x['rule']: x for x in rt['stability_full_weeks1_16']}

    L = []
    A = L.append
    A('# GB200-029-R3 — NFL E_live_state refill pass 3: new pregame / play-state / score-history variants + red-team + independent 2025-season validation')
    A('')
    A('**Lane:** GB200-029 (`E_live_state`, **NFL only**, never pooled with other sports) · **Pass 3** · **Date:** 2026-12-30 PT · **Research only:** no bets, no orders, no database writes, no live-system edits, no git commit/push.')
    A('')
    A('This is a new versioned report (`00_FBQ-GB200-029-R3_nfl_E_live_s.md`); the existing `GB200-029.md`, `GB200-029_refill1.md`, `GB200-029_refill2.md` and all other lane reports were read only and are unchanged (new path, git-checked untracked). Work dir: `research/freebuff_runs/00_FBQ-GB200-029-R3_work/` (scripts + compact result JSONs + variant ledger).')
    A('')
    A('## Summary')
    A('')
    A('- **Refill scope (new variants only):** **526 parameterizations defined, 3 prior-name collisions skipped (across R1 1,084 + refill1 1,516 + R2 work-dir 997 + refill2 1,315 prior names), 523 new variants tested, 519 non-empty, 4 empty, 0 price variants.** By family (defined / non-empty): pregame_context 120/120, play_position 90/90, score_history 80/80, pace_cushion 14/14, recent_epa 30/30, band_specific 156/156, intersections 21/21, negctrl 12/8. **0 name collisions with refill2.**')
    A('- **Discovery universe:** 2026 NFL nflfastR play-by-play weeks 1–12 = **179 games / 23,312 non-tied states / 39 ET dates** (ET slate date = lake gameday, verified 230/230; no raw UTC slicing). **Confirmation fold (frozen, not tuned):** weeks 13–16 = **51 games / 6,399 states / 13 ET dates**. **Official holdout (never used for tuning, scored once):** ET date >= 2026-12-28 = **1 game / 74 non-tied states** (DET 17-10 NYG). **Independent season validation:** nflfastR PBP **2025 REG+POST = 284 decisive games / 36,380 states / 64 dates** (271 REG + 13 POST).')
    A('- **Multiple testing:** every non-empty variant logged; conservative p = max(exact binomial on states, exact binomial on game-entry first states, one-sided ET-date-cluster z with null variance p0(1−p0)/G). **BH q=0.10 primary: 0 pass H0 hit<=0.97, 340 pass H0 hit<=0.80; Bonferroni 0.10/519: 0 and 61. Conservative (adds date cluster): 0 and 0.** **0 near-97 variants eligible; 140 band-80 variants eligible.** Frozen before confirmation scoring: **20 band80 rules + 8 negative controls** (0 near97).')
    A('- **Final verdicts (20 R3 band rules after 2026 confirmation + independent 2025 validation): 8 CONFIRMED (6 distinct masks; Q4 and Q4_OT pairs match identically in this data), 3 NOT CONFIRMED, 9 INCONCLUSIVE.** All 8 confirmed rules pass discovery BH, replicate in 2026 weeks 13–16, and replicate on 2025 season PBP (2025: 92–246 games per rule, state 90.7–96.3%, game-entry 88.7–92.8%). The 3 NOT CONFIRMED rules failed the 2026 confirmation fold (hits 0.594–0.754) despite passing 2025. The 9 INCONCLUSIVE rules had high confirmation hits but <15 confirmation games (8–12), so they did not meet the pre-registered games bar; all 9 replicate on 2025 PBP (37–95 games).')
    A('- **Confirmed rules (NFL only, 80–95% band priority):** `Q4/Q4_OT\\|margin>=7\\|leader_redzone`, `H2\\|margin>=8\\|mlprob>=0.65`, `Q4\\|margin>=1\\|pclock<=300\\|mlprob>=0.65`, `Q4/Q4_OT\\|margin>=7\\|since_leader>=600`, `Q4\\|margin>=1\\|pclock<=300\\|lead_changes<=1\\|lead_age>=300`, `Q4\\|margin>=1\\|pclock<=300\\|epa8>=0.2`.')
    A('- **Red-team of R2 work-dir 25 “CONFIRMED” band rules:** exact replication on rebuilt panel (all 25 discovery/confirmation/cross-source stats identical, max diff 0.0). **Causal audit found same-second lookahead in R2 event features:** `since_opp` differs from strict play-order on 132/29,711 states (max 1,782 s), `run600` on 1,194 (max 9 pts), `opp_int180/300` on 196 rows (includes current-play interception; NOT used by the 25 rules). Only 2 of the 25 use `since_opp`; strict re-evaluation changes discovery hit by <=0.37 pp and confirmation hit by 0.0 pp. 25 rules collapse to **23 distinct masks** (two `poss120>=1` = `poss150>=1` duplicate pairs). LOO/LOWO/LOD on 230 games: min state 0.8977 / 0.8913 / 0.8917, min game 0.8547 / 0.8452 / 0.8462. Confirmation-fold state-level exact binomial H0<=0.80 passes Bonferroni 0.10/998 for 25/25; game-level primary 0/25 (31–43 games; min p=0.045). **Independent 2025 season: 24/25 replicate the 80% bar; 1 fails the POST segment** (`Q4\\|margin>=1\\|pclock<=600\\|lead_changes<=1`: 2025 overall 211g state 0.886 / game 0.853; REG 204g 0.889/0.858; POST 7g 0.803/0.714) -> marked **NOT CONFIRMED**.')
    A('- **97%+ near-lock status:** 0 near-97 rules can be certified. BH/Bonferroni on H0 hit<=0.97 requires ~303 consecutive game wins at 0.10/998; the maximum pre-holdout panel here is 230 games (0.97^179 = 0.00429, 0.97^230 = 0.00091 > 1.0e-4). With 0 losses the 95% Clopper-Pearson lower bound is 0.9834 at 179/179 games and 0.9871 at 230/230. The 97% bar is underpowered in this dataset; measured progress stays in the 80–95% band Blaine prioritized.')
    A('- **Live price coverage (real quotes only): unchanged — no live NFL moneyline.** `kalshi_ladder_snapshot` contains **0 KXNFLGAME rows** (NFL ladder series: PASSYDS 38,632; REC 150,737; RECYDS 241,548; RSHYDS 102,302; SPREAD 65,637; TOTAL 48,096). `kalshi_offer_capture` has **0 KXNFLGAME batches** (KXNFLCOMBO payloads are empty, page_count 0). Post-start Kalshi ladder rows exist only for event `401873145` (CIN@IND, Dec 26): 324 rows (props 21:30:01–13Z; SPREAD 27 rows 21:34:11Z; TOTAL 19 rows 21:34:13Z), all at 0–0 Q1. `line_snapshot` has **12 post-start NFL ML rows** (Bovada/Pinnacle/FanDuel/Kalshi sportsbook) for 3 events, all 0.67–4.29 min after kickoff with the nearest live state 0–0 Q1 (tied). **0 leading-side live quotes; price comparison is impossible; no price variant, no ROI/EDGE claim, no synthetic/fair `translated_main_fair` rows, no maker-fill claim.**')
    A('- **Plain progress toward the 80%+ ladder target:** six distinct NFL live-state masks now survive three independent checks (2026 discovery BH q<=0.10, 2026 weeks 13–16 confirmation, 2025 full-season PBP) with 92–246 validation games each and 2025 game-entry hit 0.887–0.928. These are the “right side” filters for 80%+ legs (pregame ML probability, leader in red zone, lead-age / lead-change history, rolling EPA, time since leader scored). Caveat: PBP is play-dense; the live system must be able to observe the chosen feature (red zone, rolling EPA, pregame ML prob) in its live snapshot feed. No claim can be made that the market misprices them because no live NFL moneyline quotes exist in the recorders.')
    A('')
    A('## Data and method')
    A('')
    A('- **Sport:** NFL only; never pooled. Read-only inputs: `research/feature_mart/pbp/nfl_plays.parquet` (2026 weeks 1–16, 230 games; ET game_date verified == lake gameday), `data/lake/sport=nfl/table=games/season=2026/part.parquet` (finals + pregame spread/total/moneyline/rest/roof) and season=2025 equivalents, `research/ideas/data_dig/clean/nfl_play_by_play_2025.parquet` (2025 REG+POST validation), R2 read-only ESPN snapshot panels for cross-source/holdout, and read-only `file:data/snapshots.db?mode=ro` aggregates for price coverage. No database writes.')
    A('- **State definition:** pre-play state at each play boundary (qtr, game_seconds_remaining, pre-play score_differential); dedupe key (game_id, qtr, sec, home_margin) first kept; **tied states excluded**; outcome = current leader (larger score) wins final incl. OT; game-level hit = first qualifying state per game (entry). Time axis: `period_clock` = seconds left in current quarter; `reg_clock` = sec_remaining for Q1–Q4, 0 in OT; `rem_half` = `sec-1800` in H1.')
    A('- **New R3 features (strictly causal, no look-ahead):** pregame context (leader is vig-free moneyline favorite/underdog, leader ML prob >=0.55/0.65, covers pregame spread, divisional game, rest advantage, dome/closed roof, total line <=45/>=48, current total over line); play position (leader in opponent territory/red zone/first down/3rd+long; opponent on 4th down / 3rd+long / backed up / red zone / first down); score history (seconds since leader last scored, last scoring play TD vs FG, last score by leader, opponent scoreless in Q4, leader also led at halftime); pace cushion (elapsed-time-per-drive estimate of remaining opponent possessions; margin >= 7*est / 8*est); recent EPA (backward rolling mean of previous 8/12 offensive plays, leader perspective); band-specific and hand-built intersections; negative controls.')
    A('- **Causality fixes (from red-team audit):** events keyed by play order (`event_index <= state_index`), not by clock alone; made extra point / 2-pt conversion merged into the preceding same-team TD so “last score TD” means the scoring play (not the XP increment); interception flags count only plays strictly before the state (`k < i`). Every feature uses only plays up to and including the state.')
    A('- **Multiple testing:** all 523 new variants (519 non-empty) logged in `results/r3_variant_ledger.jsonl`. p_primary = max(exact binomial on states, exact binomial on game-entry first states); p_cons adds one-sided ET-date-cluster z with null variance p0(1−p0)/G. BH q=0.10 and Bonferroni alpha=0.10/m applied to H0 hit<=0.97 and H0 hit<=0.80. Freeze gates: band80 = 0.80<=discovery hit<0.95, n>=50, games>=10, dates>=5, BH q080 primary<=0.10, discovery sub-folds weeks1–6 / 7–12 each n>=10 hit>=0.80, games>=5 game_hit>=0.70; near97 analogous (hit>=0.97; fold bar 0.95/0.90). Caps: 15 near97 + 20 band80 family-diverse + all negctrl; frozen before scoring confirmation/holdout/2025.')
    A('- **Verdict rule (pre-registered):** CONFIRMED needs discovery BH q<=0.10 + confirmation games>=15 + confirmation hit>=0.80 (band; 0.97 near) + confirmation game_hit>=0.75 (band; 0.95 near) + no holdout contradiction (when observable: hit>=0.70 band / 0.90 near) + independent 2025 PBP bar (games>=20, state hit>=0.80, game-entry hit>=0.80, every segment with >=5 games >=0.80). NOT CONFIRMED if confirmation or 2025 bar fails. INCONCLUSIVE if confirmation games<15 or rule needs a feature not observable in the single-game official holdout; negative controls never confirmable. The single-game official holdout can contradict but never confirm alone.')
    A('')
    A('## Candidate filter table — R3 frozen rules (NFL only)')
    A('')
    A('Price = `no live quote` everywhere (0 live NFL moneyline quotes in the recorders). Fold stability = discovery F1/F2 state hit (games) and confirmation fold n / hit / game_hit (games). 2025 PBP = independent season validation n / games / state hit / game-entry hit / loss games. Holdout = official 2026-12-28 single game (74 non-tied states); `n/a (unobs)` means a feature is not observable in the ESPN snapshot panel (red zone, EPA, since-leader).')
    A('')
    A('| Sport | Rule | Discovery n / hit / price | Fold stability (F1 / F2; confirmation) | Holdout n / hit / price | 2025 PBP n / games / hit / game hit / losses | Verdict |')
    A('|---|---|---|---|---|---|---|')
    band_rows = [r for r in scored if r['kind'] != 'negctrl']
    for r in band_rows:
        rule = r['rule']
        d = r['discovery']
        f1 = d['folds']['F1']
        f2 = d['folds']['F2']
        c = r['confirmation']
        ho = r['holdout']
        if 'na' in ho:
            ho_s = 'n/a (unobs) / — / no live quote'
        else:
            ho_s = (f"{ho.get('n')} / {ho.get('hit')} / no live quote" if ho.get('n', 0) > 0 else '0 / n/a / no live quote')
        v = r3v_map[rule]
        p = v['pbp2025']
        p_s = f"{p['n']} / {p['games']} / {p['hit']:.4f} / {p['game_hit']:.4f} / {p['losses']}"
        A(f"| NFL | `{esc(rule)}` | {d['n']} / {d['hit']:.4f} / no live quote | "
          f"F1 {f1['hit']:.3f} ({f1['games']}g); F2 {f2['hit']:.3f} ({f2['games']}g); "
          f"conf {c['n']} / {c['hit']:.4f} / gh {c['game_hit']:.3f} ({c['games']}g) | "
          f"{ho_s} | {p_s} | **{v['verdict']}** |")
    A('')
    A('**NOT CONFIRMED detail (3):** all three pass 2025 PBP but failed the 2026 weeks 13–16 confirmation fold below the 0.80 bar: `Q4\\|margin_band[7,9]\\|pclock<=600\\|epa8>=0` (conf 134 / 0.7537 / 23g / gh 0.739), `Q4\\|margin_band[7,9]\\|pclock<=600\\|epa12>=0.2` (conf 101 / 0.7129 / 19g / gh 0.737), `Q4\\|margin_band[7,9]\\|pclock<=600\\|last_score_by_leader` (conf 175 / 0.5943 / 17g / gh 0.706).')
    A('')
    A('**INCONCLUSIVE detail (9):** confirmation hits 0.905–1.000 but only 8–12 confirmation games (<15 pre-registered bar); every one replicates on 2025 PBP with 37–95 games and 0.856–0.964 state / 0.883–0.955 game hit: `Q4\\|margin_band[7,9]\\|pclock<=600\\|leader_redzone`, `ALL\\|margin>=14\\|opp_backed`, `H2\\|margin_band[14,16]\\|last_score_td`, `H2\\|margin_band[14,16]\\|fav`, `H2\\|margin_band[14,16]\\|pclock<=300\\|fav`, `Q4/Q4_OT\\|margin_band[10,13]\\|pclock<=300\\|never_trained`, `ALL\\|margin>=14\\|last_score_fg`, `H2\\|margin>=7\\|reg<=600\\|totline>=48`, `Q4_OT\\|margin>=7\\|totline>=48`. They need a larger confirmation sample before confirmation; 2025 PBP supports them.')
    A('')
    A('### Negative controls (diagnostic only, never confirmable)')
    A('')
    A('| Sport | Rule | Discovery n / hit | F1 / F2 hit (games) | Confirmation n / hit | Holdout | 2025 PBP n / games / hit / game hit | Verdict |')
    A('|---|---|---|---|---|---|---|---|')
    for r in scored:
        if r['kind'] != 'negctrl':
            continue
        rule = r['rule']
        d = r['discovery']
        f1, f2 = d['folds']['F1'], d['folds']['F2']
        c = r['confirmation']
        ho = r['holdout']
        ho_s = ('n/a (unobs)' if 'na' in ho else (f"{ho.get('n')} / {ho.get('hit')}" if ho.get('n', 0) > 0 else '0 / n/a'))
        p = r3v_map[rule]['pbp2025']
        A(f"| NFL | `{esc(rule)}` | {d['n']} / {d['hit']:.4f} | F1 {f1['hit']:.3f} ({f1['games']}g); F2 {f2['hit']:.3f} ({f2['games']}g) | "
          f"{c['n']} / {c['hit']:.4f} | {ho_s} | {p['n']} / {p['games']} / {p['hit']:.3f} / {p['game_hit']:.3f} | INCONCLUSIVE (negative control) |")
    A('')
    A('All negative controls behave as expected (discovery 0.656–0.865; 2025 0.584–0.890 state, 0.548–0.855 game; never near-lock).')
    A('')
    A('## Red-team of R2 work-dir 25 “CONFIRMED” band80 rules')
    A('')
    A('R2 work dir `research/freebuff_runs/00_FBQ-GB200-029-R2_work` (998 variants on 2026 PBP weeks 1–16; frozen 25 band rules; confirmation weeks 13–16) was not previously written to `lane_reports/`; this pass verifies and extends it. (The parallel `GB200-029_refill2.md` reports a different live-snapshot + 2025/2026 PBP line, not these 25 rules.)')
    A('')
    A('| Check | Result |')
    A('|---|---|')
    A(f"| Exact replication on rebuilt panel (all 25 rules, discovery/confirmation/cross-source) | **identical**, max abs diff 0.0; all_exact={rt['r2_replication']['all_exact']} |")
    ca = rt['causal_audit']
    A(f"| Causal prefix audit (200 sampled states; truncate PBP at play_id, recompute) | {ca['n_checked']} checked; {ca['n_mismatch_rows']} mismatch rows, all `run600` ±1 from same-second future XP/score events; core features (margin, leader, never_trained, lead_fallen, lead_changes, tie age, lead_age, recent_delta, total, leader_wp, leader_has_ball) 200/200 match |")
    ss = rt['same_sec_lookahead']
    A(f"| Same-second lookahead quantified (R2 clock-matched events vs strict play-order) | since_opp {ss['since_opp_diff_rows']} states (max {ss['since_opp_max_abs_diff']:.0f}s); run600 {ss['run600_diff_rows']} states (max {ss['run600_max_abs_diff']:.0f} pts); opp_int180/300 {ss['opp_int180_r2_1_strict_0']} rows R2=1 strict=0 (current-play interception; not used by the 25) |")
    sc = rt['strict_causal_r2_reeval']
    A(f"| Strict-causal re-eval of the 25 (strict since_opp) | {sc['rules_using_since_opp']} rules use since_opp; max delta discovery hit {sc['max_abs_delta_disc_hit']:.4f}, confirmation hit {sc['max_abs_delta_conf_hit']:.4f}; all confirmation hits remain >=0.80 |")
    w = rt['wp_orientation']
    A(f"| WP orientation (last 120s, 1,995 rows) | corr(wp, posteam won) = {w['corr_wp_posteam_won']}; mean wp won {w['mean_wp_posteam_won']} vs lost {w['mean_wp_posteam_lost']} -> nflfastR wp is posteam-perspective; R2 leader_wp formula correct |")
    eq = rt['equivalence']
    A(f"| Distinct masks among 25 rules | {eq['n_rules']} rules -> {eq['n_distinct_masks']} distinct masks; duplicate groups: `Q4_OT\\|margin>=7\\|poss120>=1` = `poss150>=1`, `Q4\\|margin>=7\\|poss120>=1` = `poss150>=1`; max pairwise Jaccard {eq['max_pairwise_jaccard']} |")
    st = rt['stability_full_weeks1_16']
    A(f"| LOO / LOWO / LOD stability on 230 games (weeks 1–16) | LOO min state {min(x['loo_state_min'] for x in st):.4f} / game {min(x['loo_game_min'] for x in st):.4f}; LOWO min state {min(x['lowo_state_min'] for x in st):.4f} / game {min(x['lowo_game_min'] for x in st):.4f}; LOD min state {min(x['lod_state_min'] for x in st):.4f} / game {min(x['lod_game_min'] for x in st):.4f} |")
    cm = rt['confirmation_multiplicity']
    A(f"| Confirmation-fold multiplicity (51 games, 998-test family) | state-level exact binomial H0<=0.80 passes Bonferroni 0.10/998 for {cm['n_pass_bonf_h080_state']}/25; game-level primary {cm['n_pass_bonf_h080_primary']}/25 (min p={cm['min_p080_primary']:.4f}); H0<=0.90 state-level {cm['n_pass_bonf_h090_state']}/25, primary {cm['n_pass_bonf_h090_primary']}/25 |")
    rr = rt['r2_replication']['rows']
    n95 = sum(1 for x in rr if (x['confirmation'].get('hit') or 0) >= 0.90)
    A(f"| Confirmation hit distribution | {n95}/25 rules have confirmation state hit >=0.90; all 25 have confirmation state hit >=0.80; confirmation game-entry hits 0.837–0.919 |")
    r2pass = sum(1 for r in val['r2_rules'] if r['pbp_pass'])
    A(f"| Independent 2025-season PBP validation | {r2pass}/25 pass the 80% bar (state, game-entry, every segment >=5 games); 1 fails only the POST segment (7 games, 0.714 game hit): `Q4\\|margin>=1\\|pclock<=600\\|lead_changes<=1` -> NOT CONFIRMED; other 24 CONFIRMED with 2025 replication |")
    A('')
    A('| Sport | Rule | Discovery n / hit | Confirmation n / hit / game_hit (games) | 2025 PBP n / games / hit / game hit / losses | LOO min state / game | Verdict |')
    A('|---|---|---|---|---|---|---|')
    for item in json.load(open('/workspace/master-betting/research/freebuff_runs/00_FBQ-GB200-029-R2_work/results/r2_frozen_rules.json')):
        rule = item['rule']
        x = rep_map[rule]
        d = x['discovery']
        c = x['confirmation']
        stx = stab_map[rule]
        v = r2v_map[rule]
        p = v['pbp2025']
        A(f"| NFL | `{esc(rule)}` | {d['n']} / {d['hit']:.4f} | {c['n']} / {c['hit']:.4f} / {c['game_hit']:.3f} ({c['games']}g) | "
          f"{p['n']} / {p['games']} / {p['hit']:.4f} / {p['game_hit']:.4f} / {p['losses']} | "
          f"{stx['loo_state_min']:.4f} / {stx['loo_game_min']:.4f} | **{v['verdict']}** |")
    A('')
    A('## Power math for 97%+ claims')
    A('')
    pw = rt['power']
    A(f"- With 0 losses, the one-sided 95% Clopper-Pearson lower bound reaches 0.97 only at **>=99 games**; at 179 all-win games it is 0.9834, at 230 all-win games 0.9871.")
    A(f"- BH/Bonferroni on H0 hit<=0.97 across 998 tests requires **~303 consecutive game wins** (p097 at 179 games = 0.00429, at 230 games = 0.00091 vs Bonferroni threshold 1.0e-4); the maximum pre-holdout panel here is 230 games. So **0 near-97 rules can be certified**; the lane's confirmed results sit in the 80–95% band (Blaine priority).")
    A('')
    A('## Variant count, multiple-testing ledger, and red-team note')
    A('')
    A(f"- **R3 new variants:** {scan['variants_defined']} defined; {scan['prior_collisions_skipped']} prior-name collisions skipped; {scan['variants_nonempty']} non-empty tested; {scan['variants_empty']} empty; **0 price variants**. BH primary: 0 pass H97, {scan['bh_primary']['h80']} pass H80; Bonferroni: 0 and {scan['bh_primary']['bonf80']}; conservative BH: 0 and 0. Eligible: 0 near97, {scan['elig']['band']} band80; frozen: 20 band80 + 8 negctrl.")
    A('- **R2 red-team checks:** 25-rule exact replication + 200-state causal audit + same-second lookahead quantification + strict re-evaluation + WP orientation + mask equivalence/Jaccard + LOO/LOWO/LOD + confirmation multiplicity + 2025 independent-season validation + price coverage; all red-team checks are logged as separate round-trip variants (not added to the R3 discovery BH family).')
    A('- **Feature-causality corrections:** R2 panel event features used clock comparisons (`sec >= sec[i]`) and current-row interception; R3 uses play-order indexing and prior-play interceptions, and merges XP/2-pt into the preceding TD. R3 discovery/freeze was rerun mechanically after these fixes; the final 20 frozen band rules are selected on discovery only. All 8 confirmed rules also replicate on the independent 2025 season.')
    A('- **Ledger files:** `research/freebuff_runs/00_FBQ-GB200-029-R3_work/results/r3_variant_ledger.jsonl` (523 rows: 519 non-empty variants + 4 empty) + summary record appended to `research/gb200_zero_miss/multiple_testing_ledger_gb200.jsonl`.')
    A('')
    A('## Guardrails and files')
    A('')
    A('- No bets, no orders, no trading APIs, no database writes/vacuums; read-only `file:data/snapshots.db?mode=ro` aggregate queries only; no recorder/watchdog/port/model/process touch; no git commit/push; no secrets read or printed.')
    A('- No `fs_parlay_legs.parquet` synthetic-ask (`translated_main_fair`) rows used; no ROI/EDGE claim; no maker-priced claim; only real quote counts reported descriptively.')
    A('- ET slate-date joins throughout (`start_utc` -> America/New_York or lake gameday; no raw UTC `[:10]` slicing); full multi-date discovery (179 games / 39 dates); holdout (1 game) scored once and reported separately; never used for tuning.')
    A('- Files written: `research/freebuff_runs/00_FBQ-GB200-029-R3_work/` (`r3_build.py`, `r3_scan_discovery.py`, `r3_score_conf_holdout.py`, `r3_validate_2025.py`, `r3_redteam_r2.py`, `write_report_r3.py`, `preregistration_r3.json`, `results/r3_scan_summary.json`, `results/r3_frozen_rules.json`, `results/r3_frozen_scored.json`, `results/r3_scored_summary.json`, `results/r3_validation_2025.json`, `results/r3_redteam.json`, `results/r3_variant_ledger.jsonl`, `results/r3_build_summary.json`) and this report. Intermediate panel parquets were deleted after evaluation (disk hygiene).')
    A('')

    os.makedirs(os.path.dirname(REPORT), exist_ok=True)
    with open(REPORT, 'w') as f:
        f.write('\n'.join(L) + '\n')
    print('wrote', REPORT, len('\n'.join(L)))

    # append one summary record to shared ledger
    rec = dict(recorded_pt=datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
               lane='GB200-029-R3', key='GB200-029-R3', sport='NFL',
               variants_tested=scan['variants_nonempty'],
               variants_defined=scan['variants_defined'],
               bh_h97=scan['bh_primary']['h97'], bh_h80=scan['bh_primary']['h80'],
               confirmed=sum(1 for r in scored if r3v_map[r['rule']]['verdict'] == 'CONFIRMED'),
               not_confirmed=sum(1 for r in scored if r['kind'] != 'negctrl' and r3v_map[r['rule']]['verdict'] == 'NOT CONFIRMED'),
               inconclusive=sum(1 for r in scored if r['kind'] != 'negctrl' and r3v_map[r['rule']]['verdict'] == 'INCONCLUSIVE'),
               pbp_2025_validation='284 decisive games (2025 REG+POST)',
               holdout_games=1, research_only=True)
    with open('/workspace/master-betting/research/gb200_zero_miss/multiple_testing_ledger_gb200.jsonl', 'a') as f:
        f.write(json.dumps(rec) + '\n')
    print('appended ledger record')


if __name__ == '__main__':
    main()
