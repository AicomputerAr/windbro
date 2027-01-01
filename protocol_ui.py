"""The automatic protocol test on screen: run before the first connection, or again from Settings."""
from __future__ import annotations

import asyncio
import logging
import threading
import time

import flet as ft

import benchmark
import protocols
from accounts import _dpapi
from engine import ConnectTarget
from paths import APP_DIR, ENGINE_EXE, LOG_DIR
from style import ACCENT, LINE, MUTED, muted

log = logging.getLogger("protocol")

ESTIMATE = "Usually takes 1 to 3 minutes"


class ProtocolMixin:
    """Mixed into ui.App."""

    def init_protocols(self) -> None:
        self.keys = protocols.KeyStore(APP_DIR / "wireguard.bin", _dpapi,
                                       lambda: protocols.engine_keypair(str(ENGINE_EXE)))
        self.testing = False

    def provider(self, sess, creds) -> protocols.Provider:
        return protocols.Provider(self.api_call, sess, creds, self.keys,
                                  (self.settings["net_mode"], self.settings["last_mode"]))

    def make_target(self, label: str, dc, sess, creds) -> ConnectTarget:
        """How to reach [dc] with the protocol the test chose."""
        protocol, port = self.active_protocol()
        split = self.split()
        if protocol not in protocols.AVAILABLE or protocol == "proxy":
            return ConnectTarget(label, dc.tunnel_hostnames, creds, split=split)
        provider = self.provider(sess, creds)
        return ConnectTarget(label, dc.tunnel_hostnames, creds, protocol,
                             lambda node: provider.tunnel(protocol, dc, node, port), split)

    def protocol_label(self) -> str:
        return protocols.LABELS.get(self.active_protocol()[0], "Chosen at the first connection")

    def test_servers(self) -> list:
        """The four servers with the lowest ping (or the first four if none replied)."""
        every = [(f"{country}, {d.display_name}", d) for country, dcs in self.usable.items() for d in dcs]
        every.sort(key=lambda item: self.pings.get(item[1].id) or float("inf"))
        first = every[:benchmark.SERVERS]
        # a second group from other countries, used only if the first gets nothing through
        seen = {name.split(",")[0] for name, _ in first}
        spare: list = []
        for name, dc in every[benchmark.SERVERS:]:
            if name.split(",")[0] not in seen:
                seen.add(name.split(",")[0])
                spare.append((name, dc))
        return first + spare[:benchmark.SERVERS]

    async def retest_clicked(self, _e=None) -> None:
        if self.state in ("connecting", "connected", "reconnecting"):
            return self.toast("Disconnect first, then run the test.")
        if not ENGINE_EXE.is_file():
            return self.toast("The connection engine is not installed yet. Press Connect once.")
        await self.choose_protocol(first=False)

    async def choose_protocol(self, first: bool = True) -> bool:
        """Test everything and remember the winner. False if cancelled or nothing worked."""
        if self.testing or not self.sess:
            return False
        self.testing = True
        cancel = threading.Event()
        state = {"done": 0.0, "text": "Measuring ping…"}
        bar = ft.ProgressBar(value=None, color=ACCENT, bgcolor=LINE, bar_height=4)
        step = muted(state["text"])
        clock = ft.Text("", size=12, color=MUTED)
        why = ("This test runs because it is your first connection." if first
               else "Testing again to pick the best protocol for this network.")
        dialog = ft.AlertDialog(
            modal=True, title=ft.Text("Finding the best protocol"),
            content=ft.Column([
                ft.Text(why, size=14),
                muted("Every protocol is tried on your 4 closest servers with real YouTube requests. "
                      f"{ESTIMATE} and uses roughly 40 MB. The result is saved."),
                muted("Near the end, IKEv2 moves the whole computer onto the VPN for a few seconds "
                      "at a time." if "ikev2" in protocols.AVAILABLE else ""),
                ft.Row([ft.ProgressRing(width=18, height=18, stroke_width=2, color=ACCENT), step]),
                bar, clock], tight=True, spacing=12, width=320),
            actions=[ft.TextButton("Cancel", on_click=lambda _e: cancel.set())])
        self.page.show_dialog(dialog)
        started = time.monotonic()
        attempt = self.attempt

        def progress(done, text):
            state["done"], state["text"] = done, text

        def work(servers):
            sess, creds = self.sess, self.creds
            return benchmark.run(str(ENGINE_EXE), self.provider(sess, creds), servers, progress,
                                 lambda: cancel.is_set() or self.attempt != attempt)

        problem = ""
        try:
            while self.scanning and not cancel.is_set():
                await asyncio.sleep(0.3)
            if cancel.is_set():
                return False
            job = asyncio.create_task(asyncio.to_thread(work, self.test_servers()))
            while not job.done():
                await asyncio.wait([job], timeout=0.5)
                spent = time.monotonic() - started
                step.value = "Cancelling…" if cancel.is_set() else state["text"]
                bar.value = state["done"] or None
                left = ""
                if state["done"] >= 0.3:
                    seconds = spent / state["done"] * (1 - state["done"])
                    left = f"  ·  about {max(10, round(seconds / 10) * 10)} s left"
                clock.value = f"{int(spent) // 60}:{int(spent) % 60:02d}{left}"
                dialog.update()
            results = job.result()
            text = benchmark.report(results)
            (LOG_DIR / "protocol-test.txt").write_text(text, encoding="utf-8")
            winner = benchmark.best(results)
            chosen = winner.protocol
        except benchmark.Cancelled:
            return False
        except benchmark.NothingWorks as e:
            problem = f"{e} Details: {LOG_DIR / 'protocol-test.txt'}"
        except Exception as e:  # noqa: BLE001
            log.exception("Protocol test failed")
            problem = f"The protocol test failed: {e}"
        finally:
            self.testing = False
            dialog.open = False  # not pop_dialog: something else may have opened on top
            self.page.update()
        if problem:
            self.toast(problem)
            return False

        self.settings.put("protocol", chosen)
        self.settings.put("port", winner.port)
        other = benchmark.runner_up(results)
        self.settings.put("fallback", other.protocol if other else "")
        self.settings.put("fallback_port", other.port if other else 0)
        self.protocol_text.value = self.protocol_label()
        self.toast(f"Best protocol for this network: {protocols.LABELS[chosen]}")
        self.page.update()
        return True
