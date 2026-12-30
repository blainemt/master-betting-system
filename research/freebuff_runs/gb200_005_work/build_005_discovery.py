#!/usr/bin/env python3
"""GB200-005 discovery: NBA live-state leader-win rules + live ML price compare (research only)."""
import json, gzip, collections, datetime, math, os, hashlib
from zoneinfo import ZoneInfo
from pathlib import Path
import numpy as np, pandas as pd
from scipy.stats import binom, norm

BASE = Path('/workspace/master-betting')
WORK = BASE / 'research/freebuff_runs/gb200_005_work'
WORK.mkdir(parents=True, exist_ok=True)
STATES = BASE / 'research/gb200_zero_miss/inputs/live_states_preholdout.jsonl'
PRICE_FILES = [
 BASE/'research/live_game/forward/dec16_2026-12-16/dec16_rows_ml.jsonl.gz',
 BASE/'research/live_game/forward/dec17_22_2026-12-22/dec17_22_rows_ml.jsonl.gz',
 BASE/'research/live_game/forward/dec23_2026-12-23/dec23_rows_ml.jsonl.gz',
 BASE/'research/live_game/forward/dec25_2026-12-25/dec25_rows_ml.jsonl.gz',
 BASE/'research/live_game/forward/dec26_2026-12-26/dec26_rows_ml.jsonl.gz',
 BASE/'research/live_game/forward/dec27_2026-12-27/dec27_rows_ml.jsonl.gz',
]
ET = ZoneInfo('America/New_York')

def et_date(start_utc):
    dt = datetime.datetime.fromisoformat(start_utc.replace('Z', '+00:00'))
    return dt.astimezone(ET).date().isoformat()

def fold_of(d):
    if d <= '2026-12-15': return 'F1'
    if d <= '2026-12-21': return 'F2'
    return 'F3'

def load_states():
    ev = collections.defaultdict(list)
    with open(STATES) as f:
        for line in f:
            d = json.loads(line)
            if d.get('league') == 'nba':
                ev[d['event_id']].append(d)
    rows = []
    dropped_no_final = []
    for e, rs in ev.items():
        fin = [r for r in rs if r.get('is_final')]
        if not fin:
            dropped_no_final.append(e); continue
        fm = fin[-1]['margin_home']
        slate = et_date(rs[0]['start_utc'])
        for r in rs:
            if r.get('is_final') or r.get('status') != 'in': continue
            m = r.get('margin_home')
            if m is None or m == 0: continue
            per = int(r['period']); sec = float(r['sec_remaining'])
            psec = sec - 720.0 * (4 - per) if per <= 4 else sec
            leader = 'home' if m > 0 else 'away'
            lwon = int((m > 0 and fm > 0) or (m < 0 and fm < 0))
            rows.append(dict(event_id=e, slate_date=slate, fold=fold_of(slate),
                             fetched_at=r['fetched_at'], ts=pd.Timestamp(r['fetched_at']).tz_convert('UTC') if pd.Timestamp(r['fetched_at']).tzinfo else pd.Timestamp(r['fetched_at'], tz='UTC'),
                             period=per, sec=sec, psec=psec, margin=abs(float(m)),
                             margin_home=int(m), leader=leader, leader_won=lwon,
                             final_margin=int(fm), home=r['home_abbr'], away=r['away_abbr'],
                             start_utc=r['start_utc']))
    df = pd.DataFrame(rows)
    df['ts'] = pd.to_datetime(df['fetched_at'], utc=True)
    df = df.sort_values(['event_id','ts']).reset_index(drop=True)
    return df, dropped_no_final, len(ev)

def load_prices(states):
    recs = []
    for p in PRICE_FILES:
        with gzip.open(p, 'rt') as f:
            for line in f:
                d = json.loads(line)
                if d.get('market') != 'ML': continue
                recs.append(d)
    pr = pd.DataFrame(recs)
    pr['ts'] = pd.to_datetime(pr['ts'], utc=True)
    # pivot YES/NO ask for each event/ts/selection
    out = []
    for (e, ts, sel), g in pr.groupby(['event_id','ts','selection']):
        yes = g[g.side == 'YES']; no = g[g.side == 'NO']
        if len(yes) == 0 or len(no) == 0: continue
        y = yes.iloc[0]; n = no.iloc[0]
        out.append(dict(event_id=e, ts=ts, selection=sel, ask_yes=float(y.ask), ask_no=float(n.ask),
                        spread=float(y.ask + n.ask - 1.0), y_yes=int(y.y), model_yes=float(y.model),
                        file_date=str(y.get('pt_date')) if y.get('pt_date') is not None else None,
                        candle_age_s=float(y.get('candle_age_s', np.nan))))
    q = pd.DataFrame(out)
    # join each quote to latest state at/before quote within 120s on same event
    st = states.sort_values('ts').copy()
    st['state_ts'] = st['ts']
    pieces = []
    for sel in ['home','away']:
        qs = q[q.selection == sel].sort_values('ts')
        ss = st.sort_values('ts')
        m = pd.merge_asof(qs, ss, on='ts', by='event_id', direction='backward',
                          tolerance=pd.Timedelta('120s'), suffixes=('','_st'))
        m['sel_leader'] = (m['leader'] == sel)
        pieces.append(m)
    j = pd.concat(pieces, ignore_index=True)
    j = j[j['sel_leader'] & j['fetched_at'].notna()].copy()
    j['age_state_s'] = (j['ts'] - j['state_ts']).dt.total_seconds()
    # sanity: quote outcome y_yes should equal state leader_won
    mism = int((j['y_yes'] != j['leader_won']).sum())
    j = j.drop(columns=['margin_home_st'], errors='ignore')
    return j, len(pr), mism

def make_grid():
    T8 = [30,60,120,180,300,420,600,720]
    T5 = [30,60,120,180,300]
    T12 = [30,60,120,180,300,420,600,720,900,1080,1200,1440]
    T8b = [300,420,600,720,900,1080,1200,1440]
    scopes = []
    for p in [1,2,3,4]: scopes.append((f'P{p}', f'quarter={p}', T8, 'psec'))
    scopes.append(('P5', 'overtime', T5, 'psec'))
    scopes.append(('Q4_OT', 'period>=4 (Q4 or OT)', T8, 'psec'))
    scopes.append(('REG_LAST', 'period<=4 & regulation last T sec', T12, 'sec'))
    scopes.append(('LATE_Q3Q4', 'period 3-4 & regulation last T sec', T8b, 'sec'))
    Ms = [1,3,5,8,10,12,15,18,20,25,30]
    rules = []
    vid = 0
    for skey, sdesc, Ts, tcol in scopes:
        for T in Ts:
            for M in Ms:
                vid += 1
                minute = int(round(T/60.0, 2)*100)/100
                if skey.startswith('P') and skey != 'P5':
                    p = int(skey[1]); rtxt = f'Q{p} clock<={T}s & lead>={M}'
                elif skey == 'P5':
                    rtxt = f'OT clock<={T}s & lead>={M}'
                elif skey == 'Q4_OT':
                    rtxt = f'(Q4 or OT) period-clock<={T}s & lead>={M}'
                elif skey == 'REG_LAST':
                    rtxt = f'regulation sec_remaining<={T}s & lead>={M}'
                else:
                    rtxt = f'reg period 3-4, sec_remaining<={T}s & lead>={M}'
                if skey in ('P1','P2','P3','P4'):
                    p = int(skey[1])
                    mask_desc = f'period=={p} and {tcol}<={T} and margin>={M}'
                elif skey == 'P5':
                    mask_desc = f'period==5 and psec<={T} and margin>={M}'
                elif skey == 'Q4_OT':
                    mask_desc = f'period>=4 and psec<={T} and margin>={M}'
                elif skey == 'REG_LAST':
                    mask_desc = f'period<=4 and sec<={T} and margin>={M}'
                else:
                    mask_desc = f'period in (3,4) and sec<={T} and margin>={M}'
                rules.append(dict(rule_id=f'S{vid:04d}', scope=skey, scope_desc=sdesc, T=int(T), M=int(M),
                                  tcol=tcol, rule=rtxt, mask_desc=mask_desc))
    return rules

def mask_for_rule(df, r):
    if r['scope'] in ('P1','P2','P3','P4','P5'):
        p = int(r['scope'][1]) if r['scope'] != 'P5' else 5
        return ((df['period'].values == p) & (df[r['tcol']].values <= r['T']) & (df['margin'].values >= r['M']))
    if r['scope'] == 'Q4_OT':
        return ((df['period'].values >= 4) & (df['psec'].values <= r['T']) & (df['margin'].values >= r['M']))
    if r['scope'] == 'REG_LAST':
        return ((df['period'].values <= 4) & (df['sec'].values <= r['T']) & (df['margin'].values >= r['M']))
    if r['scope'] == 'LATE_Q3Q4':
        return ((df['period'].values >= 3) & (df['period'].values <= 4) & (df['sec'].values <= r['T']) & (df['margin'].values >= r['M']))
    raise ValueError(r['scope'])

def wilson_lo(k, n, z=1.96):
    if n == 0: return float('nan')
    p = k / n; d = 1 + z*z/n; c = p + z*z/(2*n); m = z*math.sqrt(p*(1-p)/n + z*z/(4*n*n))
    return max(0.0, (c-m)/d)

def cluster_p(vals, codes, G, p0=0.0):
    n = len(vals)
    if n == 0 or G < 2: return 1.0, 0.0
    mean = float(np.mean(vals))
    resid = vals - p0
    sums = np.bincount(codes, weights=resid, minlength=G)
    var = (G / max(G-1, 1)) * float(np.sum(sums*sums)) / (n*n)
    if var <= 1e-18:
        z = 0.0 if abs(mean-p0) < 1e-18 else math.copysign(1e9, mean-p0)
    else:
        z = (mean - p0) / math.sqrt(var)
    p = float(norm.sf(z)) if z > -8 else 1.0
    return p, z

def bh_adjust(pvals, q=0.10):
    p = np.asarray(pvals, dtype=float); n = len(p)
    if n == 0: return np.array([]), np.array([], dtype=bool)
    order = np.argsort(p)
    qq = np.empty(n); prev = 1.0
    # BH q-values (monotone from largest)
    ranked = p[order] * n / (np.arange(1, n+1))
    for i in range(n-1, -1, -1):
        prev = min(prev, ranked[i]); qq[order[i]] = min(prev, 1.0)
    # reject q<=q
    ok = p[order] <= q * (np.arange(1, n+1)/n)
    k = np.max(np.where(ok)[0]) + 1 if ok.any() else 0
    reject = np.zeros(n, dtype=bool); reject[order[:k]] = True
    return qq, reject

def fold_stats(df, mask, ycol, askcol=None):
    out = {}
    for f in ['F1','F2','F3']:
        fm = mask & (df['fold'].values == f)
        n = int(fm.sum()); games = int(df.loc[fm, 'event_id'].nunique()) if n else 0
        hit = float(df.loc[fm, ycol].mean()) if n else float('nan')
        out[f'{f}_n'] = n; out[f'{f}_games'] = games; out[f'{f}_hit'] = hit
        if askcol is not None:
            ask = float(df.loc[fm, askcol].mean()) if n else float('nan')
            out[f'{f}_ask'] = ask; out[f'{f}_edge'] = (hit - ask) if n else float('nan')
    return out

def state_fold_game_stats(st, mask):
    out = {}
    for f in ['F1','F2','F3']:
        fm = mask & (st['fold'].values == f)
        if fm.any():
            sub = st.loc[fm, ['event_id','ts','leader_won']].sort_values(['event_id','ts'])
            first = sub.groupby('event_id', as_index=False).first()
            gn = len(first); gk = int(first['leader_won'].sum())
            out[f'{f}_game_n'] = gn; out[f'{f}_game_hit'] = gk/gn if gn else float('nan')
        else:
            out[f'{f}_game_n'] = 0; out[f'{f}_game_hit'] = float('nan')
    return out

def run():
    st, dropped, n_events = load_states()
    q, n_price_rows, y_mism = load_prices(st)
    print('DISCOVERY states', len(st), 'games', st.event_id.nunique(), 'dates', st.slate_date.nunique(),
          'dropped_no_final', dropped, 'raw_events', n_events)
    print('psec range', st.psec.min(), st.psec.max(), 'sec range', st.sec.min(), st.sec.max())
    print('DISCOVERY quote rows matched leader', len(q), 'games', q.event_id.nunique(), 'dates', q.slate_date.nunique(),
          'price_rows_total', n_price_rows, 'y_mismatch', y_mism, 'spread_max', q.spread.max())
    print('quote dates', sorted(q.slate_date.unique()))
    # cluster codes
    st_game_codes, st_game_uniques = pd.factorize(st['event_id']); G_st_game = len(st_game_uniques)
    st_date_codes, st_date_uniques = pd.factorize(st['slate_date']); G_st_date = len(st_date_uniques)
    q_game_codes, q_game_uniques = pd.factorize(q['event_id']); G_q_game = len(q_game_uniques)
    q_date_codes, q_date_uniques = pd.factorize(q['slate_date']); G_q_date = len(q_date_uniques)
    st_event = st['event_id'].values; q_event = q['event_id'].values
    st_y = st['leader_won'].values.astype(float)
    q_y = q['leader_won'].values.astype(float); q_ask = q['ask_yes'].values.astype(float)
    rules = make_grid()
    ledger = []
    # Precompute first-entry game-level for each mask on the fly
    for r in rules:
        m_st = mask_for_rule(st, r)
        n_st = int(m_st.sum())
        p_binom = float(binom.sf(st_y[m_st].sum()-1, n_st, 0.97)) if n_st > 0 else 1.0
        if n_st == 0: p_binom = 1.0
        p_game, z_game = cluster_p(st_y[m_st], st_game_codes[m_st], G_st_game, p0=0.97)
        p_date, z_date = cluster_p(st_y[m_st], st_date_codes[m_st], G_st_date, p0=0.97)
        p_cons = max(p_binom, p_game, p_date)
        k = int(st_y[m_st].sum()); hit = k/n_st if n_st else float('nan')
        games = int(st.loc[m_st, 'event_id'].nunique()) if n_st else 0
        dates = int(st.loc[m_st, 'slate_date'].nunique()) if n_st else 0
        # game-level first entry
        if n_st:
            sub = st.loc[m_st, ['event_id','ts','leader_won']].sort_values(['event_id','ts'])
            first = sub.groupby('event_id', as_index=False).first()
            gn = len(first); gk = int(first['leader_won'].sum()); ghit = gk/gn
            gwlo = wilson_lo(gk, gn)
        else:
            gn = 0; ghit = float('nan'); gwlo = float('nan')
        fs = fold_stats(st, m_st, 'leader_won')
        gfs = state_fold_game_stats(st, m_st)
        folds_n5 = sum(1 for f in ['F1','F2','F3'] if fs[f'{f}_games'] >= 5)
        folds_hit97 = sum(1 for f in ['F1','F2','F3'] if fs[f'{f}_games'] >= 5 and fs[f'{f}_hit'] >= 0.97)
        min_fold_hit = min([fs[f'{f}_hit'] for f in ['F1','F2','F3'] if fs[f'{f}_games'] >= 5], default=float('nan'))
        folds_game_hit97 = sum(1 for f in ['F1','F2','F3'] if gfs[f'{f}_game_n'] >= 5 and gfs[f'{f}_game_hit'] >= 0.97)
        min_fold_game_hit = min([gfs[f'{f}_game_hit'] for f in ['F1','F2','F3'] if gfs[f'{f}_game_n'] >= 5], default=float('nan'))
        msig = hashlib.md5(np.packbits(m_st).tobytes()).hexdigest()[:16]
        row = dict(variant_id=r['rule_id'], family='state', rule=r['rule'], mask_desc=r['mask_desc'],
                   scope=r['scope'], T=r['T'], M=r['M'], mask_sig=msig,
                   disc_n=n_st, disc_games=games, disc_dates=dates, disc_hit=hit,
                   disc_edge_97=hit-0.97 if n_st else float('nan'),
                   disc_wilson_lo=wilson_lo(k, n_st), disc_game_n=gn, disc_game_hit=ghit,
                   disc_game_wilson_lo=gwlo,
                   p_binom=p_binom, p_game_cluster=p_game, p_date_cluster=p_date, p_cons=p_cons,
                   folds_n_ge5=folds_n5, folds_hit97=folds_hit97, min_fold_hit=min_fold_hit,
                   folds_game_hit97=folds_game_hit97, min_fold_game_hit=min_fold_game_hit,
                   **fs, **gfs)
        # price_all variant (state rule on live ML quotes, any ask)
        m_q = mask_for_rule(q, r)
        nq = int(m_q.sum())
        if nq:
            qhit = float(q_y[m_q].mean()); qask = float(q_ask[m_q].mean()); qedge = qhit - qask
            qgames = int(q.loc[m_q, 'event_id'].nunique()); qdates = int(q.loc[m_q, 'slate_date'].nunique())
            pe_game, _ = cluster_p(q_y[m_q]-q_ask[m_q], q_game_codes[m_q], G_q_game, p0=0.0)
            pe_date, _ = cluster_p(q_y[m_q]-q_ask[m_q], q_date_codes[m_q], G_q_date, p0=0.0)
            pe_cons = max(pe_game, pe_date)
            qfs = fold_stats(q, m_q, 'leader_won', 'ask_yes')
        else:
            qhit = qask = qedge = float('nan'); qgames = qdates = 0; pe_cons = 1.0
            qfs = {f'{f}_{k}': (float('nan') if k in ('hit','ask','edge') else 0) for f in ['F1','F2','F3'] for k in ('n','games','hit','ask','edge')}
        row.update(price_all_n=nq, price_all_games=qgames, price_all_dates=qdates, price_all_hit=qhit,
                   price_all_ask=qask, price_all_edge=qedge, price_all_p_edge_cons=pe_cons,
                   **{f'price_all_{k}': v for k,v in qfs.items()})
        ledger.append(row)
        # price_all family row (state rule on any matched live quote)
        rowpa = dict(row)
        rowpa['variant_id'] = r['rule_id'].replace('S','PA')
        rowpa['family'] = 'price_all'
        rowpa['disc_n'] = nq; rowpa['disc_games'] = qgames; rowpa['disc_dates'] = qdates
        rowpa['disc_hit'] = qhit; rowpa['disc_ask'] = qask; rowpa['disc_edge'] = qedge
        rowpa['disc_edge_97'] = qhit - 0.97 if nq else float('nan')
        rowpa['disc_wilson_lo'] = wilson_lo(int(q_y[m_q].sum()), nq) if nq else float('nan')
        if nq:
            firstpa = q.loc[m_q, ['event_id','ts','leader_won']].sort_values(['event_id','ts']).groupby('event_id', as_index=False).first()
            rowpa['disc_game_n'] = len(firstpa)
            rowpa['disc_game_hit'] = float(firstpa['leader_won'].mean())
            rowpa['disc_game_wilson_lo'] = wilson_lo(int(firstpa['leader_won'].sum()), len(firstpa))
        else:
            rowpa['disc_game_n'] = 0; rowpa['disc_game_hit'] = float('nan'); rowpa['disc_game_wilson_lo'] = float('nan')
        rowpa['p_edge_game'] = pe_game if nq else 1.0
        rowpa['p_edge_date'] = pe_date if nq else 1.0
        rowpa['p_edge_cons'] = pe_cons if nq else 1.0
        for k,v in qfs.items():
            rowpa[f'b_{k}'] = v
        ledger.append(rowpa)
        # price_80_95 variant
        m_qb = m_q & (q_ask >= 0.80) & (q_ask <= 0.95)
        nb = int(m_qb.sum())
        rowb = dict(row)
        rowb['variant_id'] = r['rule_id'].replace('S','PB')
        rowb['family'] = 'price_80_95'
        if nb:
            bhit = float(q_y[m_qb].mean()); bask = float(q_ask[m_qb].mean()); bedge = bhit - bask
            bgames = int(q.loc[m_qb, 'event_id'].nunique()); bdates = int(q.loc[m_qb, 'slate_date'].nunique())
            pe_game_b, _ = cluster_p(q_y[m_qb]-q_ask[m_qb], q_game_codes[m_qb], G_q_game, p0=0.0)
            pe_date_b, _ = cluster_p(q_y[m_qb]-q_ask[m_qb], q_date_codes[m_qb], G_q_date, p0=0.0)
            pe_cons_b = max(pe_game_b, pe_date_b)
            bfs = fold_stats(q, m_qb, 'leader_won', 'ask_yes')
            firstb = q.loc[m_qb, ['event_id','ts','leader_won']].sort_values(['event_id','ts']).groupby('event_id', as_index=False).first()
            bgk = int(firstb['leader_won'].sum()); bghit = bgk/max(len(firstb),1)
            bgwlo = wilson_lo(bgk, len(firstb))
        else:
            bhit = bask = bedge = float('nan'); bgames = bdates = 0; pe_cons_b = 1.0
            bfs = {f'{f}_{k}': (float('nan') if k in ('hit','ask','edge') else 0) for f in ['F1','F2','F3'] for k in ('n','games','hit','ask','edge')}
            bghit = bgwlo = float('nan')
        rowb.update(disc_n=nb, disc_games=bgames, disc_dates=bdates, disc_hit=bhit,
                    disc_edge_97=bhit-0.97 if nb else float('nan'),
                    disc_wilson_lo=wilson_lo(int(q_y[m_qb].sum()), nb) if nb else float('nan'),
                    disc_game_n=bgames, disc_game_hit=bghit, disc_game_wilson_lo=bgwlo,
                    p_edge_game=pe_game_b if nb else 1.0, p_edge_date=pe_date_b if nb else 1.0,
                    p_edge_cons=pe_cons_b, disc_ask=bask, disc_edge=bedge,
                    **{f'b_{k}': v for k,v in bfs.items()})
        ledger.append(rowb)
    led = pd.DataFrame(ledger)
    # BH within families; Bonferroni thresholds
    for fam, pcol in [('state','p_cons'), ('price_all','price_all_p_edge_cons'), ('price_80_95','p_edge_cons')]:
        idx = led['family'] == fam
        pv = led.loc[idx, pcol].fillna(1.0).values
        qq, rej = bh_adjust(pv, q=0.10)
        led.loc[idx, 'bh_q'] = qq
        led.loc[idx, 'bh_pass_010'] = rej
        nfam = int(idx.sum())
        led.loc[idx, 'bonferroni_family_pass_010'] = pv <= (0.10 / max(nfam,1))
    Ntot = len(led)
    led['bonferroni_all_pass_010'] = led['p_cons'].fillna(1.0) <= (0.10 / Ntot)
    # reference price-only variants
    ref_rows = []
    ref_defs = [
        ('R_price_all', 'all leader live quotes', np.ones(len(q), dtype=bool)),
        ('R_price_80_95', 'ask 0.80-0.95', (q_ask>=0.80)&(q_ask<=0.95)),
        ('R_price_85_95', 'ask 0.85-0.95', (q_ask>=0.85)&(q_ask<=0.95)),
        ('R_price_95_99', 'ask 0.95-0.99', (q_ask>=0.95)&(q_ask<=0.99)),
        ('R_price_ge99', 'ask >=0.99', (q_ask>=0.99)),
        ('R_price_lt80', 'ask <0.80', (q_ask<0.80)),
    ]
    for rid, desc, mm in ref_defs:
        nn = int(mm.sum())
        if nn:
            hh = float(q_y[mm].mean()); aa = float(q_ask[mm].mean()); ee = hh-aa
            gg = int(q.loc[mm,'event_id'].nunique()); dd = int(q.loc[mm,'slate_date'].nunique())
            pge,_ = cluster_p(q_y[mm]-q_ask[mm], q_game_codes[mm], G_q_game, p0=0.0)
            pde,_ = cluster_p(q_y[mm]-q_ask[mm], q_date_codes[mm], G_q_date, p0=0.0)
            pcons = max(pge,pde)
            fs = fold_stats(q, mm, 'leader_won', 'ask_yes')
            firstr = q.loc[mm, ['event_id','ts','leader_won']].sort_values(['event_id','ts']).groupby('event_id', as_index=False).first()
            rgk = int(firstr['leader_won'].sum()); rghit = rgk/max(len(firstr),1); rgwlo = wilson_lo(rgk, len(firstr))
        else:
            hh=aa=ee=float('nan'); gg=dd=0; pcons=1.0; rghit=rgwlo=float('nan')
            fs = {f'{f}_{k}': (float('nan') if k in ('hit','ask','edge') else 0) for f in ['F1','F2','F3'] for k in ('n','games','hit','ask','edge')}
        ref_rows.append(dict(variant_id=rid, family='reference', rule=desc, mask_desc=desc,
                             disc_n=nn, disc_games=gg, disc_dates=dd, disc_hit=hh,
                             disc_edge_97=hh-0.97 if nn else float('nan'), disc_wilson_lo=wilson_lo(int(q_y[mm].sum()), nn) if nn else float('nan'),
                             disc_game_n=gg, disc_game_hit=rghit, disc_game_wilson_lo=rgwlo,
                             disc_ask=aa, disc_edge=ee, p_edge_cons=pcons,
                             **{f'b_{k}': v for k,v in fs.items()}))
    refdf = pd.DataFrame(ref_rows)
    led = pd.concat([led, refdf], ignore_index=True)
    led.to_csv(WORK / 'ledger_discovery.csv', index=False)
    st.to_parquet(WORK / 'states_discovery.parquet', index=False)
    q.to_parquet(WORK / 'quotes_discovery.parquet', index=False)
    # candidate selection (pre-holdout, frozen)
    st_c = led[(led.family=='state') & (led.disc_n>=100) & (led.disc_games>=20) & (led.disc_dates>=5) &
               (led.disc_hit>=0.97) & (led.disc_game_n>=20) & (led.disc_game_hit>=0.97) &
               (led.disc_wilson_lo>=0.93) & (led.disc_game_wilson_lo>=0.90) &
               (led.folds_n_ge5>=2) & (led.folds_hit97>=2) & (led.min_fold_hit>=0.93) &
               (led.folds_game_hit97>=2) & (led.min_fold_game_hit>=0.93)].copy()
    # require multiple testing pass (BH q<=0.10 family OR Bonferroni family)
    st_c['mt_pass'] = st_c['bh_pass_010'] | st_c['bonferroni_family_pass_010']
    # drop near-duplicate rules: keep all pass, then rank; later report can collapse
    price_c = led[(led.family=='price_80_95') & (led.disc_n>=30) & (led.disc_games>=15) & (led.disc_dates>=5) &
                  (led.disc_hit>=0.97) & (led.disc_ask<=0.95) & (led.disc_edge>=0.02) &
                  (led.b_F2_n>=5) & (led.b_F3_n>=5) &
                  (led.b_F2_hit>=0.97) & (led.b_F3_hit>=0.97) &
                  (led.b_F2_edge>0) & (led.b_F3_edge>0)].copy()
    price_c['mt_pass'] = price_c['bh_pass_010'] | price_c['bonferroni_family_pass_010']
    print('\nSTATE grid', int((led.family=='state').sum()), 'bh_pass', int(led.loc[led.family=='state','bh_pass_010'].sum()),
          'bonf_family', int(led.loc[led.family=='state','bonferroni_family_pass_010'].sum()),
          'bonf_all', int(led.loc[led.family=='state','bonferroni_all_pass_010'].sum()))
    print('PRICE_ALL grid', int((led.family=='price_all').sum()), 'bh_pass', int(led.loc[led.family=='price_all','bh_pass_010'].sum()),
          'bonf_family', int(led.loc[led.family=='price_all','bonferroni_family_pass_010'].sum()))
    print('PRICE_80_95 grid', int((led.family=='price_80_95').sum()), 'bh_pass', int(led.loc[led.family=='price_80_95','bh_pass_010'].sum()),
          'bonf_family', int(led.loc[led.family=='price_80_95','bonferroni_family_pass_010'].sum()))
    print('state_candidates', len(st_c), 'mt_pass', int(st_c.mt_pass.sum()))
    print('price80_95 candidates', len(price_c), 'mt_pass', int(price_c.mt_pass.sum()))
    print('\nTOP state candidates by disc_games:')
    cols=['variant_id','rule','disc_n','disc_games','disc_hit','disc_game_hit','disc_game_wilson_lo','p_cons','bh_q','folds_hit97','min_fold_hit','mt_pass','mask_sig']
    print(st_c.sort_values(['mt_pass','disc_games','disc_hit'], ascending=[False,False,False])[cols].head(40).to_string(index=False))
    print('\nTOP price80_95 candidates:')
    pcols=['variant_id','rule','disc_n','disc_games','disc_hit','disc_ask','disc_edge','p_edge_cons','bh_q','b_F2_hit','b_F2_edge','b_F3_hit','b_F3_edge','mt_pass']
    print(price_c.sort_values(['mt_pass','disc_games','disc_hit'], ascending=[False,False,False])[pcols].head(30).to_string(index=False))
    print('\nREFERENCE price bands:')
    print(refdf[['variant_id','rule','disc_n','disc_games','disc_dates','disc_hit','disc_ask','disc_edge','p_edge_cons','b_F2_hit','b_F2_ask','b_F3_hit','b_F3_ask']].to_string(index=False))
    # save frozen candidates
    frozen = dict(generated='discovery-only; holdout untouched', n_states=len(st), n_games=int(st.event_id.nunique()),
                  n_dates=int(st.slate_date.nunique()), n_price_quotes=int(len(q)), n_price_games=int(q.event_id.nunique()),
                  n_price_dates=int(q.slate_date.nunique()), total_variants_logged=int(len(led)),
                  state_grid=int((led.family=='state').sum()), price_all_grid=int((led.family=='price_all').sum()),
                  price_80_95_grid=int((led.family=='price_80_95').sum()), reference_grid=int((led.family=='reference').sum()),
                  state_candidates=st_c.to_dict('records'), price_candidates=price_c.to_dict('records'),
                  ref_bands=refdf.to_dict('records'))
    with open(WORK / 'candidates_frozen.json','w') as f:
        json.dump(frozen, f, indent=1, default=str)
    print('wrote', WORK/'ledger_discovery.csv', WORK/'candidates_frozen.json')

if __name__ == '__main__':
    run()
