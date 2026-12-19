"""Opt-in same-Wi-Fi remote pairing server with cryptographic PIN and inline QR SVG."""

from __future__ import annotations

import ipaddress
import secrets
import socket
import threading
import time
from http.cookies import SimpleCookie
from http.server import ThreadingHTTPServer
from typing import Any

_HTTP_SCHEME = "http"
_COOKIE_NAME = "helx_remote_session"

# GF(256) tables for QR Reed-Solomon (primitive polynomial 0x11D).
_GF_EXP = [0] * 512
_GF_LOG = [0] * 256
_x = 1
for _i in range(255):
    _GF_EXP[_i] = _x
    _GF_LOG[_x] = _i
    _x <<= 1
    if _x & 0x100:
        _x ^= 0x11D
for _i in range(255, 512):
    _GF_EXP[_i] = _GF_EXP[_i - 255]

# Version configs for ECC Level L (single block for versions 2 and 3).
_QR_VERSIONS: tuple[dict[str, Any], ...] = (
    {"version": 2, "size": 25, "data_cw": 34, "ecc_cw": 10, "align": 18, "max_bytes": 32},
    {"version": 3, "size": 29, "data_cw": 55, "ecc_cw": 15, "align": 22, "max_bytes": 53},
)

# Precomputed 15-bit format string for ECC Level L (01) and Mask 0 (000).
_FORMAT_L_MASK0 = 0x77C4


def _gf_mul(a: int, b: int) -> int:
    if a == 0 or b == 0:
        return 0
    return _GF_EXP[_GF_LOG[a] + _GF_LOG[b]]


def _rs_generator(degree: int) -> list[int]:
    poly = [1]
    for i in range(degree):
        factor = [1, _GF_EXP[i]]
        result = [0] * (len(poly) + 1)
        for j, coeff in enumerate(poly):
            result[j] ^= _gf_mul(coeff, factor[0])
            result[j + 1] ^= _gf_mul(coeff, factor[1])
        poly = result
    return poly


def _rs_encode(data: list[int], ecc_count: int) -> list[int]:
    gen = _rs_generator(ecc_count)
    rem = list(data) + [0] * ecc_count
    for i in range(len(data)):
        lead = rem[i]
        if lead != 0:
            for j in range(1, len(gen)):
                rem[i + j] ^= _gf_mul(gen[j], lead)
    return rem[len(data) :]


def build_qr_matrix(text: str) -> list[list[int]]:
    """Encode a short UTF-8 URL into a standards-compliant QR matrix (Level L)."""
    raw = text.encode("utf-8")
    spec = None
    for candidate in _QR_VERSIONS:
        if len(raw) <= candidate["max_bytes"]:
            spec = candidate
            break
    if spec is None:
        raw = raw[: _QR_VERSIONS[-1]["max_bytes"]]
        spec = _QR_VERSIONS[-1]

    # Byte mode indicator (0100) + 8-bit length + payload bytes.
    bits: list[int] = [0, 1, 0, 0]
    for shift in range(7, -1, -1):
        bits.append((len(raw) >> shift) & 1)
    for byte in raw:
        for shift in range(7, -1, -1):
            bits.append((byte >> shift) & 1)

    total_data_bits = spec["data_cw"] * 8
    terminator = min(4, total_data_bits - len(bits))
    bits.extend([0] * terminator)
    while len(bits) % 8 != 0:
        bits.append(0)

    data_codewords: list[int] = []
    for idx in range(0, len(bits), 8):
        val = 0
        for b in bits[idx : idx + 8]:
            val = (val << 1) | b
        data_codewords.append(val)

    pad_bytes = (0xEC, 0x11)
    pad_idx = 0
    while len(data_codewords) < spec["data_cw"]:
        data_codewords.append(pad_bytes[pad_idx % 2])
        pad_idx += 1

    ecc_codewords = _rs_encode(data_codewords, spec["ecc_cw"])
    all_codewords = data_codewords + ecc_codewords

    size = spec["size"]
    matrix: list[list[int]] = [[0] * size for _ in range(size)]
    reserved: list[list[bool]] = [[False] * size for _ in range(size)]

    def _set_module(r: int, c: int, val: int) -> None:
        matrix[r][c] = 1 if val else 0
        reserved[r][c] = True

    def _place_finder(top: int, left: int) -> None:
        for dr in range(-1, 8):
            for dc in range(-1, 8):
                r, c = top + dr, left + dc
                if 0 <= r < size and 0 <= c < size:
                    in_outer = 0 <= dr <= 6 and 0 <= dc <= 6
                    on_border = dr in (0, 6) or dc in (0, 6)
                    in_center = 2 <= dr <= 4 and 2 <= dc <= 4
                    _set_module(r, c, 1 if (in_outer and (on_border or in_center)) else 0)

    _place_finder(0, 0)
    _place_finder(0, size - 7)
    _place_finder(size - 7, 0)

    # Alignment pattern.
    align = spec["align"]
    for dr in range(-2, 3):
        for dc in range(-2, 3):
            on_edge = abs(dr) == 2 or abs(dc) == 2
            is_center = dr == 0 and dc == 0
            _set_module(align + dr, align + dc, 1 if (on_edge or is_center) else 0)

    # Timing patterns.
    for idx in range(8, size - 8):
        val = 1 if idx % 2 == 0 else 0
        if not reserved[6][idx]:
            _set_module(6, idx, val)
        if not reserved[idx][6]:
            _set_module(idx, 6, val)

    # Dark module + reserve format areas.
    _set_module(size - 8, 8, 1)
    for idx in range(9):
        if not reserved[8][idx]:
            reserved[8][idx] = True
        if not reserved[idx][8]:
            reserved[idx][8] = True
    for idx in range(size - 8, size):
        reserved[8][idx] = True
        reserved[idx][8] = True

    # Place data + ECC bits in zigzag columns with Mask 0 ((r + c) % 2 == 0).
    stream_bits: list[int] = []
    for cw in all_codewords:
        for shift in range(7, -1, -1):
            stream_bits.append((cw >> shift) & 1)

    bit_pos = 0
    upward = True
    col = size - 1
    while col > 0:
        if col == 6:
            col -= 1
        row_range = range(size - 1, -1, -1) if upward else range(size)
        for row in row_range:
            for offset in (0, -1):
                c = col + offset
                if not reserved[row][c]:
                    bit = stream_bits[bit_pos] if bit_pos < len(stream_bits) else 0
                    bit_pos += 1
                    if (row + c) % 2 == 0:
                        bit ^= 1
                    matrix[row][c] = bit
        col -= 2
        upward = not upward

    # Write 15-bit format information around top-left, top-right, and bottom-left finders.
    fmt_bits = [(_FORMAT_L_MASK0 >> i) & 1 for i in range(15)]
    for i in range(6):
        matrix[8][i] = fmt_bits[14 - i]
    matrix[8][7] = fmt_bits[8]
    matrix[8][8] = fmt_bits[7]
    matrix[7][8] = fmt_bits[6]
    for i in range(6):
        matrix[5 - i][8] = fmt_bits[5 - i]

    for i in range(8):
        matrix[8][size - 1 - i] = fmt_bits[i]
    for i in range(7):
        matrix[size - 7 + i][8] = fmt_bits[14 - i]

    return matrix


def render_qr_svg(text: str, quiet_zone: int = 2) -> str:
    """Render an inline SVG QR code string with zero external dependencies."""
    matrix = build_qr_matrix(text)
    size = len(matrix)
    total = size + quiet_zone * 2
    rects: list[str] = [f'<rect width="{total}" height="{total}" fill="#ffffff"/>']
    for r, row in enumerate(matrix):
        for c, cell in enumerate(row):
            if cell:
                rects.append(
                    f'<rect x="{c + quiet_zone}" y="{r + quiet_zone}" '
                    f'width="1" height="1" fill="#111827"/>'
                )
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {total} {total}" '
        f'width="180" height="180" shape-rendering="crispEdges">'
        + "".join(rects)
        + "</svg>"
    )


def detect_lan_ipv4() -> str:
    """Detect the primary private LAN IPv4 address without spawning a shell."""
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
            sock.connect(("192.0.2.1", 80))
            candidate = sock.getsockname()[0]
            ip_obj = ipaddress.ip_address(candidate)
            if ip_obj.version == 4 and ip_obj.is_private and not ip_obj.is_loopback:
                return candidate
    except OSError:
        pass

    try:
        host_ip = socket.gethostbyname(socket.gethostname())
        ip_obj = ipaddress.ip_address(host_ip)
        if ip_obj.version == 4 and ip_obj.is_private and not ip_obj.is_loopback:
            return host_ip
    except OSError:
        pass

    return "127.0.0.1"


class RemotePairingManager:
    """Manage opt-in same-Wi-Fi remote access with PIN pairing and clean shutdown."""

    def __init__(self):
        self._lock = threading.RLock()
        self._active = False
        self._pin: str = ""
        self._session_token: str = ""
        self._lan_ip: str = ""
        self._port: int = 0
        self._url: str = ""
        self._qr_matrix: list[list[int]] = []
        self._qr_svg: str = ""
        self._started_at: float | None = None
        self._server: ThreadingHTTPServer | None = None
        self._thread: threading.Thread | None = None

    @property
    def active(self) -> bool:
        with self._lock:
            return self._active

    @property
    def lan_ip(self) -> str:
        with self._lock:
            return self._lan_ip

    def get_status(self) -> dict[str, Any]:
        with self._lock:
            return {
                "active": self._active,
                "pin": self._pin if self._active else "",
                "url": self._url if self._active else "",
                "lan_ip": self._lan_ip if self._active else "",
                "port": self._port if self._active else 0,
                "qr_matrix": self._qr_matrix if self._active else [],
                "qr_svg": self._qr_svg if self._active else "",
                "started_at": self._started_at if self._active else None,
            }

    def start(
        self,
        handler_cls,
        *,
        port: int = 0,
        bind_host: str | None = None,
    ) -> dict[str, Any]:
        """Start the opt-in LAN HTTP listener with a fresh cryptographic PIN and token."""
        with self._lock:
            if self._active:
                return self.get_status()

            lan_ip = (bind_host or "").strip() or detect_lan_ipv4()
            pin = f"{secrets.randbelow(1_000_000):06d}"
            token = secrets.token_urlsafe(24)

            manager = self

            class _RemoteScopedHandler(handler_cls):
                remote_auth_manager = manager

            server = ThreadingHTTPServer((lan_ip, int(port)), _RemoteScopedHandler)
            assigned_port = int(server.server_address[1])
            thread = threading.Thread(
                target=server.serve_forever,
                name="helxai-remote-server",
                daemon=True,
            )
            thread.start()

            url = f"{_HTTP_SCHEME}://{lan_ip}:{assigned_port}/"
            self._active = True
            self._pin = pin
            self._session_token = token
            self._lan_ip = lan_ip
            self._port = assigned_port
            self._url = url
            self._qr_matrix = build_qr_matrix(url)
            self._qr_svg = render_qr_svg(url)
            self._started_at = time.time()
            self._server = server
            self._thread = thread
            return self.get_status()

    def stop(self) -> dict[str, Any]:
        """Immediately shut down the opt-in LAN listener and invalidate pairing credentials."""
        with self._lock:
            server = self._server
            thread = self._thread
            self._active = False
            self._pin = ""
            self._session_token = ""
            self._lan_ip = ""
            self._port = 0
            self._url = ""
            self._qr_matrix = []
            self._qr_svg = ""
            self._started_at = None
            self._server = None
            self._thread = None

        if server is not None:
            try:
                server.shutdown()
            finally:
                server.server_close()
        if thread is not None and thread.is_alive():
            thread.join(timeout=5.0)
        return self.get_status()

    def verify_pin(self, candidate_pin: str) -> str | None:
        """Validate a 6-digit pairing PIN in constant time and return session token."""
        with self._lock:
            if not self._active or not self._pin:
                return None
            cleaned = str(candidate_pin or "").strip()
            if not cleaned:
                return None
            if secrets.compare_digest(cleaned, self._pin):
                return self._session_token
            return None

    def is_authorized(self, headers) -> bool:
        """Check PIN header, bearer token, token header, or session cookie."""
        with self._lock:
            if not self._active or not self._session_token:
                return False
            expected_token = self._session_token
            expected_pin = self._pin

        if headers is None:
            return False

        token_header = (headers.get("X-Helx-Remote-Token") or "").strip()
        if token_header and secrets.compare_digest(token_header, expected_token):
            return True

        auth_header = (headers.get("Authorization") or "").strip()
        if auth_header.lower().startswith("bearer "):
            bearer = auth_header[7:].strip()
            if bearer and secrets.compare_digest(bearer, expected_token):
                return True

        pin_header = (headers.get("X-Helx-Remote-Pin") or "").strip()
        if pin_header and secrets.compare_digest(pin_header, expected_pin):
            return True

        cookie_header = headers.get("Cookie") or ""
        if cookie_header:
            cookie = SimpleCookie()
            try:
                cookie.load(cookie_header)
            except Exception:
                return False
            morsel = cookie.get(_COOKIE_NAME)
            if morsel and secrets.compare_digest(morsel.value, expected_token):
                return True

        return False
