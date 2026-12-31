import re, os, time, json, base64, urllib.request, urllib.error
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding
_BASE='https://api.elections.kalshi.com'
_pk=os.environ['KALSHI_PRIVATE_KEY']
if '-----BEGIN' not in _pk: _pk=base64.b64decode(_pk).decode() if not _pk.strip().startswith('MI') else '-----BEGIN PRIVATE KEY-----\n'+_pk.strip()+'\n-----END PRIVATE KEY-----\n'
_pk=_pk.replace('\\n','\n')
_m=re.match(r'\s*-----BEGIN ([A-Z ]+)-----\s*(.*?)\s*-----END [A-Z ]+-----',_pk,re.S)
if _m: _pk='-----BEGIN %s-----\n%s\n-----END %s-----\n'%(_m.group(1),re.sub(r'\s+','',_m.group(2)),_m.group(1))
_KEY=serialization.load_pem_private_key(_pk.encode(),password=None)
_KID=os.environ['KALSHI_API_KEY_ID']
def req(m,path,body=None):
    ts=str(int(time.time()*1000)); msg=(ts+m+path.split('?')[0]).encode()
    try: sig=base64.b64encode(_KEY.sign(msg,padding.PSS(mgf=padding.MGF1(hashes.SHA256()),salt_length=padding.PSS.DIGEST_LENGTH),hashes.SHA256())).decode()
    except TypeError: sig=base64.b64encode(_KEY.sign(msg)).decode()
    h={'KALSHI-ACCESS-KEY':_KID,'KALSHI-ACCESS-SIGNATURE':sig,'KALSHI-ACCESS-TIMESTAMP':ts,'Content-Type':'application/json','Accept':'application/json'}
    data=json.dumps(body).encode() if body is not None else None
    r=urllib.request.Request(_BASE+path,data=data,method=m,headers=h)
    try:
        with urllib.request.urlopen(r,timeout=30) as resp:
            t=resp.read(); return resp.status,(json.loads(t) if t else {})
    except urllib.error.HTTPError as e:
        t=e.read()
        try: return e.code,json.loads(t)
        except Exception: return e.code,{'raw':t.decode(errors='replace')[:500]}
import sys


# GB-198: last line of defence. Any RFQ quote accept sent through this shared client must pass
# the mandatory model gate, even if the calling script forgot to run it.
_GB198_ORIG_REQ = req
_GB198_ACCEPT = re.compile(r'/communications/rfqs/[^/]+/quotes/[^/]+/accept(?:\?|$)')


def _gb198_gate_accept(path):
    root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    if root not in sys.path:
        sys.path.insert(0, root)
    from research.live_snipe.mandatory_model_gate import require_all_legs
    parts = path.split('?')[0].rstrip('/').split('/')
    rid = parts[parts.index('rfqs') + 1]
    s, b = _GB198_ORIG_REQ('GET', '/trade-api/v2/communications/rfqs/' + rid)
    rfq = (b or {}).get('rfq', b) if isinstance(b, dict) else {}
    mt = (rfq or {}).get('market_ticker')
    if not mt:
        raise RuntimeError('mandatory model gate: could not resolve combo market for RFQ %s (status %s); refusing accept' % (rid, s))
    s, b = _GB198_ORIG_REQ('GET', '/trade-api/v2/markets/' + mt)
    sel = ((b or {}).get('market') or {}).get('mve_selected_legs') or []
    if not sel:
        raise RuntimeError('mandatory model gate: combo %s has no selected legs; refusing accept' % mt)
    legs = []
    for x in sel:
        tk = x.get('market_ticker')
        leg = {'ticker': tk, 'side': str(x.get('side') or 'yes').lower(), 'event_ticker': x.get('event_ticker')}
        s2, m = _GB198_ORIG_REQ('GET', '/trade-api/v2/markets/' + str(tk))
        mk = (m or {}).get('market') or {}
        for k_src, k_dst in (('yes_ask_dollars', 'yes_ask'), ('no_ask_dollars', 'no_ask')):
            if mk.get(k_src) is not None:
                leg[k_dst] = float(mk[k_src])
        if 'yes_ask' not in leg and mk.get('yes_ask') is not None:
            leg['yes_ask'] = float(mk['yes_ask']) / 100.0
        if 'no_ask' not in leg and mk.get('no_ask') is not None:
            leg['no_ask'] = float(mk['no_ask']) / 100.0
        leg['title'] = mk.get('title') or mk.get('yes_sub_title')
        if mk.get('floor_strike') is not None:
            leg['floor_strike'] = mk.get('floor_strike')
        for field in ('rules_primary', 'rules_secondary', 'yes_sub_title'):
            if mk.get(field) is not None:
                leg[field] = mk[field]
        if mk.get('status') is not None:
            leg['market_status'] = mk['status']
        legs.append(leg)
    from research.live_snipe import mandatory_model_gate as _mg
    _ticket_floor = _mg.TICKET_GATE_FLOOR.get()
    _kw = {'floor': float(_ticket_floor) if _ticket_floor is not None else 0.85}
    _fl = os.environ.get('GB198_KQ_GATE_FLOOR')
    if _fl:
        _kw['floor'] = float(_fl)  # ticket floor set by the caller (Blaine Dec 30: ladders use 0.85 since Dec 30 8:34 AM)
    require_all_legs(legs, ticket=str(mt), path='kq.req:accept', allow_trade_refresh=True, live_routing=True, **_kw)


def req(m, path, body=None):  # noqa: F811
    if str(m).upper() == 'PUT' and _GB198_ACCEPT.search(str(path)) and os.environ.get('GB198_DISABLE_KQ_GATE') != '1':
        _gb198_gate_accept(str(path))
    return _GB198_ORIG_REQ(m, path, body)
