"""Allow only one running WindBro; launching it again shows the existing window."""
from __future__ import annotations

import os
import socket
import threading
from typing import Callable

from paths import APP_DIR

_NAME = "Local\\PyAccessShowWindow"
_handle = None  # kept open for as long as this process runs


def claim() -> bool:
    """True if this is the only instance. Otherwise ask the other one to show itself."""
    global _handle
    if os.name == "nt":
        import ctypes
        from ctypes import wintypes
        k32 = ctypes.WinDLL("kernel32", use_last_error=True)
        k32.CreateEventW.restype = wintypes.HANDLE
        k32.CreateEventW.argtypes = [ctypes.c_void_p, wintypes.BOOL, wintypes.BOOL, wintypes.LPCWSTR]
        k32.SetEvent.argtypes = [wintypes.HANDLE]
        _handle = k32.CreateEventW(None, False, False, _NAME)
        if ctypes.get_last_error() == 183:  # already exists
            k32.SetEvent(_handle)
            return False
        return True
    path = str(APP_DIR / "show.sock")
    try:
        with socket.socket(socket.AF_UNIX) as other:
            other.connect(path)  # someone is listening
        return False
    except OSError:
        pass
    try:
        if os.path.exists(path):
            os.unlink(path)  # left over from a crash
        _handle = socket.socket(socket.AF_UNIX)
        _handle.bind(path)
        _handle.listen(1)
    except OSError:
        _handle = None  # can't tell; let the app run
    return True


def watch(on_show: Callable[[], None]) -> None:
    """Call on_show whenever another launch asks for the window."""
    if _handle is None:
        return

    def loop() -> None:
        if os.name == "nt":
            import ctypes
            from ctypes import wintypes
            k32 = ctypes.WinDLL("kernel32")
            k32.WaitForSingleObject.argtypes = [wintypes.HANDLE, wintypes.DWORD]
            while k32.WaitForSingleObject(_handle, 0xFFFFFFFF) == 0:
                on_show()
        else:
            while True:
                _handle.accept()[0].close()
                on_show()

    threading.Thread(target=loop, daemon=True).start()
