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
