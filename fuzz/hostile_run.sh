#!/bin/bash
# Point LLDB at each corrupted case in hostile.m, one LLDB session per case,
# and report any hang, crash or sanitizer report. Errors from LLDB are fine.
#
# usage: hostile_run.sh <lldb> <hostile-binary> <log-dir>
# Meant for an ASan/UBSan build of LLDB; set ASAN_SYMBOLIZER_PATH. TIMEOUT is
# the time per session (default 60; a sanitized LLDB wants more).
LLDB=$1 EXE=$2 LOGS=$3
T=${TIMEOUT:-60}
mkdir -p "$LOGS"
export ASAN_OPTIONS=${ASAN_OPTIONS:-detect_leaks=0}
export UBSAN_OPTIONS=${UBSAN_OPTIONS:-print_stacktrace=1:halt_on_error=1}
VARS="string wide array dict number date cycle deep huge_ivars neg_ivars
loop_methods bad_name huge_size huge_string huge_wide huge_array huge_map
self_isa unmapped tag7 tag5"
fail=0
check() { # name, exit code, log
  local verdict=ok
  if [ "$2" -eq 124 ]; then verdict=HANG
  elif grep -q -E 'ERROR: AddressSanitizer|runtime error:|LLVM ERROR|PLEASE submit a bug report|Assertion .* failed' "$3"; then verdict=CRASH
  elif [ "$2" -ge 128 ]; then verdict="CRASH(exit $2)"
  fi
  [ "$verdict" != ok ] && fail=1
  printf '%-14s %s\n' "$1" "$verdict"
}
for v in $VARS; do
  log="$LOGS/$v.log"
  timeout "$T" "$LLDB" --no-lldbinit -b -o "breakpoint set -n stop_here" -o run \
    -o "frame select 1" \
    -o "frame variable $v" -o "frame variable -P 3 $v" \
    -o "frame variable -d run-target -P 2 $v" -o "frame variable -d run-target *$v" \
    -o "expression -O -- $v" -o "expression -d run-target -- $v" \
    -o "language objc class-table dump" -o bt -o kill -- "$EXE" > "$log" 2>&1
  check "$v" $? "$log"
done
log="$LOGS/step-in.log"
timeout "$T" "$LLDB" --no-lldbinit -b \
  -o 'breakpoint set -p "A send to the corrupted receiver"' -o run \
  -o "thread step-in" -o bt -o kill -- "$EXE" > "$log" 2>&1
check step-in $? "$log"
log="$LOGS/all.log"
timeout "$((2 * T))" "$LLDB" --no-lldbinit -b -o "breakpoint set -n stop_here" -o run \
  -o "frame select 1" -o "frame variable" -o "frame variable -d run-target" \
  -o kill -- "$EXE" > "$log" 2>&1
check all-locals $? "$log"
exit $fail
