"""Windows launcher: join a kill-on-close job before starting any worker child.

The OS owns cleanup even if the launcher dies before its descendants. This avoids
the race in assigning a job to a child that has already started executing.
"""
import ctypes
from ctypes import wintypes
import os
import subprocess
import sys


def run(args):
    kernel = ctypes.WinDLL('kernel32', use_last_error=True)
    size_t = ctypes.c_size_t
    class BasicLimits(ctypes.Structure):
        _fields_ = [('process_time', ctypes.c_longlong), ('job_time', ctypes.c_longlong),
                    ('flags', wintypes.DWORD), ('min_working_set', size_t), ('max_working_set', size_t),
                    ('active_limit', wintypes.DWORD), ('affinity', size_t),
                    ('priority', wintypes.DWORD), ('scheduling', wintypes.DWORD)]
    class IoCounters(ctypes.Structure):
        _fields_ = [(name, ctypes.c_ulonglong) for name in
                    ('read_ops', 'write_ops', 'other_ops', 'read_bytes', 'write_bytes', 'other_bytes')]
    class ExtendedLimits(ctypes.Structure):
        _fields_ = [('basic', BasicLimits), ('io', IoCounters), ('process_memory', size_t),
                    ('job_memory', size_t), ('peak_process_memory', size_t), ('peak_job_memory', size_t)]
    kernel.CreateJobObjectW.argtypes = [ctypes.c_void_p, wintypes.LPCWSTR]
    kernel.CreateJobObjectW.restype = wintypes.HANDLE
    kernel.GetCurrentProcess.argtypes = []
    kernel.GetCurrentProcess.restype = wintypes.HANDLE
    kernel.SetInformationJobObject.argtypes = [wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p, wintypes.DWORD]
    kernel.SetInformationJobObject.restype = wintypes.BOOL
    kernel.AssignProcessToJobObject.argtypes = [wintypes.HANDLE, wintypes.HANDLE]
    kernel.AssignProcessToJobObject.restype = wintypes.BOOL
    job = kernel.CreateJobObjectW(None, None)
    if not job:
        raise ctypes.WinError(ctypes.get_last_error())
    limits = ExtendedLimits()
    limits.basic.flags = 0x00002000  # JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE; no breakaway.
    if not kernel.SetInformationJobObject(job, 9, ctypes.byref(limits), ctypes.sizeof(limits)):
        raise ctypes.WinError(ctypes.get_last_error())
    if not kernel.AssignProcessToJobObject(job, kernel.GetCurrentProcess()):
        raise ctypes.WinError(ctypes.get_last_error())
    return subprocess.run(args, check=False).returncode


if __name__ == '__main__':
    try:
        status = run(sys.argv[1:])
    except Exception as error:
        print(f'Windows worker containment failed: {error}', file=sys.stderr, flush=True)
        status = 1
    # Closing the process also closes its non-inherited job handle, killing any
    # remaining descendants. Do not close the job prematurely and kill ourselves.
    os._exit(status)
