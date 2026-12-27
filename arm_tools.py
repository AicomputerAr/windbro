"""ARM's Windscribe desktop-app actions (from ARM's arm_ctk.py, MIT), without the Tk UI.

Open, Clean, Logout and CLI login act on the official Windscribe app, not on this app's own
connection. All of them block, so call them from a worker thread.
"""
from __future__ import annotations

import csv
import subprocess
import time
from pathlib import Path
from typing import Callable

CLI_NAME = "windscribe-cli.exe"
APP_EXE = "Windscribe.exe"
SERVICE_NAME = "WindscribeService"
PROCESS_KEYWORDS = ("windscribe", "wsappcontrol", "wstunnel")
CLEAN_COMMANDS = [
    ["reg", "delete", r"HKCU\Software\Microsoft\Windows\CurrentVersion\NetControlPort", "/f"],
    ["reg", "delete", r"HKCU\Software\Windscribe\Windscribe2", "/f"],
]
NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)
DETACHED = getattr(subprocess, "DETACHED_PROCESS", 0) | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)


class ArmTools:
    def __init__(self, folder: Callable[[], str], log: Callable[[str, str], None]):
        self.folder, self.log = folder, log

    def cli_found(self) -> bool:
        return (Path(self.folder()) / CLI_NAME).exists()

    def cli_exe(self):
        if not self.cli_found():
            self.log(f"{CLI_NAME} not found in {self.folder()} - pick the folder first.", "err")
            return None
        return str(Path(self.folder()) / CLI_NAME)

    def run(self, args, label=None, stdin_text=None, cwd=None) -> int:
        self.log(f"> {label or ' '.join(args)}", "cmd")
        try:
            r = subprocess.run(args, input=stdin_text, capture_output=True, text=True,
                               timeout=60, creationflags=NO_WINDOW, cwd=cwd)
            out = (r.stdout + r.stderr).strip()
            if out:
                self.log(out, "out" if r.returncode == 0 else "err")
            return r.returncode
        except Exception as ex:  # noqa: BLE001
            # not str(ex): a timeout message repeats the command line, password included
            self.log(f"Error: {type(ex).__name__}", "err")
            return -1

    def processes(self) -> list:
        try:
            r = subprocess.run(["tasklist", "/FO", "CSV", "/NH"], capture_output=True,
                               text=True, creationflags=NO_WINDOW, timeout=30)
        except Exception as ex:  # noqa: BLE001
            self.log(f"Could not list processes: {ex}", "err")
            return []
        return sorted({row[0] for row in csv.reader(r.stdout.splitlines())
                       if row and any(k in row[0].lower() for k in PROCESS_KEYWORDS)})

    def kill(self) -> None:
        self.log("Quitting Windscribe...", "info")
        self.run(["sc", "stop", SERVICE_NAME])  # first, so it can't respawn the others
        time.sleep(1)
        names = self.processes()
        if not names:
            self.log("No Windscribe processes running.", "info")
            return
        for name in names:
            self.run(["taskkill", "/F", "/T", "/IM", name])
        time.sleep(1)
        left = self.processes()
        if left:
            self.log("Still running: " + ", ".join(left), "err")
        else:
            self.log("Windscribe fully closed.", "ok")

    def open_app(self) -> None:
        exe = Path(self.folder()) / APP_EXE
        if not exe.exists():
            self.log(f"{APP_EXE} not found in {self.folder()}", "err")
            return
        if any(n.lower() == APP_EXE.lower() for n in self.processes()):
            self.log("Windscribe is already running.", "info")
            return
        self.run(["sc", "start", SERVICE_NAME])  # Clean may have stopped it
        time.sleep(1)
        try:
            subprocess.Popen([str(exe)], cwd=str(exe.parent), creationflags=DETACHED, close_fds=True)
            self.log("Windscribe started.", "ok")
        except Exception as ex:  # noqa: BLE001
            self.log(f"Could not start Windscribe: {ex}", "err")

    def clean(self) -> None:
        self.kill()
        self.run(CLEAN_COMMANDS[0])
        time.sleep(2)
        self.run(CLEAN_COMMANDS[1])
        self.log("Clean finished.", "ok")

    def logout(self) -> None:
        exe = self.cli_exe()
        if not exe:
            return
        code = self.run([exe, "logout"], cwd=str(Path(exe).parent))
        self.log("Logged out." if code == 0 else "Logout failed.", "ok" if code == 0 else "err")

    def login(self, label: str, user: str, pw: str) -> None:
        exe = self.cli_exe()
        if not exe:
            return
        cwd = str(Path(exe).parent)
        code = self.run([exe, "login", user, pw], label=f"{exe} login {user} ***", cwd=cwd)
        if code != 0:
            self.log("Retrying with interactive prompts...", "info")
            code = self.run([exe, "login"], stdin_text=f"{user}\n{pw}\n", cwd=cwd)
        self.log(f"{label}: login {'OK' if code == 0 else 'failed'}.", "ok" if code == 0 else "err")
