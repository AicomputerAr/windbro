import os
import ssl
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

os.environ.setdefault("PYACCESS_DATA_DIR", tempfile.mkdtemp())
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import netfix  # noqa: E402


def client_hello(host):
    incoming, outgoing = ssl.MemoryBIO(), ssl.MemoryBIO()
    tls = ssl.create_default_context().wrap_bio(incoming, outgoing, server_hostname=host)
    try:
        tls.do_handshake()
    except ssl.SSLWantReadError:
        pass
    return outgoing.read()


def payload(stream):
    """The handshake bytes inside a run of TLS records."""
    out = b""
    while stream:
        size = int.from_bytes(stream[3:5], "big")
        out, stream = out + stream[5:5 + size], stream[5 + size:]
    return out


class NetfixTests(unittest.TestCase):
    host = "de-001.totallyacdn.com"

    def test_split_keeps_the_message_and_hides_the_name(self):
        hello = client_hello(self.host)
        for mode in ("record", "tcp", "both"):
            pieces = netfix.split_hello(hello, self.host, mode)
            joined = b"".join(pieces)
            if mode == "tcp":
                self.assertEqual(joined, hello)
            else:
                self.assertEqual(payload(joined), payload(hello))
                self.assertNotIn(self.host.encode(), joined)
            for piece in pieces:
                if mode != "record":
                    self.assertNotIn(self.host.encode(), piece)
        self.assertEqual(netfix.split_hello(hello, self.host, "plain"), [hello])

    def test_false_dns_answers_are_refused(self):
        self.assertFalse(netfix.usable("10.10.34.34"))
        self.assertFalse(netfix.usable("127.0.0.1"))
        self.assertTrue(netfix.usable("1.1.1.1"))

    def test_working_modes_come_first(self):
        with mock.patch.object(netfix, "handshake", lambda h, m, *a: 5 if m in ("tcp", "both") else None):
            self.assertEqual(netfix.mode_order(["a"], "auto", "plain"), ["tcp", "both", "plain", "record"])
            self.assertEqual(netfix.mode_order(["a"], "record", "plain"), ["record"])


if __name__ == "__main__":
    unittest.main()
