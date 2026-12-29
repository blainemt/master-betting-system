"""Blaine's full Kalshi combo history (read-only pulls in raw/)."""
import json, math, collections
from pathlib import Path
HERE = Path(__file__).parent
def run():
    d = json.loads((HERE / 'raw/portfolio.json').read_text())
    st = d['/trade-api/v2/portfolio/settlements?limit=200']['settlements']
    fills = d['/trade-api/v2/portfolio/fills?limit=200']['fills']
    rows = json.loads((HERE / 'raw/combo_summary.json').read_text())
    settled = [s for s in st]
    cost = sum(float(s['yes_total_cost_dollars']) + float(s['no_total_cost_dollars']) for s in settled)
    fees = sum(float(s['fee_cost']) for s in settled); rev = sum(s['revenue'] for s in settled) / 100
    # implied win chance per settled combo = avg YES fill price
    buy = collections.defaultdict(lambda: [0., 0.])
    for f in fills:
        if f['side'] == 'yes' and f['action'] == 'buy':
            b = buy[f['ticker']]; b[0] += float(f['count_fp']) * float(f['yes_price_dollars']); b[1] += float(f['count_fp'])
    implied = {t: v[0] / v[1] for t, v in buy.items() if v[1]}
    exp_wins = sum(implied.get(s['ticker'], 0) for s in settled if s['market_result'] in ('yes', 'no'))
    fin = [r for r in rows if r['status'] == 'finalized']
    miss = collections.Counter(r['miss'] for r in fin)
    out = dict(settled=len(settled), cost=round(cost, 2), fees=round(fees, 2), revenue=rev,
               yes_results=sum(s['market_result'] == 'yes' for s in settled), expected_wins_at_fill_prices=round(exp_wins, 3),
               p_zero_wins=round(math.exp(-exp_wins), 3), legs_median=sorted(r['n'] for r in fin)[len(fin) // 2],
               misses_per_losing_combo=dict(sorted(miss.items())), lost_by_one=miss.get(1, 0), lost_by_two=miss.get(2, 0),
               fee_share_of_cost=round(fees / cost, 3), open=[r['t'] for r in rows if r['status'] == 'active'])
    (HERE / 'history.json').write_text(json.dumps(out, indent=1)); return out
if __name__ == '__main__': print(json.dumps(run(), indent=1))
