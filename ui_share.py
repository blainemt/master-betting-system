"""Owner-only share artifacts. No public allowlist entry; deploy behind owner auth."""
import hashlib
import shutil
import subprocess
import tempfile
import math
import unicodedata
from pathlib import Path
import ui_product
from ui_subscriber import history, stats, instant
from ui_kit import E, pct, line_txt, pt_time, stat_name, flt


# All coordinates are fixed to the social-card canvas. Text is bounded before escaping.
TX, MU, AC = '#eef1f7', '#8b94a7', '#5b8cff'


def short(value, limit):
    value = str(value if value not in (None, '') else '—')
    def units(char):
        if unicodedata.east_asian_width(char) in ('W', 'F'): return 1.7
        if char in 'MW@%&': return 1.5
        if char in "il.,:;!|' ": return .5
        return 1
    if sum(units(c) for c in value) <= limit: return value
    result, used = [], 0
    for char in value:
        used += units(char)
        if used > limit-1.7: break
        result.append(char)
    return ''.join(result) + '…'


def timing(row):
    published = row.get('published') or row.get('created_at')
    start = row.get('start_utc')
    pub, lock = instant(published), instant(start)
    relation = 'published after start' if pub and lock and pub >= lock else 'before lock' if pub and lock else 'lock timing unknown'
    return f'Published {pt_time(published, "%m/%d %-I:%M %p")} · {relation} {pt_time(start, "%m/%d %-I:%M %p")}'


def svg(a, kind, qs):
    day = ui_product.today_pt().isoformat()
    date = qs.get('date', [day])[0] if kind == 'receipt' else day
    rows = [r for r in history(a) if r['day'] == date]
    if kind == 'pick':
        try: rank = int(qs.get('rank', ['1'])[0])
        except (ValueError, TypeError): rank = 0
        rows = [r for r in rows if r.get('rank', r.get('index', 0)+1) == rank][:1]
    elif kind == 'top': rows = rows[:5]
    parts = []

    def rect(x, y, w, h, fill='#0f131c', radius=16, stroke='#222a3a'):
        parts.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{radius}" fill="{fill}" stroke="{stroke}"/>')

    def text(x, y, value, size=20, color=TX, weight=400, limit=100, anchor='start'):
        if value == '': return
        parts.append(f'<text x="{x}" y="{y}" font-size="{size}" fill="{color}" font-weight="{weight}" text-anchor="{anchor}">{E(short(value, limit))}</text>')

    def pill(x, y, label, color, width=84, height=30, text_color='#07090e'):
        rect(x, y, width, height, color, height/2, 'none')
        text(x+width/2, y+height/2+6, label, 17, text_color, 700, 12, 'middle')

    def side(row, x, y):
        sel = str(row.get('selection') or '').lower()
        label = 'Less' if sel in ('less', 'under') else 'More' if sel in ('more', 'over') else short(row.get('selection'), 8)
        pill(x, y, label, '#38bdf8' if label == 'Less' else '#22c58b' if label == 'More' else MU)

    def bar(x, y, width, probability, height=6):
        rect(x, y, width, height, '#222a3a', height/2, 'none')
        v = flt(probability)
        if v is not None and math.isfinite(v) and v > 0:
            rect(x, y, round(width*min(1, v), 2), height, 'url(#brand)', height/2, 'none')

    def stat(row):
        return f'{stat_name(row.get("market"))} · {line_txt(row.get("dabble_line", row.get("line")))}'

    def game(row):
        return f'{str(row.get("league") or "—").upper()} · {row.get("game_label") or row.get("game") or "—"} · {pt_time(row.get("start_utc"))}'

    rect(0, 0, 1200, 675, 'url(#background)', 0, 'none')
    parts.append('<ellipse cx="1080" cy="0" rx="560" ry="400" fill="url(#glow)"/>')
    rect(44, 32, 48, 48, 'url(#brand)', 13, 'none')
    text(68, 63, 'MB', 20, TX, 800, anchor='middle')
    text(108, 62, 'MASTER BETTING', 22, TX, 750)
    text(1156, 61, {'pick': 'PICK OF THE BOARD', 'top': 'TODAY’S TOP 5', 'receipt': 'RESULTS RECEIPT'}.get(kind, 'PICKS'), 16, MU, 650, anchor='end')

    if kind == 'pick' and rows:
        r = rows[0]
        rect(44, 108, 1112, 424)
        text(72, 153, 'BEST 20 / FROZEN AT PUBLICATION', 14, MU, 650)
        pill(1000, 132, f'#{r.get("rank", r.get("index", 0)+1)}', AC, 128, 38)
        text(72, 226, r.get('player'), 52, TX, 750, 31)
        pill(72, 250, str(r.get('league') or '—').upper(), '#1d2433', 74, text_color=TX)
        text(162, 272, f'{r.get("game_label") or r.get("game") or "—"} · {pt_time(r.get("start_utc"))}', 19, MU, limit=60)
        side(r, 72, 314)
        text(174, 340, stat(r), 30, TX, 650, 43)
        text(72, 401, 'HONEST %', 15, MU, 700)
        text(72, 475, pct(r.get('honest_prob'), 1), 66, TX, 750)
        bar(72, 499, 560, r.get('honest_prob'), 8)
        for x, label, value in [(724, 'MODEL %', r.get('model_prob')), (936, 'BOOK % · NO-VIG', r.get('market_nv'))]:
            rect(x, 386, 192, 122, '#161b27', 14)
            text(x+20, 417, label, 13, MU, 650)
            text(x+20, 470, pct(value, 1), 34, TX, 700)
        text(48, 566, timing(r), 18, MU, limit=110)
    elif kind == 'top':
        text(44, 128, 'The top of today’s board.', 34, TX, 750)
        text(1156, 126, date, 19, MU, anchor='end')
        text(1086, 160, 'HONEST %', 12, MU, 650, anchor='end')
        for i, r in enumerate(rows):
            y = 172+i*78
            rect(44, y, 1112, 70, '#0f131c' if i%2 == 0 else '#161b27', 12)
            text(70, y+42, f'#{r.get("rank", r.get("index", 0)+1)}', 22, AC, 700, 6)
            text(130, y+29, r.get('player'), 23, TX, 700, 24)
            text(130, y+53, game(r), 13, MU, limit=53)
            text(492, y+41, stat(r), 18, TX, 500, 28)
            side(r, 830, y+20)
            text(1118, y+32, pct(r.get('honest_prob'), 1), 25, TX, 700, anchor='end')
            bar(972, y+46, 146, r.get('honest_prob'))
        text(48, 590, timing(rows[0]) if rows else 'Published — PT · lock timing unknown — PT', 16, MU)
    elif kind == 'receipt':
        w, l, expected = stats(rows)
        rate = w/(w+l) if w+l else None
        tone = '#22c58b' if rate is not None and expected is not None and rate >= expected else TX
        text(44, 127, date, 18, MU, 650)
        text(44, 187, f'W-L {w}-{l}', 52, tone, 750)
        text(390, 153, f'Hit rate {pct(rate, 1)}  /  Expected {pct(expected, 1)}', 25, TX, 650)
        text(390, 181, 'Pregame only · pushes excluded · full record at /record', 15, MU)
        text(1118, 214, 'HONEST %', 12, MU, 650, anchor='end')
        for i, r in enumerate(rows[:10]):
            y = 225+i*31
            rect(44, y, 1112, 29, '#0f131c' if i%2 == 0 else '#161b27', 6, 'none')
            label, color = {'win': ('Hit', '#22c58b'), 'loss': ('Miss', '#ff5a6a'), 'push': ('Push', MU)}.get(r.get('result'), ('Pending', AC))
            pill(54, y+3, label, color, 86, 23)
            text(156, y+21, r.get('player'), 17, TX, 600, 29)
            text(510, y+21, stat(r), 16, MU, limit=31)
            flag = 'Late · excluded' if r.get('late') else 'Timing unknown' if not r.get('pregame') else ''
            text(829, y+21, flag, 12, '#f5b942', limit=18)
            text(1118, y+21, pct(r.get('honest_prob'), 1), 18, TX, 650, anchor='end')
        if len(rows) > 10: text(48, 558, f'+{len(rows)-10} more (full record at /record)', 16, MU)
        text(48, 590, timing(rows[0]) if rows else 'Published — PT · lock timing unknown — PT', 16, MU)
    if not rows:
        text(60, 360, 'No published picks for this selection — pending.', 26, MU)
    rect(0, 615, 1200, 60, '#0f131c', 0, 'none')
    text(44, 652, '21+ · Not a guarantee · 1-800-GAMBLER', 18, MU)
    text(1156, 652, 'master betting / record', 16, MU, anchor='end')
    defs = '<defs><linearGradient id="brand"><stop stop-color="#5b8cff"/><stop offset="1" stop-color="#a78bfa"/></linearGradient><linearGradient id="background" x2="1" y2="1"><stop stop-color="#07090e"/><stop offset="1" stop-color="#161b27"/></linearGradient><radialGradient id="glow"><stop stop-color="#5b8cff" stop-opacity=".13"/><stop offset="1" stop-color="#a78bfa" stop-opacity="0"/></radialGradient></defs>'
    return '<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="675" viewBox="0 0 1200 675">'+defs+'<g font-family="-apple-system, Segoe UI, Roboto, Helvetica Neue, Arial, sans-serif" style="font-variant-numeric:tabular-nums">'+''.join(parts)+'</g></svg>'


def artifact(a, kind, ext, qs):
    source = svg(a, kind, qs)
    chrome = shutil.which('google-chrome')
    if ext == 'svg' or not chrome: return source, 'image/svg+xml; charset=utf-8'
    cache = Path(tempfile.gettempdir()) / 'master-betting-share'
    cache.mkdir(exist_ok=True)
    key = hashlib.sha256(source.encode()).hexdigest()
    target = cache / (key + '.png')
    if not target.exists():
        try:
            with tempfile.TemporaryDirectory(dir=cache) as work:
                path = Path(work)
                (path/'card.html').write_text('<style>html,body{margin:0;width:1200px;height:675px;overflow:hidden}</style>'+source)
                subprocess.run([chrome, '--headless=new', '--no-sandbox', '--disable-gpu', '--disable-dev-shm-usage', '--no-zygote', '--single-process', '--hide-scrollbars', '--timeout=5000', '--window-size=1200,675', '--screenshot='+str(path/'card.png'), (path/'card.html').as_uri()], timeout=20, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                target.write_bytes((path/'card.png').read_bytes())
        except (OSError, subprocess.SubprocessError): return source, 'image/svg+xml; charset=utf-8'
    return target.read_bytes(), 'image/png'
