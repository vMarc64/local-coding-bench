"""Run a command with a time limit and kill everything it started."""
import os
import signal
import subprocess
import sys
import time

WINDOWS = sys.platform == "win32"

if WINDOWS:
    import ctypes
    from ctypes import wintypes as W

    K = ctypes.WinDLL("kernel32", use_last_error=True)
    K.CreateJobObjectW.restype = W.HANDLE
    K.CreateJobObjectW.argtypes = [ctypes.c_void_p, W.LPCWSTR]
    K.SetInformationJobObject.argtypes = [W.HANDLE, ctypes.c_int, ctypes.c_void_p, W.DWORD]
    K.AssignProcessToJobObject.argtypes = [W.HANDLE, W.HANDLE]
    K.CloseHandle.argtypes = [W.HANDLE]
    K.TerminateJobObject.argtypes = [W.HANDLE, W.UINT]

    class BasicLimits(ctypes.Structure):
        _fields_ = [("process_time", ctypes.c_longlong), ("job_time", ctypes.c_longlong), ("flags", W.DWORD),
                    ("min_ws", ctypes.c_size_t), ("max_ws", ctypes.c_size_t), ("active", W.DWORD),
                    ("affinity", ctypes.c_size_t), ("priority", W.DWORD), ("scheduling", W.DWORD)]

    class ExtendedLimits(ctypes.Structure):
        _fields_ = [("basic", BasicLimits), ("io", ctypes.c_ulonglong * 6), ("process_memory", ctypes.c_size_t),
                    ("job_memory", ctypes.c_size_t), ("peak_process", ctypes.c_size_t),
                    ("peak_job", ctypes.c_size_t)]


def _job():
    """A job object which kills every process in it when closed."""
    job = K.CreateJobObjectW(None, None)
    limits = ExtendedLimits()
    limits.basic.flags = 0x2000  # KILL_ON_JOB_CLOSE
    if not job or not K.SetInformationJobObject(job, 9, ctypes.byref(limits), ctypes.sizeof(limits)):
        raise ctypes.WinError(ctypes.get_last_error())
    return job


def _kill_group(p):
    try:
        os.killpg(p.pid, signal.SIGKILL)
    except ProcessLookupError:
        pass


def run(command, cwd, env, stdout_path, limit_s, watch=None):
    """Return (exit code or "timeout", seconds). `watch` (see netwatch.py) may end the run at any time."""
    started = time.monotonic()
    with open(stdout_path, "wb") as out, open(str(stdout_path) + ".stderr", "wb") as err:
        options = {"creationflags": subprocess.CREATE_NO_WINDOW} if WINDOWS else {"start_new_session": True}
        job = _job() if WINDOWS else None
        p = subprocess.Popen(command, cwd=cwd, env=env, stdin=subprocess.DEVNULL, stdout=out, stderr=err, **options)
        try:
            if job and not K.AssignProcessToJobObject(job, int(p._handle)):
                raise ctypes.WinError(ctypes.get_last_error())
            if watch:
                watch.start(job, (lambda: K.TerminateJobObject(job, 1)) if job else (lambda: _kill_group(p)))
            try:
                code = p.wait(timeout=limit_s)
            except subprocess.TimeoutExpired:
                code = "timeout"
        finally:
            if watch:
                watch.stop()
            if job:
                K.CloseHandle(job)
            else:
                _kill_group(p)
            p.wait(timeout=30)
    return code, round(time.monotonic() - started, 1)
