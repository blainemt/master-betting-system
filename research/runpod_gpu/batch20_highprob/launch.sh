#!/bin/bash
set -e
cd /root/batch20
trap 'echo $? > /root/batch20/exit_code' EXIT
python3 -m venv --system-site-packages /root/batch20/venv
/root/batch20/venv/bin/pip install -q pandas pyarrow
/root/batch20/venv/bin/python -u run_gpu_batch20.py
