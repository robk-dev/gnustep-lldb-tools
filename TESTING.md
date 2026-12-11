# Try GNUstep Objective-C debugging in LLDB

This adds Objective-C debugging for the GNUstep libobjc2 runtime to LLDB on
Linux and Windows. See the
[RFC](https://discourse.llvm.org/t/rfc-lldb-objective-c-debugging-support-for-the-gnustep-libobjc2-runtime-on-non-apple-platforms/91623)
for the background.

The changes are on the fork's
[`gnustep/pr-series`](https://github.com/robk-dev/llvm-project/tree/gnustep/pr-series)
branch: the PRs planned for upstream, one commit each, on top of LLVM main.
The first of them, [#216711](https://github.com/llvm/llvm-project/pull/216711),
has since been merged. The branch is rewritten whenever the series changes,
so `git pull` won't work; to update an existing checkout and keep its build,
run `git fetch --depth 1 origin gnustep/pr-series && git reset --hard FETCH_HEAD`.
When you report a result, say which commit you tested (`git log -1`).

Only 64-bit targets have been tested. Use libobjc2. GCC's Objective-C
runtime, which Debian and Ubuntu package GNUstep with, is not supported.

Building LLVM takes a while. On a 16-core Linux machine with `ninja -j 5`,
the whole Linux section below, from clone to debugger, took about 35
minutes. If the build runs out of memory, give `ninja` a lower `-j`.

## Linux

A fresh clone, build and test run with the commands below passed all 24
GNUstep tests on Ubuntu 26.04. The fork's CI runs the same configuration in LLVM's Ubuntu
container.

1. Install the tools and libraries:

   ```sh
   sudo apt-get update
   sudo apt-get install -y clang lld cmake ninja-build git make pkg-config \
     libcurl4-gnutls-dev libffi-dev libgnutls28-dev libicu-dev libxml2-dev \
     libxslt1-dev libedit-dev libncurses-dev python3-dev python3-cryptography python3-packaging \
     python3-pexpect python3-psutil swig
   ```

2. Get the branch, build GNUstep into `gnustep-prefix`, and build LLVM. The
   script pins libobjc2 v2.3, gnustep-make 2.9.3 and gnustep-base 1.31.1, and
   keeps their debug info.

   ```sh
   git clone --depth 1 --branch gnustep/pr-series https://github.com/robk-dev/llvm-project.git
   cd llvm-project
   lldb/utils/ci/build-gnustep.sh "$PWD/gnustep-prefix" "$PWD/gnustep-src"
   cmake -G Ninja -S llvm -B build \
     -DCMAKE_BUILD_TYPE=Release -DLLVM_ENABLE_ASSERTIONS=ON \
     -DCMAKE_C_COMPILER=clang -DCMAKE_CXX_COMPILER=clang++ -DLLVM_ENABLE_LLD=ON \
     -DLLVM_ENABLE_PROJECTS='clang;lldb' -DCLANG_ENABLE_CIR=OFF \
     -DLLVM_TARGETS_TO_BUILD=host \
     -DLLDB_ENABLE_PYTHON=ON -DLLDB_ENFORCE_STRICT_TEST_REQUIREMENTS=ON \
     -DLLDB_TEST_OBJC_GNUSTEP=ON \
     -DLLDB_TEST_OBJC_GNUSTEP_DIR="$PWD/gnustep-prefix" \
     -DLLDB_TEST_OBJC_GNUSTEP_BASE_DIR="$PWD/gnustep-prefix"
   ninja -C build lldb lldb-dap lldb-server lldb-test clang FileCheck \
     count not split-file llvm-config llvm-nm llvm-objcopy llvm-strip
   ```

3. Optionally, run the GNUstep tests:

   ```sh
   build/bin/llvm-lit -v --filter=objc-gnustep \
     build/tools/lldb/test/Shell build/tools/lldb/test/API
   ```

   Every test should report `PASS`. `UNSUPPORTED` means the GNUstep prefix
   was not picked up: check the two `LLDB_TEST_OBJC_GNUSTEP_*` paths.

4. Save the [demo program](#the-demo-program) as `demo.m` in the checkout,
   then build it and debug it:

   ```sh
   prefix="$PWD/gnustep-prefix"
   build/bin/clang -g -O0 -fobjc-runtime=gnustep-2.2 -fblocks -fobjc-exceptions \
     -fconstant-string-class=NSConstantString -I"$prefix/include" demo.m \
     -L"$prefix/lib" -Wl,-rpath,"$prefix/lib" -lgnustep-base -lobjc -o demo
   build/bin/lldb ./demo
   ```

   Then follow [the first session](#a-first-session).

## Windows (MSVC)

The configure, build and test commands are the ones the fork's Windows CI
job runs. The demo commands were checked on Windows 11.

1. Install Visual Studio 2022 (or its Build Tools) with the C++ workload and
   a Windows SDK; LLVM (`winget install LLVM.LLVM`; check that
   `clang-cl --version` works in a new shell, and add `C:\Program Files\LLVM\bin`
   to PATH if not); Git for Windows; Python 3.12
   (`winget install Python.Python.3.12`, or the python.org installer with
   "Add python.exe to PATH" ticked); and [Chocolatey](https://chocolatey.org/install).
   Then, from an administrator PowerShell:

   ```powershell
   choco install -y ninja swig make
   python -m pip install psutil packaging pexpect
   ```

   Open the "x64 Native Tools Command Prompt for VS 2022" and run `powershell`
   in it, so the 64-bit MSVC tools are on PATH. Run everything below in that
   PowerShell.

2. Install GNUstep's MSVC release (libobjc2 and gnustep-base built with
   debug info) to `C:\GNUstep`, and fix one header that newer clang rejects:

   ```powershell
   Invoke-WebRequest https://github.com/gnustep/tools-windows-msvc/releases/download/release-20250219/GNUstep-Windows-MSVC-x64-Release.zip -OutFile gnustep.zip
   (Get-FileHash gnustep.zip -Algorithm SHA256).Hash   # 530A1D8819835601A7556DE96AB09A328CEA48098E14E218210A62D7D8E45C91
   Expand-Archive gnustep.zip -DestinationPath C:\
   $h = 'C:\GNUstep\x64\Release\include\Foundation\NSBackgroundActivityScheduler.h'
   (Get-Content $h) -replace '^  BLOCK_SCOPE GSScheduledBlock _block;$', '  GSScheduledBlock _block;' | Set-Content $h
   ```

3. Get the branch and build LLVM. CMake needs forward slashes in paths.

   ```powershell
   git clone --depth 1 --config core.autocrlf=false --branch gnustep/pr-series https://github.com/robk-dev/llvm-project.git
   cd llvm-project
   $py = (Get-Command python).Source.Replace('\', '/')
   cmake -G Ninja -S llvm -B build `
     -DCMAKE_BUILD_TYPE=Release -DLLVM_ENABLE_ASSERTIONS=ON `
     -DCMAKE_C_COMPILER=clang-cl -DCMAKE_CXX_COMPILER=clang-cl -DLLVM_ENABLE_LLD=ON `
     -DLLVM_ENABLE_PROJECTS="clang;lldb;lld" -DCLANG_ENABLE_CIR=OFF `
     -DLLVM_TARGETS_TO_BUILD=X86 -DLLVM_PARALLEL_LINK_JOBS=2 `
     -DLLDB_ENABLE_PYTHON=ON -DPython3_EXECUTABLE="$py" `
     -DLLDB_TEST_OBJC_GNUSTEP=On `
     -DLLDB_TEST_OBJC_GNUSTEP_DIR=C:/GNUstep/x64/Release `
     -DLLDB_TEST_OBJC_GNUSTEP_BASE_DIR=C:/GNUstep/x64/Release `
     -DLLDB_TEST_TRIPLE=x86_64-pc-windows-msvc
   ninja -C build lldb lldb-dap lldb-test clang lld FileCheck count not split-file `
     llvm-config llvm-nm llvm-objcopy llvm-strip
   ```

4. Optionally, run the GNUstep tests. They need Git for Windows' Unix tools
   on PATH. Every test should pass, except `objc-gnustep-symbols-add.m`,
   which is Linux-only and reports `UNSUPPORTED`.

   ```powershell
   $env:PATH = "C:\Program Files\Git\usr\bin;$env:PATH"
   python build\bin\llvm-lit.py -v --filter=objc-gnustep `
     build\tools\lldb\test\Shell build\tools\lldb\test\API
   ```

5. Save the [demo program](#the-demo-program) as `demo.m`, then build it and
   debug it. Keep the quotes around `-fobjc-runtime=...`: without them,
   PowerShell splits the argument at the dot. Objective-C types need DWARF
   debug info, because CodeView can't describe them, so both the
   `-gdwarf` and the `/debug:dwarf` options matter. The program needs the
   GNUstep DLLs on PATH, and LLDB needs Python's.

   ```powershell
   $prefix = 'C:/GNUstep/x64/Release'
   $env:PATH = "$prefix/bin;$(Split-Path (Get-Command python).Source);$env:PATH"
   build/bin/clang.exe -gdwarf -O0 '-fobjc-runtime=gnustep-2.2' -fblocks `
     -fobjc-exceptions -fconstant-string-class=NSConstantString -DGNUSTEP_WITH_DLL `
     "-I$prefix/include" demo.m "-L$prefix/lib" -lgnustep-base -lobjc `
     -fuse-ld=lld-link '-Wl,/debug:dwarf' -o demo.exe
   build/bin/lldb.exe ./demo.exe
   ```

   Then follow [the first session](#a-first-session).

## Windows (MinGW, UCRT64)

These are the commands the fork's MinGW CI job runs. LLDB itself is the
MSVC build from the previous section; only the debugged program and its
GNUstep libraries are MinGW.

1. Install [MSYS2](https://www.msys2.org/). In its UCRT64 shell, install the
   toolchain and libraries, then build GNUstep into `/ucrt64/gnustep-lldb`
   with [`windows/build-gnustep-ucrt64.sh`](windows/build-gnustep-ucrt64.sh)
   from this repository:

   ```sh
   pacman -Syu
   pacman -S --needed git make mingw-w64-ucrt-x86_64-clang \
     mingw-w64-ucrt-x86_64-lld mingw-w64-ucrt-x86_64-gcc \
     mingw-w64-ucrt-x86_64-cmake mingw-w64-ucrt-x86_64-ninja \
     mingw-w64-ucrt-x86_64-pkgconf mingw-w64-ucrt-x86_64-curl \
     mingw-w64-ucrt-x86_64-libffi mingw-w64-ucrt-x86_64-gnutls \
     mingw-w64-ucrt-x86_64-icu mingw-w64-ucrt-x86_64-libxml2 \
     mingw-w64-ucrt-x86_64-libxslt
   curl -LO https://raw.githubusercontent.com/robk-dev/gnustep-lldb-tools/main/windows/build-gnustep-ucrt64.sh
   bash build-gnustep-ucrt64.sh
   ```

   MSYS2's clang 23 miscompiles gnustep-base at `-O2`, so `NSLog` crashes
   ([llvm/llvm-project#231864](https://github.com/llvm/llvm-project/issues/231864)).
   The script works around it with `-mllvm -enable-dfa-jump-thread=false`,
   and its smoke test checks for it.

2. Install the MSVC section's step 1 tools, then get the branch and build
   LLVM as in its step 3, with the GNUstep paths pointing at the MinGW prefix
   and the tests at the MinGW target. With MSYS2 in `C:\msys64`, in the
   PowerShell from the MSVC section:

   ```powershell
   $sysroot = 'C:/msys64/ucrt64'
   $prefix = "$sysroot/gnustep-lldb"
   $py = (Get-Command python).Source.Replace('\', '/')
   cmake -G Ninja -S llvm -B build `
     -DCMAKE_BUILD_TYPE=Release -DLLVM_ENABLE_ASSERTIONS=ON `
     -DCMAKE_C_COMPILER=clang-cl -DCMAKE_CXX_COMPILER=clang-cl -DLLVM_ENABLE_LLD=ON `
     -DLLVM_ENABLE_PROJECTS="clang;lldb;lld" -DCLANG_ENABLE_CIR=OFF `
     -DLLVM_TARGETS_TO_BUILD=X86 -DLLVM_PARALLEL_LINK_JOBS=2 `
     -DLLDB_ENABLE_PYTHON=ON -DPython3_EXECUTABLE="$py" `
     -DLLDB_TEST_OBJC_GNUSTEP=On `
     -DLLDB_TEST_OBJC_GNUSTEP_DIR="$prefix" -DLLDB_TEST_OBJC_GNUSTEP_BASE_DIR="$prefix" `
     -DLLDB_TEST_TRIPLE=x86_64-w64-windows-gnu -DLLDB_TEST_SYSROOT="$sysroot"
   ninja -C build lldb lldb-dap lldb-test clang lld FileCheck count not split-file `
     llvm-config llvm-nm llvm-objcopy llvm-strip
   ```

   To run the tests:

   ```powershell
   $env:PATH = "C:\Program Files\Git\usr\bin;$prefix/bin;$sysroot/bin;$env:PATH"
   python build\bin\llvm-lit.py -v --filter=objc-gnustep `
     build\tools\lldb\test\Shell build\tools\lldb\test\API
   ```

3. Build the demo in the UCRT64 shell. Link it with `clang++`, so it gets
   the C++ exception runtime that Objective-C exceptions use there:

   ```sh
   sdk="$(cygpath -am /ucrt64/gnustep-lldb)"
   clang -gdwarf -O0 -fobjc-runtime=gnustep-2.2 -fblocks -fexceptions \
     -fconstant-string-class=NSConstantString -DGNUSTEP_WITH_DLL \
     -I"$sdk/include" -c demo.m -o demo.o
   clang++ -fuse-ld=lld demo.o -L"$sdk/lib" -lgnustep-base -lobjc -o demo.exe
   ```

4. Debug it with the LLDB you built, from PowerShell. Tell LLDB the program
   is MinGW before loading it:

   ```powershell
   $env:PATH = "C:\msys64\ucrt64\gnustep-lldb\bin;C:\msys64\ucrt64\bin;$(Split-Path (Get-Command python).Source);$env:PATH"
   build/bin/lldb.exe
   ```

   ```text
   (lldb) settings set plugin.object-file.pe-coff.abi gnu
   (lldb) target create demo.exe
   ```

## The demo program

```objectivec
#import <Foundation/Foundation.h>

int main(void) {
  @autoreleasepool {
    NSString *greeting = @"Hello from GNUstep";
    NSArray *items = @[ @"one", @2, @3.5 ];
    NSDictionary *info = @{ @"name" : @"demo", @"count" : @(items.count) };
    NSLog(@"%@ %@ %@", greeting, items, info); // stop here
  }
  return 0;
}
```

## A first session

```text
(lldb) breakpoint set -p 'stop here' -X main
(lldb) run
(lldb) frame variable greeting items info
(NSConstantString *) greeting = 0x00005555555580c0 @"Hello from GNUstep"
(GSInlineArray *) items = 0x00005555557c5278 @"3 elements"
(GSDictionary *) info = 0x0000555555714008 2 key/value pairs
(lldb) po items
(one, 2, "3.5")
(lldb) expression -- [greeting length]
(NSUInteger) $0 = 18
```

The addresses differ from run to run. `frame variable` shows each object's
real class (`GSInlineArray` rather than `NSArray`) and a summary. `po` and
`expression` run code in the program, so they need it to be running.

Things to try next:
- `frame variable *items` (or `frame variable -P 1 items`) also lists the
  array's elements, each with its own summary.
- `step` into a message send stops in the method it calls. To try it, start
  over with `breakpoint set -f demo.m -l 7` and `run`; `step` then stops in
  `-[GSArray count]`, and `finish` returns to `main`.
- `breakpoint set -E objc` stops when an Objective-C exception is thrown.
  `thread exception` then shows the exception and the call stack it was
  thrown from.

## VS Code

Install the "LLDB DAP" extension (`llvm-vs-code-extensions.lldb-dap`) and set
its `lldb-dap.executable-path` setting to the `lldb-dap` you built
(`build/bin/lldb-dap`, or `build\bin\lldb-dap.exe` on Windows). A launch
configuration for the demo:

```json
{
  "type": "lldb-dap",
  "request": "launch",
  "name": "GNUstep demo",
  "program": "${workspaceFolder}/demo",
  "cwd": "${workspaceFolder}"
}
```

On Windows, use `demo.exe` and give the program the GNUstep DLLs, e.g.
`"env": {"PATH": "C:/GNUstep/x64/Release/bin;${env:PATH}"}`. `lldb-dap.exe`
itself needs Python's DLL on PATH: set it in the extension's
`lldb-dap.environment` setting if VS Code wasn't started from a shell that has
it. For MinGW, use the MinGW paths from that section and also add
`"initCommands": ["settings set plugin.object-file.pe-coff.abi gnu"]`.

## Known limits

- A sent message whose receiver is `id` may need a cast for its return type
  in an expression, e.g. `expression -- (int)[obj count]`.
- Selectors created at run time may show as addresses.
- Stepping into `[[Foo alloc] init]` compiled as a single `objc_alloc_init`
  call doesn't stop in your `init`.
- After a bare `@throw`, gnustep-base hasn't recorded the exception's call
  stack.
- Some Foundation classes, such as NSAttributedString and NSIndexSet, don't
  have summaries yet.
- A Linux core file may lack class names and type strings with the default
  core-dump settings. Run `echo 0x3f > /proc/self/coredump_filter` in the
  shell that starts the program to include them.

## Reporting problems

Please include your OS, compiler and runtime versions, the commit you
tested, the commands you ran and their output, and a small program that shows
the problem. If LLDB crashed, include its stack trace. Report on the RFC
thread or on this repository's
[issue tracker](https://github.com/robk-dev/gnustep-lldb-tools/issues).
