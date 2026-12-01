#!/bin/bash
#PBS -q lx
#PBS -b 1
#PBS -l elapstim_req=1:00:00
#PBS -l cpunum_job=128
#PBS -N tau_cause
#PBS -jo
# -----------------------------------------------------------------------------
# AOBA-B (EPYC 7702 x 2, NPS4): tau cause (OpenBLAS blas_memory_alloc/free), 2026-11-24.
# ASCII only, as in scripts/hpc/aoba/job_bind_ab.sh.
#
#   S=<where scripts/ was copied>
#   qsub -v S=$S $S/job_aoba.sh                                # p = 64 48 32 16 8 (socket 0), size 1024 2048 4096, main kinds
#   qsub -v S=$S,STEP=strace $S/job_aoba.sh                    # strace kinds (nb 32 192, p 64 8)
#   qsub -v S=$S,STEP=p128 $S/job_aoba.sh                      # p = 128 (both sockets, NUMA mixed)
#   qsub -v S=$S,STEP=bestib $S/job_aoba.sh                    # past best ib per (size, nb), all kinds incl. perf, p = 64 (added 11-24)
#   qsub -v S=$S,STEP=ibsweep $S/job_aoba.sh                   # ib = 8..nb/2 step 4, stamp/tls, p = 64 (best-of-ib, added 11-24)
# -----------------------------------------------------------------------------
# perf: the compute nodes have no perf; use the login node's /usr/bin/perf copied to ~/bin, plus
# libtraceevent.so.1 copied to ~/lib (checked 2026-11-30 with job_aoba_perfcheck.sh). Harmless if absent.
export PATH="$HOME/bin:$PATH"
export LD_LIBRARY_PATH="$HOME/lib${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"
REPO="${REPO:-$HOME/Workspace/plasma-bench}"
S="${S:?pass -v S=<scripts dir>}"
STEP="${STEP:-main}"
cd "${REPO}" || exit 1
hostname; date
MACHINE=aoba bash "${S}/0_preflight.sh" > "preflight_aoba_$(date +%Y%m%d_%H%M%S).txt" 2>&1
case "${STEP}" in
    main)   MACHINE=aoba bash "${S}/1_run.sh" ;;
    strace) MACHINE=aoba KINDS="strace stracetls" NB_LIST="32 192" THREADS="64 8" SIZES="4096" ROUNDS=1 bash "${S}/1_run.sh" ;;
    p128)   MACHINE=aoba THREADS="128" SIZES="1024 4096" KINDS="stamp pass tls perf perftls" ROUNDS=2 bash "${S}/1_run.sh" ;;
    bestib) MACHINE=aoba IB_TABLE="${S}/best_ib_aoba_p64.txt" THREADS="64" SIZES="1024 2048 4096" ROUNDS=3 bash "${S}/1_run.sh" ;;
    ibsweep) MACHINE=aoba IB_SWEEP=1 KINDS="stamp tls" THREADS="64" SIZES="1024 2048 4096" ROUNDS=3 bash "${S}/1_run.sh" ;;
    *) echo "unknown STEP ${STEP}"; exit 1 ;;
esac
date
