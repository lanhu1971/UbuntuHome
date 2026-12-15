import argparse
from http.server import BaseHTTPRequestHandler
import unittest

from src.web.__main__ import ConsoleServer, lan_interface


class LanServerTests(unittest.TestCase):
    def test_private_host_required(self):
        for invalid in ("0.0.0.0/0", "127.0.0.1/8", "192.168.1.5", "192.168.1.5/8",
                        "192.168.1.0/24", "192.168.1.255/24", "203.0.113.7/24", "::1/128"):
            with self.subTest(invalid=invalid), self.assertRaises(argparse.ArgumentTypeError):
                lan_interface(invalid)

    def test_subnet_filter(self):
        interface = lan_interface("192.168.1.20/24")
        with ConsoleServer(("127.0.0.1", 0), BaseHTTPRequestHandler, interface) as server:
            self.assertTrue(server.verify_request(None, ("192.168.1.30", 1234)))
            self.assertFalse(server.verify_request(None, ("192.168.2.30", 1234)))
            self.assertFalse(server.verify_request(None, ("10.0.0.1", 1234)))

    def test_default_is_local(self):
        with ConsoleServer(("127.0.0.1", 0), BaseHTTPRequestHandler) as server:
            self.assertTrue(server.verify_request(None, ("127.0.0.1", 1234)))
            self.assertFalse(server.verify_request(None, ("192.168.1.30", 1234)))
