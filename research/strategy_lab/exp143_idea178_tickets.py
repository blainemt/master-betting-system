#!/usr/bin/env python3
"""Exp 143 part A2/B/C (IDEA-178 re-solve, IDEA-177 spread-gate retro, IDEA-180 descriptive).  PAPER / READ-ONLY / OFFLINE: no RFQ, no order, no live call, no DB write.
Inputs only: research/live_snipe/dec02_hp/placed_*.json receipts + pool.json at the recorded git commits, data/real_kalshi_combos.jsonl, exp143_idea178_cost_table.csv (grid U1 cells),
exp73_cache (cached public candles; cache-only reads, no network), exp137 helpers.
Rebuild = ILP (scipy milp) minimising sum(-ln(1+r_i/100)) over recorded pool legs subject to sum ln(1/ask_i) in [ln(posted), ln(posted)+0.15], one rung per (game,player,series), <=2 legs and one side per player, <=60 legs,
BADG games excluded, YES ask in [0.25,0.95) (guards.price_ok), clean injury status, ask<=0.97, NO NHL only (builder rule).  r_i = grid U1 family x side x ask band cell (n_days>=14) else league x side x band pool; unmapped legs (CBB) excluded.
EV conventions (all per $1 all-in, legs independent, one combo fee 0.07 P (1-P)):  ask = p_i=ask_i;  exp43 = Exp 137 NBA-only .90+ offsets;  grid = p_i = ask_i + r_i/100 (Exp 137 convention);  grid+fee = p_i = ask_i + leg_fee_i + r_i/100 (r already deducts a per-leg fee that a combo does not pay)."""
import os, sys, json, math, glob, subprocess, collections, zlib, numpy as np, pandas as pd
from scipy.optimize import milp, LinearConstraint, Bounds
H = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(H, '..', '..')); sys.path.insert(0, H)
HP = os.path.join(ROOT, 'research', 'live_snipe', 'dec02_hp')
import exp137_idea173_highask_band_ev as E137
import leg_selection_grid as G
BANDS = [('0.05-0.30', .05, .30), ('0.30-0.50', .30, .50), ('0.50-0.65', .50, .65), ('0.65-0.85', .65, .85), ('0.85-0.99', .85, .9901)]
FAMP = {'PTS': 'pts', '3PT': '3pm', 'REB': 'reb', 'AST': 'ast', 'PRA': 'pra', 'STL': 'stl', 'BLK': 'blk', 'GOAL': 'goal', 'SAVE': 'save'}
BADG = E137.BADG
def bnd(a):
    for n, lo, hi in BANDS:
        if lo <= a < hi: return n
def fam_of(ser):
    import re
    m = re.match(r'KX(NBA|NHL)(.*)$', ser or '')
    if not m: return None
    f = FAMP.get(m.group(2), m.group(2).lower()); return 'nhl_pts' if (m.group(1) == 'NHL' and f == 'pts') else f
# ---------- grid cell lookup (U1 props, primary Nov 6-27)
T = pd.read_csv(os.path.join(H, 'exp143_idea178_cost_table.csv')); T = T[T.src == 'U1']
CELL = {(r.league, r.fam, r.side, r.band): r.r for r in T.itertuples()}
U1, _ = G.load_u1(); P1 = U1[(U1.blk == 'props') & U1.win.isin(['early', 'late'])]
POOLC = {}
for (lg, side), d in P1.groupby(['lg', 'side']):
    for bn, lo, hi in BANDS:
        x = d[(d.a >= lo) & (d.a < hi)]
        if len(x) >= 100 and x.day.nunique() >= 14: POOLC[(lg, side, bn)] = float(x.r.mean())
def r_of(leg, mode='pool'):
    """grid r (cents) for an NBA/NHL prop leg, plus provenance; None if unmapped.  mode 'pool' = league x side x band (all prop families pooled; used to SOLVE and as the primary EV),
    'cell' = family x side x band cell (noisier; selection-biased if used to pick legs), falling back to pooled band."""
    sp = leg['sport']
    if sp not in ('nba', 'nhl'): return None, 'UNMAPPED_' + sp
    f = leg.get('fam'); b = bnd(leg['ask'])
    if b is None: return None, 'no_band'
    k = (sp, f, leg['side'], b)
    if mode == 'cell' and k in CELL: return CELL[k], 'cell'
    k2 = (sp, leg['side'], b)
    if k2 in POOLC: return POOLC[k2], 'pooled_band'
    return None, 'no_cell'
# ---------- ticket loading
def norm_leg(l):
    sp = (l.get('sport') or l.get('lg') or '').lower()
    for ak, bk in (('ask', 'bid'), ('ask_at_place', 'bid_at_place'), ('live_ask', 'live_bid')):
        if l.get(ak) not in (None, ''): ask = float(l[ak]); bid = float(l[bk]) if l.get(bk) not in (None, '') else None; break
    ser = l.get('market') or l.get('ser'); g = l.get('game'); pl = l.get('leg') or l.get('player')
    return dict(sport=sp, ticker=l.get('ticker') or l.get('t'), game=g, player=pl, ser=ser, fam=fam_of(ser) if sp in ('nba', 'nhl') else None, side=l.get('side', 'yes'), ask=ask, bid=bid,
                spread=None if bid is None else round(ask - bid, 4), line=l.get('line'))
rows = [json.loads(l) for l in open(os.path.join(ROOT, 'data/real_kalshi_combos.jsonl')) if l.strip()]
fills = {r['ticker'][-9:]: r for r in rows if r.get('event') in ('accept_fill', 'accept_fill_reconstructed')}
setl = {r['market_ticker'][-9:] if r.get('market_ticker') else r['ticker'][-9:]: r for r in rows if r.get('event') == 'settlement'} if False else {}
for i, r in enumerate(rows, 1):
    if r.get('event') == 'settlement' and i >= 602:
        t = r.get('market_ticker') or r.get('ticker') or ''
        setl[t[-9:]] = dict(row=i, stake=float(r['stake']), contracts=float(r['contracts']), settled=r.get('settled_time'), result=r.get('result'))
PLACED = {'Ab': 'placed_Ab.json', 'Bb': 'placed_Bb.json', 'Cb': 'placed_Cb.json', 'Eb': 'placed_Eb.json', 'Fa': 'placed_Fa.json', 'Ma': 'placed_Ma.json', 'Sa': 'placed_Sa.json', 'Ta': 'placed_Ta.json', 'Va': 'placed_Va.json',
          'Xa': 'placed_Xa.json', 'Ya': 'placed_Ya.json', 'Za': 'placed_Za.json', 'AAa': 'placed_AAa.json', 'BBa': 'placed_BBa.json', 'CCa': 'placed_CCa.json', 'LLa': 'placed_LLa.json'}
TICKS = []  # (label, tag, ticker9, legsfile)
for k, v in fills.items():
    tag = v.get('tag'); 
    if v.get('source') != 'dec02_hp_forced' or tag not in PLACED: continue
    TICKS.append(dict(label=f"{tag}-{k}", tag=tag, t9=k, fill=v))
TICKS.sort(key=lambda d: d['fill'].get('placed_at') or d['fill'].get('ts_pt') or '')
# pool commits (recorded git blobs) and nearest-pool assignment
POOLS = [('slate14:50', None, 'research/live_snipe/dec02_slate/pool.json', '2026-12-02T14:50:01-08:00'), ('f74fecab2', 'f74fecab2', None, '2026-12-02T15:59:21-08:00'), ('347846d9d', '347846d9d', None, '2026-12-02T16:13:31-08:00'),
         ('a21ea9813', 'a21ea9813', None, '2026-12-02T16:20:28-08:00'), ('f7946b5c8', 'f7946b5c8', None, '2026-12-02T16:37:54-08:00'), ('e03aec555', 'e03aec555', None, '2026-12-02T17:16:51-08:00')]
import datetime as dt
def ts(s): return dt.datetime.fromisoformat(s)
def load_pool(name):
    for n, c, path, built in POOLS:
        if n != name: continue
        raw = open(os.path.join(ROOT, path)).read() if path else subprocess.check_output(['git', 'show', f'{c}:research/live_snipe/dec02_hp/pool.json'], cwd=ROOT).decode()
        return json.loads(raw)
def nearest_pool(pool_built):
    pb = ts(pool_built); best = min(POOLS, key=lambda p: abs((ts(p[3]) - pb).total_seconds())); return best[0], (ts(best[3]) - pb).total_seconds() / 60
CLEAN_OFF = {None, '', 'not listed', 'Available', 'n/a'}; CLEAN_ESPN = {None, '', 'not listed', 'Active', 'n/a'}; CLEAN_FC = {None, '', 'Not listed', 'Available', 'n/a'}
def pool_legs(pool, p85=False, prerule=False, badg=True):
    U = []
    for c in pool['legs']:
        sd = c.get('side') or 'yes'; lg = c['lg']
        if c['ask'] > 0.97 or (c['game'] in BADG and badg) or (lg == 'nhl' and sd == 'yes' and not prerule): continue
        if sd == 'yes' and not (0.25 <= c['ask'] < 0.95): continue
        if not (c.get('off_status') in CLEAN_OFF and c.get('espn_status') in CLEAN_ESPN and c.get('snap_status') in CLEAN_ESPN and c.get('fc_status') in CLEAN_FC and c.get('status') in (None, 'active')): continue
        if p85 and c['model_p'] < 0.85: continue
        U.append(dict(sport=lg, ticker=c['t'], game=c['game'], player=c['player'], ser=c['ser'], fam=fam_of(c['ser']), side=sd, ask=c['ask'], bid=c.get('bid'), spread=None if c.get('bid') is None else round(c['ask'] - c['bid'], 4),
                      model_p=c['model_p'], key=(lg, c['game'], c['player'], c['ser']), pkey=(lg, c['game'], c['player'])))
    return U
# ---------- EV helpers
OFF43 = E137.OFFSETS_PTS
def p_variants(legs):
    out = {'ask': [], 'exp43': [], 'grid': [], 'gridfee': [], 'cell': [], 'cellfee': []}; stat = collections.Counter(); cost = 0.0
    for l in legs:
        a = l['ask']; out['ask'].append(a)
        b = E137.band(a); off = OFF43[b] if (b and l['sport'] == 'nba') else 0.0; out['exp43'].append(a + off / 100)
        r, why = r_of(l); stat[why] += 1
        if r is None: out['grid'].append(a); out['gridfee'].append(a)
        else:
            out['grid'].append(a + r / 100); out['gridfee'].append(a + 0.07 * a * (1 - a) + r / 100); cost += -math.log1p(r / 100)
        rc, whyc = r_of(l, 'cell')
        if rc is None: out['cell'].append(a); out['cellfee'].append(a)
        else: out['cell'].append(a + rc / 100); out['cellfee'].append(a + 0.07 * a * (1 - a) + rc / 100)
    return {k: float(np.prod(v)) for k, v in out.items()}, {k: float(sum(1 - x for x in v)) for k, v in out.items()}, dict(stat), cost
def ev_posted(joint, P): return joint / P / (1 + 0.07 * P * (1 - P))
def solve(pool, target, cap=60, gcap=None):
    U = [u for u in pool if r_of(u)[0] is not None]; n = len(U)
    if n == 0: return None
    w = np.array([math.log(1 / u['ask']) for u in U]); c = np.array([-math.log1p(r_of(u)[0] / 100) + 1e-4 for u in U])
    keys = {}; pk = {}
    for i, u in enumerate(U): keys.setdefault(u['key'], []).append(i); pk.setdefault(u['pkey'], []).append(i)
    pl = list(pk); nz = len(pl); N = n + nz; A = []; lo = []; hi = []
    def row(d): v = np.zeros(N); [v.__setitem__(i, x) for i, x in d.items()]; return v
    A.append(row({i: w[i] for i in range(n)})); lo.append(math.log(target)); hi.append(math.log(target) + 0.15)
    A.append(row({i: 1 for i in range(n)})); lo.append(0); hi.append(cap)
    if gcap:
        gm = {}
        for i, u in enumerate(U): gm.setdefault(u['game'], []).append(i)
        for g_, ids in gm.items(): A.append(row({i: 1 for i in ids})); lo.append(0); hi.append(gcap)
    for k, ids in keys.items():
        if len(ids) > 1: A.append(row({i: 1 for i in ids})); lo.append(0); hi.append(1)
    for j, p in enumerate(pl):
        ids = pk[p]; A.append(row({i: 1 for i in ids})); lo.append(0); hi.append(2)
        for i in ids:
            if U[i]['side'] == 'yes': A.append(row({i: 1, n + j: -1})); lo.append(-1); hi.append(0)
            else: A.append(row({i: 1, n + j: 1})); lo.append(0); hi.append(1)
    res = milp(np.concatenate([c, np.zeros(nz)]), constraints=LinearConstraint(np.array(A), lo, hi), integrality=np.ones(N), bounds=Bounds(0, 1), options=dict(time_limit=60))
    if res.x is None: return None
    sel = [U[i] for i in range(n) if res.x[i] > .5]; return sel
def evs_for(legs, payout=None, stake=None):
    j, em, st, cost = p_variants(legs); P = float(np.prod([l['ask'] for l in legs]))
    return dict(n=len(legs), P=P, posted=1 / P, joint=j, exp_miss=em, status=st, cost_log=cost, ev_posted={k: ev_posted(v, P) for k, v in j.items()},
                ev_fill=None if payout is None else {k: v * payout / stake for k, v in j.items()}, games=len({l['game'] for l in legs}), max_per_game=max(collections.Counter(l['game'] for l in legs).values()))
def main():
    OUT = dict(tickets=[]); CBBALL = {}
    plc = {tag: json.load(open(os.path.join(HP, f))) for tag, f in PLACED.items()}
    for t in plc.values():
        for l in t['legs']:
            if (l.get('sport') or '').lower() == 'cbb': CBBALL[l['ticker']] = norm_leg(l)
    print(f"{'ticket':<14}{'n':>3}{'post':>8}{'fill%':>7} | placed ask/exp43/grid/grid+fee EV@fill | rebuilt n post  ask/exp43/grid/grid+fee EV@posted-allin | pool")
    for tk in TICKS:
        tag = tk['tag']; pt = plc[tag]; legs = [norm_leg(l) for l in pt['legs']]
        fl = tk['fill']; payout = float(fl['contracts']); st = setl.get(tk['t9']); stake = st['stake'] if st else float(pt.get('stake_allin') or pt.get('est_allin'))
        posted = float(fl.get('posted_mult') or pt['posted_mult'])
        pe = evs_for(legs, payout, stake)
        pname, dmin = nearest_pool(pt['pool_built']); pool = load_pool(pname); full = pool_legs(pool, prerule=(pname == 'slate14:50'), badg=(pname in ('f7946b5c8', 'e03aec555')))  # BADG game list only existed from the 16:37 pool on (placed tickets before that hold BADG-game legs)
        tickers = {l['t']: l for l in pool['legs']}
        found = [l for l in legs if l['sport'] in ('nba', 'nhl') and l['ticker'] in tickers]; npro = sum(1 for l in legs if l['sport'] in ('nba', 'nhl'))
        same = sum(1 for l in found if abs(float(tickers[l['ticker']]['ask']) - l['ask']) < 1e-9)
        gcap = max(2, pe['max_per_game']); rb = solve(full, posted, gcap=gcap); rbu = solve(full, posted); reb = None
        if rb:
            reb = evs_for(rb); reb['gcap'] = gcap
            if rbu: reb['uncapped'] = dict(n=len(rbu), max_per_game=max(collections.Counter(l['game'] for l in rbu).values()), ev_posted=evs_for(rbu)['ev_posted'])
            fillratio = pe['ev_fill']['ask'] / ev_posted(pe['joint']['ask'], pe['P'])
            reb['haircut_matched'] = {k: v * fillratio for k, v in reb['ev_posted'].items()}; reb['fill_ratio_placed'] = fillratio
            reb['legs'] = [dict(t=l['ticker'], side=l['side'], ask=l['ask'], bid=l['bid'], game=l['game'], r=r_of(l)[0], via=r_of(l)[1]) for l in rb]
        rec = dict(label=tk['label'], tag=tag, t9=tk['t9'], settled=bool(st), settlement_row=st['row'] if st else None, posted_mult=posted, payout_if_win=payout, stake_allin=stake, n_legs=len(legs), pool=pname, pool_minutes_from_ticket_pool_built=round(dmin, 1),
                   pool_legs_total=len(pool['legs']), pool_eligible=len(full), placed_nba_nhl_legs=npro, placed_found_in_pool=len(found), placed_found_same_ask=same, placed=pe, rebuilt=reb)
        OUT['tickets'].append(rec)
        f = lambda d: '/'.join(f'{d[k]:.3f}' for k in ('ask', 'exp43', 'grid', 'gridfee', 'cell'))
        print(f"{tk['label']:<14}{len(legs):>3}{posted:>8.1f}{fl.get('filled_pct_of_posted') or 0:>7.3f} | {f(pe['ev_fill'])} | " + (f"{reb['n']:>3} {reb['posted']:>8.1f} {f(reb['ev_posted'])} hc={reb['haircut_matched']['grid']:.3f}" if reb else 'NO FEASIBLE REBUILD') + f" | {pname} Δ{dmin:+.0f}m found {len(found)}/{npro} same-ask {same}")
    return OUT

import exp143_idea178_cost_table as CT
import exp143_exp73_spread as X73
def pooled_cost(x):
    N = len(x); r = x.r.mean(); a = x.a.mean(); return -math.log1p(r / 100) / math.log(1 / a)
def diff_test(A, Bx, cid, B=2000):
    """cost-per-logmult difference (A - B) with game-clustered bootstrap; A and B are leg frames sharing the game column gm"""
    games = sorted(set(A.gm) | set(Bx.gm)); ix = {g: i for i, g in enumerate(games)}
    def agg(x):
        s = np.zeros(len(games)); na = np.zeros(len(games)); n = np.zeros(len(games))
        g = x.groupby('gm'); 
        for k, v in g.r.sum().items(): s[ix[k]] = v
        for k, v in g.a.sum().items(): na[ix[k]] = v
        for k, v in g.size().items(): n[ix[k]] = v
        return s, na, n
    sA, aA, nA = agg(A); sB, aB, nB = agg(Bx); k = np.random.default_rng(zlib.crc32(cid.encode())).integers(0, len(games), (B, len(games)))
    cost = lambda s, na, n: -np.log1p(s[k].sum(1) / n[k].sum(1) / 100) / np.log(1 / (na[k].sum(1) / n[k].sum(1)))
    d = cost(sA, aA, nA) - cost(sB, aB, nB); pt = pooled_cost(A) - pooled_cost(Bx)
    return dict(cell=cid, n_A=len(A), n_B=len(Bx), cost_A=pooled_cost(A), cost_B=pooled_cost(Bx), diff=pt, ci=[float(np.percentile(d, 2.5)), float(np.percentile(d, 97.5))], ratio=pooled_cost(A) / pooled_cost(Bx),
                n_days=int(pd.concat([A, Bx]).day.nunique()), n_games=len(games), r_A=float(A.r.mean()), a_A=float(A.a.mean()), r_B=float(Bx.r.mean()), a_B=float(Bx.a.mean()))
def section_verify_and_compare():
    out = {}
    U2 = G.load_u2(); U2 = U2[~U2.sat]
    t = pd.read_csv(os.path.join(H, 'exp143_idea178_cost_table.csv'))
    def row(src, lg, fam, side, band):
        x = t[(t.src == src) & (t.league == lg) & (t.fam == fam) & (t.side == side) & (t.band == band)].iloc[0]; return dict(n=int(x.n), n_games=int(x.n_games), n_days=int(x.n_days), ask=float(x.ask), r=float(x.r), ci=[float(x.r_lo), float(x.r_hi)], cost=float(x.cost), cost_ci=[float(x.cost_lo), float(x.cost_hi)])
    out['NBA NO 3PM .85-.99'] = dict(row('U1', 'nba', '3pm', 'no', '0.85-0.99'), ideas_bot=0.273)
    out['NBA NO pts .85-.99'] = dict(row('U1', 'nba', 'pts', 'no', '0.85-0.99'), ideas_bot=0.139)
    out['NHL pts YES .50-.65 (U2 k_legs, Exp 131 universe)'] = dict(row('U2', 'nhl', 'nhl_pts', 'yes', '0.50-0.65'), ideas_bot=0.131)
    out['NHL pts YES .50-.65 (U1 candle, same cell in standing grid)'] = row('U1', 'nhl', 'nhl_pts', 'yes', '0.50-0.65')
    x = P1[(P1.lg == 'nba') & (P1.side == 'no') & (P1.fam.isin(['3pm', 'pts'])) & (P1.a >= .85) & (P1.a < .9901)]
    st = CT.cell_stats(x, 'C143|U1|nba|3pm+pts|no|0.85-0.99'); out['NBA NO 3PM+pts .85-.99'] = dict(n=st['n'], n_games=st['n_games'], n_days=st['n_days'], ask=st['ask'], r=st['r'], ci=[st['r_lo'], st['r_hi']], cost=st['cost'], cost_ci=[st['cost_lo'], st['cost_hi']], ideas_bot=0.210, formula_check_from_Exp136_r_ask=-math.log1p(-1.65 / 100) / math.log(1 / 0.9240))
    out['_formula_check_from_published_r_ask'] = {k: round(-math.log1p(r / 100) / math.log(1 / a), 4) for k, (r, a) in {'NBA NO 3PM (Exp136 r -1.89, ask .9325)': (-1.89, .9325), 'NBA NO 3PM+pts (Exp136 r -1.65, ask .9240)': (-1.65, .9240), 'NBA NO pts (Exp136 r -1.29, ask .9111)': (-1.29, .9111), 'NHL pts YES .50-.65 (Exp131 r -7.31, ask .5605)': (-7.31, .5605)}.items()}
    # chalk vs coinflip, U1 props primary
    D = {}
    ch1 = P1[(P1.lg == 'nba') & (P1.side == 'no') & (P1.a >= .85) & (P1.a < .9901)]; cf = lambda lg, sides: P1[(P1.lg == lg) & (P1.side.isin(sides)) & (P1.a >= .50) & (P1.a < .65)]
    D['NBA props NO .85-.99 vs NBA props YES+NO .50-.65'] = diff_test(ch1, cf('nba', ['yes', 'no']), 'C143|cmp1')
    D['NBA props YES+NO .85-.99 vs NBA props YES+NO .50-.65'] = diff_test(P1[(P1.lg == 'nba') & (P1.a >= .85) & (P1.a < .9901)], cf('nba', ['yes', 'no']), 'C143|cmp2')
    D['NHL props YES+NO .85-.99 vs NHL props YES+NO .50-.65'] = diff_test(P1[(P1.lg == 'nhl') & (P1.a >= .85) & (P1.a < .9901)], cf('nhl', ['yes', 'no']), 'C143|cmp3')
    out['chalk_vs_coinflip'] = D
    return out
def section_rebuild(OUT):
    rows = []
    for t in OUT['tickets']:
        pe = t['placed']; rb = t['rebuilt']; ratio = pe['ev_fill']['ask'] / pe['ev_posted']['ask']
        rec = dict(label=t['label'], settled=t['settled'], n_placed=pe['n'], max_per_game_placed=pe['max_per_game'], posted=t['posted_mult'], fill_over_posted_allin=ratio)
        for k in ('ask', 'exp43', 'grid', 'gridfee', 'cell', 'cellfee'): rec['placed_fill_' + k] = pe['ev_fill'][k]; rec['placed_posted_' + k] = pe['ev_posted'][k]
        if rb:
            rec.update(n_rebuilt=rb['n'], posted_rebuilt=rb['posted'], max_per_game_rebuilt=rb['max_per_game'], games_rebuilt=rb['games'])
            for k in ('ask', 'exp43', 'grid', 'gridfee', 'cell', 'cellfee'):
                rec['reb_posted_' + k] = rb['ev_posted'][k]; rec['reb_matched_' + k] = rb['ev_posted'][k] * ratio
                rec['delta_posted_' + k] = rb['ev_posted'][k] - pe['ev_posted'][k]; rec['delta_matched_' + k] = rb['ev_posted'][k] * ratio - pe['ev_fill'][k]
            if rb.get('uncapped'): rec['uncapped_n'] = rb['uncapped']['n']; rec['uncapped_max_per_game'] = rb['uncapped']['max_per_game']; rec['uncapped_posted_grid'] = rb['uncapped']['ev_posted']['grid']
        rows.append(rec)
    return rows
def section_gate(OUT):
    sd = {}
    for blk, lgc, side, an, row_ in G.spread_diff(U1):
        if blk == 'props' and an == '0.85-0.99': sd[(lgc, side)] = row_
    res = dict(spread_diff_primary={f'{k[0]}|{k[1]}': v.get('primary') for k, v in sd.items()})
    plc = {tag: json.load(open(os.path.join(HP, f))) for tag, f in PLACED.items()}
    tick_rows = []; tot = collections.Counter()
    for t in OUT['tickets']:
        legs = [norm_leg(l) for l in plc[t['tag']]['legs']]; hi = [l for l in legs if 0.85 <= l['ask'] < 0.9901]
        wide = [l for l in hi if l['spread'] is not None and l['spread'] > 0.0201]; nospr = [l for l in hi if l['spread'] is None]
        gain = 0.0; mapped = 0
        for l in wide:
            pr = sd.get((l['sport'], l['side']), {}).get('primary') if l['sport'] in ('nba', 'nhl') else None
            if pr: gain += math.log1p(pr['r_tight'] / 100) - math.log1p(pr['r_wide'] / 100); mapped += 1
        rec = dict(label=t['label'], n_legs=len(legs), n_085_099=len(hi), n_wide=len(wide), n_tight=len(hi) - len(wide) - len(nospr), n_no_bid=len(nospr), wide_nba_nhl=mapped, wide_cbb=sum(1 for l in wide if l['sport'] == 'cbb'),
                   mean_spread_085_099=float(np.mean([l['spread'] for l in hi if l['spread'] is not None])) if hi else None, ev_multiplier_if_wide_repriced_tight=math.exp(gain),
                   max_spread=max([l['spread'] for l in legs if l['spread'] is not None], default=None), neg_spread=sum(1 for l in legs if l['spread'] is not None and l['spread'] < 0))
        tick_rows.append(rec)
        for k in ('n_085_099', 'n_wide', 'n_tight', 'n_no_bid', 'wide_nba_nhl', 'wide_cbb'): tot[k] += rec[k]
    res['dec2_tickets'] = tick_rows; res['dec2_total'] = dict(tot)
    # pool shrink at AAa/BBa pool
    pl = load_pool('f7946b5c8')['legs']; h = [c for c in pl if 0.85 <= c['ask'] < 0.9901]
    res['pool_16:37'] = dict(legs=len(pl), legs_085_099=len(h), wide=sum(1 for c in h if c['bid'] is not None and c['ask'] - c['bid'] > 0.0201), tight=sum(1 for c in h if c['bid'] is not None and c['ask'] - c['bid'] <= 0.0201), max_ask=max(c['ask'] for c in pl))
    # Exp 73
    L, cov = X73.legs_with_spread(); res['exp73_coverage'] = cov
    df = pd.DataFrame([x for x in L if x['spread'] is not None and x['a'] is not None and x.get('r') is not None and 0.85 <= x['a'] < 0.9901])
    if len(df):
        df = df.drop_duplicates(['leg', 'side']).rename(columns={'game': 'gm', 'night': 'day'}); df['y'] = df.y.astype(float)
        tight = df[df.spread <= 0.0201]; wide = df[df.spread > 0.0201]
        res['exp73_085_099_unique_legs'] = dict(n=len(df), n_tight=len(tight), n_wide=len(wide), share_wide=len(wide) / len(df), n_days=int(df.day.nunique()), n_tickets=int(df.ticket.nunique()), date_min=df.day.min(), date_max=df.day.max(),
              r_tight=float(tight.r.mean()) if len(tight) else None, r_wide=float(wide.r.mean()) if len(wide) else None, hit_tight=float(tight.y.mean()) if len(tight) else None, hit_wide=float(wide.y.mean()) if len(wide) else None,
              ask_tight=float(tight.a.mean()) if len(tight) else None, ask_wide=float(wide.a.mean()) if len(wide) else None, by_type=df.groupby('type').apply(lambda d: dict(n=len(d), n_wide=int((d.spread > .0201).sum()))).to_dict(),
              mean_spread=float(df.spread.mean()), TOO_SHORT_IDEA56=bool(df.day.nunique() < 14))
        if len(tight) >= 30 and len(wide) >= 30:
            g = df.assign(t=(df.spread <= .0201)).groupby(['gm', 't']).r.agg(['sum', 'size']).unstack(fill_value=0); gs = g['sum'].values; gn = g['size'].values.astype(float)
            k = np.random.default_rng(zlib.crc32(b'C143|exp73gate')).integers(0, len(g), (2000, len(g))); ok = (gn[:, 0][k].sum(1) > 0) & (gn[:, 1][k].sum(1) > 0)
            d = gs[:, 1][k].sum(1)[ok] / gn[:, 1][k].sum(1)[ok] - gs[:, 0][k].sum(1)[ok] / gn[:, 0][k].sum(1)[ok]
            res['exp73_085_099_unique_legs']['diff_tight_minus_wide'] = dict(diff=float(tight.r.mean() - wide.r.mean()), ci=[float(np.percentile(d, 2.5)), float(np.percentile(d, 97.5))])
    # combo price vs leg spread (clusters = unique leg sets)
    cl = collections.defaultdict(list)
    for t in OUT['tickets']:
        legs = [norm_leg(l) for l in plc[t['tag']]['legs']]; sp = [l['spread'] for l in legs if l['spread'] is not None]
        fl = plc[t['tag']]; pct = fl.get('filled_pct_of_posted'); cl[t['tag']].append(dict(pct=float(pct), posted=t['posted_mult'], mean_spread=float(np.mean(sp)), share_wide=float(np.mean([s > .0201 for s in sp])), n=len(legs), asks=float(np.mean([l['ask'] for l in legs]))))
    rows_ = [dict(tag=k, pct=float(np.mean([x['pct'] for x in v])), posted=v[0]['posted'], mean_spread=v[0]['mean_spread'], share_wide=v[0]['share_wide'], n=v[0]['n'], mean_ask=v[0]['asks']) for k, v in cl.items()]
    Z = pd.DataFrame(rows_)
    def ols(Z):
        X = np.column_stack([np.ones(len(Z)), np.log(Z.posted), Z.mean_spread]); y = np.log(Z.pct); b = np.linalg.lstsq(X, y, rcond=None)[0]; return b
    b = ols(Z); k = np.random.default_rng(zlib.crc32(b'C143|combo_spread')).integers(0, len(Z), (2000, len(Z))); bs = np.array([ols(Z.iloc[i]) for i in k if Z.iloc[i].mean_spread.nunique() > 1])
    from scipy.stats import spearmanr
    res['combo_price_vs_leg_spread'] = dict(n_leg_sets=len(Z), table=Z.round(4).to_dict('records'), beta_ln_posted=float(b[1]), beta_mean_spread_per_1c=float(b[2] / 100), beta_ci_spread_per_1c=[float(np.percentile(bs[:, 2], 2.5) / 100), float(np.percentile(bs[:, 2], 97.5) / 100)],
        spearman_pct_vs_mean_spread=float(spearmanr(Z.pct, Z.mean_spread)[0]), spearman_pct_vs_ln_posted=float(spearmanr(Z.pct, np.log(Z.posted))[0]), spearman_mean_spread_vs_ln_posted=float(spearmanr(Z.mean_spread, np.log(Z.posted))[0]),
        note='ln(fill pct of posted) ~ a + b ln(posted) + c mean_leg_spread; coefficient c = proportional change in fill pct per 1.00 of mean spread, shown per 1c. Cb x3 = one leg set (mean pct). Descriptive, n small, collinear with payout size and CBB share.')
    return res
def section_180(OUT):
    rows_ = []; lose = {k: 1.0 for k in ('ask', 'exp43', 'grid', 'gridfee')}; ew = collections.Counter(); ems = collections.Counter()
    for t in OUT['tickets']:
        if not t['settled']: continue
        pe = t['placed']
        for k in lose: lose[k] *= 1 - pe['joint'][k]; ew[k] += pe['joint'][k]; ems[k] += pe['exp_miss'][k]
        rows_.append(dict(label=t['label'], n=pe['n'], exp_miss={k: pe['exp_miss'][k] for k in lose}, p_win={k: pe['joint'][k] for k in lose}))
    return dict(tickets=rows_, n_settled=len([t for t in OUT['tickets'] if t['settled']]), expected_wins={k: ew[k] for k in lose}, p_all_lose={k: lose[k] for k in lose}, mean_exp_miss_per_ticket={k: ems[k] / max(1, len(rows_)) for k in lose},
                observed=dict(tickets_won=0, leg_level_results='NOT AVAILABLE OFFLINE: no Dec 2 market/box results in the repo; only ledger notes (Cb 3GY223V46: Paul Reed AST 2+ missed; Eb V5TQVFB32: 18 legs, 12 known hits, Aaron Wiggins AST 2+ at 0.58 missed)'))
def verify_exp137(OUT):
    pool = E137.load_historical_pool(); U = E137.builder_eligible_nba_nhl(pool) + E137.cbb_from_tickets(['AAa', 'BBa']); r = {}
    for tag, post in (('AAa', 42.42), ('BBa', 766.95)):
        rb = E137.fewest_leg(U, post, True); r[tag] = dict(n_legs=rb['n_legs'], posted=rb['posted_mult'], exp137_published={'AAa': 19, 'BBa': 39}[tag])
    return r
if __name__ == '__main__':
    OUT = main()
    OUT['verify_formula_and_compare'] = section_verify_and_compare(); OUT['rebuild_table'] = section_rebuild(OUT); OUT['gate_idea177'] = section_gate(OUT); OUT['post_mortem_idea180'] = section_180(OUT); OUT['exp137_fewest_leg_reproduction'] = verify_exp137(OUT)
    json.dump(OUT, open(os.path.join(H, 'exp143_idea178_results.json'), 'w'), default=str, indent=1)
    print('done')
