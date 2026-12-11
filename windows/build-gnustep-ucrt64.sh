#!/usr/bin/env bash
# Builds libobjc2, gnustep-make and gnustep-base for MinGW (UCRT64) into
# /ucrt64/gnustep-lldb, with debug info, then runs a small smoke test.
# Run it from an MSYS2 UCRT64 shell; it downloads the sources into
# ./gnustep-ucrt64-src, and exits at once outside UCRT64. The versions match
# lldb/utils/ci/build-gnustep.sh (in the LLVM series). This is the script the
# fork's MinGW CI job runs.
set -euo pipefail

[[ ${MSYSTEM:-} == UCRT64 ]]
prefix=/ucrt64/gnustep-lldb
work="$PWD/gnustep-ucrt64-src"
mkdir -p "$work"
export PATH="$prefix/bin:/ucrt64/bin:$PATH"
export GNUSTEP_INSTALLATION_DOMAIN=SYSTEM

fetch() {
  git init -q "$work/$1"
  git -C "$work/$1" fetch -q --depth 1 "https://github.com/gnustep/$1.git" "$2"
  git -C "$work/$1" checkout -q --detach FETCH_HEAD
}
fetch libobjc2 e877e782fb965c4e870d2ecf6aff58dddc6290ae
fetch tools-make 214a57eb7a6d2e0590a8aece4970a72561beb8d5
fetch libs-base 6307e474dd39e36eb2c5f6ee15ade8b51e337970

# GNU ld cannot resolve Clang's Objective-C selector COMDATs on COFF.
cmake -S "$work/libobjc2" -B "$work/libobjc2-build" -G Ninja \
  -DCMAKE_BUILD_TYPE=RelWithDebInfo \
  -DCMAKE_C_COMPILER=clang -DCMAKE_CXX_COMPILER=clang++ \
  -DCMAKE_SHARED_LINKER_FLAGS=-fuse-ld=lld \
  -DCMAKE_MODULE_LINKER_FLAGS=-fuse-ld=lld -DCMAKE_EXE_LINKER_FLAGS=-fuse-ld=lld \
  -DGNUSTEP_INSTALL_TYPE=NONE -DTESTS=OFF \
  -DCMAKE_INSTALL_PREFIX="$(cygpath -am "$prefix")"
cmake --build "$work/libobjc2-build" --target install --parallel 4

# Expose the DLL next to its import library to the LLDB runtime probe.
for dll in "$prefix"/bin/libobjc*.dll; do
  test -f "$dll"
  cp "$dll" "$prefix/lib/"
done

(
  cd "$work/tools-make"
  CC=clang CXX=clang++ ./configure --prefix="$prefix" --with-layout=fhs \
    --with-libdir=lib --with-library-combo=ng-gnu-gnu --with-runtime-abi=gnustep-2.2
  make -j4
  make install
)

sdk="$(cygpath -am "$prefix")"
(
  cd "$work/libs-base"
  sed -i 's/^  BLOCK_SCOPE GSScheduledBlock _block;$/  GSScheduledBlock _block;/' \
    Headers/Foundation/NSBackgroundActivityScheduler.h
  if grep -q 'BLOCK_SCOPE GSScheduledBlock' Headers/Foundation/NSBackgroundActivityScheduler.h; then
    echo "GNUstep header adjustment did not apply" >&2
    exit 1
  fi
  set +eu
  . "$prefix/share/GNUstep/Makefiles/GNUstep.sh"
  set -eu
  export CC=clang CXX=clang++ OBJC=clang OBJCXX=clang++ LDCC=clang
  legacy_c='-Wno-error=incompatible-pointer-types -Wno-error=implicit-function-declaration -Wno-error=implicit-int -Wno-error=int-conversion'
  export CFLAGS="$legacy_c" OBJCFLAGS="$legacy_c"
  export CPPFLAGS="-I$sdk/include"
  export LDFLAGS="-L$sdk/lib -fuse-ld=lld -lobjc"
  ./configure --enable-libffi
  # Command-line ADDITIONAL_OBJCFLAGS suppresses the flags the Additions
  # and win32 subprojects append, including their DLL export define.
  # GNUstep Make already forwards CPPFLAGS, LDFLAGS and the compiler flags
  # from the environment. Use OPTFLAG to keep debug information.
  # GNUstep Make defaults LD to CC. Clang's Windows GNU Objective-C catch
  # code uses the C++ exception ABI, so link the DLL and tools via clang++.
  # LLVM 23's DFA jump threading drops an address-taken label from
  # GSFormat.m's computed-goto table, so formatting %u (which every NSLog
  # does) jumps to address 1 (llvm/llvm-project#231864). MSYS2 ships clang 23.
  flags=( LD=clang++ "OPTFLAG=-O2 -g -mllvm -enable-dfa-jump-thread=false"
          strip=no )
  make -j4 "${flags[@]}"
  make install "${flags[@]}"
)

test -f "$prefix/include/Foundation/Foundation.h"
cat > "$work/smoke.m" <<'SMOKE'
#import <Foundation/Foundation.h>
int main(void) {
  @autoreleasepool {
    @try {
      @throw [NSException exceptionWithName:@"Smoke" reason:@"UCRT64" userInfo:nil];
    } @catch (NSException *e) {
      // %u goes through the formatter table the DFA jump threading bug breaks.
      if (![[NSString stringWithFormat:@"%u", 42u] isEqualToString:@"42"])
        return 2;
      return [[e reason] isEqualToString:@"UCRT64"] ? 0 : 1;
    }
  }
}
SMOKE
clang -gdwarf -O0 -fobjc-runtime=gnustep-2.2 -fblocks -fexceptions \
  -fconstant-string-class=NSConstantString -DGNUSTEP_WITH_DLL \
  -I"$sdk/include" -c "$work/smoke.m" -o "$work/smoke.o"
clang++ -fuse-ld=lld "$work/smoke.o" -L"$sdk/lib" -lgnustep-base -lobjc \
  -o "$work/smoke.exe"
"$work/smoke.exe"
