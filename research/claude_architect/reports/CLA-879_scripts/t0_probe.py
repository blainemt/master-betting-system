"""CLA-879 probe: confirm the interpreter runs script files in this worker. Read-only, no I/O beyond stdout."""
import sys

print("ok", sys.version.split()[0])
