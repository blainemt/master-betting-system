#!/usr/bin/env python3
"""Exp 253/254/255 (Scout #252 follow-ups). Spec exp253_SPEC_scout252.md (hash-locked before any run). PAPER, read-only, public GETs only.
  python3 exp253_scout252.py prewarm | score | freeze --date D | fwd_score"""
import os, sys, json, math, hashlib, datetime, collections, re
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H); sys.dont_write_bytecode = True
import numpy as np, pandas as pd
from scipy.special import ndtr
import exp225_drift_dose as X
import exp239_nba_threes_tails as A9
import exp247_cbb_dog_shadow as S7
M, F = X.M, X.F
ROOT = S7.ROOT; PT = S7.PT; COMBOS = os.path.join(ROOT, 'data', 'real_kalshi_combos.jsonl'); CAP = os.path.join(ROOT, 'research', 'ncaab', 'capture')
FWD = os.path.join(H, 'exp253_forward'); FROZEN = os.path.join(FWD, 'frozen.jsonl'); FWD0 = '2026-12-10'
class Reg: n = 0
def gkey(t): p = t.split('-'); return p[1] if len(p) > 1 else t
def cdate(code): return datetime.datetime.strptime(code[:7], '%y%b%d').strftime('%Y-%m-%d')
def cl(S, label, f):
    Reg.n += 1
    if not S: return dict(label=label, n=0)
    g = [x['game'] for x in S]; dd = [x['legdate'] for x in S]; v = [f(x) for x in S]; m, cg = X.boot_mean(v, g); _, cd = X.boot_mean(v, dd)
    return dict(label=label, n=len(S), n_games=len(set(g)), date_min=min(dd), date_max=max(dd), n_days=len(set(dd)), flag='TOO SHORT (n_days<14)' if len(set(dd)) < 14 else 'ok',
                hit=round(float(np.mean([x['y'] for x in S])), 4), ask=round(float(np.mean([x['ask'] for x in S])), 4), value=X.pp(m), CI95_game=[X.pp(cg[0]), X.pp(cg[1])], CI95_date=[X.pp(cd[0]), X.pp(cd[1])])
EE = lambda x: X.e_leg(x['y'], x['ask']); HA = lambda x: x['y'] - x['ask']
def opg(S):
    best = {}
    for x in S:
        k = (x['game'], x['side']); h = hashlib.sha1(f"{x['ticker']}|{x['side']}".encode()).hexdigest()
        if k not in best or h < best[k][0]: best[k] = (h, x)
    return [v[1] for v in best.values()]
BANDS = [('.70-.80', .70, .80), ('.80-.90', .80, .90), ('.90-.97', .90, .9700001), ('all', .70, .9700001)]
def band(S, lo, hi): return [x for x in S if lo - 1e-9 <= x['ask'] < hi]
# ---- books
def games_df():
    g = pd.read_parquet(os.path.join(ROOT, 'data', 'cbb', 'games.parquet')); g = g[g.final == True].copy(); g['tot'] = g.home_score + g.away_score; g['start'] = pd.to_datetime(g.start_utc, utc=True); return g
def closing_tot():
    c = pd.read_parquet(os.path.join(ROOT, 'data', 'cbb', 'closing_lines.parquet')); return c.groupby('game_id').total.median().dropna()
def hist_params(g, ct):
    h = g[(g.season < 2027) & g.game_id.isin(ct.index)].copy(); h['res'] = h.tot - h.game_id.map(ct); h = h[h.start.dt.month.isin([11, 12])]
    return float(h.res.mean()), float(h.res.std()), h
def code_maps(g):
    m = {}
    for gid, a in json.load(open(os.path.join(CAP, 'event_game_map.json'))).items():
        m[gid] = ('recorder', int(a['game_id'])) if a.get('game_id') else None
        if m.get(gid) is None: m.pop(gid, None)
    for l in open(S7.LOG):
        if '"ncaab"' not in l or '"game_id"' not in l: continue
        try: r = json.loads(l)
        except Exception: continue
        if r.get('sport') == 'ncaab' and r.get('event') and r.get('game_id'):
            c = gkey(r['event']); m.setdefault(c, ('tracker', int(r['game_id'])))
    ab = {}
    for _, r in g.iterrows():
        d0 = pd.Timestamp(r.game_day)
        for off in (-1, 0, 1): ab.setdefault((d0 + pd.Timedelta(days=off)).strftime('%y%b%d').upper() + str(r.away_abbr) + str(r.home_abbr), set()).add(int(r.game_id))
    return m, ab
def gid_of(code, m, ab):
    if code in m: return m[code][1], m[code][0]
    s = ab.get(code.upper())
    if s and len(s) == 1: return next(iter(s)), 'abbr'
    return None, None
def attach_book(S, g, ct, mu, sd, m, ab):
    gi = g.set_index('game_id'); cnt = collections.Counter()
    for x in S:
        gid, src = gid_of(x['game'], m, ab); x['pbook'] = None
        if gid is None or gid not in ct.index or gid not in gi.index: cnt['unmapped_or_no_book'] += 1; continue
        K = x['strike']; py = 1 - float(ndtr((K - (float(ct[gid]) + mu)) / sd)); x['pbook'] = py if x['side'] == 'yes' else 1 - py
        x['close'] = float(ct[gid]); x['final_tot'] = float(gi.loc[gid, 'tot']); cnt[src] += 1
    return cnt
def netting(S, label):
    B = [x for x in S if x.get('pbook') is not None]; out = dict(mapped=len(B), of=len(S))
    if not B: return out
    out['raw_hit_minus_ask_pp'] = cl(B, f'{label} mapped hit-ask', HA); out['market_pbook_minus_ask_pp'] = cl(B, f'{label} mapped pbook-ask', lambda x: x['pbook'] - x['ask']); out['luck_hit_minus_pbook_pp'] = cl(B, f'{label} mapped hit-pbook', lambda x: x['y'] - x['pbook'])
    gm = {}
    for x in B: gm[x['game']] = (x['legdate'], x['final_tot'] - x['close'])
    byd = collections.defaultdict(list)
    for d, r in gm.values(): byd[d].append(r)
    out['game_resid_mean_pts'] = round(float(np.mean([r for _, r in gm.values()])), 2); out['game_resid_se_pts'] = round(float(np.std([r for _, r in gm.values()]) / math.sqrt(len(gm))), 2); out['n_games_resid'] = len(gm)
    out['resid_by_date'] = {d: [len(v), round(float(np.mean(v)), 2)] for d, v in sorted(byd.items())}
    return out
# ---- slices
def real_legs():
    legs = {}; nl = collections.Counter()
    for l in open(COMBOS):
        try: r = json.loads(l)
        except Exception: continue
        if not isinstance(r, dict) or not isinstance(r.get('legs'), list): continue
        if r.get('row_type') == 'leg_grades': nl['leg_grades_rows_skipped'] += 1; continue
        if r.get('event') is not None: continue
        for gg in r['legs']:
            if not isinstance(gg, dict) or gg.get('outcome') not in ('hit', 'miss') or gg.get('side_ask') is None: continue
            k = (gg.get('market_ticker'), gg.get('side'))
            if k not in legs: legs[k] = gg
    return legs, nl
def mk_leg(tk, side, ask, y, strike=None, bid=None, **kw):
    code = gkey(tk); d = dict(ticker=tk, side=side, ask=float(ask), y=float(y), game=code, legdate=cdate(code), strike=strike, bid=bid); d.update(kw); return d
def slice_R(prefix):
    import exp249_reuse_noLG as E9   # real-ticket legs: ticket rows (leg_grades rows SKIPPED) + Exp 237 backfill candles; settled by Kalshi public result
    U, info = E9.unique_legs(); res, scal = A9.load_results(); S = []; nl = collections.Counter(info)
    for u in U:
        if not u['ticker'].startswith(prefix): continue
        if u['ask'] is None or not (0.02 < u['ask'] < 0.99): nl['no_or_extreme_ask'] += 1; continue
        r = res.get(u['ticker'])
        if r not in ('yes', 'no'): nl['unsettled_or_scalar'] += 1; continue
        S.append(mk_leg(u['ticker'], u['side'], u['ask'], 1.0 if r == u['side'] else 0.0, strike=None, model_p=None))
    nl['leg_grades_rows_skipped'] = sum(1 for l in open(COMBOS) if '"row_type": "leg_grades"' in l)
    return S, nl
def slice_RS(prefix):
    """Scout #252 replicate: INCLUDES leg_grades rows (the scout skipped only event rows). Labelled non-independent; added 12:16 PM PT after the no-leg_grades slice R proved tiny."""
    legs = {}
    for l in open(COMBOS):
        try: r = json.loads(l)
        except Exception: continue
        if not isinstance(r, dict) or r.get('event') is not None or not isinstance(r.get('legs'), list): continue
        for gg in r['legs']:
            if not isinstance(gg, dict) or gg.get('outcome') not in ('hit', 'miss') or gg.get('side_ask') is None: continue
            k = (gg.get('market_ticker'), gg.get('side'))
            if k not in legs: legs[k] = gg
    return [mk_leg(tk, sd, gg['side_ask'], gg['outcome'] == 'hit', strike=None, model_p=gg.get('model_p')) for (tk, sd), gg in legs.items() if tk.startswith(prefix)]
def strike_of(tk, kind='total'):
    try: return float(tk.split('-')[-1]) - 0.5
    except Exception: return None
def slice_T(g, exclude):
    last = {}
    for l in open(S7.LOG):
        if '"total"' not in l or '"ncaab"' not in l: continue
        try: r = json.loads(l)
        except Exception: continue
        if r.get('sport') != 'ncaab' or r.get('market') != 'total' or r.get('player') or r.get('side') not in ('yes', 'no') or not r.get('tip') or not r.get('logged_at'): continue
        tip = X.ep(r['tip']); lg = X.ep(r['logged_at']); d = datetime.datetime.fromtimestamp(tip, PT).strftime('%Y-%m-%d'); lead = (tip - lg) / 3600.0
        if not ('2026-12-03' <= d <= '2026-12-09') or lead <= 0 or lead > 6: continue
        k = (r['ticker'], r['side'])
        if k not in last or lead < last[k][0]: last[k] = (lead, r, d)
    gi = g.set_index('game_id'); S = []; unsettled = 0
    for (tk, sd), (lead, r, d) in last.items():
        a, b, x = r.get('ask'), r.get('bid'), r.get('threshold')
        if a is None or b is None or x is None or not (0 < b < a < 1) or not (.70 <= a <= .97) or gkey(tk) in exclude: continue
        gid = int(r['game_id']) if r.get('game_id') else None
        if gid is None or gid not in gi.index: unsettled += 1; continue
        yes = float(gi.loc[gid, 'tot']) > float(x); S.append(mk_leg(tk, sd, a, yes if sd == 'yes' else not yes, strike=float(x), bid=float(b), legdate=d, spread=float(a) - float(b), lead=lead))
    return S, unsettled
def slice_R2(g, exclude):
    d = pd.read_parquet(os.path.join(CAP, 'settled_last_pretip.parquet')); d = d[d.series == 'KXNCAAMBTOTAL'].copy(); gi = g.set_index('game_id'); S = []; drop = collections.Counter()
    for r in d.itertuples():
        if r.game_id not in gi.index: drop['no_game'] += 1; continue
        st = gi.loc[r.game_id, 'start']; ob = pd.Timestamp(r.observed_at); lead = (st - ob).total_seconds() / 3600.0
        if lead <= 0 or lead > 6 or gkey(r.ticker) in exclude: drop['lead_or_excl'] += 1; continue
        ld = st.tz_convert(PT).strftime('%Y-%m-%d')
        if not ('2026-12-01' <= ld <= '2026-12-06'): drop['date'] += 1; continue
        for sd, a, b, y in (('yes', r.ya, r.yb, r.outcome), ('no', r.na, r.nb, 1 - r.outcome)):
            if a is None or b is None or pd.isna(a) or pd.isna(b) or not (.70 <= float(a) <= .97): continue
            S.append(mk_leg(r.ticker, sd, a, y, strike=float(r.strike), bid=float(b), legdate=ld, spread=float(a) - float(b), lead=lead))
    return S, drop
def split_sides(S): return [x for x in S if x['side'] == 'yes'], [x for x in S if x['side'] == 'no']
def half_by_date(S):
    ds = sorted({x['legdate'] for x in S}); cut = ds[len(ds) // 2 - 1] if len(ds) > 1 else ds[0]; return cut
def slice_cells(S, nm, with_spread):
    out = {}; ov, un = split_sides(S)
    for sn, W in (('over', ov), ('under', un)):
        for bn, lo, hi in BANDS:
            B = band(W, lo, hi); out[f'{sn}|{bn}'] = dict(e_c=cl(B, f'{nm} {sn} {bn} e', EE), hit_minus_ask_pp=cl(B, f'{nm} {sn} {bn} hit-ask', HA))
        out[f'{sn}|all|opg'] = dict(e_c=cl(opg(W), f'{nm} {sn} all opg e', EE))
        if W:
            cut = half_by_date(W)
            for hn, Z in (('first', [x for x in W if x['legdate'] <= cut]), ('second', [x for x in W if x['legdate'] > cut])): out[f'{sn}|all|{hn}_half_dates<={cut}' if hn == 'first' else f'{sn}|all|{hn}_half_dates>{cut}'] = dict(e_c=cl(Z, f'{nm} {sn} all {hn} half e', EE))
        if with_spread: out[f'{sn}|all|spread<=2c'] = dict(e_c=cl([x for x in W if x['spread'] <= 0.02 + 1e-9], f'{nm} {sn} all spread<=2c e', EE))
    if ov and un:
        Reg.n += 1; d, cg = X.boot_diff([EE(x) for x in ov], [x['game'] for x in ov], [EE(x) for x in un], [x['game'] for x in un]); out['over_minus_under_e_c'] = dict(diff=X.pp(d), CI95_game=[X.pp(cg[0]), X.pp(cg[1])], n_over=len(ov), n_under=len(un))
    return out
def spec_curve(slices, side):
    sc = []
    for nm, (S, has_sp) in slices.items():
        W = [x for x in S if x['side'] == side]
        for lo in (.70, .80):
            for og in ('all', 'opg'):
                for sp in (('any', '<=2c') if has_sp else ('any',)):
                    Z = [x for x in W if x['ask'] >= lo - 1e-9 and (sp == 'any' or x['spread'] <= 0.02 + 1e-9)]; Z = opg(Z) if og == 'opg' else Z
                    r = cl(Z, f'spec {side} {nm} ask>={lo} {og} spread {sp}', EE); r.update(slice=nm, lo=lo, opg=og, spread=sp); sc.append(r)
    sgn = 1 if side == 'no' else -1; ok = [r for r in sc if r.get('n', 0) >= 20]
    pos = sum(1 for r in ok if sgn * r['value'] > 0); clr = sum(1 for r in ok if (r['CI95_game'][0] > 0 if sgn > 0 else r['CI95_game'][1] < 0))
    sh = pos / max(1, len(ok)); sc_ = clr / max(1, len(ok))
    return dict(specs=sc, n_specs_used=len(ok), share_same_sign=round(sh, 3), share_CI_clears=round(sc_, 3), freeze_worthy=bool(sh >= .75 and sc_ >= .25), expected_sign='positive (under)' if sgn > 0 else 'negative (over)')
def score_cbb():
    g = games_df(); ct = closing_tot(); mu, sd, hist = hist_params(g, ct); m, ab = code_maps(g); out = dict(hist=dict(mu=round(mu, 3), sd=round(sd, 3), n_games=len(hist), seasons=sorted(hist.season.unique().tolist())))
    r = hist.res.values; out['hist']['tail_check'] = {f'>{c}': [round(float((r > c).mean()), 4), round(float(1 - ndtr((c - mu) / sd)), 4)] for c in (10, 20)}; out['hist']['tail_check'].update({f'<-{c}': [round(float((r < -c).mean()), 4), round(float(ndtr((-c - mu) / sd)), 4)] for c in (10, 20)}); Reg.n += 4
    SR, nl = slice_R('KXNCAAMBTOTAL-'); SRS = slice_RS('KXNCAAMBTOTAL-'); excl = {x['game'] for x in SR} | {x['game'] for x in SRS}
    for x in SR + SRS: x['strike'] = strike_of(x['ticker'])
    ST, uns_t = slice_T(g, excl); SR2, drop = slice_R2(g, excl)
    cover = {}
    for nm, S in (('R_real_tickets', SR), ('RS_scout_replicate_incl_leg_grades', SRS), ('T_tracker', ST), ('R2_recorder', SR2)): cover[nm] = dict(attach_book(S, g, ct, mu, sd, m, ab))
    out['coverage_book'] = cover; out['counts'] = dict(RS_scout_replicate=len(SRS), RS_over=sum(1 for x in SRS if x['side'] == 'yes'), RS_under=sum(1 for x in SRS if x['side'] == 'no'), R=len(SR), R_over=sum(1 for x in SR if x['side'] == 'yes'), R_under=sum(1 for x in SR if x['side'] == 'no'), skipped_leg_grades_rows=nl['leg_grades_rows_skipped'], T=len(ST), T_no_game=uns_t, R2=len(SR2), R2_drop=dict(drop), excluded_events=len(excl))
    out['unders_R'] = sorted([dict(ticker=x['ticker'], ask=x['ask'], hit=int(x['y']), date=x['legdate'], in_noLG=x['ticker'] in {y['ticker'] for y in SR}) for x in SRS if x['side'] == 'no'], key=lambda d: d['date'])
    sl = {'R_real_tickets': (SR, False), 'T_tracker': (ST, True), 'R2_recorder': (SR2, True)}; slS = dict(sl, RS_scout_replicate_incl_leg_grades=(SRS, False))
    for nm, (S, sp) in slS.items():
        out[nm] = dict(cells=slice_cells(S, nm, sp), netting={sn: netting([x for x in S if x['side'] == sd], f'{nm} {sn}') for sn, sd in (('over', 'yes'), ('under', 'no'))})
    wk = {}
    for x in SRS:
        w = datetime.date.fromisoformat(x['legdate']).isocalendar()[1]; wk.setdefault(w, {}).setdefault(x['side'], []).append(x)
    out['R_by_iso_week'] = {}
    for w, dd in sorted(wk.items()):
        out['R_by_iso_week'][str(w)] = {sn: cl(dd.get(sd, []), f'RS week {w} {sn} e', EE) if dd.get(sd) else dict(n=0) for sn, sd in (('over', 'yes'), ('under', 'no'))}
    out['spec_curve_over'] = spec_curve(sl, 'yes'); out['spec_curve_under'] = spec_curve(sl, 'no'); out['spec_curve_over_sensitivity_with_RS'] = spec_curve(slS, 'yes'); out['spec_curve_under_sensitivity_with_RS'] = spec_curve(slS, 'no')
    def v(nm, side, key='all'): return out[nm]['cells'].get(f'{side}|{key}', {}).get('e_c', {})
    ovT, ovR2 = v('T_tracker', 'over'), v('R2_recorder', 'over'); neg = lambda c: bool(c.get('n') and c['CI95_game'][1] < 0)
    mk = lambda nm, sn: out[nm]['netting'][sn].get('market_pbook_minus_ask_pp', {})
    over_ok = neg(ovT) and neg(ovR2) and all(m_.get('n') and m_['CI95_game'][1] < 0 for m_ in (mk('T_tracker', 'over'), mk('R2_recorder', 'over'))) and out['spec_curve_over']['freeze_worthy']
    pos_ = lambda c: bool(c.get('n') and c['CI95_game'][0] > 0); unT, unR2 = v('T_tracker', 'under'), v('R2_recorder', 'under')
    halves_pos = all((c.get('value') or -1) > 0 for nm in ('T_tracker', 'R2_recorder') for k, c in out[nm]['cells'].items() if k.startswith('under|all|') and 'half' in k and c.get('e_c') is not None for c in [c['e_c']] if c.get('n'))
    un_ok = pos_(unT) and pos_(unR2) and halves_pos and all(m_.get('n') and m_['CI95_game'][0] > 0 for m_ in (mk('T_tracker', 'under'), mk('R2_recorder', 'under'))) and out['spec_curve_under']['freeze_worthy']
    out['verdict_over'] = 'OVER LEAK CONFIRMED' if over_ok else 'OVER LEAK NOT CONFIRMED'; out['verdict_under'] = 'UNDERS-ONLY RULE SUPPORTED' if un_ok else 'UNDERS-ONLY RULE NOT SUPPORTED'
    return out
# ---- 254
def score_td():
    S, nl = slice_R('KXNFLTD-'); S = [x for x in S if x['side'] == 'no']; out = dict(model_p_present=sum(1 for x in S if x.get('model_p') is not None), n=len(S), skipped_leg_grades_rows=nl['leg_grades_rows_skipped'])
    cells = {}
    for bn, lo, hi in (('.75-.85', .75, .85), ('.85-.90', .85, .90), ('.90+', .90, 1.01), ('all', 0, 1.01)): cells[bn] = dict(e_c=cl(band(S, lo, hi), f'TD NO {bn} e', EE), hit_minus_ask_pp=cl(band(S, lo, hi), f'TD NO {bn} hit-ask', HA))
    ds = sorted({x['legdate'] for x in S}); cells['by_date'] = {d: cl([x for x in S if x['legdate'] == d], f'TD NO {d} e', EE) for d in ds}
    suf = collections.defaultdict(list)
    for x in S: suf[x['ticker'].split('-')[-1]].append(x)
    cells['by_strike_suffix'] = {k: cl(v, f'TD NO suffix {k} e', EE) for k, v in sorted(suf.items())}; out['cells'] = cells
    SRS = [x for x in slice_RS('KXNFLTD-') if x['side'] == 'no']; out['scout_replicate_incl_leg_grades'] = dict(n=len(SRS), cells={bn: cl(band(SRS, lo, hi), f'TD NO RS {bn} e', EE) for bn, lo, hi in (('.75-.85', .75, .85), ('.85-.90', .85, .90), ('.90+', .90, 1.01), ('all', 0, 1.01))}, by_date={d: cl([x for x in SRS if x['legdate'] == d], f'TD NO RS {d} e', EE) for d in sorted({x['legdate'] for x in SRS})}, by_strike_suffix={k: cl([x for x in SRS if x['ticker'].split('-')[-1] == k], f'TD NO RS suffix {k} e', EE) for k in sorted({x['ticker'].split('-')[-1] for x in SRS})})
    a = cells['all']['e_c']; out['verdict'] = 'NO-TD GUARD (precaution only)' if (a.get('n', 0) >= 100 and a['CI95_game'][1] < 0) else 'NOT ESTABLISHED'; return out
# ---- 255
def reb_universe():
    d = json.load(open(A9.SNAP)); out = []
    for r in d['legs']:
        if r['no_bid'] is None or r['no_ask'] is None: continue
        a, b = float(r['no_ask']), float(r['no_bid'])
        if not (0 < b < a < 1) or not (.75 <= a <= .97): continue
        out.append(dict(ticker=r['ticker'], side='no', series=r['series'], start_utc=r['start_utc'], ask=a, bid=b, spread=a - b, lead=r['lead_h']))
    return out
def prewarm():
    from concurrent.futures import ThreadPoolExecutor
    import exp241_placed_decomp as P
    tk = sorted({x['ticker'] for x in reb_universe()}); res, scal = A9.load_results(); need = [t for t in tk if t not in res and t not in scal]; print('NO legs tickers', len(tk), 'missing', len(need), flush=True); r2, cp = F.results(); need = [t for t in need if t not in r2]; print('after pool', len(need), flush=True)
    batches = [need[i:i + 40] for i in range(0, len(need), 40)]
    def one(b):
        d = P.gj('/trade-api/v2/markets?limit=200&tickers=' + ','.join(b)); got = {m['ticker']: m for m in (d or {}).get('markets', []) or []}; miss = [t for t in b if t not in got]
        if miss:
            d2 = P.gj('/trade-api/v2/historical/markets?limit=200&tickers=' + ','.join(miss))
            for m in (d2 or {}).get('markets', []) or []: got[m['ticker']] = m
        return got
    n = 0
    with ThreadPoolExecutor(6) as ex:
        for got in ex.map(one, batches):
            for t, m in got.items():
                n += 1
                if m.get('status') in ('finalized', 'settled') and m.get('result') in ('yes', 'no'): open(cp, 'a').write(json.dumps(dict(ticker=t, result=m['result'], fetched_at=F.now_pt())) + '\n')
    print('fetched markets', n, flush=True)
def score_reb():
    res, scal = A9.load_results(); U = reb_universe(); S = []; miss = 0
    for x in U:
        r = res.get(x['ticker'])
        if r not in ('yes', 'no'): miss += 1; continue
        x = dict(x); x['y'] = 1.0 if r == 'no' else 0.0; x['legdate'] = datetime.datetime.fromtimestamp(A9.T(x['start_utc']), PT).strftime('%Y-%m-%d'); x['game'] = M.gk(x['ticker']); x['half'] = 'H1' if x['legdate'] <= '2026-11-10' else 'H2'; S.append(x)
    R = [x for x in S if x['series'] == 'KXNBAREB']; O = [x for x in S if x['series'] != 'KXNBAREB']; out = dict(n_settled=len(S), unsettled_or_scalar=miss, n_reb=len(R)); c = {}
    for per in ('ALL', 'H1', 'H2'):
        Z = [x for x in R if per == 'ALL' or x['half'] == per]; c[f'reb|{per}'] = dict(e_c=cl(Z, f'rebounds NO {per} e', EE), hit_minus_ask_pp=cl(Z, f'rebounds NO {per} hit-ask', HA))
    for bn, lo, hi in (('.75-.85', .75, .85), ('.85-.97', .85, .9700001)): c[f'reb|{bn}'] = dict(e_c=cl(band2(R, lo, hi), f'rebounds NO {bn} e', EE))
    c['reb|spread<=2c'] = dict(e_c=cl([x for x in R if x['spread'] <= .02 + 1e-9], 'rebounds NO spread<=2c e', EE)); c['reb|spread>2c'] = dict(e_c=cl([x for x in R if x['spread'] > .02 + 1e-9], 'rebounds NO spread>2c e', EE))
    for st in ('KXNBAPTS', 'KXNBAAST', 'KXNBA3PT'): c[f'{st}|NO'] = dict(e_c=cl([x for x in O if x['series'] == st], f'{st} NO e', EE))
    c['other_stats|NO'] = dict(e_c=cl(O, 'other stats NO e', EE)); Reg.n += 1; d, cg = X.boot_diff([EE(x) for x in R], [x['game'] for x in R], [EE(x) for x in O], [x['game'] for x in O]); c['reb_minus_other_e_c'] = dict(diff=X.pp(d), CI95_game=[X.pp(cg[0]), X.pp(cg[1])], n_reb=len(R), n_other=len(O)); out['cells'] = c
    sc = []
    for ld in (3, 6):
        for lo in (.75, .80, .85):
            for sp in ('any', '<=2c'):
                for og in ('all', 'opg'):
                    Z = [x for x in R if x['lead'] <= ld and x['ask'] >= lo - 1e-9 and (sp == 'any' or x['spread'] <= .02 + 1e-9)]; Z = opg(Z) if og == 'opg' else Z
                    r = cl(Z, f'spec reb NO lead<={ld} ask>={lo} spread {sp} {og}', EE); r.update(lead=ld, lo=lo, spread=sp, opg=og); sc.append(r)
    ok = [r for r in sc if r.get('n', 0) >= 20]; pos = sum(1 for r in ok if r['value'] < 0); clr = sum(1 for r in ok if r['CI95_game'][1] < 0); sh = pos / max(1, len(ok)); sc2 = clr / max(1, len(ok))
    out['spec_curve'] = dict(specs=sc, n_specs_used=len(ok), share_negative=round(sh, 3), share_CI_upper_lt0=round(sc2, 3), freeze_worthy=bool(sh >= .75 and sc2 >= .25))
    a = c['reb|ALL']['e_c']; h1, h2 = c['reb|H1']['e_c'], c['reb|H2']['e_c']
    leak = bool(a.get('n') and a['CI95_game'][1] < 0 and a['CI95_date'][1] < 0 and h1.get('n') and h2.get('n') and h1['value'] < 0 and h2['value'] < 0 and out['spec_curve']['freeze_worthy']); out['verdict'] = 'REBOUNDS-NO LEAK CONFIRMED' if leak else 'REBOUNDS-NO LEAK NOT CONFIRMED'; return out
def band2(S, lo, hi): return [x for x in S if lo - 1e-9 <= x['ask'] < hi]
def lines(name, o, lim=400):
    L = []
    def walk(d, pre=''):
        if isinstance(d, dict):
            if 'label' in d and 'n' in d:
                if d['n']: L.append(f"- {d['label']}: n {d['n']} games {d['n_games']} {d['date_min']}..{d['date_max']} days {d['n_days']} {d['flag']} hit {d['hit']} ask {d['ask']} value {d['value']} g{d['CI95_game']} d{d['CI95_date']}")
                else: L.append(f"- {d['label']}: n 0")
            else:
                for k, v in d.items(): walk(v, pre + '/' + str(k))
        elif isinstance(d, list):
            for v in d: walk(v, pre)
    walk(o); return L
def score():
    now = datetime.datetime.now(PT).isoformat(timespec='seconds'); allm = {}
    for nm, fn in (('253', score_cbb), ('254', score_td), ('255', score_reb)):
        Reg.n = 0; o = fn(); o['run_at'] = now; o['m'] = dict(cells=Reg.n); allm[nm] = Reg.n
        jn = {'253': 'exp253_cbb_total_over_under', '254': 'exp254_nfl_td_no', '255': 'exp255_nba_reb_no'}[nm]
        json.dump(o, open(os.path.join(H, jn + '_results.json'), 'w'), indent=1, default=float)
        ls = [f"# Exp {nm} ({now}) cells {Reg.n}", json.dumps({k: v for k, v in o.items() if k in ('verdict', 'verdict_over', 'verdict_under', 'counts', 'coverage_book', 'hist', 'n', 'n_settled', 'unsettled_or_scalar', 'model_p_present')}, default=float)] + lines(nm, o)
        for k in ('spec_curve', 'spec_curve_over', 'spec_curve_under', 'spec_curve_over_sensitivity_with_RS', 'spec_curve_under_sensitivity_with_RS'):
            if k in o: ls.append(f"{k}: " + json.dumps({a: b for a, b in o[k].items() if a != 'specs'}))
        if 'unders_R' in o: ls.append('unders_R: ' + json.dumps(o['unders_R']))
        if 'R_by_iso_week' in o: ls.append('netting: ' + json.dumps({s: o[s]['netting'] for s in ('R_real_tickets', 'T_tracker', 'R2_recorder')}, default=float))
        open(os.path.join(H, jn + '_results.md'), 'w').write('\n'.join(ls) + '\n'); print('\n'.join(l[:400] for l in ls[:3])); print(nm, 'cells', Reg.n)
    print(allm)
# ---- forward (CBB totals)
def canon(o): return json.dumps(o, sort_keys=True, separators=(',', ':'), default=float)
def latest():
    d = {}
    if os.path.exists(FROZEN):
        for l in open(FROZEN):
            if l.strip(): j = json.loads(l); d[j['key']] = j
    return d
def freeze(date):
    if date < FWD0: print(f'refused: ledger starts {FWD0}'); return
    os.makedirs(FWD, exist_ok=True); now = datetime.datetime.now(PT); nowe = now.timestamp(); g = games_df(); ct = closing_tot(); mu, sd, _ = hist_params(g, ct); m, ab = code_maps(g); last = {}
    for l in open(S7.LOG):
        if '"total"' not in l or '"ncaab"' not in l: continue
        try: r = json.loads(l)
        except Exception: continue
        if r.get('sport') != 'ncaab' or r.get('market') != 'total' or r.get('player') or r.get('side') not in ('yes', 'no') or not r.get('tip') or not r.get('logged_at'): continue
        tip = X.ep(r['tip']); lg = X.ep(r['logged_at']); d = datetime.datetime.fromtimestamp(tip, PT).strftime('%Y-%m-%d'); lead = (tip - lg) / 3600.0
        if d != date or tip <= nowe or lead <= 0 or lead > 6: continue
        k = (r['ticker'], r['side'])
        if k not in last or lead < last[k][0]: last[k] = (lead, r)
    done = latest(); new = []
    for (tk, sd_), (lead, r) in sorted(last.items()):
        a, b, x = r.get('ask'), r.get('bid'), r.get('threshold')
        if a is None or b is None or x is None or not (0 < b < a < 1) or not (.70 <= a <= .97): continue
        gid = int(r['game_id']) if r.get('game_id') else None; close = float(ct[gid]) if gid in ct.index else None; pb = None
        if close is not None: py = 1 - float(ndtr((float(x) - (close + mu)) / sd)); pb = py if sd_ == 'yes' else 1 - py
        key = f'leg|{tk}|{sd_}'; prev = done.get(key); sig = canon(dict(a=a, b=b, lg=r['logged_at']))
        if prev is not None and prev.get('sig') == sig: continue
        ent = dict(key=key, kind='leg', ticker=tk, side=sd_, event=r.get('event'), game=gkey(tk), game_id=gid, legdate=date, tip=r['tip'], late_logged=r['logged_at'], lead_h=round(lead, 3), strike=float(x), ask=float(a), bid=float(b), spread=round(float(a) - float(b), 4),
                   close_total=close, p_book=None if pb is None else round(pb, 4), mu=round(mu, 3), sd=round(sd, 3), model_p=r.get('model_p'), cal_p=r.get('cal_p'), sig=sig, frozen_at=now.isoformat(timespec='seconds'), revision=0 if prev is None else prev['revision'] + 1)
        ent['entry_sha256'] = hashlib.sha256(canon(ent).encode()).hexdigest(); new.append(ent)
    with open(FROZEN, 'a') as fh:
        for e in new: fh.write(json.dumps(e, default=float) + '\n')
    Lt = latest(); row = dict(ts=F.now_pt(), cmd='freeze', date=date, n_candidates=len(last), n_new=len(new), n_ledger=len(Lt), by_side=dict(collections.Counter(v['side'] for v in Lt.values())), ledger_sha256=hashlib.sha256(open(FROZEN, 'rb').read()).hexdigest() if os.path.exists(FROZEN) else None)
    open(os.path.join(FWD, 'freeze_log.jsonl'), 'a').write(json.dumps(row) + '\n'); print(json.dumps(row, indent=1))
def fwd_score():
    os.makedirs(FWD, exist_ok=True); L = latest(); g = games_df(); gi = g.set_index('game_id'); nowe = datetime.datetime.now(PT).timestamp(); S = []; past = 0
    for v in L.values():
        if X.ep(v['tip']) > nowe: continue
        past += 1; gid = v['game_id']
        if gid is None or gid not in gi.index: continue
        yes = float(gi.loc[gid, 'tot']) > v['strike']; S.append(dict(ticker=v['ticker'], side=v['side'], game=v['game'], legdate=v['legdate'], ask=v['ask'], y=float(yes if v['side'] == 'yes' else not yes), strike=v['strike'], pbook=v.get('p_book'), spread=v['spread']))
    Reg.n = 0; ov = opg([x for x in S if x['side'] == 'yes']); un = opg([x for x in S if x['side'] == 'no']); dates = {x['legdate'] for x in ov}; games = {x['game'] for x in ov}
    trig = len(ov) >= 150 and len(games) >= 60 and len(dates) >= 10; lf = os.path.join(FWD, 'LOOK.json')
    row = dict(ts=F.now_pt(), cmd='fwd_score', n_ledger=len(L), n_past_tip=past, n_settled=len(S), over_opg=dict(n=len(ov), games=len(games), dates=len(dates)), under_opg=dict(n=len(un)), public_GET=0)
    if os.path.exists(lf): row['look'] = 'REFUSED: one-shot look already taken'; row['LOOK_on_file'] = json.load(open(lf))
    elif not trig: row['look'] = f'REFUSED: look needs over opg >= 150 legs, >= 60 games, >= 10 dates; have {len(ov)}, {len(games)}, {len(dates)}. Counts only.'
    else:
        res = dict(over_e_c=cl(ov, 'FWD over opg e', EE), under_e_c=cl(un, 'FWD under opg e', EE))
        for sn, W in (('over', ov), ('under', un)):
            B = [x for x in W if x.get('pbook') is not None]; res[f'{sn}_market_pbook_minus_ask_pp'] = cl(B, f'FWD {sn} pbook-ask', lambda x: x['pbook'] - x['ask'])
        o, u = res['over_e_c'], res['under_e_c']; mo, mu_ = res['over_market_pbook_minus_ask_pp'], res['under_market_pbook_minus_ask_pp']
        res['verdict_over'] = 'OVER LEAK CONFIRMED' if (o['CI95_game'][1] < 0 and o['CI95_date'][1] < 0 and mo.get('n') and mo['CI95_game'][1] < 0) else 'OVER LEAK NOT CONFIRMED'
        res['verdict_under'] = 'UNDERS-ONLY RULE SUPPORTED' if (u.get('n') and u['CI95_game'][0] > 0 and u['CI95_date'][0] > 0 and mu_.get('n') and mu_['CI95_game'][0] > 0) else 'UNDERS-ONLY RULE NOT SUPPORTED'
        json.dump(dict(taken_at=F.now_pt(), result=res), open(lf, 'w'), indent=1, default=float); row['look'] = 'TAKEN'; row['result'] = res
    open(os.path.join(FWD, 'score_log.jsonl'), 'a').write(json.dumps(row, default=float) + '\n'); print(json.dumps(row, indent=1, default=float)[:2500])
if __name__ == '__main__':
    c = sys.argv[1] if len(sys.argv) > 1 else ''
    if c == 'prewarm': prewarm()
    elif c == 'score': score()
    elif c == 'freeze': freeze(sys.argv[sys.argv.index('--date') + 1])
    elif c == 'fwd_score': fwd_score()
    else: print(__doc__)
