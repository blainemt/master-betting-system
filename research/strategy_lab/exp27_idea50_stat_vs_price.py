"""Exp 27 = IDEA-50 (Strategy Lab Cycle 19, Nov 29 2026 ~22:30 PT). PAPER / RESEARCH ONLY. No network.

QUESTION. The 9:20 PM PT standing-order lesson says uncalibrated NBA player-prop YES floors sink big stacks
and to favor modeled alt game lines "until leg-level tests show a type hits above Kalshi price".
Is the observed under-performance about the STAT (e.g. rebounds) or about the PRICE (ask band)?

FROZEN DESIGN (written before any band x stat cell was computed; not retuned afterwards)
- Universe A: research/strategy_lab/real_legs_graded.json rows with sport=='nba', live is False, side=='yes',
  date != '2026-11-29', ask present (0<ask<1), hit in {0,1}.
  PRIMARY = unique (ticker,side), first occurrence in file order (conflicting hits flagged).
  SECONDARY = all rows. Per-src tables dedupe within src.
- Universe B: the 82 non-DNP legs of the frozen IDEA-44 CSV (one night, 10 games). Never pooled with A.
- stat from series: KXNBAREB->REB, KXNBAPTS->PTS, KXNBAAST->AST, KXNBA3PT->3PT, KXNBAPRA->PRA, else OTHER.
  line = integer after the last '-' of the ticker (N means N+).
- Ask bands: LT80 = ask < 0.80; B80_90 = 0.80 <= ask < 0.90; GE90 = ask >= 0.90.
- floor (pre-written): PTS line<=10, REB line<=4, AST line<=4, 3PT line<=2. All rungs are shown too.
- Metric: mean(hit - ask) in pts. 95% CI from a game-date cluster bootstrap (A) / game cluster (B),
  2000 draws, seed 27, percentiles 2.5/97.5 (numpy 'linear'). Report n, hits, mean ask, n_clusters.
  Difference CIs resample clusters once and difference the two group means on the same draw
  (draws where a group is empty are dropped and counted).
- Splits: src in {rules_eval_hist, real_bets, rules_eval_final, other} AND pooled (pooled labelled as mixed).
DECISION RULE (frozen):
- PRICE supported for a stat if pooled-unique (LT80 minus GE90) diff CI is entirely < 0 AND the sign is the
  same in every src with n>=15 in both bands.
- STAT supported if, inside the SAME band, REB minus each of PTS/AST/3PT (and REB minus the three pooled)
  has a CI entirely < 0 in pooled-unique AND the sign holds in every src with n>=15 per cell.
- If neither: "not identified". Any CI excluding 0 here is in-sample on selected legs => a lead, not a builder rule.
- Anything beyond the above cells is labelled EXPLORATORY.
Also: Exp 26 independent re-verify, Exp 25 spot-check, lesson factual check from settlement notes, IDEA-49 spot-check,
waiting-item status from disk.
"""
import json, csv, os, re, glob, hashlib, math, random, collections
import numpy as np
H = os.path.dirname(os.path.abspath(__file__)); R = os.path.join(H, '..', '..')
OUT = {}
STATS = {'KXNBAREB': 'REB', 'KXNBAPTS': 'PTS', 'KXNBAAST': 'AST', 'KXNBA3PT': '3PT', 'KXNBAPRA': 'PRA'}
FLOOR = {'PTS': 10, 'REB': 4, 'AST': 4, '3PT': 2}
def stat_of(t): return STATS.get(t.split('-')[0], 'OTHER')
def line_of(t):
    try: return int(t.split('-')[-1])
    except: return None
def band(a): return 'LT80' if a < 0.80 else ('B80_90' if a < 0.90 else 'GE90')
def is_floor(l): return l['stat'] in FLOOR and l['line'] is not None and l['line'] <= FLOOR[l['stat']]
def pct(v, q): return float(np.percentile(np.array(v), q))
def mean(x): return sum(x) / len(x)
def hm(ls): return mean([l['y'] - l['a'] for l in ls])
def cluster_boot(ls, key, seed, draws=2000, f=hm):
    if not ls: return None
    rng = random.Random(seed); cs = sorted(set(l[key] for l in ls)); by = collections.defaultdict(list)
    for l in ls: by[l[key]].append(l)
    v = []
    for _ in range(draws):
        s = [x for c in rng.choices(cs, k=len(cs)) for x in by[c]]
        v.append(f(s))
    return [round(100 * pct(v, 2.5), 2), round(100 * pct(v, 97.5), 2)]
def diff_boot(g1, g2, key, seed=27, draws=2000):
    if not g1 or not g2: return None
    rng = random.Random(seed); allc = sorted(set(l[key] for l in g1 + g2))
    b1 = collections.defaultdict(list); b2 = collections.defaultdict(list)
    for l in g1: b1[l[key]].append(l)
    for l in g2: b2[l[key]].append(l)
    v = []; drop = 0
    for _ in range(draws):
        cs = rng.choices(allc, k=len(allc)); s1 = [x for c in cs for x in b1[c]]; s2 = [x for c in cs for x in b2[c]]
        if not s1 or not s2: drop += 1; continue
        v.append(hm(s1) - hm(s2))
    return dict(diff=round(100 * (hm(g1) - hm(g2)), 2), ci=[round(100 * pct(v, 2.5), 2), round(100 * pct(v, 97.5), 2)], dropped=drop)
def cell(ls, key, seed=27):
    if not ls: return dict(n=0)
    return dict(n=len(ls), hits=sum(l['y'] for l in ls), mean_ask=round(mean([l['a'] for l in ls]), 4),
                hit_minus_ask_pts=round(100 * hm(ls), 2), ci=cluster_boot(ls, key, seed), n_clusters=len(set(l[key] for l in ls)))

# ---------------- V1: Exp 26 / IDEA-44 independent re-verify ----------------
CSV = os.path.join(R, 'research/ideas/PREREG_NBA750x_LEGS_2026-11-29_legs.csv')
raw = open(CSV, 'rb').read(); rows = list(csv.DictReader(open(CSV)))
res = json.load(open(os.path.join(H, 'exp25_cache/idea44_results_raw.json')))
B = []; dnp = []
for r in rows:
    q = res[r['ticker']]
    if q['result'] not in ('yes', 'no'): dnp.append(dict(t=r['ticker'], result=q['result'], ev=q.get('expiration_value'), group=r['group'])); continue
    B.append(dict(t=r['ticker'], g=r['game'], grp=r['group'], a=float(r['live_ask']), p=float(r['model_p']),
                  y=int(q['result'] == 'yes'), stat=stat_of(r['ticker']), line=line_of(r['ticker'])))
def s1(ls):
    A_ = [l for l in ls if l['grp'] == 'model_ge_ask']; B_ = [l for l in ls if l['grp'] == 'model_lt_ask']
    return hm(A_) - hm(B_) if A_ and B_ else float('nan')
def boot_conv(ls, f, seed, draws):
    rng = random.Random(seed); gs = sorted(set(l['g'] for l in ls)); by = {g: [l for l in ls if l['g'] == g] for g in gs}; v = []
    for _ in range(draws):
        s = [x for g in rng.choices(gs, k=len(gs)) for x in by[g]]; q = f(s)
        if q == q: v.append(q)
    vs = sorted(v)
    return dict(numpy_linear=[round(100 * pct(v, 2.5), 2), round(100 * pct(v, 97.5), 2)],
                exp26_index=[round(100 * vs[int(.025 * len(vs))], 2), round(100 * vs[int(.975 * len(vs)) - 1], 2)], kept=len(v))
grp_csv = collections.Counter(r['group'] for r in rows)
V1 = dict(sha1=hashlib.sha1(raw).hexdigest(), lines=raw.count(b'\n'), legs=len(rows), csv_groups=dict(grp_csv), excluded=dnp,
          n=len(B), hits=sum(l['y'] for l in B), mean_ask=round(mean([l['a'] for l in B]), 4), P1_pts=round(100 * hm(B), 2),
          P1_ci_seed1_2000=boot_conv(B, hm, 1, 2000), P1_ci_seed26_4000=boot_conv(B, hm, 26, 4000),
          S1_pts=round(100 * s1(B), 2), S1_ci_seed1_2000=boot_conv(B, s1, 1, 2000))
for gname in ('model_ge_ask', 'model_lt_ask'):
    g = [l for l in B if l['grp'] == gname]
    V1[gname] = dict(n=len(g), hits=sum(l['y'] for l in g), mean_ask=round(mean([l['a'] for l in g]), 4), pts=round(100 * hm(g), 2), ci=boot_conv(g, hm, 1, 2000))
csv_ask = {r['ticker']: float(r['live_ask']) for r in rows}
tk = {}
for f in sorted(glob.glob(os.path.join(R, 'data/real_bets/kalshi_nov29_NBA750x_*.json'))):
    d = json.load(open(f)); m = []; h = 0; dn = []; E = 0; E_ex = 0
    for lg in d['legs']:
        t = lg['ticker']; v = res[t]['result']; E += 1 - csv_ask[t]
        if v == 'no': m.append(f"{lg['leg']} {lg['line']} {stat_of(t)} (ask {lg['live_ask']}, stat {res[t].get('expiration_value')})")
        elif v == 'yes': h += 1
        else: dn.append(lg['leg'])
        if v in ('yes', 'no'): E_ex += 1 - csv_ask[t]
    tk[os.path.basename(f).split('_')[3]] = dict(legs=len(d['legs']), missed=len(m), hit=h, dnp=dn, misses=m,
        E_misses_csv_asks_all=round(E, 2), E_misses_csv_asks_ex_dnp=round(E_ex, 2),
        floor_misses=sum(1 for lg in d['legs'] if res[lg['ticker']]['result'] == 'no' and is_floor(dict(stat=stat_of(lg['ticker']), line=line_of(lg['ticker'])))))
V1['S2_tickets'] = tk
OUT['V1_exp26_reverify'] = V1

# ---------------- V2: Exp 25 spot-check (JSON vs log; internal consistency) ----------------
e25 = json.load(open(os.path.join(H, 'exp25_scout46_results.json')))
rw = e25['rows']; cnt = collections.Counter(r['sp'] for r in rw)
tr = [r for r in rw if r['gd'] <= '2026-11-17']; te = [r for r in rw if r['gd'] > '2026-11-17']
V2 = dict(rows=len(rw), by_sport=dict(cnt), train_rows=len(tr), test_rows=len(te), date_min=min(r['gd'] for r in rw), date_max=max(r['gd'] for r in rw),
          res_n=dict(ALL_all=e25['res']['ALL_all']['n'], ALL_train=e25['res']['ALL_train']['n'], ALL_test=e25['res']['ALL_test']['n']),
          late_vs_early_train=[e25['res']['ALL_train']['slope_r_on_m'], e25['res']['ALL_train']['slope_r_on_m_ci']],
          late_vs_early_test=[e25['res']['ALL_test']['slope_r_on_m'], e25['res']['ALL_test']['slope_r_on_m_ci']],
          fade=dict(train=[e25['res']['ALL_train']['fade_n'], e25['res']['ALL_train']['fade_pnl'], e25['res']['ALL_train']['fade_pnl_ci']],
                    test=[e25['res']['ALL_test']['fade_n'], e25['res']['ALL_test']['fade_pnl'], e25['res']['ALL_test']['fade_pnl_ci']]),
          brier_all=[e25['res']['ALL_all']['brier_gain_close'], e25['res']['ALL_all']['brier_gain_close_ci']],
          y_minus_p1_on_early=dict(NHL_all=[e25['res']['NHL_all']['slope_ex_on_m'], e25['res']['NHL_all']['slope_ex_on_m_ci']],
                                   NHL_test=[e25['res']['NHL_test']['slope_ex_on_m'], e25['res']['NHL_test']['slope_ex_on_m_ci']],
                                   ALL_all=[e25['res']['ALL_all']['slope_ex_on_m'], e25['res']['ALL_all']['slope_ex_on_m_ci']]))
# recompute fade n from rows (|p1-p0|>=0.05) as an internal-consistency check
V2['fade_n_recomputed'] = dict(train=sum(1 for r in tr if abs(r['p1'] - r['p0']) >= 0.05 - 1e-9), test=sum(1 for r in te if abs(r['p1'] - r['p0']) >= 0.05 - 1e-9))
def fade_list(rs, tol):
    fp = []
    for r in rs:
        mv = r['p1'] - r['p0']
        if abs(mv) < 0.05 - tol: continue
        if mv > 0: a = 1 - r['b1']; ys = 1 - r['y']
        else: a = r['a1']; ys = r['y']
        fp.append(dict(d=r['gd'], v=ys - a - 0.07 * a * (1 - a)))
    return fp
def fboot(fp, seed=1):
    rng = random.Random(seed); ds = sorted(set(x['d'] for x in fp)); by = collections.defaultdict(list); v = []
    for x in fp: by[x['d']].append(x['v'])
    for _ in range(2000):
        s_ = [y for d in rng.choices(ds, k=len(ds)) for y in by[d]]; v.append(sum(s_) / len(s_))
    return [round(pct(v, 2.5), 4), round(pct(v, 97.5), 4)]
V2['fade_float_boundary'] = {}
for tol in (0.0, 1e-9):
    for nm, rs in (('train', tr), ('test', te)):
        fp = fade_list(rs, tol)
        V2['fade_float_boundary'][f"tol{tol}|{nm}"] = dict(n=len(fp), pnl=round(sum(x['v'] for x in fp) / len(fp), 4), ci_date_seed1=fboot(fp))
OUT['V2_exp25_spotcheck'] = V2

# ---------------- Exp 27 Universe A ----------------
G = json.load(open(os.path.join(H, 'real_legs_graded.json')))
A_all = []
for i, x in enumerate(G):
    if x.get('sport') != 'nba' or x.get('live') is not False or str(x.get('side')).lower() != 'yes': continue
    if x.get('date') == '2026-11-29': continue
    a = x.get('ask'); y = x.get('hit')
    if a is None or not (0 < a < 1) or y not in (0, 1): continue
    src = x['src'] if x['src'] in ('rules_eval_hist', 'real_bets', 'rules_eval_final') else 'other'
    A_all.append(dict(i=i, t=x['ticker'], d=x['date'], a=float(a), y=int(y), src=src, stat=stat_of(x['ticker']), line=line_of(x['ticker'])))
def dedupe(ls):
    seen = {}; conf = 0
    for l in ls:
        k = l['t']
        if k in seen:
            if seen[k]['y'] != l['y']: conf += 1
            continue
        seen[k] = l
    return list(seen.values()), conf
A_u, A_conf = dedupe(A_all)
OUT['A_universe'] = dict(all_rows=len(A_all), unique=len(A_u), hit_conflicts=A_conf, dates=len(set(l['d'] for l in A_all)),
                         date_range=[min(l['d'] for l in A_all), max(l['d'] for l in A_all)],
                         src_rows=dict(collections.Counter(l['src'] for l in A_all)), src_unique_first=dict(collections.Counter(l['src'] for l in A_u)),
                         stat_unique=dict(collections.Counter(l['stat'] for l in A_u)), band_unique=dict(collections.Counter(band(l['a']) for l in A_u)))
SRCS = ['rules_eval_hist', 'real_bets', 'rules_eval_final', 'other']
def sub(ls, src):
    if src == 'POOLED': return ls
    return dedupe([l for l in ls if l['src'] == src])[0] if ls is A_u else [l for l in ls if l['src'] == src]
def table(base_u, base_all):
    T = {}
    for view, base in (('unique', base_u), ('all_rows', base_all)):
        for src in ['POOLED'] + SRCS:
            ls = base if src == 'POOLED' else ([l for l in base_all if l['src'] == src] if view == 'all_rows' else dedupe([l for l in base_all if l['src'] == src])[0])
            for st in ['REB', 'PTS', 'AST', '3PT', 'PRA', 'OTHER', 'ANY']:
                for bd in ['LT80', 'B80_90', 'GE90', 'ALL']:
                    c = [l for l in ls if (st == 'ANY' or l['stat'] == st) and (bd == 'ALL' or band(l['a']) == bd)]
                    if c: T[f"{view}|{src}|{st}|{bd}"] = cell(c, 'd')
    return T
OUT['A_table_stat_band_src'] = table(A_u, A_all)
# floor vs all rungs (same stat, same band), unique pooled and per src
FT = {}
for view, base in (('unique', A_u), ('all_rows', A_all)):
    for src in ['POOLED'] + SRCS:
        ls = base if src == 'POOLED' else [l for l in base if l['src'] == src]
        for st in ['REB', 'PTS', 'AST', '3PT']:
            for bd in ['LT80', 'B80_90', 'GE90', 'ALL']:
                c = [l for l in ls if l['stat'] == st and (bd == 'ALL' or band(l['a']) == bd)]
                fl = [l for l in c if is_floor(l)]; nf = [l for l in c if not is_floor(l)]
                if fl: FT[f"{view}|{src}|{st}|{bd}|floor"] = cell(fl, 'd')
                if nf: FT[f"{view}|{src}|{st}|{bd}|above_floor"] = cell(nf, 'd')
OUT['A_floor_vs_above'] = FT
# rung tables (all rungs of each stat, by band), unique pooled
RT = {}
for st in ['REB', 'PTS', 'AST', '3PT']:
    for bd in ['LT80', 'B80_90', 'GE90']:
        c = [l for l in A_u if l['stat'] == st and band(l['a']) == bd]
        for ln in sorted(set(l['line'] for l in c if l['line'] is not None)):
            cc = [l for l in c if l['line'] == ln]
            RT[f"{st}|{bd}|{ln}+"] = dict(n=len(cc), hits=sum(l['y'] for l in cc), mean_ask=round(mean([l['a'] for l in cc]), 4), pts=round(100 * hm(cc), 2))
OUT['A_rungs_unique_pooled'] = RT
# hypothesis tests per frozen rule
HYP = dict(price={}, stat={})
for st in ['REB', 'PTS', 'AST', '3PT']:
    rec = {}
    for src in ['POOLED'] + SRCS:
        ls = A_u if src == 'POOLED' else dedupe([l for l in A_all if l['src'] == src])[0]
        lo = [l for l in ls if l['stat'] == st and band(l['a']) == 'LT80']; hi = [l for l in ls if l['stat'] == st and band(l['a']) == 'GE90']
        rec[src] = dict(n_lt80=len(lo), n_ge90=len(hi), **(diff_boot(lo, hi, 'd') or {}))
    pooled = rec['POOLED']; ok = 'ci' in pooled and pooled['ci'][1] < 0
    signs = [rec[s]['diff'] < 0 for s in SRCS if rec[s]['n_lt80'] >= 15 and rec[s]['n_ge90'] >= 15 and 'diff' in rec[s]]
    rec['verdict_supported'] = bool(ok and all(signs)); HYP['price'][st] = rec
for bd in ['LT80', 'B80_90', 'GE90']:
    for other in ['PTS', 'AST', '3PT', 'PTS+AST+3PT']:
        rec = {}
        for src in ['POOLED'] + SRCS:
            ls = A_u if src == 'POOLED' else dedupe([l for l in A_all if l['src'] == src])[0]
            reb = [l for l in ls if l['stat'] == 'REB' and band(l['a']) == bd]
            oth = [l for l in ls if (l['stat'] in other.split('+')) and band(l['a']) == bd]
            rec[src] = dict(n_reb=len(reb), n_other=len(oth), **(diff_boot(reb, oth, 'd') or {}))
        pooled = rec['POOLED']; ok = 'ci' in pooled and pooled['ci'][1] < 0
        signs = [rec[s]['diff'] < 0 for s in SRCS if rec[s]['n_reb'] >= 15 and rec[s]['n_other'] >= 15 and 'diff' in rec[s]]
        rec['verdict_supported'] = bool(ok and all(signs)); HYP['stat'][f"{bd}|REB_minus_{other}"] = rec
OUT['A_hypotheses'] = HYP

# ---------------- Ideas' specific claims (seed 1, 2000, date cluster; both views) ----------------
def claim(name, filt):
    o = {}
    for view, base in (('unique', A_u), ('all_rows', A_all)):
        c = [l for l in base if filt(l)]
        if c: o[view] = dict(n=len(c), hits=sum(l['y'] for l in c), mean_ask=round(mean([l['a'] for l in c]), 4), pts=round(100 * hm(c), 2),
                             ci_seed1=cluster_boot(c, 'd', 1), n_dates=len(set(l['d'] for l in c)),
                             src=dict(collections.Counter(l['src'] for l in c)))
    return o
C = {}
C['REB_line_le4'] = claim('', lambda l: l['stat'] == 'REB' and l['line'] is not None and l['line'] <= 4)
C['REB_line_le4_ask_lt80'] = claim('', lambda l: l['stat'] == 'REB' and l['line'] is not None and l['line'] <= 4 and l['a'] < 0.80)
for s in SRCS[:3]:
    C[f'REB_line_le4_ask_lt80|{s}'] = claim('', lambda l, s=s: l['stat'] == 'REB' and l['line'] is not None and l['line'] <= 4 and l['a'] < 0.80 and l['src'] == s)
C['REB_line_eq2'] = claim('', lambda l: l['stat'] == 'REB' and l['line'] == 2)
OUT['A_ideas_claims'] = C

# ---------------- Universe B: Nov 29 frozen 82 ----------------
UB = {}
for st in ['REB', 'PTS', 'AST', '3PT', 'ANY']:
    c = [l for l in B if st == 'ANY' or l['stat'] == st]
    UB[f"{st}|ALL"] = cell(c, 'g')
    for ln in sorted(set(l['line'] for l in c)) if st != 'ANY' else []:
        cc = [l for l in c if l['line'] == ln]; UB[f"{st}|{ln}+"] = cell(cc, 'g')
    for bd in ['LT80', 'B80_90', 'GE90']:
        cc = [l for l in c if band(l['a']) == bd]
        if cc: UB[f"{st}|band {bd}"] = cell(cc, 'g')
    fl = [l for l in c if is_floor(l)]; nf = [l for l in c if not is_floor(l)]
    if fl: UB[f"{st}|floor"] = cell(fl, 'g')
    if nf: UB[f"{st}|above_floor"] = cell(nf, 'g')
UB['PTS_misses'] = [(l['t'], l['a']) for l in B if l['stat'] == 'PTS' and l['y'] == 0]
UB['PTS_ge5_le10'] = cell([l for l in B if l['stat'] == 'PTS' and l['line'] in (5, 10)], 'g')
UB['REB_minus_PTS_AST_3PT_diff'] = diff_boot([l for l in B if l['stat'] == 'REB'], [l for l in B if l['stat'] in ('PTS', 'AST', '3PT')], 'g')
OUT['B_nov29_frozen82'] = UB

# ---------------- Lesson factual check: Nov 29 tickets >=250x all-in, first (killing) miss from settlement notes ----------------
comb = [json.loads(l) for l in open(os.path.join(R, 'data/real_kalshi_combos.jsonl'))]
notes = {}
for r in comb:
    if r.get('won') is False and r.get('ref_id', '').find('nov29') >= 0: notes[r['ref_id']] = r.get('note', '')
TICK = [  # (ref_id, all-in mult from placement row, first official miss text expected in note, sport, side, stat, line)
 ('kalshi_nov29_NFL1000x_T1_43leg_YKWL4GDTH', 934.57, 'Malachi Fields 1+ touchdowns', 'NFL', 'NO', 'ATD', 1),
 ('kalshi_nov29_NFL1000x_T2_29leg_IUBQ27NXM', 1168.19, 'Adonai Mitchell 1+ touchdowns', 'NFL', 'NO', 'ATD', 1),
 ('kalshi_nov29_NFL1000x_T3_37leg_IWPDAUQ2R', 934.57, 'Adonai Mitchell 1+ touchdowns', 'NFL', 'NO', 'ATD', 1),
 ('kalshi_nov29_NFL1000x_T4_34leg_O3EEEF5ED', 934.57, 'Myles Price 1+ touchdowns', 'NFL', 'NO', 'ATD', 1),
 ('kalshi_nov29_NBA750x_T1_27leg_5AOAI5H44', 445.08, 'Jaylon Tyson 1+ threes', 'NBA', 'YES', '3PT', 1),
 ('kalshi_nov29_NBA750x_T5_26leg_IL252Q3NP', 406.38, 'Jaylon Tyson 1+ threes', 'NBA', 'YES', '3PT', 1),
 ('kalshi_nov29_NBA750x_T2_24leg_Q4EMWO2IV', 424.83, 'Ty Jerome 2+ threes', 'NBA', 'YES', '3PT', 2),
 ('kalshi_nov29_NBA750x_T3_14leg_RNC7HEQYA', 467.34, 'Jalen Brunson 25+ points', 'NBA', 'YES', 'PTS', 25),
 ('kalshi_nov29_NBA750x_T4_25leg_P4V5EZTML', 389.46, 'Aaron Gordon 2+ assists', 'NBA', 'YES', 'AST', 2),
 ('kalshi_nov29_live500x_13leg_FHQDTPEJR', 718.94, 'Kimani Vidal 20+ rushing yards', 'NFL', 'YES', 'RSHYDS', 20),
 ('kalshi_nov29_live40plus_45leg_YNQOL6IAY', 1335.1, "De'Aaron Fox 2+ rebounds", 'NBA', 'YES', 'REB', 2),
 ('kalshi_nov29_today500x_80leg_VP3U2JXDK', 549.77, 'Jamal Murray 1+ threes', 'NBA', 'YES', '3PT', 1),
 ('kalshi_nov29_today250x_73leg_ME6K2CDXL', 252.64, 'Jamal Murray 1+ threes', 'NBA', 'YES', '3PT', 1),
 ('kalshi_nov29_today250x_B1_49leg_OT4EU24RG', 333.81, 'Darius Garland 2+ rebounds', 'NBA', 'YES', 'REB', 2),
 ('kalshi_nov29_today250x_B2_42leg_6YZ3ODCEJ', 161.19, 'Brandon Ingram 10+ points', 'NBA', 'YES', 'PTS', 10),
]
LT = []
for rid, mult, txt, sp, side, st, ln in TICK:
    n = notes.get(rid, ''); assert ('Miss: ' + txt) in n, (rid, txt)
    nba_floor = sp == 'NBA' and side == 'YES' and st in FLOOR and ln <= FLOOR[st]
    LT.append(dict(id=rid, allin_mult=mult, ge250=mult >= 250, first_miss=txt, sport=sp, side=side, nba_yes_prop_floor=nba_floor))
g250 = [x for x in LT if x['ge250']]
OUT['lesson_check'] = dict(tickets=LT, n_ge250=len(g250), n_first_miss_nba_yes_floor=sum(x['nba_yes_prop_floor'] for x in g250),
                           not_floor=[(x['id'], x['first_miss']) for x in g250 if not x['nba_yes_prop_floor']])
# B1/B2 latest status from notes (no grading)
OUT['B1_B2_notes'] = {k: notes[k] for k in ('kalshi_nov29_today250x_B1_49leg_OT4EU24RG', 'kalshi_nov29_today250x_B2_42leg_6YZ3ODCEJ')}

# ---------------- IDEA-49 spot-check (files only) ----------------
D = os.path.join(R, 'research/live_snipe/nov29_today250x_two')
rq = json.load(open(os.path.join(D, 'rfqs.json')))
b2 = {k: v for k, v in rq.items() if k.startswith('B2')}
b2_250 = {k: v for k, v in b2.items() if (v.get('allin_mult') or 0) >= 250}
best = max(b2_250.items(), key=lambda kv: kv[1].get('pct_of_posted') or 0) if b2_250 else None
pts = [(v['posted_mult'], v['quoted_mult']) for v in rq.values() if v.get('posted_mult') and v.get('quoted_mult')]
X = np.log([p for p, _ in pts]); Y = np.log([q for _, q in pts])
sl, ic = np.polyfit(X, Y, 1); thr = float((X @ Y) / (X @ X))
pl = {f: json.load(open(os.path.join(D, f))) for f in ('placed_B2n_mix380.json', 'placed_B1_s1300.json')}
def g(d, k): return d.get(k)
OUT['IDEA49'] = dict(n_rfqs=len(rq), n_B2=len(b2), n_B2_est_allin_ge250=len(b2_250),
    best_pct_among_ge250=(best[0], best[1].get('pct_of_posted'), best[1].get('allin_mult')) if best else None,
    B2_rows={k: dict(pct=v.get('pct_of_posted'), allin_mult=v.get('allin_mult'), posted=v.get('posted_mult'), quoted=v.get('quoted_mult'),
                     allin_over_posted=round(v['allin_mult'] / v['posted_mult'], 4) if v.get('allin_mult') and v.get('posted_mult') else None) for k, v in sorted(b2.items())},
    B2_pct_ge_0395=[k for k, v in b2.items() if (v.get('pct_of_posted') or 0) >= 0.395],
    ols_n=len(pts), ols_slope=round(float(sl), 4), ols_intercept=round(float(ic), 4), slope_through_origin=round(thr, 4),
    placed={f: {k: g(d, k) for k in ('tag', 'n_legs', 'posted_mult', 'quoted_mult', 'filled_allin_mult', 'filled_pct_of_posted', 'allin_pct_of_posted', 'stake_allin', 'contracts', 'fill_yes_price', 'pct_of_posted', 'allin_mult')} for f, d in pl.items()},
    minx_stored=any('MINX' in json.dumps(d) or 'minx' in json.dumps(d).lower() for d in pl.values()))


# ---------------- IDEA-28 scored exactly per research/ideas/PREREG_NFL_NO_LEGS_2026-11-29.md (all 141 finalized) ----------------
# Prereg does not fix seed/draws: game-cluster bootstrap, 2000 draws, seed 1 (same convention as the IDEA-44 prereg). Descriptive only.
KR = json.load(open(os.path.join(H, 'exp27_cache/kalshi_results_idea28_idea45.json')))['markets']
nrows = list(csv.DictReader(open(os.path.join(R, 'research/ideas/PREREG_NFL_NO_LEGS_2026-11-29_legs.csv'))))
NL = []; nvoid = []
for r in nrows:
    q = KR[r['ticker']]
    if q['status'] != 'finalized' or q['result'] not in ('yes', 'no'): nvoid.append((r['ticker'], q['status'], q['result'])); continue
    pm = float(r['paper_model_p']) if r['paper_model_p'] not in ('', None) else None
    NL.append(dict(t=r['ticker'], g=r['game'], series=r['series'], a=float(r['live_ask']), p=pm, y=int(q['result'] == 'no'), tickets=r['tickets']))
def c1(ls, seed=1): 
    return cell(ls, 'g', seed) if ls else dict(n=0)
I28 = dict(csv_sha1=hashlib.sha1(open(os.path.join(R, 'research/ideas/PREREG_NFL_NO_LEGS_2026-11-29_legs.csv'), 'rb').read()).hexdigest(), n_legs=len(nrows), n_scored=len(NL), void_or_unsettled=nvoid,
           Q1={sr: c1([l for l in NL if l['series'] == sr]) for sr in sorted(set(l['series'] for l in NL))})
I28['Q1']['POOLED'] = c1(NL)
yd = [l for l in NL if l['p'] is not None]
def brier(ls, k): return mean([(l[k] - l['y']) ** 2 for l in ls])
def ll(ls, k): return mean([-(l['y'] * math.log(min(max(l[k], 1e-6), 1 - 1e-6)) + (1 - l['y']) * math.log(1 - min(max(l[k], 1e-6), 1 - 1e-6))) for l in ls])
def dboot(ls, f, seed=1):
    rng = random.Random(seed); gs = sorted(set(l['g'] for l in ls)); by = collections.defaultdict(list); v = []
    for l in ls: by[l['g']].append(l)
    for _ in range(2000):
        ss = [x for g_ in rng.choices(gs, k=len(gs)) for x in by[g_]]; v.append(f(ss))
    return [round(pct(v, 2.5), 4), round(pct(v, 97.5), 4)]
I28['Q2_yard_legs_with_paper_model_p'] = dict(n=len(yd), n_games=len(set(l['g'] for l in yd)),
    brier_model=round(brier(yd, 'p'), 4), brier_ask=round(brier(yd, 'a'), 4), brier_model_minus_ask=round(brier(yd, 'p') - brier(yd, 'a'), 4),
    brier_diff_ci=dboot(yd, lambda ss: brier(ss, 'p') - brier(ss, 'a')),
    ll_model=round(ll(yd, 'p'), 4), ll_ask=round(ll(yd, 'a'), 4), ll_model_minus_ask=round(ll(yd, 'p') - ll(yd, 'a'), 4),
    ll_diff_ci=dboot(yd, lambda ss: ll(ss, 'p') - ll(ss, 'a')))
lo = [l for l in NL if l['a'] < 0.70]; hi = [l for l in NL if l['a'] >= 0.85]
I28['Q3_price_band'] = dict(ask_lt70=c1(lo), ask_ge85=c1(hi), lt70_minus_ge85=diff_boot(lo, hi, 'g', seed=1))
q4 = {}
for f in sorted(glob.glob(os.path.join(R, 'data/real_bets/kalshi_nov29_NFL1000x_T*_legs.json'))):
    d = json.load(open(f)); legs = d['legs'] if isinstance(d, dict) else d; m = h = o = 0
    for lg in legs:
        q = KR.get(lg['ticker'], {}); side = str(lg.get('side', 'no')).lower()
        if q.get('result') in ('yes', 'no'):
            if q['result'] == side: h += 1
            else: m += 1
        else: o += 1
    q4[os.path.basename(f).split('_')[3]] = dict(legs=len(legs), missed=m, hit=h, void_or_unsettled=o)
I28['Q4_tickets'] = q4
OUT['IDEA28_scored'] = I28

# ---------------- IDEA-45 test (1): 58 live legs, all finalized. Descriptive; split by ESPN state at entry as recorded (no thresholds) ----------------
LV = []
for f, tag in (('kalshi_nov29_live40plus_45leg_YNQOL6IAY.json', 'live45'), ('kalshi_nov29_live500x_13leg_FHQDTPEJR.json', 'live13')):
    for lg in json.load(open(os.path.join(R, 'data/real_bets', f)))['legs']:
        q = KR[lg['ticker']]; ic = lg.get('ingame_check') or ''
        m_ = re.search(r'\d{2}:\d{2}-08:00: (Halftime|\d+:\d+ - (\w+))', ic)
        state = 'Halftime' if (m_ and m_.group(1) == 'Halftime') else (('period ' + m_.group(2)) if m_ else 'unparsed')
        sport = 'NFL' if lg['market'].startswith('KXNFL') else 'NBA'
        LV.append(dict(t=lg['ticker'], g=lg['game'], tk=tag, sport=sport, state=state, a=float(lg['live_ask']), p=float(lg['model_p']),
                       res=q['result'], y=int(q['result'] == str(lg['side']).lower()) if q['result'] in ('yes', 'no') else None))
LVs = [l for l in LV if l['y'] is not None]
def lcell(ls):
    if not ls: return dict(n=0)
    o = cell(ls, 'g', 1); o['mean_model_p'] = round(mean([l['p'] for l in ls]), 4); o['hit_minus_model_pts'] = round(100 * mean([l['y'] - l['p'] for l in ls]), 2)
    o['hit_minus_model_ci'] = cluster_boot(ls, 'g', 1, f=lambda ss: mean([l['y'] - l['p'] for l in ss])); return o
I45 = dict(n_legs=len(LV), n_scored=len(LVs), unscored=[(l['t'], l['res']) for l in LV if l['y'] is None], ALL=lcell(LVs))
for key in ('tk', 'sport', 'state'):
    for v in sorted(set(l[key] for l in LVs)): I45[f'{key}={v}'] = lcell([l for l in LVs if l[key] == v])
for v in sorted(set((l['tk'], l['state']) for l in LVs)): I45[f'tk_state={v[0]}|{v[1]}'] = lcell([l for l in LVs if (l['tk'], l['state']) == v])
OUT['IDEA45_scored'] = I45

# ---------------- waiting items (disk only) ----------------
OUT['waiting'] = dict(
    live45_note=notes.get('kalshi_nov29_live40plus_45leg_YNQOL6IAY'),
    live13_note=notes.get('kalshi_nov29_live500x_13leg_FHQDTPEJR'),
    nov29_paper_leg_grades=sorted(os.path.basename(p) for p in glob.glob(os.path.join(R, 'data/paper_trial_2026-11-06_to_2026-12-05/days/2026-11-29/leg_grades*'))))
json.dump(OUT, open(os.path.join(H, 'exp27_idea50_results.json'), 'w'), indent=1, default=str)
print('ok')
