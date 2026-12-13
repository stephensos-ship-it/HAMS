#!/usr/bin/env bash

# Prepare CPU delegation inside the private cgroup namespace, including when an
# existing desktop container was created from an older image. Safe to rerun.
set -euo pipefail

cgroup_root="${TIAGO_CGROUP_ROOT:?Run through docker/tiago.sh}"
if [[ " $(<"${cgroup_root}/cgroup.controllers") " != *' cpu '* ]]; then
  printf 'CPU controller is unavailable in %s\n' "$cgroup_root" >&2
  exit 1
fi

mkdir -p "${cgroup_root}/manager"
mapfile -t initial_pids < "${cgroup_root}/cgroup.procs"
for pid in "${initial_pids[@]}"; do
  if ! { printf '%s\n' "$pid" > "${cgroup_root}/manager/cgroup.procs"; } 2>/dev/null; then
    # Desktop/browser workers can exit between enumeration and the move.
    if [[ -d "/proc/${pid}" ]]; then
      printf 'Could not move process %s into the manager CPU group.\n' "$pid" >&2
      exit 1
    fi
  fi
done
printf '+cpu\n' > "${cgroup_root}/cgroup.subtree_control"
