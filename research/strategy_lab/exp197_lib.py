"""Exp 197 shared library (spec exp197_SPEC_exploratory.md). READ-ONLY: data/real_kalshi_combos.jsonl, data/real_bets/*.json, research/bankroll_scaling/ticket_meta.jsonl. No network, no DB."""
import os, json, glob, ast, collections
from datetime import datetime
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, '..', '..'))
SEED = 20261204; B = 2000

def fnum(*vals):
    for v in vals:
        if v is None or v == '': continue
        try:
            x = float(v)
            if x == x: return x
        except Exception: pass
    return None
def ask_of(leg):   # identical to exp157_floor_tier_score_v2.ask_of
    sa = fnum(leg.get('side_ask'))
    if sa is not None: return sa
    side = str(leg.get('side') or 'yes').lower()
    if side == 'no':
        bp = fnum(leg.get('bid_at_place'))
        if bp is not None: return 1.0 - bp
        return fnum(leg.get('ask'), leg.get('live_ask'), leg.get('no_ask'))
    return fnum(leg.get('ask_at_place'), leg.get('live_ask'), leg.get('ask'), leg.get('yes_ask'))
def cal_of(leg): return fnum(leg.get('cal_use'), leg.get('cal_p'))
def game_of(leg):
    g = leg.get('game') or leg.get('ev') or ''
    if g: return str(g)
    tk = str(leg.get('ticker') or ''); parts = tk.split('-')
    if len(parts) >= 2 and len(parts[1]) > 7: return parts[1][7:]
    return tk or 'unknown'
def legdate(tk):
    try: return datetime.strptime(tk.split('-')[1][:7], '%y%b%d').strftime('%Y-%m-%d')
    except Exception: return None
def _lst(x):
    if isinstance(x, list): return x
    try: return ast.literal_eval(x) if isinstance(x, str) else []
    except Exception: return []

def load(root=ROOT):
    rows = [json.loads(l) for l in open(os.path.join(root, 'data', 'real_kalshi_combos.jsonl')) if l.strip()]
    rg = [r for r in rows if r.get('event') == 'missed_legs_final_regrade' and str(r.get('graded_complete')) == 'True' and str(r.get('n_unfinalized')) in ('0', '0.0')]
    R = {}
    for f in sorted(glob.glob(os.path.join(root, 'data', 'real_bets', '*.json'))):
        try: d = json.load(open(f))
        except Exception: continue
        if isinstance(d, dict) and isinstance(d.get('legs'), list) and d['legs']: R[os.path.basename(f)] = d
    meta = {}
    p = os.path.join(root, 'research', 'bankroll_scaling', 'ticket_meta.jsonl')
    if os.path.exists(p):
        for l in open(p):
            if l.strip():
                m = json.loads(l); meta[m.get('order_id') or m.get('ticker')] = m; meta[m.get('ticker')] = m
    out = []; audit = collections.Counter(); unmatched = []
    for r in rg:
        n = int(float(r['n_legs'])); cands = []
        for fn, d in R.items():
            if r.get('order_id') not in (None, 'None', '') and d.get('order_id') == r['order_id']: cands.append((0, fn))
            elif d.get('ticker') == r['ticker'] or d.get('mve') == r['ticker']: cands.append((1, fn))
        if not cands:
            tg = r.get('tag')
            for fn, d in R.items():
                if tg and (d.get('tag') == tg or (isinstance(d.get('placed'), dict) and d['placed'].get('tag') == tg)) and len(d['legs']) == n: cands.append((2, fn))
        cands = [c for c in cands if len(R[c[1]]['legs']) == n]
        if len({c[1] for c in cands}) > 1:
            wf = [c for c in cands if R[c[1]].get('model_floor') is not None]
            if len({c[1] for c in wf}) == 1: cands = wf
        fns = sorted({c[1] for c in cands})
        if len(fns) > 1 and len({tuple(sorted((l.get('ticker'), str(l.get('side')).lower()) for l in R[f]['legs'])) for f in fns}) == 1:
            wf = [f for f in fns if R[f].get('model_floor') is not None]; fns = [(wf or fns)[0]]; audit['duplicate_receipts_identical_legs_collapsed'] += 1
        if len(fns) != 1: audit['unmatched_or_ambiguous'] += 1; unmatched.append((r.get('tag'), n, fns)); continue
        d = R[fns[0]]; mf = fnum(d.get('model_floor'))
        mm = meta.get(r.get('order_id')) or meta.get(r['ticker'])
        if mf is None and mm and mm.get('model_floor') is not None: mf = fnum(mm['model_floor'])
        sd = d.get('slate_date') or (mm or {}).get('slate_date')
        miss = {(m['ticker'], str(m['side']).lower()) for m in _lst(r.get('missed_legs_final'))}; void = {(m['ticker'], str(m['side']).lower()) for m in _lst(r.get('voided_legs'))}
        legs = d['legs']; cal_list = [cal_of(l) for l in legs]
        for i, l in enumerate(legs):
            k = (l.get('ticker'), str(l.get('side')).lower())
            if k in void: audit['voided_leg_excluded'] += 1; continue
            out.append(dict(tag=r.get('tag'), ref=r['corrects_ref_id'], receipt=fns[0], n_legs=n, model_floor=mf, slate_date=sd, ticker=k[0], side=k[1], game=(legdate(k[0]) or '') + ':' + game_of(l), legdate=legdate(k[0]), y=0.0 if k in miss else 1.0, ask=ask_of(l), cal=cal_of(l), leg_pos=i,
                            has_rank_field=any('rank' in kk for kk in l.keys())))
        audit['tickets_matched'] += 1
    df = pd.DataFrame(out)
    if len(df):
        df['group'] = np.where(df.n_legs < 30, 'SHORT', np.where(df.n_legs < 60, 'MID', 'LONG60')); df['longer'] = df.group != 'SHORT'
        df['tier'] = df.model_floor.map(lambda x: 'none' if x is None or x != x else f'{x:.2f}')
        df['crank'] = df.groupby('ref').cal.rank(method='first', ascending=True); df['cn'] = df.groupby('ref').cal.transform('count'); df['cter'] = np.where(df.cal.isna(), None, np.minimum(3, np.ceil(3 * df.crank / df.cn)).astype('float'))
    return df, dict(audit), unmatched, len(rg)

# ---------- stats
def _g(df, num):
    t = pd.DataFrame(dict(game=df.game.values, num=np.asarray(num, float), one=1.0)); return t.groupby('game')[['num', 'one']].sum()
def idea56(df):
    if len(df) == 0: return dict(n_ticket_legs=0)
    ds = sorted(df.legdate.dropna().unique()); return dict(n_tickets=int(df.ref.nunique()), n_ticket_legs=int(len(df)), n_unique_legs=int(df[['ticker', 'side']].drop_duplicates().shape[0]), n_games=int(df.game.nunique()), n_days=len(ds), date_min=ds[0], date_max=ds[-1], flag='TOO SHORT (n_days<14)' if len(ds) < 14 else 'ok')
def gap(df, col):
    s = df[df[col].notna()]
    if len(s) < 30: return dict(**idea56(s), note='pending (<30 legs)')
    g = _g(s, s.y.values - s[col].values).values; pt = g[:, 0].sum() / g[:, 1].sum(); rng = np.random.default_rng(SEED); ix = rng.integers(0, len(g), size=(B, len(g))); r = g[ix, 0].sum(1) / g[ix, 1].sum(1)
    o = idea56(s); lo, hi = float(np.percentile(r, 2.5)) * 100, float(np.percentile(r, 97.5)) * 100
    o.update(hit=round(float(s.y.mean()), 4), mean_ref=round(float(s[col].mean()), 4), gap_pp=round(pt * 100, 2), CI95=[round(lo, 2), round(hi, 2)])
    if hi - lo > 12: o['flag'] += '; TOO THIN (CI>12pp)'
    return o

def _tier_parts(df, col, tiers):
    """per tier: per-game sums for longer and short."""
    d = df[df[col].notna()]; parts = {}
    for t in tiers:
        a = d[(d.tier == t) & d.longer]; b = d[(d.tier == t) & ~d.longer]; parts[t] = (_g(a, a.y.values - a[col].values), _g(b, b.y.values - b[col].values))
    return parts
def dadj(df, col, longer_mask=None, minleg=30, B_=B, seed=SEED, return_boot=True):
    """tier-adjusted contrast D_adj = sum_t w_t (gap_longer,t - gap_short,t), w_t = n_longer,t; bootstrap by game."""
    d = df[df[col].notna()].copy()
    if longer_mask is not None: d = d[longer_mask.reindex(d.index).fillna(False) | ~d.longer]; d['longer'] = d.longer & longer_mask.reindex(d.index).fillna(False)
    tiers = [t for t in sorted(d.tier.unique()) if ((d.tier == t) & d.longer).sum() >= minleg and ((d.tier == t) & ~d.longer).sum() >= minleg]
    if not tiers: return dict(note='no tier has >= %d legs in both groups' % minleg, tiers=[])
    games = sorted(d.game.unique()); gi = {g: i for i, g in enumerate(games)}
    def arr(sub):
        a = np.zeros((len(games), 2))
        for g, row in _g(sub, sub.y.values - sub[col].values).iterrows(): a[gi[g]] = row.values
        return a
    A = {t: (arr(d[(d.tier == t) & d.longer]), arr(d[(d.tier == t) & ~d.longer])) for t in tiers}
    def calc(idx):
        num = 0.0; wsum = 0.0
        for t in tiers:
            la = A[t][0][idx].sum(0); sa = A[t][1][idx].sum(0)
            if la[1] == 0 or sa[1] == 0: continue
            num += la[1] * (la[0] / la[1] - sa[0] / sa[1]); wsum += la[1]
        return num / wsum if wsum else np.nan
    full = np.arange(len(games)); pt = calc(full); rng = np.random.default_rng(seed); bs = np.array([calc(rng.integers(0, len(games), len(games))) for _ in range(B_)]); bs = bs[~np.isnan(bs)]
    o = dict(D_adj_pp=round(pt * 100, 2), CI95=[round(float(np.percentile(bs, 2.5)) * 100, 2), round(float(np.percentile(bs, 97.5)) * 100, 2)], tiers=tiers, n_longer=int(sum(((d.tier == t) & d.longer).sum() for t in tiers)), n_short=int(sum(((d.tier == t) & ~d.longer).sum() for t in tiers)), n_games=len(games),
             per_tier={t: dict(n_longer=int(((d.tier == t) & d.longer).sum()), n_short=int(((d.tier == t) & ~d.longer).sum()), gap_longer_pp=round(float(A[t][0].sum(0)[0] / A[t][0].sum(0)[1]) * 100, 2), gap_short_pp=round(float(A[t][1].sum(0)[0] / A[t][1].sum(0)[1]) * 100, 2)) for t in tiers})
    dd = sorted(d.legdate.dropna().unique()); o.update(date_min=dd[0], date_max=dd[-1], n_days=len(dd))
    if return_boot: o['_pt'] = pt; o['_calc'] = (calc, games)
    return o
def contrast_plain(df, col, longer_mask=None):
    d = df[df[col].notna()].copy(); lm = d.longer if longer_mask is None else (d.longer & longer_mask.reindex(d.index).fillna(False)); sm = ~d.longer
    d = d[lm | sm]; lm = lm.reindex(d.index); games = sorted(d.game.unique()); gi = {g: i for i, g in enumerate(games)}
    def arr(sub):
        a = np.zeros((len(games), 2))
        for g, row in _g(sub, sub.y.values - sub[col].values).iterrows(): a[gi[g]] = row.values
        return a
    la, sa = arr(d[lm]), arr(d[~lm])
    if la[:, 1].sum() < 30 or sa[:, 1].sum() < 30: return dict(note='pending (<30 legs in a group)', n_longer=int(la[:, 1].sum()), n_short=int(sa[:, 1].sum()))
    def calc(ix): l = la[ix].sum(0); s = sa[ix].sum(0); return np.nan if l[1] == 0 or s[1] == 0 else l[0] / l[1] - s[0] / s[1]
    pt = calc(np.arange(len(games))); rng = np.random.default_rng(SEED); bs = np.array([calc(rng.integers(0, len(games), len(games))) for _ in range(B)]); bs = bs[~np.isnan(bs)]
    return dict(D_pp=round(pt * 100, 2), CI95=[round(float(np.percentile(bs, 2.5)) * 100, 2), round(float(np.percentile(bs, 97.5)) * 100, 2)], n_longer=int(la[:, 1].sum()), n_short=int(sa[:, 1].sum()), n_games=len(games))
