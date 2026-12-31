#!/usr/bin/env python3
"""Build GB200-029_refill2.md from compact result JSONs (no raw dumps)."""
import json, os, collections

ROOT = '/workspace/master-betting'
HERE = os.path.dirname(os.path.abspath(__file__))
RES = f'{HERE}/results'
OUT = f'{ROOT}/research/gb200_zero_miss/lane_reports/GB200-029_refill2.md'
PRIOR0 = f'{ROOT}/research/freebuff_runs/gb200_029_nfl_e_live_state_work/results'
PRIOR1 = f'{ROOT}/research/freebuff_runs/gb200_029_refill1_nfl_e_live_state_work/results'

scan = json.load(open(f'{RES}/refill2_scan_summary.json'))
frozen = json.load(open(f'{RES}/refill2_frozen_rules.json'))
hold = json.load(open(f'{RES}/refill2_holdout_results.json'))
pbp_new = json.load(open(f'{RES}/refill2_pbp_new_rules.json'))
pbp_val = json.load(open(f'{RES}/refill2_pbp_validation.json'))
prior0_scan = json.load(open(f'{PRIOR0}/state_rule_scan_discovery.json'))
prior0_hold = json.load(open(f'{PRIOR0}/holdout_results.json'))
prior1_frozen = json.load(open(f'{PRIOR1}/refill1_frozen_rules.json'))
prior1_hold = json.load(open(f'{PRIOR1}/refill1_holdout_results.json'))

p0_hold_map = {r['rule']: r for r in prior0_hold['frozen_rule_results']}
p1_fold_map = {r['rule']: r for r in prior1_frozen['rules']}
p1_hold_map = {r['rule']: r for r in prior1_hold['rules']}
new_hold_map = {r['rule']: r for r in hold['rules']}
new_pbp_map = {r['rule']: r for r in pbp_new['rules']}


def esc(s):
    return str(s).replace('|', '\\|')


def fnum(x, d=4):
    if x is None:
        return 'n/a'
    return f'{x:.{d}f}'


def pct(x, d=2):
    if x is None:
        return 'n/a'
    return f'{100*x:.{d}f}%'


def fold_str(folds, game=True):
    if not folds:
        return 'n/a'
    parts = []
    for k in ('F1', 'F2', 'F3'):
        if k in folds:
            v = folds[k]
            if isinstance(v, dict):
                gh = v.get('game_hit') if game else v.get('hit')
                g = v.get('games')
                parts.append(f"{k} {gh:.3f} ({g}g)" if gh is not None else f"{k} n/a ({g}g)")
            elif isinstance(v, list) and len(v) >= 3:
                # refill0: [games, hit, game_hit]
                parts.append(f"{k} {v[2]:.3f} ({v[0]}g)")
    return '; '.join(parts)


lines = []
A = lines.append

A('# GB200-029-refill2 — NFL E_live_state refill pass 2: new causal variants + multi-season PBP validation + red-team')
A('')
A('**Lane:** GB200-029 (`E_live_state`, **NFL only**, never pooled with other sports) · **Refill pass 2** · '
  '**Date:** 2026-12-30 PT · **Research only:** no bets, no orders, no database writes, no live-system edits, no git commit/push.')
A('')
A('This is a new versioned report (`GB200-029_refill2.md`). Existing `GB200-029.md`, `GB200-029_refill1.md` and all other '
  'lane reports were read only and are unchanged (git-checked untracked/new path). Work dir: '
  '`research/freebuff_runs/gb200_029_refill2_nfl_e_live_state_work/` (script, compact result JSONs, variant ledger).')
A('')
A('## Summary')
A('')
A('- **Refill scope (new variants only):** **1,315 non-empty new variants / 1,321 parameterizations** in 9 families '
  '(causal confirmation 598, safety margin 90, required rate 21, trailing-team drought / recent lead growth 240, '
  'lead history 200, WP×margin combos 90, score context 40, Q4 clock windows 30, negative controls 6); '
  '2 name collisions with prior ledgers skipped, 4 empty cells skipped. **0 price variants.**')
A('- **Discovery universe:** 2,860 non-tied NFL states / 32 games / 9 ET dates (2026-12-10..2026-12-27) from '
  '`inputs/live_states_preholdout.jsonl`; ET dates converted from `start_utc` via America/New_York (0 mismatches).')
A('- **Holdout universe (untouched for tuning, scored once):** 74 non-tied states / **1 NFL game** '
  '(2026-12-28: DET 17-10 NYG, event `401873155`). The 2026-12-29 and 2026-12-30 captures contain **0 NFL rows**; '
  'holdout remains 1 game.')
A('- **NEW independent historical validation (nflfastR play-by-play):** 2025 full season (272 REG + 13 POST) + '
  '2026 games ET date <= 2026-12-09 (192) = **476 decisive NFL games, 60,649 deduplicated states, 106 dates** '
  '(2 ties excluded). Segments: 2025_REG 271g, 2026_PRE 192g, 2025_POST 13g. 2026-12-10..27 PBP rows were excluded '
  'from validation and used only for a pipeline QA check (45 games / 7,048 states; directionally matches the live panel).')
A('- **Multiple testing (new family):** conservative p = max(exact binomial on states, exact binomial on game-entry '
  'first states, one-sided date-cluster z with null variance p0(1-p0)/G). **BH q=0.10: 0/1,315 pass H97 and 0/1,315 pass '
  'H80; Bonferroni: 0 and 0.** Min corrected p097 = 0.496, min p080 = 0.132 (32 discovery games cannot certify 97% or '
  '80% at this multiplicity). **258** variants pass point/fold near97 gates (no BH requirement), **0** pass BH-gated band80.')
A('- **Frozen before holdout/PBP scoring:** 23 near97 rules + 6 negative controls = 29 rules. '
  '**Holdout verdicts: 0 CONFIRMED, 0 NOT CONFIRMED, 29 INCONCLUSIVE** (1 holdout game; 16 rules matched 0 states, '
  '13 matched 1-11 states, all won). No rule can clear the >=5-game confirmation bar in this holdout.')
A('- **PBP replication of new frozen rules:** **8/23 near97 replicate** (games>=20, state+game hit >=0.97, every '
  'segment >=0.97); **15/23 fail**. Best replicated new rules: `H2|leader_wp>=0.98|margin>=3|reg_clock<=900` '
  '(discovery 401 states/23g, 1.000; PBP 6,301 states/436g, state 0.9965, game 0.9908, 4 loss games) and '
  '`Q4|leader_wp>=0.98|margin>=3|period_clock<=600` (412g, state 0.9961, game 0.9927, 3 loss games). Best new '
  'non-WP state rule: `Q4/OT|margin>=7|clock<=120|conf_prev1` (307-310g, state 0.993, game 0.987, 4 loss games), '
  'essentially the same as the prior `held_ge60` rule (no material gain). Safety margin (`margin-0.75*rem_min>=6`), '
  'drought>=600, held>=600 and grew300>=3 all **fail** PBP (game-level 0.929-0.960 or 0.860).')
A('- **Red-team of prior claims (major correction):** the prior 97%+ discovery claims are **not zero-miss over 2 seasons**. '
  '`Q4_OT/Q4/H2|margin>=10|clock<=300` (discovery 19g, 1.000) -> PBP 283g, state 98.92%, game-entry **97.17%**, '
  '**8 loss games**, 2025_REG 96.95% (fails PBP segment bar; NOT CONFIRMED). `Q4_OT|margin>=8|clock<=240` -> 305g, '
  'game 97.70%, 7 losses (2026_PRE 96.88%, fails). `H2|margin>=11|reg_clock<=1200` -> 307g, state 96.19%, game 92.18%, '
  '24 losses (clearly fails). `H2|margin_band[11,17]|clock<=1200` -> 255g, game 90.59% (fails). '
  '`Q4|margin>=11|clock>=300` -> 257g, game 93.00% (fails). `H2|margin>=10|<=1200|fall_eq0` -> 323g, game 90.71% (fails). '
  'Prior rules that replicate: `ALL/Q4|leader_wp>=0.98` (470/448g, state 0.9965, game 0.989/0.991, 4-5 losses; '
  'PBP uses nflfastR WP as proxy), `Q4|margin>=7|<=120s|held>=60/120/300` (290-306g, state 0.993, game 0.987-0.993, '
  '2-5 losses), `no_trail_180/300` (272-292g, game 0.982-0.990) and extra mask `Q4_OT|margin>=9|<=240` '
  '(284g, state 0.9941, game 0.9894, 3 losses; passes PBP while margin>=8 fails a segment).')
A('- **Red-team design trap caught and removed:** forward-looking confirmation gates (next snapshot / hold 120 s) were '
  'look-ahead: with clock<=120 s, "lead holds for 120 s" checks the final winner itself (would show 100% over 422 PBP '
  'games). The first exploratory run was discarded; the final ledger has **causal** confirmation only (prior ~30-60 s '
  'snapshot, recent 60/120 s margin trend). The shared ledger carries a supersede note.')
A('- **Live price coverage (real Kalshi quotes only): unchanged.** Read-only check of `data/snapshots.db` '
  '`kalshi_ladder_snapshot` (max fetched 2026-12-30T22:53Z) finds **0 rows of KXNFLGAME** (any column), and no live '
  'NFL moneyline quote files exist. **0 price variants tested, 0 leader-side matched quotes, no price edge/ROI claim.**')
A('- **Timeout diagnostic (PBP only, NOT a deployable rule):** within Q4/OT margin>=10 & clock<=300 s, trailing team '
  'with **0 timeouts** won 1.000 of 1,062 states / 113 games; 1 timeout 0.9774, 2 timeouts 0.9831, 3 timeouts 0.9888. '
  'Live capture has no timeout field, so this cannot be deployed today; recommend adding timeouts to the live capture.')
A('- **Plain progress toward the 80%+ ladder target:** over two independent seasons, late large-lead states '
  'are ~98.7-99.3% at game level (not 100%; 2-8 losses per ~300 games), and the prior 100% discovery cells were '
  'optimistic samples. 80-95% discovery band cells measure ~92-96% state / ~91-93% game in PBP (higher than discovery); '
  'no new BH-certified band rule and no live NFL moneyline price exists to test market edge.')
A('')
A('## Data and method')
A('')
A('- **Sport:** NFL only. No databases modified. Derived extracts + historical nflfastR PBP parquet read only; '
  '`file:data/snapshots.db?mode=ro` aggregate query only for quote coverage.')
A('- **Live states:** same construction as refill 1. Discovery = NFL rows in `inputs/live_states_preholdout.jsonl` '
  'with `status=in`, not final, `period>=1`, non-null scores/`sec_remaining`, ET date <= 2026-12-27; holdout = same '
  'on `research/live_game/capture/2026-12-28..30.jsonl` (ET date >= 2026-12-28). Dedupe key = '
  '`(event_id, period, sec_remaining, home_score, away_score)` earliest kept. Tied states excluded. '
  '`period_clock` = seconds left in current quarter; `reg_clock` = `sec_remaining` for Q1-Q4, 0 in OT; '
  '`rem_half` = `sec_remaining-1800` in H1.')
A('- **PBP validation panel:** `research/ideas/data_dig/clean/nfl_play_by_play_2025.parquet` (2025 REG+POST) and '
  '`research/freebuff_runs/00_FBQ-UNIFIED_UPTIME_AND_EFFICI_work/nfl_pbp_2026.parquet` filtered to `game_date <= '
  '2026-12-09`. State = score before each play (`total_home_score`, `total_away_score`), `qtr`, '
  '`game_seconds_remaining`; dedupe key as live (first kept); decisive games only; outcome = leader wins final '
  '(incl OT); tie games excluded. `leader_wp` proxy = nflfastR `home_wp` (not ESPN WP; flagged for WP rules). '
  'Game-elapsed time drives lead age / drought / recent delta and 60 s confirmation; PBP is play-dense, so '
  '**game-entry first-state hit is the primary metric** (state hit is play-weighted).')
A('- **New causal features (no look-ahead):** `conf_prev1/prev2` = a prior state >=30 s (>=60 s) earlier had the '
  'same leader with margin>=1; `recent_delta_60/120` = leader-perspective margin change over last 60/120 s; '
  '`trail_drought` = game-elapsed seconds since trailing team last scored (or since kickoff); `wire_to_wire` = other '
  'side never led; `lead_changes`; `leader_score/trailing_score`; safety = `margin - k*rem_min`; rate = '
  '`margin/rem_min`.')
A('- **New families:** confirm (M x clock x causal gate), safety (k,S), rate, drought (drought>=120/300/600; '
  'grew300>=3/7), history (held>=600/900/1200; wire; no_changes), wp_combo (WP>=w & margin>=M & clock<=T), '
  'score_context (trail_score<= / lead_score>=), clock_window (Q4_OT margin & [Tlo,Thi]), negctrl (early leads with '
  'causal confirm + Q3 early).')
A('- **Multiple testing:** every non-empty variant logged in `results/refill2_variant_ledger.jsonl`; conservative p '
  'as above; BH q=0.10 and Bonferroni alpha=0.10/1,315 within the refill2 family. Folds: F1 ET <=2026-12-14, '
  'F2 2026-12-15..26, F3 2026-12-27. Freeze gates same as refill 1 (near97 point/fold gates; band80 also BH). '
  'Pre-registered PBP replication bar: PBP games>=20, state hit and game-entry hit >= target bar (0.97 / 0.80), '
  'every segment with >=5 games >= bar.')
A('- **Verdict rule:** holdout games>=5 -> CONFIRMED if target bar clears; games 1-4 -> INCONCLUSIVE unless clear '
  'failure; 0 matching states -> INCONCLUSIVE; negative controls never confirmed. In addition, a rule that fails the '
  'independent multi-season PBP replication bar is marked **NOT CONFIRMED** (PBP red-team failure/report separately).')
A('')
A('*Note on PBP overlap QA (2026-12-10..27 PBP vs live discovery):*')
A('')
ov = pbp_val['overlap_qa']
A('| Rule | PBP overlap n / hit / games / game hit | Live discovery n / hit / games / game hit |')
A('|---|---|---|')
for c in ov['checks']:
    p = c['pbp_overlap']; l = c['live_discovery']
    A(f"| `{esc(c['rule'])}` | {p['n']} / {fnum(p['hit'])} / {p['games']} / {fnum(p['game_hit'])} | "
      f"{l['n']} / {fnum(l['hit'])} / {l['games']} / {fnum(l['game_hit'])} |")
A('')
A(f"PBP overlap: {ov['pbp_overlap_games']} decisive games / {ov['pbp_overlap_states']} states / "
  f"{len(ov['pbp_overlap_dates'])} dates ({ov['pbp_overlap_ties']} tie excluded); live panel {ov['live_discovery_games']} games. "
  "Directionally consistent; PBP covers more games on these dates because live capture has partial slate coverage.")
A('')

# ---------------- Table 1: new frozen near97 ----------------
A('## Candidate filters — new frozen rules (NFL only)')
A('')
A('Price = `no live quote` everywhere (0 live NFL moneyline quotes). Fold stability = discovery game-entry hit (games). '
  'Holdout price = no live quote. PBP = independent 2-season historical validation (n / games / state hit / game hit / loss games). '
  'Verdict per pre-declared rule: failed PBP bar -> NOT CONFIRMED; replicated PBP but holdout only 1 game -> INCONCLUSIVE.')
A('')
A('| Sport | Rule | Discovery n / hit / price | Fold stability F1/F2/F3 | Holdout n / hit / price | PBP n / games / hit / game hit / losses | Verdict |')
A('|---|---|---|---|---|---|---|')
near_rows = [r for r in hold['rules'] if r['target'] == 'near97']
for r in near_rows:
    d = r['discovery']; h = r['holdout']
    pr = new_pbp_map[r['rule']]['pbp']
    folds = d.get('folds')
    v = ('INCONCLUSIVE (holdout 1 game; PBP replicated)' if pr.get('pbp_rep')
         else 'NOT CONFIRMED (PBP replication failed; holdout 1 game inconclusive)')
    A(f"| NFL | `{esc(r['rule'])}` | {d['n']} / {fnum(d['hit'])} / no live quote | {fold_str(folds)} | "
      f"{h['n']} / {fnum(h['hit'])} / no live quote | {pr.get('n')} / {pr.get('games')} / {fnum(pr.get('hit'))} / "
      f"{fnum(pr.get('game_hit'))} / {pr.get('n_loss_games')} | {v} |")
A('')
A(f"**New frozen near97 count:** {len(near_rows)}; PBP-replicated {sum(1 for r in near_rows if new_pbp_map[r['rule']]['pbp'].get('pbp_rep'))}; "
  f"PBP-failed {sum(1 for r in near_rows if not new_pbp_map[r['rule']]['pbp'].get('pbp_rep'))}. "
  f"Holdout: 1 game, 16 rules matched 0 states, 13 matched 1-11 states (all won).")
A('')
A('### New negative controls (diagnostic only)')
A('')
A('| Sport | Rule | Discovery n / hit | Fold stability | Holdout n / hit | PBP n / games / hit / game hit | Verdict |')
A('|---|---|---|---|---|---|---|')
for r in hold['rules']:
    if r['target'] != 'negctrl':
        continue
    d = r['discovery']; h = r['holdout']; pr = new_pbp_map[r['rule']]['pbp']
    A(f"| NFL | `{esc(r['rule'])}` | {d['n']} / {fnum(d['hit'])} | {fold_str(d.get('folds'))} | "
      f"{h['n']} / {fnum(h['hit'])} | {pr.get('n')} / {pr.get('games')} / {fnum(pr.get('hit'))} / {fnum(pr.get('game_hit'))} | "
      f"INCONCLUSIVE (negative control; holdout 1 game) |")
A('')
A('All 6 new negative controls show the expected weak PBP hit (0.70-0.91 state; Q2 early leads 0.79-0.85) vs discovery 0.899-1.000 on tiny cells.')
A('')

# ---------------- Table 2: prior red-team ----------------
A('## Red-team of prior GB200-029 / refill1 candidates on 2-season PBP')
A('')
A('Prior holdout values are from the earlier frozen scoring (one holdout game, 2026-12-28; all prior holdout verdicts INCONCLUSIVE). '
  'PBP columns are new independent historical validation. Discovery folds are from prior reports. '
  'Extra masks were discovery-only in GB200-029 and were never scored on holdout.')
A('')
A('| Sport | Rule (source) | Discovery n / hit (games / game hit) | Fold stability | Holdout n / hit (prior) | PBP n / games / state hit / game hit / losses | Verdict |')
A('|---|---|---|---|---|---|---|')
red = [r for r in pbp_val['redteam'] if 'pbp' in r]
near_tags = ('refill0_near97', 'refill1_near97', 'refill0_extra97')

extra_disc = {
    'Q4_OT|margin>=8|period_clock<=240': (181, 1.0, 19, 1.0),
    'Q4_OT|margin>=9|period_clock<=240': (169, 1.0, 19, 1.0),
    'Q4_OT|margin>=11|period_clock<=420': (207, 1.0, 17, 1.0),
    'Q4_OT|margin>=11|period_clock<=600': (287, 1.0, 17, 1.0),
    'Q4_OT|margin>=11|period_clock<=900': (423, 1.0, 17, 1.0),
    'H2|margin>=11|reg_clock<=1200': (547, 1.0, 17, 1.0),
}

def prior_row(r):
    tag = r['tag']; rule = r['rule']; pr = r['pbp']
    if tag == 'refill0_extra97':
        n, hit, games, ghit = extra_disc.get(rule, (None, None, None, None))
        disc = (n, hit, games, ghit)
        fld = '1.000/1.000/1.000 (prior report)'
        ho = (None, None, None, None, None)
        scored_holdout = False
    elif tag.startswith('refill0'):
        e = p0_hold_map.get(rule, {})
        disc = (e.get('discovery_n'), e.get('discovery_hit'), e.get('discovery_games'), e.get('discovery_game_hit'))
        fld = fold_str(e.get('discovery_folds'))
        ho = (e.get('holdout_n'), e.get('holdout_hit'), e.get('holdout_games'), e.get('holdout_game_hit'), e.get('verdict'))
        scored_holdout = True
    else:
        fz = p1_fold_map.get(rule, {})
        e = p1_hold_map.get(rule, {})
        d = fz.get('discovery', {})
        disc = (d.get('n'), d.get('hit'), d.get('games'), d.get('game_hit'))
        fld = fold_str(d.get('folds'))
        h = e.get('holdout', {})
        ho = (h.get('n'), h.get('hit'), h.get('games'), h.get('game_hit'), e.get('verdict'))
        scored_holdout = True
    if pr.get('pbp_rep') is True:
        if scored_holdout:
            v = 'INCONCLUSIVE (holdout 1 game; PBP replicated)'
        else:
            v = 'INCONCLUSIVE (not holdout-scored; PBP replicated)'
    else:
        v = 'NOT CONFIRMED (PBP replication failed; holdout 1 game inconclusive)' if scored_holdout else 'NOT CONFIRMED (PBP replication failed; not holdout-scored)'
    return disc, fld, ho, pr, v

for tag in near_tags:
    for r in red:
        if r['tag'] != tag:
            continue
        disc, fld, ho, pr, v = prior_row(r)
        src = ('GB200-029 frozen' if tag == 'refill0_near97' else
               'GB200-029 discovery-only' if tag == 'refill0_extra97' else 'refill1 frozen')
        ho_s = 'not scored' if ho[0] is None and ho[4] is None else f'{ho[0]} / {fnum(ho[1])}'
        A(f"| NFL | `{esc(r['rule'])}` ({src}) | {disc[0]} / {fnum(disc[1])} ({disc[2]}g / {fnum(disc[3])}) | {fld} | "
          f"{ho_s} | {pr.get('n')} / {pr.get('games')} / {fnum(pr.get('hit'))} / {fnum(pr.get('game_hit'))} / "
          f"{pr.get('n_loss_games')} | {v} |")
A('')
A('### Prior band-80 rules re-tested on PBP')
A('')
A('| Sport | Rule (source) | Discovery n / hit (games / game hit) | Fold stability | Holdout n / hit (prior) | PBP n / games / state hit / game hit / losses | Verdict |')
A('|---|---|---|---|---|---|---|')
for tag in ('refill0_band80', 'refill1_band80'):
    for r in red:
        if r['tag'] != tag:
            continue
        disc, fld, ho, pr, v = prior_row(r)
        src = 'GB200-029 frozen band' if tag == 'refill0_band80' else 'refill1 frozen band'
        ho_s = f'{ho[0]} / {fnum(ho[1])}'
        A(f"| NFL | `{esc(r['rule'])}` ({src}) | {disc[0]} / {fnum(disc[1])} ({disc[2]}g / {fnum(disc[3])}) | {fld} | "
          f"{ho_s} | {pr.get('n')} / {pr.get('games')} / {fnum(pr.get('hit'))} / {fnum(pr.get('game_hit'))} / "
          f"{pr.get('n_loss_games')} | {v} |")
A('')
prior_negs = [r for r in red if r['tag'] == 'refill1_negctrl']
if prior_negs:
    A(f"Prior refill1 negative controls re-tested on PBP ({len(prior_negs)} rules): "
      + '; '.join(f"`{esc(r['rule'])}` PBP {r['pbp'].get('games')}g/{fnum(r['pbp'].get('game_hit'))}" for r in prior_negs) + '.')
    A('')
A('### PBP collapse examples (loss games) for key prior 97%+ claims')
A('')
A('| Rule | PBP loss games (game_id, ET date, final) |')
A('|---|---|')
for c in pbp_val['worst_collapses']:
    if c.get('n', 0) == 0:
        continue
    ls = '; '.join(f"{l['event_id']} {l['date']} ({l['final']})" for l in c.get('loss_games', [])[:10])
    if not ls:
        ls = 'none'
    A(f"| `{esc(c['rule'])}` | {ls} |")
A('')
A('Full loss-game detail is in `results/refill2_pbp_validation.json`.')
A('')

# ---------------- discovery band context ----------------
A('## Discovery 80-95% band context (new families; NOT frozen, not scored on holdout)')
A('')
A('Under the conservative test, **0 new band80 rules pass BH q=0.10** (32 games underpowered: even 32/32 games at 0.80 '
  'gives p ~0.0008 vs BH threshold 0.10/1,315). Top discovery band cells are descriptive only:')
A('')
A('| Sport | Rule | Discovery n / hit / price | Discovery games / game hit | BH q080 | Holdout |')
A('|---|---|---|---|---|---|')
for x in scan['top_band'][:10]:
    A(f"| NFL | `{esc(x['rule'])}` | {x['n']} / {fnum(x['hit'])} / no live quote | {x['games']} / {fnum(x['game_hit'])} | "
      f"{fnum(x['q080'], 3)} | not scored (not frozen) |")
A('')
A('Independent PBP context for the prior band-80 masks shows their actual historical rates are higher than discovery: '
  '`Q4_OT/Q4|margin>=5|<=300` PBP state 0.962 / game 0.928-0.930 (383-389g); `Q4_OT/Q4|margin>=7|<=600` PBP state 0.956-0.957 '
  '/ game 0.916-0.917 (382-387g); Q3 late-lead cells 0.815-0.861 game hit (373-456g). These are 80-96% band states, '
  'not zero-miss states.')
A('')

# ---------------- timeout diag ----------------
A('## Diagnostic: trailing-team timeouts (PBP only, NOT deployable in current live capture)')
A('')
A('| Rule | Trailing team timeouts | States | Games | State hit |')
A('|---|---|---|---|---|')
for t in scan.get('timeouts_diag', []):
    if 'error' in t:
        continue
    A(f"| `{esc(t['rule'])}` | {t['trailing_timeouts']} | {t['n']} | {t['games']} | {fnum(t['hit'])} |")
A('')
A('These are state-level diagnostics (PBP is play-dense), not a frozen rule variant and not counted in the variant ledger. '
  'The live capture (`live_state_v1`) has no timeout field, so this cannot be used live until timeouts are captured.')
A('')

# ---------------- variant count & ledger ----------------
n_prior0 = len(prior0_scan)
n_prior1 = sum(1 for _ in open(f'{PRIOR1}/refill1_variant_ledger.jsonl'))
A('## Variant count, multiple-testing ledger, and red-team of the look-ahead pass')
A('')
A(f"- **This refill (valid causal grid):** {scan['parameterizations']} parameterizations -> **{scan['non_empty']} non-empty** "
  f"({scan['collisions_skipped']} name collisions skipped, {scan['empty']} empty). **0 price variants.**")
A(f"- **By family (non-empty):** " + ', '.join(f"{k} {v['non_empty']}" for k, v in scan['families'].items()) + '.')
A(f"- **BH/Bonferroni:** BH q<=0.10 H97 {scan['bh_pass']['h97']}, H80 {scan['bh_pass']['h80']}; Bonferroni H97 "
  f"{scan['bh_pass']['bonf97']}, H80 {scan['bh_pass']['bonf80']}; min p097 {fnum(scan['bh_pass']['min_p097'], 3)}, "
  f"min p080 {fnum(scan['bh_pass']['min_p080'], 3)}.")
A(f"- **Discovery eligibility / freeze:** {scan['eligible']['near97']} near97 point/fold eligible, {scan['eligible']['band80']} "
  f"BH-gated band80 eligible; frozen {frozen['n_frozen']} rules ({dict(collections.Counter(x['target'] for x in frozen['rules']))}).")
A(f"- **Lane cumulative valid rule parameterizations:** GB200-029 {n_prior0} + refill1 {n_prior1} + refill2 "
  f"{scan['non_empty']} = **{n_prior0 + n_prior1 + scan['non_empty']}** (plus 0 price variants).")
A('- **Superseded exploratory pass:** the first refill2 run (15:03 PT) included 600 forward-confirmation variants '
  '(next1/next2/hold60/hold120/keep) that were **look-ahead** for clock thresholds <= horizon (e.g. clock<=120 with '
  'hold120 checks the final winner). That grid is discarded and not used for any claim; the shared ledger summary '
  'from 15:03 is explicitly superseded by the 15:07 record.')
A('- **Files written:** `results/refill2_scan_summary.json`, `results/refill2_frozen_rules.json` (frozen before holdout/PBP), '
  '`results/refill2_holdout_results.json`, `results/refill2_pbp_new_rules.json`, `results/refill2_pbp_validation.json`, '
  '`results/refill2_variant_ledger.jsonl` (1,315 rows), `gb200_029_refill2.py`, `write_report_refill2.py`, `run.log`, and this report.')
A('- **Shared ledger:** one summary record appended to `research/gb200_zero_miss/multiple_testing_ledger_gb200.jsonl` '
  '(key `GB200-029_refill2:NFL_E_live_state`, supersedes the discarded exploratory record).')
A('')
A('## Guardrails and honest limits')
A('')
A('- Read-only on all inputs and databases (`file:data/snapshots.db?mode=ro` aggregate query only); no writes/vacuums; '
  'no recorder/watchdog/port/live model/process touched; no git commit/push; no secrets read or printed; no bets/orders.')
A('- No `fs_parlay_legs.parquet` synthetic-ask/fair rows used; no taker/maker ROI or EDGE=True claim; no maker-priced '
  'claim (maker-fill simulation not applicable). Live price columns are `no live quote` everywhere.')
A('- ET slate dates throughout (live dates converted from `start_utc`, 0 mismatches; PBP `game_date` is ET). '
  'Holdout (1 game, 2026-12-28) was never used for tuning and scored once; 2026-12-29/30 captures had 0 NFL rows. '
  'Multi-season PBP validation is independent historical data (2025 + 2026 before 2026-12-10), not holdout, and was '
  'not used to choose variants (pre-registered bar applied after freezing).')
A('- Disk hygiene: no raw prediction CSV/parquet dumps created; only compact JSON results, ledger JSONL, scripts and '
  'this report remain. No shared input parquet or other study file was modified or deleted.')
A('- **Honest limits:** (1) holdout remains 1 NFL game, so no rule is CONFIRMED on holdout; (2) two PBP seasons give '
  '~300-470 qualifying games per rule, enough to reject many 100% discovery claims but still ~2-8 loss games for the '
  'best 97%+ masks; (3) `leader_wp` rules use ESPN WP on discovery and nflfastR WP proxy on PBP, so WP-rule replication '
  'is approximate; (4) PBP has play-level states (not 60 s snapshots), so state-level hit is play-weighted and '
  'game-entry first-state hit is the primary comparison; (5) no live NFL moneyline quotes exist, so market pricing/edge '
  'cannot be assessed in this lane.')
A('')

with open(OUT, 'w') as fh:
    fh.write('\n'.join(lines) + '\n')
print('wrote', OUT, 'lines', len(lines), 'bytes', os.path.getsize(OUT))
