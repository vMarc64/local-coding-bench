"""What a campaign ran on: collected where it can be, completed by `--meta`, "unknown" otherwise.

Never a machine name, a user name or a path: model files are recorded by file name only.
"""
import hashlib
import platform
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def merge(base, extra):
    """Deep merge: `extra` wins."""
    for key, value in (extra or {}).items():
        if isinstance(value, dict) and isinstance(base.get(key), dict):
            merge(base[key], value)
        else:
            base[key] = value
    return base


def bench_commit():
    def git(*args):
        return subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True).stdout.strip()

    commit = git("rev-parse", "--short=12", "HEAD")
    if not commit:
        return "unknown"
    changed = git("status", "--porcelain", "--", ".", ":(exclude)results", ":(exclude)RESULTS.md",
                  ":(exclude)README.md")
    return commit + (" (modified)" if changed else "")


def hardware():
    found = {"os": f"{platform.system()} {platform.release()} ({platform.version()})"}
    if sys.platform == "win32":
        import winreg

        try:
            with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE,
                                r"HARDWARE\DESCRIPTION\System\CentralProcessor\0") as key:
                found["cpu"] = winreg.QueryValueEx(key, "ProcessorNameString")[0].strip()
        except OSError:
            pass
        query = ("Get-CimInstance Win32_VideoController | ForEach-Object { $_.Name + ' | driver ' + "
                 "$_.DriverVersion }")
        try:
            out = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", query],
                                 capture_output=True, text=True, timeout=30,
                                 creationflags=subprocess.CREATE_NO_WINDOW).stdout.split("\n")
            found["gpu"] = "; ".join(l.strip() for l in out if l.strip()) or "unknown"
        except (OSError, subprocess.TimeoutExpired):
            pass
    elif Path("/proc/cpuinfo").exists():
        match = re.search(r"model name\s*:\s*(.+)", Path("/proc/cpuinfo").read_text())
        if match:
            found["cpu"] = match[1]
    return found


def server_settings(props):
    """llama.cpp /props: the sampling defaults the server applies (the bench sends none)."""
    generation = props.get("default_generation_settings", {})
    params = generation.get("params", generation)
    found = {}
    for key in ("temperature", "top_p", "top_k", "min_p", "seed"):
        if key in params:
            value = params[key]
            found[key] = round(value, 4) if isinstance(value, float) else value
    return found


def model_files(props):
    """The model file(s) llama.cpp has loaded, by name, when they are on this machine."""
    path = Path(props.get("model_path") or "")
    if not path.name or not path.is_file():
        return [], []
    parts = re.sub(r"-\d{5}-of-(\d{5})\.gguf$", r"-*-of-\1.gguf", path.name)
    paths = sorted(path.parent.glob(parts)) if "*" in parts else [path]
    return [{"file": p.name, "size": p.stat().st_size, "sha256": "unknown"} for p in paths], paths


def sha256(path):
    digest = hashlib.sha256()
    with open(path, "rb") as f:
        while block := f.read(8 << 20):
            digest.update(block)
    return digest.hexdigest()
