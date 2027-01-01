"""Settings > Apps and the VPN: which programs use the tunnel (split tunnelling)."""
from __future__ import annotations

import asyncio
import logging
import os
import sys

import flet as ft
import psutil

import protocols
from platform_utils import WINDOWS
from style import LINE, muted

log = logging.getLogger("split")

MODES = {"off": "All apps use the VPN",
         "exclude": "Chosen apps skip the VPN",
         "include": "Only chosen apps use the VPN"}
# these must never be split off or picked: the app's own engine, and what makes it run
HIDDEN = {"sing-box", "sing-box.exe", "windbro.exe", "windbro", "system", "registry", "idle",
          "system idle process", "memory compression"}


def running_programs() -> list:
    """File names of the programs this user has open, the way the engine matches them."""
    found: dict = {}
    me = os.path.basename(sys.executable).lower()
    for proc in psutil.process_iter():
        try:
            path = proc.exe()  # the full name: Linux shortens name() to 15 letters
            name = os.path.basename(path)
        except (psutil.Error, OSError):
            continue
        low = name.lower()
        if not name or low in HIDDEN or low == me:
            continue
        if WINDOWS and path.lower().startswith(os.environ.get("SystemRoot", r"C:\Windows").lower()):
            continue  # Windows' own services
        found.setdefault(low, name)
    return sorted(found.values(), key=str.lower)


class SplitMixin:
    """Mixed into ui.App."""

    def split(self) -> tuple:
        """(mode, program names). An empty list means there is nothing to split."""
        mode, apps = self.settings["split_mode"], tuple(self.settings["split_apps"] or ())
        return (mode, apps) if mode in ("exclude", "include") and apps else ("off", ())

    def active_protocol(self) -> tuple:
        """(protocol, port) to connect with. Windows' IKEv2 carries the whole computer, so with
        apps split the best other protocol of the test is used."""
        protocol = self.settings["protocol"]
        if protocol == "ikev2" and self.split()[0] != "off":
            return self.settings["fallback"] or "proxy", self.settings["fallback_port"]
        return protocol, self.settings["port"]

    def split_label(self) -> str:
        mode, apps = self.split()
        return MODES[mode] if mode == "off" else f"{MODES[mode]} ({len(apps)})"

    async def show_split(self, _e=None) -> None:
        running = await asyncio.to_thread(running_programs)
        chosen = set(self.settings["split_apps"] or ())
        mode = ft.RadioGroup(
            value=self.settings["split_mode"],
            content=ft.Column([ft.Radio(value=k, label=v) for k, v in MODES.items()], spacing=0))
        rows = ft.ListView(height=220, spacing=0)
        typed = ft.TextField(hint_text="Program file, e.g. chrome.exe" if WINDOWS else "Program file name",
                             dense=True, border_radius=10, border_color=LINE, expand=True)

        def tick(e) -> None:
            (chosen.add if e.control.value else chosen.discard)(e.control.data)

        def fill() -> None:
            names = sorted(chosen, key=str.lower) + [n for n in running if n not in chosen]
            rows.controls = [ft.Checkbox(label=n, data=n, value=n in chosen, on_change=tick) for n in names]

        def add(_e) -> None:
            name = os.path.basename((typed.value or "").strip().strip('"'))
            if name and name.lower() not in HIDDEN:
                chosen.add(name)
                typed.value = ""
                fill()
                dialog.update()

        def save(_e) -> None:
            self.page.pop_dialog()
            self.settings.put("split_apps", sorted(chosen, key=str.lower))
            self.settings.put("split_mode", mode.value or "off")
            self.split_text.value = self.split_label()
            self.protocol_text.value = self.protocol_label()
            self.page.update()
            if self.state in ("connecting", "connected", "reconnecting"):
                self.toast("Disconnect and connect again to apply the change.")

        typed.on_submit = add
        fill()
        note = "Programs must be open to appear in the list, or type the file name."
        if "ikev2" in protocols.AVAILABLE:
            note += " IKEv2 can’t split by app, so the next best protocol is used instead."
        dialog = ft.AlertDialog(
            title=ft.Text("Apps and the VPN"),
            content=ft.Column([mode, ft.Row([typed, ft.IconButton(ft.Icons.ADD, on_click=add)]), rows,
                               muted(note, 11)],
                              tight=True, spacing=10, width=320),
            actions=[ft.TextButton("Cancel", on_click=lambda _e: self.page.pop_dialog()),
                     ft.FilledButton("Save", on_click=save)])
        self.page.show_dialog(dialog)
