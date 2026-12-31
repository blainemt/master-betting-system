import re,io
f='research/live_snipe/fast_parlay_placer.py'
s=open(f).read()
old='''                        if r.get("placed") or "accept_status" in r or _kq_tries >= 1:
                            raise
                        _kq_tries += 1
                        r["_accept_attempted"] = False
                        _ok, _g3 = _gb228_repair(r, exc.rejected, "kq_accept_gate")
                        if not _ok:'''
new='''                        if r.get("placed") or "accept_status" in r:
                            raise
                        _kq_tries += 1
                        r["_accept_attempted"] = False
                        _ok, _g3 = (False, None)
                        if _kq_tries <= 1:
                            _ok, _g3 = _gb228_repair(r, exc.rejected, "kq_accept_gate")
                        if not _ok:'''
assert s.count(old)==1
s=s.replace(old,new)
open(f,'w').write(s)
print('ok')
