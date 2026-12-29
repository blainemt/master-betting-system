"""Forward/shadow scorer for the 4 preregistered phase-3 terms (PREREG_PHASE3.md, frozen in phase3_frozen_terms.json).
Run by hand:  cd research/matchup_features && nice python3 p3_forward.py [--refresh-logs] [--fetch-nhl-toi]
- Pulls settled Dabble NBA/NHL pick_log rows with PT game date >= 2026-12-08 (read-only, mode=ro, bounded by id).
- Optionally rebuilds as-of logs from cached box scores (build_logs.py, p2_nhl_logs.py; --fetch-nhl-toi re-pulls NHL TOI).
- Applies FROZEN term and FROZEN B1 params (no refit), scores the forward gate (G1 every night n>=30 in scope, G2 pooled
  game-clustered CI + Holm across 4 terms, G3 >= 7 evaluable nights). Writes phase3_forward.json. No cron, no writes to DBs."""
import sys, json, math, subprocess, sqlite3, numpy as np, pandas as pd
D = '/workspace/master-betting/research/matchup_features'
sys.path.insert(0, D)
from p2_core import prep, brier, ll, boot
import p3_data
from p3_terms import apply
import os
START = os.environ.get('MF_FWD_START', '2026-12-08')  # override only for pipeline smoke tests
ID_FLOOR = 358000  # pick_log id well below the first Dec 8 row (max id was 368110 at 2026-12-08 ~3 PM PT)

def pull():
    c = sqlite3.connect('file:/workspace/master-betting/data/master.db?mode=ro', uri=True, timeout=30)
    q = f"""select id, shown_at, lower(league) league, event_id, player, market, selection, line, venue, venue_implied, model_prob, cal_p,
    market_nv, result, start_utc, leg_key, projected_stat from pick_log where id > {ID_FLOOR} and venue='Dabble'
    and lower(league) in ('nba','nhl') and result in ('win','loss')"""
    d = pd.read_sql(q, c); c.close()
    d['start'] = pd.to_datetime(d.start_utc, utc=True, format='ISO8601', errors='coerce'); d['shown'] = pd.to_datetime(d.shown_at, utc=True, format='ISO8601', errors='coerce')
    d = d[d.shown < d.start].sort_values(['shown', 'id']).drop_duplicates(['venue', 'leg_key'], keep='first')
    d['pt_date'] = d.start.dt.tz_convert('America/Los_Angeles').dt.strftime('%Y-%m-%d'); d = d[d.pt_date >= START]
    d['y'] = (d.result == 'win').astype(int)
    return d.drop(columns=['start', 'shown'])

def pval(e, ci):
    se = (ci[1] - ci[0]) / 3.92
    return 1.0 if se <= 0 else float(math.erfc(abs(e) / se / math.sqrt(2)))

if __name__ == '__main__':
    if '--refresh-logs' in sys.argv or '--fetch-nhl-toi' in sys.argv:
        if '--fetch-nhl-toi' in sys.argv: subprocess.run(['nice', 'python3', f'{D}/fetch_nhl_toi.py'], check=True, cwd=D)
        subprocess.run(['nice', 'python3', f'{D}/build_logs.py'], check=True, cwd=D)
        subprocess.run(['nice', 'python3', f'{D}/p2_nhl_logs.py'], check=True, cwd=D)
    d = pull()
    out = dict(start=START, rows=int(len(d)), by_league=d.groupby('league').size().to_dict() if len(d) else {}, terms={})
    if d.empty:
        print('no settled Dabble NBA/NHL rows dated >= 2026-12-08 yet'); json.dump(out, open(f'{D}/phase3_forward.json', 'w'), indent=1); sys.exit(0)
    d[d.league == 'nba'].to_pickle(f'{D}/scratch_fwd_nba.pkl'); d[d.league == 'nhl'].to_pickle(f'{D}/scratch_fwd_nhl.pkl')
    p3_data.SRC.update(nba=f'{D}/scratch_fwd_nba.pkl', nhl=f'{D}/scratch_fwd_nhl.pkl')
    import features
    nb = d[(d.league == 'nba') & d.model_prob.notna()]
    if len(nb): features.build(nb).to_pickle(f'{D}/scratch_fwd_nba_feat.pkl'); p3_data.SRC['nba_feat'] = f'{D}/scratch_fwd_nba_feat.pkl'
    fz = json.load(open(f'{D}/phase3_frozen_terms.json'))
    scope = {'nhl_points_under_cal': lambda x: (x.market == 'PROP:player_points').values}
    for term, fn in p3_data.DATA.items():
        try: x = fn()
        except Exception as e: out['terms'][term] = dict(error=str(e)); continue
        if x.empty: out['terms'][term] = dict(n=0); continue
        sc = scope.get(term, lambda x: np.ones(len(x), bool))(x); x = x[sc]
        if x.empty: out['terms'][term] = dict(n=0); continue
        b = fz[term]['b1_params']; pb = 1 / (1 + np.exp(-(b['icpt'] + b['logit_model'] * x.lp.values))); pt = apply(fz[term]['params'], x, term)
        y = x.y.values.astype(float); nights = []
        for dd in sorted(x.pt_date.unique()):
            m = (x.pt_date == dd).values; n = int(m.sum())
            r = dict(night=dd, n=n, brier_b1=brier(pb[m], y[m]), brier_term=brier(pt[m], y[m]), ll_b1=ll(pb[m], y[m]), ll_term=ll(pt[m], y[m]))
            r['gate'] = 'insufficient sample' if n < 30 else ('pass' if r['brier_term'] < r['brier_b1'] and r['ll_term'] < r['ll_b1'] else 'fail'); nights.append(r)
        ev = [r for r in nights if r['gate'] != 'insufficient sample']
        po = boot(pb, pt, y, x.event_id.values) if x.event_id.nunique() >= 5 else None
        out['terms'][term] = dict(n=int(len(x)), games=int(x.event_id.nunique()), raw_brier=brier(x.p0.values, y), b1_brier=brier(pb, y), term_brier=brier(pt, y),
                                  raw_ll=ll(x.p0.values, y), b1_ll=ll(pb, y), term_ll=ll(pt, y), nights=nights, evaluable=len(ev),
                                  G1=bool(ev) and all(r['gate'] == 'pass' for r in ev), G3=len(ev) >= 7, pooled=po,
                                  p=max(pval(po['d_brier'], po['brier_ci']), pval(po['d_ll'], po['ll_ci'])) if po else 1.0)
    ok = {k: v for k, v in out['terms'].items() if 'p' in v}
    ps = sorted((v['p'], k) for k, v in ok.items()); rm = 0
    for i, (p, k) in enumerate(ps):
        rm = max(rm, min(1, (len(ps) - i) * p)); v = ok[k]; v['holm_p'] = rm
        v['G2'] = bool(v['pooled'] and v['pooled']['brier_ci'][1] < 0 and v['pooled']['ll_ci'][1] < 0 and rm < 0.05)
        v['verdict'] = 'PASS' if (v['G1'] and v['G2'] and v['G3']) else ('PENDING' if not v['G3'] else 'FAIL')
    json.dump(out, open(f'{D}/phase3_forward.json', 'w'), indent=1, default=str)
    for k, v in out['terms'].items(): print(k, {kk: v.get(kk) for kk in ('n', 'games', 'b1_brier', 'term_brier', 'evaluable', 'G1', 'G2', 'G3', 'holm_p', 'verdict', 'error')})
