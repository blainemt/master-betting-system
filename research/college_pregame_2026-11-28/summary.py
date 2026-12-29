#!/usr/bin/env python3
"""Print the requested fixed 15-line research summary."""
import json
from pathlib import Path
H=Path(__file__).resolve().parent;r=json.loads((H/'results.json').read_text());m=r['replay_2026']['markets']
def row(s,k,kind):
 x=m[s][k];q=x['scores'];a=q[kind];b=q['mid'];return f"{s.upper()} {k}: {x['games']} games; {kind}/mid Brier {a['brier']:.5f}/{b['brier']:.5f}, LL {a['logloss']:.5f}/{b['logloss']:.5f}."
lines=[
 'Decision: NOT_GO; no live wiring or trades.',
 'Kalshi listings: 237,890 settled across the six series and both tiers.',
 f"Pregame candles: {r['candle_coverage']['distinct_priced_tickers']:,} tickers and {r['candle_coverage']['price_rows']:,} price points.",
 f"Archive gap: {sum(x['not_retrieved'] for x in r['retrieval_coverage']):,} matched eligible markets remain unfetched.",
 row('cfb','winner','model'),row('cfb','spread','model'),row('cfb','total','model'),
 row('cbb','winner','blend'),row('cbb','spread','blend'),row('cbb','total','blend'),
 f"CBB 75%+ spread pool: {m['cbb']['spread']['pool_75pct']['bets']:,} contracts, ROI {m['cbb']['spread']['pool_75pct']['roi']:.2%}.",
 f"CBB 75%+ total pool: {m['cbb']['total']['pool_75pct']['bets']:,} contracts, ROI {m['cbb']['total']['pool_75pct']['roi']:.2%}.",
 'The simpler GLM led five of six earlier-season family diagnostics; no 2026 retest.',
 'The 2026 replay is exposed and lacks committed college R383 custody; no edge is certified.',
 'Validation: 32 tests passed; REPORT.md, results.json, FEATURES.md and shadow files are in the work directory.'
]
assert len(lines)==15
print('\n'.join(lines))
