"""quant_eq_r2 settlement join + CSV converter (built 2026-12-16 by Grok Bot). PAPER ONLY. COUNTS ONLY -- NO LOOK.

For each archived leg (contract_id, side) in archive/<tip PT date>.jsonl, picks the decision row fixed by prereg addendum A1
(the LAST archived snapshot whose decision_at is >= 3 min before tip_at), attaches the Kalshi market settlement, and writes
joined/<date>.csv (one row per leg).

Settlement sources, in order (no paid APIs, no auth, no orders):
  1. research/forward_tracker/results.jsonl  (read-only; same Kalshi public `result` cache the forward-tracker grader uses)
  2. settlements.jsonl in this folder         (this script's own append-only cache)
  3. Kalshi public GET /markets?event_ticker=<event> (same read-only source as forward_tracker/grader.py fetch_results);
     only finalized/settled/determined markets are cached; also keeps expiration_value + settlement_ts for the later
     score_forward.py converter (team_score / settle_available_at).

`outcome` = the Kalshi MARKET result: 'yes' | 'no' | 'void' (Kalshi 'scalar'), '' when unsettled/unmatched. It is NOT
side-relative and this script never compares outcomes with model_p_asof or asks. stdout prints COUNTS ONLY
(legs per date/sport/market, settled/unsettled/unmatched). No hit rates, Brier, ROI, or outcome-vs-p anything.
Does not modify asof_archiver.py, capture.py, the prereg, archive/, data/ or forward_tracker files.
  usage: python3 join_settlement.py [--no-fetch]
"""
import csv, json, sys, time, glob, urllib.request, urllib.parse
from collections import Counter, defaultdict
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
FT_RESULTS = ROOT / 'research' / 'forward_tracker' / 'results.jsonl'
CACHE = HERE / 'settlements.jsonl'
OUT = HERE / 'joined'
PT = ZoneInfo('America/Los_Angeles')
KALSHI = 'https://api.elections.kalshi.com/trade-api/v2/markets'
FINAL = ('finalized', 'settled', 'determined')
MIN_LEAD = timedelta(minutes=3)
COLS = ['date', 'sport', 'market', 'ticker', 'side', 'ask', 'model_p_asof', 'outcome',
        # extras for the later score_forward.py converter (no outcome math here)
        'settle_status', 'settled_at', 'expiration_value', 'event_ticker', 'game_id', 'team_id', 'alt_threshold',
        'main_team_total_at_decision', 'decision_at', 'tip_at', 'mins_before_tip', 'ask_size', 'model_version',
        'capture_id', 'n_snapshots']


def ts(s): return datetime.fromisoformat(s.replace('Z', '+00:00'))


def read_jsonl(p):
    out = []
    if not Path(p).exists(): return out
    for line in open(p):
        line = line.strip()
        if not line: continue
        try: out.append(json.loads(line))
        except json.JSONDecodeError: pass  # tolerate a torn/glued line (BUG-048 style); never rewrite the file
    return out


def load_legs():
    """{date: {(contract, side): (decision_row, n_snapshots)}} using the addendum-A1 decision rule."""
    legs = {}
    for p in sorted(glob.glob(str(HERE / 'archive' / '*.jsonl'))):
        d = Path(p).stem; by = defaultdict(list)
        for r in read_jsonl(p): by[(r['contract_id'], r['side'])].append(r)
        legs[d] = {}
        for k, rs in by.items():
            ok = [r for r in rs if ts(r['tip_at']) - ts(r['decision_at']) >= MIN_LEAD]
            if ok: legs[d][k] = (max(ok, key=lambda r: r['decision_at']), len(rs))
    return legs


def norm(m, src):
    res = m.get('result')
    if m.get('status') not in FINAL or res not in ('yes', 'no', 'scalar'): return None
    return dict(ticker=m['ticker'], result='void' if res == 'scalar' else res, kalshi_result=res, kalshi_status=m.get('status'),
                settled=m.get('settlement_ts') or m.get('close_time'), expiration_value=m.get('expiration_value'),
                settlement_value=m.get('settlement_value_dollars'), source=src,
                fetched_at=datetime.now(PT).isoformat(timespec='seconds'))


def get(url, tries=3):
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers={'Accept': 'application/json', 'User-Agent': 'master-betting-paper-settle/1.0'})
            return json.load(urllib.request.urlopen(req, timeout=30))
        except Exception:
            if i == tries - 1: raise
            time.sleep(1.5 * (i + 1))


def event_markets(ev):
    out, cur = [], ''
    while True:
        q = {'event_ticker': ev, 'limit': 1000}
        if cur: q['cursor'] = cur
        j = get(KALSHI + '?' + urllib.parse.urlencode(q)); ms = j.get('markets', []); out += ms; cur = j.get('cursor')
        if not cur or not ms: return out


def main():
    fetch = '--no-fetch' not in sys.argv
    legs = load_legs()
    want = {k[0] for d in legs.values() for k in d}
    settle = {}
    for r in read_jsonl(FT_RESULTS):  # source 1 (read-only)
        t = r.get('ticker')
        if t in want and r.get('result') in ('yes', 'no', 'scalar'):
            settle[t] = dict(ticker=t, result='void' if r['result'] == 'scalar' or r.get('status') == 'void' else r['result'],
                             settled=r.get('settled'), expiration_value=r.get('expiration_value'), source='forward_tracker')
    for r in read_jsonl(CACHE):  # source 2 (own cache; richer, wins)
        if r.get('ticker') in want: settle[r['ticker']] = r
    seen_status, unmatched_events, fetch_err = {}, set(), set()
    need = {t for t in want if t not in settle or settle[t].get('expiration_value') in (None, '')}
    if fetch and need:  # source 3: free public Kalshi GET per event
        new = []
        for ev in sorted({t.rsplit('-', 1)[0] for t in need}):
            try: ms = event_markets(ev)
            except Exception as e: fetch_err.add(ev); print(f'[warn] fetch {ev}: {type(e).__name__}', file=sys.stderr); continue
            if not ms: unmatched_events.add(ev)
            for m in ms:
                if m['ticker'] not in want: continue
                seen_status[m['ticker']] = m.get('status')
                if m['ticker'] in need:
                    r = norm(m, 'kalshi_public_event_get')
                    if r: settle[m['ticker']] = r; new.append(r)
            time.sleep(0.2)
        if new:
            with open(CACHE, 'a') as fh:
                for r in new: fh.write(json.dumps(r, separators=(',', ':')) + '\n')
        print(f'fetched {len(new)} new settlement rows into {CACHE.name}; events with fetch errors={len(fetch_err)}, empty events={len(unmatched_events)}')
    OUT.mkdir(exist_ok=True)
    tab = Counter(); ev_present = Counter()
    for d, L in sorted(legs.items()):
        rows = []
        for (tk, side), (r, n) in sorted(L.items()):
            s = settle.get(tk)
            if s: st = 'settled'
            elif tk in seen_status: st = 'unsettled'  # market exists, not final yet
            elif not fetch: st = 'unsettled_or_unmatched_nofetch'
            else: st = 'unmatched'  # Kalshi event fetch did not return the ticker (or fetch failed)
            sport, mkt = r['sport'], r['market_type']
            tab[(d, sport, mkt, st)] += 1
            if s and s.get('expiration_value') not in (None, ''): ev_present[(d, sport, mkt)] += 1
            mins = (ts(r['tip_at']) - ts(r['decision_at'])).total_seconds() / 60
            rows.append(dict(date=d, sport=sport, market=mkt, ticker=tk, side=side, ask=r.get('side_ask'), model_p_asof=r['model_p_asof'],
                             outcome=s['result'] if s else '', settle_status=st, settled_at=(s or {}).get('settled') or '',
                             expiration_value=(s or {}).get('expiration_value') or '', event_ticker=tk.rsplit('-', 1)[0],
                             game_id=r['game_id'], team_id=r['team_id'], alt_threshold=r['alt_threshold'],
                             main_team_total_at_decision=r.get('main_team_total_at_decision'), decision_at=r['decision_at'],
                             tip_at=r['tip_at'], mins_before_tip=round(mins, 1), ask_size=r.get('ask_size'),
                             model_version=r['model_version'], capture_id=r['capture_id'], n_snapshots=n))
        with open(OUT / f'{d}.csv', 'w', newline='') as fh:
            w = csv.DictWriter(fh, fieldnames=COLS); w.writeheader(); w.writerows(rows)
    # COUNTS ONLY
    print('\nCOUNTS ONLY (legs = contract x side; decision row = last archived snapshot >= 3 min pre-tip). No outcome values shown.')
    hdr = f"{'date':<11}{'sport':<7}{'market':<16}{'legs':>6}{'settled':>9}{'unsettled':>11}{'unmatched':>11}{'w/ exp_value':>14}"
    print(hdr); print('-' * len(hdr))
    keys = sorted({k[:3] for k in tab}); tot = Counter()
    for k in keys:
        se = tab[k + ('settled',)]; un = tab[k + ('unsettled',)] + tab[k + ('unsettled_or_unmatched_nofetch',)]; um = tab[k + ('unmatched',)]
        n = se + un + um; tot.update(legs=n, settled=se, unsettled=un, unmatched=um, ev=ev_present[k])
        print(f'{k[0]:<11}{k[1]:<7}{k[2]:<16}{n:>6}{se:>9}{un:>11}{um:>11}{ev_present[k]:>14}')
    print('-' * len(hdr))
    print(f"{'TOTAL':<34}{tot['legs']:>6}{tot['settled']:>9}{tot['unsettled']:>11}{tot['unmatched']:>11}{tot['ev']:>14}")
    print(f'wrote {", ".join(str((OUT / (d + ".csv")).relative_to(HERE)) for d in sorted(legs))}')


if __name__ == '__main__':
    main()
