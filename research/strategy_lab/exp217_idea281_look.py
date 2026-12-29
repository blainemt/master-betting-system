"""IDEA-281 Dec 8 look per exp211_ADDENDUM_1_leggrades.md (outcomes from leg_grades). PAPER, read-only. Refuses if exp211_LOOK_281_dec08.json exists."""
import sys, os, json, hashlib, datetime
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H)
import numpy as np, pandas as pd
import exp217_lib as L
from exp211_freeze_gap8 import boot_contrast
LP = os.path.join(H, 'exp211_IDEA281_dec08_gap8_list.json'); LOOK = os.path.join(H, 'exp211_LOOK_281_dec08.json'); LOG = os.path.join(H, 'exp211_ledger_281_log.jsonl')
def main():
    if os.path.exists(LOOK): print('LOOK ALREADY TAKEN'); return
    sha = hashlib.sha256(open(LP, 'rb').read()).hexdigest(); assert sha == 'c1761be03221d851cb9cdf0b45fa2a7885320bb345dad5587726b1f9937ead5a', sha
    F = json.load(open(LP)); latest = L.lg_latest(); tickets = {s['ticker']: s['tag'] for s in F['settlement_status_at_lock']}
    y = {}; status = {}
    for tk, tag in tickets.items():
        r = latest.get(tk); status[tag] = None if r is None else dict(graded_complete=r['graded_complete'], n_unfinalized=r['n_unfinalized'], ticket_result=r['ticket_result'], n_hit=r['n_hit'], n_miss=r['n_miss'], n_void=r['n_void'])
        if r is None: continue
        for l in r['legs']:
            if l['outcome'] in ('hit', 'miss'): y[(l['market_ticker'], l['side'])] = 1.0 if l['outcome'] == 'hit' else 0.0
    d = pd.DataFrame([dict(l, y=y.get((l['ticker'], l['side']))) for l in F['legs']]); n_list = len(d); d = d.dropna(subset=['y'])
    d['e'] = d.y - d.side_ask - d.fee.fillna(0); d['legdate'] = '2026-12-08'
    out = dict(ts=datetime.datetime.now().astimezone().isoformat(timespec='seconds'), idea='IDEA-281', slate='2026-12-08', list_sha256=sha, outcome_source='leg_grades (exp211_ADDENDUM_1_leggrades.md)',
               ticket_status=status, n_list_legs=n_list, n_graded_unique_legs=int(len(d)), n_games=int(d.game.nunique()), n_days=1, date_min='2026-12-08', date_max='2026-12-08', flag='TOO SHORT (single slate)',
               base_miss=round(float((d.y == 0).mean()), 4))
    for flag in ('gap8', 'R278'):
        a = d[d[flag]]; b = d[~d[flag]]; pt, ci = boot_contrast(d, flag)
        out[flag] = dict(n_flag=int(len(a)), n_rest=int(len(b)), flag_hit=round(float(a.y.mean()), 4), flag_mean_ask=round(float(a.side_ask.mean()), 4), rest_hit=round(float(b.y.mean()), 4), rest_mean_ask=round(float(b.side_ask.mean()), 4),
                         flag_e_pp=round(100 * float(a.e.mean()), 2), rest_e_pp=round(100 * float(b.e.mean()), 2), contrast_pp=pt, contrast_CI90=ci,
                         misses_removed=int((a.y == 0).sum()), total_misses=int((d.y == 0).sum()), hits_removed=int((a.y == 1).sum()), total_hits=int((d.y == 1).sum()),
                         precision=round(float((a.y == 0).mean()), 4), flag_games=int(a.game.nunique()),
                         by_sport={s: dict(n=int(len(g)), misses=int((g.y == 0).sum())) for s, g in a.groupby('sport')},
                         missed_legs=[dict(ticker=r.ticker, side=r.side, leg=r.leg, ask=r.side_ask, model_p=round(r.model_p, 3), gap_src=r.gap_src) for r in a[a.y == 0].itertuples()])
    out['IDEA281_expect_le_-5pp_met'] = bool(out['gap8']['contrast_pp'] <= -5)
    out['IDEA278_R278_precision_gt_.19'] = bool(out['R278']['precision'] > 0.19); out['IDEA278_R278_precision_gt_slate_base'] = bool(out['R278']['precision'] > out['base_miss'])
    json.dump(out, open(LOOK, 'w'), indent=1, default=float)
    open(LOG, 'a').write(json.dumps(dict(ts=out['ts'], slate='2026-12-08', list_sha256=sha, status='LOOK TAKEN from leg_grades (addendum 1)', gap8_contrast_pp=out['gap8']['contrast_pp'], CI90=out['gap8']['contrast_CI90'])) + '\n')
    print(json.dumps(out, indent=1, default=float))
if __name__ == '__main__': main()
