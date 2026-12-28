"""Watch what tries to leave the machine while an agent runs, and stop it at the first attempt.

Two independent eyes, neither needs administrator rights:
  - a proxy on 127.0.0.1 which refuses every request and notes it: the agent is given it as HTTP_PROXY and
    HTTPS_PROXY, with only the model server left out (NO_PROXY);
  - the system TCP table (Windows only), read while the agent runs: a connection of one of its processes which
    goes anywhere else than this machine or the model server was not sent through the proxy. One road is left
    open, to the containers of a remote Docker: ssh.exe, the address of DOCKER_HOST=ssh://..., port 22.
"""
import ipaddress
import os
import socket
import socketserver
import sys
import threading
import time
from urllib.parse import urlsplit

WINDOWS = sys.platform == "win32"
PERIOD = 0.02
EYES = "refusing proxy and TCP table" if WINDOWS else "refusing proxy"


class Proxy:
    """Refuses everything. `attempts` holds the first line of whatever connected."""

    def __init__(self):
        self.attempts, self.stop_agent = [], None
        outer = self

        class Refuse(socketserver.BaseRequestHandler):
            def handle(self):
                self.request.settimeout(2)
                try:
                    line = self.request.recv(4096).split(b"\r\n", 1)[0].decode("latin-1")
                except OSError:
                    line = ""
                outer.note(line[:300] or "(a connection without any request)")
                try:
                    self.request.sendall(b"HTTP/1.1 403 Forbidden\r\nContent-Length: 0\r\nConnection: close\r\n\r\n")
                except OSError:
                    pass

        class Server(socketserver.ThreadingTCPServer):
            daemon_threads = True

        self.server = Server(("127.0.0.1", 0), Refuse)
        self.url = f"http://127.0.0.1:{self.server.server_address[1]}"
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def note(self, line):
        self.attempts.append(f"proxy: {line}")
        if self.stop_agent:
            self.stop_agent()

    def close(self):
        self.server.shutdown()
        self.server.server_close()


def _plain(address):
    ip = ipaddress.ip_address(address.split("%")[0])
    return getattr(ip, "ipv4_mapped", None) or ip


if WINDOWS:
    import ctypes
    from ctypes import wintypes as W

    K = ctypes.WinDLL("kernel32", use_last_error=True)
    IP = ctypes.WinDLL("iphlpapi")
    K.OpenProcess.restype = W.HANDLE
    K.OpenProcess.argtypes = [W.DWORD, W.BOOL, W.DWORD]
    K.QueryFullProcessImageNameW.argtypes = [W.HANDLE, W.DWORD, W.LPWSTR, ctypes.POINTER(W.DWORD)]
    K.QueryInformationJobObject.argtypes = [W.HANDLE, ctypes.c_int, ctypes.c_void_p, W.DWORD, ctypes.c_void_p]
    K.CloseHandle.argtypes = [W.HANDLE]

    class ProcessIds(ctypes.Structure):
        _fields_ = [("assigned", W.DWORD), ("listed", W.DWORD), ("ids", ctypes.c_size_t * 1024)]

    class Row4(ctypes.Structure):
        _fields_ = [("state", W.DWORD), ("local", W.DWORD), ("local_port", W.DWORD), ("remote", W.DWORD),
                    ("remote_port", W.DWORD), ("pid", W.DWORD)]

    class Row6(ctypes.Structure):
        _fields_ = [("local", ctypes.c_ubyte * 16), ("local_scope", W.DWORD), ("local_port", W.DWORD),
                    ("remote", ctypes.c_ubyte * 16), ("remote_scope", W.DWORD), ("remote_port", W.DWORD),
                    ("state", W.DWORD), ("pid", W.DWORD)]


def job_processes(job):
    found = ProcessIds()
    if not K.QueryInformationJobObject(job, 3, ctypes.byref(found), ctypes.sizeof(found), None):
        return []
    return found.ids[:found.listed]


def _program(pid):
    handle = K.OpenProcess(0x1000, False, pid)  # PROCESS_QUERY_LIMITED_INFORMATION
    if not handle:
        return ""
    try:
        name, size = ctypes.create_unicode_buffer(1024), W.DWORD(1024)
        if not K.QueryFullProcessImageNameW(handle, 0, name, ctypes.byref(size)):
            return ""
        return name.value.rsplit("\\", 1)[-1].lower()
    finally:
        K.CloseHandle(handle)


def connections():
    """(pid, local port, remote address, remote port) of every TCP connection of the machine, listening sockets aside."""
    for family, row in ((socket.AF_INET, Row4), (socket.AF_INET6, Row6)):
        size = W.DWORD(0)
        IP.GetExtendedTcpTable(None, ctypes.byref(size), False, int(family), 5, 0)  # all, with the owner
        buffer = ctypes.create_string_buffer(size.value * 2 or 4096)
        size = W.DWORD(len(buffer))
        if IP.GetExtendedTcpTable(buffer, ctypes.byref(size), False, int(family), 5, 0):
            continue
        count = W.DWORD.from_buffer(buffer).value
        for entry in (row * count).from_buffer(buffer, ctypes.sizeof(W.DWORD)):
            if entry.state == 2:  # listening
                continue
            raw = entry.remote.to_bytes(4, "little") if row is Row4 else bytes(entry.remote)
            address = ipaddress.ip_address(raw)
            if not address.is_unspecified:
                yield (entry.pid, socket.ntohs(entry.local_port & 0xFFFF), str(address),
                       socket.ntohs(entry.remote_port & 0xFFFF))


def _container_host():
    """Where ssh.exe may go: the address of a remote Docker (DOCKER_HOST=ssh://...), port 22 only."""
    target = urlsplit(os.environ.get("DOCKER_HOST", ""))
    if target.scheme != "ssh" or not target.hostname:
        return set()
    try:
        found = socket.getaddrinfo(target.hostname, 22, type=socket.SOCK_STREAM)
    except OSError:
        return set()
    return {(_plain(x[4][0]), 22) for x in found}


class Network:
    """The watch of one campaign. `attempts` must stay empty; `reached` is what went to the model server."""

    def __init__(self, server_url):
        target = urlsplit(server_url)
        self.host, self.port = target.hostname, target.port or (443 if target.scheme == "https" else 80)
        try:
            found = socket.getaddrinfo(self.host, self.port, type=socket.SOCK_STREAM)
        except OSError:
            found = []
        self.server = {(_plain(x[4][0]), self.port) for x in found}
        self.proxy = Proxy()
        self.containers = _container_host()
        self._ssh = set()  # connections to the containers already seen held by ssh.exe
        self.outside, self.reached, self.samples = [], set(), 0
        self._stop = self._thread = None

    @property
    def attempts(self):
        return self.proxy.attempts + self.outside

    def environment(self):
        local = ",".join(dict.fromkeys([self.host, "127.0.0.1", "localhost", "::1"]))
        names = {"HTTP_PROXY": self.proxy.url, "HTTPS_PROXY": self.proxy.url, "ALL_PROXY": self.proxy.url,
                 "NO_PROXY": local}
        # Windows reads variable names without their case.
        return names if WINDOWS else {**names, **{k.lower(): v for k, v in names.items()}}

    def _to_containers(self, pid, local_port, ip, port):
        """True for the SSH road to the containers. The name of a process which has just ended cannot be read while
        its connection is still in the table: it passes only if this very connection was seen held by ssh.exe."""
        if (ip, port) not in self.containers:
            return False
        program = _program(pid)
        if program == "ssh.exe":
            self._ssh.add((local_port, ip, port))
            return True
        return program == "" and (local_port, ip, port) in self._ssh

    def start(self, job, kill):
        """Called once the agent runs; `kill` ends it at once."""
        self.proxy.stop_agent = kill
        if self.attempts:
            kill()
        if not WINDOWS:
            return
        self._stop = threading.Event()

        def look():
            while not self._stop.wait(PERIOD):
                mine = {pid for pid in job_processes(job)}
                for pid, local_port, address, port in connections():
                    if pid not in mine:
                        continue
                    ip = _plain(address)
                    if (ip, port) in self.server:
                        self.reached.add(f"{ip}:{port}")
                    elif not ip.is_loopback and not self._to_containers(pid, local_port, ip, port):
                        self.outside.append(f"connection: {_program(pid) or pid} -> {ip}:{port}")
                        kill()
                        return
                self.samples += 1

        self._thread = threading.Thread(target=look, daemon=True)
        self._thread.start()

    def stop(self):
        time.sleep(PERIOD)  # a request made just before the end still reaches the proxy
        self.proxy.stop_agent = None
        if self._thread:
            self._stop.set()
            self._thread.join(timeout=10)
            self._thread = None

    def close(self):
        self.stop()
        self.proxy.close()
