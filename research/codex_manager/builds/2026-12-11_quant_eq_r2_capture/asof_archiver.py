"""As-of model_p archiver for quant_eq_r2 (frozen 2026-12-11 by Codex Manager, Grok work, BEFORE any tip >= 2026-12-12 PT).
Paper-only. Reads only this folder's public-ask snapshots (data/*.jsonl); no orders, no auth, no outcomes, no DB.
Incumbent model 'qeq_r2_incumbent_v0' (fixed constants, nothing fit):
  team totals: main team total k* = strike where the same-snapshot YES mid ladder crosses 0.5 (linear interp, needs a bracket).
    NBA/NCAAB/NFL: X ~ Normal(k*, SIGMA[sport]); NHL: X ~ Poisson(k* + 1/6).  p_yes = P(X > strike); p_no = 1 - p_yes.
  NHL spread ('TEAM wins by over s'): lambdas = NHL team-total k*+1/6 for each team (same snapshot); Skellam P(team - opp > s).
Every 20 min, for contracts whose tip (occurrence_datetime) is 3-90 min away and tip PT date >= 2026-12-12, appends one row per
(contract, side, snapshot) to archive/<tip PT date>.jsonl with capture_id quant_eq_r2_<date>. Never rewrites a row."""
import json, math, sys, time, glob
from datetime import datetime, timezone, timedelta
from zoneinfo import ZoneInfo
from pathlib import Path
HERE = Path(__file__).resolve().parent; PT = ZoneInfo('America/Los_Angeles'); VERSION = 'qeq_r2_incumbent_v0'
SIGMA = {'nba': 11.5, 'ncaab': 10.5, 'nfl': 9.5}
SPORT = {'KXNBATEAMTOTAL': 'nba', 'KXNCAAMBTEAMTOTAL': 'ncaab', 'KXNFLTEAMTOTAL': 'nfl', 'KXNHLTEAMTOTAL': 'nhl', 'KXNHLSPREAD': 'nhl'}
START = datetime(2026, 12, 12).date()
def f(x):
    try: return float(x)
    except (TypeError, ValueError): return None
def ts(s): return datetime.fromisoformat(s.replace('Z', '+00:00'))
def team(r): return r['ticker'].rsplit('-', 1)[1].rstrip('0123456789')
def pois_sf(lam, k):  # P(X > k)
    n = math.floor(k); c = sum(math.exp(-lam) * lam**i / math.factorial(i) for i in range(n + 1)); return max(0.0, 1 - c)
def pois_pmf(lam, n=25): return [math.exp(-lam) * lam**i / math.factorial(i) for i in range(n)]
def main_line(rows):
    pts = sorted((f(r['floor_strike']), (f(r['yes_bid_dollars']) + f(r['yes_ask_dollars'])) / 2) for r in rows
                 if f(r.get('floor_strike')) is not None and f(r.get('yes_ask_dollars')) and f(r.get('yes_bid_dollars')) is not None)
    for (k1, m1), (k2, m2) in zip(pts, pts[1:]):
        if m1 >= 0.5 >= m2 and m1 != m2: return k1 + (m1 - 0.5) / (m1 - m2) * (k2 - k1)
    return None
def archive(now, test=False):
    rows = []
    for p in sorted(glob.glob(str(HERE / 'data' / '*.jsonl')))[-2:]:
        rows += [json.loads(l) for l in open(p)]
    if not rows: return 0
    last = max(r['captured_at'] for r in rows)
    snap = [r for r in rows if r['captured_at'] == last]
    if (now - ts(last)) > timedelta(minutes=25): return 0
    ladders = {}
    for r in snap:
        if r['series'].endswith('TEAMTOTAL'): ladders.setdefault((r['series'], r['event_ticker'].split('-', 1)[1], team(r)), []).append(r)
    mains = {k: main_line(v) for k, v in ladders.items()}
    out = {}
    for r in snap:
        tip = ts(r['occurrence_datetime']); mins = (tip - ts(last)).total_seconds() / 60
        tdate = tip.astimezone(PT).date()
        if not test and (tdate < START or not 3 <= mins <= 90): continue
        sport = SPORT[r['series']]; key = r['event_ticker'].split('-', 1)[1]; t = team(r); s = f(r['floor_strike'])
        if s is None: continue
        if r['series'] == 'KXNHLSPREAD':
            teams = [k[2] for k in mains if k[0] == 'KXNHLTEAMTOTAL' and k[1] == key and mains[k] is not None]
            opp = [x for x in teams if x != t]
            lt = mains.get(('KXNHLTEAMTOTAL', key, t))
            if lt is None or len(opp) != 1: continue
            lo = mains[('KXNHLTEAMTOTAL', key, opp[0])]; a, b = pois_pmf(lt + 1/6), pois_pmf(lo + 1/6)
            p_yes = sum(a[i] * b[j] for i in range(25) for j in range(25) if i - j > s); main = None; mtype = 'nhl_spread'
        else:
            main = mains.get((r['series'], key, t))
            if main is None: continue
            p_yes = pois_sf(main + 1/6, s) if sport == 'nhl' else 0.5 * math.erfc((s - main) / (SIGMA[sport] * math.sqrt(2))); mtype = 'team_total_alt'
        p_yes = min(max(p_yes, 1e-4), 1 - 1e-4)
        for side, p, ask, size in (('yes', p_yes, r.get('yes_ask_dollars'), r.get('yes_ask_size_fp')), ('no', 1 - p_yes, r.get('no_ask_dollars'), r.get('no_ask_size_fp'))):
            out.setdefault(tdate.isoformat(), []).append(dict(capture_id=f'quant_eq_r2_{tdate.isoformat()}', protected_cohort_id='', record_kind='single_contract',
                sport=sport, market_type=mtype, game_id=key, contract_id=r['ticker'], team_id=t, direction='over', side=side, alt_threshold=s,
                main_team_total_at_decision=main, decision_at=last, tip_at=r['occurrence_datetime'], model_p_asof=round(p, 6), model_p_asof_at=last,
                model_version=VERSION, side_ask=f(ask), side_ask_at=last, ask_size=f(size), archived_at=now.isoformat()))
    if test: return sum(len(v) for v in out.values()), out
    n = 0
    for d, recs in out.items():
        path = HERE / 'archive' / f'{d}.jsonl'; path.parent.mkdir(exist_ok=True)
        seen = {(j['contract_id'], j['side'], j['decision_at']) for j in map(json.loads, open(path))} if path.exists() else set()
        with open(path, 'a') as fh:
            for x in recs:
                if (x['contract_id'], x['side'], x['decision_at']) not in seen: fh.write(json.dumps(x) + '\n'); n += 1
    return n
if __name__ == '__main__':
    if '--test' in sys.argv:
        n, out = archive(datetime.now(timezone.utc), test=True); print('TEST rows', n, {k: len(v) for k, v in out.items()})
        import collections; print(collections.Counter((x['market_type'], x['sport']) for v in out.values() for x in v))
        ex = [x for v in out.values() for x in v][:2]; print(json.dumps(ex)[:900]); sys.exit()
    while True:
        try: print(datetime.now(timezone.utc).isoformat(), 'archived', archive(datetime.now(timezone.utc)), flush=True)
        except Exception as e: print('ERR', repr(e), flush=True)
        if '--loop' not in sys.argv: break
        time.sleep(300)
