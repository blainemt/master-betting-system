#!/bin/bash
cd /workspace/master-betting
while kill -0 3659668 2>/dev/null; do sleep 5; done
exec python3 research/agent37_fleet/agent37_runner.py run-batch --manifest research/agent37_fleet/jobs/afl26_robustness/manifest.json --parallel 6 --memory 8 --pip numpy --pip pandas --pip pyarrow --pip scipy --pip scikit-learn --timeout 3600 --output-dir /workspace/master-betting/research/agent37_fleet/outputs/afl26_robustness
