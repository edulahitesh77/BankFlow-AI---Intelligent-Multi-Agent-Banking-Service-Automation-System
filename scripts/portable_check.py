"""Run on the host against the running default HTTP stack."""

import http.client
import socket
import subprocess
import unittest
from unittest.mock import patch
import start_local as launcher
from smoke_test import configuration


class PortableTests(unittest.TestCase):
    def test_conflict(self):
        with socket.socket() as occupied:
            occupied.bind(("127.0.0.1", 0))
            port = occupied.getsockname()[1]
            self.assertNotEqual(launcher.choose(port, 3001, "", []), port)

    def test_reuse_and_reservation(self):
        with patch.object(launcher, "free", return_value=True):
            self.assertEqual(launcher.choose(3007, 3001, "127.0.0.1:3007", []), 3007)
            self.assertEqual(launcher.choose(3001, 3001, "", [3001]), 3002)

    def test_binding(self):
        port = configuration()["FRONTEND_HOST_PORT"]
        binding = subprocess.check_output(
            ["docker", "compose", "port", "frontend", "443"], text=True
        )
        self.assertEqual(binding.strip(), "127.0.0.1:" + port)

    def test_http_routes_and_origin(self):
        port = configuration()["FRONTEND_HOST_PORT"]
        for path, headers, expected in [
            ("/", {}, 200),
            ("/bank/login", {}, 200),
            ("/health/database", {}, 200),
            ("/", {"Host": "external.invalid"}, 403),
            ("/api/auth/me", {"Origin": "https://external.invalid"}, 403),
            ("/ws/agents/monitoring", {"Origin": "http://localhost:1"}, 403),
            ("/api/auth/me", {"Origin": "http://localhost:" + port}, 401),
        ]:
            conn = http.client.HTTPConnection("localhost", int(port), timeout=5)
            try:
                conn.request("GET", path, headers=headers)
                self.assertEqual(conn.getresponse().status, expected, path)
            finally:
                conn.close()


if __name__ == "__main__":
    unittest.main()
