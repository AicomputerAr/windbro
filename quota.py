"""How much data is left, how often to check, and which account to switch to. No I/O here."""
from __future__ import annotations

from typing import Optional

MB = 1024 ** 2
GB = 1024 ** 3


def remaining(used: int, maximum: Optional[int]) -> Optional[int]:
    """Bytes left; None if unlimited or unknown."""
    if maximum is None or maximum < 0:
        return None
    return max(0, maximum - used)


def fmt_bytes(n: int) -> str:
    return f"{n / GB:.2f} GB" if n >= GB else f"{n / MB:.0f} MB"


def poll_interval(left: Optional[int], threshold: int) -> int:
    """Seconds between server checks: rarely while there is plenty, often near the limit."""
    if left is None:
        return 600
    if left > threshold + GB:
        return 120
    if left > threshold + 300 * MB:
        return 45
    return 20


class Usage:
    """The usage figure of the account in use. Only the server's numbers are ever shown or acted on.

    Traffic seen on this PC is not the same as traffic Windscribe bills (the adapter can see one
    byte more than once), so it is never subtracted. It only says when asking again is worthwhile."""

    RECHECK_AFTER = 100 * MB

    def __init__(self) -> None:
        self.reset()

    def reset(self) -> None:
        self.used = self.maximum = None
        self.traffic = 0

    def server(self, used: int, maximum: int) -> None:
        self.used, self.maximum, self.traffic = used, maximum, 0

    def saw_traffic(self, n: int) -> bool:
        """True once enough has moved since the last server figure to be worth asking again."""
        self.traffic += max(0, n)
        return self.traffic >= self.RECHECK_AFTER

    def left(self) -> Optional[int]:
        return None if self.used is None else remaining(self.used, self.maximum)


def find_server(usable: dict, country: str, dc_id: int) -> tuple:
    """(country, datacenter, exact). The same server if this account has it, else another city in
    the same country, else (None, None, False). usable: {country: [datacenters]}."""
    for name, dcs in usable.items():
        for d in dcs:
            if d.id == dc_id:
                return name, d, True
    dcs = usable.get(country)
    return (country, dcs[0], False) if dcs else (None, None, False)
