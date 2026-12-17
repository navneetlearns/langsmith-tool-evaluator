#!/usr/bin/env bash
# Phase 1 — five payment seeds on pay1 only (capability probe).
set -u
cd /home/sumit/AgentWork/eval-dashboard/accounts/mock-whatsapp
echo "[$(TZ=Asia/Kolkata date '+%F %H:%M:%S IST')] pay probe start"
exec python3 run_wave_2026-11-29.py \
  --plan runs/plan-payments-probe-2026-11-30.json \
  --until 18:00 >> runs/pay-probe-2026-11-30.log 2>&1
