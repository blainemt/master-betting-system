"""Exp 143 helper (IDEA-177 retro): spread (yes_ask - yes_bid) at quote time for each Exp 73 leg, rebuilt OFFLINE from exp73_cache (no network). Mirrors exp73_idea107_autopsy.ask() exactly."""
import os, json, datetime as dt, collections
H = os.path.dirname(os.path.abspath(__file__)); R = os.path.abspath(os.path.join(H, '../..')); C = os.path.join(H, 'exp73_cache')
def cget(path):
    fp = os.path.join(C, path.strip('/').replace('/', '_').replace('?', '_').replace('&', '_').replace('=', '')[:200] + '.json')
    return json.load(open(fp)) if os.path.exists(fp) else {}
def quote(t, side, ts):
    q = f'?start_ts={ts - 1800}&end_ts={ts}&period_interval=1'
    c = cget(f"/series/{t.split('-')[0]}/markets/{t}/candlesticks" + q).get('candlesticks') or cget(f'/historical/markets/{t}/candlesticks' + q).get('candlesticks') or []
    def val(d):
        v = d.get('close_dollars', d.get('close')) if d else None
        if v is None: return None
        v = float(v); v = v / 100 if v > 1 else v
        return v if 0 < v < 1 else None
    for cd in reversed(c):
        ya, yb = val(cd.get('yes_ask') or {}), val(cd.get('yes_bid') or {})
        v = ya if side == 'yes' else yb
        if v is None: continue
        return dict(a=v if side == 'yes' else 1 - v, ya=ya, yb=yb, spread=None if (ya is None or yb is None) else round(ya - yb, 4))
    return None
def first_fill_ts():
    rows = [json.loads(l) for l in open(os.path.join(R, 'data/real_kalshi_combos.jsonl')) if l.strip()]
    first = {}
    for c in rows:
        if 'event' in c: continue
        t = c.get('market_ticker') or c.get('ticker') or c.get('market'); pa = c.get('placed_at') or c.get('placed_pt')
        if t and pa:
            p = dt.datetime.fromisoformat(str(pa).replace('Z', '+00:00'))
            if t not in first or p < first[t]: first[t] = p
    for f in json.load(open(os.path.join(R, 'research/risk/raw_historical/hist_fills.json'))):
        if f['action'] != 'buy': continue
        p = dt.datetime.fromisoformat(f['created_time'].replace('Z', '+00:00')); t = f['market_ticker']
        if t not in first or p < first[t]: first[t] = p
    return first
def legs_with_spread():
    first = first_fill_ts(); L = json.load(open(os.path.join(H, 'exp73_idea107_legs.json'))); out = []; miss = 0; mism = 0
    for l in L:
        ts = int(first[l['ticket']].timestamp()) if l['ticket'] in first else None
        q = quote(l['leg'], l['side'], ts) if ts else None
        if q is None: miss += 1; out.append(dict(l, spread=None)); continue
        if l['a'] is not None and abs(q['a'] - l['a']) > 1e-9: mism += 1
        out.append(dict(l, spread=q['spread'], yb=q['yb'], ya=q['ya']))
    return out, dict(n=len(L), no_cache=miss, ask_mismatch=mism)
if __name__ == '__main__':
    o, d = legs_with_spread(); print(d, sum(1 for x in o if x['spread'] is not None))
