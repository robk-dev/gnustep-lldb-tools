#!/bin/bash
# Runs the dynamic tests (plan C3) against an ASan + UBSan build of LLDB, one
# step after another, logging each, so they can run unattended overnight.
# The libFuzzer runs go in the background while the other steps run.
#
# usage: run_all.sh <llvm-worktree> <work-dir>
# Settings, from the environment:
#   BUILD         the sanitized build (default <llvm-worktree>/build-asan)
#   SEEDS         seed corpora, as <SEEDS>/{encoding,parsers,class}
#   HOSTILE       the hostile binary; CORE, a core file of `hostile valid`
#                 (see README.md)
#   FUZZ_SECONDS  time for each fuzzer (default 7200)
#   MUTANTS       mutated cores to try (default 1000)
#   JOBS          lit and core-mutation jobs alongside the fuzzers (default 2)
#   NINJA_FLAGS   default "-j5 -l 15"
set -u
SRC=$(realpath "$1")
W=$(realpath -m "$2")
B=${BUILD:-$SRC/build-asan}
HERE=$(dirname "$(realpath "$0")")
: "${SEEDS:?}" "${HOSTILE:?}" "${CORE:?}"
FUZZ_SECONDS=${FUZZ_SECONDS:-7200}
MUTANTS=${MUTANTS:-1000}
JOBS=${JOBS:-2}
NINJA_FLAGS=${NINJA_FLAGS:--j5 -l 15}
NICE="nice -n 10"
L=$W/logs
mkdir -p "$L"

# Leak reports would fail every test: LLDB leaks on purpose at exit. The
# lit configs set ASAN_OPTIONS themselves, so turn leaks off through LSan's.
export ASAN_OPTIONS=detect_leaks=0 LSAN_OPTIONS=detect_leaks=0
export UBSAN_OPTIONS=print_stacktrace=1:halt_on_error=1
export ASAN_SYMBOLIZER_PATH=${ASAN_SYMBOLIZER_PATH:-$(command -v llvm-symbolizer-21 || command -v llvm-symbolizer)}
cache() { sed -n "s/^$1:[A-Z]*=//p" "$B/CMakeCache.txt"; }
PY=$(cache Python3_EXECUTABLE)
CXX=$(cache CMAKE_CXX_COMPILER)

step() { echo "== $(date -u +%FT%TZ) $*"; }
lit_summary() { grep -E '^(FAIL|XPASS|UNRESOLVED|TIMEOUT):|^  (Passed|Failed|Unsupported|Expectedly|Unresolved|Timed)' "$1"; }

step build
# shellcheck disable=SC2086
if ! $NICE ninja -C "$B" $NINJA_FLAGS lldb-test-depends \
    LanguageRuntimeObjCGNUstepTests LanguageObjCTests \
    lldb-gnustep-encoding-fuzzer lldb-gnustep-parsers-fuzzer \
    lldb-gnustep-class-fuzzer > "$L/build.log" 2>&1; then
  tail -20 "$L/build.log"
  exit 1
fi
tail -1 "$L/build.log"

step unit tests
for t in LanguageRuntime/ObjC/GNUstepObjCRuntime/LanguageRuntimeObjCGNUstepTests \
         Language/ObjC/LanguageObjCTests; do
  n=$(basename "$t")
  $NICE "$B/tools/lldb/unittests/$t" > "$L/unit-$n.log" 2>&1
  echo "$n: exit $?; $(grep -E '^\[  (PASSED|FAILED) ' "$L/unit-$n.log" | tr '\n' ' ')"
done

step "fuzzers, $FUZZ_SECONDS s each, in the background"
fuzz_pids=()
for f in encoding parsers class; do
  mkdir -p "$W/corpus/$f" "$W/crashes/$f"
  dict=()
  [ "$f" = encoding ] && dict=(-dict="$HERE/encoding.dict")
  # Fork mode keeps going after a crash, saving each one.
  (cd "$W/crashes/$f" &&
   exec $NICE "$B/bin/lldb-gnustep-$f-fuzzer" -fork=1 -ignore_crashes=1 \
     -ignore_timeouts=1 -ignore_ooms=1 -max_total_time="$FUZZ_SECONDS" \
     -rss_limit_mb=1536 -timeout=30 -artifact_prefix="$W/crashes/$f/" \
     "${dict[@]}" "$W/corpus/$f" "$SEEDS/$f") > "$L/fuzz-$f.log" 2>&1 &
  fuzz_pids+=($!)
done

step GNUstep Shell tests
$NICE "$B/bin/llvm-lit" -v -j "$JOBS" --filter=objc-gnustep \
  "$B/tools/lldb/test/Shell" > "$L/lit-gnustep-shell.log" 2>&1
lit_summary "$L/lit-gnustep-shell.log"

step "GNUstep API tests (ASan preloaded into Python only)"
# lldb-dotest doesn't pass the GNUstep prefixes (lit does), and without them
# dotest skips every objc-gnustep test.
gnustep_dir=$(cache LLDB_TEST_OBJC_GNUSTEP_DIR)
gnustep_base_dir=$(cache LLDB_TEST_OBJC_GNUSTEP_BASE_DIR)
ASAN_PY_RUNTIME=$("$CXX" -print-file-name=libclang_rt.asan-x86_64.so) \
PYTHONPATH="$HERE/asan-python" $NICE "$PY" "$B/bin/lldb-dotest" -v \
  --objc-gnustep-dir "$gnustep_dir" --objc-gnustep-base-dir "$gnustep_base_dir" \
  "$SRC/lldb/test/API/lang/objc-gnustep" > "$L/api-gnustep.log" 2>&1
echo "exit $?"
grep -E '^(FAIL|ERROR|UNEXPECTED SUCCESS|PASS|UNSUPPORTED):' "$L/api-gnustep.log" | awk '{print $1}' | sort | uniq -c
grep -E '^Ran |^(OK|FAILED)|sitecustomize|AddressSanitizer|runtime error:' "$L/api-gnustep.log" | sort | uniq -c | head -20

step the whole Shell suite
$NICE "$B/bin/llvm-lit" -sv -j "$JOBS" --timeout=900 \
  "$B/tools/lldb/test/Shell" > "$L/lit-shell.log" 2>&1
lit_summary "$L/lit-shell.log"

step hostile inferior
TIMEOUT=300 $NICE "$HERE/hostile_run.sh" "$B/bin/lldb" "$HOSTILE" \
  "$W/hostile" > "$L/hostile.log" 2>&1
echo "exit $?"
grep -v ' ok$' "$L/hostile.log"

step "core mutation, $MUTANTS mutants"
$NICE "$PY" "$HERE/core_mutate.py" --lldb "$B/bin/lldb" --exe "$HOSTILE" \
  --core "$CORE" --out "$W/core-mutants" --count "$MUTANTS" --jobs "$JOBS" \
  --timeout 180 > "$L/core-mutate.log" 2>&1
echo "exit $?"
sed -n '/ mutants, /,$p' "$L/core-mutate.log"

step waiting for the fuzzers
wait "${fuzz_pids[@]}"
for f in encoding parsers class; do
  n=$(find "$W/crashes/$f" -maxdepth 1 \( -name 'crash-*' -o \
      -name 'timeout-*' -o -name 'oom-*' -o -name 'leak-*' \) | wc -l)
  echo "$f: $n artifacts; corpus $(find "$W/corpus/$f" -type f | wc -l);" \
       "$(grep -E '^#[0-9]+: cov' "$L/fuzz-$f.log" | tail -1)"
done
step done
