"""macOS / Linux: run only the engine as root, so the window itself stays a normal user process.

A small shell loop is started once through the system's password dialog. It runs sing-box and
ends it when the stop file appears or the app is gone, so disconnecting asks for nothing.
"""
from __future__ import annotations

import os
import shlex
import shutil
import subprocess
import sys

SUPERVISOR = """umask 022
"$1" run -c "$2" >/dev/null 2>&1 &
child=$!
while kill -0 "$child" 2>/dev/null && kill -0 "$3" 2>/dev/null && [ ! -e "$4" ]; do sleep 0.5; done
kill "$child" 2>/dev/null
wait "$child" 2>/dev/null
"""


def command(engine: str, config: str, parent_pid: int, stop_file: str) -> list:
    args = ["/bin/sh", "-c", SUPERVISOR, "windbro", engine, config, str(parent_pid), stop_file]
    if os.geteuid() == 0:
        return args
    if sys.platform == "darwin":
        line = shlex.join(args)
        script = ("on run argv\ndo shell script (item 1 of argv) "
                  'with prompt "WindBro needs permission to create the VPN adapter." '
                  "with administrator privileges\nend run")
        return ["osascript", "-e", script, line]
    if not shutil.which("pkexec"):
        raise RuntimeError("pkexec (polkit) is not installed. Install it, or start WindBro with sudo.")
    return ["pkexec", *args]


def start(engine: str, config: str, stop_file: str) -> subprocess.Popen:
    return subprocess.Popen(command(engine, config, os.getpid(), stop_file),
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
