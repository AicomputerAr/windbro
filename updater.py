"""Looks for a newer GitHub release, downloads it, checks its SHA-256 and swaps it in."""
from __future__ import annotations

import hashlib
import json
import logging
import os
import platform
import shutil
import subprocess
import sys
import tarfile
import tempfile
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Optional

from config_builder import PROBE_PORT
from paths import FROZEN
from version import REPO, VERSION

log = logging.getLogger("update")
SUMS = "SHA256SUMS.txt"


@dataclass
class Release:
    version: str
    url: str       # this platform's file
    sums_url: str
    page: str


def parse_version(text: str) -> tuple:
    try:
        return tuple(int(x) for x in text.strip().lstrip("v").split("-")[0].split("."))
    except ValueError:
        return ()


def asset_name() -> str:
    arm = platform.machine().lower() in ("arm64", "aarch64")
    if os.name == "nt":
        return "WindBro-windows-x64.exe"
    if sys.platform == "darwin":
        return f"WindBro-macos-{'arm64' if arm else 'x64'}.zip"
    return "WindBro-linux-x64.tar.gz"


def _open(url: str):
    """Directly, else through the tunnel's local listener if it is up."""
    req = urllib.request.Request(url, headers={"User-Agent": "WindBro", "Accept": "*/*"})
    try:
        return urllib.request.urlopen(req, timeout=30)
    except OSError:
        proxy = f"http://127.0.0.1:{PROBE_PORT}"
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({"http": proxy, "https": proxy}))
        return opener.open(req, timeout=30)


def pick(data: dict, current: str = VERSION, wanted: Optional[str] = None) -> Optional[Release]:
    tag = str(data.get("tag_name") or "")
    if not parse_version(tag) or parse_version(tag) <= parse_version(current):
        return None
    files = {a.get("name"): a.get("browser_download_url") for a in data.get("assets") or []}
    name = wanted or asset_name()
    if not files.get(name) or not files.get(SUMS):
        return None  # still uploading, or this platform's build failed
    return Release(tag.lstrip("v"), files[name], files[SUMS], str(data.get("html_url") or ""))


def check() -> Optional[Release]:
    """Blocking. None when up to date, running from source, or GitHub can't be reached."""
    if not REPO or VERSION == "0.0.0":
        return None
    try:
        with _open(f"https://api.github.com/repos/{REPO}/releases/latest") as r:
            return pick(json.load(r))
    except (OSError, ValueError) as e:
        log.info("Update check failed: %s", e)
        return None


def expected_hash(sums: str, name: str) -> Optional[str]:
    for line in sums.splitlines():
        parts = line.split()
        if len(parts) == 2 and parts[1].lstrip("*") == name:
            return parts[0].lower()
    return None


def target() -> Path:
    """What gets replaced: the .app on macOS, the executable elsewhere."""
    exe = Path(sys.executable).resolve()
    if sys.platform == "darwin":
        for parent in exe.parents:
            if parent.suffix == ".app":
                return parent
    return exe


def can_self_update() -> bool:
    return FROZEN and os.access(target().parent, os.W_OK)


def install(rel: Release, progress: Callable[[int], None]) -> None:
    """Blocking. Downloads, verifies, swaps the program and starts the new one.
    The caller must then disconnect and quit."""
    name, dest = asset_name(), target()
    with _open(rel.sums_url) as r:
        want = expected_hash(r.read().decode(), name)
    if not want:
        raise ValueError("The release has no checksum for this file.")
    with tempfile.TemporaryDirectory(dir=dest.parent) as tmp:
        package = Path(tmp) / name
        digest = hashlib.sha256()
        with _open(rel.url) as r, open(package, "wb") as f:
            total, done, last = int(r.headers.get("Content-Length") or 0), 0, -1
            while chunk := r.read(256 * 1024):
                f.write(chunk)
                digest.update(chunk)
                done += len(chunk)
                if total and (pct := done * 100 // total) != last:
                    progress(pct)
                    last = pct
        if digest.hexdigest() != want:
            raise ValueError("Checksum mismatch: the download is incomplete or was altered.")

        if sys.platform == "darwin":
            out = Path(tmp) / "out"
            subprocess.run(["ditto", "-x", "-k", str(package), str(out)], check=True)
            new = next(out.glob("*.app"))
        elif os.name == "nt":
            new = package
        else:
            with tarfile.open(package) as t:
                member = t.getmember("WindBro")
                with t.extractfile(member) as src, open(Path(tmp) / "WindBro", "wb") as out_file:
                    shutil.copyfileobj(src, out_file)
            new = Path(tmp) / "WindBro"
            new.chmod(0o755)

        old = dest.with_name(dest.name + ".old")
        _remove(old)
        os.rename(dest, old)  # allowed even while it runs
        try:
            os.rename(new, dest)
        except OSError:
            os.rename(old, dest)
            raise
    relaunch(dest)


def relaunch(dest: Path) -> None:
    args = ["--after-update", str(os.getpid())]
    env = {**os.environ, "PYINSTALLER_RESET_ENVIRONMENT": "1"}  # a one-file app must unpack afresh
    cmd = ["open", "-n", str(dest), "--args", *args] if sys.platform == "darwin" else [str(dest), *args]
    subprocess.Popen(cmd, env=env, close_fds=True)


def _remove(path: Path) -> None:
    try:
        if path.is_dir():
            shutil.rmtree(path)
        else:
            path.unlink(missing_ok=True)
    except OSError:
        log.info("Could not remove %s yet", path)


def finish_update() -> None:
    """At start: wait for the previous copy to exit, then delete it."""
    if "--after-update" in sys.argv:
        import psutil
        try:
            psutil.Process(int(sys.argv[sys.argv.index("--after-update") + 1])).wait(timeout=30)
        except (psutil.Error, ValueError, IndexError):
            pass
    if FROZEN:
        dest = target()
        _remove(dest.with_name(dest.name + ".old"))
