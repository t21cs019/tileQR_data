#!/bin/bash
#PBS -q t1-single
#PBS -l select=1
#PBS -l walltime=01:00:00
#PBS -j oe
#PBS -N tau_cause
# -----------------------------------------------------------------------------
# Flow-II Type I (EPYC 9965, p = 192): tau cause, OpenBLAS shared buffer table ONLY
# (no replacement). 2026-11-24, permitted by the lab.
# Kinds: stamp (time), pass (alloc/free per call), perf (breakdown). Past best ib.
# size 1024 4096 x nb 64 96 128 192 256, 3 rounds. Expected 20-40 min.
# ASCII only: the PBS job system does not accept multibyte characters.
#
#   cd ~/Workspace/plasma-bench      (branch feat/tau-campaign)
#   qsub -v S=<scripts dir> <scripts dir>/job_flow.sh
# -----------------------------------------------------------------------------
REPO="${REPO:-$HOME/Workspace/plasma-bench}"
S="${S:?pass -v S=<scripts dir>}"
cd "${REPO}" || exit 1
hostname; date
MACHINE=flow bash "${S}/0_preflight.sh" > "preflight_flow_$(date +%Y%m%d_%H%M%S).txt" 2>&1
MACHINE=flow KINDS="stamp pass perf" THREADS="192" SIZES="1024 4096" NB_LIST="64 96 128 192 256" \
    IB_TABLE="${S}/best_ib_flow2_p192.txt" EXTRA="" ROUNDS=3 bash "${S}/1_run.sh"
date
