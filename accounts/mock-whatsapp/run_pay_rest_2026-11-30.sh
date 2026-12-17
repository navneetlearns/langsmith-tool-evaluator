#!/usr/bin/env bash
# Phase 2 — gate on the pay1 probe, then run the other 15 payment seeds.
set -u
cd /home/sumit/AgentWork/eval-dashboard/accounts/mock-whatsapp
python3 phase2_gate_2026-11-30.py
rc=$?
if [ "$rc" -ne 0 ]; then
  echo "[$(TZ=Asia/Kolkata date '+%F %H:%M:%S IST')] gate not passed (rc=$rc); retry in 8 min"
  sleep 480
  python3 phase2_gate_2026-11-30.py
  rc=$?
fi
if [ "$rc" -ne 0 ]; then
  {
    echo "# Payment probe failed — 2026-11-30"
    echo
    echo "Generated: $(TZ=Asia/Kolkata date '+%F %H:%M IST')"
    echo
    echo "Phase 2 was NOT started; the other 15 seeds were left unused."
    echo
    echo '```'
    cat runs/probe-gate-2026-11-30.txt 2>/dev/null || echo "no gate output"
    echo '```'
  } > runs/PAY-PROBE-FAILED-2026-11-30.md
  exit 0
fi
echo "[$(TZ=Asia/Kolkata date '+%F %H:%M:%S IST')] probe passed; phase 2 start"
exec python3 run_wave_2026-11-29.py \
  --plan runs/plan-payments-rest-2026-11-30.json \
  --until 18:00 >> runs/pay-rest-2026-11-30.log 2>&1
