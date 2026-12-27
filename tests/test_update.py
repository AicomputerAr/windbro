import os
import sys
import tempfile
import unittest
from pathlib import Path

os.environ.setdefault("PYACCESS_DATA_DIR", tempfile.mkdtemp())
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import elevated  # noqa: E402
import updater as u  # noqa: E402

DATA = {"tag_name": "v1.2.0", "html_url": "page", "assets": [
    {"name": "WindBro-linux-x64.tar.gz", "browser_download_url": "file"},
    {"name": "SHA256SUMS.txt", "browser_download_url": "sums"}]}


class UpdateTests(unittest.TestCase):
    def test_only_newer_versions(self):
        name = "WindBro-linux-x64.tar.gz"
        self.assertEqual(u.pick(DATA, "1.1.9", name).url, "file")
        self.assertIsNone(u.pick(DATA, "1.2.0", name))
        self.assertIsNone(u.pick(DATA, "1.10.0", name))

    def test_incomplete_release_is_ignored(self):
        self.assertIsNone(u.pick(DATA, "1.0.0", "WindBro-windows-x64.exe"))

    def test_checksum_line(self):
        self.assertEqual(u.expected_hash("AB  a.zip\ncd *b.zip\n", "b.zip"), "cd")
        self.assertIsNone(u.expected_hash("ab  a.zip", "c.zip"))


@unittest.skipUnless(sys.platform.startswith("linux"), "Linux package layout")
class InstallTests(unittest.TestCase):
    def run_install(self, sums_hash=None):
        import hashlib
        import io
        import tarfile
        from unittest import mock
        d = Path(tempfile.mkdtemp())
        program = d / "WindBro"
        program.write_bytes(b"old")
        buf = io.BytesIO()
        with tarfile.open(fileobj=buf, mode="w:gz") as t:
            info = tarfile.TarInfo("WindBro")
            info.size = 3
            t.addfile(info, io.BytesIO(b"new"))
        name = "WindBro-linux-x64.tar.gz"
        files = {"file": buf.getvalue(),
                 "sums": f"{sums_hash or hashlib.sha256(buf.getvalue()).hexdigest()}  {name}".encode()}

        class Response(io.BytesIO):
            headers = {}

        started = []
        with mock.patch.object(u, "_open", lambda url: Response(files[url])), \
                mock.patch.object(u, "asset_name", lambda: name), \
                mock.patch.object(u, "target", lambda: program), \
                mock.patch.object(u, "relaunch", started.append):
            u.install(u.Release("1.2.0", "file", "sums", "page"), lambda pct: None)
        return program, started

    def test_replaces_the_program(self):
        program, started = self.run_install()
        self.assertEqual(program.read_bytes(), b"new")
        self.assertEqual(started, [program])

    def test_bad_checksum_changes_nothing(self):
        with self.assertRaises(ValueError):
            self.run_install("0" * 64)


@unittest.skipIf(os.name == "nt", "POSIX shell")
class SupervisorTests(unittest.TestCase):
    def test_stop_file_ends_the_engine(self):
        import subprocess
        import time
        d = Path(tempfile.mkdtemp())
        engine = d / "engine"
        engine.write_text("#!/bin/sh\nexec sleep 30\n")
        engine.chmod(0o755)
        p = subprocess.Popen(["/bin/sh", "-c", elevated.SUPERVISOR, "windbro",
                              str(engine), "cfg", str(os.getpid()), str(d / "stop")])
        time.sleep(1)
        self.assertIsNone(p.poll())
        (d / "stop").touch()
        p.wait(timeout=5)


if __name__ == "__main__":
    unittest.main()
