"""One look for every screen, the same as the Android app: flat, neutral, one green accent."""
from __future__ import annotations

import flet as ft

ACCENT, BAD, WARN = "#12B580", "#E5645F", "#D9A441"
_PALETTES = {  # ink, paper, raised, line, muted
    True: ("#F2F2F0", "#0A0B0E", "#121317", "#23252B", "#8B8E96"),
    False: ("#141518", "#F7F7F5", "#FFFFFF", "#E4E4E0", "#6B6E75"),
}
# names that follow the light / dark theme on their own
INK = ft.Colors.PRIMARY
PAPER = ft.Colors.ON_PRIMARY
RAISED = ft.Colors.SURFACE_CONTAINER
LINE = ft.Colors.OUTLINE_VARIANT
MUTED = ft.Colors.ON_SURFACE_VARIANT


def theme(dark: bool, font: str | None) -> ft.Theme:
    ink, paper, raised, line, muted = _PALETTES[dark]
    return ft.Theme(
        font_family=font,
        scaffold_bgcolor=paper,
        color_scheme=ft.ColorScheme(
            primary=ink, on_primary=paper, secondary_container=line, on_secondary_container=ink,
            surface=paper, on_surface=ink, on_surface_variant=muted, outline=muted,
            outline_variant=line, surface_container=raised, surface_container_low=raised,
            surface_container_high=raised, surface_container_highest=line))


def muted(text: str = "", size: int = 12, **kw) -> ft.Text:
    return ft.Text(text, size=size, color=MUTED, **kw)


def card(content, *, highlight: bool = False, **kw) -> ft.Container:
    kw.setdefault("padding", 14)
    return ft.Container(content, border_radius=14, bgcolor=RAISED,
                        border=ft.Border.all(1, ACCENT if highlight else LINE), **kw)


def rule() -> ft.Divider:
    return ft.Divider(height=1, thickness=1, color=LINE)


def heading(text: str, *actions) -> ft.Row:
    return ft.Row([ft.Text(text, size=22, weight=ft.FontWeight.W_600, expand=True), *actions])
