# Lets an uninstrumented Python load ASan-instrumented extension modules
# (liblldb) without handing the ASan runtime to the processes it starts.
# The runtime must be preloaded into each Python process, but a statically
# linked ASan executable (lldb-server, clang) dies if it is preloaded into
# it too. So every Python process gets it, and nothing else does.
import os, sys
_rt = os.environ.get("ASAN_PY_RUNTIME")
if _rt:
    if os.environ.get("LD_PRELOAD") == _rt:
        del os.environ["LD_PRELOAD"]
    elif (sys.orig_argv  # empty in Python embedded in lldb, already sanitized
          and "libclang_rt.asan" not in open("/proc/self/maps").read()):
        env = dict(os.environ, LD_PRELOAD=_rt)
        os.execve(sys.executable, sys.orig_argv, env)
