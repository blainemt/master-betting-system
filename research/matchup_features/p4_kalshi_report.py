"""Builds phase4_kalshi_context.json / .md from phase4_kalshi_raw.json (+ descriptive NCAAB altitude-host check vs Kalshi asks)."""
import json, numpy as np, pandas as pd
D = '/workspace/master-betting/research/matchup_features'
R = json.load(open(f'{D}/phase4_kalshi_raw.json'))['tests']
d = pd.read_pickle(f'{D}/scratch_p4_kalshi_feat.pkl')
g = pd.read_parquet('/workspace/master-betting/data/cbb/games.parquet')[['game_id', 'home_display']]; g['gid'] = g.game_id.astype(str)
t = d[(d.league == 'ncaab') & (d.kind == 'total')].merge(g, on='gid', how='left')
t['over_hit'] = np.where(t.side == 'yes', t.y, 1 - t.y); t['over_ask'] = np.where(t.side == 'yes', t.side_ask, 1 - t.side_ask)
desc = {}
rng = np.random.default_rng(5)
for lab, x in (('all_asks', t), ('informative_0.10_0.90', t[(t.side_ask > .1) & (t.side_ask < .9)])):
    a = x[x.h_alt_home == 1]; b = x[x.h_alt_home == 0]; r = (a.over_hit - a.over_ask).values; gg = a.gid.values; ug = np.unique(gg)
    bs = [np.concatenate([r[gg == u] for u in rng.choice(ug, len(ug))]).mean() for _ in range(3000)]
    desc[lab] = dict(altitude_legs=int(len(a)), altitude_games=int(len(ug)), over_hit=round(float(a.over_hit.mean()), 3), mean_over_ask=round(float(a.over_ask.mean()), 3),
                     over_hit_minus_ask=round(float(r.mean()), 3), ci95_game_clustered=[round(float(v), 3) for v in np.percentile(bs, [2.5, 97.5])],
                     non_altitude_legs=int(len(b)), non_altitude_over_hit_minus_ask=round(float((b.over_hit - b.over_ask).mean()), 3), dates=sorted(a.pt_date.unique()))
cov = d[d.kind.isin(['prop', 'side', 'total', 'team_total'])].groupby(['league', 'kind']).agg(legs=('y', 'size'), games=('event_id', 'nunique')).reset_index()
info = d[d.kind.isin(['prop', 'side', 'total', 'team_total']) & (d.side_ask > .1) & (d.side_ask < .9)].groupby(['league', 'kind']).size().rename('informative_legs').reset_index()
cov = cov.merge(info, how='left').fillna(0)
ref = pd.read_pickle(f'{D}/scratch_p4_nhl_refidx.pkl')[['gid', 'crew_pp_opp']]
d = d.merge(ref, on='gid', how='left')
nhl_ref = d[(d.league == 'nhl') & d.kind.isin(['prop', 'side', 'total']) & (d.side_ask > .1) & (d.side_ask < .9)]
ref_cov = dict(nhl_legs=int(len(nhl_ref)), with_ref_index=int(nhl_ref.crew_pp_opp.notna().sum()), note='NHL referee-crew index (as-of, prior games only) from research/context/ref_history; the referee history stops 2026-11-28, so later legs have no index. NBA referee crew index not available for the Kalshi-leg period (assignment history in ref_history ends 2026-10-20; daily context files exist only for Dec 8-10).')
out = dict(generated=pd.Timestamp.now(tz='America/Los_Angeles').strftime('%Y-%m-%d %H:%M %Z'),
           source='data/real_kalshi_combos.jsonl read directly; one row per unique (market_ticker, side); y = leg side hit; baseline = Kalshi side ask',
           coverage=cov.to_dict('records'), referee_coverage=ref_cov, n_tests=len(R), tests=R, ncaab_altitude_total_vs_kalshi_ask=desc,
           verdict_counts=pd.Series([r['verdict'] for r in R]).value_counts().to_dict())
json.dump(out, open(f'{D}/phase4_kalshi_context.json', 'w'), indent=1, default=str)
def vs(v): return {'PASS': 'PASS', 'LEAD': 'LEAD'}.get(v, 'worse' if 'worse' in v else ('untestable' if 'UNTEST' in v else 'none'))
tab = ['| test | legs | non-zero WF rows | fixed dB | WF dBrier vs B1 [95% CI] | nights won/eval | one-sided p | Holm p | forward dB (n) | verdict |', '|---|---:|---:|---:|---|---:|---:|---:|---:|---|']
for x in R:
    w, f, n, fw = x['wf'], x['fixed'], x['nights'], x['fwd']
    tab.append('| %s | %d | %d | %s | %s | %s | %s | %s | %s | %s |' % (x['id'].replace('|', ' / '), x['n_rows'], (w or {}).get('n_nonzero', 0),
        ('%+.5f' % f['dB']) if f else '-', ('%+.5f [%+.5f, %+.5f]' % (w['dB'], *w['dB_ci'])) if w and w.get('dB_ci') else (('%+.5f' % w['dB']) if w else '-'),
        ('%d/%d' % (n['won_both'], n['evaluable'])) if n else '-', ('%.3f' % w['p1_improve']) if w and w.get('p1_improve') is not None else '-',
        ('%.2f' % x['holm_wf']) if x['holm_wf'] is not None else '-', ('%+.5f (%d)' % (fw['dB'], fw['n'])) if fw else '-', vs(x['verdict'])))
vc = out['verdict_counts']
da, di = desc['all_asks'], desc['informative_0.10_0.90']
md = f"""# Phase 4 add-on: context factors against Kalshi prices (logged Kalshi combo legs)

Generated {out['generated']} (PT). Scripts: `p4_kalshi_legs.py` (parse + map legs), `p4_kalshi_feat.py` (features, subject side), `p4_kalshi_refs.py` (NHL referee index), `p4_kalshi_run.py`, `p4_kalshi_report.py`. Full detail in `phase4_kalshi_context.json`.

## Result
**Nothing passes** ({vc.get('PASS', 0)} PASS, {vc.get('LEAD', 0)} LEAD, {sum(v for k, v in vc.items() if k == 'NO EDGE')} no edge, {sum(v for k, v in vc.items() if 'worse' in k)} significantly worse, {sum(v for k, v in vc.items() if 'UNTEST' in k)} untestable, of {len(R)} tests). The file has usable rows, but only for NBA and NHL player props; the game-market and NCAAB groups are too small once restricted to informative prices.

## Data
- `data/real_kalshi_combos.jsonl` read directly. One row per unique (market_ticker, side); y = 1 if the leg's side hit; baseline = the Kalshi side ask. 504 legs have slightly different asks across duplicate tickets (first non-null used).
- Legs are our own placed parlay legs, so they are **selected** (mostly high-priced favourites: median ask about 0.85). Only 0.10-0.90 asks are used ("informative").
- Ticker → game mapping by team codes: NBA 2122/2122, NHL 898/898, NCAAB 391/504 by exact abbreviation, plus 34 NCAAB totals by unique final-total match.
- Coverage (legs / games / informative legs): """ + '; '.join(f"{r['league']} {r['kind']} {r['legs']}/{r['games']}/{int(r['informative_legs'])}" for r in out['coverage']) + f"""
- Referee crew indices: {ref_cov['with_ref_index']} of {ref_cov['nhl_legs']} NHL legs have the NHL crew index (history stops 2026-11-28). NBA referee crew index not available for this period (assignment history ends 2026-10-20). NCAAB has no referee index.

## Method
Same as phase 4: B1 = logistic recalibration of logit(Kalshi ask) on earlier legs; factor model adds signed factor columns. Fixed split (train ≤ Nov 30, test Dec 1-7) only exists where there are test legs; expanding daily walk-forward from the 5th distinct date; forward = Dec 8-9. Game-clustered bootstrap; one-sided improvement p; Holm over all {len(R)} tests. Verdict rules as in `p4_report.py` (PASS needs WF CI < 0, Holm < 0.05, fixed improves, ≥ 8 evaluable nights with ≥ 60% won, ≥ 100 non-zero rows).

## Only lead: NHL props, travel
NHL props travel: WF dBrier −0.00320 [−0.00585, −0.00072], fixed −0.00443, one-sided p 0.019, but **Holm 1.00**, only 2/5 evaluable nights won, and the forward check (Dec 8-9, n=66) is **+0.0190 (worse)**. Treat as noise; not a candidate.

## NCAAB altitude-host totals vs Kalshi asks (descriptive, for the pre-registered watch)
Altitude-host total legs: {da['altitude_legs']} legs in {da['altitude_games']} games (all asks): over hit {da['over_hit']:.3f} vs mean OVER ask {da['mean_over_ask']:.3f}, difference {da['over_hit_minus_ask']:+.3f}, game-clustered 95% CI [{da['ci95_game_clustered'][0]:+.3f}, {da['ci95_game_clustered'][1]:+.3f}]. Informative asks only: {di['altitude_legs']} legs, difference {di['over_hit_minus_ask']:+.3f} [{di['ci95_game_clustered'][0]:+.3f}, {di['ci95_game_clustered'][1]:+.3f}]. Non-altitude total legs: {da['non_altitude_over_hit_minus_ask']:+.3f}. Same direction as the discovery lead, but 6 games is far too few, and these are ladder rungs from our tickets, not the closing main line. It does not satisfy the prereg's "beats our Kalshi prices" condition.

## Caveats
- Selection: legs come from tickets we chose to place, mostly overs/unders at high asks; results describe that slice, not the full Kalshi board.
- Fixed split is missing for NBA/NHL game markets and NCAAB (no Dec 1-7 legs), so those tests rest on walk-forward only and are mostly untestable.
- Ladder rungs within a game are correlated; bootstrap is clustered by game.

## All tests
""" + '\n'.join(tab) + '\n'
open(f'{D}/phase4_kalshi_context.md', 'w').write(md)
print(out['verdict_counts']); print(json.dumps(desc, indent=1))
