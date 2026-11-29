#!/usr/bin/env python3
"""Write seed corpora for lldb-gnustep-encoding-fuzzer and -parsers-fuzzer.

usage: make_seeds.py <encodings.txt> <unit-test.cpp> <out-dir>
  encodings.txt  the output of dump_encodings.m ("ivar <enc>" / "method <enc>")
  unit-test.cpp  GNUstepObjCTypeEncodingParserTest.cpp, whose Realize/SizeOf
                 string literals are added to the encoding seeds
Creates <out-dir>/enc-seeds and <out-dir>/parsers-seeds.
"""
import os
import re
import struct
import sys

enc_file, unit_file, out = sys.argv[1:4]
for d in ("enc-seeds", "parsers-seeds"):
    os.makedirs(os.path.join(out, d), exist_ok=True)


def write(d, name, data):
    with open(os.path.join(out, d, name), "wb") as f:
        f.write(data)


lines = sorted(set(open(enc_file).read().splitlines()))
ivars = [l[5:] for l in lines if l.startswith("ivar ")]
methods = [l[7:] for l in lines if l.startswith("method ")]
unit = set()
for m in re.finditer(r'(?:Realize|SizeOf)\(\s*"((?:[^"\\]|\\.)*)"', open(unit_file).read()):
    unit.add(bytes(m.group(1), "utf-8").decode("unicode_escape"))

# Encoding fuzzer: byte 0 is the data model (low 3 bits), bit 7 for_expression.
for i, e in enumerate(sorted(set(ivars) | unit)):
    for sel in (0x00, 0x82, 0x83):
        write("enc-seeds", f"e{i:04d}-{sel:02x}", bytes([sel]) + e.encode())
for i, e in enumerate(methods):
    write("enc-seeds", f"m{i:04d}", bytes([0x01]) + e.encode())
    # Parsers fuzzer, selector 0: the method type splitter.
    write("parsers-seeds", f"split{i:04d}", bytes([0]) + e.encode())

# Selector 1: ivar offset symbols.
for i, s in enumerate(["__objc_ivar_offset_Holder.value.i",
                       '__objc_ivar_offset_Widget.field.@"NSString"',
                       "__objc_ivar_offset_A.b.{S=ii}",
                       "__objc_ivar_offset_value_Holder.value"]):
    write("parsers-seeds", f"sym{i}", bytes([1]) + s.encode())
# Selector 2: tagged pointers, 8-byte and (bit 7) 4-byte targets.
for i, ptr in enumerate([0x1, 0x3, 0x4, 0x5, 0x8000000000000001,
                         0x41424344454647F4, 0x3FFFFFFFF6]):
    for sel in (2, 0x82):
        write("parsers-seeds", f"tag{i}-{sel:02x}", bytes([sel]) + struct.pack("<Q", ptr))
# Selector 3: dates, then a GSIMap bucket layout.
for i, d in enumerate([0.0, -63113904000.0, 252423993600.0, 1e300, float("nan"), -1.5]):
    write("parsers-seeds", f"date{i}", bytes([3]) + struct.pack("<d", d) + struct.pack("<QQ", 16, 8))
