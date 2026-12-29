#!/usr/bin/env python3
"""Exp 304 / IDEA-348 descriptive variant (V-348c, Ideas run 189): per real ticket, share of legs whose model p is
below the leg ask, vs the ticket's requested multiple. DESCRIPTIVE ONLY (0 new cells for m). Paper/offline.
READ-ONLY on data/real_kalshi_combos.jsonl. No DB, no network, no orders.

Usage (repo root):  python3 research/strategy_lab/exp304_idea348_share_below_ask.py

Rules (fixed before looking at correlations):
- Ticket = distinct combo market ticker that has at least one row_type == "leg_grades" row (graded real tickets).
- Legs: leg_grades legs, keyed (market_ticker, side.lower()); duplicate/correction leg_grades rows are merged per leg,
  keeping the first non-null value of each model field (the Dec 15 regrade of Dec 11 tickets dropped p_cal).
  Fallback for a missing field: the placement row legs in the same jsonl (p_cal, cal_p, model_p; side_ask, ask).
- model p = p_cal if present else model_p (calibrated p preferred, as in Ideas' D16 count). Sensitivity: raw model_p.
- ask = side_ask. A leg is "modeled" if model p and ask are both present. Primary share uses all modeled legs
  Market-derived p (model_source market_fallback / Kalshi mid / market-implied, where p == ask by construction) is NOT a model p and is excluded.
  (void legs included, since the share describes selection at placement); sensitivity excludes void legs.
- date_pt = PT date of the ticket's placement row (ts_pt / placed_at); fallback receipt placed_at_pt via the
  placement source is not used. Tickets with no placement date are excluded and listed.
- requested multiple, in priority order: (1) target_multiple on a placement row of the ticket ("50x" -> 50);
  (2) rung encoded in the tag (GB50, GB250b, D12_750, H100, K10a, D16_NOALT500, D16_NBANCAAB_1000 ...);
  (3) rung encoded in a placed_*.json / *_legs.json source filename (nov27_T250, big_X1000, BIG500).
  Tickets with no requested multiple from these sources are EXCLUDED from the correlation and listed.
- Top-ups are the same combo ticker, so they are not separate tickets.
- Nov 28-29 PT placement dates are barred: excluded from the main numbers and shown separately.
- Primary = real combo tickets (>= 2 legs), requested multiple known, not Nov 28-29.
- Correlations: Spearman and Pearson of share vs requested multiple, and vs ln(requested multiple).
- Bins by requested multiple: <5x, 5-25x, 25-100x, 100-500x, 500x+ (upper bound exclusive except last).
- Sensitivity: same stats vs posted_mult (the RFQ posted multiple, NOT the requested one).
"""
import json, re, os, math, collections, datetime
import numpy as np
from scipy import stats as sps

R = '/workspace/master-betting'
SRC = f'{R}/data/real_kalshi_combos.jsonl'
OUT = f'{R}/research/strategy_lab/exp304_idea348_results.json'
BARRED = {'2026-11-28', '2026-11-29'}
BINS = [('<5x', 0, 5), ('5-25x', 5, 25), ('25-100x', 25, 100), ('100-500x', 100, 500), ('500x+', 500, float('inf'))]


def tk(r): return r.get('ticker') or r.get('market_ticker') or r.get('mve')


def num(x):
    if x is None: return None
    if isinstance(x, (int, float)): return float(x)
    m = re.search(r'[\d.]+', str(x))
    return float(m.group()) if m else None


def tag_rung(tag):
    if not tag: return None
    t = str(tag)
    m = re.match(r'^(?:GB|H|K)(\d+)', t)
    if m: return float(m.group(1))
    m = re.match(r'^D\d+_', t)
    if m:
        nums = re.findall(r'(\d+)', t[m.end():])
        if nums and 'TOPUP' not in t: return float(nums[-1])
    return None


def file_rung(names):
    for n in names:
        b = os.path.basename(n)
        # T<n> is a ticket index on Nov 20-26 (T1..T10); only T>=50 can be a rung. BIG44 = leg count, not used.
        for pat in (r'_T(\d+)(?:_|\.|$)', r'_X(\d+)', r'sameday(\d+)', r'altgames(\d+)', r'GLonly(\d+)', r'BIG(\d+)'):
            m = re.search(pat, b)
            if m and float(m.group(1)) >= 50: return float(m.group(1)), b
    return None, None


def main():
    rows = [json.loads(l) for l in open(SRC) if l.strip()]
    place = collections.defaultdict(list)
    for i, r in enumerate(rows, 1):
        if r.get('row_type') != 'leg_grades' and r.get('event') not in ('settlement', 'close') and tk(r):
            place[tk(r)].append(r)
    lg = collections.defaultdict(list)
    for r in rows:
        if r.get('row_type') == 'leg_grades' and r.get('ticker'):
            lg[r['ticker']].append(r)

    tickets, excluded = [], collections.defaultdict(list)
    for t, v in lg.items():
        legs = {}
        for r in v:
            for l in r['legs']:
                k = (l['market_ticker'], str(l['side']).lower())
                cur = legs.setdefault(k, dict(outcome=l.get('outcome')))
                for f in ('p_cal', 'model_p', 'side_ask', 'model_source'):
                    if cur.get(f) is None and l.get(f) is not None: cur[f] = l[f]
                if l.get('outcome') in ('hit', 'miss'): cur['outcome'] = l['outcome']
        P = place.get(t, [])
        plegs = {}
        for r in P:
            for l in (r.get('legs') or []):
                if isinstance(l, dict) and (l.get('ticker') or l.get('market_ticker')):
                    plegs[(l.get('ticker') or l.get('market_ticker'), str(l.get('side')).lower())] = l
        tag = v[-1].get('tag') or next((r.get('tag') for r in P if r.get('tag')), None)
        srcs = [s.get('name') or '' for s in (v[-1].get('placement_sources') or [])]
        dates = sorted({str(r.get('ts_pt') or r.get('placed_at') or '')[:10] for r in P if (r.get('ts_pt') or r.get('placed_at'))})
        date = dates[0] if dates else None
        rec = dict(ticket=t, tag=tag, date_pt=date, n_legs=len(legs), ticket_result=v[-1].get('ticket_result'))
        nm = nb = nm_nv = nb_nv = nraw = nbraw = n_mkt = 0
        for k, l in legs.items():
            p = l.get('p_cal') if l.get('p_cal') is not None else l.get('model_p')
            a = l.get('side_ask'); raw = l.get('model_p')
            pl = plegs.get(k)
            if pl is not None:
                if p is None:
                    p = next((pl[f] for f in ('p_cal', 'cal_p', 'model_p') if pl.get(f) is not None), None)
                if raw is None: raw = pl.get('model_p')
                if a is None: a = pl.get('side_ask') if pl.get('side_ask') is not None else pl.get('ask')
            ms = str(l.get('model_source') or (pl or {}).get('model_source') or '')
            market_derived = ('market_fallback' in ms) or ('Kalshi mid' in ms) or ('market-implied' in ms)
            if market_derived and p is not None and a is not None: n_mkt += 1
            if market_derived: p = None  # p is the market price, not a model estimate
            if p is not None and a is not None:
                nm += 1; nb += p < a
                if l.get('outcome') != 'void': nm_nv += 1; nb_nv += p < a
            if raw is not None and a is not None:
                nraw += 1; nbraw += raw < a
        rec.update(n_modeled=nm, n_below=nb, n_modeled_nonvoid=nm_nv, n_below_nonvoid=nb_nv, n_raw=nraw, n_below_raw=nbraw, n_market_fallback_legs=n_mkt)
        # requested multiple
        tg = [num(r.get('target_multiple')) for r in P if r.get('target_multiple') is not None]
        req, how = None, None
        if tg: req, how = tg[0], 'target_multiple'
        if req is None:
            for cand in [tag] + [r.get('tag') for r in P]:
                x = tag_rung(cand)
                if x is not None: req, how = x, f'tag:{cand}'; break
        if req is None:
            x, b = file_rung(srcs)
            if x is not None: req, how = x, f'file:{b}'
        posted = [r.get('posted_mult') for r in P if r.get('posted_mult') is not None]
        rec.update(requested_multiple=req, requested_source=how, posted_mult=posted[-1] if posted else None)
        if nm == 0: excluded['no_modeled_legs'].append(rec); continue
        if date is None: excluded['no_placement_date'].append(rec); continue
        if rec['n_legs'] < 2: excluded['single_leg'].append(rec); continue
        if req is None: excluded['no_requested_multiple'].append(rec); continue
        tickets.append(rec)
    for rec in tickets:
        rec['share_below'] = rec['n_below'] / rec['n_modeled']
        rec['share_below_nonvoid'] = rec['n_below_nonvoid'] / rec['n_modeled_nonvoid'] if rec['n_modeled_nonvoid'] else None
        rec['share_below_raw'] = rec['n_below_raw'] / rec['n_raw'] if rec['n_raw'] else None

    def summarize(T, share='share_below', x='requested_multiple'):
        T = [r for r in T if r.get(share) is not None and r.get(x) is not None]
        days = sorted({r['date_pt'] for r in T})
        out = dict(date_min=days[0] if days else None, date_max=days[-1] if days else None, n_days=len(days),
                   n_tickets=len(T), n_legs=sum(r['n_legs'] for r in T), n_modeled_legs=sum(r['n_modeled'] for r in T),
                   n_below=sum(r['n_below'] for r in T))
        if len(T) >= 3:
            xs = np.array([r[x] for r in T], float); ys = np.array([r[share] for r in T], float)
            sp = sps.spearmanr(xs, ys); pe = sps.pearsonr(xs, ys)
            sl = sps.spearmanr(np.log(xs), ys); pl_ = sps.pearsonr(np.log(xs), ys)
            out.update(spearman_rho=round(float(sp.statistic), 4), spearman_p=round(float(sp.pvalue), 4),
                       pearson_r=round(float(pe.statistic), 4), pearson_p=round(float(pe.pvalue), 4),
                       spearman_rho_vs_ln=round(float(sl.statistic), 4), spearman_p_vs_ln=round(float(sl.pvalue), 4),
                       pearson_r_vs_ln=round(float(pl_.statistic), 4), pearson_p_vs_ln=round(float(pl_.pvalue), 4))
            # date-demeaned (within-night) Spearman: rank within the pooled demeaned values
            dm_x, dm_y = [], []
            for d in days:
                S = [r for r in T if r['date_pt'] == d]
                mx = np.mean([math.log(r[x]) for r in S]); my = np.mean([r[share] for r in S])
                dm_x += [math.log(r[x]) - mx for r in S]; dm_y += [r[share] - my for r in S]
            if len(set(dm_x)) > 1 and len(set(dm_y)) > 1:
                w = sps.spearmanr(dm_x, dm_y)
                out.update(within_night_spearman_rho_ln=round(float(w.statistic), 4), within_night_p=round(float(w.pvalue), 4))
        bins = []
        for name, lo, hi in BINS:
            S = [r for r in T if lo <= r[x] < hi]
            if not S: bins.append(dict(bin=name, n_tickets=0)); continue
            nl = sum(r['n_modeled'] for r in S); nb = sum(r['n_below'] for r in S)
            bins.append(dict(bin=name, n_tickets=len(S), n_days=len({r['date_pt'] for r in S}), n_modeled_legs=nl, n_below=nb,
                             pooled_share=round(nb / nl, 4), mean_ticket_share=round(float(np.mean([r[share] for r in S])), 4),
                             median_ticket_share=round(float(np.median([r[share] for r in S])), 4),
                             requested_range=[min(r[x] for r in S), max(r[x] for r in S)]))
        out['bins'] = bins
        return out

    main_T = [r for r in tickets if r['date_pt'] not in BARRED]
    barr_T = [r for r in tickets if r['date_pt'] in BARRED]
    res = dict(exp=304, idea='IDEA-348 V-348c', generated_pt=datetime.datetime.now().astimezone().isoformat(timespec='seconds'),
               descriptive=True, new_cells_for_m=0,
               primary=summarize(main_T),
               barred_nov28_29_separate=summarize(barr_T),
               sensitivity=dict(excl_void=summarize(main_T, 'share_below_nonvoid'),
                                raw_model_p=summarize(main_T, 'share_below_raw'),
                                vs_posted_mult=summarize([r for r in main_T if r['posted_mult']], x='posted_mult'),
                                incl_barred=summarize(tickets)),
               dec16_only=summarize([r for r in main_T if r['date_pt'] == '2026-12-16']),
               excluded_counts={k: len(v) for k, v in excluded.items()},
               excluded_no_requested_multiple=[dict(tag=r['tag'], ticket=r['ticket'][-10:], date_pt=r['date_pt'], n_modeled=r['n_modeled'], posted_mult=r['posted_mult']) for r in excluded['no_requested_multiple']],
               tickets=sorted(main_T + barr_T, key=lambda r: (r['date_pt'], str(r['tag']))))

    def corr_only(T, share='share_below'):
        T = [r for r in T if r.get(share) is not None]
        if len(T) < 3: return dict(n_tickets=len(T))
        x = [r['requested_multiple'] for r in T]; y = [r[share] for r in T]
        a = sps.spearmanr(x, y); b = sps.pearsonr(x, y); c = sps.pearsonr(np.log(x), y)
        return dict(n_tickets=len(T), n_days=len({r['date_pt'] for r in T}), date_min=min(r['date_pt'] for r in T),
                    spearman_rho=round(float(a.statistic), 4), spearman_p=round(float(a.pvalue), 4),
                    pearson_r=round(float(b.statistic), 4), pearson_p=round(float(b.pvalue), 4),
                    pearson_r_vs_ln=round(float(c.statistic), 4), pearson_p_vs_ln=round(float(c.pvalue), 4))
    rng = np.random.default_rng(348)
    days = sorted({r['date_pt'] for r in main_T}); by = {d0: [r for r in main_T if r['date_pt'] == d0] for d0 in days}
    bs = []
    for _ in range(4000):
        S = [r for dd in rng.choice(days, len(days)) for r in by[dd]]
        bs.append(sps.spearmanr([r['requested_multiple'] for r in S], [r['share_below'] for r in S]).statistic)
    res['robustness'] = dict(
        model_coverage_ge_50pct=corr_only([r for r in main_T if r['n_modeled'] / r['n_legs'] >= 0.5]),
        excl_dec11_pcal_equals_ask=corr_only([r for r in main_T if r['date_pt'] != '2026-12-11']),
        dec3_onward=corr_only([r for r in main_T if r['date_pt'] >= '2026-12-03']),
        raw_model_p_coverage_ge_50pct=corr_only([r for r in main_T if r['n_modeled'] / r['n_legs'] >= 0.5], 'share_below_raw'),
        date_cluster_bootstrap90_spearman=[round(float(v), 4) for v in np.nanpercentile(bs, [5, 95])],
        note='Dec 11: market_fallback legs excluded; remaining model_rerun legs have p_cal == side_ask (share 0) while raw model_p differs. '
             'Dec 8 FW1-3/FX1 and Dec 11 tickets have model p on < 50% of legs.')
    json.dump(res, open(OUT, 'w'), indent=1, default=str)
    p = dict(res); p.pop('tickets'); p.pop('excluded_no_requested_multiple')
    print(json.dumps(p, indent=1, default=str))
    print('excluded no requested by date:', sorted(collections.Counter(r['date_pt'] for r in excluded['no_requested_multiple']).items()))


if __name__ == '__main__':
    main()
