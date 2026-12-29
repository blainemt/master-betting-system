"""Leakage-safe old-vs-fresh team-history comparison on identical settled legs.

Population: research/overnight_nov3/engine_round_27/audit_v1/offered_rows.json
(870 Kalshi NBA total sides, 15 games, Nov 5/6/9, pseudo-freeze 21:15 UTC with
captured mid + outcome). Old arm = Nov-4 snapshot history strictly before the
target date. Fresh arm = same + finals RECORDED before that freeze
(models.history_freshness). Same fitted artifact, covariance, calibrators.
Raw model probabilities compared (as round 27 did). Read-only; no network.
"""
import json, math, sys
from collections import defaultdict
from pathlib import Path
ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from models import gamelines_certified as gc, history_freshness as hf
HERE = Path(__file__).resolve().parent

rows = json.load(open(ROOT / 'research/overnight_nov3/engine_round_27/audit_v1/offered_rows.json'))
snap = json.load(open(hf.SNAPSHOT))['nba']
sched = hf.espn_schedule()
cache, audits, rowcache = {}, {}, {}

def hist(day, freeze, fresh):
    k = (day, freeze, fresh)
    if k not in cache:
        base = [r for r in snap if r['date'] < day]
        if fresh:
            fin = hf.known_finals(freeze, sched)
            h, added = hf.refresh(base, freeze, fin)
            h = [r for r in h if r['date'] < day]
            audits[day] = dict(old=hf.audit(base, freeze, target_day=day, finals=fin),
                               fresh=hf.audit(h, freeze, target_day=day, finals=fin),
                               appended=len([r for r in added if r['date'] < day]),
                               appended_without_rates=len([r for r in added if r['date'] < day and not r['rates_from_box']]))
            cache[k] = h
        else:
            cache[k] = base
    return cache[k]

def prob(r, fresh):
    ev = sched[r['gid']]; day = r['date']
    game = dict(gid=r['gid'], home=ev['home'], away=ev['away'], neutral=ev['neutral'], season=hf._season(day), start_utc=ev['start_utc'])
    k = (r['gid'], day, r['freeze'], fresh)
    if k not in rowcache:
        h = hist(day, r['freeze'], fresh)
        assert all(x['date'] < day for x in h)
        rowcache[k] = gc.panel(list(h) + [dict(game, date=day, home_score=None, away_score=None)], 'nba')[-1]
    out = gc.forecast('nba', day, dict(panel_row=rowcache[k]), 'TOTAL', 'over' if r['side'] == 'yes' else 'under', r['line'])
    return out['raw_prob'], out['features_asof']

clip = lambda p: min(1 - 1e-6, max(1e-6, p))
ll = lambda p, y: -(y * math.log(clip(p)) + (1 - y) * math.log(1 - clip(p)))
br = lambda p, y: (p - y) ** 2

scored = []
for r in rows:
    if r.get('outcome') not in (0, 1) or r.get('market_midpoint') is None:
        continue
    po, ao = prob(r, False); pf, af = prob(r, True)
    scored.append(dict(r, old=po, fresh=pf, asof_old=ao, asof_fresh=af))

def summarize(pop):
    out = {}
    for arm in ('old', 'fresh', 'market_midpoint'):
        g = defaultdict(list)
        for r in pop: g[r['gid']].append(r)
        gw = lambda f: sum(sum(f(x[arm], x['outcome']) for x in v) / len(v) for v in g.values()) / len(g)
        rw = lambda f: sum(f(x[arm], x['outcome']) for x in pop) / len(pop)
        out[arm] = dict(game_weighted_logloss=round(gw(ll), 6), game_weighted_brier=round(gw(br), 6),
                        row_logloss=round(rw(ll), 6), row_brier=round(rw(br), 6))
    return dict(sides=len(pop), games=len({r['gid'] for r in pop}), dates=sorted({r['date'] for r in pop}), scores=out)

def selected(pop, arm):
    # Unchanged round-27 diagnostic rule: raw >= 0.85 and raw - side ask >= 0.03
    s = [r for r in pop if r[arm] >= 0.85 and r.get('ask') is not None and r[arm] - r['ask'] >= 0.03]
    return dict(n=len(s), hits=sum(r['outcome'] for r in s), mean_p=round(sum(r[arm] for r in s) / len(s), 4) if s else None,
                mean_mid=round(sum(r['market_midpoint'] for r in s) / len(s), 4) if s else None,
                games=len({r['gid'] for r in s}))

changed = [r for r in scored if abs(r['old'] - r['fresh']) > 1e-12]
unchanged_games = sorted({r['gid'] for r in scored} - {r['gid'] for r in changed})
by_date = {d: summarize([r for r in scored if r['date'] == d]) for d in sorted({r['date'] for r in scored})}
res = dict(
    population='round-27 offered_rows (Kalshi NBA totals, freeze 21:15 UTC)',
    all=summarize(scored), by_date=by_date,
    changed_games_only=summarize(changed) if changed else None,
    unchanged_games=len(unchanged_games),
    max_abs_prob_shift_pts=round(100 * max(abs(r['old'] - r['fresh']) for r in scored), 3),
    selected=dict(old=selected(scored, 'old'), fresh=selected(scored, 'fresh')),
    reproduces_round27_incumbent_raw=max(abs(r['old'] - r['incumbent_raw']) for r in scored),
    freshness_audits={d: dict(stale_teams_old=a['old']['stale_teams'], stale_teams_fresh=a['fresh']['stale_teams'],
                              appended=a['appended'], appended_without_rates=a['appended_without_rates'])
                      for d, a in audits.items()},
)
# Zero-change check on dates where the snapshot was already complete (Oct 29-Nov 4 freezes).
zero = {}
for day in ['2026-10-29', '2026-10-30', '2026-10-31', '2026-11-02', '2026-11-04']:
    fz = day + 'T21:15:00+00:00'
    base = [r for r in snap if r['date'] < day]
    fin = hf.known_finals(fz, sched)
    h, added = hf.refresh(base, fz, fin)
    a = hf.audit(base, fz, target_day=day, finals=fin)
    zero[day] = dict(appended=len([r for r in added if r['date'] < day]), stale_teams=a['stale_teams'],
                     finals_known=len(fin), identical_history=[r for r in h if r['date'] < day] == base)
res['complete_dates_zero_change'] = zero
(HERE / 'evaluation.json').write_text(json.dumps(res, indent=1))
print(json.dumps({k: v for k, v in res.items() if k != 'by_date'}, indent=1))
print(json.dumps(by_date, indent=1))
