"""Download sing-box into ./engine, verifying its SHA-256.

The release workflow runs this before packing; the app can also call download_engine().
Releases: https://github.com/SagerNet/sing-box/releases
Usage: python fetch_engine.py [--version 1.14.4] [--sha256 <expected>]
"""
import argparse
import hashlib
import io
import json
import os
import platform
import shutil
import sys
import tarfile
import tempfile
import urllib.request
import zipfile
from pathlib import Path
from typing import Callable, Optional

from paths import ENGINE_EXE, ENGINE_NAME, ROOT

VERSION = "1.14.4"
# pinned; other platforms use the digest GitHub publishes for the release file
PINNED = {"sing-box-1.14.4-windows-amd64.zip":
          "99185d75d314a07dbba4a130c8ad986cbeb629a07927975636b341ca61f991df"}


def asset_name(version: str) -> str:
    arch = "arm64" if platform.machine().lower() in ("arm64", "aarch64") else "amd64"
    if os.name == "nt":
        return f"sing-box-{version}-windows-{arch}.zip"
    system = "darwin" if sys.platform == "darwin" else "linux"
    return f"sing-box-{version}-{system}-{arch}.tar.gz"


def _request(url: str) -> urllib.request.Request:
    headers = {"User-Agent": "WindBro"}
    if url.startswith("https://api.github.com/") and os.environ.get("GH_TOKEN"):
        headers["Authorization"] = "Bearer " + os.environ["GH_TOKEN"]
    return urllib.request.Request(url, headers=headers)


def published_digest(version: str, name: str) -> str:
    url = f"https://api.github.com/repos/SagerNet/sing-box/releases/tags/v{version}"
    with urllib.request.urlopen(_request(url), timeout=60) as r:
        for asset in json.load(r)["assets"]:
            digest = str(asset.get("digest") or "")
            if asset["name"] == name and digest.startswith("sha256:"):
                return digest[7:]
    raise ValueError(f"GitHub publishes no checksum for {name}.")


def _members(data: bytes, name: str):
    """(file name, content) of each file in the archive, without its folders."""
    if name.endswith(".zip"):
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            for info in z.infolist():
                if not info.is_dir():
                    yield Path(info.filename).name, z.read(info)
    else:
        with tarfile.open(fileobj=io.BytesIO(data)) as t:
            for info in t:
                if info.isfile():
                    yield Path(info.name).name, t.extractfile(info).read()


def download_engine(version: str = VERSION, sha256: Optional[str] = None,
                    progress: Optional[Callable[[int], None]] = None,
                    dest: Optional[Path] = None) -> str:
    """Download and install the engine. Returns the archive's SHA-256. progress gets 0-100."""
    name = asset_name(version)
    expected = sha256 or PINNED.get(name) or published_digest(version, name)
    url = f"https://github.com/SagerNet/sing-box/releases/download/v{version}/{name}"
    buf = io.BytesIO()
    with urllib.request.urlopen(_request(url), timeout=60) as resp:
        total = int(resp.headers.get("Content-Length") or 0)
        last = -1
        while chunk := resp.read(256 * 1024):
            buf.write(chunk)
            if progress and total and (pct := buf.tell() * 100 // total) != last:
                progress(pct)
                last = pct
    data = buf.getvalue()
    digest = hashlib.sha256(data).hexdigest()
    if expected.lower() != digest:
        raise ValueError("Checksum mismatch: the download is incomplete or was altered.")

    dest = dest or ENGINE_EXE.parent
    dest.mkdir(parents=True, exist_ok=True)
    # Unpack aside, then move into place with the engine last, so a failure never leaves a half install.
    with tempfile.TemporaryDirectory(dir=dest) as tmp:
        names = []
        for member, content in _members(data, name):
            (Path(tmp) / member).write_bytes(content)
            names.append(member)
        if ENGINE_NAME not in names:
            raise ValueError(f"The download does not contain {ENGINE_NAME}.")
        for member in sorted(names, key=lambda n: n == ENGINE_NAME):
            shutil.move(str(Path(tmp) / member), str(dest / member))
    (dest / ENGINE_NAME).chmod(0o755)
    return digest


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--version", default=VERSION)
    ap.add_argument("--sha256", help="expected SHA-256 of the archive; abort if it differs")
    args = ap.parse_args()
    print("Downloading sing-box", args.version)
    try:
        digest = download_engine(args.version, args.sha256, dest=ROOT / "engine")
    except ValueError as e:
        raise SystemExit(str(e))
    print("SHA-256:", digest)
    print("Extracted to", ROOT / "engine")


if __name__ == "__main__":
    main()
