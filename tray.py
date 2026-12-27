"""Tray icon on Windows. macOS and Linux just get system notifications."""
from __future__ import annotations

import logging
import os
from typing import Callable

from platform_utils import notify
from paths import APP_NAME, ICON_PATH


class TrayIcon:
    def __init__(self, on_show: Callable[[], None], on_quit: Callable[[], None]):
        self.icon = None
        if os.name != "nt":
            return
        import pystray
        from PIL import Image
        try:
            with Image.open(ICON_PATH) as f:
                image = f.convert("RGBA")
        except Exception:  # noqa: BLE001 - a plain square is better than no tray
            logging.exception("Could not read %s", ICON_PATH)
            image = Image.new("RGBA", (64, 64), (10, 10, 12, 255))
        menu = pystray.Menu(pystray.MenuItem("Show", lambda: on_show(), default=True),
                            pystray.MenuItem("Quit", lambda: on_quit()))
        self.icon = pystray.Icon(APP_NAME, image, APP_NAME, menu)
        self.icon.run_detached()

    def notify(self, title: str, message: str) -> None:
        if self.icon is None:
            return notify(title, message)
        try:
            self.icon.notify(message, title)
        except Exception:  # noqa: BLE001 - the window shows it too
            logging.info("Could not show a notification", exc_info=True)

    def stop(self) -> None:
        if self.icon is not None:
            self.icon.stop()
