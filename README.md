# gnustep-lldb-tools

Tools, demos and test notes for adding Objective-C debugging for the GNUstep
[libobjc2](https://github.com/gnustep/libobjc2) runtime to LLDB on Linux and
Windows: dynamic types, tagged pointers, `po`, expressions, stepping through
message sends, exceptions, and summaries for the gnustep-base Foundation
classes.

The LLDB changes themselves are on the
[`gnustep/pr-series`](https://github.com/robk-dev/llvm-project/tree/gnustep/pr-series)
branch of the LLVM fork, one commit per planned upstream PR. The
[RFC](https://discourse.llvm.org/t/rfc-lldb-objective-c-debugging-support-for-the-gnustep-libobjc2-runtime-on-non-apple-platforms/91623)
describes the work. This repository is kept outside the LLVM tree, so the
branch only contains what is meant to go upstream.

**To build it and try it, follow [TESTING.md](TESTING.md).**

## What's here

| Path | Purpose |
|---|---|
| [`TESTING.md`](TESTING.md) | Build LLDB with the changes on Linux or Windows, and a first debugging session |
| [`WINDOWS_VALIDATION_RESULTS.md`](WINDOWS_VALIDATION_RESULTS.md) | Windows test results, and how Windows support was made to work |
| [`CLI_VERIFICATION.md`](CLI_VERIFICATION.md) | Windows `lldb` command lines for each feature, with the output they gave (partly historical, see its note) |
| `demos/` | Demo programs: `runtime_demo.m` (libobjc2 only) and `foundation_types_demo.m` (one of each Foundation type, for the summaries), built by `Makefile` on Linux and `build*.ps1` on Windows |
| `examples/` | `simple_test.m`, a small Foundation program |
| `.vscode/` | Launch and build configurations for the demos, using the `lldb-dap` from a sibling `llvm-project/build` |
| `lessons/` | A scripted debugger lesson and labs that step through Clang, LLDB, libobjc2 and gnustep-base ([guide](lessons/README.md)) |
| `workflows/` | A program and driver that exercise everyday debugging tasks against a build |
| `fuzz/` | libFuzzer harnesses, a deliberately corrupted inferior, and a core-file mutator used to test the plugin against bad data ([guide](fuzz/README.md)) |
| `gnustep-build/` | `verify_commits.sh` (build and test each commit of the series), `werror_sweep.sh`, `config_matrix.sh` (libobjc2 configurations: stripped, renamed, older ABIs), `series_edit.py` (apply an edit to every commit of a series), and an older GNUstep build helper |
| `windows/` | `build-gnustep-ucrt64.sh` (GNUstep for MinGW), and batch files for testing on Windows |
| `scripts-wsl/` | An older two-stage LLVM build for Linux; TESTING.md's single build replaces it |
| `patches/` | gnustep-base patches for Windows, in the form `tools-windows-msvc --patches` takes |
| `tests/check_paths.sh` | Checks that the scripts find their paths and that no personal paths are committed |

The scripts expect the `llvm-project` checkout next to this repository
(`<parent>/llvm-project`). Set `PROJECT_ROOT` to use another location.

## Demos in VS Code

1. Build LLDB as in [TESTING.md](TESTING.md), in `../llvm-project/build`,
   and install the "LLDB DAP" extension
   (`llvm-vs-code-extensions.lldb-dap`).
2. Open this folder and pick a configuration. Each one builds its demo
   first.

| Configuration | Debugs | Needs |
|---|---|---|
| runtime demo (bare libobjc2) | `demos/runtime_demo.m` | libobjc2 |
| foundation demo (gnustep-base) | `examples/simple_test.m` | gnustep-base |
| foundation types demo (data formatters) | `demos/foundation_types_demo.m` | gnustep-base |

The foundation types demo shows the most: its Variables view has a string,
an array, a dictionary, a number, a date, `NSNull` and more, with the same
kind of summaries Apple's LLDB shows on macOS. Its `// step here` lines are
where Step Into steps through a message send into the method.

On Linux, the build tasks run `make -C demos`. It finds GNUstep in
`/usr/local`, `~/opt/gnustep` or the `gnustep-prefix` that TESTING.md builds
in `../llvm-project`, and takes the runtime ABI from that install's
`gnustep-config`. Set `PREFIX` to use another install. After switching
GNUstep installs, delete `demos/out` so the demos are rebuilt.

On Windows, the demo scripts and `.vscode/launch.json` expect GNUstep in
`<parent>/gnustep-msvc/x64/Release`. If you installed it to `C:\GNUstep` as in
TESTING.md, add `"-GnustepRoot", "C:\\GNUstep\\x64\\Release"` to the
Foundation tasks in `.vscode/tasks.json`, and set the `PATH` entries in
`.vscode/launch.json` to `C:/GNUstep/x64/Release/bin;${env:PATH}`.

## Notes

- **Use DWARF on Windows.** CodeView can't describe Objective-C types, so
  dynamic types, ivars and message-send expressions don't work with it.
  Compile with `-gdwarf` and link with `lld-link /debug:dwarf`.
- **Check that the GNUstep tests ran.** Without the `LLDB_TEST_OBJC_GNUSTEP*`
  CMake options, lit reports the GNUstep tests as unsupported, and a run can
  look like a pass.
- **Rebuild the test tools after updating.** `ninja lldb` doesn't rebuild
  `lldb-test` and the other tools the tests use, so after pulling, build all
  the targets in TESTING.md again before trusting a failure.
