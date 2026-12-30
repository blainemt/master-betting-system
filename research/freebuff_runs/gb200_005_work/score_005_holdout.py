#!/usr/bin/env python3
"""GB200-005 holdout scoring: frozen discovery candidates only, scored once."""
import json, gzip, hashlib, math, datetime, collections
from pathlib import Path
import numpy as np, pandas as pd
import sys
sys.path.insert(0, '/workspace/master-betting/research/freebuff_runs/gb200_005_work')
from build_005_discovery import mask_for_rule, wilson_lo, et_date

BASE = Path('/workspace/master-betting')
WORK = BASE / 'research/freebuff_runs/gb200_005_work'
CAPTURE = [BASE/'research/live_game/capture/2026-12-28.jsonl',
           BASE/'research/live_game/capture/2026-12-29.jsonl']
PRICE = BASE/'research/live_game/forward/dec28_2026-12-28/dec28_rows_ml.jsonl.gz'

def load_capture_states():
    ev = collections.defaultdict(list)
    for p in CAPTURE:
        with open(p) as f:
            for line in f:
                d = json.loads(line)
                if d.get('league') == 'nba':
                    ev[d['event_id']].append(d)
    rows = []; skipped = []
    for e, rs in ev.items():
        fin = [r for r in rs if r.get('is_final')]
        if not fin:
            skipped.append(e); continue
        fm = fin[-1]['margin_home']
        slate = et_date(rs[0]['start_utc'])
        for r in rs:
            if r.get('is_final') or r.get('status') != 'in': continue
            m = r.get('margin_home')
            if m is None or m == 0: continue
            per = int(r['period']); sec = float(r['sec_remaining'])
            psec = sec - 720.0 * (4 - per) if per <= 4 else sec
            rows.append(dict(event_id=e, slate_date=slate,
                             fetched_at=r['fetched_at'],
                             ts=pd.to_datetime(r['fetched_at'], utc=True),
                             period=per, sec=sec, psec=psec,
                             margin=abs(float(m)), margin_home=int(m),
                             leader='home' if m > 0 else 'away',
                             leader_won=int((m > 0 and fm > 0) or (m < 0 and fm < 0)),
                             final_margin=int(fm), home=r.get('home_abbr'), away=r.get('away_abbr'),
                             start_utc=r['start_utc']))
    df = pd.DataFrame(rows).sort_values(['event_id','ts']).reset_index(drop=True)
    return df, skipped, len(ev)

def load_holdout_prices(st):
    recs = []
    with gzip.open(PRICE, 'rt') as f:
        for line in f:
            d = json.loads(line)
            if d.get('market') == 'ML': recs.append(d)
    pr = pd.DataFrame(recs)
    pr['ts'] = pd.to_datetime(pr['ts'], utc=True)
    out = []
    for (e, ts, sel), g in pr.groupby(['event_id','ts','selection']):
        yes = g[g.side == 'YES']; no = g[g.side == 'NO']
        if len(yes) == 0 or len(no) == 0: continue
        y = yes.iloc[0]; n = no.iloc[0]
        out.append(dict(event_id=e, ts=ts, selection=sel,
                        ask_yes=float(y.ask), ask_no=float(n.ask),
                        spread=float(y.ask + n.ask - 1.0), y_yes=int(y.y)))
    q = pd.DataFrame(out)
    stcols = ['event_id','slate_date','ts','period','sec','psec','margin','leader','leader_won','final_margin','home','away','start_utc']
    ss = st[stcols].rename(columns={'ts':'state_ts'}).sort_values('state_ts')
    pieces = []
    for sel in ['home','away']:
        qs = q[q.selection == sel].sort_values('ts')
        m = pd.merge_asof(qs, ss, left_on='ts', right_on='state_ts', by='event_id',
                          direction='backward', tolerance=pd.Timedelta('120s'))
        m['sel_leader'] = (m['leader'] == sel)
        pieces.append(m)
    j = pd.concat(pieces, ignore_index=True)
    j = j[j['sel_leader'] & j['state_ts'].notna()].copy()
    j['age_state_s'] = (j['ts'] - j['state_ts']).dt.total_seconds()
    return j, len(pr), int((j['y_yes'] != j['leader_won']).sum())

def rule_tcol(r):
    return 'psec' if r['scope'] in ('P1','P2','P3','P4','P5','Q4_OT') else 'sec'

def score_state_rule(st, r):
    r = dict(r); r['tcol'] = rule_tcol(r)
    mm = mask_for_rule(st, r)
    n = int(mm.sum())
    if n:
        sub = st.loc[mm]
        k = int(sub['leader_won'].sum()); hit = k/n
        games = int(sub['event_id'].nunique())
        first = sub[['event_id','ts','leader_won']].sort_values(['event_id','ts']).groupby('event_id', as_index=False).first()
        gn = len(first); gk = int(first['leader_won'].sum()); ghit = gk/gn
        # per holdout ET date
        bydate = sub.groupby(['event_id','slate_date'], as_index=False).first()
        d28 = sub[sub.slate_date=='2026-12-28']; d29 = sub[sub.slate_date=='2026-12-29']
        hits = {d: (int(byday['leader_won'].sum()), len(byday)) for d, byday in bydate.groupby('slate_date')}
        return dict(hold_n=n, hold_games=games, hold_dates=int(sub['slate_date'].nunique()), hold_hit=hit,
                    hold_game_n=gn, hold_game_hit=ghit, hold_game_wilson_lo=wilson_lo(gk, gn),
                    hold_d28_n=int(len(d28)), hold_d28_hit=float(d28['leader_won'].mean()) if len(d28) else float('nan'),
                    hold_d29_n=int(len(d29)), hold_d29_hit=float(d29['leader_won'].mean()) if len(d29) else float('nan'))
    else:
        return dict(hold_n=0, hold_games=0, hold_dates=0, hold_hit=float('nan'), hold_game_n=0,
                    hold_game_hit=float('nan'), hold_game_wilson_lo=float('nan'), hold_d28_n=0,
                    hold_d28_hit=float('nan'), hold_d29_n=0, hold_d29_hit=float('nan'))

def state_verdict(d):
    gn = d['hold_game_n']; hit = d['hold_hit']; ghit = d['hold_game_hit']
    if gn >= 10:
        return 'CONFIRMED' if (hit >= 0.97 and ghit >= 0.97) else 'NOT CONFIRMED'
    if gn >= 5 and (hit < 0.90 or ghit < 0.90):
        return 'NOT CONFIRMED'
    return 'INCONCLUSIVE'

def score_price_rule(qj, r):
    r = dict(r); r['tcol'] = rule_tcol(r)
    mm = mask_for_rule(qj, r)
    n = int(mm.sum())
    if not n:
        return dict(price_n=0, price_games=0, price_hit=float('nan'), price_ask=float('nan'), price_edge=float('nan'),
                    price80_n=0, price80_games=0, price80_hit=float('nan'), price80_ask=float('nan'),
                    price80_edge=float('nan'))
    sub = qj.loc[mm]
    ask = sub['ask_yes'].values.astype(float); y = sub['leader_won'].values.astype(float)
    hit = float(y.mean()); a = float(ask.mean()); edge = hit - a
    b = sub[(sub.ask_yes >= 0.80) & (sub.ask_yes <= 0.95)]
    if len(b):
        bhit = float(b['leader_won'].mean()); bask = float(b['ask_yes'].mean()); bedge = bhit - bask
        bgn = int(b.game_n if 'game_n' in b else b['event_id'].nunique())
        bghit = float(b[['event_id','ts','leader_won']].sort_values(['event_id','ts']).groupby('event_id',as_index=False).first()['leader_won'].mean())
    else:
        bhit = bask = bedge = float('nan'); bgn = 0; bghit = float('nan')
    return dict(price_n=n, price_games=int(sub['event_id'].nunique()), price_hit=hit, price_ask=a, price_edge=edge,
                price80_n=len(b), price80_games=int(b['event_id'].nunique()) if len(b) else 0,
                price80_hit=bhit, price80_ask=bask, price80_edge=bedge, price80_game_hit=bghit)

def price_verdict(d):
    g = d['price80_games']; hit = d['price80_hit']; edge = d['price80_edge']
    if g >= 10:
        return 'PRICE CONFIRMED' if (hit >= 0.97 and edge >= 0) else 'PRICE NOT CONFIRMED'
    if g >= 5 and hit < 0.90:
        return 'PRICE NOT CONFIRMED'
    return 'PRICE INCONCLUSIVE'

def main():
    manifest = json.load(open(WORK/'frozen_manifest.json'))
    st, skipped, nev = load_capture_states()
    qj, npr, ym = load_holdout_prices(st)
    print('HOLDOUT states', len(st), 'games', st['event_id'].nunique(), 'dates', sorted(st['slate_date'].unique()),
          'skipped_no_final', skipped, 'raw_events', nev)
    print('HOLDOUT prices', len(qj), 'leader quotes', 'games', qj['event_id'].nunique(), 'dates', sorted(qj['slate_date'].unique()),
          'price_rows', npr, 'y_mismatch', ym, 'spread_max', float(qj['spread'].max()) if len(qj) else None)
    # state candidates
    srows = []
    for r in manifest['state_candidates_unique']:
        d = score_state_rule(st, r); p = score_price_rule(qj, r)
        row = {k:r.get(k) for k in ['variant_id','rule','mask_sig','scope','T','M','disc_n','disc_games','disc_dates','disc_hit','disc_game_n','disc_game_hit','disc_game_wilson_lo','disc_ask','disc_edge','p_cons','bh_q','F1_hit','F2_hit','F3_hit','F1_game_hit','F2_game_hit','F3_game_hit','mt_pass']}
        row.update(d); row.update(p)
        row['verdict'] = state_verdict(d)
        row['price_verdict'] = price_verdict(p)
        srows.append(row)
    # price-only candidates (frozen from discovery; failed BH)
    prows = []
    for r in manifest['price_candidates_unique']:
        p = score_price_rule(qj, r)
        row = {k:r.get(k) for k in ['variant_id','rule','mask_sig','scope','T','M','disc_n','disc_games','disc_dates','disc_hit','disc_ask','disc_edge','p_edge_cons','bh_q','b_F2_hit','b_F2_edge','b_F3_hit','b_F3_edge','mt_pass']}
        row.update(p); row['verdict'] = price_verdict(p)
        prows.append(row)
    sdf = pd.DataFrame(srows); pdf = pd.DataFrame(prows)
    sdf.to_csv(WORK/'holdout_state_results.csv', index=False)
    pdf.to_csv(WORK/'holdout_price_results.csv', index=False)
    print('\nSTATE frozen unique results (n=',len(sdf),'):')
    print(sdf[['variant_id','rule','disc_games','disc_hit','hold_n','hold_games','hold_hit','hold_game_n','hold_game_hit','price80_n','price80_games','price80_hit','price80_edge','verdict']].sort_values(['hold_game_n','hold_game_hit'], ascending=[False,False]).to_string(index=False))
    print('\nPRICE frozen unique results (n=',len(pdf),'):')
    print(pdf[['variant_id','rule','disc_games','disc_hit','disc_edge','price80_n','price80_games','price80_hit','price80_ask','price80_edge','verdict']].sort_values(['price80_n'], ascending=False).head(20).to_string(index=False))
    print('\nCOUNTS verdicts states:', sdf['verdict'].value_counts().to_dict())
    print('COUNTS verdicts price:', pdf['verdict'].value_counts().to_dict())
    summary = dict(holdout_states=len(st), holdout_games=int(st['event_id'].nunique()),
                   holdout_dates=sorted(st['slate_date'].unique().tolist()),
                   skipped_no_final=skipped, holdout_price_quotes=len(qj),
                   holdout_price_games=int(qj['event_id'].nunique()),
                   holdout_price_dates=sorted(qj['slate_date'].unique().tolist()),
                   price_rows=npr, y_mismatch=ym,
                   state_verdict_counts=sdf['verdict'].value_counts().to_dict(),
                   price_verdict_counts=pdf['verdict'].value_counts().to_dict())
    json.dump(summary, open(WORK/'holdout_summary.json','w'), indent=1, default=str)
    print('wrote', WORK/'holdout_state_results.csv', WORK/'holdout_price_results.csv', WORK/'holdout_summary.json')

if __name__ == '__main__':
    main()
