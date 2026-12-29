#!/usr/bin/env python3
"""Sweep 4/4b interim descriptive look (prereg_2026-12-01_sweep4_ncaab.md + sweep4b addendum).
Counts, coverage and E->C drift sizes ONLY. No settlement, no result, no ROI is read or computed.
Inputs read-only: research/ncaab/capture/quotes.jsonl, data/cbb/games.parquet (via build_event_map logic, output redirected to scratch)."""
import json, sys, collections, statistics as st
from datetime import datetime, timedelta, timezone
from pathlib import Path
ROOT = Path('/workspace/master-betting')
SCR = Path('/workspace/scratch/market_scout_2026-12-08'); SCR.mkdir(parents=True, exist_ok=True)
sys.path.insert(0, str(ROOT / 'research/ncaab/capture'))
import build_event_map as bem
bem.OUT = SCR / 'event_game_map_rebuilt.json'
bem.main()
emap = json.load(open(bem.OUT))
NOW = datetime.now(timezone.utc)
W0 = datetime(2026,12,1,8,0,tzinfo=timezone.utc); W1 = datetime(2026,12,15,8,0,tzinfo=timezone.utc)  # Dec 1-14 PT
FAM = {'KXNCAAMBGAME':'GAME','KXNCAAMBSPREAD':'SPREAD/TOTAL','KXNCAAMBTOTAL':'SPREAD/TOTAL','KXNCAAMB1H':'1H','KXNCAAMB1HSPREAD':'1H','KXNCAAMB1HTOTAL':'1H','KXNCAAMBTEAMTOTAL':'TEAM TOTAL'}
def pt(s): return datetime.fromisoformat(s.replace('Z','+00:00').replace(' ','T'))
E = {}; C = {}; meta = {}; seen = set(); codes = set(); unm = collections.Counter(); future = set(); outwin = set()
with open(ROOT/'research/ncaab/capture/quotes.jsonl') as f:
    for line in f:
        d = json.loads(line); tk = d['ticker']; code = d['event_ticker'].split('-',1)[1]; codes.add(code)
        m = emap.get(code) or {}
        if not m.get('game_id'): unm[m.get('reason','not_in_map')] += 1; continue
        tip = pt(m['start_utc'])
        if not (W0 <= tip < W1): outwin.add(code); continue
        if tip > NOW - timedelta(minutes=2): future.add(code); continue
        seen.add(tk); meta[tk] = (FAM.get(d['series'],'?'), code, m['game_day'])
        if d.get('yb') is None or d.get('ya') is None: continue
        ob = pt(d['observed_at']); dt = tip - ob
        if timedelta(hours=4) <= dt <= timedelta(hours=8):
            if tk not in E or ob < E[tk][0]: E[tk] = (ob, d['yb'], d['ya'])
        if timedelta(minutes=2) <= dt <= timedelta(minutes=45):
            if tk not in C or ob > C[tk][0]: C[tk] = (ob, d['yb'], d['ya'])
games = {meta[t][1] for t in seen}
out = dict(run_at_utc=NOW.isoformat(), event_codes_captured=len(codes),
  map_rebuilt=dict(collections.Counter('mapped' if v.get('game_id') else v.get('reason') for v in emap.values())),
  quote_rows_unmapped_by_reason=dict(unm), games_in_window_tipped=len(games), games_future_or_live=len(future), event_codes_outside_window=len(outwin),
  markets_tipped=len(seen), markets_with_C=len(C), markets_with_E=len(E), markets_with_both=len(set(C)&set(E)))
fam = collections.defaultdict(list)
for tk in set(C)&set(E):
    (_,eb,ea),(_,cb,ca) = E[tk], C[tk]
    fam[meta[tk][0]].append(dict(d=(cb+ca)/2-(eb+ea)/2, wideE=(ea-eb)>=0.06, two=(0<eb and ea<1 and 0<cb and ca<1), sprC=ca-cb))
res = {}
for k, rows in sorted(fam.items()):
    def summ(rs):
        if not rs: return None
        a = [abs(r['d']) for r in rs]
        return dict(n=len(rs), games=None, mean_abs_drift_c=round(100*st.mean(a),2), median_abs_c=round(100*st.median(a),2),
                    share_ge_3c=round(sum(x>=0.03-1e-9 for x in a)/len(a),3), mean_signed_yes_mid_drift_c=round(100*st.mean(r['d'] for r in rs),2),
                    D_rule_trigger_sides=sum(x>=0.03-1e-9 for x in a))
    res[k] = dict(all=summ(rows), two_sided=summ([r for r in rows if r['two']]), wide_at_E=summ([r for r in rows if r['wideE']]), narrow_at_E=summ([r for r in rows if not r['wideE']]),
                  close_spread_le_2c_share=round(sum(r['sprC']<=0.02+1e-9 for r in rows)/len(rows),3))
gcount = collections.defaultdict(set)
for tk in set(C)&set(E): gcount[meta[tk][0]].add(meta[tk][1])
for k in res: res[k]['games'] = len(gcount[k])
by_day = collections.Counter(meta[t][2] for t in C)
out.update(families=res, markets_with_C_by_game_day=dict(sorted(by_day.items())))
json.dump(out, open(ROOT/'research/market_scout/sweep4_interim_results.json','w'), indent=1)
print(json.dumps(out, indent=1))
