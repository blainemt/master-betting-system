#!/usr/bin/env python3
"""Split a season parquet into <=90 MB valid parquet parts (by date halves) for Drive upload (100 MB per-file limit).
Writes data/_drive/statcast_<y>_partN.parquet and prints sha256/size/rows. Parts are temporary; delete after verified upload."""
import sys, os, hashlib, pyarrow.parquet as pq, pyarrow as pa, pyarrow.compute as pc, math
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'); D = os.path.join(ROOT, 'data'); O = f'{D}/_drive'; os.makedirs(O, exist_ok=True)
for y in sys.argv[1:]:
    f = f'{D}/statcast/{y}.parquet'; sz = os.path.getsize(f)
    n = max(1, math.ceil(sz / 90e6)); t = pq.read_table(f)
    dates = sorted(set(t.column('game_date').to_pylist())); cuts = [dates[int(len(dates) * i / n)] for i in range(n)] + ['9999']
    for i in range(n):
        m = pc.and_(pc.greater_equal(t['game_date'], cuts[i]), pc.less(t['game_date'], cuts[i + 1]))
        p = f'{O}/statcast_{y}_part{i+1}of{n}.parquet'
        pq.write_table(t.filter(m), p, compression='zstd', compression_level=9)
        print(p, os.path.getsize(p), pq.ParquetFile(p).metadata.num_rows, hashlib.sha256(open(p, 'rb').read()).hexdigest()[:16])
