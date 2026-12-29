"""Exp 211 V-281a per-slate gap8 freeze (IDEA-281). PAPER ONLY. Reads data/real_kalshi_combos.jsonl read-only; writes only new files here.
Usage: python3 exp211_freeze_gap8.py --slate YYYY-MM-DD [--grade]
FREEZE (default): refuses if exp211_IDEA281_<slate>_gap8_list.json already exists (a frozen list is never rewritten).
  Pool = legs of filled tickets: rows with event == 'accept_fill' and slate_date == slate.
  Unique leg = (ticker, side). Feature snapshot = the occurrence on the EARLIEST-placed ticket (min ts_pt) carrying the leg;
    every occurrence's model_p / side_ask / p_adj / cal_use is stored so snapshot disagreement is visible.
  gap8      = model_p - side_ask >= .08 (1e-9 tolerance).
  gap_src   = which of model_p, p_adj, cal_use individually exceed side_ask by >= .08 (IDEA-278 question).
  IDEA-278 miss-removal signal R278 = gap8 AND side_ask < .80.
  Settlement status at lock time per ticket: settlement/close rows and missed_legs_final_regrade rows in the combos ledger that
    reference the ticket (ticker/order_id/tag), legs present in forward_tracker/results.jsonl, and legs whose tip has passed.
GRADE (--grade): reads the frozen list (never re-derives membership), joins outcomes from the final regrades of those tickets
  (missed/voided legs), computes the spec's statistics, appends one row to exp211_ledger_281_log.jsonl. One look per slate.
Fee: logged per-leg 'fee' (0.07*p*(1-p) unrounded, as on the receipts). Bootstrap: game-clustered, B=2000, seed 20261208, 90% CI."""
import sys, os, json, hashlib, argparse, datetime, collections
H = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(H, '..', '..'))
COMBOS = os.path.join(ROOT, 'data', 'real_kalshi_combos.jsonl'); FTRES = os.path.join(ROOT, 'research', 'forward_tracker', 'results.jsonl')
import numpy as np
TOL = 1e-9; GAP = 0.08

MON = ['jan','feb','mar','apr','may','jun','jul','aug','sep','oct','nov','dec']
def list_path(slate): return os.path.join(H, f"exp211_IDEA281_{MON[int(slate[5:7])-1]}{slate[8:10]}_gap8_list.json")
def now(): return datetime.datetime.now().astimezone()
def rows(): return [json.loads(l) for l in open(COMBOS) if l.strip()]
def sha(p): return hashlib.sha256(open(p, 'rb').read()).hexdigest()
def lst(x):
    if isinstance(x, list): return x
    try:
        import ast; return ast.literal_eval(x) if isinstance(x, str) else []
    except Exception: return []
def game_of(l):
    parts = str(l.get('ticker') or '').split('-')
    return (parts[1] if len(parts) > 1 else '') 

def settle_status(R, tickets):
    res = set()
    if os.path.exists(FTRES):
        for l in open(FTRES):
            try:
                t = json.loads(l)
                if t.get('status') == 'finalized' and t.get('result') in ('yes', 'no'): res.add(t['ticker'])
            except Exception: pass
    t0 = now(); out = []
    for r in tickets:
        ids = {x for x in (r.get('ticker'), r.get('order_id')) if x}  # NOT tag: tags are reused across slates
        st = [x for x in R if x.get('event') in ('settlement', 'close') and any(x.get(k) in ids for k in ('ticker', 'order_id', 'tag'))]
        rg = [x for x in R if x.get('event') == 'missed_legs_final_regrade' and any(x.get(k) in ids for k in ('ticker', 'order_id', 'tag'))]
        tips = []
        for l in r['legs']:
            try: tips.append(datetime.datetime.fromisoformat(l['tip']))
            except Exception: pass
        out.append(dict(tag=r['tag'], ticker=r['ticker'], order_id=r.get('order_id'), n_legs=len(r['legs']), placed_ts_pt=r.get('ts_pt'),
                        settlement_or_close_rows=len(st), final_regrade_rows=len(rg),
                        regrade_complete=bool(rg and str(rg[-1].get('graded_complete')) == 'True' and str(rg[-1].get('n_unfinalized')) in ('0', '0.0')),
                        legs_in_tracker_results=sum(l['ticker'] in res for l in r['legs']), legs_tipped=sum(t <= t0 for t in tips),
                        first_tip_pt=min(tips).astimezone().isoformat(timespec='minutes') if tips else None,
                        last_tip_pt=max(tips).astimezone().isoformat(timespec='minutes') if tips else None,
                        ticket_status='SETTLED' if st else ('REGRADED' if rg else 'UNSETTLED (no settlement/close/regrade row)')))
    return out

def freeze(slate):
    outp = list_path(slate)
    if os.path.exists(outp): print(json.dumps(dict(refused='frozen list exists', path=outp))); return
    lock = now(); R = rows()
    tk = [r for r in R if r.get('event') == 'accept_fill' and r.get('slate_date') == slate]
    tk.sort(key=lambda r: r.get('ts_pt') or '')
    occ = collections.OrderedDict()
    for r in tk:
        for l in r['legs']: occ.setdefault((l['ticker'], str(l['side']).lower()), []).append((r.get('ts_pt') or '', r['tag'], l))
    legs = []
    for (tkr, side), v in occ.items():
        v.sort(key=lambda x: x[0]); l = v[0][2]; a = l.get('side_ask')
        def g(p): return bool(l.get(p) is not None and a is not None and l[p] - a >= GAP - TOL)
        gap8 = g('model_p')
        flags_all = [bool(x[2].get('model_p') is not None and x[2].get('side_ask') is not None and x[2]['model_p'] - x[2]['side_ask'] >= GAP - TOL) for x in v]
        legs.append(dict(ticker=tkr, side=side, sport=l.get('sport'), market=l.get('market'), leg=l.get('leg'), line=l.get('line'), game=game_of(l), tip=l.get('tip'),
                         tickets=sorted({x[1] for x in v}), snapshot_ticket=v[0][1], snapshot_ts_pt=v[0][0],
                         model_p=l.get('model_p'), p_adj=l.get('p_adj'), cal_p=l.get('cal_p'), cal_use=l.get('cal_use'), side_ask=a, ask=l.get('ask'), fee=l.get('fee'),
                         gap_model=None if l.get('model_p') is None or a is None else round(l['model_p'] - a, 6),
                         gap_padj=None if l.get('p_adj') is None or a is None else round(l['p_adj'] - a, 6),
                         gap_cal_use=None if l.get('cal_use') is None or a is None else round(l['cal_use'] - a, 6),
                         gap8=gap8, gap_src=[p for p in ('model_p', 'p_adj', 'cal_use') if g(p)],
                         gap8_any_occurrence=any(flags_all), gap8_all_occurrences=all(flags_all),
                         R278=bool(gap8 and a is not None and a < 0.80)))
    legs.sort(key=lambda d: (not d['gap8'], d['sport'] or '', d['ticker'], d['side']))
    st = settle_status(R, tk)
    g8 = [d for d in legs if d['gap8']]
    summ = dict(filled_tickets=len(tk), ticket_tags=[r['tag'] for r in tk], ticket_legs=sum(len(r['legs']) for r in tk), unique_legs=len(legs),
                gap8=len(g8), gap8_by_sport=dict(collections.Counter(d['sport'] for d in g8)),
                nongap8=len(legs) - len(g8), nongap8_by_sport=dict(collections.Counter(d['sport'] for d in legs if not d['gap8'])),
                unique_by_sport=dict(collections.Counter(d['sport'] for d in legs)),
                gap8_by_ticket=dict(collections.Counter(t for d in g8 for t in d['tickets'])),
                gap_src_among_gap8=dict(collections.Counter('+'.join(d['gap_src']) for d in g8)),
                gap_src_among_nongap8=dict(collections.Counter('+'.join(d['gap_src']) or 'none' for d in legs if not d['gap8'])),
                legs_flag_differs_across_occurrences=sum(d['gap8_any_occurrence'] != d['gap8_all_occurrences'] for d in legs),
                R278_signal=sum(d['R278'] for d in legs))
    out = dict(idea='IDEA-281', experiment='Exp 211', slate=slate, lock_time=lock.isoformat(timespec='seconds'), lock_time_label=lock.strftime('%-I:%M:%S %p PT'),
               source='data/real_kalshi_combos.jsonl', source_sha256=sha(COMBOS), source_rows=len(R),
               definition="gap8 = model_p - side_ask >= .08; unique (ticker, side); snapshot = earliest-placed ticket occurrence",
               summary=summ, settlement_status_at_lock=st, legs=legs)
    json.dump(out, open(outp, 'w'), indent=1, default=str)
    print(json.dumps(dict(path=outp, lock_time=out['lock_time_label'], **summ, settlement=[(s['tag'], s['ticket_status'], s['legs_tipped'], s['legs_in_tracker_results']) for s in st]), default=str))

def outcomes(R, tickets):
    y = {}; void = set()
    for r in tickets:
        ids = {x for x in (r.get('ticker'), r.get('order_id')) if x}  # NOT tag: tags are reused across slates
        rg = [x for x in R if x.get('event') == 'missed_legs_final_regrade' and any(x.get(k) in ids for k in ('ticker', 'order_id', 'tag'))]
        if not rg or str(rg[-1].get('graded_complete')) != 'True' or str(rg[-1].get('n_unfinalized')) not in ('0', '0.0'): return None
        miss = {(m['ticker'], str(m['side']).lower()) for m in lst(rg[-1].get('missed_legs_final'))}
        void |= {(m['ticker'], str(m['side']).lower()) for m in lst(rg[-1].get('voided_legs'))}
        for l in r['legs']:
            k = (l['ticker'], str(l['side']).lower()); y[k] = 0.0 if k in miss else 1.0
    for k in void: y.pop(k, None)
    return y

def boot_contrast(d, flag, B=2000, seed=20261208):
    """difference of mean(y - ask - fee) between flag and ~flag, game-clustered bootstrap of the difference."""
    rng = np.random.default_rng(seed); games = d.game.unique(); idx = {g: np.where(d.game.values == g)[0] for g in games}
    def stat(ii):
        s = d.iloc[ii]; a = s[s[flag]]; b = s[~s[flag]]
        if len(a) == 0 or len(b) == 0: return np.nan
        return a.e.mean() - b.e.mean()
    pt = stat(np.arange(len(d))); bs = []
    for _ in range(B):
        ii = np.concatenate([idx[g] for g in rng.choice(games, len(games))]); v = stat(ii)
        if v == v: bs.append(v)
    lo, hi = np.percentile(bs, [5, 95])
    return round(100 * float(pt), 2), [round(100 * float(lo), 2), round(100 * float(hi), 2)]

def grade(slate):
    import pandas as pd
    p = list_path(slate); F = json.load(open(p)); R = rows()
    tk = [r for r in R if r.get('event') == 'accept_fill' and r.get('slate_date') == slate]
    y = outcomes(R, tk); LOG = os.path.join(H, 'exp211_ledger_281_log.jsonl')
    st = dict(ts=now().isoformat(timespec='seconds'), slate=slate, list_sha256=sha(p))
    if y is None:
        st.update(status='not all tickets finally regraded: no look'); open(LOG, 'a').write(json.dumps(st) + '\n'); print(json.dumps(st)); return
    d = pd.DataFrame([dict(l, y=y.get((l['ticker'], l['side']))) for l in F['legs']]).dropna(subset=['y'])
    d['e'] = d.y - d.side_ask - d.fee.fillna(0)
    res = {}
    for flag in ('gap8', 'R278'):
        a = d[d[flag]]; b = d[~d[flag]]; pt, ci = boot_contrast(d, flag)
        removed = a; base = float(1 - d.y.mean())
        res[flag] = dict(n_flag=int(len(a)), n_rest=int(len(b)), games=int(d.game.nunique()),
                         flag_hit_minus_askfee_pp=round(100 * float(a.e.mean()), 2) if len(a) else None, rest_hit_minus_askfee_pp=round(100 * float(b.e.mean()), 2) if len(b) else None,
                         contrast_pp=pt, contrast_CI90=ci, misses_removed=int((removed.y == 0).sum()), hits_removed=int((removed.y == 1).sum()),
                         total_misses=int((d.y == 0).sum()), precision_miss_share_of_removed=round(float((removed.y == 0).mean()), 4) if len(removed) else None,
                         slate_base_miss_rate=round(base, 4), historical_base_miss_rate=0.19)
    st.update(status='graded', n_graded_unique_legs=int(len(d)), results=res)
    g = res['gap8']; r = res['R278']
    st['IDEA281_expect_le_-5pp'] = bool(g['contrast_pp'] <= -5)
    st['IDEA278_precision_beats_.19'] = bool(r['precision_miss_share_of_removed'] is not None and r['precision_miss_share_of_removed'] > 0.19)
    open(LOG, 'a').write(json.dumps(st, default=float) + '\n'); print(json.dumps(st, default=float))

if __name__ == '__main__':
    ap = argparse.ArgumentParser(); ap.add_argument('--slate', required=True); ap.add_argument('--grade', action='store_true'); a = ap.parse_args()
    grade(a.slate) if a.grade else freeze(a.slate)
