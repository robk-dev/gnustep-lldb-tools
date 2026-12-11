# Builds the debugging demos on Linux/WSL. On Windows use the .ps1 scripts
# next to this file instead.
#
#   make -C demos [CC=/path/to/clang] [PREFIX=...] [RUNTIME_ABI=...]
#
# PREFIX must contain a libobjc2 install (include/objc/runtime.h,
# lib/libobjc.so). The Foundation demos additionally need gnustep-base
# installed there; `runtime_demo` deliberately does not, so it can be
# debugged against a bare runtime.

# Make's built-in default is cc, which is usually GCC; these need clang.
ifeq ($(origin CC),default)
CC = clang
endif
# GNUstep's install prefix: /usr/local (gnustep_operations.sh), else
# ~/opt/gnustep, else the prefix TESTING.md builds in ../../llvm-project.
PREFIX ?= $(firstword $(patsubst %/lib/libgnustep-base.so,%,$(wildcard \
	/usr/local/lib/libgnustep-base.so \
	$(HOME)/opt/gnustep/lib/libgnustep-base.so \
	$(abspath ../../llvm-project/gnustep-prefix)/lib/libgnustep-base.so)) /usr/local)
# Use the ABI gnustep-base was built for (gnustep-make's --with-runtime-abi),
# which gnustep-config reports: gnustep-2.1 for gnustep_operations.sh,
# gnustep-2.2 for LLVM's lldb/utils/ci/build-gnustep.sh. The runtime demo
# doesn't link gnustep-base, so any gnustep-2.x ABI the runtime supports will do.
RUNTIME_ABI ?= $(or $(patsubst -fobjc-runtime=%,%,$(filter -fobjc-runtime=%,\
	$(shell $(PREFIX)/bin/gnustep-config --objc-flags 2>/dev/null))),gnustep-2.1)
OUT := out

OBJC_FLAGS = -g -O0 -fno-omit-frame-pointer -fobjc-runtime=$(RUNTIME_ABI)
FOUNDATION_FLAGS = $(OBJC_FLAGS) -fconstant-string-class=NSConstantString \
	-DGNUSTEP -DGNUSTEP_BASE_LIBRARY=1 \
	-I$(PREFIX)/include/GNUstep -I$(PREFIX)/include
FOUNDATION_LIBS = -L$(PREFIX)/lib -Wl,-rpath,$(PREFIX)/lib \
	-lgnustep-base -lobjc -lpthread -lm

all: $(OUT)/runtime_demo $(OUT)/foundation_demo $(OUT)/foundation_types_demo

# Bare libobjc2: no Foundation, so this one also works on a machine where
# only the runtime has been built.
$(OUT)/runtime_demo: runtime_demo.m
	mkdir -p $(OUT)
	$(CC) -g -O0 -fobjc-runtime=gnustep-2.0 -I$(PREFIX)/include $< -o $@ \
		-L$(PREFIX)/lib -lobjc -Wl,-rpath,$(PREFIX)/lib

# The small Foundation program from examples/, which is also what the
# Windows build-foundation.ps1 compiles.
$(OUT)/foundation_demo: ../examples/simple_test.m
	mkdir -p $(OUT)
	$(CC) $(FOUNDATION_FLAGS) $< -o $@ $(FOUNDATION_LIBS)

# One local per Foundation type, for exercising the data formatters.
$(OUT)/foundation_types_demo: foundation_types_demo.m
	mkdir -p $(OUT)
	$(CC) $(FOUNDATION_FLAGS) $< -o $@ $(FOUNDATION_LIBS)

# foundation_shim.m is Windows-only: it supplies _NSPrintForDebugger, which
# gnustep-base exports on Linux but does not dllexport on MSVC.

clean:
	rm -rf $(OUT)

.PHONY: all clean
