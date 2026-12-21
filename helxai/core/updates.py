"""Opt-in release update checker backed by the GitHub Releases API."""

from __future__ import annotations

import re
from typing import Any, Dict, Optional, Tuple

import requests

from helxai import __version__

RELEASES_API_URL = "https://api.github.com/repos/PrimordialHelix/HelxAi/releases/latest"
ALLOWED_RELEASE_PREFIX = "https://github.com/PrimordialHelix/HelxAi"
DEFAULT_UPDATE_TIMEOUT = 5.0

_SEMVER_RE = re.compile(r"^[vV]?(\d+)\.(\d+)\.(\d+)(?:[-+].*)?$")


def parse_semver(version: str) -> Tuple[int, int, int]:
    """Parse a semantic version string such as '0.2.0' or 'v0.3.1' into a 3-tuple."""
    if not isinstance(version, str):
        raise ValueError("Version must be a string")
    match = _SEMVER_RE.match(version.strip())
    if not match:
        raise ValueError(f"Invalid semantic version: {version!r}")
    return (int(match.group(1)), int(match.group(2)), int(match.group(3)))


def is_newer_version(current: str, latest: str) -> bool:
    """Return True if latest is strictly newer than current."""
    return parse_semver(latest) > parse_semver(current)


def _safe_release_url(raw_url: Any) -> str:
    if not isinstance(raw_url, str):
        return ""
    cleaned = raw_url.strip()
    if cleaned.startswith(ALLOWED_RELEASE_PREFIX):
        return cleaned
    return ""


def check_for_updates(
    current_version: Optional[str] = None,
    timeout: float = DEFAULT_UPDATE_TIMEOUT,
) -> Dict[str, Any]:
    """Check GitHub Releases for a newer version without downloading binaries."""
    current = (current_version or __version__).strip().lstrip("vV")
    result: Dict[str, Any] = {
        "current_version": current,
        "latest_version": None,
        "update_available": False,
        "release_url": "",
        "published_at": "",
        "error": None,
    }

    try:
        response = requests.get(
            RELEASES_API_URL,
            headers={
                "User-Agent": f"HelxAI/{current}",
                "Accept": "application/vnd.github+json",
            },
            timeout=timeout,
        )
    except requests.exceptions.Timeout:
        result["error"] = "Update check timed out."
        return result
    except requests.exceptions.RequestException as error:
        result["error"] = f"Update check failed: {error}"
        return result

    if response.status_code == 404:
        result["error"] = "No published releases yet."
        return result

    if response.status_code != 200:
        result["error"] = f"GitHub API returned HTTP {response.status_code}."
        return result

    try:
        payload = response.json()
    except ValueError:
        result["error"] = "GitHub API returned invalid JSON."
        return result

    if not isinstance(payload, dict):
        result["error"] = "Unexpected response format from GitHub API."
        return result

    tag_name = str(payload.get("tag_name") or "").strip()
    if not tag_name:
        result["error"] = "Latest release did not include a version tag."
        return result

    latest = tag_name.lstrip("vV")
    result["latest_version"] = latest
    result["release_url"] = _safe_release_url(payload.get("html_url"))
    result["published_at"] = str(payload.get("published_at") or "").strip()

    try:
        result["update_available"] = is_newer_version(current, latest)
    except ValueError as error:
        result["error"] = str(error)

    return result
