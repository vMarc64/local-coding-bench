"""Peak GPU and system memory while something runs.

Windows: performance counters (PDH), no subprocess. Linux: amdgpu sysfs or nvidia-smi, and /proc/meminfo.
GPU "spill" is the shared (system) memory used by the GPU: it grows when a model does not fit on the card.
With --server-pid, the server's own memory is recorded too.
"""
import subprocess
import sys
import threading
from pathlib import Path

GIB = 1024 ** 3


class Sampler:
    def __init__(self, server_pid=None, every=2.0):
        self.pid, self.every = server_pid, every
        self.peaks = {}
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._loop, daemon=True)

    def __enter__(self):
        self._thread.start()
        return self

    def __exit__(self, *exc):
        self._stop.set()
        self._thread.join(timeout=10)

    def _record(self, values):
        for key, value in values.items():
            if value is not None:
                self.peaks[key] = round(max(value, self.peaks.get(key, 0)), 2)

    def _loop(self):
        try:
            read = _windows(self.pid) if sys.platform == "win32" else _linux(self.pid)
            while True:
                self._record(read())
                if self._stop.wait(self.every):
                    return
        except Exception as exc:  # memory figures are optional: never break a run
            self.peaks["error"] = f"{type(exc).__name__}"


def once(server_pid=None):
    """One reading, e.g. the idle state before the server starts."""
    s = Sampler(server_pid)
    read = _windows(server_pid) if sys.platform == "win32" else _linux(server_pid)
    s._record(read())
    return s.peaks


def _linux(pid):
    cards = sorted(Path("/sys/class/drm").glob("card*/device/mem_info_vram_used"))

    def read():
        values = {}
        if cards:
            card = max(cards, key=lambda f: int(f.read_text())).parent
            values["vram_gib"] = int((card / "mem_info_vram_used").read_text()) / GIB
            values["gpu_shared_gib"] = int((card / "mem_info_gtt_used").read_text()) / GIB
        else:
            try:
                out = subprocess.run(["nvidia-smi", "--query-gpu=memory.used", "--format=csv,noheader,nounits"],
                                     capture_output=True, text=True, timeout=10).stdout.split()
                values["vram_gib"] = sum(map(int, out)) / 1024 if out else None
            except (OSError, ValueError, subprocess.TimeoutExpired):
                pass
        mem = dict(l.split(":", 1) for l in Path("/proc/meminfo").read_text().splitlines())
        kib = lambda k: int(mem[k].split()[0])
        values["ram_used_gib"] = (kib("MemTotal") - kib("MemAvailable")) / 1024 ** 2
        if pid:
            for line in Path(f"/proc/{pid}/status").read_text().splitlines():
                if line.startswith("VmRSS:"):
                    values["server_ram_gib"] = int(line.split()[1]) / 1024 ** 2
        return values

    return read


def _windows(pid):
    import ctypes
    from ctypes import wintypes as W

    kernel, pdh = ctypes.WinDLL("kernel32"), ctypes.WinDLL("pdh")
    pointer = ctypes.c_void_p

    class Memory(ctypes.Structure):
        _fields_ = [("length", W.DWORD), ("load", W.DWORD)] + [
            (n, ctypes.c_ulonglong) for n in ("total", "free", "pf_total", "pf_free", "v_total", "v_free", "ext")]

    class Raw(ctypes.Union):
        _fields_ = [("double", ctypes.c_double), ("large", ctypes.c_longlong)]

    class Value(ctypes.Structure):
        _fields_ = [("status", W.DWORD), ("raw", Raw)]

    class Item(ctypes.Structure):
        _fields_ = [("name", W.LPWSTR), ("value", Value)]

    pdh.PdhOpenQueryW.argtypes = [W.LPCWSTR, ctypes.c_size_t, ctypes.POINTER(pointer)]
    pdh.PdhAddEnglishCounterW.argtypes = [pointer, W.LPCWSTR, ctypes.c_size_t, ctypes.POINTER(pointer)]
    pdh.PdhCollectQueryData.argtypes = [pointer]
    pdh.PdhGetFormattedCounterArrayW.argtypes = [pointer, W.DWORD, ctypes.POINTER(W.DWORD),
                                                 ctypes.POINTER(W.DWORD), pointer]
    query = pointer()
    if pdh.PdhOpenQueryW(None, 0, ctypes.byref(query)):
        raise OSError("PDH unavailable")
    paths = {"adapter": r"\GPU Adapter Memory(*)\Dedicated Usage",
             "adapter_shared": r"\GPU Adapter Memory(*)\Shared Usage",
             "process": r"\GPU Process Memory(*)\Dedicated Usage",
             "process_shared": r"\GPU Process Memory(*)\Shared Usage",
             "process_ram": r"\Process V2(llama-server*)\Working Set"}
    counters = {}
    for key, path in paths.items():
        counter = pointer()
        if not pdh.PdhAddEnglishCounterW(query, path, 0, ctypes.byref(counter)):
            counters[key] = counter

    def table(key):
        size, count = W.DWORD(), W.DWORD()
        if key not in counters:
            return {}
        pdh.PdhGetFormattedCounterArrayW(counters[key], 0x200, ctypes.byref(size), ctypes.byref(count), None)
        if not size.value:
            return {}
        buffer = ctypes.create_string_buffer(size.value)
        if pdh.PdhGetFormattedCounterArrayW(counters[key], 0x200, ctypes.byref(size), ctypes.byref(count), buffer):
            return {}
        items = ctypes.cast(buffer, ctypes.POINTER(Item))
        return {items[i].name: items[i].value.raw.double for i in range(count.value)
                if items[i].value.status in (0, 1)}

    def read():
        pdh.PdhCollectQueryData(query)
        values = {}
        memory = Memory()
        memory.length = ctypes.sizeof(memory)
        if kernel.GlobalMemoryStatusEx(ctypes.byref(memory)):
            values["ram_used_gib"] = (memory.total - memory.free) / GIB
        adapters, shared = table("adapter"), table("adapter_shared")
        if adapters:
            main = max(adapters, key=adapters.get)  # the adapter holding the most memory
            values["vram_gib"] = adapters[main] / GIB
            values["gpu_shared_gib"] = shared.get(main, 0) / GIB
        if pid:
            own = f"pid_{pid}_"
            for key, name in (("process", "server_vram_gib"), ("process_shared", "server_gpu_shared_gib")):
                found = [v for n, v in table(key).items() if n.startswith(own)]
                values[name] = sum(found) / GIB if found else None
        ram = [v for n, v in table("process_ram").items()]
        values["server_ram_gib"] = max(ram) / GIB if ram else None
        return values

    return read
