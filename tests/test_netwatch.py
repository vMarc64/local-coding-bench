"""The network watch with a remote Docker: only ssh.exe, to the host of DOCKER_HOST, on port 22.

The table of connections and the process names are made up, the watching loop is the real one."""
import ipaddress
import os
import socket
import sys
import threading
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from lib import netwatch  # noqa: E402

# Documentation addresses (RFC 5737), built from numbers.
CONTAINERS, ELSEWHERE = str(ipaddress.IPv4Address(0xC0000201)), str(ipaddress.IPv4Address(0xC6336401))
PID, LOCAL = 4242, 50000


@unittest.skipUnless(netwatch.WINDOWS, "the TCP table is read on Windows only")
class ContainerRoad(unittest.TestCase):
    def watch(self, *steps, docker="ssh://containers.invalid"):
        """Each step is (program name, local port, address, port), shown to the watch one after the other.
        Returns what it refused."""
        killed, done, left = threading.Event(), threading.Event(), list(steps)
        name = [""]

        def table():
            if not left:
                done.set()
                return []
            name[0], local, address, port = left.pop(0)
            return [(PID, local, address, port)]

        def resolve(host, port, *a, **k):
            address = CONTAINERS if host == "containers.invalid" else "127.0.0.1"
            return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", (address, port))]

        with mock.patch.dict(os.environ, DOCKER_HOST=docker), mock.patch.object(socket, "getaddrinfo", resolve), \
                mock.patch.object(netwatch, "connections", table), \
                mock.patch.object(netwatch, "job_processes", lambda job: [PID]), \
                mock.patch.object(netwatch, "_program", lambda pid: name[0]):
            network = netwatch.Network("http://127.0.0.1:8090/v1")
            network.start(None, lambda: (killed.set(), done.set()))
            self.assertTrue(done.wait(10))
            network.close()
        self.assertEqual(bool(network.outside), killed.is_set())
        return network.outside

    def test_ssh_to_the_containers_passes_also_after_it_ended(self):
        self.assertEqual(self.watch(("ssh.exe", LOCAL, CONTAINERS, 22), ("", LOCAL, CONTAINERS, 22)), [])

    def test_everything_else_stops_the_run(self):
        seen = ("ssh.exe", LOCAL, CONTAINERS, 22)
        for label, steps in {
            "no name, never seen": [("", LOCAL, CONTAINERS, 22)],
            "no name, another local port": [seen, ("", LOCAL + 1, CONTAINERS, 22)],
            "ssh elsewhere": [("ssh.exe", LOCAL, ELSEWHERE, 22)],
            "ssh on another port": [("ssh.exe", LOCAL, CONTAINERS, 443)],
            "another program": [("node.exe", LOCAL, CONTAINERS, 22)],
            "another program on a seen connection": [seen, ("node.exe", LOCAL, CONTAINERS, 22)],
            "docker elsewhere": [("docker.exe", LOCAL, ELSEWHERE, 443)],
        }.items():
            with self.subTest(label):
                self.assertEqual(len(self.watch(*steps)), 1)

    def test_no_road_without_a_remote_docker(self):
        self.assertEqual(len(self.watch(("ssh.exe", LOCAL, CONTAINERS, 22), docker="")), 1)


if __name__ == "__main__":
    unittest.main()
