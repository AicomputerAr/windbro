"""The few things that differ between Windows, macOS and Linux."""
from __future__ import annotations

import logging
import os
import socket
import subprocess
import sys

import psutil

from config_builder import TUN_V4

WINDOWS, MAC = os.name == "nt", sys.platform == "darwin"
NO_WINDOW = 0x08000000 if WINDOWS else 0


def tun_counters():
    """psutil counters of the tunnel adapter, found by its address (macOS names it utunN)."""
    try:
        stats = psutil.net_io_counters(pernic=True)
        for name, addrs in psutil.net_if_addrs().items():
            if any(a.family == socket.AF_INET and a.address == TUN_V4 for a in addrs):
                return stats.get(name)
    except OSError:
        logging.debug("No interface counters", exc_info=True)
    return None


def notify(title: str, message: str) -> None:
    """Desktop notification on macOS and Linux (Windows uses the tray icon)."""
    try:
        if MAC:
            script = ("on run argv\ndisplay notification (item 2 of argv) "
                      "with title (item 1 of argv)\nend run")
            subprocess.Popen(["osascript", "-e", script, title, message])
        else:
            subprocess.Popen(["notify-send", title, message])
    except OSError:
        logging.info("No notification tool here", exc_info=True)


def write_private(path, data: bytes) -> None:
    """Atomic write, readable by this user only."""
    tmp = path.with_suffix(".tmp")
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "wb") as f:
        f.write(data)
    os.replace(tmp, path)
