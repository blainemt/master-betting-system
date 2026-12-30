#!/usr/bin/env python3
"""Run agent37_runner.py run-batch on Agent37 directly (skip the CoS-111 Runpod-first reroute).
Usage: agent37_only_runner.py run-batch [runner args...]  |  agent37_only_runner.py status
"""
import importlib.util, json, sys
spec = importlib.util.spec_from_file_location("agent37_runner", "/workspace/master-betting/research/agent37_fleet/agent37_runner.py")
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)
sys.argv = ["agent37_runner.py"] + sys.argv[1:]
args = m.parser().parse_args()
args._cos111_agent37_only = True
client = m.Client()
if args.command == "status":
    print(json.dumps(m.status(client), indent=2)); sys.exit(0)
if args.command != "run-batch":
    sys.exit("only run-batch/status supported")
result = m.run_batch(client, args)
print(client.redact(json.dumps(result, indent=2)))
sys.exit(1 if result.get("success") is False or result.get("errors") else 0)
