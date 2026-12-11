# Dynamic testing of the GNUstep plugin

The audit's dynamic tests (plan C3): everything the plugin reads from the
inferior or a core file is treated as hostile. None of this is for upstream
unless a reviewer asks for it.

All of it runs against an ASan + UBSan build of LLDB with fuzzing
instrumentation, from a worktree of the series with the harnesses added under
`lldb/tools/lldb-fuzzer/lldb-gnustep-fuzzer/` (copies in `harnesses/`):

```sh
cmake -G Ninja -S llvm -B build-asan -DCMAKE_BUILD_TYPE=Release \
  -DLLVM_ENABLE_ASSERTIONS=ON -DCMAKE_C_COMPILER=clang-21 \
  -DCMAKE_CXX_COMPILER=clang++-21 -DLLVM_USE_LINKER=lld \
  -DCMAKE_C_FLAGS=-gline-tables-only -DCMAKE_CXX_FLAGS=-gline-tables-only \
  -DLLVM_USE_SANITIZER="Address;Undefined" -DLLVM_USE_SANITIZE_COVERAGE=On \
  -DLLVM_ENABLE_PROJECTS="clang;lldb" -DLLVM_TARGETS_TO_BUILD=X86 \
  -DCLANG_ENABLE_CIR=OFF -DLLVM_OPTIMIZED_TABLEGEN=ON -DBUILD_SHARED_LIBS=ON \
  -DLLDB_TEST_OBJC_GNUSTEP=On -DLLDB_TEST_OBJC_GNUSTEP_DIR=<prefix> \
  -DLLDB_TEST_OBJC_GNUSTEP_BASE_DIR=<prefix>
```

`run_all.sh <worktree> <work-dir>` then runs everything below in order,
unattended: the build, the plugin's unit tests, the GNUstep Shell and API
tests, the whole Shell suite, the hostile inferior and the core mutator,
with the three fuzzers in the background. Its header lists its settings.
Leak checking is off: LLDB leaks on purpose at exit.

The API tests run Python, which isn't instrumented, so the ASan runtime has
to be preloaded into it to load liblldb. Preloading it everywhere breaks
the sanitized executables Python starts (lldb-server, clang: "linked
against incompatible ASan runtimes"). `asan-python/sitecustomize.py`, put
on `PYTHONPATH` with `ASAN_PY_RUNTIME` naming the runtime, preloads it into
each Python process and nothing else. `lldb-dotest` doesn't pass the GNUstep
prefixes, as lit does, and without them dotest skips every `objc-gnustep`
test, so `run_all.sh` reads them from the build's `CMakeCache.txt`.

With `BUILD_SHARED_LIBS`, `lldb` and the unit tests don't link under ASan
("non-exported symbol '__asan_report_load1' ... is referenced by DSO"):
`lldb_prevent_liblldb_symbol_interposition` in `lldb/cmake/modules/AddLLDB.cmake`
links them with `--exclude-libs,ALL`, which hides the static ASan runtime's
symbols too. The worktree skips that flag when `LLVM_USE_SANITIZER` is set.

## Fuzzers (`harnesses/`)

| Fuzzer | What it feeds | Input |
|---|---|---|
| `lldb-gnustep-encoding-fuzzer` | `GNUstepObjCTypeEncodingParser::RealizeType` | byte 0: data model (low 3 bits), `for_expression` (bit 7); then the encoding |
| `lldb-gnustep-parsers-fuzzer` | the method type splitter, `ParseIvarOffsetSymbol`, the tagged-pointer decoders, `GNUstepFormatDate`, `IsPlausibleGSIMapBucket` | byte 0 picks one; then its input |
| `lldb-gnustep-class-fuzzer` | `GNUstepObjCClassDescriptor`: the class, its ivar and method lists, its metaclass and superclass chain | byte 0: data model (low 2 bits), unaligned (bit 7); bytes 1-2: the class's offset; then the memory, mapped at 0x100000 |

Seeds and dictionary:
- `encoding.dict`: the encoding characters, for the encoding fuzzer.
- `dump_encodings.m` prints every ivar and method encoding gnustep-base's
  classes carry; `make_seeds.py` turns that (plus the unit tests' encodings)
  into the encoding and parser corpora.
- `class_seeds.py` lays out well-formed classes for each data model.

## The hostile inferior

`hostile.m` builds valid objects, then corrupts one per variable:
superclass cycles and a 300-deep chain, impossible ivar and method lists, an
unterminated class name, impossible string, array and map counts, a
self-referencing isa and bad tagged pointers. `hostile_run.sh <lldb>
<binary> <logs>` points LLDB at each one in its own session, under a
timeout, and reports any hang, crash or sanitizer report.

## Mutated core files

`HOSTILE_TRAP=1 hostile valid` traps in `main` with every object live. Dump
it with the file-backed mappings included, or the plugin can't read class
names from the core (see below):

```sh
(ulimit -c unlimited; echo 0x3f > /proc/self/coredump_filter;
 HOSTILE_TRAP=1 ./hostile valid)
```

`core_mutate.py --lldb <lldb> --exe hostile --core <core> --out <dir>`
mutates its writable segments (bit flips, swapped pointers, extreme values)
and runs LLDB on each mutant, grouping crashes and hangs by stack. Each mutant
depends only on `--seed` and its index, so `--start N` resumes a run, and
`--count`/`--start` together reproduce one mutant.

**Known limit:** with the kernel's default `coredump_filter`, a Linux core
has no read-only file-backed data, so the class names in gnustep-base's
`.rodata` aren't in it. The plugin reads through the process, which only sees
the core, and finds no classes. Upstream's string formatters read through the
target, which falls back to the module file for read-only sections.
