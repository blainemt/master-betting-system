import sys, os, json, re, time, glob, math, collections, unicodedata
from pathlib import Path
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

B = Path("/workspace/master-betting")
D = B / "research/live_snipe/dec28_eve"
PT = ZoneInfo("America/Los_Angeles")

def guard(event, args):
    if event in ("open", "sqlite3.connect", "socket.connect"):
        for a in args[:2]:
            if isinstance(a, (str, bytes, os.PathLike)):
                s = os.fsdecode(a)
                name = os.path.basename(s.split("?")[0])
                if name in ("master.db", "pm.db", "snapshots.db", "game_model.py", "picks.py") or name.endswith(("-wal", "-shm")):
                    raise PermissionError("Protected resource blocked: " + name)
            elif isinstance(a, tuple) and len(a) >= 2 and a[1] == 8787:
                raise PermissionError("Protected port blocked")
    if event == "import":
        n = str(args[0])
        if n.split(".")[-1] in ("game_model", "picks"):
            raise PermissionError("Protected module blocked")
sys.addaudithook(guard)
sys.path.insert(0, str(B))
from research.live_snipe import fast_parlay_placer as fp
from research.live_snipe import prewarm_pool as pw
from research.live_snipe import kq

T = "/trade-api/v2"

def get(path):
    for i in range(4):
        st, body = kq.req("GET", path if path.startswith(T) else T + path)
        if st == 200:
            return body
        if st in (429, 500, 502, 503, 504):
            time.sleep(0.5 * (2 ** i))
            continue
        raise RuntimeError(f"GET {path}: {st} {str(body)[:300]}")
    raise RuntimeError(f"GET failed {path}: {st}")

def pages(path, key):
    out, cursor = [], None
    while True:
        from urllib.parse import quote
        p = path + (("&" if "?" in path else "?") + "cursor=" + quote(cursor) if cursor else "")
        d = get(p)
        out.extend(d.get(key) or [])
        cursor = d.get("cursor")
        if not cursor:
            return out

def norm(s):
    s = unicodedata.normalize("NFKD", str(s or "")).encode("ascii", "ignore").decode().lower()
    s = re.sub(r"[^a-z ]", "", s.replace("-", " "))
    return " ".join(w for w in s.split() if w not in ("jr", "sr", "ii", "iii", "iv"))
