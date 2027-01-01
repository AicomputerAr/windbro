"""IKEv2 through the VPN client that is built into Windows (sing-box has no IKEv2).

The connection is a normal Windows VPN entry named "WindBro IKEv2": Windows carries all of the
computer's traffic, so there is no engine process and no local listener while it is up.
"""
from __future__ import annotations

import ctypes
import logging
import os
import select
import socket
import struct
import subprocess
import time
from dataclasses import dataclass

import net_utils
from platform_utils import NO_WINDOW, WINDOWS

log = logging.getLogger("ikev2")

NAME = "WindBro IKEv2"

# the encryption settings Windscribe publishes for the Windows client
CREATE = f"""$ErrorActionPreference = 'Stop'
Remove-VpnConnection -Name '{NAME}' -Force -ErrorAction SilentlyContinue
Add-VpnConnection -Name '{NAME}' -ServerAddress $env:WINDBRO_SERVER -TunnelType Ikev2 `
  -AuthenticationMethod Eap -EncryptionLevel Maximum -RememberCredential -Force
Set-VpnConnectionIPsecConfiguration -ConnectionName '{NAME}' -AuthenticationTransformConstants GCMAES256 `
  -CipherTransformConstants GCMAES256 -EncryptionMethod AES256 -IntegrityCheckMethod SHA256 `
  -DHGroup ECP384 -PfsGroup ECP384 -Force
"""


def _hello(spi: bytes) -> bytes:
    """The first IKEv2 message (IKE_SA_INIT). Any server that hears it answers, if only to refuse."""
    def payload(next_type: int, body: bytes) -> bytes:
        return struct.pack(">BBH", next_type, 0, 4 + len(body)) + body

    # AES-GCM-256, SHA-256 / SHA-512, and the usual key exchange groups
    wanted = [(1, 20, 256), (2, 5, 0), (2, 7, 0), (4, 31, 0), (4, 19, 0), (4, 20, 0), (4, 14, 0)]
    transforms = b""
    for i, (kind, number, bits) in enumerate(wanted):
        attribute = struct.pack(">HH", 0x800E, bits) if bits else b""
        transforms += struct.pack(">BBHBBH", 0 if i == len(wanted) - 1 else 3, 0, 8 + len(attribute),
                                  kind, 0, number) + attribute
    proposal = struct.pack(">BBHBBBB", 0, 0, 8 + len(transforms), 1, 1, 0, len(wanted)) + transforms
    body = (payload(34, proposal)                                   # security association, then
            + payload(40, struct.pack(">HH", 31, 0) + os.urandom(32))  # key exchange, then
            + payload(0, os.urandom(32)))                           # nonce
    return spi + bytes(8) + struct.pack(">BBBBII", 33, 0x20, 34, 0x08, 0, 28 + len(body)) + body


def probe(ip: str, timeout: float = 2.5, ports: tuple = (500, 4500)) -> int | None:
    """Milliseconds until [ip] answers IKEv2, or None. A few seconds here save a long silent dial."""
    spi = os.urandom(8)
    hello = _hello(spi)
    sockets: dict = {}
    try:
        for port in ports:
            s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            s.setblocking(False)
            s.connect((ip, port))
            sockets[s] = bytes(4) if port == 4500 else b""  # the marker IKE carries on 4500
        started = time.monotonic()
        sends = [0.0, 1.0]  # once more, in case the first was lost
        while (passed := time.monotonic() - started) < timeout:
            if sends and passed >= sends[0]:
                sends.pop(0)
                for s, marker in sockets.items():
                    try:
                        s.send(marker + hello)
                    except OSError:
                        pass
            ready = select.select(list(sockets), [], [], 0.1)[0]
            for s in ready:
                try:
                    reply = s.recv(4096)[len(sockets[s]):]
                except OSError:  # "port unreachable": nobody there
                    sockets.pop(s)
                    s.close()
                    continue
                if len(reply) >= 28 and reply[:8] == spi and reply[19] & 0x20:
                    return max(1, round((time.monotonic() - started) * 1000))
            if not sockets:
                break
        return None
    except OSError:
        return None
    finally:
        for s in sockets:
            s.close()


@dataclass
class IkeTunnel:
    host: str
    username: str
    password: str

    def close(self) -> None:  # same shape as protocols.Tunnel; disconnect() ends the VPN itself
        pass


def _run(args: list, timeout: float, env: dict | None = None) -> subprocess.CompletedProcess:
    try:
        return subprocess.run(args, capture_output=True, text=True, errors="replace", timeout=timeout,
                              env=env, creationflags=NO_WINDOW)
    except subprocess.TimeoutExpired as e:
        raise OSError(f"{args[0]} did not answer in {timeout:.0f} s") from e


def _last_lines(done: subprocess.CompletedProcess) -> str:
    lines = [x.strip() for x in (done.stdout + "\n" + done.stderr).splitlines() if x.strip()]
    return " | ".join(lines[:4])[:300]


def create(host: str) -> None:
    done = _run(["powershell", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass",
                 "-Command", CREATE], 60, {**os.environ, "WINDBRO_SERVER": host})
    if done.returncode != 0:
        raise OSError("Windows could not create the IKEv2 connection: " + _last_lines(done))


class _DialParams(ctypes.Structure):
    """RASDIALPARAMSW from ras.h, which packs to 4 bytes. Text is UTF-16."""
    _pack_ = 4
    _fields_ = [("dwSize", ctypes.c_uint32), ("szEntryName", ctypes.c_uint16 * 257),
                ("szPhoneNumber", ctypes.c_uint16 * 129), ("szCallbackNumber", ctypes.c_uint16 * 129),
                ("szUserName", ctypes.c_uint16 * 257), ("szPassword", ctypes.c_uint16 * 257),
                ("szDomain", ctypes.c_uint16 * 16), ("dwSubEntry", ctypes.c_uint32),
                ("dwCallbackId", ctypes.c_size_t), ("dwIfIndex", ctypes.c_uint32)]


def _wide(text: str, size: int):
    raw = text.encode("utf-16-le")
    if len(raw) // 2 >= size:
        raise OSError("The IKEv2 login is too long for Windows.")
    return (ctypes.c_uint16 * size).from_buffer_copy(raw.ljust(size * 2, b"\0"))


def dial(name: str, username: str, password: str) -> tuple:
    """RasDial with the login handed over directly: (error code, message). 0 = connected.

    The rasdial command can't pass a login to an EAP connection (error 703)."""
    ras = ctypes.WinDLL("rasapi32")
    ras.RasDialW.argtypes = [ctypes.c_void_p, ctypes.c_wchar_p, ctypes.c_void_p, ctypes.c_uint32,
                             ctypes.c_void_p, ctypes.POINTER(ctypes.c_void_p)]
    ras.RasHangUpW.argtypes = [ctypes.c_void_p]
    ras.RasGetErrorStringW.argtypes = [ctypes.c_uint32, ctypes.c_wchar_p, ctypes.c_uint32]
    params = _DialParams()
    params.szEntryName = _wide(name, 257)
    params.szUserName = _wide(username, 257)
    params.szPassword = _wide(password, 257)
    full = ctypes.sizeof(params)
    for size in (full, full - 4):  # without dwIfIndex, should Windows reject the newer layout (632)
        params.dwSize = size
        handle = ctypes.c_void_p()
        code = ras.RasDialW(None, None, ctypes.byref(params), 0, None, ctypes.byref(handle))
        if code and handle:
            ras.RasHangUpW(handle)  # a failed dial still has to be closed
        if code != 632:
            break
    message = ctypes.create_unicode_buffer(256)
    if code:
        ras.RasGetErrorStringW(code, message, 256)
    return code, message.value


def connect(tunnel: IkeTunnel) -> None:
    if not WINDOWS:
        raise OSError("IKEv2 is available on Windows and Android only.")
    disconnect()
    create(tunnel.host)
    code, message = dial(NAME, tunnel.username, tunnel.password)
    if code:
        disconnect()
        raise OSError(f"IKEv2 failed (Windows error {code}): {message}")
    net_utils.system_route = True  # our own checks now go through the VPN like everything else


def disconnect() -> None:
    """Safe to call when nothing is connected."""
    net_utils.system_route = False
    if not WINDOWS:
        return
    try:
        _run(["rasdial", NAME, "/disconnect"], 20)
    except OSError as e:
        log.warning("Could not disconnect IKEv2: %s", e)


def connected() -> bool:
    try:
        return NAME in _run(["rasdial"], 10).stdout
    except OSError:
        return True  # unknown: don't tear a working connection down


def remove() -> None:
    _run(["powershell", "-NoProfile", "-NonInteractive", "-Command",
          f"Remove-VpnConnection -Name '{NAME}' -Force -ErrorAction SilentlyContinue"], 30)
