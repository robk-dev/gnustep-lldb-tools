#!/usr/bin/env python3
"""Write seed inputs for lldb-gnustep-class-fuzzer.

Each seed is one well-formed libobjc2 class (with metaclass, superclass, an
ivar list and a chain of two method lists) laid out for one data model, in
the fuzzer's input format: byte 0 is the model, bytes 1-2 the class offset,
then the memory, mapped at 0x100000.

usage: class_seeds.py <output-dir>
"""
import os
import struct
import sys

BASE = 0x100000
SIZE = 0x2000
# (model index in the fuzzer, pointer size, long size, big-endian)
MODELS = [(0, 8, 8, False), (1, 8, 4, False), (2, 4, 4, False), (3, 4, 4, True)]
META, RESOLVED = 1 << 0, 1 << 9


def align(value, alignment):
    return (value + alignment - 1) & ~(alignment - 1)


def seed(model, p, l, big, variant):
    mem = bytearray(SIZE)
    order = ">" if big else "<"

    def put(addr, value, size):
        fmt = {1: "B", 4: "I", 8: "Q"}[size]
        struct.pack_into(order + fmt, mem, addr - BASE, value & ((1 << (8 * size)) - 1))

    def cstr(addr, text):
        data = text.encode() + b"\0"
        mem[addr - BASE : addr - BASE + len(data)] = data

    info_off, size_off = 3 * p + l, 3 * p + 2 * l
    ivars_off = align(3 * p + 3 * l, p)
    methods_off = ivars_off + p

    def objc_class(addr, isa, superclass, name, info, instance_size, ivars=0, methods=0):
        put(addr, isa, p)
        put(addr + p, superclass, p)
        put(addr + 2 * p, name, p)
        put(addr + info_off, info, l)
        put(addr + size_off, instance_size, l)
        put(addr + ivars_off, ivars, p)
        put(addr + methods_off, methods, p)

    cls, meta, sup, supmeta = BASE + 0x100, BASE + 0x200, BASE + 0x300, BASE + 0x380
    name, supname = BASE + 0x400, BASE + 0x480
    ivar_list, ivar_names, ivar_offsets = BASE + 0x600, BASE + 0x700, BASE + 0x800
    mlist1, mlist2, mtypes = BASE + 0x900, BASE + 0xA00, BASE + 0xB00

    cstr(name, "Widget")
    cstr(supname, "Base")

    # objc_ivar_list { int count; size_t size; objc_ivar ivars[]; }
    ivars = [("_count", "i", 0, 4), ("_name", '@"NSString"', p, p),
             ("_flags", "{Flags=b1b3b4}", 2 * p, 4)]
    stride = 3 * p + 8
    put(ivar_list, len(ivars), 4)
    put(ivar_list + align(4, p), stride, p)
    header = align(4, p) + p
    for i, (iname, itype, ioff, isize) in enumerate(ivars):
        entry = ivar_list + header + i * stride
        n = ivar_names + i * 0x40
        cstr(n, iname)
        cstr(n + 0x20, itype)
        put(ivar_offsets + 4 * i, ioff, 4)
        put(entry, n, p)
        put(entry + p, n + 0x20, p)
        put(entry + 2 * p, ivar_offsets + 4 * i, p)
        put(entry + 3 * p, isize, 4)

    # objc_method_list { next; int count; size_t size; objc_method methods[]; }
    def method_list(addr, nxt, methods):
        put(addr, nxt, p)
        put(addr + p, len(methods), 4)
        size_offset = align(p + 4, p)
        put(addr + size_offset, 3 * p, p)
        for i, (sel, types) in enumerate(methods):
            entry = addr + size_offset + p + i * 3 * p
            put(entry, 0x400000 + i, p)  # imp
            put(entry + p, sel, p)
            put(entry + 2 * p, types, p)

    cstr(mtypes, "v16@0:8")
    cstr(mtypes + 0x20, "i24@0:8@\"NSString\"16")
    method_list(mlist1, mlist2, [(BASE + 0xC00, mtypes)])
    method_list(mlist2, 0, [(BASE + 0xC10, mtypes + 0x20), (BASE + 0xC20, mtypes)])

    instance_size = 3 * p + 4 if variant == 0 else -(3 * p)
    objc_class(cls, meta, sup, name, RESOLVED, instance_size, ivar_list, mlist1)
    objc_class(meta, meta, supmeta, name, META | RESOLVED, 0)
    objc_class(sup, supmeta, 0, supname, RESOLVED, p)
    objc_class(supmeta, supmeta, 0, supname, META | RESOLVED, 0)
    if variant == 2:  # a superclass chain that loops back on itself
        put(sup + p, cls, p)
    offset = cls - BASE
    return bytes([model, offset & 0xFF, offset >> 8]) + bytes(mem)


def main():
    out = sys.argv[1]
    os.makedirs(out, exist_ok=True)
    for model, p, l, big in MODELS:
        for variant in range(3):
            path = os.path.join(out, f"class-m{model}-v{variant}")
            with open(path, "wb") as f:
                f.write(seed(model, p, l, big, variant))


if __name__ == "__main__":
    main()
