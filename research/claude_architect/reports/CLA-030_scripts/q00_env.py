"""Read-only environment check for CLA-030."""
import importlib

for name in ("duckdb", "numpy", "scipy", "pandas", "pyarrow", "statsmodels", "requests"):
    try:
        mod = importlib.import_module(name)
        print(name, getattr(mod, "__version__", "?"))
    except Exception as exc:  # report, do not fail
        print(name, "MISSING", type(exc).__name__)
