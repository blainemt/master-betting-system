#!/usr/bin/env python3
"""Plain radial map of the idea tree (internal). Writes full_map.png. Needs only Pillow."""
import json, math, os, collections
from PIL import Image, ImageDraw, ImageFont
HERE = os.path.dirname(os.path.abspath(__file__))
N = [json.loads(l) for l in open(os.path.join(HERE, 'tree.jsonl')) if l.strip()]
byid = {n['id']: n for n in N}
kids = collections.defaultdict(list)
for n in N:
    if n['parent']: kids[n['parent']].append(n['id'])
def sk(x): return [int(p) if p.isdigit() else 0 for p in x.replace('T', '').split('.')]
for k in kids: kids[k].sort(key=sk)
COL = {'supported': (46, 160, 67), 'partly': (230, 170, 30), 'hint': (160, 160, 160)}
W = H = 2600; cx = cy = W // 2
img = Image.new('RGB', (W, H), (250, 249, 245)); dr = ImageDraw.Draw(img)
def font(sz):
    for p in ('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',):
        if os.path.exists(p): return ImageFont.truetype(p, sz)
    return ImageFont.load_default()
F, FT, FS = font(20), font(26), font(18)
# leaves get equal angle slots; internal nodes sit at the mean angle of their children
leaves = []
def collect(i):
    if not kids.get(i): leaves.append(i); return
    for k in kids[i]: collect(k)
collect('GOAL')
ang = {l: 2 * math.pi * j / len(leaves) - math.pi / 2 for j, l in enumerate(leaves)}
def setang(i):
    if i in ang: return ang[i]
    a = [setang(k) for k in kids[i]]
    x = sum(math.cos(v) for v in a); y = sum(math.sin(v) for v in a)
    ang[i] = math.atan2(y, x); return ang[i]
setang('GOAL')
R = {0: 0, 1: 330, 2: 640, 3: 930, 4: 1180, 5: 1260}
pos = {i: (cx + R.get(byid[i]['depth'], 1260) * math.cos(ang[i]), cy + R.get(byid[i]['depth'], 1260) * math.sin(ang[i])) for i in byid}
def curve(p, q, color, wdt):
    mx, my = (p[0] + q[0]) / 2, (p[1] + q[1]) / 2
    pts = []
    for t in [s / 20 for s in range(21)]:
        a = ((1 - t) ** 2 * p[0] + 2 * (1 - t) * t * (cx + (mx - cx) * 0.9) + t ** 2 * q[0],
             (1 - t) ** 2 * p[1] + 2 * (1 - t) * t * (cy + (my - cy) * 0.9) + t ** 2 * q[1])
        pts.append(a)
    dr.line(pts, fill=color, width=wdt)
for n in N:
    if n['parent']:
        feed = n.get('feeds_build') or byid[n['parent']].get('feeds_build')
        curve(pos[n['parent']], pos[n['id']], (150, 110, 40) if feed else (205, 200, 190), 4 if feed else 2)
def label(i, text, f, fill=(30, 30, 30)):
    x, y = pos[i]
    right = math.cos(ang[i]) >= 0
    w = dr.textlength(text, font=f)
    tx = x + 14 if right else x - 14 - w
    if byid[i]['depth'] == 0: tx = x - w / 2
    dr.text((tx, y - f.size / 2), text, font=f, fill=fill)
for n in N:
    i = n['id']; x, y = pos[i]
    if n['kind'] == 'goal':
        dr.ellipse([x - 120, y - 120, x + 120, y + 120], fill=(255, 255, 255), outline=(40, 40, 40), width=4)
        for k, t in enumerate(['Hit big parlays', 'for a lot', 'of money']):
            w = dr.textlength(t, font=FT); dr.text((x - w / 2, y - 45 + 32 * k), t, font=FT, fill=(20, 20, 20))
        continue
    c = COL.get(n.get('evidence'), COL['hint'])
    r = 16 if n['kind'] == 'topic' else 9
    dr.ellipse([x - r, y - r, x + r, y + r], fill=c, outline=(90, 60, 20) if n.get('feeds_build') else c, width=4 if n.get('feeds_build') else 1)
    cnt = sum(1 for m in N if m['id'].startswith(i + '.'))
    t = n['title']
    if len(t) > 46: t = t[:44] + '..'
    if n['kind'] == 'topic': t = t + ' ' + str(cnt)
    label(i, i + ' ' + t, FT if n['kind'] == 'topic' else (F if n['depth'] <= 2 else FS))
ev = collections.Counter(n.get('evidence') for n in N)
topics = sum(1 for n in N if n['kind'] == 'topic')
feeds = sum(1 for n in N if n.get('feeds_build'))
srcs = len({s for n in N for s in n.get('sources', [])})
dr.rectangle([30, 30, 1250, 80], fill=(255, 255, 255), outline=(200, 200, 200))
dr.text((45, 42), f'Idea tree (internal)   {topics} topics   {len(N)} nodes   {feeds} feed a ticket build   {srcs} sources', font=F, fill=(30, 30, 30))
dr.rectangle([30, H - 80, 1100, H - 30], fill=(255, 255, 255), outline=(200, 200, 200))
x = 50
for k, name in (('supported', 'supported'), ('partly', 'partly'), ('hint', 'hint')):
    dr.ellipse([x, H - 65, x + 20, H - 45], fill=COL[k]); dr.text((x + 28, H - 67), f'{ev[k]} {name}', font=F, fill=(30, 30, 30)); x += 200
dr.line([x, H - 55, x + 50, H - 55], fill=(150, 110, 40), width=4); dr.text((x + 60, H - 67), 'feeds a ticket build', font=F, fill=(30, 30, 30))
img.save(os.path.join(HERE, 'full_map.png'))
print('wrote full_map.png')
