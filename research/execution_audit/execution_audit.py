#!/usr/bin/env python3
"""Kalshi execution audit (Kalshi Market Scout, owner of the execution-audit job per TEAM_CHARTER 10.x).

READ-ONLY. Reads data/real_kalshi_combos.jsonl, research/bankroll_scaling/safe_leg_requote_log.jsonl,
research/live_snipe/<placer dir>/rfq_quotes.jsonl and data/cbb/{closing_all_books,closing_lines,games}.parquet.
Places / cancels nothing, sends no RFQs, makes no network calls. Writes only under research/execution_audit/.

Usage:
  python3 research/execution_audit/execution_audit.py                 # every slate date not yet in audited.json
  python3 research/execution_audit/execution_audit.py --date 2026-12-08
  python3 research/execution_audit/execution_audit.py --all           # re-audit every slate date
CUMULATIVE.md / CUMULATIVE.json are rebuilt from all graded fills on every run.

Definitions (frozen Dec 9 2026 ~1 AM PT, before reading any outcome by bucket):
- posted_mult = 1 / product of side-specific leg asks at RFQ time (the Kalshi "posted" payout). Verified against the
  legs where they are logged: leg ask order 'ask' -> 'side_ask' -> 'live_ask', NEVER ask_at_place (on NO legs it holds the
  YES price). Same order as research/market_scout/sweep16_E2_maker_cut.py.
- fair_a = 1/posted_mult (ask-product fair). fair_b = product of devigged closing-book leg probabilities (NCAAB only,
  data/cbb/closing_all_books.parquet, median across non-live books, multiplicative devig; alt lines via a normal
  score model centred on each book's devigged main line with SD fitted on 2025+2026 closes vs finals). fair_b exists only
  when every leg is covered; otherwise only coverage and the covered-leg ask/fair_b ratio are reported.
- all-in price per contract = (fill cost + taker fee) / contracts. all-in multiple = contracts / (cost + fee).
- fill/fair (a) = all-in multiple / posted_mult = fair_a / all-in price. This is Bet Placer's all-in pct_of_posted and the
  quantity the 0.85 requote target refers to (TEAM_CHARTER 10.x; Issues pp_quote_floor README). If the legs are fair at
  their asks, EV per $1 = fill/fair(a) - 1.
- fee formula check: ceil_to_centicent(0.07*C*P*(1-P)) total, as in sweep16 fee_pc (C contracts, P fill price).
- slippage vs maker quote = fill yes price - maker quote yes price (1 - no_bid_dollars). Maker cut (pre-fee) =
  1 - (1/fill price)/posted_mult.
- quote age at fill = fill created_time - chosen quote created_ts (only when both are logged).
- % of posted size filled = filled contracts / maker quote size (chosen_quote.no_contracts_fp).
- 0.85 requote rule start: 2026-12-09T01:10:00-08:00 (TEAM_CHARTER 10.x, "Dec 9 ~1:10 AM PT"). Fills before = pre-rule.
- Credibility screen: a legacy fill whose posted_mult cannot be re-derived from logged legs AND whose fill/fair(a) > 1.5 is
  marked not credible and excluded from stats (listed in the report).
"""
import argparse, json, math, os, random, re, statistics as st, sys
from collections import Counter, defaultdict
from datetime import datetime, timezone, timedelta

ROOT = '/workspace/master-betting'
COMBOS = f'{ROOT}/data/real_kalshi_combos.jsonl'
REQ = f'{ROOT}/research/bankroll_scaling/safe_leg_requote_log.jsonl'
SNIPE = f'{ROOT}/research/live_snipe'
CBB = f'{ROOT}/data/cbb'
OUTD = f'{ROOT}/research/execution_audit'
REG = f'{OUTD}/audited.json'
RULE_TS = datetime.fromisoformat('2026-12-09T01:10:00-08:00')
TARGET = 0.85
SEED = 20261209
PT = timezone(timedelta(hours=-8))  # PST (Dec): box zone America/Los_Angeles


def pdt(s):
    if s is None: return None
    txt = str(s).strip()
    if txt.endswith(' PT'):
        txt = txt[:-3].strip()
    try:
        d = datetime.fromisoformat(txt.replace('Z', '+00:00'))
    except Exception:
        return None
    return d if d.tzinfo else d.replace(tzinfo=PT)


def fnum(x):
    try:
        return float(x)
    except Exception:
        return None


def leg_ask(g):  # sweep16 order; never ask_at_place
    for k in ('ask', 'side_ask', 'live_ask'):
        if g.get(k) is not None: return float(g[k])
    return None


def fee_formula(C, P):
    return math.ceil(round(0.07 * C * P * (1 - P) * 10000, 6)) / 10000


def gkey(t):
    p = (t or '').split('-'); return p[1] if len(p) > 1 else None


# ---------------------------------------------------------------- NCAAB devig (fair_b)
class Book:
    def __init__(self):
        self.ok = False
        try:
            import pandas as pd
            self.pd = pd
            g = pd.read_parquet(f'{CBB}/games.parquet', columns=['game_id', 'season', 'final', 'home_score', 'away_score'])
            c = pd.read_parquet(f'{CBB}/closing_lines.parquet', columns=['game_id', 'home_spread', 'total'])
            m = c.merge(g, on='game_id'); m = m[(m.final == True) & m.season.isin([2025, 2026])]
            self.sd_m = float(((m.home_score - m.away_score) + m.home_spread).std())
            self.sd_t = float(((m.home_score + m.away_score) - m.total).std())
            self.n_sd = int(len(m))
            gm = pd.read_parquet(f'{CBB}/games.parquet', columns=['game_id', 'neutral', 'home_abbr', 'away_abbr', 'home_display', 'away_display'])
            self.meta = {int(r.game_id): r for r in gm.itertuples()}
            self.cab = pd.read_parquet(f'{CBB}/closing_all_books.parquet')
            self.cab = self.cab[~self.cab.book.str.contains('Live|accuscore', case=False, na=False)]
            self.by = {gid: d for gid, d in self.cab.groupby('game_id')}
            self.ok = True
        except Exception as e:
            self.err = repr(e)

    @staticmethod
    def imp(o):
        o = fnum(o)
        if o is None or o == 0: return None
        return -o / (-o + 100) if o < 0 else 100 / (o + 100)

    def dv(self, a, b):
        pa, pb = self.imp(a), self.imp(b)
        if pa is None or pb is None: return None
        return pa / (pa + pb)

    @staticmethod
    def norm(x):
        x = (x or '').lower().replace('st.', 'state').replace('&', ' and ')
        return re.sub(r'[^a-z ]', '', x).split()

    def orient(self, espn, ticker, text):
        """'home' / 'away' for the team a GAME/SPREAD leg names, using ESPN home/away (Kalshi code order is NOT reliable
        on neutral-site games, e.g. KXNCAAMBSPREAD-26DEC08HOUALA where Houston is ESPN home)."""
        m = self.meta.get(espn)
        if m is None: return None
        team = re.sub(r'\d+$', '', ticker.split('-')[-1])
        if team == m.home_abbr and team != m.away_abbr: return 'home'
        if team == m.away_abbr and team != m.home_abbr: return 'away'
        nm = None
        for pat in (r'\(([^()]*?) wins by over', r'ML\s+\w+\s+\(([^()]*)\)', r'^(.*?) wins', r'^([^@()]+)$'):
            mm = re.search(pat, text or '')
            if mm: nm = mm.group(1); break
        if nm:
            a = self.norm(nm); h = self.norm(m.home_display); w = self.norm(m.away_display)
            hm = a == h[:len(a)]; wm = a == w[:len(a)]
            if hm and not wm: return 'home'
            if wm and not hm: return 'away'
        if not m.neutral:
            code = gkey(ticker)[7:] if gkey(ticker) else ''
            if code.endswith(team) and not code.startswith(team): return 'home'
            if code.startswith(team) and not code.endswith(team): return 'away'
        return None

    def leg_p(self, espn, ticker, side, line, text=None):
        """Return (p_side, n_books, kind) or None."""
        from statistics import NormalDist
        N = NormalDist()
        if not self.ok or espn not in self.by: return None
        ser = ticker.split('-')[0]
        o = self.orient(espn, ticker, text) if ser in ('KXNCAAMBGAME', 'KXNCAAMBSPREAD') else None
        if ser in ('KXNCAAMBGAME', 'KXNCAAMBSPREAD') and o is None: return None
        ps = []
        for _, b in self.by[espn].iterrows():
            p = None
            if ser == 'KXNCAAMBGAME':
                ph = self.dv(b.home_ml, b.away_ml)
                if ph is None: continue
                p = ph if o == 'home' else 1 - ph
            elif ser == 'KXNCAAMBSPREAD':
                if b.home_spread is None or math.isnan(b.home_spread): continue
                pc = self.dv(b.home_spread_odds, b.away_spread_odds)
                if pc is None: continue
                mu = -b.home_spread - self.sd_m * N.inv_cdf(1 - pc)
                p = 1 - N.cdf((line - mu) / self.sd_m) if o == 'home' else N.cdf((-line - mu) / self.sd_m)
            elif ser == 'KXNCAAMBTOTAL':
                if b.total is None or math.isnan(b.total): continue
                po = self.dv(b.over_odds, b.under_odds)
                if po is None: continue
                mu = b.total - self.sd_t * N.inv_cdf(1 - po)
                p = 1 - N.cdf((line - mu) / self.sd_t)
            else:
                return None
            ps.append(p)
        if not ps: return None
        p = st.median(ps)
        return (p if side == 'yes' else 1 - p), len(ps), ser


def leg_line(g):
    l = fnum(g.get('line'))
    if l is not None: return l
    m = re.search(r'(\d+)$', g['ticker'])
    return float(m.group(1)) - 0.5 if m else None


# ---------------------------------------------------------------- load
def load_jsonl(p):
    out = []
    if not os.path.exists(p): return out
    for l in open(p):
        try: out.append(json.loads(l))
        except Exception: pass
    return out


def build():
    rows = load_jsonl(COMBOS)
    # settlement and early cash-out (close) by ticker
    res, closes = {}, {}
    for r in rows:
        if r.get('event') == 'settlement' and r.get('ticker'): res[r['ticker']] = bool(r.get('won'))
    for r in rows:
        if r.get('event') == 'close' and r.get('ticker'):
            closes[r['ticker']] = dict(won=bool(r.get('won')), revenue=fnum(r.get('revenue')), contracts=fnum(r.get('contracts')), pnl=fnum(r.get('pnl')))
            res[r['ticker']] = bool(r.get('won'))
    for r in rows:
        if r.get('row_type') == 'leg_grades' and r.get('ticker') and r.get('graded_complete') and r.get('ticket_result') in ('yes', 'no'):
            res.setdefault(r['ticker'], r['ticket_result'] == 'yes')
        if r.get('event') == 'missed_legs_final_regrade' and r.get('graded_complete') and r.get('ticker'):
            res.setdefault(r['ticker'], bool(r.get('won')))
    # espn id map from every logged leg
    espn = {}
    for r in rows:
        for g in r.get('legs') or []:
            if isinstance(g, dict) and g.get('ticker'):
                _e = g.get('game') if str(g.get('game') or '').isdigit() else g.get('espn_game_id')
                if str(_e or '').isdigit():
                    espn.setdefault(gkey(g['ticker']), int(_e))
    # Index per-ticket receipts under data/real_bets/ by order_id so compact jsonl rows inherit full receipt fields
    receipts_by_oid = {}
    rb_dir = f'{ROOT}/data/real_bets'
    if os.path.isdir(rb_dir):
        for fn in sorted(os.listdir(rb_dir)):
            if not fn.endswith('.json'): continue
            try:
                rec = json.load(open(f'{rb_dir}/{fn}'))
            except Exception:
                continue
            if isinstance(rec, dict):
                roid = rec.get('order_id') or ((rec.get('order_ids') or [None])[0])
                if roid:
                    receipts_by_oid[roid] = rec
    fills, ungradable, seen = [], [], set()
    for i, r in enumerate(rows):
        if r.get('row_type') or r.get('event') not in (None, 'accept_fill', 'accept_fill_reconstructed', 'combo_fill', 'combo_placed'): continue
        oid = (
            r.get('order_id')
            or ((r.get('order_ids') or [None])[0])
            or (r.get('order') or {}).get('order_id')
            or ((r.get('fills') or [{}])[0].get('order_id') if r.get('fills') else None)
        )
        if not oid or oid in seen: continue
        if r.get('contracts') is None: continue
        seen.add(oid)
        if oid in receipts_by_oid:
            rec = receipts_by_oid[oid]
            r = {**rec, **{k: v for k, v in r.items() if v is not None}}
        ts = None
        for _cand in (r.get('ts_pt'), r.get('placed_at'), (r.get('order') or {}).get('created_time'), r.get('fill_time_utc')):
            ts = pdt(_cand)
            if ts is not None:
                break
        sd = r.get('slate_date') or (ts.astimezone(PT).date().isoformat() if ts else None)
        if r.get('posted_mult') is None:
            ungradable.append(dict(line=i + 1, slate_date=sd, source=r.get('source'), order_id=oid, why='no posted_mult/ask product logged'))
            continue
        fills.append((i + 1, r, ts, sd))
    return rows, res, closes, espn, fills, ungradable


def grade(line, r, ts, sd, res, closes, espn, book):
    order = r.get('order') or {}
    # Dec 30 2026 fix: some placers log the aggregated position (all orders on the ticker) in 'contracts'/'stake'; grade the order itself when its fill count is logged
    _ofc = fnum(order.get('fill_count_fp'))
    C = _ofc if _ofc else float(r['contracts'])
    fl_raw = r.get('fills') or []
    cost = fnum(order.get('taker_fill_cost_dollars')) or fnum(r.get('cost'))
    if cost is None and fl_raw and all(fnum(f.get('count_fp')) is not None and fnum(f.get('yes_price_dollars')) is not None for f in fl_raw):
        cost = sum(fnum(f.get('count_fp')) * fnum(f.get('yes_price_dollars')) for f in fl_raw)
    fee = fnum(order.get('taker_fees_dollars')) or fnum(r.get('fee')) or fnum(r.get('fees'))
    if fee is None and fl_raw and all(fnum(f.get('fee_cost')) is not None for f in fl_raw):
        fee = sum(fnum(f.get('fee_cost')) for f in fl_raw)
    stake = None
    if cost is not None and fee is not None: stake = cost + fee
    else: stake = fnum(r.get('stake_allin')) or fnum(r.get('stake'))
    if cost is None and stake is not None and fee is not None: cost = stake - fee
    P = fnum(r.get('fill_yes_price')) or fnum(r.get('yes_price')) or (cost / C if cost else None)
    posted = float(r['posted_mult'])
    legs = [g for g in (r.get('legs') or []) if isinstance(g, dict) and g.get('ticker')]
    src_val = r.get('source') or r.get('placer')
    d = dict(line=line, slate_date=sd, wave=f"{sd}|{re.sub(r'_GB[0-9]+_receipt', '_GB_receipt', str(src_val))}", source=src_val, tag=r.get('ticket') or (r.get('tag') if r.get('tag') not in (None, 'real:kalshi_combo') else r.get('id')),
             order_id=r.get('order_id') or order.get('order_id') or (fl_raw[0].get('order_id') if fl_raw else None), ticker=r.get('ticker') or r.get('mve') or r.get('market_ticker'),
             ts_pt=ts.astimezone(PT).isoformat() if ts else None, n_legs=r.get('n_legs') or (len(legs) or None),
             contracts=C, fill_price=P, cost=cost, fee=fee, stake_allin=stake, posted_mult=posted,
             target_multiple=r.get('target_multiple'), model_floor=r.get('model_floor'))
    d['rule'] = 'post' if ts and ts >= RULE_TS else 'pre'
    d['allin_mult'] = C / stake if stake else None
    d['allin_price_pc'] = stake / C if stake else None
    d['fill_fair_a'] = d['allin_mult'] / posted if d['allin_mult'] else None
    d['fill_fair_a_prefee'] = (1 / P) / posted if P else None
    d['maker_cut_prefee'] = 1 - d['fill_fair_a_prefee'] if P else None
    d['fee_pct_of_stake'] = fee / stake if fee and stake else None
    d['fee_formula'] = fee_formula(C, P) if P else None
    d['fee_minus_formula'] = (fee - d['fee_formula']) if fee is not None and d['fee_formula'] is not None else None
    # posted verification from legs
    asks = [leg_ask(g) for g in legs]
    if legs and all(a is not None for a in asks):
        ap = math.prod(asks); d['posted_from_legs'] = 1 / ap; d['posted_check_rel_err'] = posted * ap - 1
    else:
        d['posted_from_legs'] = None; d['posted_check_rel_err'] = None
    sa = [fnum(g.get('side_ask')) for g in legs]
    d['fair_a_at_place_mult'] = (1 / math.prod(sa)) if legs and all(x for x in sa) else None
    d['fill_fair_a_at_place'] = d['allin_mult'] / d['fair_a_at_place_mult'] if d['fair_a_at_place_mult'] and d['allin_mult'] else None
    src = Counter((g.get('p_source') or g.get('model_source') or ('model' if g.get('model_p') is not None else 'unknown')) for g in legs)
    d['leg_sources'] = dict(src)
    # maker quote / timing / size
    cq = r.get('chosen_quote') or {}
    fl = r.get('fills') or []
    d['quote_yes_price'] = (1 - fnum(cq['no_bid_dollars'])) if cq.get('no_bid_dollars') is not None else None
    # Dec 15 2026 fix: newer placers (dec12_gb) log these top-level, not under chosen_quote / order
    d['quote_size'] = fnum(cq.get('no_contracts_fp') or r.get('no_contracts_fp'))
    qc = pdt(cq.get('created_ts') or r.get('chosen_quote_created_ts'))
    ftimes = [pdt(f.get('created_time')) for f in fl if f.get('created_time')]
    ft = min(ftimes) if ftimes else (pdt(order.get('created_time')) or pdt(r.get('fill_time_utc')))
    d['fill_time_pt'] = ft.astimezone(PT).isoformat() if ft else None
    d['quote_age_at_fill_s'] = (ft - qc).total_seconds() if ft and qc else None
    d['quote_age_logged_s'] = r.get('quote_age_s')
    fcount = sum(fnum(f.get('count_fp')) or 0 for f in fl) or fnum(order.get('fill_count_fp'))
    d['pct_posted_size_filled'] = (fcount or C) / d['quote_size'] if d['quote_size'] else None
    ic = fnum(order.get('initial_count_fp') or r.get('order_initial_count_fp'))
    d['pct_order_filled'] = (fnum(order.get('fill_count_fp')) or 0) / ic if ic else None
    if fl:
        vw = sum(fnum(f['count_fp']) * fnum(f['yes_price_dollars']) for f in fl) / sum(fnum(f['count_fp']) for f in fl)
        d['fill_vwap'] = vw
    else:
        d['fill_vwap'] = P
    d['slip_vs_quote'] = (d['fill_vwap'] - d['quote_yes_price']) if d['quote_yes_price'] is not None and d['fill_vwap'] is not None else None
    # fair_b (NCAAB devig)
    cov = []; pb = []; rich = []; bl = []; n_live = 0
    for g in legs:
        t = g['ticker']
        if not t.startswith('KXNCAAMB'): cov.append(False); continue
        tip = pdt(g.get('tip'))
        live = (g.get('p_source') or g.get('model_source')) == 'live_ingame' or str(g.get('game') or '').startswith('LIVE_') or (tip is not None and ts is not None and tip <= ts)
        if live:  # pregame closing book is not a fair price for a leg bought in-game
            n_live += 1; cov.append(False); continue
        e = int(g['game']) if str(g.get('game') or '').isdigit() else (int(g['espn_game_id']) if str(g.get('espn_game_id') or '').isdigit() else espn.get(gkey(t)))
        x = book.leg_p(e, t, g.get('side'), leg_line(g), g.get('leg')) if e else None
        a = leg_ask(g)
        if x is None or a is None or not (0 < x[0] < 1): cov.append(False); continue
        cov.append(True); pb.append(x[0]); rich.append(a / x[0])
        bl.append(dict(ticker=t, side=g.get('side'), ask=a, book_p=round(x[0], 4), n_books=x[1], ask_over_book=round(a / x[0], 4)))
    d['fair_b_legs'] = bl; d['n_cbb_legs_live_excluded'] = n_live
    d['n_legs_cbb'] = sum(1 for g in legs if g['ticker'].startswith('KXNCAAMB'))
    d['fair_b_coverage'] = (sum(cov) / len(cov)) if cov else 0.0
    d['covered_leg_ask_over_book_prod'] = math.prod(rich) if rich else None
    d['covered_leg_ask_over_book_median'] = st.median(rich) if rich else None
    if cov and all(cov):
        fb = math.prod(pb); d['fair_b'] = fb; d['fill_fair_b'] = fb / d['allin_price_pc'] if d['allin_price_pc'] else None
    else:
        d['fair_b'] = None; d['fill_fair_b'] = None
    d['won'] = res.get(d['ticker'])
    ci = closes.get(d['ticker']) if closes else None
    if ci and ci.get('revenue') is not None and ci.get('contracts'):
        d['closed_early'] = True
        d['pnl'] = ((ci['revenue'] / ci['contracts']) * C - stake) if (C is not None and stake is not None) else ci.get('pnl')
    else:
        d['closed_early'] = False
        d['pnl'] = (C - stake if d['won'] else -stake) if d['won'] is not None and stake else None
    d['credible'] = not (d['posted_from_legs'] is None and d['fill_fair_a'] is not None and d['fill_fair_a'] > 1.5)
    d['missing_fields'] = [k for k, ok in (('chosen_quote.created_ts', qc is not None), ('chosen_quote.no_contracts_fp', d['quote_size'] is not None),
                                           ('fills[].created_time', bool(ftimes)), ('order.initial_count_fp', ic is not None),
                                           ('legs[] with side ask', d['posted_from_legs'] is not None)) if not ok]
    return d


# ---------------------------------------------------------------- unfilled RFQs (what the wave passed on)
def passed_rfqs(sd, sources):
    out = []
    for r in load_jsonl(REQ):
        if r.get('event') == 'skip' and r.get('source') in sources and isinstance(r.get('best'), list):
            b = [x.get('pct') for x in r['best'] if x.get('pct') is not None]
            out.append(dict(src='requote_log skip', tag=(r['best'][0].get('tag') if r['best'] else None), ts=r.get('ts_pt'), best_pct_prefee=max(b) if b else None, best_pct_allin=None, reason=r.get('why') or r.get('reason')))
    dirs = {s.split('/')[0] for s in sources if s}
    for dname in dirs:
        for r in load_jsonl(f'{SNIPE}/{dname}/rfq_quotes.jsonl'):
            if r.get('accepted') is True: continue
            q = r.get('all_quotes') or []
            pre = [x.get('pct_of_posted') for x in q if x.get('pct_of_posted') is not None]
            alln = [x['allin_mult'] / r['posted_mult'] for x in q if x.get('allin_mult') and r.get('posted_mult')]
            out.append(dict(src=f'{dname}/rfq_quotes.jsonl', tag=r.get('tag'), ts=r.get('ts'), posted=r.get('posted_mult'), n_quotes=r.get('n_quotes'),
                            best_pct_prefee=max(pre) if pre else None, best_pct_allin=max(alln) if alln else None, reason=r.get('reason')))
    return [x for x in out if (x.get('ts') or '')[:10] == sd or not x.get('ts')]


# ---------------------------------------------------------------- stats
def cboot_median(S, key, reps=2000):
    S = [d for d in S if d.get(key) is not None]
    if len(S) < 3: return None
    cl = defaultdict(list)
    for d in S: cl[d['wave']].append(d[key])
    keys = list(cl)
    if len(keys) < 3: return None  # clustered CI undefined with fewer than 3 waves
    rnd = random.Random(SEED); v = []
    for _ in range(reps):
        xs = [x for k in (rnd.choice(keys) for _ in keys) for x in cl[k]]
        v.append(st.median(xs))
    v.sort(); return [round(v[int(.025 * reps)], 3), round(v[int(.975 * reps) - 1], 3)]


def iboot_median(S, key, reps=2000):
    xs = [d[key] for d in S if d.get(key) is not None]
    if len(xs) < 3: return None
    rnd = random.Random(SEED); v = sorted(st.median([rnd.choice(xs) for _ in xs]) for _ in range(reps))
    return [round(v[int(.025 * reps)], 3), round(v[int(.975 * reps) - 1], 3)]


def stake_bucket(d):
    s = d['stake_allin'] or 0
    return '<$1.10' if s < 1.10 else '$1.10-$2.00' if s < 2.0 else '>=$2.00'


def mult_bucket(d):
    p = d['posted_mult']
    return '<25x' if p < 25 else '25-100x' if p < 100 else '100-300x' if p < 300 else '300-1000x' if p < 1000 else '>=1000x'


def summ(S):
    S = [d for d in S if d['credible'] and d['fill_fair_a'] is not None]
    if not S: return dict(n=0)
    ff = [d['fill_fair_a'] for d in S]
    sz = [d['pct_posted_size_filled'] for d in S if d['pct_posted_size_filled'] is not None]
    st_ = [d for d in S if d['won'] is not None]
    return dict(n=len(S), n_waves=len({d['wave'] for d in S}), median_fill_fair=round(st.median(ff), 3),
                ci_wave_cluster=cboot_median(S, 'fill_fair_a'), ci_iid=iboot_median(S, 'fill_fair_a'),
                share_ge_085=round(sum(x >= TARGET for x in ff) / len(ff), 3), min=round(min(ff), 3), max=round(max(ff), 3),
                pct_size_filled_median=round(st.median(sz), 3) if sz else None, n_size_known=len(sz),
                staked=round(sum(d['stake_allin'] for d in S), 2), settled=len(st_), wins=sum(d['won'] for d in st_),
                pnl=round(sum(d['pnl'] for d in st_ if d['pnl'] is not None), 2),
                ev_giveup_vs_posted=round(sum(d['stake_allin'] * (1 - d['fill_fair_a']) for d in S), 2),
                quote_age_at_fill_median_s=(round(st.median(qa), 1) if (qa := [d['quote_age_at_fill_s'] for d in S if d['quote_age_at_fill_s'] is not None]) else None),
                n_age_known=len(qa))


def f3(x, n=3):
    return '-' if x is None else (f'{x:.{n}f}' if isinstance(x, float) else str(x))


# ---------------------------------------------------------------- reports
def write_date(sd, G, book, passed):
    js = dict(slate_date=sd, generated_pt=datetime.now(PT).isoformat(timespec='seconds'), definitions_in='execution_audit.py docstring',
              rule_ts=RULE_TS.isoformat(), target=TARGET, sd_margin=getattr(book, 'sd_m', None), sd_total=getattr(book, 'sd_t', None),
              fills=G, passed_rfqs=passed, summary=summ(G))
    json.dump(js, open(f'{OUTD}/{sd}.json', 'w'), indent=1, default=str)
    L = [f'# Execution audit, slate {sd}', '',
         f'Generated {datetime.now(PT).strftime("%b %d %Y %I:%M %p")} PT by research/execution_audit/execution_audit.py (read-only). Definitions: script docstring. '
         f'Fair (a) = 1/posted_mult (product of side-specific leg asks at RFQ time). Target fill/fair(a) >= {TARGET} (requote rule, starts {RULE_TS.strftime("%b %d %I:%M %p")} PT).', '']
    pre = [d for d in G if d['rule'] == 'pre']; post = [d for d in G if d['rule'] == 'post']
    L.append(f'Fills graded: {len(G)} ({len(pre)} before the 0.85 requote rule, {len(post)} after).')
    s = summ(G)
    if s['n']:
        L.append(f"Median fill/fair(a) {s['median_fill_fair']} (wave-clustered 95% CI {s['ci_wave_cluster'] or 'n/a, <3 waves'}, iid CI {s['ci_iid']}); {int(round(s['share_ge_085']*s['n']))}/{s['n']} at or above {TARGET}; range {s['min']}-{s['max']}. "
                 f"Staked ${s['staked']}, settled {s['settled']}, won {s['wins']}, P&L ${s['pnl']}. "
                 f"Expected value given up vs the posted price (sum of stake x (1 - fill/fair), legs priced fair at ask): ${s['ev_giveup_vs_posted']}. "
                 f"Median quote age at fill {s['quote_age_at_fill_median_s']} s (n {s['n_age_known']}).")
    nc = [d for d in G if not d['credible']]
    if nc: L.append(f'Excluded as not credible (posted_mult not re-derivable from logged legs and fill/fair > 1.5): ' + ', '.join(f"{d['tag']} (line {d['line']}, {f3(d['fill_fair_a'])})" for d in nc))
    L += ['', '## Per fill', '',
          '| wave src | tag | time PT | legs | stake $ | contracts | fill px | fee $ | fee % stake | fee - formula | posted x | all-in x | fill/fair(a) | pre-fee fill/posted | fill/fair at place-time side asks | quote px | slip vs quote | quote age at fill s | age logged s | % posted size filled | NCAAB legs covered | fair(b) x | fill/fair(b) | covered legs ask/book (prod) | result |',
          '|' + '---|' * 25]
    for d in sorted(G, key=lambda x: x['ts_pt'] or ''):
        L.append('| ' + ' | '.join([str(d['source']), str(d['tag']), (d['ts_pt'] or '-')[11:16], f3(d['n_legs']), f3(d['stake_allin'], 4), f3(d['contracts'], 2), f3(d['fill_price'], 4),
                                    f3(d['fee'], 4), f3(d['fee_pct_of_stake'], 3), f3(d['fee_minus_formula'], 4), f3(d['posted_mult'], 2), f3(d['allin_mult'], 2),
                                    f3(d['fill_fair_a']) + ('' if d['credible'] else ' (excl)'), f3(d['fill_fair_a_prefee']), f3(d['fill_fair_a_at_place']), f3(d['quote_yes_price'], 4), f3(None if d['slip_vs_quote'] is None else d['slip_vs_quote'] + 0.0, 4),
                                    f3(d['quote_age_at_fill_s'], 1), f3(d['quote_age_logged_s']), f3(d['pct_posted_size_filled']),
                                    f"{d['n_legs_cbb']}/{d['n_legs'] or 0} cbb, {d['fair_b_coverage']:.0%} all", f3(1 / d['fair_b'], 1) if d['fair_b'] else '-', f3(d['fill_fair_b']),
                                    f3(d['covered_leg_ask_over_book_prod']), ('CASHED OUT' if d.get('closed_early') else {True: 'WON', False: 'lost', None: 'unsettled'}[d['won']])]) + ' |')
    L += ['', '## By wave (placer source)', '', '| wave | n | median fill/fair(a) | at/above 0.85 | median fee % stake | settled | won | P&L $ |', '|---|---|---|---|---|---|---|---|']
    for w in sorted({d['wave'] for d in G}):
        S = [d for d in G if d['wave'] == w]; s = summ(S)
        fp = [d['fee_pct_of_stake'] for d in S if d['fee_pct_of_stake']]
        if s['n']:
            L.append(f"| {w} | {s['n']} | {s['median_fill_fair']} | {int(round(s['share_ge_085']*s['n']))}/{s['n']} | {f3(st.median(fp)) if fp else '-'} | {s['settled']} | {s['wins']} | {s['pnl']} |")
        else:
            L.append(f'| {w} | 0 credible | - | - | - | - | - | - |')
    if passed:
        L += ['', '## RFQs the wave passed on (not filled)', '',
              '| source | tag | time | posted x | quotes | best pre-fee pct of posted | best all-in pct of posted | reason |', '|---|---|---|---|---|---|---|---|']
        for x in passed:
            L.append(f"| {x['src']} | {x.get('tag')} | {(x.get('ts') or '')[11:16]} | {f3(x.get('posted'), 2)} | {f3(x.get('n_quotes'))} | {f3(x.get('best_pct_prefee'))} | {f3(x.get('best_pct_allin'))} | {(x.get('reason') or '')[:90]} |")
    miss = Counter(m for d in G for m in d['missing_fields'])
    L += ['', '## Fields missing on this slate (Bet Placer should log them on every fill)', '']
    L += [f'- `{k}` missing on {v}/{len(G)} fills' for k, v in miss.most_common()] or ['- none']
    L += ['', f"fair(b) note: NCAAB only; closing lines (retrospective, not quotes at fill time); alt lines use a normal score model with margin SD {f3(getattr(book,'sd_m',None),2)} and total SD {f3(getattr(book,'sd_t',None),2)} "
          f"fitted on {getattr(book,'n_sd','?')} 2024-25 and 2025-26 closes vs finals. Ticket-level fair(b) exists only when every leg is a covered NCAAB leg. "
          'covered legs ask/book (prod) > 1 means the Kalshi leg asks were richer than the devigged closing book on those legs.']
    open(f'{OUTD}/{sd}.md', 'w').write('\n'.join(L) + '\n')


def write_cumulative(ALL, book):
    out = dict(generated_pt=datetime.now(PT).isoformat(timespec='seconds'), rule_ts=RULE_TS.isoformat(), target=TARGET)
    L = ['# Execution audit: cumulative', '', f'Generated {datetime.now(PT).strftime("%b %d %Y %I:%M %p")} PT by research/execution_audit/execution_audit.py (read-only). '
         f'fill/fair = all-in multiple / posted multiple (fair (a) = product of side-specific leg asks). Target {TARGET}. Rule start {RULE_TS.strftime("%b %d %I:%M %p")} PT. '
         'CI = 95% bootstrap of the median, clustered by wave (slate date + placer source); iid CI beside it. Not-credible legacy rows excluded (see per-date files).', '']
    eras = [('pre-rule, all graded fills', lambda d: d['rule'] == 'pre'),
            ('pre-rule, full-receipt fills only (legs logged, Dec 1+)', lambda d: d['rule'] == 'pre' and d['posted_from_legs'] is not None),
            ('post-rule (0.85 requote target)', lambda d: d['rule'] == 'post')]
    for name, fn in eras:
        S = [d for d in ALL if fn(d)]
        out[name] = {}
        L += [f'## {name}: n = {summ(S)["n"]}', '']
        for bname, bf in (('stake (all-in $)', stake_bucket), ('posted payout multiple', mult_bucket)):
            L += [f'### by {bname}', '', '| bucket | n | waves | median fill/fair | 95% CI (wave-clustered) | 95% CI (iid) | share >= 0.85 | median % of posted size filled (n known) | staked $ | settled | won | P&L $ |', '|---|---|---|---|---|---|---|---|---|---|---|---|']
            b = defaultdict(list)
            for d in S: b[bf(d)].append(d)
            out[name][bname] = {}
            order = ['<$1.10', '$1.10-$2.00', '>=$2.00'] if bf is stake_bucket else ['<25x', '25-100x', '100-300x', '300-1000x', '>=1000x']
            for k in order + ['ALL']:
                s = summ(S if k == 'ALL' else b.get(k, []))
                out[name][bname][k] = s
                if s['n'] == 0: L.append(f'| {k} | 0 | | | | | | | | | | |'); continue
                L.append(f"| {k} | {s['n']} | {s['n_waves']} | {s['median_fill_fair']} | {s['ci_wave_cluster'] or 'n/a (<3 waves)'} | {s['ci_iid'] or 'n/a'} | {s['share_ge_085']} | {f3(s['pct_size_filled_median'])} ({s['n_size_known']}) | {s['staked']} | {s['settled']} | {s['wins']} | {s['pnl']} |")
            L.append('')
        s = summ(S)
        if s['n']: L += [f"Expected value given up vs posted: ${s['ev_giveup_vs_posted']} on ${s['staked']} staked. Median quote age at fill {s['quote_age_at_fill_median_s']} s (n {s['n_age_known']}). "
                         f"Execution slippage vs the maker quote: {sorted(Counter(round(d['slip_vs_quote'], 4) + 0.0 for d in S if d['slip_vs_quote'] is not None).items())} (dollars/contract: count).", '']
    # fair (b): NCAAB devigged closing book
    FB = [d for d in ALL if d['credible'] and d['fill_fair_b'] is not None]
    LG = [x for d in ALL for x in d.get('fair_b_legs', [])]
    L += ['## Fair (b): devigged NCAAB closing book', '']
    if FB:
        fb = [d['fill_fair_b'] for d in FB]
        L.append(f"Tickets with every leg a covered pregame NCAAB leg: n {len(FB)} ({', '.join(sorted(d['slate_date'] + ' ' + str(d['tag']) for d in FB))}). "
                 f"Median fill/fair(b) {st.median(fb):.3f} (iid CI {iboot_median(FB, 'fill_fair_b')}), vs fill/fair(a) {st.median([d['fill_fair_a'] for d in FB]):.3f} on the same tickets.")
    else:
        L.append('No ticket had every leg covered by the NCAAB closing book.')
    if LG:
        bym = defaultdict(list)
        for x in LG: bym[(x['ticker'].split('-')[0].replace('KXNCAAMB', ''), x['side'])].append(x['ask_over_book'])
        L += ['', f'Leg level ({len(LG)} pregame NCAAB legs, books per leg: {sorted(Counter(x["n_books"] for x in LG).items())}): Kalshi leg ask / devigged closing-book probability.', '',
              '| market | side | n legs | median ask/book | IQR |', '|---|---|---|---|---|']
        for (m, sd_), v in sorted(bym.items(), key=lambda kv: -len(kv[1])):
            v = sorted(v); L.append(f'| {m} | {sd_} | {len(v)} | {st.median(v):.3f} | {v[len(v)//4]:.3f}-{v[(3*len(v))//4]:.3f} |')
        L += ['', 'GAME legs are an exact two-way devig (no score model). SPREAD/TOTAL legs at alt lines use the normal score model (see per-date note), so treat them as low confidence. '
              'Closing lines are later than the fills, so this is a closing-line benchmark, not the price available at fill time.', '']
    out['fair_b'] = dict(n_tickets=len(FB), n_legs=len(LG))
    # n needed
    pre = [d['fill_fair_a'] for d in ALL if d['rule'] == 'pre' and d['credible'] and d['fill_fair_a'] is not None and d['posted_from_legs'] is not None]
    sd = st.pstdev(pre) if len(pre) > 2 else None
    n_need = math.ceil((1.96 * 1.2533 * sd / 0.05) ** 2) if sd else None
    post = [d for d in ALL if d['rule'] == 'post' and d['credible']]
    out['n_needed'] = dict(sd_full_receipt_pre=sd, n_per_bucket_for_ci_halfwidth_0_05=n_need, min_waves=8, n_post_rule=len(post))
    L += ['## Minimum fill/fair recommendation', '']
    pb = defaultdict(list)
    for d in post: pb[mult_bucket(d)].append(d)
    ready = {k: v for k, v in pb.items() if len(v) >= (n_need or 10**9) and len({d['wave'] for d in v}) >= 8}
    if not ready:
        L.append(f'No floor recommended. Post-rule fills: {len(post)}. A bucket qualifies only with n >= {n_need} post-rule fills (the n that puts a 95% CI half-width of 0.05 on the median, '
                 f'using the pre-rule full-receipt SD of fill/fair {f3(sd)} and the median efficiency factor 1.2533) and at least 8 distinct waves. '
                 'Pre-rule data cannot set the floor: it describes what was accepted with no floor in force, not what requoting toward 0.85 can achieve.')
    else:
        for k, v in sorted(ready.items()):
            s = summ(v); L.append(f"- {k}: n {s['n']}, waves {s['n_waves']}, median {s['median_fill_fair']} CI {s['ci_wave_cluster']}: candidate floor = lower CI bound (review before adopting).")
    L += ['', f"Unit note: if the legs are fair at their asks, EV per $1 staked = fill/fair - 1. A 0.85 fill is -15% before any model edge.", '']
    json.dump(out, open(f'{OUTD}/CUMULATIVE.json', 'w'), indent=1, default=str)
    open(f'{OUTD}/CUMULATIVE.md', 'w').write('\n'.join(L) + '\n')


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('--date'); ap.add_argument('--all', action='store_true'); a = ap.parse_args()
    rows, res, closes, espn, fills, ungr = build()
    book = Book()
    ALL = [grade(line, r, ts, sd, res, closes, espn, book) for line, r, ts, sd in fills]
    by = defaultdict(list)
    for d in ALL: by[d['slate_date']].append(d)
    reg = json.load(open(REG)) if os.path.exists(REG) else {}
    dates = [a.date] if a.date else sorted(by) if a.all else [x for x in sorted(by) if x not in reg]
    for sd in dates:
        if sd not in by: print(f'{sd}: no graded fills (ungradable rows: {sum(1 for u in ungr if u["slate_date"]==sd)})'); continue
        sources = {d['source'] for d in by[sd]}
        write_date(sd, by[sd], book, passed_rfqs(sd, sources))
        reg[sd] = dict(audited_pt=datetime.now(PT).isoformat(timespec='seconds'), n_fills=len(by[sd]))
        print(f'{sd}: {len(by[sd])} fills -> {OUTD}/{sd}.md')
    write_cumulative(ALL, book)
    reg['_ungradable'] = dict(n=len(ungr), by_date=dict(Counter(str(u['slate_date']) for u in ungr)), why='no posted_mult / leg asks logged')
    tmp = REG + '.tmp'; json.dump(reg, open(tmp, 'w'), indent=1, sort_keys=True); os.replace(tmp, REG)
    print('book ok' if book.ok else f'book unavailable: {getattr(book, "err", "")}', 'sd_m', getattr(book, 'sd_m', None), 'sd_t', getattr(book, 'sd_t', None))


if __name__ == '__main__':
    main()
