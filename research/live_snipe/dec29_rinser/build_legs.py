import json, sys
sys.path.insert(0, '..')
import kq
from datetime import datetime, timezone

ML = [
 ("Virginia ML","UVACLEM","UVA"),("Oklahoma State ML","HCUOKST","OKST"),("Dartmouth ML","STNHDART","DART"),
 ("Brown ML","MEBRWN","BRWN"),("Syracuse ML","SYRFSU","SYR"),("UMBC ML","COPPUMBC","UMBC"),
 ("South Carolina ML","SCSTSCAR","SCAR"),("Maryland ML","RADMD","MD"),("Columbia ML","CLMBALBY","CLMB"),
 ("Georgia ML","UNFUGA","UGA"),("Mt Saint Mary's ML","MRSTMSM","MSM"),("Merrimack ML","IONAMRMK","MRMK"),
 ("Drake ML","DRKEINST","DRKE"),("Belmont ML","UNIBEL","BEL"),("Siena ML","SIEFAIR","SIE"),
 ("Quinnipiac ML","QUINRID","QUIN"),("Villanova ML","FDUVILL","VILL"),("Stephen F Austin ML","NWSTSFA","SFA"),
 ("Colorado ML","DENCOLO","COLO"),("Kansas State ML","NEOMKSU","KSU"),("Miami ML","NCSTMIA","MIA"),
 ("TCU ML","ORUTCU","TCU"),("Northwestern ML","CHSNW","NW"),("Michigan State ML","PENNMSU","MSU"),
 ("Murray State ML","UICMURR","MURR"),("Arkansas ML","UTRGVARK","ARK"),("Iowa ML","SDAKIOWA","IOWA"),
 ("Utah State ML","PACUSU","USU"),("ASU ML","SIUASU","ASU"),("Valparaiso ML","VALPBRAD","VALP"),
 ("Boise State ML","LAMBSU","BSU"),("UC Irvine ML","FRESUCI","UCI"),("Utah ML","AFAUTAH","UTAH"),
 ("Nevada ML","SDSTNEV","NEV"),("Saint Marys ML","PRINSMC","SMC"),("Pepperdine ML","PEPPLMU","PEPP"),
 ("San Francisco ML","YALESF","SF"),("UCLA ML","SDSUUCLA","UCLA"),
]
# spreads: (card, game, team_code_on_market, side, card_line, kind)
SP = [
 ("Bryant +2.5","HARVBRY","HARV","no",2.5,"dog"),
 ("Houston -17.5","AMCCHOU","HOU","yes",17.5,"fav"),
 ("Cincinnati -10.5","COOKCIN","CIN","yes",10.5,"fav"),
 ("Long Island +41.5","LIUFLA","FLA","no",41.5,"dog"),
 ("Rutgers -10.5","DSURUTG","RUTG","yes",10.5,"fav"),
 ("Tennessee -10.5","NORFTENN","TENN","yes",10.5,"fav"),
 ("Baylor -15.5","MVSUBAY","BAY","yes",15.5,"fav"),
 ("Texas -15.5","ETAMTEX","TEX","yes",15.5,"fav"),
 ("Iowa State -10.5","UNHISU","ISU","yes",10.5,"fav"),
 ("Kansas -17.5","UNOKU","KU","yes",17.5,"fav"),
 ("Minnesota -10.5","UTSAMINN","MINN","yes",10.5,"fav"),
 ("Texas A&M -17.5","PVTXAM","TXAM","yes",17.5,"fav"),
 ("Vanderbilt -20.5","ALCNVAN","VAN","yes",20.5,"fav"),
 ("Evansville +7.5","ILSTEVAN","ILST","no",7.5,"dog"),
 ("Auburn -13.5","MORGAUB","AUB","yes",13.5,"fav"),
 ("Alabama -10.5","SAMALA","ALA","yes",10.5,"fav"),
]

def get(t):
    s, b = kq.req('GET', '/trade-api/v2/markets/' + t)
    return (b or {}).get('market') if s == 200 else None

def spreads_for(game):
    ms = []; cur = ''
    while True:
        s, b = kq.req('GET', '/trade-api/v2/markets?event_ticker=KXNCAAMBSPREAD-26DEC29%s&limit=200' % game + (('&cursor='+cur) if cur else ''))
        ms += b.get('markets', []); cur = b.get('cursor')
        if not cur: break
    return ms

legs = []; notes = []; dropped = []
for card, game, code in ML:
    t = 'KXNCAAMBGAME-26DEC29%s-%s' % (game, code)
    m = get(t)
    if not m or m.get('status') not in ('active', 'open'):
        dropped.append((card, 'not listed/not open', m and m.get('status'))); continue
    legs.append(dict(card=card, ticker=t, event_ticker=m['event_ticker'], side='yes', title=m.get('yes_sub_title'),
                     side_ask=float(m['yes_ask_dollars']), status=m['status'], game=game))
for card, game, code, side, line, kind in SP:
    ms = [m for m in spreads_for(game) if m['ticker'].split('-')[-1].rstrip('0123456789') == code and m.get('status') in ('active','open')]
    if not ms:
        dropped.append((card, 'no open spread markets')); continue
    exact = [m for m in ms if abs(float(m['floor_strike']) - line) < 1e-9]
    if exact:
        m = exact[0]
    elif kind == 'fav':
        c = [m for m in ms if float(m['floor_strike']) < line]
        m = max(c, key=lambda m: float(m['floor_strike'])) if c else None
    else:
        c = [m for m in ms if float(m['floor_strike']) > line]
        m = min(c, key=lambda m: float(m['floor_strike'])) if c else None
    if m is None:
        dropped.append((card, 'no equal-or-safer rung')); continue
    ask = float(m['yes_ask_dollars'] if side == 'yes' else m['no_ask_dollars'])
    fs = float(m['floor_strike'])
    if abs(fs - line) > 1e-9:
        notes.append('%s -> %s %s (Kalshi rung %s)' % (card, side.upper(), m['ticker'], m.get('yes_sub_title')))
    legs.append(dict(card=card, ticker=m['ticker'], event_ticker=m['event_ticker'], side=side,
                     title=(m.get('yes_sub_title') if side=='yes' else 'NO: ' + str(m.get('yes_sub_title'))),
                     side_ask=ask, status=m['status'], game=game, floor_strike=fs))
games = [l['game'] for l in legs]
assert len(games) == len(set(games)), 'duplicate game'
json.dump(dict(legs=legs, notes=notes, dropped=dropped, built_at=datetime.now(timezone.utc).isoformat()), open('legs.json','w'), indent=1)
print('legs', len(legs), 'dropped', dropped)
for n in notes: print('ADJ', n)
for l in legs: print(l['card'], '|', l['ticker'], l['side'], l['side_ask'], '|', l['title'])
prod = 1.0
for l in legs: prod /= l['side_ask']
print('posted multiple %.1f' % prod)
