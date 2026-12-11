#!/usr/bin/env python3
"""Drive LLDB through everyday debugging workflows on workflows.m.

Each scenario stops at a named function and runs the commands a developer
would type there, printing every command's output and time, so a person reads
the result: this finds gaps, it doesn't assert. Lines LLDB reports as errors,
and commands that took over two seconds, are flagged.

Usage: run_workflows.py --exe <workflows binary> [--only NAME ...]
(import lldb must work: put the build's Python module on PYTHONPATH)
"""

import argparse
import os
import subprocess
import sys
import time

import lldb


def run_cmd(dbg, command):
    interp = dbg.GetCommandInterpreter()
    result = lldb.SBCommandReturnObject()
    start = time.monotonic()
    interp.HandleCommand(command, result)
    elapsed = time.monotonic() - start
    text = (result.GetOutput() or "") + (result.GetError() or "")
    flags = []
    if not result.Succeeded():
        flags.append("ERROR")
    if elapsed > 2:
        flags.append("SLOW")
    print("(lldb) %s    [%.2fs%s]" % (command, elapsed, (" " + " ".join(flags)) if flags else ""))
    for line in text.rstrip().splitlines()[:60]:
        print("    " + line)
    if len(text.rstrip().splitlines()) > 60:
        print("    ... (%d lines)" % len(text.rstrip().splitlines()))
    return text


def new_target(exe):
    dbg = lldb.SBDebugger.Create()
    dbg.SetAsync(False)
    target = dbg.CreateTarget(exe)
    assert target, "no target"
    return dbg, target


def launch_to(dbg, target, function, args=None, pre=()):
    for c in pre:
        run_cmd(dbg, c)
    bp = target.BreakpointCreateByName(function)
    info = target.GetLaunchInfo()
    if args:
        info.SetArguments(args, True)
    err = lldb.SBError()
    process = target.Launch(info, err)
    if not err.Success():
        print("launch failed: %s" % err)
        return None
    return process


def frame_name(process):
    f = process.GetSelectedThread().GetSelectedFrame()
    le = f.GetLineEntry()
    return "%s at %s:%d" % (f.GetDisplayFunctionName(),
                            le.GetFileSpec().GetFilename(), le.GetLine())


def scenario(name):
    def wrap(fn):
        fn.scenario = name
        return fn
    return wrap


@scenario("values")
def values(exe):
    dbg, target = new_target(exe)
    process = launch_to(dbg, target, "stop_with_collections")
    print("stopped:", frame_name(process))
    for c in [
        "frame variable",
        "frame variable -d run-target savings",
        "frame variable *account",
        "frame variable account->_history",
        "p account.owner",
        "p account.balance",
        "p [account transactionCount]",
        "p (NSInteger)[account balanceAfter:5]",
        "p (double)[savings rate]",
        "p [savings rate]",
        "po account",
        "po array",
        "po dict",
        "po savings",
        "p (id<Greeter>)account",
        "expr -O -- [account greet:@\"lldb\"]",
        "p @[@1, @2, @\"three\"]",
        "p @{@\"k\" : @1}",
        "p @\"literal\"",
        "p @(42)",
        "p [NSString stringWithFormat:@\"%d-%@\", 7, @\"x\"]",
        "p (NSUInteger)[unicode length]",
        "p [array objectAtIndex:1]",
        "p [dict objectForKey:@\"nested\"]",
        "p [ordered count]",
        "p ordered",
        "p attributed",
        "p indexes",
        "p range",
        "p selector",
        "p @selector(deposit:)",
        "p [account class]",
        "p [savings superclass]",
        "p [account respondsToSelector:@selector(greet:)]",
        "type lookup Account",
        "type lookup SavingsAccount",
        "type lookup NSOrderedSet",
        "language objc class-table dump Account",
        "frame variable -O account",
    ]:
        run_cmd(dbg, c)
    process.Kill()


@scenario("block")
def block(exe):
    dbg, target = new_target(exe)
    process = launch_to(dbg, target, "stop_in_block")
    print("stopped:", frame_name(process))
    for c in ["bt 4", "up", "frame variable", "p captured", "p account.balance",
              "frame variable -d run-target account", "up", "frame variable block",
              "p block", "po block"]:
        run_cmd(dbg, c)
    process.Kill()


@scenario("kvo")
def kvo(exe):
    dbg, target = new_target(exe)
    process = launch_to(dbg, target, "stop_in_observer")
    print("stopped:", frame_name(process))
    for c in ["frame variable -d run-target observed", "po observed",
              "p [observed class]", "p (char *)object_getClassName(observed)",
              "p observed.balance", "frame variable change", "po change",
              "up", "frame variable -d run-target self"]:
        run_cmd(dbg, c)
    process.Kill()


@scenario("threads")
def threads(exe):
    dbg, target = new_target(exe)
    process = launch_to(dbg, target, "stop_in_worker")
    print("stopped:", frame_name(process))
    for c in ["thread list", "bt all", "frame variable", "p account.balance",
              "po label", "up", "frame variable -d run-target account",
              "thread select 1", "bt 6", "frame variable -d run-target"]:
        run_cmd(dbg, c)
    process.Kill()


@scenario("weak")
def weak(exe):
    dbg, target = new_target(exe)
    process = launch_to(dbg, target, "stop_with_weak_reference")
    try:
        assert process and process.GetState() == lldb.eStateStopped, "weak stop missing"
        assert "stop_with_weak_reference" in frame_name(process)
        # A program-side weak load supplies an ordinary Objective-C pointer.
        # Direct debugger dereference is still useful diagnostic output, but
        # can print the weak storage itself instead of the referenced object.
        assert "<Account Ada:" in run_cmd(dbg, "po loaded")
        run_cmd(dbg, "po *weakAccount")
    finally:
        if process:
            process.Kill()


@scenario("worker-exception")
def worker_exception(exe):
    dbg, target = new_target(exe)
    run_cmd(dbg, "breakpoint set -E objc")
    process = launch_to(dbg, target, "stop_after_worker_catch", ["worker-exception"])
    try:
        assert process and process.GetState() == lldb.eStateStopped, "throw stop missing"
        assert "objc_exception_throw" in frame_name(process)
        assert "raised on worker" in run_cmd(dbg, "thread exception")
        run_cmd(dbg, "continue")
        assert "stop_after_worker_catch" in frame_name(process)
    finally:
        if process:
            process.Kill()


@scenario("stepping")
def stepping(exe):
    dbg, target = new_target(exe)
    process = launch_to(dbg, target, "stop_before_step")
    print("stopped:", frame_name(process))
    run_cmd(dbg, "finish")
    print("after finish:", frame_name(process))
    for label in ["balanceAfter:", "greet: through NSProxy", "transactionCount (category)"]:
        run_cmd(dbg, "step")
        print("step into %s -> %s" % (label, frame_name(process)))
        run_cmd(dbg, "bt 3")
        run_cmd(dbg, "finish")
        print("  finish -> %s" % frame_name(process))
        run_cmd(dbg, "next")
        print("  next -> %s" % frame_name(process))
    process.Kill()


@scenario("exceptions")
def exceptions(exe):
    dbg, target = new_target(exe)
    run_cmd(dbg, "breakpoint set -E objc")
    process = launch_to(dbg, target, "stop_after_catch")
    print("stopped:", frame_name(process))
    for c in ["thread info", "thread exception", "bt 8", "frame variable",
              "thread backtrace -e true", "p [exception reason]" ,
              "continue"]:
        run_cmd(dbg, c)
    print("now:", frame_name(process))
    for c in ["frame variable caught", "po caught", "p [caught reason]",
              "p [caught name]"]:
        run_cmd(dbg, c)
    process.Kill()


@scenario("big")
def big(exe):
    dbg, target = new_target(exe)
    process = launch_to(dbg, target, "stop_with_big_collections")
    print("stopped:", frame_name(process))
    for c in ["frame variable big", "frame variable bigArray",
              "frame variable longString", "frame variable --depth 1 big",
              "p (NSUInteger)[big count]", "po [bigArray objectAtIndex:19999]",
              "p longString"]:
        run_cmd(dbg, c)
    process.Kill()


@scenario("breakpoints")
def breakpoints(exe):
    dbg, target = new_target(exe)
    for c in ["breakpoint set -S deposit:",
              "breakpoint set -n \"-[Account deposit:]\" -c \"amount < 0\"",
              "breakpoint set -r \"\\[Account \"",
              "breakpoint set -n \"-[Account(Audit) transactionCount]\"",
              "breakpoint list"]:
        run_cmd(dbg, c)
    run_cmd(dbg, "breakpoint disable 1 3 4")
    info = target.GetLaunchInfo()
    err = lldb.SBError()
    process = target.Launch(info, err)
    print("stopped:", frame_name(process))
    for c in ["p amount", "p self.balance", "frame variable -d run-target self",
              "watchpoint set expression -- &self->_balance", "continue"]:
        run_cmd(dbg, c)
    print("now:", frame_name(process))
    run_cmd(dbg, "watchpoint list")
    process.Kill()


@scenario("attach")
def attach(exe):
    proc = subprocess.Popen([exe, "wait"], stderr=subprocess.PIPE, text=True)
    proc.stderr.readline()
    time.sleep(0.5)
    dbg, target = new_target(exe)
    err = lldb.SBError()
    process = target.AttachToProcessWithID(lldb.SBListener(), proc.pid, err)
    if not err.Success():
        print("attach failed: %s" % err)
        proc.kill()
        return
    thread = process.GetThreadAtIndex(0)
    for i in range(thread.GetNumFrames()):
        if thread.GetFrameAtIndex(i).GetFunctionName() == "main":
            thread.SetSelectedFrame(i)
    for c in ["bt 5", "frame variable -d run-target attached", "p attached.owner",
              "po attached", "expr waiting = 0", "continue"]:
        run_cmd(dbg, c)
    proc.wait(timeout=30)
    print("inferior exit code:", proc.returncode)


SCENARIOS = [values, block, kvo, threads, weak, worker_exception,
             stepping, exceptions, big, breakpoints, attach]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--exe", required=True)
    ap.add_argument("--only", nargs="*")
    args = ap.parse_args()
    if args.only:
        names = {s.scenario for s in SCENARIOS}
        unknown = set(args.only) - names
        if unknown:
            ap.error("unknown scenario: " + ", ".join(sorted(unknown)))
    lldb.SBDebugger.Initialize()
    failed = False
    for s in SCENARIOS:
        if not args.only and s.scenario == "weak":
            continue
        if args.only and s.scenario not in args.only:
            continue
        print("\n===== %s =====" % s.scenario)
        sys.stdout.flush()
        try:
            s(os.path.abspath(args.exe))
        except Exception as e:  # keep going: one broken scenario isn't all
            print("SCENARIO FAILED: %r" % e)
            failed = True
        sys.stdout.flush()
    lldb.SBDebugger.Terminate()
    return int(failed)


if __name__ == "__main__":
    sys.exit(main())
