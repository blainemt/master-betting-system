"""Exp 212 forward ledger for IDEA-282 (spec exp212_IDEA282_SPEC.md). PAPER, read-only inputs.
Primary: tracker NBA legs, last pre-tip snapshot, tracker floor == '80' (cal_p >= .80), leg date >= 2026-12-05, graded.
Secondary: real-ticket NBA floor-tier legs (exp197_lib), legdate >= 2026-12-05. e = y - ask - fee; game-clustered B=2000 seed 20261208, 90% CI.
Gate: mean e <= -3pp, CI upper < 0, n >= 200, dates >= 7, games >= 40. V-282a: YES / NO split. Appends a state row per run; one LOOK."""
import sys, os, json, re, datetime
H = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(H, '..', '..')); sys.path.insert(0, H)
import numpy as np, pandas as pd
FT = os.path.join(ROOT, 'research', 'forward_tracker')
LOG = os.path.join(H, 'exp212_ledger_282_log.jsonl'); LOOK = os.path.join(H, 'exp212_LOOK_282.json'); START = '2026-12-05'
MON = {m: i for i, m in enumerate(['JAN','FEB','MAR','APR','MAY','JUN','JUL','AUG','SEP','OCT','NOV','DEC'], 1)}
def tkdate(tk):
    m = re.search(r'-(\d\d)([A-Z]{3})(\d\d)', str(tk))
    return f'20{m.group(1)}-{MON[m.group(2)]:02d}-{int(m.group(3)):02d}' if m else None
def boot(d, B=2000, seed=20261208):
    if len(d) == 0: return dict(n=0)
    g = d.groupby('game').e.agg(['sum', 'count']); S, C = g['sum'].values, g['count'].values; rng = np.random.default_rng(seed)
    ix = rng.integers(0, len(g), size=(B, len(g))); bs = S[ix].sum(1) / C[ix].sum(1); lo, hi = np.percentile(bs, [5, 95])
    ds = sorted(d.legdate.dropna().unique())
    return dict(n=int(len(d)), games=int(len(g)), dates=len(ds), date_min=ds[0] if ds else None, date_max=ds[-1] if ds else None,
                hit=round(float(d.y.mean()), 4), mean_ask_fee=round(float((d.ask + d.fee).mean()), 4), diff_pp=round(100 * float(d.e.mean()), 2),
                ci90=[round(100 * float(lo), 2), round(100 * float(hi), 2)], flag='TOO SHORT (n_days<14)' if len(ds) < 14 else 'ok')
def tracker():
    res = {}
    for l in open(os.path.join(FT, 'results.jsonl')):
        try:
            t = json.loads(l)
            if t.get('status') == 'finalized' and t.get('result') in ('yes', 'no'): res[t['ticker']] = t['result']
        except Exception: pass
    last = {}; n_logged = 0
    for l in open(os.path.join(FT, 'log.jsonl')):
        if '"nba"' not in l: continue
        r = json.loads(l)
        if r.get('sport') != 'nba' or str(r.get('src', '')).startswith('import'): continue
        d = tkdate(r['ticker'])
        if not d or d < START: continue
        if r.get('floor') != '80': continue
        if r.get('tip') and r.get('logged_at') and r['logged_at'] > r['tip']: continue
        n_logged += 1; k = (r['ticker'], r['side'])
        if k not in last or r['logged_at'] >= last[k]['logged_at']: last[k] = r
    out = []
    for (tk, side), r in last.items():
        if tk not in res or r.get('ask') is None: continue
        y = 1.0 if res[tk] == side else 0.0
        out.append(dict(ticker=tk, side=side, legdate=tkdate(tk), game=tkdate(tk) + ':' + str(r.get('game_id')), y=y, ask=float(r['ask']), fee=float(r.get('fee') or 0)))
    return pd.DataFrame(out, columns=['ticker', 'side', 'legdate', 'game', 'y', 'ask', 'fee']), len(last)
def real():
    import exp197_lib as L
    df = L.load()[0]; df = df[df.model_floor.notna()].copy()
    P = {}
    for fn in df.receipt.unique():
        dd = json.load(open(os.path.join(L.ROOT, 'data', 'real_bets', fn)))
        for l in dd['legs']: P[(fn, l.get('ticker'), str(l.get('side')).lower())] = (l.get('sport'), L.fnum(l.get('fee')))
    df['sport'] = [P.get((r.receipt, r.ticker, r.side), (None, None))[0] for r in df.itertuples()]
    df['fee'] = [P.get((r.receipt, r.ticker, r.side), (None, None))[1] or 0.0 for r in df.itertuples()]
    df = df[(df.sport == 'nba') & (df.legdate.fillna('') >= START)].drop_duplicates(['ticker', 'side'])
    return df[['ticker', 'side', 'legdate', 'game', 'y', 'ask', 'fee']].dropna(subset=['ask'])
def main():
    st = dict(ts=datetime.datetime.now().astimezone().isoformat(timespec='seconds'), forward_from=START)
    t, n_logged = tracker(); t['e'] = t.y - t.ask - t.fee
    r = real(); r['e'] = r.y - r.ask - r.fee
    st['tracker_primary'] = dict(boot(t), logged_floor80_legs=n_logged, pending=n_logged - len(t))
    st['tracker_V282a'] = {s: boot(t[t.side == s]) for s in ('yes', 'no')}
    st['real_secondary'] = boot(r); st['real_V282a'] = {s: boot(r[r.side == s]) for s in ('yes', 'no')}
    p = st['tracker_primary']; trig = p.get('n', 0) >= 200 and p.get('dates', 0) >= 7 and p.get('games', 0) >= 40
    st['trigger_met'] = bool(trig)
    if os.path.exists(LOOK): st['note'] = 'LOOK ALREADY TAKEN - refusing second look'
    elif trig:
        ok = p['diff_pp'] <= -3 and p['ci90'][1] < 0
        st['LOOK'] = 'ONE LOOK'; st['PASS'] = bool(ok); json.dump(st, open(LOOK, 'w'), indent=1, default=str)
    else: st['status'] = 'trigger not met: no look'
    open(LOG, 'a').write(json.dumps(st, default=str) + '\n'); print(json.dumps(st, default=str, indent=0))
if __name__ == '__main__': main()
