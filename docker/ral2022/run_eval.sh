#!/bin/bash
# RAL 2022 Taxim evaluation (headless, CPU). Prints "[ral2022] RESULT: PASS|FAIL".
set -u
export EVAL_OUT=${EVAL_OUT:-/tmp/ral2022_out}
mkdir -p "$EVAL_OUT"
t0=$(date +%s)
python /opt/taxim/docker/ral2022/eval_taxim.py "$@" 2>&1 | tee "$EVAL_OUT/eval.log"
rc=${PIPESTATUS[0]}
echo "[ral2022] total time $(( $(date +%s) - t0 )) s"
if [ -d /out ]; then cp -r "$EVAL_OUT"/. /out/ && echo "[ral2022] outputs copied to /out"; fi
if [ $rc -eq 0 ] && [ -s "$EVAL_OUT/summary.json" ]; then echo "[ral2022] RESULT: PASS"; else echo "[ral2022] RESULT: FAIL"; fi
exit $rc
