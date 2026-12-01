#!/bin/bash
#PBS -q lx
#PBS -b 1
#PBS -l elapstim_req=0:10:00
#PBS -l cpunum_job=128
#PBS -N perfcheck
#PBS -jo
# -----------------------------------------------------------------------------
# AOBA-B: check whether ~/bin/perf (copied from the login node's /usr/bin/perf)
# runs on a compute node. 2026-11-30. ASCII only, as in job_aoba.sh.
# All files are written under $HOME/perftest (nothing outside $HOME).
#
#   (login node) mkdir -p ~/bin && cp /usr/bin/perf ~/bin/perf
#   (login node) mkdir -p ~/lib && cp -L "$(ldd /usr/bin/perf | awk '/libtraceevent/{print $3}')" ~/lib/
#   (11-30: the compute node lacks libtraceevent.so.1; LD_LIBRARY_PATH=~/lib supplies it)
#   cd ~/perftest && qsub job_aoba_perfcheck.sh
# -----------------------------------------------------------------------------
OUT="$HOME/perftest"
export LD_LIBRARY_PATH="$HOME/lib${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"
mkdir -p "${OUT}" && cd "${OUT}" || exit 1
echo "== host";    hostname; date
echo "== kernel";  uname -r
echo "== paranoid"; cat /proc/sys/kernel/perf_event_paranoid
echo "== ldd (not found lines only)"; ldd "$HOME/bin/perf" | grep "not found" || echo "(none)"
echo "== version"; "$HOME/bin/perf" --version
echo "== record";  "$HOME/bin/perf" record -e cpu-clock -g -o "${OUT}/perftest.data" -- sleep 1; echo "exit=$?"
echo "== report";  "$HOME/bin/perf" report -i "${OUT}/perftest.data" --stdio 2>&1 | head -20
date
