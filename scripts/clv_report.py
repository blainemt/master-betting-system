"""Closing-line value of app-surfaced pregame picks against REAL closing lines.
Entry = explicitly stored raw market_nv when available, otherwise legacy fair_prob; close = last pregame paired
book capture at the same line (pick_settlement.close_nv; Dabble/DFS/Kalshi excluded from the close).
CLV = close - entry for the selected side. Also tests whether the model's lean (model_prob - entry)
predicts the move (slope), and close vs the venue break-even. Game-clustered bootstrap CIs.
Run: python3 scripts/clv_report.py -> data/iteration/clv_report.json"""
import json, os, random, sqlite3
UNSHRINK = os.environ.get("CLV_UNSHRINK", "0") == "1"  # fair_prob matches raw no-vig better than the shrunk value (checked Oct 28)
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
c = sqlite3.connect(f"file:{ROOT/'data/master.db'}?mode=ro", uri=True, timeout=60); c.row_factory = sqlite3.Row
st = {r[0]: json.loads(r[1]) for r in c.execute('SELECT pick_id,payload FROM pick_settlement')}
seen = set(); rows = []
for r in c.execute("""SELECT p.*,e.start_utc est FROM pick_log p JOIN events e USING(event_id) WHERE p.shown_at<e.start_utc
                      AND ifnull(p.flags,'') NOT LIKE '%placed_in_game%' AND p.fair_prob IS NOT NULL ORDER BY p.shown_at,p.id"""):
    k = (r['event_id'], r['player'] or '', r['market'], r['selection'], r['line'], r['venue'])
    if k in seen: continue
    seen.add(k); s = st.get(r['id']) or {}
    if s.get('close_nv') is None: continue
    shrink = next((float(f.split('=', 1)[1]) for f in json.loads(r['flags'] or '[]') if f.startswith('calibration_shrink=')), .85)
    entry = r['market_nv'] if r['market_nv'] is not None else ((.5 + (r["fair_prob"] - .5) / shrink) if UNSHRINK else r["fair_prob"])
    rows.append(dict(league=r['league'], venue=r['venue'], ev=r['event_id'], entry=entry, close=s['close_nv'], clv=s['close_nv'] - entry,
                     lean=None if r['model_prob'] is None else r['model_prob'] - entry, be=r['venue_implied'], prop=bool(r['player']),
                     hours=None))
def boot(sub, f, n=2000):
    by = {}
    for r in sub: by.setdefault(r['ev'], []).append(r)
    if len(by)<2: return None  # one game cannot estimate between-game uncertainty
    keys = list(by); rnd = random.Random(11); out = []
    for _ in range(n):
        s = [r for k in (rnd.choice(keys) for _ in keys) for r in by[k]]; v = f(s)
        if v is not None: out.append(v)
    out.sort(); return [out[int(.025 * len(out))], out[int(.975 * len(out)) - 1]] if out else None
mean = lambda s, k: sum(r[k] for r in s) / len(s) if s else None
def slope(s):
    s = [r for r in s if r['lean'] is not None]
    if len(s) < 3: return None
    mx, my = mean(s, 'lean'), mean(s, 'clv'); vx = sum((r['lean'] - mx) ** 2 for r in s)
    return sum((r['lean'] - mx) * (r['clv'] - my) for r in s) / vx if vx else None
res = {}
groups = {'all': rows}
for lg in sorted({r['league'] for r in rows}): groups[lg] = [r for r in rows if r['league'] == lg]
groups['model leans toward pick (lean>=0.05)'] = [r for r in rows if r['lean'] is not None and r['lean'] >= .05]
groups['model leans toward pick (lean>=0.10)'] = [r for r in rows if r['lean'] is not None and r['lean'] >= .10]
for g, s in groups.items():
    if not s: continue
    res[g] = dict(n=len(s), games=len({r['ev'] for r in s}), mean_clv=mean(s, 'clv'), clv_ci95=boot(s, lambda x: mean(x, 'clv')),
                  pct_positive=sum(r['clv'] > 0 for r in s) / len(s), pct_negative=sum(r['clv'] < 0 for r in s) / len(s),
                  lean_slope=slope(s), lean_slope_ci95=boot(s, slope))
(ROOT / ('data/iteration/clv_report_unshrunk.json' if UNSHRINK else 'data/iteration/clv_report.json')).write_text(json.dumps(res, indent=1))
for g, v in res.items(): print(g, {k: (round(x, 4) if isinstance(x, float) else [round(y, 4) for y in x] if isinstance(x, list) else x) for k, x in v.items()})
