"""Exp 173: same-game different-leg dependence on settled Dec 1-3 receipts + CBB historical. Prereg exp173_PREREG_samegame_diffleg_dependence.md"""
import json, re, importlib.util, itertools, collections, datetime
import numpy as np, pandas as pd
R = '/workspace/master-betting'; SD = f'{R}/research/strategy_lab'
SEED, B, BP = 173, 4000, 5000
spec = importlib.util.spec_from_file_location('v2', f'{SD}/exp157_floor_tier_score_v2.py'); v2 = importlib.util.module_from_spec(spec); spec.loader.exec_module(v2)
CLS = ('nested', 'related', 'unrelated'); PRI = {'nested': 3, 'related': 2, 'unrelated': 1}
EDGES_L = [0, .70, .80, .85, .90, .95, 1.01]
# ---------------- ticker parsing / relation
def parse(t):
    p = t.split('-'); ser, game = p[0], p[1]; kind = 'spread' if 'SPREAD' in ser else 'total' if 'TOTAL' in ser else 'ml' if ser.endswith('GAME') else 'prop'
    pre = ser.replace('SPREAD', '').replace('TOTAL', '').replace('GAME', '')
    if kind == 'spread': m = re.match(r'^(.*?)(\d+)$', p[2]); return dict(ser=ser, game=game, kind=kind, pre=pre, subj=m.group(1), line=float(m.group(2)))
    if kind == 'total': return dict(ser=ser, game=game, kind=kind, pre=pre, subj=None, line=float(p[2]))
    if kind == 'ml': return dict(ser=ser, game=game, kind=kind, pre=pre, subj=p[2], line=None)
    return dict(ser=ser, game=game, kind=kind, pre=pre, subj=p[2], line=float(p[3]) if len(p) > 3 and p[3].replace('.', '').isdigit() else None)
def rel(a, b):
    """a, b = dict(ser, kind, pre, subj, line, side). returns (class, strict_index or None)"""
    if a['ser'] == b['ser']:
        if a['kind'] in ('spread', 'total', 'prop') and a['subj'] == b['subj'] and a['side'] == b['side'] and a['line'] != b['line']:
            hi = 0 if a['line'] > b['line'] else 1
            return 'nested', (hi if a['side'] == 'yes' else 1 - hi)
        if a['kind'] != 'prop': return 'related', None
        return 'unrelated', None
    if a['pre'] == b['pre'] and {a['kind'], b['kind']} == {'spread', 'ml'}: return 'related', None
    if a['kind'] == 'prop' and b['kind'] == 'prop' and a['subj'] == b['subj']: return 'related', None
    return 'unrelated', None
def lab(r, n_games, n_days):
    lo, hi = r['ci']; d = 'NEAR-INDEPENDENT' if (lo >= .75 and hi <= 1.25) else 'DEPENDENT-POS' if lo > 1 else 'DEPENDENT-NEG' if hi < 1 else 'CONTAINS-1'
    return d + (' | TOO THIN (CI wider than +-25%)' if (lo < .75 or hi > 1.25) else '') + (' | TOO THIN (n_games<20)' if n_games < 20 else '') + (' | TOO SHORT (n_days<14)' if n_days < 14 else '')
def gdate(g): return datetime.datetime.strptime(g[:7], '%y%b%d').strftime('%Y-%m-%d')
def ci(x): return [round(float(np.percentile(x, 2.5)), 3), round(float(np.percentile(x, 97.5)), 3)]
# ---------------- load tickets / results
rows = [json.loads(l) for l in open(f'{R}/data/real_kalshi_combos.jsonl')]
tk = lambda r: r.get('ticker') or r.get('market_ticker')
T = {}
for r in rows:
    if r.get('legs') and str(r.get('ts_pt') or r.get('placed_at') or '')[:10] in ('2026-12-01', '2026-12-02', '2026-12-03'): T[tk(r)] = r
res = json.load(open(f'{SD}/exp173_leg_results.json'))['markets']
asks = collections.defaultdict(list); side_of = {}
for r in T.values():
    for l in r['legs']:
        a = v2.ask_of(l); side_of[l['ticker']] = l['side']
        if a is not None: asks[l['ticker']].append(a)
ASK = {t: float(np.mean(v)) for t, v in asks.items()}
def status(t):
    r = res.get(t, {}); rr = r.get('result')
    if r.get('status') in ('finalized', 'settled') and rr in ('yes', 'no'): return 1 if rr == side_of[t] else 0
    return None
WON = {t: status(t) for t in side_of}
info = {t: dict(parse(t), side=side_of[t]) for t in side_of}
games = collections.defaultdict(set)
for t in side_of: games[info[t]['game']].add(t)
full = {g for g, ts in games.items() if all(WON[t] is not None for t in ts)}
out = dict(prereg_sha256=open(f'{SD}/exp173_PREREG_SHA256.txt').read().split()[0], seed=SEED, B=B, B_perm=BP)
out['coverage'] = dict(n_tickets=len(T), n_distinct_legs=len(side_of), n_settled_legs=sum(w is not None for w in WON.values()), n_unsettled=sum(w is None for w in WON.values()),
    scalar_results=[t for t in side_of if res.get(t, {}).get('result') == 'scalar'], n_games=len(games), n_fully_settled_games=len(full), fully_settled=sorted(full),
    partly_settled=sorted(g for g in games if g not in full and any(WON[t] is not None for t in games[g])), legs_missing_ask=[t for t in side_of if t not in ASK])
fdays = sorted({gdate(g) for g in full}); out['coverage'].update(date_min=fdays[0], date_max=fdays[-1], n_days=len(fdays), n_games_full=len(full))
ND = len(fdays)
# ---------------- (2) leg-level live
pairs = []   # (g, a, b, cls, strict)
for g in sorted(full):
    ts = sorted(games[g])
    for a, b in itertools.combinations(ts, 2):
        c, s = rel(info[a], info[b]); pairs.append((g, a, b, c, s))
viol = sum(1 for g, a, b, c, s in pairs if c == 'nested' and WON[[a, b][s]] == 1 and WON[[a, b][1 - s]] == 0)
out['nested_violations_live'] = viol
gl = sorted(full); gi = {g: i for i, g in enumerate(gl)}
pc = np.array([CLS.index(p[3]) for p in pairs]); pg = np.array([gi[p[0]] for p in pairs])
pwa = np.array([WON[p[1]] for p in pairs], float); pwb = np.array([WON[p[2]] for p in pairs], float); pprod = np.array([ASK[p[1]] * ASK[p[2]] for p in pairs])
pstr = np.array([ASK[[p[1], p[2]][p[4]]] if p[4] is not None else np.nan for p in pairs])
def game_mean(x, mask, G):
    s = np.bincount(pg[mask], weights=x[mask], minlength=G); n = np.bincount(pg[mask], minlength=G); return s, n
leg_perm_info = {}
def leg_stat(J, A, c, G, rng):
    m = pc == c; sj, n = game_mean(J, m, G); sa, _ = game_mean(A, m, G); ok = n > 0
    Jg, Ag = sj[ok] / n[ok], sa[ok] / n[ok]
    i = rng.integers(0, len(Jg), (B, len(Jg))); b = Jg[i].sum(1) / Ag[i].sum(1)
    return dict(R_a=round(float(Jg.sum() / Ag.sum()), 3), ci=ci(b), n_pairs=int(m.sum()), n_games=int(ok.sum()), joint=round(float(Jg.mean()), 4), prod_ask=round(float(Ag.mean()), 4)), np.where(ok)[0]
G = len(gl); rng = np.random.default_rng([SEED, 2]); leg_live = {}
# permutation of leg outcomes within (series, side, ask bucket) among settled legs of fully settled games
fl = sorted(t for g in full for t in games[g]); fl_idx = {t: i for i, t in enumerate(fl)}
strat = collections.defaultdict(list)
for t in fl: strat[(info[t]['ser'], info[t]['side'], int(np.digitize(ASK[t], EDGES_L)))].append(fl_idx[t])
strat = [np.array(v) for v in strat.values()]; won_arr = np.array([WON[t] for t in fl], float)
ia = np.array([fl_idx[p[1]] for p in pairs]); ib = np.array([fl_idx[p[2]] for p in pairs])
def permute(rng):
    w = won_arr.copy()
    for ix in strat: w[ix] = w[rng.permutation(ix)]
    return w
for ci_, c in enumerate(CLS):
    r, okg = leg_stat(pwa * pwb, pprod, ci_, G, rng); r['label'] = lab(r, r['n_games'], ND)
    m = pc == ci_
    if c == 'nested' and m.any():
        r['mean_ask_strict'] = round(float(np.nanmean(pstr[m])), 4); r['mean_prod_ask'] = round(float(pprod[m].mean()), 4)
        r['understatement_factor_ask_strict_over_product'] = round(float(np.nanmean(pstr[m]) / pprod[m].mean()), 3)
        r['observed_joint_nested'] = round(float((pwa[m] * pwb[m]).mean()), 4)
    # permutation (game-equal statistic = sum_g mean J)
    nulls = []
    for _ in range(BP):
        w = permute(rng); J = w[ia] * w[ib]; sj, n = game_mean(J, m, G); ok = n > 0; nulls.append(float((sj[ok] / n[ok]).sum()))
    sj, n = game_mean(pwa * pwb, m, G); ok = n > 0; ob = float((sj[ok] / n[ok]).sum()); nulls = np.array(nulls)
    r['perm_null_sum_Jg'] = dict(obs=round(ob, 3), null_mean=round(float(nulls.mean()), 3), null_95=ci(nulls), p_ge=round(float((nulls >= ob).mean()), 4))
    leg_live[c] = r
out['leg_level_live'] = leg_live
# ---------------- (1) ticket-pair level
tg = {}      # (ticket, game) -> list of legs
for tkr, r in T.items():
    for l in r['legs']:
        g = info[l['ticker']]['game']
        if g in full: tg.setdefault((tkr, g), []).append(l['ticker'])
tg_keys = sorted(tg); tgi = {k: i for i, k in enumerate(tg_keys)}
occ_tg = np.array([tgi[k] for k in tg_keys for t in tg[k]]); occ_leg = np.array([fl_idx[t] for k in tg_keys for t in tg[k]])
q = np.array([1 - np.prod([ASK[t] for t in tg[k]]) for k in tg_keys])
TP = []  # ticket pairs
by_g = collections.defaultdict(list)
for k in tg_keys: by_g[k[1]].append(k)
for g, ks in by_g.items():
    for k1, k2 in itertools.combinations(ks, 2):
        l1, l2 = set(tg[k1]), set(tg[k2])
        if l1 & l2: continue
        best = max((rel(info[a], info[b])[0] for a in l1 for b in l2), key=lambda c: PRI[c])
        TP.append((g, tgi[k1], tgi[k2], best))
tpg = np.array([gi[p[0]] for p in TP]); tpa = np.array([p[1] for p in TP]); tpb = np.array([p[2] for p in TP]); tpc = np.array([CLS.index(p[3]) for p in TP])
def Dvec(w):
    lost = 1 - w; return (np.bincount(occ_tg, weights=lost[occ_leg], minlength=len(tg_keys)) > 0).astype(float)
D0 = Dvec(won_arr); both0 = D0[tpa] * D0[tpb]; any0 = np.maximum(D0[tpa], D0[tpb]); Eb = q[tpa] * q[tpb]; Ea = 1 - (1 - q[tpa]) * (1 - q[tpb])
tick = {}
for ci_, c in enumerate(CLS):
    m = tpc == ci_
    if not m.any(): tick[c] = dict(n_pairs=0); continue
    A = float(both0[m].sum()); E = float(Eb[m].sum()); one = float((any0[m] - both0[m]).sum()); ga = np.bincount(tpg[m], weights=both0[m], minlength=G); ge = np.bincount(tpg[m], weights=Eb[m], minlength=G)
    okg = np.where(np.bincount(tpg[m], minlength=G) > 0)[0]; rng = np.random.default_rng([SEED, 1, ci_]); ix = rng.integers(0, len(okg), (B, len(okg)))
    bs = ga[okg][ix].sum(1) / ge[okg][ix].sum(1)
    r = dict(n_pairs=int(m.sum()), n_games=int(len(okg)), both_dead_obs=A, both_dead_exp=round(E, 2), R_both=round(A / E, 3), ci=ci(bs),
             p_both_given_any_obs=round(A / (A + one), 3) if A + one > 0 else None, p_both_given_any_exp=round(E / float(Ea[m].sum()), 3),
             game_weighted_R=round(float(np.mean(ga[okg] / ge[okg])), 3) if (ge[okg] > 0).all() else None)
    nul = []; rng = np.random.default_rng([SEED, 3, ci_])
    for _ in range(BP): w = permute(rng); D = Dvec(w); nul.append(float((D[tpa[m]] * D[tpb[m]]).sum()))
    nul = np.array(nul); r['perm_null_both_dead'] = dict(null_mean=round(float(nul.mean()), 2), null_95=ci(nul), p_ge=round(float((nul >= A).mean()), 4))
    gdays = sorted({gdate(gl[i]) for i in okg}); r.update(date_min=gdays[0], date_max=gdays[-1], n_days=len(gdays)); r['label'] = lab(r, len(okg), len(gdays))
    tick[c] = r
out['ticket_pair_live'] = tick
# per game table
per = []
for g in sorted(games):
    ts = [k for k in T if any(info[l['ticker']]['game'] == g for l in T[k]['legs'])]
    died = [k for k in ts if any(info[l['ticker']]['game'] == g and WON[l['ticker']] == 0 for l in T[k]['legs'])]
    ls = sorted(games[g]); sett = [t for t in ls if WON[t] is not None]
    per.append(dict(game=g, n_tickets=len(ts), n_died_on_game=len(died), legs=len(ls), settled=len(sett), won=int(sum(WON[t] for t in sett)), exp_won_at_ask=round(float(sum(ASK[t] for t in sett)), 2), fully_settled=g in full))
out['per_game'] = per
# ---------------- (3) ticket counts
cnt = dict(by_day=collections.defaultdict(lambda: collections.Counter()))
ex = collections.Counter(); dead = 0; dead_pair = 0; dead_multi = 0; exp_dead = 0.0; stat = collections.Counter()
for k, r in T.items():
    day = (r.get('ts_pt') or r.get('placed_at'))[:10]; ls = r['legs']; byg = collections.defaultdict(list)
    for l in ls: byg[info[l['ticker']]['game']].append(l['ticker'])
    rels = collections.Counter(); in_pair = set()
    for g, lt in byg.items():
        for a, b in itertools.combinations(lt, 2):
            c, s = rel(info[a], info[b]); rels[c] += 1
            if c in ('nested', 'related'): in_pair |= {a, b}
    stt = [(l['ticker'], WON[l['ticker']]) for l in ls if WON[l['ticker']] is not None]; lost = [t for t, w in stt if w == 0]
    dead_t = len(lost) > 0
    ex['tickets'] += 1; ex['any_2plus_same_game'] += int(any(len(v) >= 2 for v in byg.values())); ex['nested_pair'] += int(rels['nested'] > 0); ex['related_pair'] += int(rels['related'] > 0); ex['nested_or_related'] += int(rels['nested'] + rels['related'] > 0)
    cnt['by_day'][day]['tickets'] += 1; cnt['by_day'][day]['nested_or_related'] += int(rels['nested'] + rels['related'] > 0); cnt['by_day'][day]['dead'] += int(dead_t)
    if stt: exp_dead += 1 - float(np.prod([ASK[t] for t, w in stt]))
    if dead_t:
        dead += 1; stat['dead'] += 1; dead_pair += int(any(t in in_pair for t in lost)); lg = collections.Counter(info[t]['game'] for t in lost); dead_multi += int(max(lg.values()) >= 2)
        stat['dead_with_nested_or_related_pair_somewhere'] += int(rels['nested'] + rels['related'] > 0)
    elif len(stt) == len(ls): stat['alive_all_settled'] += 1
    else: stat['pending'] += 1
out['ticket_counts'] = dict(n_tickets=ex['tickets'], with_2plus_legs_same_game=ex['any_2plus_same_game'], with_nested_pair=ex['nested_pair'], with_related_pair=ex['related_pair'], with_nested_or_related_pair=ex['nested_or_related'],
    by_day={d: dict(v) for d, v in cnt['by_day'].items()}, dead=dead, dead_lost_leg_in_nested_or_related_pair=dead_pair, dead_lost_2plus_legs_one_game=dead_multi, dead_with_nested_or_related_pair_somewhere=stat['dead_with_nested_or_related_pair_somewhere'],
    alive_all_settled=stat['alive_all_settled'], pending=stat['pending'], expected_dead_at_asks=round(exp_dead, 2))
# ---------------- (2b) CBB historical
sc = pd.read_parquet(f'{R}/research/cbb_track_2026-11-30/data/scored_contracts.parquet')
sc['spr'] = sc.ask - sc.bid; sc = sc[(sc.bid > 0) & (sc.ask < 1) & (sc.bid <= sc.ask) & sc.y.isin([0, 1]) & (sc.spr <= 0.05)].copy()
sc['start'] = pd.to_datetime(sc.start_utc, utc=True); sc['day'] = sc.start.dt.tz_convert('America/Los_Angeles').dt.strftime('%Y-%m-%d')
sc = sc[(sc.phase == 'replay_2026') & (sc.day >= '2026-11-01') & (sc.day <= '2026-11-27')]
L = []
for r in sc.itertuples():
    for sd, a, y in (('yes', float(r.ask), int(r.y)), ('no', float(1 - r.bid), int(1 - r.y))):
        if a >= .80: L.append(dict(ticker=r.ticker, game=str(r.game_id), day=r.day, side=sd, a=a, y=y))
L = pd.DataFrame(L); inf = {}
for t in L.ticker.unique():
    try: inf[t] = parse(t)
    except Exception: inf[t] = None
L = L[L.ticker.map(lambda t: inf[t] is not None)].copy(); L['b'] = np.digitize(L.a, [.80, .85, .90, .95, 1.01]); L['ser'] = L.ticker.str.split('-').str[0]
cell = L.groupby(['ser', 'side', 'b']); N = cell.y.size(); S = cell.y.sum(); Ng = L.groupby(['ser', 'side', 'b', 'game']).y.size(); Sg = L.groupby(['ser', 'side', 'b', 'game']).y.sum()
hh = []
for s_, sd_, b_, g_ in zip(L.ser, L.side, L.b, L.game):
    n = N[(s_, sd_, b_)] - Ng[(s_, sd_, b_, g_)]; s = S[(s_, sd_, b_)] - Sg[(s_, sd_, b_, g_)]; hh.append(s / n if n > 0 else np.nan)
L['h'] = hh; L = L.sort_values(['game', 'ticker', 'side']).reset_index(drop=True)
HP = {c: [] for c in CLS}   # per class: (game, J, A, H, strictA, nested)
for g, dg in L.groupby('game', sort=True):
    rr = dg.to_dict('records')
    for a, b in itertools.combinations(rr, 2):
        if a['ticker'] == b['ticker']: continue
        c, s = rel(dict(inf[a['ticker']], side=a['side']), dict(inf[b['ticker']], side=b['side']))
        HP[c].append((g, a['y'] * b['y'], a['a'] * b['a'], a['h'] * b['h'], [a['a'], b['a']][s] if s is not None else np.nan, int(a['y'] * b['y']), (1 if [a['y'], b['y']][s] == 1 else 0) if s is not None else None, a['day']))
def hist(c, lo, hi, seed):
    d = pd.DataFrame(HP[c], columns=['g', 'J', 'A', 'H', 'As', 'jj', 'strict_hit', 'day']); d = d[(d.day >= lo) & (d.day <= hi)]
    if len(d) == 0: return dict(n_pairs=0)
    gm = d.groupby('g').agg(J=('J', 'mean'), A=('A', 'mean'), H=('H', 'mean'), As=('As', 'mean'), n=('J', 'size')); gm = gm.dropna(subset=['H']); n = len(gm)
    rng = np.random.default_rng([SEED, 9, seed]); i = rng.integers(0, n, (B, n)); sj = gm.J.values[i].sum(1)
    days = sorted(d.day.unique())
    r = dict(n_pairs=int(len(d)), n_games=int(n), R_a=round(float(gm.J.sum() / gm.A.sum()), 3), ci=ci(sj / gm.A.values[i].sum(1)), R_h=round(float(gm.J.sum() / gm.H.sum()), 3), R_h_ci=ci(sj / gm.H.values[i].sum(1)),
             joint=round(float(gm.J.mean()), 4), prod_ask=round(float(gm.A.mean()), 4), date_min=days[0], date_max=days[-1], n_days=len(days))
    if c == 'nested':
        r['mean_ask_strict'] = round(float(gm.As.mean()), 4); r['understatement_factor_ask_strict_over_product'] = round(float(gm.As.mean() / gm.A.mean()), 3); r['obs_joint_equals_strict_hit_rate'] = [round(float(d.J.mean()), 4), round(float(d.strict_hit.mean()), 4)]
    r['label'] = lab(r, n, len(days)); return r
out['cbb_historical'] = {c: {w: hist(c, lo, hi, k) for k, (w, (lo, hi)) in enumerate({'primary': ('2026-11-01', '2026-11-27'), 'early': ('2026-11-01', '2026-11-13'), 'late': ('2026-11-14', '2026-11-27')}.items())} for c in CLS}
out['cbb_historical_meta'] = dict(n_legs=int(len(L)), n_games=int(L.game.nunique()), by_series=L.ser.value_counts().to_dict(), by_side=L.side.value_counts().to_dict())

# ---------------- tonight's examples
exg = {}
for g in ('26DEC03JMUELON', '26DEC03SDAKUNF', '26DEC03BINGLMC'):
    legs = sorted(games[g]); L_ = [dict(ticker=t, side=side_of[t], ask=round(ASK[t], 3), won=WON[t]) for t in legs]
    np_ = []
    for a_, b_ in itertools.combinations(legs, 2):
        c, st_ = rel(info[a_], info[b_])
        if c == 'nested':
            sa = ASK[[a_, b_][st_]]; np_.append(dict(a=a_.split('-', 2)[2], b=b_.split('-', 2)[2], side=side_of[a_], ask_a=round(ASK[a_], 3), ask_b=round(ASK[b_], 3), product=round(ASK[a_] * ASK[b_], 3), true_joint_at_ask_strict=round(sa, 3), understatement=round(sa / (ASK[a_] * ASK[b_]), 3), both_won=int(WON[a_] * WON[b_]), strict_won=WON[[a_, b_][st_]]))
    tps = [x for x in TP if x[0] == g]; ii = [i for i, x in enumerate(TP) if x[0] == g]
    exg[g] = dict(legs=L_, nested_leg_pairs=np_, ticket_pairs_by_class={c: dict(n=int(sum(1 for x in tps if x[3] == c)), both_dead=float(sum(both0[i] for i in ii if TP[i][3] == c)), exp_both_dead=round(float(sum(Eb[i] for i in ii if TP[i][3] == c)), 2)) for c in CLS},
                  tickets_on_game=sum(1 for k in T if any(info[l['ticker']]['game'] == g for l in T[k]['legs'])), tickets_dead_on_game=[p_ for p_ in per if p_['game'] == g][0]['n_died_on_game'], product_all_ticket_legs_survive_exp=None)
out['tonight_examples'] = exg
json.dump(out, open(f'{SD}/exp173_samegame_diffleg_dependence_results.json', 'w'), indent=1, default=str)
print('done')
