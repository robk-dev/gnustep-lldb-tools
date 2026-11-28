#!/usr/bin/env python3
"""Idempotent adaptations of the GNUstep series to upstream main (2026-11-28).

Run from the root of a worktree. Applies, wherever the pattern is present:
- the Clike pattern: no TypeSystemClang in GNUstepObjCRuntime.cpp;
- GetIndexOfChildWithName(StringRef) (#233577);
- LookupRuntimeSymbol(StringRef) (#237429);
- Makefile.rules: rely on upstream's Windows DEBUG_INFO_FLAG (#238525).
With --resolve, conflict blocks in the given files are first replaced by the
incoming ("theirs") side, then adapted.
"""
import re
import sys
from pathlib import Path

RT = Path("lldb/source/Plugins/LanguageRuntime/ObjC/GNUstepObjCRuntime")
RT_CPP = RT / "GNUstepObjCRuntime.cpp"
RT_H = RT / "GNUstepObjCRuntime.h"
LANG = Path("lldb/source/Plugins/Language/ObjC")
MAKEFILE = Path("lldb/packages/Python/lldbsuite/test/make/Makefile.rules")

SCRATCH_HELPER = """
/// The scratch type system for the plain C argument and result types of the
/// utility functions. Asking by language, rather than for a TypeSystemClang,
/// keeps this plugin independent of a particular type system.
static TypeSystemSP GetScratchTypeSystem(Target &target) {
  auto ts_or_err = target.GetScratchTypeSystemForLanguage(eLanguageTypeC);
  if (!ts_or_err) {
    LLDB_LOG_ERROR(GetLog(LLDBLog::Process | LLDBLog::Types),
                   ts_or_err.takeError(),
                   "Couldn't get the scratch type system: {0}");
    return nullptr;
  }
  return *ts_or_err;
}
"""

CLASS_HELPER = """
/// Whether \\p type is an Objective-C class type (an interface or an object
/// type), as opposed to a pointer to one.
static bool IsObjCClassType(const CompilerType &type) {
  const TypeClass type_class = type.GetTypeClass();
  return type_class == eTypeClassObjCInterface ||
         type_class == eTypeClassObjCObject;
}
"""

ANCHOR = "LLDB_PLUGIN_DEFINE(GNUstepObjCRuntime)\n"


def resolve_theirs(text):
    return re.sub(
        r"<<<<<<< [^\n]*\n(.*?)=======\n(.*?)>>>>>>> [^\n]*\n",
        lambda m: m.group(2),
        text,
        flags=re.S,
    )


def adapt_runtime(s):
    s = s.replace('#include "Plugins/TypeSystem/Clang/TypeSystemClang.h"\n\n', "")
    s = s.replace('#include "Plugins/TypeSystem/Clang/TypeSystemClang.h"\n', "")
    s = re.sub(
        r"TypeSystemClangSP (\w+) =\s*ScratchTypeSystemClang::GetForTarget\(([^;]*?)\);",
        r"TypeSystemSP \1 = GetScratchTypeSystem(\2);",
        s,
    )
    s = s.replace("->GetBasicType(eBasicTypeVoid)", "->GetBasicTypeFromAST(eBasicTypeVoid)")
    s = s.replace(
        "->GetCStringType(true)",
        "->GetBasicTypeFromAST(eBasicTypeChar).AddConstModifier().GetPointerType()",
    )
    s = re.sub(
        r"TypeSystemClang::IsObjCObjectOrInterfaceType\(\s*(type_sp->GetForwardCompilerType\(\))\)",
        r"IsObjCClassType(\1)",
        s,
    )
    s = s.replace(
        """  auto *ast = llvm::dyn_cast<TypeSystemClang>(decls[0].GetTypeSystem());
  if (!ast)
    return CompilerType();
  return ast->GetTypeForDecl(decls[0].GetOpaqueDecl());""",
        """  TypeSystem *type_system = decls[0].GetTypeSystem();
  if (!type_system)
    return CompilerType();
  return type_system->GetTypeForDecl(decls[0].GetOpaqueDecl());""",
    )
    s = s.replace(
        """  CompilerType class_type;
  bool is_pointer_type = false;
  if (TypeSystemClang::IsObjCObjectPointerType(base_type, &class_type))
    is_pointer_type = true;
  else if (TypeSystemClang::IsObjCObjectOrInterfaceType(base_type))
    class_type = base_type;
  else
    return std::nullopt;
  if (!class_type)
    return std::nullopt;
""",
        """  const bool is_pointer_type =
      base_type.GetTypeClass() == eTypeClassObjCObjectPointer;
  CompilerType class_type =
      is_pointer_type ? base_type.GetPointeeType() : base_type;
  // Only an interface names a class to look up. `id`, `Class` and
  // protocol-qualified types are left to the generic implementation.
  if (class_type.GetTypeClass() != eTypeClassObjCInterface)
    return ObjCLanguageRuntime::GetRuntimeType(base_type);
""",
    )
    s = s.replace(
        "addr_t GNUstepObjCRuntime::LookupRuntimeSymbol(ConstString name) {\n"
        "  const llvm::StringRef symbol = name.GetStringRef();\n",
        "addr_t GNUstepObjCRuntime::LookupRuntimeSymbol(llvm::StringRef symbol) {\n",
    )
    # Helpers, inserted once and only where used.
    if "GetScratchTypeSystem(" in s and "static TypeSystemSP GetScratchTypeSystem" not in s:
        s = s.replace(ANCHOR, ANCHOR + SCRATCH_HELPER, 1)
    if "IsObjCClassType(" in s and "static bool IsObjCClassType" not in s:
        s = s.replace(ANCHOR, ANCHOR + CLASS_HELPER, 1)
    return s


def adapt_runtime_h(s):
    return s.replace(
        "lldb::addr_t LookupRuntimeSymbol(ConstString name) override;",
        "lldb::addr_t LookupRuntimeSymbol(llvm::StringRef name) override;",
    )


def adapt_formatter(s):
    s = s.replace(
        "llvm::Expected<size_t> GetIndexOfChildWithName(ConstString name) override {",
        "llvm::Expected<size_t>\n  GetIndexOfChildWithName(llvm::StringRef name) override {",
    )
    s = s.replace("ExtractIndexFromString(name.GetCString())", "ExtractIndexFromString(name)")
    s = re.sub(
        r"return llvm::createStringError\(\"Type has no child named '%s'\",\s*name\.AsCString\(\"\"\)\);",
        "return llvm::createStringErrorV(\"type has no child named '{0}'\", name);",
        s,
    )
    return s


def adapt_makefile(s):
    # Upstream passes -gdwarf -Wl,-debug:none -Wl,-debug:dwarf on Windows, so
    # the GNUstep block no longer needs its own /debug:dwarf.
    s = s.replace(
        """			# Keep the DWARF sections and emit a COFF symbol table; the
			# default CodeView route cannot represent Objective-C types.
			LDFLAGS +=-Wl,/debug:dwarf
""",
        "",
    )
    # MinGW: upstream's -debug: options are link.exe syntax that the MinGW
    # linker driver does not accept; -g already gives DWARF and a symbol table.
    if 'WINDOWS_ABI := gnu' in s and 'ifeq "$(WINDOWS_ABI)" "gnu"\n\tDEBUG_INFO_FLAG ?= -gdwarf' not in s:
        s = s.replace(
            """# If the OS is Windows, we need to pass -gdwarf to clang, otherwise it will build
# with codeview by default but all the tests rely on dwarf.
""",
            """# A MinGW target gets DWARF and a COFF symbol table from -gdwarf alone, and its
# linker driver doesn't take the link.exe-style -debug: options below.
ifeq "$(WINDOWS_ABI)" "gnu"
	DEBUG_INFO_FLAG ?= -gdwarf
endif

# If the OS is Windows, we need to pass -gdwarf to clang, otherwise it will build
# with codeview by default but all the tests rely on dwarf.
""",
            1,
        )
    return s


def apply(path, fn, resolve):
    if not path.exists():
        return False
    old = path.read_text()
    new = resolve_theirs(old) if resolve else old
    new = fn(new)
    if new != old:
        path.write_text(new)
        return True
    return False


def main():
    resolve = "--resolve" in sys.argv
    changed = []
    targets = [
        (RT_CPP, adapt_runtime),
        (RT_H, adapt_runtime_h),
        (LANG / "GNUstepNSArray.cpp", adapt_formatter),
        (LANG / "GNUstepNSDictionary.cpp", adapt_formatter),
        (MAKEFILE, adapt_makefile),
    ]
    for path, fn in targets:
        if apply(path, fn, resolve):
            changed.append(str(path))
    for c in changed:
        print("adapted", c)
    leftovers = [str(p) for p, _ in targets if p.exists() and "<<<<<<<" in p.read_text()]
    if leftovers:
        print("UNRESOLVED", *leftovers)
        sys.exit(1)


if __name__ == "__main__":
    main()
