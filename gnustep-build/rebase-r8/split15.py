#!/usr/bin/env python3
"""Turn the working tree (at the full commit 15) into commit 15a: strings only.

Run from the worktree root while stopped at commit 15 after `git reset HEAD~`
(so the full commit's changes are in the working tree). Each removal must
match exactly once.
"""
from pathlib import Path

L = Path("lldb/source/Plugins/Language/ObjC")


def edit(path, pairs):
    p = Path(path)
    s = p.read_text()
    for old, new in pairs:
        n = s.count(old)
        assert n == 1, f"{path}: expected one match, found {n}: {old[:70]!r}"
        s = s.replace(old, new)
    p.write_text(s)


# CMake: only the string provider.
edit(L / "CMakeLists.txt", [("  GNUstepNSNumber.cpp\n", "")])

# Cocoa.cpp: keep the declines, drop the hand-offs.
for provider in ("GNUstepNSNumberSummaryProvider(valobj, stream, options)",
                 "GNUstepNSDateSummaryProvider(valobj, stream, options)",
                 "GNUstepNSDataSummaryProvider(valobj, stream, options)"):
    edit(L / "Cocoa.cpp", [(
        "  // gnustep-base lays its classes out differently and names them\n"
        "  // differently; hand those over.\n"
        "  if (llvm::isa<GNUstepObjCRuntime>(runtime))\n"
        f"    return {provider};\n", "")])

# GNUstepFormatters.h
edit(L / "GNUstepFormatters.h", [
    ("""/// The value of a floating-point ValueObject as a double, or nullopt if it
/// cannot be read as one.
std::optional<double> GNUstepGetFloatValue(ValueObject &valobj);

""", ""),
    ("""// A 32-bit target has a single tag bit and therefore only one small class,
// NSSmallInt - libobjc2 indexes SmallObjectClasses[0] there (class.h). The
// other layouts need more bits than a 32-bit pointer has and cannot occur, so
// only the integer decoder is parameterized; the rest are 64-bit by
// construction. GNUstepTaggedPointerVendor derives the same widths from the
// process, and these must agree with it.
""", """// A 32-bit target has a single tag bit and therefore only one small class,
// NSSmallInt - libobjc2 indexes SmallObjectClasses[0] there (class.h). The
// other layouts need more bits than a 32-bit pointer has and cannot occur.
// GNUstepTaggedPointerVendor derives the same widths from the process, and
// these must agree with it.
"""),
    ("""/// NSSmallInt stores an arithmetically shifted integer (Source/NSNumber.m).
int64_t GNUstepDecodeSmallInt(uint64_t ptr, uint32_t pointer_size);
/// NSSmallExtendedDouble / NSSmallRepeatingDouble / NSSmallFloat store a
/// double whose low mantissa bits were displaced by the tag
/// (unboxSmallExtendedDouble / unboxSmallRepeatingDouble in Source/NSNumber.m).
double GNUstepDecodeSmallExtendedDouble(uint64_t ptr);
double GNUstepDecodeSmallRepeatingDouble(uint64_t ptr);
/// GSSmallDate stores a compressed NSTimeInterval since the 2001 reference
/// date (decompressTimeInterval in Source/NSDate.m).
double GNUstepDecodeSmallDate(uint64_t ptr);

/// Renders \\p seconds_since_2001 as `YYYY-MM-DD hh:mm:ss UTC` in the
/// proleptic Gregorian calendar, as the Apple NSDate summary does. It does not
/// use the host's gmtime, which on Windows rejects anything before 1970 and so
/// cannot print -[NSDate distantPast]. Returns nullopt for a value that is not
/// a date between years 1 and 9999.
std::optional<std::string> GNUstepFormatDate(double seconds_since_2001);
""", ""),
    ("""bool GNUstepNSNumberSummaryProvider(ValueObject &valobj, Stream &stream,
                                    const TypeSummaryOptions &options);
bool GNUstepNSDateSummaryProvider(ValueObject &valobj, Stream &stream,
                                  const TypeSummaryOptions &options);
bool GNUstepNSDataSummaryProvider(ValueObject &valobj, Stream &stream,
                                  const TypeSummaryOptions &options);
bool GNUstepNSNullSummaryProvider(ValueObject &valobj, Stream &stream,
                                  const TypeSummaryOptions &options);
""", ""),
])

# GNUstepFormatters.cpp
cpp = L / "GNUstepFormatters.cpp"
s = cpp.read_text()


def cut(s, start, end, keep_end=True):
    i = s.index(start)
    j = s.index(end, i)
    assert s.count(start) == 1
    return s[:i] + (s[j:] if keep_end else s[j + len(end):])


# Small-number and date decoders: everything from GNUstepDecodeSmallInt to the
# end of GNUstepFormatDate, then the small providers section.
s = cut(s, "int64_t lldb_private::formatters::GNUstepDecodeSmallInt(",
        "template <bool is_sel_ptr>")
s = cut(s, """std::optional<double>
lldb_private::formatters::GNUstepGetFloatValue(""", "// --- Small object decoding")
s = cut(s, """  // Numbers (Source/NSNumber.m).""", """  // Not covered: NSURL.""")
cpp.write_text(s)
edit(cpp, [
    ('#include "Cocoa.h"\n', ""),
    ('#include "lldb/Target/Language.h"\n', ""),
    ('#include "lldb/Target/Target.h"\n', ""),
    ('#include "lldb/Utility/Status.h"\n', ""),
    ('#include "lldb/Utility/StreamString.h"\n', ""),
    ('#include "llvm/ADT/APFloat.h"\n', ""),
    ('#include "llvm/Support/FormatVariadic.h"\n', ""),
    ("\n#include <cmath>\n#include <cstring>\n", ""),
])

# API test: strings, the custom object (without the number), stepping, po.
t = Path("lldb/test/API/lang/objc-gnustep/data-formatters/TestGNUstepDataFormatters.py")
ts = t.read_text()
ts = cut(ts, """    @skipIf(debug_info=["pdb"])  # CodeView cannot describe Objective-C
    def test_numbers(self):""", """    @skipIf(debug_info=["pdb"])  # CodeView cannot describe Objective-C
    def test_others(self):""")
t.write_text(ts)
edit(t, [
    ('''    def test_others(self):
        """NSData, NSDate, NSNull, nil and a custom object."""
        self.stop_at_end()
        self.expect("frame variable -d run-target data", substrs=["12 bytes"])
        self.expect(
            "frame variable -d run-target epoch", substrs=["2001-01-01 00:00:0"]
        )
        self.expect(
            "frame variable -d run-target someDate", substrs=["2023-11-14 22:13:20 UTC"]
        )
        self.expect("frame variable -d run-target null", substrs=["<null>"])
        self.expect("frame variable -d run-target nilObject", substrs=["nil"])''',
     '''    def test_others(self):
        """nil and a custom object."""
        self.stop_at_end()
        self.expect("frame variable -d run-target nilObject", substrs=["nil"])'''),
    ('''            substrs=[
                "owner = ",
                '@"Jane"',
                "balance = ",
                "(double)1234.5",
            ],''', '''            substrs=[
                "owner = ",
                '@"Jane"',
            ],'''),
    ('''        self.assertEqual(greeting.GetSummary(), '@"Hi"')
        number = frame.FindVariable("taggedInt").GetDynamicValue(
            lldb.eDynamicCanRunTarget
        )
        self.assertEqual(number.GetSummary(), "(long)123456")
''', '''        self.assertEqual(greeting.GetSummary(), '@"Hi"')
'''),
])

# Unit test: the tiny-string decoder and the tag mask.
u = Path("lldb/unittests/Language/ObjC/GNUstepFormattersTest.cpp")
us = u.read_text()
us = cut(us, "TEST(GNUstepFormattersTest, SmallIntIsArithmeticallyShifted)", "\x00", keep_end=False) if False else us
i = us.index("TEST(GNUstepFormattersTest, SmallIntIsArithmeticallyShifted)")
us = us[:i].rstrip("\n") + "\n"
u.write_text(us)
edit(u, [
    ("""TEST(GNUstepFormattersTest, SmallObjectLayoutFollowsThePointerSize) {
  // libobjc2 gives a 32-bit target a single tag bit, so NSSmallInt is the only
  // small class it can express and the payload is shifted by one rather than
  // three (class.h; GNUstepTaggedPointerVendor derives the same widths from
  // the process and the two must agree).
  EXPECT_EQ(GNUstepSmallObjectMask(8), 7u);
  EXPECT_EQ(GNUstepSmallObjectMask(4), 1u);

  // Same value, boxed for each data model.
  EXPECT_EQ(GNUstepDecodeSmallInt((42ULL << 3) | 1, /*pointer_size=*/8), 42);
  EXPECT_EQ(GNUstepDecodeSmallInt((42ULL << 1) | 1, /*pointer_size=*/4), 42);

  // Negative payloads must sign-extend from the target's pointer width, not
  // from 64 bits - a 32-bit -1 is 0xFFFFFFFF, which is positive if widened.
  EXPECT_EQ(GNUstepDecodeSmallInt(0xFFFFFFFFULL, /*pointer_size=*/4), -1);
  // -5 boxed for each data model, decoded back.
  EXPECT_EQ(GNUstepDecodeSmallInt((static_cast<uint64_t>(-5LL) << 3) | 1,
                                  /*pointer_size=*/8),
            -5);
  EXPECT_EQ(GNUstepDecodeSmallInt(
                static_cast<uint32_t>(static_cast<uint64_t>(-5LL) << 1) | 1,
                /*pointer_size=*/4),
            -5);

""", """TEST(GNUstepFormattersTest, SmallObjectLayoutFollowsThePointerSize) {
  // libobjc2 gives a 32-bit target a single tag bit, so NSSmallInt is the only
  // small class it can express (class.h; GNUstepTaggedPointerVendor derives
  // the same widths from the process and the two must agree).
  EXPECT_EQ(GNUstepSmallObjectMask(8), 7u);
  EXPECT_EQ(GNUstepSmallObjectMask(4), 1u);

"""),
    ("#include <cmath>\n#include <cstring>\n\n", ""),
])
print("15a tree prepared")
