#!/usr/bin/env python3
"""Exp 130 = IDEA-2026-12-02-166 "build on winners" autopsy of the 8 lifetime wins in the IDEA-104 / Exp 67 scoreboard
(all_excl_barred: 703 settled tickets, 8 wins / 15.039 expected). DESCRIPTIVE / HYPOTHESIS GENERATOR. PAPER, READ-ONLY.
No rule adopted. Exp 67 files are read, never edited.

Sources (read-only):
 - research/strategy_lab/exp67_idea104_tickets.json  (book: barred is False and status settled -> 703 tickets; won, p_fill, stake, night)
 - leg composition: Kalshi PUBLIC market data mve_selected_legs (GET /markets/{t}, else GET /historical/markets/{t}); window-tier
   responses reused read-only from /workspace/scratch/market_scout_2026-12-01/sweep2_cache (Market Scout sweep 2), the rest fetched by
   /workspace/exp130_win_autopsy/fetch.py into /workspace/exp130_win_autopsy/cache (public GETs only, no auth, no orders).
 - leg asks: last 1-min candle in the 30 min up to the ticket's first buy fill (yes side: yes_ask close; no side: 1 - yes_bid close),
   the sweep-2 rule. Window combos: /workspace/scratch/blindspots_2026-12-01/p3/sweep2_legs.json; others: same rule via fetch.py.
 - first buy fill ts: research/risk/raw_historical/hist_fills.json, research/risk/raw_live/fills.json, research/risk/raw/fills.json.
 - fill vs posted: research/strategy_lab/c1_rfq_quotes.json ratio_filled (RFQ window tickets only), joined by rfq_id from
   data/real_kalshi_combos.jsonl. Win-row receipts: data/real_bets/*legs*.json via the jsonl legs_file field (tip times where present).
Definitions (declared before computing):
 - game key = (sport, leg event_ticker.split('-')[1]); same-game pairs = sum over games of C(k, 2).
 - sport from series prefix (KXNBA/KXNFL/KXNHL/KXMLB/KXNCAAF/KXNCAAMB+KXMARMAD/KXNCAAWB/KXWC); prop vs game line by series suffix
   (GAME/SPREAD/TOTAL/TEAMTOTAL/1H/F5/RFI/BTTS/ADVANCE/SERIES/ROUND/conference winners = game line; else player/event prop).
 - hours_to_first_leg_exp = (earliest leg expected_expiration_time - first fill) in hours. PROXY for entry-to-start, NOT start time
   (expected expiration is roughly start + 2.5-3 h on the legs checked). Negative => some leg already past its expected end.
 - singles: n_legs 1, leg ask = own side fill price. BTCMINY (crypto) has no sport/prop fields (NaN).
 - Flag rule: a feature is FLAGGED if >= 6 of the wins with data (and >= 75%) sit outside the whole-book LOSER [q05, q95] on the
   same side, or the win median sits outside that range. Same check is reported against same-night losers.
 - Permutation tests, B = 5000, seed 130, statistic = mean(win) - mean(loser), two-sided, p = (1 + #|null| >= |obs|) / (B + 1):
   (a) within-night: win labels shuffled inside each win night with >= 2 tickets (2024-11-25 has 1 ticket -> dropped from (a));
   (b) across-book: labels shuffled over all tickets with data;
   (c) price-calibrated null: labels drawn Bernoulli(p_fill) per ticket (tests whether winners differ from what their own fill
       prices predict - the A/E-relevant question; (a)/(b) mostly rediscover that cheap/short tickets win more often).
   Bonferroni alpha = 0.05 / K per test family, K = number of features tested.
 - Chronological check: nights sorted, early = first ceil(N/2) nights, late = rest. For each flagged trait (else the 3 lowest
   calibrated-null p, labeled UNFLAGGED_DESCRIPTIVE), bucket in = feature beyond the flag boundary (flagged) or on the win-median side
   of the book median (unflagged); A/E = wins / sum p_fill per bucket x period, night-bootstrap 95% CI B = 2000 seed 130.
"""
import os, json, math, glob, collections, datetime as dt
import numpy as np
H = os.path.dirname(os.path.abspath(__file__)); R = os.path.abspath(os.path.join(H, '../..'))
C = '/workspace/exp130_win_autopsy/cache'; S2 = '/workspace/scratch/market_scout_2026-12-01/sweep2_cache'
SW = '/workspace/scratch/blindspots_2026-12-01/p3/sweep2_legs.json'
from zoneinfo import ZoneInfo
PT = ZoneInfo('America/Los_Angeles')  # display/entry hour only; nights are Exp 67's
def J(p): return json.load(open(p))
def mk(t):
    for fp in (os.path.join(S2, 'combo_' + t + '.json'), os.path.join(S2, 'leg_' + t + '.json'), os.path.join(C, 'mkt_' + t + '.json')):
        if os.path.exists(fp):
            d = J(fp)
            if d and 'market' in d: return d['market']
    return None
def cdl(t, ts):
    for fp in (os.path.join(C, f'cdl_{t}_{ts}.json'), os.path.join(S2, f'cdl_{t}_{ts}.json')):
        if os.path.exists(fp): return J(fp)
    return None
def ask_from(c, side):
    for cd in reversed((c or {}).get('candlesticks', []) or []):
        ya = cd.get('yes_ask') or {}; yb = cd.get('yes_bid') or {}
        yac = ya.get('close_dollars', ya.get('close')); ybc = yb.get('close_dollars', yb.get('close'))
        try:
            if side == 'yes' and yac is not None:
                v = float(yac); v = v / 100 if v > 1 else v
                if 0 < v < 1: return v
            if side == 'no' and ybc is not None:
                v = float(ybc); v = v / 100 if v > 1 else v
                if 0 < v < 1: return 1 - v
        except Exception: pass
    return None
def iso(s): return dt.datetime.fromisoformat(s.replace('Z', '+00:00'))
SPORTS = [('KXNCAAMB', 'NCAAMB'), ('KXMARMAD', 'NCAAMB'), ('KXNCAAWB', 'NCAAWB'), ('KXNCAAF', 'NCAAF'), ('KXNBA', 'NBA'), ('KXNFL', 'NFL'),
          ('KXNHL', 'NHL'), ('KXMLB', 'MLB'), ('KXWC', 'SOCCER_WC')]
def sport(series):
    for p, s in SPORTS:
        if series.startswith(p): return s, series[len(p):]
    return 'OTHER', series
GL = ('GAME', 'SPREAD', 'TOTAL', 'TEAMTOTAL', '1H', '1HTOTAL', 'F5', 'RFI', 'BTTS', 'ADVANCE', 'SERIES', 'ROUND', 'WEST', 'MW', 'BWEST', 'WAC', '1QSPREAD', '')
def is_prop(suffix): return suffix not in GL

tk = J(os.path.join(R, 'research/strategy_lab/exp67_idea104_tickets.json'))
book = [t for t in tk if t.get('barred') is False and t['status'] == 'settled']
assert len(book) == 703 and sum(t['won'] for t in book) == 8, (len(book), sum(t['won'] for t in book))
E_total = sum(t['p_fill'] for t in book); assert abs(E_total - 15.039) < 0.01, E_total
first = {}; fillpx = collections.defaultdict(lambda: [0.0, 0.0])
for fn in ['research/risk/raw_historical/hist_fills.json', 'research/risk/raw_live/fills.json', 'research/risk/raw/fills.json']:
    seen = set()
    for f in J(os.path.join(R, fn)):
        if f['action'] != 'buy': continue
        t = f.get('market_ticker') or f['ticker']; first[t] = min(first.get(t, 10**12), f['ts'])
sw = {x['combo']: x for x in J(SW)}
rows = [json.loads(l) for l in open(os.path.join(R, 'data/real_kalshi_combos.jsonl')) if l.strip()]
rows = [r for r in rows if r.get('row_type') != 'leg_grades']  # Bugs Dec 9: leg_grades rows (no 'event') are not orders
tkr = lambda c: c.get('ticker') or c.get('market_ticker') or c.get('market')
orders = collections.defaultdict(list)
for c in rows:
    if 'event' not in c: orders[tkr(c)].append(c)
c1 = {q['rfq']: q for q in J(os.path.join(H, 'c1_rfq_quotes.json'))}

FEATS = ['log_allin_mult', 'stake_usd', 'is_combo', 'n_legs', 'n_games', 'max_legs_per_game', 'n_sg_pairs', 'has_sg', 'n_sports',
         'frac_props', 'frac_NBA', 'frac_NFL', 'frac_NHL', 'frac_MLB', 'frac_NCAA', 'mean_leg_ask', 'min_leg_ask',
         'log_prodask_over_pfill', 'hours_to_first_leg_exp', 'entry_hour_pt', 'is_historical_tier', 'fill_vs_posted']
recs = []; legs_missing_ask = 0; legs_total = 0
for t in book:
    T = t['ticker']; m = mk(T); f0 = first.get(T)
    if f0 is None:  # fallback: jsonl placed_at (window tickets absent from the fill pulls)
        pa = [iso(str(o['placed_at'])).timestamp() for o in orders.get(T, []) if o.get('placed_at')]
        f0 = int(min(pa)) if pa else None
    r = dict(ticker=T, night=t['night'], tier=t['tier'], side=t['side'], won=bool(t['won']), p_fill=t['p_fill'], stake=t['stake'],
             max_payout=t['max_payout'], pnl=t['pnl'], first_fill_ts=f0)
    legs = []
    if t['combo']:
        sl = (m or {}).get('mve_selected_legs') or []
        swl = {L['leg']: L.get('ask') for L in sw[T]['legs']} if T in sw else None
        for L in sl:
            lt = L['market_ticker']; side = L.get('side', 'yes'); lm = mk(lt) or {}
            a = swl.get(lt) if swl is not None else (ask_from(cdl(lt, f0), side) if f0 else None)
            legs.append(dict(leg=lt, event=L.get('event_ticker') or lm.get('event_ticker'), side=side, ask=a, exp=lm.get('expected_expiration_time')))
    else:
        lm = m or {}; px = None
        for fn in []: pass
        legs.append(dict(leg=T, event=lm.get('event_ticker') or T.rsplit('-', 1)[0], side=t['side'], ask=None, exp=lm.get('expected_expiration_time')))
    legs_total += len(legs); legs_missing_ask += sum(L['ask'] is None for L in legs)
    r['legs'] = legs
    sp = [sport(L['leg'].split('-')[0]) for L in legs]
    gk = collections.Counter((s, (L['event'] or '').split('-')[1] if '-' in (L['event'] or '') else L['event']) for (s, _), L in zip(sp, legs))
    nl = len(legs)
    r['is_combo'] = int(bool(t['combo'])); r['n_legs'] = nl if nl else np.nan
    r['n_games'] = len(gk) if nl else np.nan; r['max_legs_per_game'] = max(gk.values()) if nl else np.nan
    r['n_sg_pairs'] = sum(k * (k - 1) // 2 for k in gk.values()) if nl else np.nan; r['has_sg'] = int(r['n_sg_pairs'] > 0) if nl else np.nan
    sports = [s for s, _ in sp]; issport = nl and all(s != 'OTHER' for s in sports)
    r['n_sports'] = len(set(sports)) if issport else np.nan
    r['frac_props'] = float(np.mean([is_prop(sfx) for _, sfx in sp])) if issport else np.nan
    for k, ss in [('NBA', {'NBA'}), ('NFL', {'NFL'}), ('NHL', {'NHL'}), ('MLB', {'MLB'}), ('NCAA', {'NCAAF', 'NCAAMB', 'NCAAWB'})]:
        r['frac_' + k] = float(np.mean([s in ss for s in sports])) if issport else np.nan
    r['sports'] = dict(collections.Counter(sports)); r['series'] = dict(collections.Counter(L['leg'].split('-')[0] for L in legs))
    r['games_sg'] = {f'{a}:{b}': k for (a, b), k in gk.items() if k >= 2}
    asks = [L['ask'] for L in legs]
    if not t['combo']:
        r['_single_note'] = 'single: leg ask = own fill side price (p_fill net of fee not used)'
    av = [a for a in asks if a is not None]; r['leg_ask_coverage'] = len(av) / len(asks) if asks else 0.0
    r['mean_leg_ask'] = float(np.mean(av)) if asks and len(av) / len(asks) >= 0.5 else np.nan  # declared: >= 50% of legs priced
    r['min_leg_ask'] = float(min(av)) if asks and len(av) / len(asks) >= 0.5 else np.nan
    r['log_prodask_over_pfill'] = float(sum(math.log(a) for a in asks) - math.log(t['p_fill'])) if asks and all(a is not None for a in asks) else np.nan
    r['log_allin_mult'] = -math.log(t['p_fill']); r['stake_usd'] = t['stake']
    exps = [iso(L['exp']).timestamp() for L in legs if L.get('exp')]
    r['hours_to_first_leg_exp'] = (min(exps) - f0) / 3600 if exps and f0 else np.nan
    r['entry_hour_pt'] = dt.datetime.fromtimestamp(f0, PT).hour if f0 else np.nan
    r['is_historical_tier'] = int(t['tier'] == 'historical')
    fvp = np.nan; rf = None
    for o in orders.get(T, []):
        if o.get('rfq_id') and o['rfq_id'] in c1 and c1[o['rfq_id']].get('ratio_filled') is not None:
            fvp = float(c1[o['rfq_id']]['ratio_filled']); rf = o['rfq_id']
    r['fill_vs_posted'] = fvp; r['rfq_id'] = rf
    recs.append(r)
# singles: leg ask = own fill side price from fills (count-weighted), all fill files
spx = collections.defaultdict(lambda: [0.0, 0.0])
for fn in ['research/risk/raw_historical/hist_fills.json', 'research/risk/raw_live/fills.json', 'research/risk/raw/fills.json']:
    for f in J(os.path.join(R, fn)):
        t = f.get('market_ticker') or f['ticker']
        if f['action'] == 'buy' and 'MVE' not in t:
            px = float(f['yes_price_dollars'] if f['side'] == 'yes' else f['no_price_dollars']); n = float(f['count_fp'])
            spx[(fn, t)][0] += n * px; spx[(fn, t)][1] += n
for r in recs:
    if not r['is_combo']:
        v = [a / b for (fn, t), (a, b) in spx.items() if t == r['ticker'] and b > 0]
        if not v:  # fallback: jsonl own-side price (e.g. 'price' on the no-side single)
            v = [float(o.get('price') or o.get('yes_price')) for o in orders.get(r['ticker'], []) if (o.get('price') or o.get('yes_price'))]
        if v:
            a = v[0]; r['legs'][0]['ask'] = a; r['mean_leg_ask'] = r['min_leg_ask'] = a; r['log_prodask_over_pfill'] = math.log(a) - math.log(r['p_fill'])

won = np.array([r['won'] for r in recs]); p = np.array([r['p_fill'] for r in recs]); nights = np.array([r['night'] for r in recs])
X = {f: np.array([r[f] for r in recs], dtype=float) for f in FEATS}
K = len(FEATS); rng = np.random.default_rng(130); B = 5000
win_nights = sorted(set(nights[won]))
wn_ok = [n for n in win_nights if (nights == n).sum() >= 2]
def q(a, x): return float(np.quantile(a, x)) if len(a) else None
res_feat = {}
for f in FEATS:
    x = X[f]; ok = ~np.isnan(x)
    w = x[won & ok]; lb = x[~won & ok]
    sn = np.isin(nights, wn_ok) & ok; ln = x[sn & ~won]
    out = dict(n_wins_with_data=int(len(w)), n_losers_with_data=int(len(lb)), win_values=[None if np.isnan(v) else round(float(v), 6) for v in x[won]],
               win_mean=float(w.mean()) if len(w) else None, win_median=float(np.median(w)) if len(w) else None,
               book_loser_mean=float(lb.mean()) if len(lb) else None, book_loser_q05=q(lb, .05), book_loser_q50=q(lb, .5), book_loser_q95=q(lb, .95),
               samenight_loser_n=int(len(ln)), samenight_loser_mean=float(ln.mean()) if len(ln) else None, samenight_loser_q05=q(ln, .05), samenight_loser_q95=q(ln, .95))
    if len(w) and len(lb):
        lo, hi = out['book_loser_q05'], out['book_loser_q95']
        nlo, nhi = int((w < lo).sum()), int((w > hi).sum())
        side = 'below' if nlo >= nhi else 'above'; nout = max(nlo, nhi)
        med_out = out['win_median'] < lo or out['win_median'] > hi
        out.update(wins_below_q05=nlo, wins_above_q95=nhi, flagged=bool((nout >= 6 and nout / len(w) >= .75) or med_out), flag_side=side if (nout or med_out) else None)
        if len(ln):
            slo, shi = out['samenight_loser_q05'], out['samenight_loser_q95']
            out.update(samenight_wins_below_q05=int((x[won & sn] < slo).sum()), samenight_wins_above_q95=int((x[won & sn] > shi).sum()), samenight_n_wins=int((won & sn).sum()))
        obs = w.mean() - lb.mean()
        # (a) within-night
        idx = np.where(sn)[0]
        if (won & sn).sum() and (~won & sn).sum():
            obs_a = x[won & sn].mean() - x[~won & sn].mean(); groups = [idx[nights[idx] == n] for n in wn_ok]; cnt = 0
            xa = x.copy()
            for b in range(B):
                lab = np.zeros(len(x), bool)
                for g in groups:
                    k = int(won[g].sum())
                    if k: lab[rng.choice(g, k, replace=False)] = True
                m1 = lab & sn; m0 = ~lab & sn
                if m1.sum() and m0.sum() and abs(x[m1].mean() - x[m0].mean()) >= abs(obs_a) - 1e-12: cnt += 1
            out['perm_within_night'] = dict(obs_diff=float(obs_a), p=(cnt + 1) / (B + 1), n_wins=int((won & sn).sum()), n_losers=int((~won & sn).sum()))
        # (b) across book
        xo = x[ok]; nw = int(won[ok].sum()); cnt = 0
        for b in range(B):
            lab = np.zeros(len(xo), bool); lab[rng.choice(len(xo), nw, replace=False)] = True
            if abs(xo[lab].mean() - xo[~lab].mean()) >= abs(obs) - 1e-12: cnt += 1
        out['perm_across_book'] = dict(obs_diff=float(obs), p=(cnt + 1) / (B + 1))
        # (c) price-calibrated null
        po = p[ok]; sims = []
        for b in range(B):
            lab = rng.random(len(xo)) < po
            if lab.sum() and (~lab).sum(): sims.append(xo[lab].mean() - xo[~lab].mean())
        sims = np.array(sims); mu = sims.mean()
        out['calibrated_null'] = dict(obs_diff=float(obs), null_mean_diff=float(mu), null_q025=float(np.quantile(sims, .025)), null_q975=float(np.quantile(sims, .975)),
                                      p=float((1 + (np.abs(sims - mu) >= abs(obs - mu) - 1e-12).sum()) / (len(sims) + 1)), n_sims=int(len(sims)))
    res_feat[f] = out
alpha_b = 0.05 / K
for f, o in res_feat.items():
    for k in ('perm_within_night', 'perm_across_book', 'calibrated_null'):
        if k in o: o[k]['bonferroni_sig'] = bool(o[k]['p'] < alpha_b)
flagged = [f for f, o in res_feat.items() if o.get('flagged')]
# chronological check
un = sorted(set(nights)); half = math.ceil(len(un) / 2); early = set(un[:half])
per = np.array(['early' if n in early else 'late' for n in nights])
chron_feats = flagged if flagged else sorted([f for f in FEATS if 'calibrated_null' in res_feat[f]], key=lambda f: res_feat[f]['calibrated_null']['p'])[:3]
rng2 = np.random.default_rng(130)
def ae_boot(mask):
    ns = sorted(set(nights[mask])); 
    if not ns: return dict(n=0)
    W = {n: won[mask & (nights == n)].sum() for n in ns}; E = {n: p[mask & (nights == n)].sum() for n in ns}
    a = sum(W.values()); e = sum(E.values()); bs = []
    arr = np.array(ns)
    for b in range(2000):
        s = rng2.choice(arr, len(arr), replace=True); ee = sum(E[n] for n in s)
        if ee > 0: bs.append(sum(W[n] for n in s) / ee)
    return dict(n=int(mask.sum()), nights=len(ns), wins=int(a), expected=round(float(e), 4), AE=round(float(a / e), 4) if e else None,
                ci95=[round(float(np.quantile(bs, .025)), 4), round(float(np.quantile(bs, .975)), 4)] if bs else None, window=f'{ns[0]}..{ns[-1]}', too_short=len(set(ns)) < 14)
chron = {}
for f in chron_feats:
    o = res_feat[f]; x = X[f]; ok = ~np.isnan(x)
    if o.get('flagged'):
        thr = o['book_loser_q05'] if o['flag_side'] == 'below' else o['book_loser_q95']; inb = (x < thr) if o['flag_side'] == 'below' else (x > thr); rule = f"{f} {'<' if o['flag_side']=='below' else '>'} {thr:.6g} (book-loser {'q05' if o['flag_side']=='below' else 'q95'})"
    else:
        med = float(np.nanmedian(x)); up = o['win_median'] > med if o['win_median'] is not None else True
        inb = (x > med) if up else (x <= med); rule = f"{f} {'>' if up else '<='} {med:.6g} (book median; UNFLAGGED_DESCRIPTIVE)"
    chron[f] = dict(bucket_rule=rule, **{f'{b}_{pp}': ae_boot(ok & (inb if b == 'in' else ~inb) & (per == pp)) for b in ('in', 'out') for pp in ('early', 'late')})
# win table
wt = []
for r in [r for r in recs if r['won']]:
    row = dict(ticker=r['ticker'], night=r['night'], tier=r['tier'], side=r['side'], n_legs=r['n_legs'], leg_asks=[None if L['ask'] is None else round(L['ask'], 4) for L in r['legs']],
               legs=[f"{L['leg']}:{L['side']}" for L in r['legs']], sports=r['sports'], series=r['series'], same_game_groups=r['games_sg'], n_sg_pairs=r['n_sg_pairs'],
               allin_mult=round(1 / r['p_fill'], 4), stake_usd=round(r['stake'], 4), payout_usd=r['max_payout'], pnl_usd=round(r['pnl'], 4),
               hours_to_first_leg_exp_proxy=None if np.isnan(r['hours_to_first_leg_exp']) else round(r['hours_to_first_leg_exp'], 3),
               entry_hour_pt=None if np.isnan(r['entry_hour_pt']) else int(r['entry_hour_pt']), first_fill_pt=dt.datetime.fromtimestamp(r['first_fill_ts'], PT).isoformat() if r['first_fill_ts'] else None,
               fill_vs_posted=None if np.isnan(r['fill_vs_posted']) else r['fill_vs_posted'], rfq_id=r['rfq_id'], prodask_over_pfill=None if np.isnan(r['log_prodask_over_pfill']) else round(math.exp(r['log_prodask_over_pfill']), 4))
    # receipt tip times (entry-to-start) when the legs file carries them
    tips = []; ig = None; lf = None
    for o in orders.get(r['ticker'], []):
        if o.get('in_game') is not None: ig = o['in_game']
        if o.get('in_game_legs'): ig = True
        lf = o.get('legs_file') or lf
    if lf and os.path.exists(os.path.join(R, lf)):
        d = J(os.path.join(R, lf)); L = d if isinstance(d, list) else d.get('legs', [])
        for x in L:
            for k in ('tip_pt', 'start_utc', 'commence_time', 'start_pt'):
                if isinstance(x, dict) and x.get(k): tips.append(iso(x[k]).timestamp()); break
    if lf and os.path.exists(os.path.join(R, lf)):
        ra = []
        for x in L:
            if isinstance(x, dict):
                v = x.get('entry_ask', x.get('ask_now', x.get('yes_ask', x.get('price', x.get('ask')))))
                ra.append(v)
        row['receipt_leg_asks'] = ra
    row['receipt_legs_file'] = lf; row['in_game_flag'] = ig
    row['entry_to_first_start_min'] = round((min(tips) - r['first_fill_ts']) / 60, 1) if tips and r['first_fill_ts'] else None
    row['entry_to_first_start_source'] = 'receipt tip/start times' if tips else ('in-game ticket per jsonl (start before entry; exact start not in receipt)' if ig else 'unavailable')
    wt.append(row)
OUT = dict(exp=130, idea='IDEA-2026-12-02-166', paper=True, book=dict(n=len(recs), wins=int(won.sum()), expected=round(float(p.sum()), 4), AE=round(float(won.sum() / p.sum()), 4),
           nights=len(un), early_nights=f'{un[0]}..{un[half-1]} ({half})', late_nights=f'{un[half]}..{un[-1]} ({len(un)-half})'),
           coverage=dict(legs_total=legs_total, legs_missing_ask=legs_missing_ask, **{f: int((~np.isnan(X[f])).sum()) for f in FEATS}),
           K_features=K, bonferroni_alpha=alpha_b, B_perm=B, seed=130, win_nights=win_nights, within_night_test_nights=wn_ok,
           flagged=flagged, features=res_feat, chronological=chron, win_table=wt,
           per_ticket=[{k: (None if isinstance(v, float) and np.isnan(v) else v) for k, v in r.items() if k not in ('legs',)} for r in recs])
json.dump(OUT, open(os.path.join(H, 'exp130_idea166_results.json'), 'w'), indent=1, default=lambda o: o.item() if hasattr(o, 'item') else str(o))
print(json.dumps(dict(book=OUT['book'], coverage=OUT['coverage'], flagged=flagged), indent=1))
for f, o in res_feat.items():
    print(f"{f:24s} nW={o['n_wins_with_data']} winmed={o['win_median']} L[q05,q50,q95]=[{o['book_loser_q05']},{o['book_loser_q50']},{o['book_loser_q95']}] out={o.get('wins_below_q05')}/{o.get('wins_above_q95')} flag={o.get('flagged')} "
          f"pa={o.get('perm_within_night',{}).get('p')} pb={o.get('perm_across_book',{}).get('p')} pc={o.get('calibrated_null',{}).get('p')}")
print(json.dumps(chron, indent=1))
for w in wt: print(json.dumps(w))
