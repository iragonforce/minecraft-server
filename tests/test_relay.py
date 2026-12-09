"""Check that LAN peers get their own responses from a real UDP backend."""

import pathlib
import selectors
import socket
import subprocess
import sys
import unittest


RELAY = pathlib.Path(__file__).resolve().parents[1] / 'bin' / 'bedrock-lan-relay'


class RelayTest(unittest.TestCase):
    def test_preserves_udp_peer_routes_and_filters_the_lan_subnet(self):
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as backend:
            backend.bind(('127.0.0.1', 0))
            backend.settimeout(1)
            with subprocess.Popen(
                [sys.executable, str(RELAY), '--backend', '127.0.0.1',
                 '--backend-port', str(backend.getsockname()[1]), '--port', '0',
                 '--allow-subnet', '127.0.0.1/32'],
                stdout=subprocess.PIPE, text=True,
            ) as relay:
                try:
                    with selectors.DefaultSelector() as status:
                        status.register(relay.stdout, selectors.EVENT_READ)
                        self.assertTrue(status.select(2), 'relay never announced readiness')
                    readiness = relay.stdout.readline().strip()
                    self.assertTrue(readiness.startswith('Listening on UDP '), readiness)
                    address = ('127.0.0.1', int(readiness.split()[-1]))
                    self.check_peers(backend, address)
                finally:
                    relay.terminate()
                    relay.wait(timeout=2)

    def check_peers(self, backend, address):
        with (socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as first,
              socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as second,
              socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as rejected):
            first.settimeout(1)
            second.settimeout(1)
            first.sendto(b'first request', address)
            second.sendto(b'second request', address)
            destinations = dict(backend.recvfrom(128) for _ in range(2))
            self.assertNotEqual(destinations[b'first request'], destinations[b'second request'])

            first.sendto(b'next request', address)
            self.assertEqual(backend.recvfrom(128), (b'next request', destinations[b'first request']))
            backend.sendto(b'second reply', destinations[b'second request'])
            backend.sendto(b'first reply', destinations[b'first request'])
            self.assertEqual(first.recvfrom(128), (b'first reply', address))
            self.assertEqual(second.recvfrom(128), (b'second reply', address))

            rejected.bind(('127.0.0.2', 0))
            rejected.sendto(b'blocked request', address)
            backend.settimeout(0.15)
            with self.assertRaises(socket.timeout):
                backend.recvfrom(128)
