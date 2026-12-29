"""Grade + refit the live (in-game) estimator per research/model_v2/PREREG.md.

python3 research/model_v2/live_eval.py [--date 2026-10-21]
Writes research/model_v2/results_<date>.json and prints tables.
"""
import json, math, os, sys, urllib.request, itertools, collections
import numpy as np
from statistics import NormalDist
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
from research.model_v2 import live_v2
ND = NormalDist()
DATE = sys.argv[sys.argv.index('--date')+1] if '--date' in sys.argv else '2026-10-21'
EVENTS = {'PHX@POR': '401909841', 'GSW@LAL': '401909092', 'SAC@LAC': '401909842', 'DAL@HOU': '401909840'}
FIX = {'GS': 'GSW', 'SA': 'SAS', 'NY': 'NYK', 'NO': 'NOP', 'UTAH': 'UTA', 'WSH': 'WAS'}
STAT = {'pts': 'points', 'reb': 'rebounds', 'ast': 'assists', 'tpm': 'threePointFieldGoalsMade-threePointFieldGoalsAttempted'}
FIN = os.path.join(ROOT, f'data/live_snipe/finals_{DATE}.json')
E_ = 1e-4

def finals():
    if os.path.exists(FIN): return json.load(open(FIN))
    out = {}
    for g, eid in EVENTS.items():
        j = json.load(urllib.request.urlopen(f'https://site.api.espn.com/apis/site/v2/sports/basketball/nba/summary?event={eid}', timeout=20))
        c = j['header']['competitions'][0]
        if not c['status']['type'].get('completed'): raise SystemExit(f'{g} not final')
        b = {'_score': {FIX.get(x['team']['abbreviation'], x['team']['abbreviation']): int(x['score']) for x in c['competitors']},
             '_home': (lambda h: FIX.get(h, h))([x for x in c['competitors'] if x['homeAway'] == 'home'][0]['team']['abbreviation']), '_players': {}}
        for t in j['boxscore']['players']:
            s = t['statistics'][0]; keys = s['keys']
            for a in s['athletes']:
                d = dict(zip(keys, a.get('stats') or []))
                v = {k: (int(str(d.get(ek, '0') or '0').split('-')[0]) if str(d.get(ek, '0') or '0').split('-')[0].isdigit() else 0) for k, ek in STAT.items()}
                try: v['min'] = float(d.get('minutes') or 0)
                except Exception: v['min'] = 0.0
                v['starter'] = bool(a.get('starter')); v['name'] = a['athlete']['displayName']
                b['_players'][a['athlete']['id']] = v
        out[g] = b
    json.dump(out, open(FIN, 'w'), indent=1)
    return out

def outcome(r, F):
    b = F.get(r['game'])
    if not b: return None
    if r.get('kind') == 'game_line':
        sc = b['_score']; tm = ''.join(ch for ch in r['ticker'].split('-')[-1] if ch.isalpha())
        if r['stat'] == 'KXNBATOTAL': return int(sum(sc.values()) > r['strike'])
        if tm not in sc: return None
        opp = [v for k, v in sc.items() if k != tm][0]
        return int(sc[tm] - opp > (r['strike'] or 0))
    v = b['_players'].get(r.get('aid'))
    if v is None: v = next((p for p in b['_players'].values() if p['name'] == r.get('player')), None)
    if v is None: return None
    return int(v[r['stat']] >= r['strike'])

def ll(p, y): p = min(max(p, E_), 1-E_); return -math.log(p if y else 1-p)
def lg(p): p = min(max(p, E_), 1-E_); return math.log(p/(1-p))
def sg(x): return 1/(1+math.exp(-x))

def load():
    path = os.path.join(ROOT, f'data/live_snipe/scans_{DATE}.jsonl')
    rows = list({(r['scan_ts'], r['ticker']): r for r in (json.loads(l) for l in open(path) if l.strip())}.values())
    F = finals(); out = []
    for r in rows:
        if not (r.get('bid') or 0) > 0 or r['ask'] >= .995: continue
        y = outcome(r, F)
        if y is None: continue
        r['y'] = y; r['mid'] = (r['ask']+r['bid'])/2; r['kind2'] = 'game_line' if r.get('kind') == 'game_line' else 'prop'
        r['sub'] = r['stat'] if r['kind2'] == 'prop' else {'KXNBATOTAL': 'total', 'KXNBASPREAD': 'spread', 'KXNBAGAME': 'ml'}[r['stat']]
        r['home'] = F[r['game']]['_home']
        out.append(r)
    pre = {r['game']: (r['pre_total'], r['pre_spread_home']) for r in out if 'pre_total' in r}
    for r in out:  # early glscan rows (19:46-19:50 PT) did not log pregame inputs; they are constant per game
        if r['kind2'] == 'game_line' and 'pre_total' not in r and r['game'] in pre: r['pre_total'], r['pre_spread_home'] = pre[r['game']]
    cnt = collections.Counter(r['ticker'] for r in out)
    for r in out: r['w'] = 1/cnt[r['ticker']]
    return out, F

def score(rows, key):
    W = sum(r['w'] for r in rows)
    return dict(n_rows=len(rows), n_mkts=round(W), ll_mw=sum(r['w']*ll(r[key], r['y']) for r in rows)/W,
                brier_mw=sum(r['w']*(r[key]-r['y'])**2 for r in rows)/W, ll_row=sum(ll(r[key], r['y']) for r in rows)/len(rows))

def fit_w(rows, kf='est'):
    best = None
    for w in np.arange(0, 1.0001, .05):
        s = sum(r['w']*ll(sg(w*lg(r[kf])+(1-w)*lg(r['mid'])), r['y']) for r in rows)
        if best is None or s < best[0]: best = (s, float(w))
    return best[1]

def fit_logit(rows, kf='est', l2=1.0):
    X = np.array([[1, lg(r[kf]), lg(r['mid'])] for r in rows]); y = np.array([r['y'] for r in rows]); w = np.array([r['w'] for r in rows])
    b = np.array([0., 0., 1.])
    for _ in range(50):
        p = 1/(1+np.exp(-X@b)); g = X.T@(w*(p-y)) + l2*(b-np.array([0, 0, 1])); H = (X.T*(w*p*(1-p)))@X + l2*np.eye(3)
        b -= np.linalg.solve(H, g)
    return b.tolist()

def gl_grid(grp):
    if grp == 'total': return [dict(sd_mult=k, shrink=0.12, pace_w=a) for k in (0.75, 1.0, 1.25, 1.5, 1.75, 2.0) for a in (0.0, 0.1, 0.2, 0.3, 0.5)]
    return [dict(sd_mult=k, shrink=c, pace_w=0.3) for k in (0.75, 1.0, 1.25, 1.5, 1.75, 2.0) for c in (0.0, 0.12, 0.25, 0.4, 0.6)]

def gl_recompute(rows, P):
    for r in rows: r['est3'] = live_v2.game_line_est(r, home=r['home'], **P)

def logo(rows, kind):
    games = sorted({r['game'] for r in rows}); res = collections.defaultdict(list); fold = {}
    for g in games:
        tr = [r for r in rows if r['game'] != g]; te = [r for r in rows if r['game'] == g]
        w = fit_w(tr); b = fit_logit(tr)
        for r in te:
            r['m2'] = sg(w*lg(r['est'])+(1-w)*lg(r['mid'])); r['m4'] = sg(b[0]+b[1]*lg(r['est'])+b[2]*lg(r['mid']))
        f = dict(w_m2=w, b_m4=b)
        if kind == 'game_line':
            f['m3'] = {}
            for grp in ('total', 'margin'):
                trg = [r for r in tr if (r['sub'] == 'total') == (grp == 'total')]; teg = [r for r in te if (r['sub'] == 'total') == (grp == 'total')]
                best = None
                for P in gl_grid(grp):
                    gl_recompute(trg, P); w3 = fit_w(trg, 'est3')
                    s_ = sum(r['w']*ll(sg(w3*lg(r['est3'])+(1-w3)*lg(r['mid'])), r['y']) for r in trg)
                    s0 = sum(r['w']*ll(r['est3'], r['y']) for r in trg)
                    if best is None or s_ < best[0]: best = (s_, P, w3)
                _, P, w3 = best; gl_recompute(teg, P)
                for r in teg: r['m3'] = sg(w3*lg(r['est3'])+(1-w3)*lg(r['mid'])); r['est3_raw'] = r['est3']
                f['m3'][grp] = dict(params=P, w=w3)
        fold[g] = f
    keys = ['est', 'mid', 'm2', 'm4'] + (['m3', 'est3_raw'] if kind == 'game_line' else [])
    if kind == 'game_line':
        for grp in ('total', 'margin'):
            sub = [r for r in rows if (r['sub'] == 'total') == (grp == 'total')]
            print(grp, {k: round(score(sub, k)['ll_mw'], 4) for k in keys}, {g: {k: round(score([r for r in sub if r['game'] == g], k)['ll_mw'], 4) for k in keys} for g in games}, file=sys.stderr)
    per_game = {g: {k: score([r for r in rows if r['game'] == g], k)['ll_mw'] for k in keys} for g in games}
    return {k: score(rows, k) for k in keys}, per_game, fold

def edge_table(rows, key, thr=.03):
    sel = [r for r in rows if r[key]-r['ask'] >= thr]
    if not sel: return dict(n_rows=0)
    W = sum(r['w'] for r in sel)
    hit = sum(r['w']*r['y'] for r in sel)/W; ask = sum(r['w']*r['ask'] for r in sel)/W
    roi = sum(r['w']*(r['y']/r['ask']-1) for r in sel)/W
    return dict(n_rows=len(sel), n_mkts=round(W, 1), hit=round(hit, 3), mean_ask=round(ask, 3), mean_p=round(sum(r['w']*r[key] for r in sel)/W, 3), roi_per_dollar=round(roi, 3))

def calib(rows, key, edges=(0, .1, .3, .5, .7, .9, 1.0001)):
    out = []
    for lo, hi in zip(edges, edges[1:]):
        b = [r for r in rows if lo <= r[key] < hi]
        if b:
            W = sum(r['w'] for r in b); out.append(dict(bin=f'{lo:.1f}-{min(hi,1):.1f}', n_mkts=round(W, 1), mean_p=round(sum(r['w']*r[key] for r in b)/W, 3), hit=round(sum(r['w']*r['y'] for r in b)/W, 3)))
    return out

def state(r):
    rem = r.get('rem_game') or r.get('minutes_remaining_game') or 0
    t = 'Q1-Q2 (>24m left)' if rem > 24 else ('Q3 (12-24m)' if rem > 12 else 'Q4 (<12m)')
    m = r.get('margin') or 0; mg = 'close (<10)' if m < 10 else ('mid (10-19)' if m < 20 else 'blowout (20+)')
    return t, mg

def main():
    rows, F = load(); R = dict(date=DATE, finals={g: b['_score'] for g, b in F.items()})
    for kind in ('prop', 'game_line'):
        sub = [r for r in rows if r['kind2'] == kind]
        agg, pg, fold = logo(sub, kind)
        R[kind] = dict(logo=agg, per_game_ll=pg, folds=fold, calib_est=calib(sub, 'est'), calib_mid=calib(sub, 'mid'),
                       edge_est=edge_table(sub, 'est'), edge_m2=edge_table(sub, 'm2'), edge_m4=edge_table(sub, 'm4'),
                       by_sub={s: {k: score([r for r in sub if r['sub'] == s], k) for k in ('est', 'mid', 'm2', 'm4')} | {'edge_est': edge_table([r for r in sub if r['sub'] == s], 'est')} for s in sorted({r['sub'] for r in sub})},
                       by_state={' / '.join(st): {k: score([r for r in sub if state(r) == st], k)['ll_mw'] for k in ('est', 'mid', 'm2')} | {'n_mkts': round(sum(r['w'] for r in sub if state(r) == st), 1), 'edge_est': edge_table([r for r in sub if state(r) == st], 'est')} for st in sorted({state(r) for r in sub})},
                       full_fit=dict(w_m2=fit_w(sub), b_m4=fit_logit(sub)))
        if kind == 'game_line':
            R[kind]['edge_m3'] = edge_table(sub, 'm3')
            # directional bias: est - mid when est favors leader
            lead_rows = [r for r in sub if r['sub'] != 'total']
            R[kind]['mean_est_minus_mid'] = {s: round(sum(r['w']*(r['est']-r['mid']) for r in sub if r['sub'] == s)/max(1e-9, sum(r['w'] for r in sub if r['sub'] == s)), 4) for s in ('spread', 'total', 'ml')}
    json.dump(R, open(os.path.join(ROOT, f'research/model_v2/results_{DATE}.json'), 'w'), indent=1, default=float)
    print(json.dumps(R, indent=1, default=float))

if __name__ == '__main__':
    main()
