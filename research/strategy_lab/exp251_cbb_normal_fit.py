#!/usr/bin/env python3
"""Exp 251: IDEA-318 normal-CDF fit of CBB Kalshi spread ladders + V-318a addendum ledger. Spec exp251_SPEC_cbb_normal_fit.md (hash exp251_SHA256.txt). PAPER, read-only.
  python3 exp251_cbb_normal_fit.py fit | freeze --date D | score"""
import os, sys, json, math, hashlib, datetime, collections
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H); sys.dont_write_bytecode = True
import numpy as np
from scipy.optimize import least_squares
import exp225_drift_dose as X
import exp247_cbb_dog_shadow as S7
F, M = X.F, X.M
ROOT = S7.ROOT; REC = os.path.join(ROOT, 'research', 'ncaab', 'capture', 'quotes.jsonl'); EGM = os.path.join(ROOT, 'research', 'ncaab', 'capture', 'event_game_map.json'); PT = S7.PT
FWD = os.path.join(H, 'exp251_forward'); FROZEN = os.path.join(FWD, 'frozen.jsonl'); FWD0 = '2026-12-10'
def Phi(z): return 0.5 * (1 + math.erf(z / math.sqrt(2)))
def fit(points):
    """points: list of (team, X, p). returns dict or None."""
    pts = [(t, x, p) for t, x, p in points if 0.02 <= p <= 0.98]
    teams = sorted({t for t, _, _ in pts})
    if len(pts) < 3 or len({x for _, x, _ in pts}) < 2 or not (1 <= len(teams) <= 2): return None
    A = teams[0]; sgn = np.array([1.0 if t == A else -1.0 for t, _, _ in pts]); xs = np.array([x for _, x, _ in pts]); ps = np.array([p for _, _, p in pts])
    from scipy.special import ndtr
    def r(th): return ndtr((sgn * th[0] - xs) / th[1]) - ps
    best = None
    for s0 in (-30, -15, 0, 15, 30):
        try: o = least_squares(r, [s0, 11.0], bounds=([-80, 3], [80, 40]))
        except Exception: continue
        if o.success and (best is None or o.cost < best.cost): best = o
    if best is None: return None
    S, sd = best.x; fav = A if S > 0 else (teams[1] if len(teams) > 1 else None)
    return dict(S=float(abs(S)), sd=float(sd), fav=fav, rmse=float(np.sqrt(np.mean(best.fun ** 2))), n_points=len(pts))
def cross(points):
    tm = collections.defaultdict(list)
    for t, x, p in points: tm[t].append((x, p))
    best = None
    for t, pp in tm.items():
        m = S7.median_cross(pp)
        if m is not None and m > 0 and (best is None or m > best[1]): best = (t, m)
    return best
def closing():
    import pandas as pd
    c = pd.read_parquet(S7.CLOSE, columns=['game_id', 'home_spread', 'fetched_at']); c = c.dropna(subset=['home_spread']); return c
def tracker_events(asof=None, dmin='2026-12-03', dmax='2026-12-09', need_future=False):
    last = {}; asofe = None if asof is None else X.ep(asof)
    for l in open(S7.LOG):
        if '"ncaab"' not in l or '"spread"' not in l: continue
        try: r = json.loads(l)
        except Exception: continue
        if r.get('sport') != 'ncaab' or r.get('market') != 'spread' or r.get('player') or r.get('side') not in ('yes', 'no') or not r.get('tip') or not r.get('logged_at'): continue
        tip = X.ep(r['tip']); lg = X.ep(r['logged_at']); d = datetime.datetime.fromtimestamp(tip, PT).strftime('%Y-%m-%d')
        if not (dmin <= d <= dmax): continue
        if asofe is not None and (lg > asofe or tip <= asofe): continue
        lead = (tip - lg) / 3600.0
        if lead <= 0 or lead > 6: continue
        k = (r['ticker'], r['side'])
        if k not in last or lead < last[k][0]: last[k] = (lead, r)
    ev = collections.defaultdict(list); meta = {}
    for (tk, sd), (lead, r) in last.items():
        a, b, x = r.get('ask'), r.get('bid'), r.get('threshold')
        if a is None or b is None or x is None or not (0 < b < a < 1): continue
        mid = (a + b) / 2; ev[r['event']].append((S7.team(tk), float(x), mid if sd == 'yes' else 1 - mid)); meta[r['event']] = dict(game_id=r.get('game_id'), date=datetime.datetime.fromtimestamp(X.ep(r['tip']), PT).strftime('%Y-%m-%d'))
    return ev, meta, last
def recorder_events():
    egm = json.load(open(EGM)); last = {}
    for l in open(REC):
        if 'KXNCAAMBSPREAD' not in l: continue
        try: r = json.loads(l)
        except Exception: continue
        if r.get('series') != 'KXNCAAMBSPREAD': continue
        code = r['event_ticker'].split('-')[1]; g = egm.get(code)
        if not g or not g.get('start_utc'): continue
        tip = datetime.datetime.fromisoformat(str(g['start_utc']).replace(' ', 'T')).timestamp(); lead = (tip - X.ep(r['observed_at'])) / 3600.0
        if lead <= 0 or lead > 6: continue
        if r['ticker'] not in last or lead < last[r['ticker']][0]: last[r['ticker']] = (lead, r, g)
    ev = collections.defaultdict(list); meta = {}
    for tk, (lead, r, g) in last.items():
        yb, ya, x = r.get('yb'), r.get('ya'), r.get('floor_strike')
        if yb is None or ya is None or x is None or not (0 < yb < ya < 1): continue
        ev[r['event_ticker']].append((S7.team(tk), float(x), (yb + ya) / 2)); meta[r['event_ticker']] = dict(game_id=g.get('game_id'), date=g.get('game_day'))
    return ev, meta
def compare(ev, meta, cl, label):
    rows = []
    for e, pts in ev.items():
        f = fit(pts); c = cross(pts); gid = meta[e].get('game_id'); bk = cl[cl.game_id.astype(str) == str(gid)].home_spread
        rows.append(dict(event=e, date=meta[e].get('date'), S_fit=None if f is None else round(f['S'], 2), sd_fit=None if f is None else round(f['sd'], 2), rmse=None if f is None else round(f['rmse'], 4), S_cross=None if c is None else round(c[1], 2), S_close=None if bk.empty else abs(float(bk.median())), n_points=len(pts)))
    n = len(rows); ds = sorted({r['date'] for r in rows if r['date']})
    def mad(a, b):
        z = [abs(r[a] - r[b]) for r in rows if r[a] is not None and r[b] is not None]; return dict(n=len(z), mad=round(float(np.mean(z)), 2) if z else None, median_abs=round(float(np.median(z)), 2) if z else None)
    sdb = {}
    for nm, lo, hi in (('<8', 0, 8), ('8-15', 8, 15), ('15+', 15, 999)):
        v = [r['sd_fit'] for r in rows if r['S_fit'] is not None and lo <= r['S_fit'] < hi]; sdb[nm] = dict(n=len(v), median=round(float(np.median(v)), 2) if v else None, iqr=[round(float(np.percentile(v, 25)), 2), round(float(np.percentile(v, 75)), 2)] if v else None)
    return dict(label=label, n_events=n, date_min=ds[0] if ds else None, date_max=ds[-1] if ds else None, n_days=len(ds), coverage_cross=sum(1 for r in rows if r['S_cross'] is not None), coverage_fit=sum(1 for r in rows if r['S_fit'] is not None), with_close=sum(1 for r in rows if r['S_close'] is not None),
                fit_vs_cross=mad('S_fit', 'S_cross'), fit_vs_close=mad('S_fit', 'S_close'), cross_vs_close=mad('S_cross', 'S_close'), sd_fit_by_S=sdb, events=rows)
def run_fit():
    cl = closing(); out = dict(spec='exp251_SPEC_cbb_normal_fit.md', run_at=F.now_pt())
    ev, meta = recorder_events(); out['recorder_dec1_9'] = compare(ev, meta, cl, 'recorder last quote <=6h, Dec 1-9')
    ev, meta, _ = tracker_events(); out['tracker_dec3_9'] = compare(ev, meta, cl, 'tracker last row <=6h, Dec 3-9')
    ev, meta, _ = tracker_events(asof='2026-12-09T11:08:14-08:00', dmin='2026-12-09', dmax='2026-12-09'); out['dec9_exp247_dryrun_set'] = compare(ev, meta, cl, 'Exp 247 Dec 9 dry-run set as of 11:08:14 AM PT')
    out['m'] = dict(cells=5); json.dump(out, open(os.path.join(H, 'exp251_cbb_normal_fit_results.json'), 'w'), indent=1, default=float)
    t = [f"# Exp 251 ({out['run_at']}) CBB spread ladder normal fit"]
    for k in ('recorder_dec1_9', 'tracker_dec3_9', 'dec9_exp247_dryrun_set'):
        o = out[k]; t.append(f"- {o['label']}: events {o['n_events']} {o['date_min']}..{o['date_max']} days {o['n_days']} | S coverage crossing {o['coverage_cross']} fit {o['coverage_fit']} close {o['with_close']} | fit-vs-cross {o['fit_vs_cross']} fit-vs-close {o['fit_vs_close']} cross-vs-close {o['cross_vs_close']} | sd by |S| {o['sd_fit_by_S']}")
    open(os.path.join(H, 'exp251_cbb_normal_fit_results.md'), 'w').write('\n'.join(t) + '\n'); print('\n'.join(t))
def canon(o): return json.dumps(o, sort_keys=True, separators=(',', ':'), default=float)
def latest():
    d = {}
    if os.path.exists(FROZEN):
        for l in open(FROZEN):
            if l.strip(): j = json.loads(l); d[j['key']] = j
    return d
def freeze(date):
    if date < FWD0: print(f'refused: ledger starts {FWD0}'); return
    os.makedirs(FWD, exist_ok=True); now = datetime.datetime.now(PT); ev, meta, last = tracker_events(dmin=date, dmax=date); nowe = now.timestamp(); cl = closing(); done = latest(); new = []
    fits = {}
    for e, pts in ev.items():
        f = fit(pts); c = cross(pts); gid = meta[e]['game_id']; bk = cl[(cl.game_id.astype(str) == str(gid)) & (cl.fetched_at.astype(str) < now.astimezone(datetime.timezone.utc).isoformat())].home_spread
        fits[e] = f; ent = dict(key=f'event|{e}', kind='event', event=e, game_id=gid, legdate=date, S_fit=None if f is None else round(f['S'], 3), sd_fit=None if f is None else round(f['sd'], 3), fav_fit=None if f is None else f['fav'], rmse=None if f is None else round(f['rmse'], 5), n_points=len(pts), S_cross=None if c is None else round(c[1], 3), S_close_pre_freeze=None if bk.empty else abs(float(bk.median())))
        prev = done.get(ent['key']); sig = canon({k: ent[k] for k in ('S_fit', 'sd_fit', 'n_points', 'S_cross')})
        if prev is None or prev.get('sig') != sig: ent.update(sig=sig, frozen_at=now.isoformat(timespec='seconds'), revision=0 if prev is None else prev['revision'] + 1); ent['entry_sha256'] = hashlib.sha256(canon(ent).encode()).hexdigest(); new.append(ent)
    for (tk, sd), (lead, r) in sorted(last.items()):
        if sd != 'no' or X.ep(r['tip']) <= nowe: continue
        f = fits.get(r['event'])
        if not f or f['fav'] is None or S7.team(tk) != f['fav'] or f['S'] < 15: continue
        a, b, x = r.get('ask'), r.get('bid'), r.get('threshold')
        if a is None or b is None or x is None or not (0 < b < a < 1): continue
        c = float(x) - f['S']
        if not (14 - 1e-9 <= c <= 22 + 1e-9): continue
        key = f'leg|{tk}|no'; prev = done.get(key)
        if prev is not None and prev['late_logged'] == r['logged_at']: continue
        ent = dict(key=key, kind='leg', ticker=tk, side='no', event=r['event'], game=M.gk(tk), legdate=date, tip=r['tip'], late_logged=r['logged_at'], lead_h=round(lead, 3), ask=float(a), bid=float(b), mid=round((a + b) / 2, 4), S_fit=round(f['S'], 3), sd_fit=round(f['sd'], 3), c=round(c, 3), p_shadow_fit=round(Phi(c / 11.2) - 0.015, 5), p_fit=round(Phi(c / f['sd']), 5), frozen_at=now.isoformat(timespec='seconds'), revision=0 if prev is None else prev['revision'] + 1)
        ent['entry_sha256'] = hashlib.sha256(canon(ent).encode()).hexdigest(); new.append(ent)
    with open(FROZEN, 'a') as fh:
        for e in new: fh.write(json.dumps(e, default=float) + '\n')
    Lt = latest(); row = dict(ts=F.now_pt(), cmd='freeze', date=date, n_events=len(ev), events_with_fit=sum(1 for f in fits.values() if f), n_new=len(new), n_ledger_events=sum(1 for v in Lt.values() if v['kind'] == 'event'), n_ledger_legs=sum(1 for v in Lt.values() if v['kind'] == 'leg'), ledger_sha256=hashlib.sha256(open(FROZEN, 'rb').read()).hexdigest() if os.path.exists(FROZEN) else None)
    open(os.path.join(FWD, 'freeze_log.jsonl'), 'a').write(json.dumps(row) + '\n'); print(json.dumps(row, indent=1))
def score():
    os.makedirs(FWD, exist_ok=True); now = datetime.datetime.now(PT).timestamp(); A = [r for r in latest().values() if r['kind'] == 'leg' and r['legdate'] >= FWD0 and X.ep(r['tip']) < now]
    res, cp = F.results(); n = F.settle_public(sorted({r['ticker'] for r in A}), res, cp, max_get=50000); Sx = [dict(r, y=1.0 if res[r['ticker']] == 'no' else 0.0) for r in A if res.get(r['ticker']) in ('yes', 'no')]
    ds = sorted({x['legdate'] for x in Sx}); g = len({x['game'] for x in Sx}); row = dict(ts=F.now_pt(), cmd='score', n_legs_past_tip=len(A), n_settled=len(Sx), n_games=g, date_min=ds[0] if ds else None, date_max=ds[-1] if ds else None, n_days=len(ds), public_GET=n)
    trig = len(Sx) >= 150 and g >= 60 and len(ds) >= 10; lf = os.path.join(FWD, 'LOOK.json')
    if os.path.exists(lf): row['look'] = 'REFUSED: one-shot look already taken'; row['LOOK_on_file'] = json.load(open(lf))
    elif not trig: row['look'] = f'REFUSED: look needs >= 150 legs, >= 60 games, >= 10 dates; have {len(Sx)}, {g}, {len(ds)}. Counts only.'
    else:
        gg = [x['game'] for x in Sx]; look = {}
        for nm, k in (('shadow_fit', 'p_shadow_fit'), ('normal_fit', 'p_fit')):
            d = [S7.ll(x['mid'], x['y']) - S7.ll(x[k], x['y']) for x in Sx]; m, cg = X.boot_mean(d, gg); look[nm] = dict(mean_LL_mid_minus_p=round(m, 5), CI95_game=[round(cg[0], 5), round(cg[1], 5)])
        look['counted_cells'] = 2; json.dump(look, open(lf, 'w'), indent=1); row['look'] = look
    open(os.path.join(FWD, 'score_log.jsonl'), 'a').write(json.dumps(row, default=float) + '\n'); print(json.dumps(row, indent=1, default=float))
if __name__ == '__main__':
    c = sys.argv[1] if len(sys.argv) > 1 else ''
    if c == 'freeze': freeze(sys.argv[sys.argv.index('--date') + 1])
    else: {'fit': run_fit, 'score': score}.get(c, lambda: print(__doc__))()
