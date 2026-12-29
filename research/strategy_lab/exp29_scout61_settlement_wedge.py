"""Exp 29 = scout #61 KALSHI-NEAR-CERTAIN-LEG-SETTLEMENT-WEDGE (Gebele & Matthes arXiv 2605.31431). Cycle 20, Nov 30 2026. PAPER ONLY, no network.
PREREG (written before any outcome below was computed):
 Claim tested: for Kalshi legs priced >= 0.90, (hit - ask) grows with time to settlement (a lock-up discount).
 Data A: research/mass_search/data/k_legs.parquet (paper-trial captures, Nov 6-28 2026; ask, tts_h = hours to start, y = settled outcome).
   Keep 0.90 <= ask < 1.00, y in {0,1}. One row per (day,ticker,side) (checked: no dups).
   Primary stat: OLS slope of (y - ask) on ln(tts_h). Buckets (0,4], (4,6], (6,12] h for display.
   Split: TRAIN day <= 2026-11-17, TEST day >= 2026-11-18 (all data is the 2026-27 season; the time split is the only holdout).
   CI: game-date cluster bootstrap, 2000 draws, seed 61, numpy percentiles.
 Data B: research/strategy_lab/exp25_cache candlesticks (Kalshi KXNBAGAME/KXNHLGAME/KXNFLGAME, hourly, tip-26h..tip; one market per
   event, settled result from mk_*.json). Near-certain side = YES if yes_ask >= 0.90, NO if (1 - yes_bid) >= 0.90 at tip-24h.
   Paired stat on those legs: (y - ask@tip-24h) - (y - ask@tip-1h) = ask@tip-1h - ask@tip-24h. Same split and bootstrap.
 Verdict: CONFIRMED OOS only if TRAIN slope > 0 AND TEST slope > 0 with TEST CI > 0 (Data A). Otherwise NOT CONFIRMED.
 The paper's horizon is weeks; neither dataset reaches 24h+ for 90%+ legs, so a null here does NOT test days-ahead listing.
"""
import os, json, glob, hashlib, random, collections, datetime as dt
import numpy as np, pandas as pd
H = os.path.dirname(os.path.abspath(__file__)); R = os.path.join(H, '..', '..')
KF = os.path.join(R, 'research/mass_search/data/k_legs.parquet')
OUT = dict(k_legs_sha1=hashlib.sha1(open(KF, 'rb').read()).hexdigest(), k_legs_mtime=dt.datetime.fromtimestamp(os.path.getmtime(KF)).isoformat())
d = pd.read_parquet(KF)
d = d[(d.ask >= 0.90) & (d.ask < 1.0) & d.y.isin([0, 1]) & d.tts_h.notna() & (d.tts_h > 0)].copy()
OUT['dups'] = int(d.duplicated(['day', 'ticker', 'side']).sum())
d['r'] = d.y - d.ask; d['lnt'] = np.log(d.tts_h)
def slope(x, y):
    x = np.asarray(x); y = np.asarray(y)
    return float(np.polyfit(x, y, 1)[0]) if len(x) > 2 and np.var(x) > 0 else float('nan')
def boot(df, f, seed=61, n=2000):
    rng = random.Random(seed); ds = sorted(df.day.unique()); g = {k: v for k, v in df.groupby('day')}; v = []
    for _ in range(n):
        s = pd.concat([g[k] for k in rng.choices(ds, k=len(ds))]); q = f(s)
        if q == q: v.append(q)
    return [round(float(np.percentile(v, 2.5)), 4), round(float(np.percentile(v, 97.5)), 4)]
def summ(df):
    o = dict(n=len(df), days=int(df.day.nunique()), hits=int(df.y.sum()), mean_ask=round(df.ask.mean(), 4), hit_minus_ask_pts=round(100 * df.r.mean(), 2),
             hit_minus_ask_ci_pts=[round(100 * x, 2) for x in boot(df, lambda s: s.r.mean())],
             slope_r_on_lntts=round(slope(df.lnt, df.r), 4), slope_ci=boot(df, lambda s: slope(s.lnt, s.r)))
    o['buckets'] = {}
    for lo, hi in ((0, 4), (4, 6), (6, 12)):
        b = df[(df.tts_h > lo) & (df.tts_h <= hi)]
        if len(b): o['buckets'][f'({lo},{hi}]h'] = dict(n=len(b), hits=int(b.y.sum()), mean_ask=round(b.ask.mean(), 4), pts=round(100 * b.r.mean(), 2))
    return o
tr = d[d.day <= '2026-11-17']; te = d[d.day >= '2026-11-18']
OUT['A'] = dict(ALL=summ(d), TRAIN=summ(tr), TEST=summ(te), tts_range=[round(d.tts_h.min(), 2), round(d.tts_h.max(), 2)],
                by_league={k: dict(n=len(v), pts=round(100 * v.r.mean(), 2)) for k, v in d.groupby('league')})
a = OUT['A']
OUT['A_verdict'] = 'CONFIRMED OOS' if (a['TRAIN']['slope_r_on_lntts'] > 0 and a['TEST']['slope_r_on_lntts'] > 0 and a['TEST']['slope_ci'][0] > 0) else 'NOT CONFIRMED'
# ---- POST-HOC sensitivity (added after the first run showed k_legs caps ask at 0.90, so Data A is the 0.90 rung only):
d0 = pd.read_parquet(KF); OUT['k_legs_ask_max'] = float(d0.ask.max())
s2 = d0[(d0.ask >= 0.85) & (d0.ask <= 0.90) & d0.y.isin([0, 1]) & d0.tts_h.notna() & (d0.tts_h > 0)].copy()
s2['r'] = s2.y - s2.ask; s2['lnt'] = np.log(s2.tts_h)
OUT['A_posthoc_085_090'] = dict(TRAIN=summ(s2[s2.day <= '2026-11-17']), TEST=summ(s2[s2.day >= '2026-11-18']), label='POST-HOC sensitivity, not the prereg')
# ---- Data B: game-winner candles
C = os.path.join(H, 'exp25_cache'); rows = []
PT = dt.timezone(dt.timedelta(hours=-8))
def at(cs, T):
    best = None
    for c in cs:
        if c['ts'] <= T and c['bid'] is not None and c['ask'] is not None and c['ask'] > 0: best = c
    if not best or T - best['ts'] > 3 * 3600: return None
    return best
for S in ('KXNBAGAME', 'KXNHLGAME', 'KXNFLGAME'):
    ms = json.load(open(os.path.join(C, f'mk_{S}.json'))); ev = {}
    for m in sorted(ms, key=lambda m: m['ticker']):
        if m.get('result') in ('yes', 'no'): ev.setdefault(m['event_ticker'], m)
    for e, m in ev.items():
        f = os.path.join(C, f"cd_{m['ticker']}.json")
        if not os.path.exists(f): continue
        cs = json.load(open(f)); tip = dt.datetime.fromisoformat(m['occurrence_datetime'].replace('Z', '+00:00')) - dt.timedelta(hours=3)
        T = int(tip.timestamp()); c24 = at(cs, T - 24 * 3600); c1 = at(cs, T - 3600)
        if not c24 or not c1: continue
        y = 1 if m['result'] == 'yes' else 0
        for side, a24, a1, ys in (('yes', c24['ask'], c1['ask'], y), ('no', 1 - c24['bid'], 1 - c1['bid'], 1 - y)):
            if 0.90 <= a24 < 1.0: rows.append(dict(t=m['ticker'], day=str(tip.astimezone(PT).date()), side=side, a24=a24, a1=a1, y=ys))
b = pd.DataFrame(rows)
def bsum(df):
    if not len(df): return dict(n=0)
    df = df.assign(dd=df.a1 - df.a24, r=df.y - df.a24)
    return dict(n=len(df), days=int(df.day.nunique()), hits=int(df.y.sum()), mean_ask24=round(df.a24.mean(), 4), mean_ask1=round(df.a1.mean(), 4),
                hit_minus_ask24_pts=round(100 * df.r.mean(), 2), paired_ask1_minus_ask24_pts=round(100 * df.dd.mean(), 2),
                paired_ci_pts=[round(100 * x, 2) for x in boot(df, lambda s: (s.a1 - s.a24).mean())] if df.day.nunique() > 1 else None)
OUT['B'] = dict(ALL=bsum(b), TRAIN=bsum(b[b.day <= '2026-11-17']) if len(b) else None, TEST=bsum(b[b.day >= '2026-11-18']) if len(b) else None)
json.dump(OUT, open(os.path.join(H, 'exp29_scout61_results.json'), 'w'), indent=1, default=str)
print(json.dumps({k: v for k, v in OUT.items()}, indent=1, default=str)[:4000])
