#!/usr/bin/env python3
"""Mutate an ELF core file and run LLDB on each mutant.

The mutations only touch the core's writable PT_LOAD segments: the heap,
stacks and data, which is where Objective-C objects and runtime metadata live.
Each mutant gets a few of:
  - bit flips;
  - a pointer-sized word swapped with another that looks like a pointer;
  - a word set to an interesting value (0, all ones, 1 << 40, a nearby
    address).
LLDB runs on each mutant under a timeout. A hang, or a crash or sanitizer
report, is kept (the mutant is saved) and grouped by the top of its stack.

usage: core_mutate.py --lldb <lldb> --exe <exe> --core <core> --out <dir>
                      [--count N] [--seed S] [--jobs J] [--timeout T]
"""
import argparse
import collections
import concurrent.futures
import os
import random
import re
import shutil
import struct
import subprocess
import sys

PT_LOAD, PF_W = 1, 2
BAD = re.compile(r"ERROR: AddressSanitizer|runtime error:|LLVM ERROR|"
                 r"PLEASE submit a bug report|Assertion .* failed")
FRAME = re.compile(r"#\d+ 0x[0-9a-f]+ in (\S+)")


def writable_segments(core):
    with open(core, "rb") as f:
        ident = f.read(64)
    assert ident[:4] == b"\x7fELF" and ident[4] == 2, "a 64-bit ELF core"
    order = "<" if ident[5] == 1 else ">"
    phoff, = struct.unpack_from(order + "Q", ident, 32)
    phentsize, phnum = struct.unpack_from(order + "HH", ident, 54)
    segments = []
    with open(core, "rb") as f:
        for i in range(phnum):
            f.seek(phoff + i * phentsize)
            p_type, p_flags, p_offset, p_vaddr, _, p_filesz = struct.unpack(
                order + "IIQQQQ", f.read(40))
            if p_type == PT_LOAD and p_flags & PF_W and p_filesz >= 16:
                segments.append((p_offset, p_vaddr, p_filesz))
    return order, segments


def mutate(data, order, segments, rng):
    lo = min(v for _, v, _ in segments)
    hi = max(v + n for _, v, n in segments)

    def word_offsets():
        off, vaddr, size = rng.choice(segments)
        return off + rng.randrange(0, size - 8) // 8 * 8

    def looks_like_pointer(value):
        return lo <= value < hi and value % 8 == 0

    for _ in range(rng.randint(1, 4)):
        kind = rng.random()
        at = word_offsets()
        if kind < 0.4:
            bit = rng.randrange(64)
            data[at + bit // 8] ^= 1 << (bit % 8)
        elif kind < 0.7:
            for _ in range(64):
                other = word_offsets()
                a, = struct.unpack_from(order + "Q", data, at)
                b, = struct.unpack_from(order + "Q", data, other)
                if looks_like_pointer(a) and looks_like_pointer(b):
                    struct.pack_into(order + "Q", data, at, b)
                    struct.pack_into(order + "Q", data, other, a)
                    break
                at = word_offsets()
        else:
            value, = struct.unpack_from(order + "Q", data, at)
            choice = rng.choice([0, 2**64 - 1, 1 << 40, 0x7FFFFFFF, 0xFFFFFFFF,
                                 (value + 8) % 2**64, (value - 8) % 2**64])
            struct.pack_into(order + "Q", data, at, choice)


def run(args, index, data):
    path = os.path.join(args.out, "work", f"core.{index}")
    with open(path, "wb") as f:
        f.write(data)
    cmd = [args.lldb, "--no-lldbinit", "-b", "-c", path, args.exe,
           "-o", "thread backtrace all", "-o", "frame variable -P 3",
           "-o", "frame variable -d run-target -P 2",
           "-o", "language objc class-table dump"]
    env = dict(os.environ, ASAN_OPTIONS="detect_leaks=0",
               UBSAN_OPTIONS="print_stacktrace=1:halt_on_error=1")
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True,
                              errors="replace", timeout=args.timeout, env=env)
        output, verdict = proc.stdout + proc.stderr, None
        if BAD.search(output) or proc.returncode < 0 or proc.returncode >= 128:
            verdict = "crash"
    except subprocess.TimeoutExpired as e:
        # On a timeout these are bytes, even with text=True.
        output = "".join(s.decode(errors="replace") if isinstance(s, bytes)
                         else s for s in (e.stdout or "", e.stderr or ""))
        verdict = "hang"
    if verdict:
        frames = [f for f in FRAME.findall(output)
                  if not f.startswith(("__asan", "__sanitizer", "__ubsan",
                                       "llvm::sys::", "SignalHandler"))][:3]
        key = verdict + ": " + (" <- ".join(frames) or "no stack")
        keep = os.path.join(args.out, f"{verdict}-{index}")
        shutil.move(path, keep + ".core")
        with open(keep + ".log", "w") as f:
            f.write(output)
        return key, index
    os.unlink(path)
    return None, index


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--lldb", required=True)
    parser.add_argument("--exe", required=True)
    parser.add_argument("--core", required=True)
    parser.add_argument("--out", required=True)
    parser.add_argument("--count", type=int, default=1000)
    parser.add_argument("--start", type=int, default=0,
                        help="first mutant to run; each one depends only on "
                        "--seed and its index")
    parser.add_argument("--seed", type=int, default=1)
    parser.add_argument("--jobs", type=int, default=2)
    parser.add_argument("--timeout", type=int, default=60)
    args = parser.parse_args()
    os.makedirs(os.path.join(args.out, "work"), exist_ok=True)
    order, segments = writable_segments(args.core)
    original = open(args.core, "rb").read()
    print(f"{len(segments)} writable segments, "
          f"{sum(n for _, _, n in segments) >> 20} MiB", flush=True)

    findings = collections.defaultdict(list)
    with concurrent.futures.ThreadPoolExecutor(args.jobs) as pool:
        futures = []
        for index in range(args.start, args.count):
            rng = random.Random(args.seed * 1000003 + index)
            data = bytearray(original)
            mutate(data, order, segments, rng)
            futures.append(pool.submit(run, args, index, bytes(data)))
            # Keep only a few mutants in memory at once.
            if len(futures) >= 2 * args.jobs:
                done, _ = concurrent.futures.wait(
                    futures, return_when=concurrent.futures.FIRST_COMPLETED)
                for fut in done:
                    key, i = fut.result()
                    if key:
                        findings[key].append(i)
                        print(f"mutant {i}: {key}", flush=True)
                futures = [f for f in futures if f not in done]
        for fut in futures:
            key, i = fut.result()
            if key:
                findings[key].append(i)
                print(f"mutant {i}: {key}", flush=True)
    print(f"\n{args.count - args.start} mutants, {len(findings)} distinct findings")
    for key, indices in sorted(findings.items()):
        print(f"{len(indices):5}  {key}  (e.g. mutant {indices[0]})")
    return 1 if findings else 0


if __name__ == "__main__":
    sys.exit(main())
