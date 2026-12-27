"""Flet screens for the ARM features: the account list, and the Windscribe app tools."""
from __future__ import annotations

import asyncio
import logging
from datetime import datetime

import flet as ft

from accounts import Account
from arm_tools import ArmTools
from captcha import show_captcha
from platform_utils import WINDOWS
from style import ACCENT, BAD, LINE, card, muted
from quota import fmt_bytes, remaining
from windscribe_api import ApiError

log = logging.getLogger("arm")
TAG_COLOURS = {"ok": ACCENT, "err": BAD, "cmd": ft.Colors.PRIMARY,
               "info": ft.Colors.ON_SURFACE_VARIANT, "out": ft.Colors.ON_SURFACE}


class ArmScreensMixin:
    """Mixed into ui.App together with MultiAccountMixin."""

    def _header(self, title: str, *extra) -> ft.Row:
        return ft.Row([ft.IconButton(ft.Icons.ARROW_BACK, tooltip="Back", on_click=self.go_back),
                       ft.Text(title, size=22, weight=ft.FontWeight.W_600, expand=True), *extra])

    def go_back(self, _e=None) -> None:
        self.screen(self.settings_screen if self.sess else self.login)

    def build_arm(self) -> None:
        self.tools = ArmTools(lambda: self.settings["cli_folder"],
                              lambda msg, tag="info": self.q.put(("armlog", (msg, tag))))

        # widgets placed on the home and settings screens
        self.quota_text = ft.Text(size=14, weight=ft.FontWeight.W_600)
        self.quota_note = muted(size=11)
        self.quota_bar = ft.ProgressBar(value=0, bar_height=3, color=ACCENT, bgcolor=LINE)
        self.warn_at = ft.Dropdown(
            width=130, border_radius=12, border_color=LINE, dense=True,
            value=str(self.settings["warn_mb"]),
            options=[ft.DropdownOption(key=str(n), text=f"{n} MB") for n in (200, 500, 1000, 2000)],
            on_select=self.warn_changed)

        # accounts screen
        self.account_list = ft.ListView(expand=True, spacing=10)
        self.back_btn = ft.IconButton(ft.Icons.ARROW_BACK, tooltip="Back", on_click=lambda _e: self.screen(self.login))
        self.accounts_screen = ft.Column(
            [ft.Row([self.back_btn,
                     ft.Text("Accounts", size=22, weight=ft.FontWeight.W_600, expand=True),
                     ft.IconButton(ft.Icons.REFRESH, tooltip="Check data left on all", on_click=self.check_all),
                     ft.IconButton(ft.Icons.UPLOAD_FILE, tooltip="Import arm_data.json", on_click=self.import_arm),
                     ft.IconButton(ft.Icons.PERSON_ADD_ALT, tooltip="Add account",
                                   on_click=lambda _e: self.sign_in_dialog(None))]),
             self.account_list],
            horizontal_alignment=ft.CrossAxisAlignment.STRETCH, spacing=10, expand=True, visible=False)

        # tools screen (Windows: it drives the official Windscribe app)
        self.cli_path = ft.TextField(label="Windscribe folder", value=self.settings["cli_folder"],
                                     expand=True, border_radius=12, border_color=LINE, on_change=self.cli_typed)
        self.cli_dot = ft.Icon(ft.Icons.CIRCLE, size=12)
        self.output = ft.ListView(expand=True, spacing=2, auto_scroll=True)
        self.tools_screen = ft.Column(
            [self._header("Windscribe app tools"),
             ft.Row([self.cli_dot, self.cli_path,
                     ft.IconButton(ft.Icons.FOLDER_OPEN, tooltip="Choose folder", on_click=self.choose_cli)]),
             ft.Row([ft.OutlinedButton("Open", icon=ft.Icons.PLAY_ARROW,
                                       on_click=lambda _e: self.run_tool(self.tools.open_app)),
                     ft.OutlinedButton("Clean", icon=ft.Icons.CLEANING_SERVICES, on_click=self.confirm_clean),
                     ft.OutlinedButton("Logout", icon=ft.Icons.LOGOUT,
                                       on_click=lambda _e: self.run_tool(self.tools.logout))],
                    alignment=ft.MainAxisAlignment.CENTER),
             muted("These act on the official Windscribe app, not on this app’s connection.", 11),
             ft.Row([ft.Text("Output", weight=ft.FontWeight.W_600, expand=True),
                     ft.TextButton("Clear", on_click=self.clear_output)]),
             card(self.output, expand=True, padding=10)],
            horizontal_alignment=ft.CrossAxisAlignment.CENTER, spacing=10, expand=True, visible=False)

    # ---------- accounts screen ----------
    def show_accounts(self, _e=None) -> None:
        self.back_btn.visible = self.sess is None  # otherwise the tab bar is there
        self.accounts_screen.visible = True
        self.screen(self.accounts_screen)
        self.render_accounts()

    def warn_changed(self, e) -> None:
        self.settings.put("warn_mb", int(e.control.value))
        self.warned.clear()
        self.check_now.set()

    def data_label(self, acc: Account) -> str:
        if not acc.signed_in:
            return "Not signed in"
        if acc.traffic_max is not None and acc.traffic_max < 0:
            return "Unlimited data"
        left = remaining(acc.traffic_used, acc.traffic_max)
        when = datetime.fromtimestamp(acc.checked_at).strftime("%H:%M") if acc.checked_at else "?"
        return "Signed in" if left is None else f"{fmt_bytes(left)} left (checked {when})"

    def account_card(self, n: int, acc: Account) -> ft.Container:
        active = self.current is not None and acc.uid == self.current.uid and self.sess is not None
        left = remaining(acc.traffic_used, acc.traffic_max)
        rows = [ft.Row([
            ft.Column([ft.Text(acc.user or f"Account {n}", weight=ft.FontWeight.W_600),
                       muted(("In use  •  " if active else "") + self.data_label(acc))],
                      spacing=0, expand=True),
            ft.IconButton(ft.Icons.DELETE_OUTLINE, tooltip="Remove", disabled=active,
                          on_click=lambda _e: self.confirm_remove(acc))])]
        if acc.signed_in and left is not None and acc.traffic_max:
            rows.append(ft.ProgressBar(value=left / acc.traffic_max, bar_height=3, bgcolor=LINE,
                                       color=BAD if left <= self.threshold() else ACCENT))
        buttons = []
        if not active:
            buttons += [ft.FilledButton("Use", on_click=lambda _e: self.page.run_task(self.use_clicked, acc)),
                        ft.OutlinedButton("Sign in", on_click=lambda _e: self.sign_in_dialog(acc))]
        if WINDOWS:
            buttons.append(ft.TextButton("App login", tooltip="Log in the Windscribe app (windscribe-cli)",
                                         on_click=lambda _e: self.cli_login(n, acc)))
        if buttons:
            rows.append(ft.Row(buttons, wrap=True))
        return card(ft.Column(rows, spacing=8), highlight=active)

    def confirm_remove(self, acc: Account) -> None:
        def yes(_e):
            self.page.pop_dialog()
            self.page.run_task(self.remove_account, acc)

        self.page.show_dialog(ft.AlertDialog(
            title=ft.Text(f"Remove {acc.user}?"), content=ft.Text("Its saved login is deleted from this computer."),
            actions=[ft.TextButton("Cancel", on_click=lambda _e: self.page.pop_dialog()),
                     ft.FilledButton("Remove", on_click=yes)]))

    def render_accounts(self) -> None:
        if not self.accounts_screen.visible:
            return
        self.account_list.controls = [self.account_card(n, a) for n, a in enumerate(self.vault.accounts, 1)]
        if not self.vault.accounts:
            self.account_list.controls = [muted("No accounts yet. Add one with the button above.", 13)]
        self.page.update()

    async def use_clicked(self, acc: Account) -> None:
        if not self.sess:  # nothing signed in yet: just open this account
            try:
                result = await asyncio.to_thread(self.open_account, acc)
            except Exception as e:  # noqa: BLE001
                return self.toast(str(e))
            sess, creds, _ = result
            self.store_session(sess, creds)
            return self.signed_in(*result)
        self.screen(self.main)  # the progress shows there
        await self.switch_account(acc.uid)

    async def remove_account(self, acc: Account) -> None:
        session = acc.session_auth_hash
        self.vault.remove(acc)
        self.render_accounts()
        if session:
            try:
                await asyncio.to_thread(self.api_call, "delete_session", session)
            except Exception:  # noqa: BLE001
                log.warning("Could not end the removed account's session", exc_info=True)

    async def check_all(self, _e=None) -> None:
        limit = asyncio.Semaphore(4)

        async def one(acc):
            async with limit:
                try:
                    sess = await asyncio.to_thread(self.api_call, "get_session", acc.session_auth_hash)
                    self.note_usage(acc, sess)
                except (ApiError, OSError, ValueError) as e:
                    log.warning("Could not check %s: %s", acc.user, e)

        await asyncio.gather(*(one(a) for a in list(self.vault.accounts) if a.signed_in))
        self.render_accounts()
        self.check_now.set()

    async def import_arm(self, _e=None) -> None:
        try:
            files = await ft.FilePicker().pick_files(dialog_title="Choose ARM's arm_data.json",
                                                     allowed_extensions=["json"],
                                                     file_type=ft.FilePickerFileType.CUSTOM)
            if not files:
                return
            added = self.vault.import_arm(files[0].path)
        except Exception as e:  # noqa: BLE001
            log.exception("Import failed")
            return self.toast(f"Import failed: {e}")
        self.render_accounts()
        self.toast(f"Imported {added} account(s). Press Sign in on each one once.")

    # ---------- signing in to a saved account (keeps the current connection) ----------
    def sign_in_dialog(self, acc: Account | None) -> None:
        """acc None adds a new account. The current connection is left alone."""
        user = ft.TextField(label="Username", value=acc.user if acc else "")
        pw = ft.TextField(label="Password", value=acc.password if acc else "", password=True,
                          can_reveal_password=True)
        code = ft.TextField(label="2FA code (if enabled)")
        email = ft.TextField(label="Email (optional)", value=acc.email if acc else "")
        keep = ft.Checkbox(label="Keep the password on this computer", value=bool(acc and acc.password))

        def go(_e):
            if not (user.value or "").strip() or not pw.value:
                return
            self.page.pop_dialog()
            self.page.run_task(self.add_session, acc, user.value.strip(), pw.value,
                               (code.value or "").strip() or None, (email.value or "").strip(), bool(keep.value))

        self.page.show_dialog(ft.AlertDialog(
            title=ft.Text("Sign in" if acc else "Add account"),
            content=ft.Column([user, pw, code, email, keep], tight=True, width=300),
            actions=[ft.TextButton("Cancel", on_click=lambda _e: self.page.pop_dialog()),
                     ft.FilledButton("Sign in", on_click=go)]))

    async def add_session(self, acc, user, pw, code, email, keep) -> None:
        try:
            tok = await asyncio.to_thread(self.api_call, "request_auth_token", user, pw)
        except Exception as e:  # noqa: BLE001
            log.exception("Sign-in failed")
            return self.toast(str(e))

        async def finish(solution=None, xs=None, ys=None):
            def work():
                sess = self.api_call("create_session", user, pw, tok.token, solution, xs, ys, code)
                if not sess.session_auth_hash:
                    raise ApiError("Sign-in returned no session.")
                return sess, self.api_call("get_server_credentials", sess.session_auth_hash)
            try:
                sess, creds = await asyncio.to_thread(work)
            except Exception as e:  # noqa: BLE001
                log.exception("Sign-in failed")
                return self.toast(str(e))
            if acc:
                acc.user = user
            saved = self.remember(sess, creds, acc.uid if acc else None)
            saved.email, saved.password = email, pw if keep else ""
            self.vault.save()
            self.render_accounts()
            self.toast(f"{sess.username} is ready.")

        if not tok.captcha:
            return await finish()
        show_captcha(self.page, tok.captcha, lambda s, xs, ys: self.page.run_task(finish, s, xs, ys),
                     lambda: self.toast("Sign-in cancelled."))

    # ---------- tools screen ----------
    def show_tools(self, _e=None) -> None:
        self.screen(self.tools_screen)
        self.refresh_cli_status()

    def refresh_cli_status(self) -> None:
        self.cli_dot.color = ACCENT if self.tools.cli_found() else BAD
        self.page.update()

    def cli_typed(self, e) -> None:
        self.settings.put("cli_folder", e.control.value or "")
        self.refresh_cli_status()

    async def choose_cli(self, _e=None) -> None:
        folder = await ft.FilePicker().get_directory_path(
            dialog_title="Select the folder containing windscribe-cli.exe")
        if folder:
            self.cli_path.value = folder
            self.settings.put("cli_folder", folder)
            self.refresh_cli_status()

    def run_tool(self, fn, *args) -> None:
        self.page.run_task(asyncio.to_thread, fn, *args)

    def cli_login(self, n: int, acc: Account) -> None:
        self.show_tools()
        if not acc.user or not acc.password:
            return self.arm_log(f"Account {n}: fill in user and password first.", "err")
        self.run_tool(self.tools.login, f"Account {n}", acc.user, acc.password)

    def confirm_clean(self, _e=None) -> None:
        def go(_e):
            self.page.pop_dialog()
            self.run_tool(self.tools.clean)

        self.page.show_dialog(ft.AlertDialog(
            title=ft.Text("Clean the Windscribe app?"),
            content=ft.Text("This quits Windscribe and deletes its settings and sign-in for this "
                            "Windows user. This app’s accounts are not touched."),
            actions=[ft.TextButton("Cancel", on_click=lambda _e: self.page.pop_dialog()),
                     ft.FilledButton("Clean", on_click=go)]))

    def arm_log(self, msg: str, tag: str = "info") -> None:
        self.output.controls.append(ft.Text(f"[{datetime.now():%H:%M:%S}] {msg}", size=11, selectable=True,
                                            font_family="Consolas", color=TAG_COLOURS.get(tag)))
        del self.output.controls[:-300]  # keep the list light
        if self.tools_screen.visible:
            self.output.update()

    def clear_output(self, _e=None) -> None:
        self.output.controls.clear()
        self.page.update()
