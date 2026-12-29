import pyarrow.parquet as pq
from pathlib import Path
import sys
root=Path('/workspace/master-betting/research/agent37_fleet')
for arg in sys.argv[1:]:
 for p in sorted(root.glob(arg)):
  f=pq.ParquetFile(p)
  print(p.relative_to(root),p.stat().st_size,f.metadata.num_rows)
  print(', '.join(f'{x.name}:{x.type}' for x in f.schema_arrow))
