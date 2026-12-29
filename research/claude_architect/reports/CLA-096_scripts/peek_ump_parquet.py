"""CLA-096 re-run: can the plate-umpire game files be read here? Prints schema and two rows. Read-only.

Tries pyarrow, fastparquet, pandas, polars and duckdb in turn (duckdb only as an in-memory parquet reader; no
database file is opened or created).
"""
import os
import sys

D = "research/freebuff_runs/fbq529_work"
fs = sorted(f for f in os.listdir(D) if f.endswith(".parquet"))
print(fs)
p = os.path.join(D, "games_2023.parquet")
ok = False
for mod in ("pyarrow.parquet", "fastparquet", "pandas", "polars", "duckdb"):
    try:
        m = __import__(mod, fromlist=["x"])
        print("import ok:", mod, getattr(m, "__version__", ""))
    except Exception as e:  # noqa
        print("import failed:", mod, type(e).__name__)
        continue
    try:
        if mod == "pyarrow.parquet":
            t = m.read_table(p)
            print(t.num_rows, [(f.name, str(f.type)) for f in t.schema])
            print(t.slice(0, 2).to_pylist())
            ok = True
        elif mod == "pandas":
            df = m.read_parquet(p)
            print(len(df), list(zip(df.columns, [str(x) for x in df.dtypes])))
            print(df.head(2).to_dict("records"))
            ok = True
        elif mod == "polars":
            df = m.read_parquet(p)
            print(df.shape, df.schema)
            print(df.head(2).to_dicts())
            ok = True
        elif mod == "fastparquet":
            pf = m.ParquetFile(p)
            print(pf.columns)
            ok = True
    except Exception as e:  # noqa
        print("read failed with", mod, type(e).__name__, str(e)[:200])
    if ok:
        break
print("READABLE" if ok else "NOT READABLE")
sys.exit(0)
