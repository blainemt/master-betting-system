"""CLA-031 q00: environment probe (read-only). Prints interpreter and library versions only."""
import sys

print("python", sys.version.split()[0])
for mod in ("duckdb", "pandas", "numpy", "pyarrow", "scipy", "statsmodels", "sklearn"):
    try:
        m = __import__(mod)
        print(mod, getattr(m, "__version__", "?"))
    except Exception as e:  # noqa: BLE001
        print(mod, "MISSING", type(e).__name__)
