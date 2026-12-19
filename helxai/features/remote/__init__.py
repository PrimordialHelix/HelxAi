"""Opt-in same-Wi-Fi remote access with PIN pairing and inline SVG QR generation."""

from helxai.features.remote.pairing import (
    RemotePairingManager,
    build_qr_matrix,
    detect_lan_ipv4,
    render_qr_svg,
)

__all__ = [
    "RemotePairingManager",
    "build_qr_matrix",
    "detect_lan_ipv4",
    "render_qr_svg",
]
