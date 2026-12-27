import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

os.environ.setdefault("PYACCESS_DATA_DIR", tempfile.mkdtemp())
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import quota as q  # noqa: E402
from accounts import Settings, Vault  # noqa: E402

XOR = lambda data, _protect: bytes(b ^ 0x5A for b in data)  # noqa: E731  stands in for DPAPI


class QuotaTests(unittest.TestCase):
    def test_remaining(self):
        self.assertIsNone(q.remaining(5, -1))
        self.assertIsNone(q.remaining(5, None))
        self.assertEqual(q.remaining(12, 10), 0)

    def test_checks_more_often_near_limit(self):
        t = 500 * q.MB
        steps = [q.poll_interval(x, t) for x in (5 * q.GB, 1 * q.GB, 400 * q.MB)]
        self.assertEqual(steps, sorted(steps, reverse=True))

    def test_local_traffic_never_changes_the_figure(self):
        u = q.Usage()
        u.server(100, 10 * q.GB)
        self.assertFalse(u.saw_traffic(50 * q.MB))
        self.assertTrue(u.saw_traffic(5 * q.GB))  # only asks for a new check
        self.assertEqual(u.left(), 10 * q.GB - 100)
        u.server(200, 10 * q.GB)
        self.assertEqual(u.left(), 10 * q.GB - 200)

    def test_find_server(self):
        class D:
            def __init__(self, i): self.id = i
        usable = {"Poland": [D(1), D(2)], "France": [D(3)]}
        self.assertEqual(q.find_server(usable, "Poland", 2)[1].id, 2)
        name, dc, exact = q.find_server(usable, "France", 99)
        self.assertEqual((name, dc.id, exact), ("France", 3, False))
        self.assertEqual(q.find_server(usable, "Japan", 99), (None, None, False))


class VaultTests(unittest.TestCase):
    def test_round_trip_is_not_plain_text(self):
        path = Path(tempfile.mkdtemp()) / "a.bin"
        v = Vault(path, XOR)
        v.add("me", "secret-pw", "a@b.c")
        self.assertNotIn(b"secret-pw", path.read_bytes())
        self.assertEqual(Vault(path, XOR).find_user("ME").password, "secret-pw")

    def test_unreadable_file_is_kept(self):
        path = Path(tempfile.mkdtemp()) / "a.bin"
        path.write_bytes(b"garbage")
        self.assertEqual(Vault(path, XOR).accounts, [])
        self.assertEqual(path.with_suffix(".bad").read_bytes(), b"garbage")

    def test_import_arm(self):
        d = Path(tempfile.mkdtemp())
        (d / "arm_data.json").write_text(json.dumps({"accounts": [
            {"user": "a", "password": "1", "email": ""}, {"user": "A", "password": "2"}, {"user": ""}]}))
        v = Vault(d / "a.bin", XOR)
        self.assertEqual(v.import_arm(d / "arm_data.json"), 1)

    def test_settings(self):
        path = Path(tempfile.mkdtemp()) / "s.json"
        Settings(path).put("warn_mb", 1000)
        self.assertEqual(Settings(path)["warn_mb"], 1000)
        self.assertTrue(Settings(path)["dark"])


if __name__ == "__main__":
    unittest.main()
