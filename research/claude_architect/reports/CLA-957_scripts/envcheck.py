import sys
print(sys.version)
for m in ("duckdb", "pandas", "numpy", "pyarrow", "scipy"):
    try:
        mod = __import__(m)
        print(m, getattr(mod, "__version__", "?"))
    except Exception as e:  # noqa
        print(m, "MISSING", type(e).__name__)
