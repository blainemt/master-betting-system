"""CLA-896 probe: confirm which read-only libraries are importable in this runner."""
import sys

print(sys.version.split()[0])
for mod in ("pyarrow", "pandas", "duckdb", "numpy", "gzip"):
    try:
        m = __import__(mod)
        print(mod, getattr(m, "__version__", "ok"))
    except Exception as exc:  # noqa: BLE001
        print(mod, "MISSING", type(exc).__name__)
