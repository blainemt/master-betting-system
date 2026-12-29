#!/usr/bin/env python3
"""Read-only live slip tracker web app. Serves research/live_tracker/latest.json (page_slot) as a phone page.
Only /t/<secret>/... paths exist; everything else is 404. Refresh button re-reads latest.json and runs compute.py
(rate limited to once per 60 s, one run at a time)."""
import html, json, os, subprocess, sys, threading, time, datetime as dt
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from zoneinfo import ZoneInfo

HERE = os.path.dirname(os.path.abspath(__file__))
TRACKER = os.path.dirname(HERE)
ROOT = os.path.dirname(os.path.dirname(TRACKER))          # /workspace/master-betting
LATEST = os.environ.get('TRACKER_LATEST') or os.path.join(TRACKER, 'latest.json')
PORT = int(os.environ.get('TRACKER_PORT', '8815'))
SECRET = open(os.path.join(HERE, '.secret')).read().strip()
PREFIX = '/t/' + SECRET
PT = ZoneInfo('America/Los_Angeles')
MIN_GAP = 60
STALE_MIN = 20

_lock = threading.Lock()
_state = {'running': False, 'last_start': 0.0, 'last_end': 0.0, 'last_rc': None, 'last_err': ''}


def load():
    for _ in range(5):       # compute.py writes latest.json in place; retry on a half-written read
        try:
            with open(LATEST) as fh:
                return json.load(fh), os.path.getmtime(LATEST)
        except (ValueError, OSError):
            time.sleep(0.4)
    return None, 0


def run_compute():
    try:
        p = subprocess.run([sys.executable, os.path.join(TRACKER, 'compute.py')], cwd=ROOT, capture_output=True, text=True, timeout=240)
        _state['last_rc'] = p.returncode
        _state['last_err'] = (p.stderr or '')[-400:] if p.returncode else ''
    except Exception as e:
        _state['last_rc'], _state['last_err'] = -1, str(e)[:300]
    finally:
        _state['last_end'] = time.time()
        _state['running'] = False


def trigger():
    """returns 'started' | 'running' | 'rate_limited'"""
    with _lock:
        if _state['running']:
            return 'running'
        if time.time() - _state['last_start'] < MIN_GAP:
            return 'rate_limited'
        _state['running'] = True
        _state['last_start'] = time.time()
    threading.Thread(target=run_compute, daemon=True).start()
    return 'started'


E = html.escape


def money(v):
    return '?' if v is None or v < 0 else ('$%s' % format(v, ',.2f'))


def pct(v):
    if v is None or v < 0:
        return 'unknown'
    if v == 0:
        return '0%'
    if v < 0.1:
        return '%.3f%%' % v
    if v < 10:
        return '%.2f%%' % v
    return '%.1f%%' % v


def card_kalshi(r):
    b = r.get('bucket') or ('busted' if r['status'] == 'lost' else 'won' if r['status'] == 'won' else 'alive')
    copies = r.get('copies', 1) or 1
    label = {'alive': 'ALIVE', 'busted': 'BUSTED', 'won': 'WON'}.get(b, b.upper())
    legs = r['legs']
    if b == 'busted':
        big = '<div class="big dead">0%</div><div class="sub">A leg already missed. This ticket cannot pay.</div>'
    elif b == 'won':
        big = '<div class="big won">WON</div><div class="sub">Every leg hit.</div>'
    else:
        hit = r['hit']
        if hit is None or hit < 0:
            big = '<div class="big">unknown</div>'
        else:
            pre = ('<span class="dim"> · pregame %s</span>' % pct(r['pre'])) if r.get('pre', -1) >= 0 else ''
            if r.get('unknown'):
                big = '<div class="big">≤ %s</div><div class="sub warn">Upper bound: %d leg(s) unpriced and left out.</div>' % (pct(hit), r['unknown'])
            else:
                big = '<div class="big">%s</div>' % pct(hit)
            big += '<div class="sub">chance every leg hits (live-priced)%s</div>' % pre
    stat = '%d hit · %d lost · %d open%s' % (r['won'], r['lost'], r['open'], (' · %d unpriced' % r['unknown']) if r.get('unknown') else '')
    buys = '<span class="chip">%d buys counted</span>' % copies if copies > 1 else ''
    mx = (' (%gx)' % round(r['payout_x'], 1)) if r.get('payout_x', -1) and r['payout_x'] > 0 else ''
    pay = ('Pays %s%s if it hits%s' % (money(r['payout']), mx, ' (all buys)' if copies > 1 else '')) if b != 'busted' else 'Would have paid %s' % money(r['payout'])
    d = ''
    if b == 'alive' and r.get('danger'):
        items = ''.join('<li><b>%s</b> <span class="p">%s</span><br><span class="dim">%s</span></li>' % (
            E(x['leg']), ('%.0f%% now' % x['p']) if x['p'] >= 0 else '?', E(x['detail'])) for x in r['danger'])
        more = r.get('danger_total', 0) - len(r['danger'])
        d = '<details><summary>Shakiest open legs (%d)</summary><ul>%s</ul>%s</details>' % (
            r.get('danger_total', 0), items, ('<div class="dim">+%d more</div>' % more) if more > 0 else '')
    note = ('<div class="dim">%s</div>' % E(r['note'])) if r.get('note') else ''
    return card(b, r['name'], 'Kalshi', label, big, '%d legs · stake %s · %s %s' % (legs, money(r['stake']), pay, buys), stat, d + note)


def card_dabble(r):
    b = r.get('bucket') or 'unknown'
    label = {'alive': 'ALIVE', 'busted': 'BUSTED', 'won': 'WON', 'lost': 'LOST', 'even': 'EVEN', 'unknown': 'LEGS UNKNOWN'}.get(b, b.upper())
    gn = r.get('group_n', 1) or 1
    if b == 'unknown' or r.get('legs_unknown'):
        big = '<div class="big dim2">n/a</div><div class="sub warn">Legs not on record, so no chance is shown.</div>'
    elif r.get('settled') or b in ('lost', 'won', 'even'):
        rp = r.get('realized')
        big = '<div class="big %s">%s</div><div class="sub">Settled · %s misses%s</div>' % (
            'won' if b == 'won' else 'dead' if b == 'lost' else '', money(rp) if rp is not None else 'settled',
            r.get('realized_misses', r.get('misses', '?')), (' · profit %s' % money_s(r.get('realized_profit'))) if r.get('realized_profit') is not None else '')
    elif b == 'busted':
        big = '<div class="big dead">%s</div><div class="sub">chance to get stake back. Still open, but it can no longer return its stake.</div>' % pct(r.get('back', 0))
        big += '<div class="sub dim">Most still reachable: %s</div>' % money(r.get('max_reach'))
    else:
        big = '<div class="big">%s</div><div class="sub">chance to get stake back or more</div>' % pct(r.get('back'))
        big += '<div class="grid3"><div><b>%s</b><span>full hit</span></div><div><b>%s</b><span>partial tier</span></div><div><b>%s</b><span>any payout*</span></div></div>' % (
            pct(r.get('full')), pct(r.get('part')), pct(r.get('any')))
        big += '<div class="sub dim">*any payout can be below the stake (Hedge partial tiers). Locked in so far: %s</div>' % money(r.get('locked'))
    tiers = ''
    if r.get('tiers') and b == 'alive':
        rows = ''.join('<tr><td>%d miss</td><td>%sx</td><td>%s</td><td>%s</td></tr>' % (t['k'], ('%g' % t['x']), money(t['usd']), pct(t['p'])) for t in r['tiers'])
        est = '<div class="dim warn">Partial tiers are an estimate (scaled table).</div>' if r.get('tier_est') else ''
        tiers = '<details><summary>Hedge payout tiers</summary><table><tr><th>misses</th><th>x</th><th>pays</th><th>chance</th></tr>%s</table>%s</details>' % (rows, est)
    d = ''
    if b in ('alive', 'busted') and r.get('danger'):
        items = ''.join('<li><b>%s</b> <span class="p">%s</span><br><span class="dim">%s</span></li>' % (
            E(x['leg']), ('%.0f%% now' % x['p']) if x['p'] >= 0 else '?', E(x['detail'])) for x in r['danger'])
        d = '<details><summary>Shakiest open legs (%d)</summary><ul>%s</ul></details>' % (r.get('danger_total', 0), items)
    dup = '<span class="chip">%d entries on same legs (counted separately)</span>' % gn if gn > 1 else ''
    meta = '%s picks · stake %s · top payout %s · %s %s' % (r['legs'] if r['legs'] else '?', money(r['stake']), money(r['payout']), E(str(r.get('mode') or 'Dabble')), dup)
    stat = '%s hit · %s lost · %s open · misses %s' % (r['won'], r['lost'], r['open'], r.get('misses', '?'))
    note = ('<div class="dim">%s</div>' % E(r['note'])) if r.get('note') else ''
    return card(b, r['name'], 'Dabble', label, big, meta, stat, tiers + d + note)


def card_closed(z, kind):
    if kind == 'settled':
        lost = z.get('pnl', 0) < 0
        miss = ('Missed: ' + '; '.join(E(m) for m in z.get('missed') or [])) if z.get('missed') else ''
        return card('lost' if lost else 'won', z['name'], 'Kalshi', 'SETTLED LOST' if lost else 'SETTLED WON',
                    '<div class="big %s">%s</div><div class="sub">Settled %s</div>' % ('dead' if lost else 'won', money_s(z.get('pnl', 0)), E(z.get('settled_pt') or '')),
                    '%s legs · cost %s' % (z.get('legs', '?'), money(z.get('cost'))), E(miss), '')
    sold = z.get('status') == 'sold'
    return card('even', z['name'], 'Kalshi', 'SOLD EARLY' if sold else 'CLOSED',
                '<div class="big dim2">%s</div><div class="sub">%s</div>' % (money_s(z['pnl']) if z.get('pnl') is not None else 'n/a', E(z.get('detail') or '')),
                'cost %s%s' % (money(z.get('cost')), (' · sold for %s' % money(z['back'])) if z.get('back', -1) >= 0 else ''), 'No live chance: no open position.', '')


def money_s(v):
    return ('+' if v >= 0 else '-') + money(abs(v))


def card(b, name, plat, label, big, meta, stat, extra):
    return ('<section class="card %s"><div class="top"><span class="plat">%s</span><span class="badge %s">%s</span></div>'
            '<h2>%s</h2>%s<div class="meta">%s</div><div class="stat">%s</div>%s</section>') % (
        b, plat, b, label, E(name), big, meta, stat, extra)


CSS = """
*{box-sizing:border-box}body{margin:0;background:#0e1116;color:#e8ecf1;font:16px/1.4 -apple-system,system-ui,Segoe UI,Roboto,sans-serif;padding:12px;padding-bottom:40px;max-width:640px;margin:auto}
header{position:sticky;top:0;background:#0e1116ee;padding:8px 0;z-index:2;backdrop-filter:blur(6px)}
h1{font-size:19px;margin:0 0 2px}.upd{font-size:13px;color:#9aa5b1}.upd b{color:#e8ecf1}
button{background:#2f6df6;color:#fff;border:0;border-radius:10px;padding:11px 18px;font-size:16px;font-weight:600;margin-top:8px;width:100%}button:disabled{opacity:.55}
.msg{font-size:13px;color:#9aa5b1;min-height:18px;margin-top:4px}
.banner{background:#4a2b00;border:1px solid #a86a00;color:#ffd699;border-radius:10px;padding:8px 10px;margin:8px 0;font-size:14px}
.sum{display:grid;grid-template-columns:repeat(3,1fr);gap:8px;margin:10px 0}.sum div{background:#171c24;border-radius:10px;padding:8px;text-align:center}.sum b{display:block;font-size:18px}.sum span{font-size:11px;color:#9aa5b1}
.card{background:#171c24;border-radius:14px;padding:12px 14px;margin:10px 0;border-left:5px solid #888}
.card.alive{border-color:#2fb36b}.card.busted,.card.lost{border-color:#e5484d;opacity:.9}.card.won{border-color:#f5c542}.card.unknown,.card.even{border-color:#888}
.top{display:flex;justify-content:space-between;align-items:center}.plat{font-size:12px;color:#9aa5b1;text-transform:uppercase;letter-spacing:.06em}
.badge{font-size:12px;font-weight:700;padding:2px 9px;border-radius:99px;background:#333}.badge.alive{background:#12391f;color:#5ee59a}.badge.busted,.badge.lost{background:#431a1c;color:#ff8a8e}.badge.won{background:#43380f;color:#ffd75e}
h2{font-size:17px;margin:4px 0 2px;word-break:break-word}.big{font-size:34px;font-weight:800;line-height:1.1}.big.dead{color:#ff6b70}.big.won{color:#ffd75e}.big.dim2{color:#6b7580}
.sub{font-size:13px;color:#b5beca;margin-bottom:4px}.dim{color:#8a95a3;font-size:12.5px}.warn{color:#ffb454}
.meta{font-size:14px;margin-top:6px}.stat{font-size:13px;color:#9aa5b1;margin:2px 0 6px}
.chip{display:inline-block;background:#26303d;border-radius:99px;padding:1px 9px;font-size:12px;margin-left:4px}
.grid3{display:grid;grid-template-columns:repeat(3,1fr);gap:6px;margin:6px 0}.grid3 div{background:#202733;border-radius:8px;padding:5px;text-align:center}.grid3 b{display:block}.grid3 span{font-size:11px;color:#9aa5b1}
details{margin-top:6px}summary{color:#7fb0ff;font-size:14px}ul{padding-left:18px;margin:6px 0}li{margin:5px 0;font-size:14px}.p{color:#ffb454;font-weight:600}
table{width:100%;border-collapse:collapse;font-size:13px}td,th{padding:3px 4px;text-align:right}th{color:#9aa5b1;font-weight:500}td:first-child,th:first-child{text-align:left}
.foot{font-size:12px;color:#7d8794;margin-top:18px}h3{font-size:14px;color:#9aa5b1;margin:18px 0 0;text-transform:uppercase;letter-spacing:.06em}
"""

JS = """
const P=%PREFIX%;let busy=false;
async function doRefresh(manual){
  if(busy)return;busy=true;const b=document.getElementById('rb'),m=document.getElementById('msg');b.disabled=true;
  m.textContent=manual?'Refreshing numbers (about 40 s)…':'Auto-refreshing…';
  try{
    const r=await (await fetch(P+'/refresh',{method:'POST',cache:'no-store'})).json();
    if(r.result==='rate_limited'){m.textContent='Just refreshed under a minute ago, reloading latest.';}
    for(let i=0;i<30;i++){const s=await (await fetch(P+'/status',{cache:'no-store'})).json();if(!s.running)break;await new Promise(x=>setTimeout(x,3000));}
  }catch(e){m.textContent='Refresh failed, reloading what we have.';}
  location.reload();
}
document.getElementById('rb').addEventListener('click',()=>doRefresh(true));
setTimeout(()=>doRefresh(false),600000);
"""


def render(static=False):
    d, mt = load()
    now = time.time()
    if not d:
        return '<p>No tracker data yet.</p>', 0
    ps = d.get('page_slot') or {}
    rows = ps.get('rows') or []
    gen = d.get('generated_at')
    try:
        gdt = dt.datetime.fromisoformat(gen).astimezone(PT)
    except Exception:
        gdt = dt.datetime.fromtimestamp(mt, PT)
    age_min = (now - gdt.timestamp()) / 60
    stamp = gdt.strftime('%b %-d, %-I:%M:%S %p PT')
    banner = ''
    if age_min > STALE_MIN:
        banner = '<div class="banner">These numbers are %d min old. Refreshing in the background; tap Refresh for current chances.</div>' % age_min
    if _state['last_rc'] not in (None, 0) and _state['last_end'] > mt:
        banner += '<div class="banner">Last refresh failed (%s). Showing the previous numbers.</div>' % E(_state['last_err'][-160:] or 'error')
    today = dt.datetime.now(PT).strftime('%Y-%m-%d')
    if not static:
        if d.get('date') != today or age_min > 10:
            trigger()      # new day or stale numbers: recompute in the background (rate limited)
        if d.get('date') != today:
            banner += '<div class="banner">Showing %s. Today (%s) is being built now; this page reloads when it is ready.</div>' % (E(str(d.get('date'))), today)
    alive = [r for r in rows if r.get('bucket') == 'alive']
    bad = [r for r in rows if r.get('bucket') in ('busted', 'lost')]
    won = [r for r in rows if r.get('bucket') == 'won']
    other = [r for r in rows if r not in alive + bad + won]
    cards = lambda rs: ''.join(card_kalshi(r) if r['platform'] == 'Kalshi' else card_dabble(r) for r in rs)
    body = ''
    body += '<div class="sum"><div><b>%d</b><span>alive</span></div><div><b>%d</b><span>busted / lost</span></div><div><b>%d</b><span>won</span></div></div>' % (len(alive), len(bad), len(won))
    body += '<div class="sum"><div><b>%s</b><span>Kalshi staked</span></div><div><b>%s</b><span>Dabble staked</span></div><div><b>%s</b><span>settled P/L today</span></div></div>' % (
        money(ps.get('kalshi_staked', 0)), money(ps.get('dabble_staked', 0)), money_s(ps.get('day_pnl', 0)) if ps.get('day_pnl') is not None else '?')
    if not rows:
        body += '<p class="dim">No open tickets or slips on record for today.</p>'
    if alive:
        body += '<h3>Alive</h3>' + cards(alive)
    if won:
        body += '<h3>Won</h3>' + cards(won)
    if bad:
        body += '<h3>Busted / lost</h3>' + cards(bad)
    if other:
        body += '<h3>Other</h3>' + cards(other)
    if ps.get('settled_kalshi'):
        body += '<h3>Settled today (Kalshi)</h3>' + ''.join(card_closed(z, 'settled') for z in ps['settled_kalshi'])
    if ps.get('sold_kalshi'):
        body += '<h3>Sold / closed early (Kalshi)</h3>' + ''.join(card_closed(z, 'sold') for z in ps['sold_kalshi'])
    if ps.get('dabble_entries', 0) == 0:
        body += '<p class="dim">No Dabble slips on record today.</p>'
    body += '<p class="foot">Kalshi chances are the product of live bid/ask midpoints across open legs, so they swing in-game. Estimates, not odds. A ticket with a missed leg shows 0%%. Data: latest.json (%s). Read-only page; nothing here places bets.</p>' % E(stamp)
    if static:
        banner = '<div class="banner">Snapshot file, not live. Numbers are from <b>%s</b> and do not update. Chances change fast in-game.</div>' % E(stamp) + banner
    sub = '' if static else '· auto-refreshes every 10 min'
    btn = '' if static else '<button id="rb">Refresh now</button><div class="msg" id="msg"></div>'
    script = '' if static else '<script>%s</script>' % JS.replace('%PREFIX%', json.dumps(PREFIX))
    page = ('<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
            '<meta name="robots" content="noindex,nofollow"><meta name="theme-color" content="#0e1116"><title>Live slip tracker</title><style>' + CSS + '</style></head><body>'
            '<header><h1>Live slip tracker · ' + E(gdt.strftime('%a %b %-d')) + '</h1><div class="upd">Updated <b id="upd">' + E(stamp) + '</b> ' + sub + '</div>'
            + btn + '</header>' + banner + body + script + '</body></html>')
    return page, mt


class H(BaseHTTPRequestHandler):
    server_version = 'tracker'

    def log_message(self, *a):
        pass

    def send(self, code, body, ctype='text/html; charset=utf-8'):
        b = body.encode() if isinstance(body, str) else body
        self.send_response(code)
        self.send_header('Content-Type', ctype)
        self.send_header('Content-Length', str(len(b)))
        self.send_header('Cache-Control', 'no-store')
        self.send_header('X-Robots-Tag', 'noindex')
        self.send_header('Referrer-Policy', 'no-referrer')
        self.end_headers()
        if self.command != 'HEAD':
            self.wfile.write(b)

    def nf(self):
        self.send(404, 'Not found', 'text/plain')

    def route(self):
        p = self.path.split('?')[0]
        if p == PREFIX:
            self.send_response(301); self.send_header('Location', PREFIX + '/'); self.send_header('Content-Length', '0'); self.end_headers(); return None
        if not p.startswith(PREFIX + '/'):
            self.nf(); return None
        return p[len(PREFIX):]

    def do_GET(self):
        sub = self.route()
        if sub is None:
            return
        if sub == '/':
            self.send(200, render()[0])
        elif sub == '/data.json':
            d, mt = load()
            self.send(200, json.dumps({'generated_at': (d or {}).get('generated_at'), 'page_slot': (d or {}).get('page_slot')}), 'application/json')
        elif sub == '/status':
            self.send(200, json.dumps({'running': _state['running'], 'last_rc': _state['last_rc']}), 'application/json')
        else:
            self.nf()

    do_HEAD = do_GET

    def do_POST(self):
        sub = self.route()
        if sub == '/refresh':
            self.send(200, json.dumps({'result': trigger()}), 'application/json')
        elif sub is not None:
            self.nf()


def daemon():
    """Independent of page views: rebuild when the PT date rolls over, or when numbers are over 30 min old."""
    while True:
        try:
            d, mt = load()
            today = dt.datetime.now(PT).strftime('%Y-%m-%d')
            age = (time.time() - mt) / 60 if mt else 9999
            if not d or d.get('date') != today or age > 30:
                trigger()
        except Exception:
            pass
        time.sleep(60)


if __name__ == '__main__':
    if len(sys.argv) > 2 and sys.argv[1] == '--static':      # python3 server.py --static out.html
        open(sys.argv[2], 'w').write(render(static=True)[0]); print('wrote', sys.argv[2]); sys.exit(0)
    threading.Thread(target=daemon, daemon=True).start()
    srv = ThreadingHTTPServer(('127.0.0.1', PORT), H)
    srv.daemon_threads = True
    print('listening 127.0.0.1:%d' % PORT, flush=True)
    srv.serve_forever()
