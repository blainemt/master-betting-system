#!/usr/bin/env python3
"""Exp 149 = Blaine 10:36 PM PT Dec 2 order: for every weak lead (18 grid LEADs + user-named + Exp 143 CI>0 cells + Ideas Bot 168/174/177), enumerate
neighbours (other quarter/half/period, other sport incl. NCAAMB 1H, other side, adjacent ask band, adjacent threshold rung, tight vs wide spread,
other family) and score each on settled history.  PAPER, offline except public settled-market GETs (exp149_fetch_dec02_periods.py).
Universes: U1 = leg_selection_grid.load_u1 (public S-2h candles, props Nov 6-30, NBA/NHL periods Nov 6-Dec 1); NC = exp54 NCAAMB 1H/1H spread/1H total/
team total, LAST pregame candle (Nov 1-28; different snapshot convention: flagged); D2 = Market Scout half_period_legs.json Dec 2 pre-tip asks (18:32 PT) +
public results (forward only, 1 day); U2 = k_legs (model-covered, saturated rows dropped) for model-p leads.
r = (y - a - 0.07a(1-a))*100.  Game-clustered bootstrap B=2000.  Windows: early Nov 6-16, late Nov 17-27 (IDEA-56 holdout), barred Nov 28-29 show only,
forward >= Nov 30.  TOO SHORT if n_days < 14.
REPLICATION RULE (declared before scoring): lead replicated iff (a) majority of its independent neighbours (n>=30 primary) have the lead's sign AND
(b) >=1 independent neighbour (primary) or the lead's/neighbour's forward slice has 95% CI lo > 0 AND (c) that supporting cell survives Holm or BH over
total m (m_prev 4,362 + every cell scored here; unknown p's padded as 1).  WINNER additionally needs later slice (late U forward, barred excluded) CI lo>0
with n_days >= 14 and correction-surviving p.
ADDED AFTER FIRST RUN (disclosed): supporting CI>0 cells need n_games >= 20 (a 3-day forward slice gave a degenerate CI [7.28, 8.09], p 1e-268);
STRICT variant also excludes the other-side mirror from the majority and only lets other period/sport/market/family/league cells support
(threshold rung +-1 / adjacent band / opposite spread share the same games and nearly the same outcome).  Splits (tight/wide split of a no-spread lead, family split of a pooled lead) are reported, not independent."""
import os, json, re, math, hashlib, numpy as np, pandas as pd
import leg_selection_grid as G
H = os.path.dirname(os.path.abspath(__file__)); M_PREV = 4362
U1, _ = G.load_u1(); U1 = U1[U1.binary].copy()
PRO = U1[U1.blk == 'props'].copy(); PRO['tb'] = [G.thr_b(f, t) for f, t in zip(PRO.fam, PRO.thr)]
PER = U1[U1.blk == 'period'].copy()
# NCAAMB (exp54 parquet)
N = pd.read_parquet(os.path.join(H, 'exp54_ncaab_1h_tt_last.parquet')); N = N[(N.yes_bid > 0) & (N.yes_bid <= N.yes_ask) & (N.yes_ask < 1) & N.result.isin(['yes', 'no'])]
fm = {'1H': '1H_WIN', '1HSPREAD': '1H_SPREAD', '1HTOTAL': '1H_TOTAL', 'TEAMTOTAL': 'TEAMTOTAL'}; rows = []
for r_ in N.itertuples():
    yv = 1.0 if r_.result == 'yes' else 0.0; d = str(r_.day)[:10]
    for side, a, y in (('yes', r_.yes_ask, yv), ('no', round(1 - r_.yes_bid, 4), 1 - yv)):
        rows.append(('ncaamb', fm[r_.fam], 'period', side, a, y, True, d, 'ncaamb:' + r_.event_ticker.split('-')[1], r_.event_ticker, r_.floor_strike, r_.yes_ask - r_.yes_bid, r_.ticker))
NC = pd.DataFrame(rows, columns=['lg', 'fam', 'blk', 'side', 'a', 'y', 'binary', 'day', 'gm', 'player', 'thr', 'spread', 'ticker'])
# D2 forward (Dec 2)
D2 = pd.DataFrame(); rf = os.path.join(H, 'exp149_data', 'dec02_period_results.json')
if os.path.exists(rf):
    R = json.load(open(rf))['markets']; L = json.load(open(os.path.join(H, '..', 'kalshi_scout', 'half_period_legs.json')))['legs']; mt = {'winner': 'WIN', 'spread': 'SPREAD', 'total': 'TOTAL', 'team_total': 'TEAMTOTAL'}; rows = []
    for l in L:
        res = (R.get(l['ticker']) or {}).get('result')
        if not l.get('tonight_dec02_pt') or res not in ('yes', 'no') or l.get('ask') is None or not (0 < l['ask'] < 1): continue
        per = l['period'].replace('P1', '1P').replace('P2', '2P').replace('P3', '3P'); sd = l['side'].lower()
        y = 1.0 if res == sd else 0.0; lg = l['sport'].lower()
        rows.append((lg, f"{per}_{mt[l['market_type']]}", 'period', sd, float(l['ask']), y, True, '2026-12-02', lg + ':' + l['event_ticker'].split('-')[1], l['event_ticker'], l.get('floor_strike'), l.get('spread') if l.get('spread') is not None else np.nan, l['ticker']))
    D2 = pd.DataFrame(rows, columns=NC.columns)
for D in (NC, D2):
    if len(D): D['r'] = (D.y - D.a - 0.07 * D.a * (1 - D.a)) * 100; D['win'] = D.day.map(G.win); D['u'] = 'NC' if D is NC else 'D2'
PERX = pd.concat([PER, NC, D2], ignore_index=True)
PERX['key'] = PERX.ticker.str.rsplit('-', n=1).str[0] + '|' + PERX.ticker.str.rsplit('-', n=1).str[1].str.replace(r'[\d.]+', '', regex=True)
PRO['key'] = PRO.ticker.str.rsplit('-', n=1).str[0]
U2 = G.load_u2(); U2 = U2[~U2.sat].copy(); U2['spread'] = np.nan
# ------------- cell selection
def sel(s):
    if s['u'] == 'per': x = PERX[(PERX.lg == s['lg']) & (PERX.fam == s['fam']) & (PERX.side == s['side'])]
    elif s['u'] == 'pro': x = PRO[(PRO.lg == s['lg']) & ((PRO.fam == s['fam']) if s['fam'] != 'ALL' else True) & (PRO.side == s['side'])]
    else: x = U2[(U2.lg == s['lg']) & ((U2.fam == s['fam']) if s['fam'] != 'ALL' else True) & (U2.side == s['side'])]
    x = x[(x.a >= s['lo']) & (x.a < s['hi'])]
    if s.get('sp') == 'tight': x = x[x.spread <= .0201]
    elif s.get('sp') == 'wide': x = x[x.spread > .0201]
    if s.get('tmin') is not None: x = x[x.thr.astype(float) >= s['tmin']]
    if s.get('tmax') is not None: x = x[x.thr.astype(float) < s['tmax']]
    if s.get('cal') is not None: x = x[(x.cal_p >= s['cal'][0]) & (x.cal_p < s['cal'][1])]
    if s.get('feat') is not None: c, lo, hi = s['feat']; x = x[(x[c] >= lo) & (x[c] < hi)] if not isinstance(lo, str) else x[x[c].isin(lo.split('/'))]
    if s.get('rung') is not None: x = rung(s['base'], s['rung'])
    return x
def rung(base, k):
    """legs one strike above (k=+1) / below (k=-1) each lead leg, same key (event[+team] or event-player) and side"""
    b = sel(base); pool = PERX if base['u'] == 'per' else PRO; P = pool[(pool.side == base['side']) & pool.key.isin(b.key.unique())].copy()
    P = P[P.thr.notna()]; P['t'] = P.thr.astype(float); P = P.sort_values(['key', 't']); P['rk'] = P.groupby('key').t.rank(method='dense')
    bk = P[P.ticker.isin(b.ticker)][['key', 'rk']].assign(rk=lambda d: d.rk + k); return P.merge(bk.drop_duplicates(), on=['key', 'rk'])
def name(s):
    p = [s['u'], s['lg'], s['fam'], s['side'], f"ask {s['lo']:.2f}-{s['hi']:.2f}"]
    for k in ('sp', 'tmin', 'tmax', 'cal', 'feat'):
        if s.get(k) is not None: p.append(f'{k}={s[k]}')
    if s.get('rung') is not None: p.append(f"rung{s['rung']:+d} of [{name(s['base'])}]")
    return 'E149|' + '|'.join(map(str, p))
def score(s, cid):
    x = sel(s); o = dict(cell=cid, n_all=int(len(x)))
    for w, xx in (('primary', x[x.win.isin(['early', 'late'])]), ('early', x[x.win == 'early']), ('late', x[x.win == 'late']), ('barred', x[x.win == 'barred']),
                  ('forward', x[x.win == 'forward']), ('later', x[x.win.isin(['late', 'forward'])])):
        o[w] = G.wstats(xx, cid + '|' + w)
    o['u_mix'] = x.u.value_counts().to_dict() if 'u' in x else {}
    return o
# ------------- leads
ABK = [.05, .30, .45, .60, .65, .70, .85, .90, .99]
def L(u, lg, fam, side, lo, hi, **k): return dict(u=u, lg=lg, fam=fam, side=side, lo=lo, hi=hi, **k)
LEADS = {
 'P1 nba 1H_TOTAL NO .60-.70': L('per', 'nba', '1H_TOTAL', 'no', .60, .70),
 'P2 nba 1H_TOTAL NO wide .70-.90': L('per', 'nba', '1H_TOTAL', 'no', .70, .90, sp='wide'),
 'P1 nba 1Q_SPREAD NO .45-.60': L('per', 'nba', '1Q_SPREAD', 'no', .45, .60),
 'P1 nba 1Q_TOTAL NO .45-.60': L('per', 'nba', '1Q_TOTAL', 'no', .45, .60),
 'P1 nba 1Q_TOTAL NO .70-.85': L('per', 'nba', '1Q_TOTAL', 'no', .70, .85),
 'P1 nba 1Q_TOTAL NO .90-.99': L('per', 'nba', '1Q_TOTAL', 'no', .90, .99),
 'C143 nba 1Q_TOTAL NO .65-.85 (+7.43)': L('per', 'nba', '1Q_TOTAL', 'no', .65, .85),
 'C143 nba 1Q_TOTAL NO .85-.99 (+4.31)': L('per', 'nba', '1Q_TOTAL', 'no', .85, .99),
 'P2 nba 1Q_TOTAL NO tight <.70': L('per', 'nba', '1Q_TOTAL', 'no', .05, .70, sp='tight'),
 'P2 nba 1Q_TOTAL NO wide .70-.90': L('per', 'nba', '1Q_TOTAL', 'no', .70, .90, sp='wide'),
 'P1 nba 4Q_SPREAD NO .70-.85': L('per', 'nba', '4Q_SPREAD', 'no', .70, .85),
 'P1 nba 4Q_TOTAL NO .45-.60': L('per', 'nba', '4Q_TOTAL', 'no', .45, .60),
 'P1 nhl 2P_SPREAD YES .05-.30': L('per', 'nhl', '2P_SPREAD', 'yes', .05, .30),
 'C143 nba 1H_WIN YES .65-.85': L('per', 'nba', '1H_WIN', 'yes', .65, .85),
 'G1 nba ast YES .45-.60': L('pro', 'nba', 'ast', 'yes', .45, .60),
 'NBA 25+ pts NO .85-.99 (+0.98)': L('pro', 'nba', 'pts', 'no', .85, .99, tmin=25),
 'Exp143 reb line>=11 NO .85-.99': L('pro', 'nba', 'reb', 'no', .85, .99, tmin=11),
 'C143 nhl_save NO .50-.65': L('pro', 'nhl', 'nhl_save', 'no', .50, .65),
 'IDEA-174 nhl_pts NO .50-.65 (side swap)': L('pro', 'nhl', 'nhl_pts', 'no', .50, .65),
 'IDEA-177 tight-spread NBA props NO .85-.99': L('pro', 'nba', 'ALL', 'no', .85, .99, sp='tight'),
 'IDEA-177 tight-spread NBA periods 1Q_TOTAL NO .85-.99': L('per', 'nba', '1Q_TOTAL', 'no', .85, .99, sp='tight'),
 'Exp144 NHL NO model>=.90': L('u2', 'nhl', 'ALL', 'no', 0, 1.01, cal=(.90, 1.01)),
 'Exp146 NBA reb NO model>=.80 (rule case)': L('u2', 'nba', 'reb', 'no', 0, 1.01, cal=(.80, 1.01)),
 'Exp146 NBA reb NO model>=.80 & ask<.80': L('u2', 'nba', 'reb', 'no', 0, .80, cal=(.80, 1.01)),
 'U2g nba ast YES B2B .70-.90': L('u2', 'nba', 'ast', 'yes', .70, .90, feat=('rest', -1, 1.5)),
 'U2h nba ast YES tts 3-6h .70-.90': L('u2', 'nba', 'ast', 'yes', .70, .90, feat=('tts_h', 3, 6)),
 'U2e nba pts NO injury listed <.70': L('u2', 'nba', 'pts', 'no', 0, .70, feat=('injury', 'Questionable/Day-To-Day/Probable', None)),
 'U2d nba reb NO proj_min>=30 .70-.90': L('u2', 'nba', 'reb', 'no', .70, .90, feat=('proj_min', 30, 99)),
}
NBAP = ['1Q', '2Q', '3Q', '4Q', '1H', '2H']; NHLP = ['1P', '2P', '3P']
XFAM = {'pts': ['nhl_pts'], 'ast': ['nhl_ast'], 'reb': ['nhl_save'], '3pm': ['nhl_goal'], 'pra': ['nhl_pts'], 'nhl_pts': ['pts', 'pra'], 'nhl_ast': ['ast'], 'nhl_save': ['reb'], 'nhl_goal': ['3pm'], 'ALL': ['ALL']}
def nb(s):
    out = []; d = dict(s); u = s['u']
    def add(kind, ind, **ch): t = dict(d); t.update(ch); out.append((kind, ind, t))
    add('other side', True, side='no' if s['side'] == 'yes' else 'yes')
    w = s['hi'] - s['lo']
    if s['lo'] > .05: add('adjacent ask band below', True, lo=max(.05, s['lo'] - max(w, .05)), hi=s['lo'])
    if s['hi'] < .99: add('adjacent ask band above', True, lo=s['hi'], hi=min(.99, s['hi'] + max(w, .05)))
    if u == 'per':
        P_, K_ = s['fam'].split('_', 1); sames = NBAP if s['lg'] == 'nba' else NHLP
        for p in sames:
            if p != P_: add(f'other period {p}', True, fam=f'{p}_{K_}')
        for p in (NHLP if s['lg'] == 'nba' else NBAP): add(f'other sport {p}', True, lg='nhl' if s['lg'] == 'nba' else 'nba', fam=f'{p}_{K_}')
        add('other sport NCAAMB 1H', True, lg='ncaamb', fam=f'1H_{K_}' if K_ != 'TEAMTOTAL' else 'TEAMTOTAL')
        if K_ in ('TOTAL', 'SPREAD'): add('threshold rung +1', True, rung=+1, base=dict(s)); add('threshold rung -1', True, rung=-1, base=dict(s))
        for k2 in ('TOTAL', 'SPREAD', 'WIN'):
            if k2 != K_: add(f'other market {P_}_{k2}', True, fam=f'{P_}_{k2}')
    if u == 'pro':
        for f in XFAM.get(s['fam'], []): add(f'other sport fam {f}', True, lg='nhl' if s['lg'] == 'nba' else 'nba', fam=f, tmin=None, tmax=None)
        fams = sorted(PRO[PRO.lg == s['lg']].fam.unique())
        if s['fam'] != 'ALL':
            for f in fams:
                if f != s['fam']: add(f'other family {f}', True, fam=f, tmin=None, tmax=None)
            if s.get('tmin') is not None or s.get('tmax') is not None:
                lo_, hi_ = s.get('tmin'), s.get('tmax'); wd = 5 if s['fam'] in ('pts', 'pra') else 2
                if lo_ is not None: add('adjacent threshold below', True, tmin=lo_ - wd, tmax=lo_)
                add('threshold rung +1', True, rung=+1, base=dict(s)); add('threshold rung -1', True, rung=-1, base=dict(s))
            else: add('threshold rung +1', True, rung=+1, base=dict(s)); add('threshold rung -1', True, rung=-1, base=dict(s))
        else:
            for f in fams: add(f'family split {f}', False, fam=f)
    if u in ('per', 'pro'):
        if s.get('sp') is None: add('split tight<=.02', False, sp='tight'); add('split wide>.02', False, sp='wide')
        else: add('opposite spread', True, sp='wide' if s['sp'] == 'tight' else 'tight')
    if u == 'u2':
        add('other league', True, lg='nhl' if s['lg'] == 'nba' else 'nba', fam='ALL' if s['fam'] == 'ALL' else XFAM.get(s['fam'], ['ALL'])[0])
        if s['lg'] == 'nhl' and s['fam'] == 'ALL': add('other league nfl', True, lg='nfl')
        if s.get('cal'):
            c0 = s['cal'][0]; add('adjacent model band below', True, cal=(c0 - .05, c0))
            if c0 + .05 <= 1: add('higher model band only', False, cal=(c0 + .05, 1.01))
        if s['fam'] != 'ALL':
            for f in sorted(U2[U2.lg == s['lg']].fam.unique()):
                if f != s['fam']: add(f'other family {f}', True, fam=f)
        else:
            for f in sorted(U2[U2.lg == s['lg']].fam.unique()): add(f'family split {f}', False, fam=f)
        if s.get('feat'): add('feature removed (all levels)', False, feat=None)
        if s['lo'] == 0 and s['hi'] > 1: add('ask split <.85', False, hi=.85); add('ask split >=.85', False, lo=.85)
        # price-only analog in U1 (no model): same lg/fam/side at the lead's mean ask band
    return out
res = {}; allcells = []
for ln, s in LEADS.items():
    lc = name(s); lead = score(s, lc); nbs = []
    for kind, ind, t in nb(s):
        cid = name(t)
        try: o = score(t, cid)
        except Exception as e: o = dict(cell=cid, err=str(e), primary=dict(n=0))
        o.update(kind=kind, independent=ind); nbs.append(o)
    res[ln] = dict(spec={k: v for k, v in s.items()}, lead=lead, neighbours=nbs)
# ------------- multiple testing
cells = []
for ln, R_ in res.items():
    cells.append(R_['lead']['cell']); cells += [o['cell'] for o in R_['neighbours']]
uniq = sorted(set(cells)); m_new = len(uniq); m_tot = M_PREV + m_new
pv = {}
def regp(cid, w, o):
    p = (o.get(w) or {}).get('p_one_sided')
    if p is not None and (o.get(w) or {}).get('n', 0) >= 30: pv[cid + '|' + w] = p
for ln, R_ in res.items():
    for o in [R_['lead']] + R_['neighbours']:
        for w in ('primary', 'forward', 'later'): regp(o['cell'], w, o)
gr = pd.read_csv(os.path.join(H, 'leg_selection_grid_cells.csv'))
gp = gr.p_late.dropna().values.tolist()
allp = np.array(sorted(list(pv.values()) + gp)); M = max(m_tot, len(allp))
def bh_q(p): k = np.searchsorted(allp, p, side='right'); return min(1.0, p * M / max(k, 1))
def holm(p): k = np.searchsorted(allp, p, side='left'); return min(1.0, p * (M - k))
def cls(kind, ind):
    if not ind: return 'split'
    if kind == 'other side': return 'mirror'
    if kind.startswith(('threshold rung', 'adjacent', 'opposite spread', 'higher model')): return 'near (same family; shares games/outcomes)'
    return 'independent (other period/sport/market/family/league)'
def verdict(R_, strict):
    s = R_['lead']; sg = np.sign(s['primary'].get('r') or 0)
    for o in R_['neighbours']: o['cls'] = cls(o['kind'], o['independent'])
    pool = [o for o in R_['neighbours'] if o['independent'] and o['primary'].get('n', 0) >= 30 and (not strict or o['cls'] != 'mirror')]
    same = sum(np.sign(o['primary']['r']) == sg for o in pool)
    supp = [o for o in pool if (not strict or o['cls'].startswith('independent'))]
    sup = []
    for o in supp + [s]:
        for w in (('primary', 'forward') if o is not s else ('forward',)):
            e = o.get(w) or {}
            if e.get('ci') and e['ci'][0] is not None and e['ci'][0] > 0 and sg > 0 and e.get('n_games', 0) >= 20:
                p = e['p_one_sided']; sup.append(dict(cell=o['cell'], kind=o.get('kind', 'lead'), w=w, r=e['r'], ci=e['ci'], n=e['n'], n_games=e['n_games'], n_days=e['n_days'], p=p, holm=holm(p), q_BH=bh_q(p)))
    lt = s['later']; lp = lt.get('p_one_sided')
    v = dict(sign=int(sg), n_pool=len(pool), n_same_sign=int(same), majority=bool(same > len(pool) / 2) if pool else False, supporting_ci_pos=sup, any_sup=bool(sup),
             any_sup_survives=any(x['holm'] < .05 or x['q_BH'] < .05 for x in sup),
             later=dict(r=lt.get('r'), ci=lt.get('ci'), n=lt.get('n'), n_days=lt.get('n_days'), p=lp, holm=holm(lp) if lp is not None else None, q_BH=bh_q(lp) if lp is not None else None))
    v['replicated'] = bool(v['majority'] and v['any_sup'] and v['any_sup_survives'])
    v['winner'] = bool(v['replicated'] and lt.get('ci') and lt['ci'][0] > 0 and lt.get('n_days', 0) >= 14 and lp is not None and (holm(lp) < .05 or bh_q(lp) < .05))
    v['status'] = 'WINNER' if v['winner'] else 'REPLICATED' if v['replicated'] else ('PARTIAL (majority same sign, no corrected CI>0 support)' if v['majority'] else 'NOT REPLICATED')
    return v
for ln, R_ in res.items():
    R_['verdict'] = verdict(R_, False); R_['verdict_strict'] = verdict(R_, True)
out = dict(exp=149, m_prev=M_PREV, m_new=m_new, m_total=m_tot, n_known_p=len(allp), u_rows=dict(U1_props=len(PRO), U1_periods=len(PER), NC=len(NC), D2=len(D2), U2=len(U2)),
           d2_days=sorted(D2.day.unique().tolist()) if len(D2) else [], leads=res)
json.dump(out, open(os.path.join(H, 'exp149_lead_neighbours_results.json'), 'w'), indent=1, default=str)
# summary table
lines = []
for ln, R_ in res.items():
    s = R_['lead']; v = R_['verdict']; p = s['primary']; f = s['forward']; lt = s['later']
    lines.append(f"{ln}: n {p.get('n')} g {p.get('n_games')} d {p.get('n_days')} r {p.get('r')} {p.get('ci')} | early {s['early'].get('r')} late {s['late'].get('r')} {s['late'].get('ci')} (d {s['late'].get('n_days')}) | fwd {f.get('r')} {f.get('ci')} n {f.get('n')} d {f.get('n_days')} | later(late+fwd) {lt.get('r')} {lt.get('ci')} d {lt.get('n_days')} | declared: {v['n_same_sign']}/{v['n_pool']} same sign, supCI>0 {len(v['supporting_ci_pos'])} surv {v['any_sup_survives']} -> {v['status']} | STRICT: {R_['verdict_strict']['n_same_sign']}/{R_['verdict_strict']['n_pool']} same, sup {len(R_['verdict_strict']['supporting_ci_pos'])} surv {R_['verdict_strict']['any_sup_survives']} -> {R_['verdict_strict']['status']}")
open(os.path.join(H, 'exp149_lead_table.txt'), 'w').write('\n'.join(lines) + f'\n\nm_new {m_new} m_total {m_tot}\n')
print('\n'.join(lines)); print('m_new', m_new, 'm_total', m_tot, 'D2 rows', len(D2), 'NC rows', len(NC))
