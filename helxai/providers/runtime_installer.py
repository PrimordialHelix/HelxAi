"""One-click llama-server binary installer from official ggml-org/llama.cpp releases."""

from __future__ import annotations

import os
import shutil
import threading
import zipfile
from pathlib import Path, PurePosixPath
from typing import Any, Dict, List, Optional
from urllib.parse import urlparse

import requests

from helxai import __version__
from helxai.core.config import get_writable_data_dir
from helxai.core.hardware import get_hardware_profile
from helxai.providers.local_runtime import find_llama_server_binary

LLAMA_CPP_RELEASES_API = "https://api.github.com/repos/ggml-org/llama.cpp/releases/latest"
ALLOWED_ASSET_HOST = "github.com"
ALLOWED_ASSET_PATH_PREFIX = "/ggml-org/llama.cpp/releases/download/"
_CHUNK_SIZE = 256 * 1024


def validate_release_asset_url(url: str) -> str:
    """Ensure a download URL points strictly to an official ggml-org/llama.cpp release asset."""
    raw = str(url or "").strip()
    if not raw:
        raise ValueError("Release asset URL must not be empty")
    parsed = urlparse(raw)
    if parsed.scheme.lower() != "https":
        raise ValueError("Release asset URL must use HTTPS")
    host = (parsed.hostname or "").lower()
    if host != ALLOWED_ASSET_HOST:
        raise ValueError(f"Untrusted release asset host: {host or 'unknown'}")
    if not parsed.path.startswith(ALLOWED_ASSET_PATH_PREFIX):
        raise ValueError("Release asset URL must belong to ggml-org/llama.cpp releases")
    if ".." in PurePosixPath(parsed.path).parts:
        raise ValueError("Release asset URL contains path traversal segments")
    if not parsed.path.lower().endswith(".zip"):
        raise ValueError("Release asset URL must point to a .zip archive")
    return raw


def _has_nvidia_gpu(hardware: Optional[Dict[str, Any]]) -> bool:
    if not isinstance(hardware, dict):
        return False
    gpu = hardware.get("gpu")
    if not isinstance(gpu, dict):
        return False
    if not gpu.get("available"):
        return False
    vendor = str(gpu.get("vendor") or "").lower()
    name = str(gpu.get("name") or "").lower()
    return "nvidia" in vendor or any(
        token in name for token in ("nvidia", "geforce", "rtx", "gtx", "quadro", "tesla")
    )


def select_windows_asset(
    assets: List[Dict[str, Any]],
    hardware: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Choose the best Windows x64 llama.cpp archive for the detected hardware."""
    candidates: List[Dict[str, Any]] = []
    for asset in assets or []:
        if not isinstance(asset, dict):
            continue
        name = str(asset.get("name") or "").strip()
        url = str(asset.get("browser_download_url") or "").strip()
        lower = name.lower()
        if not name or not lower.endswith(".zip"):
            continue
        if "win" not in lower or "x64" not in lower:
            continue
        if "arm64" in lower or "cudart" in lower:
            continue
        try:
            validate_release_asset_url(url)
        except ValueError:
            continue
        candidates.append(asset)

    if not candidates:
        raise ValueError("No compatible Windows x64 llama.cpp release archive was found")

    prefer_cuda = _has_nvidia_gpu(hardware)

    def _score(asset: Dict[str, Any]) -> tuple[int, str]:
        lower = str(asset.get("name") or "").lower()
        if prefer_cuda:
            if "cuda" in lower:
                if "cu12.4" in lower or "12.4" in lower:
                    return (100, lower)
                if "cu12" in lower or "cuda-12" in lower:
                    return (95, lower)
                return (90, lower)
            if "vulkan" in lower:
                return (60, lower)
            if "cpu" in lower or "avx2" in lower:
                return (40, lower)
            return (20, lower)

        if "cuda" in lower:
            return (10, lower)
        if "vulkan" in lower:
            return (100, lower)
        if "cpu" in lower:
            return (90, lower)
        if "avx2" in lower:
            return (85, lower)
        return (50, lower)

    best = max(candidates, key=_score)
    best_lower = str(best.get("name") or "").lower()
    if "cuda" in best_lower:
        backend = "cuda"
    elif "vulkan" in best_lower:
        backend = "vulkan"
    else:
        backend = "cpu"
    return {
        "name": str(best.get("name") or ""),
        "url": str(best.get("browser_download_url") or ""),
        "size": int(best.get("size") or 0),
        "backend": backend,
    }


def _validate_zip_member(info: zipfile.ZipInfo, dest_root: Path) -> Path:
    raw_name = info.filename
    if not raw_name or raw_name.startswith(("/", "\\")):
        raise ValueError(f"Zip entry uses an absolute path: {raw_name}")
    normalized = raw_name.replace("\\", "/")
    posix_path = PurePosixPath(normalized)
    if posix_path.is_absolute() or ".." in posix_path.parts:
        raise ValueError(f"Zip entry escapes target directory: {raw_name}")
    if ":" in posix_path.parts[0]:
        raise ValueError(f"Zip entry contains a drive prefix: {raw_name}")
    mode = (info.external_attr >> 16) & 0o170000
    if mode == 0o120000:
        raise ValueError(f"Zip entry is a symlink and cannot be extracted safely: {raw_name}")

    target = (dest_root / Path(*posix_path.parts)).resolve()
    if not target.is_relative_to(dest_root):
        raise ValueError(f"Zip entry escapes target directory: {raw_name}")
    return target


def safe_extract_zip(zip_path: Path, dest_dir: Path) -> List[Path]:
    """Verify zip integrity, block zip-slip traversal, and atomically populate dest_dir."""
    dest_dir.mkdir(parents=True, exist_ok=True)
    staging_dir = dest_dir.parent / f".{dest_dir.name}.staging"
    if staging_dir.exists():
        shutil.rmtree(staging_dir, ignore_errors=True)
    staging_dir.mkdir(parents=True, exist_ok=True)
    staging_root = staging_dir.resolve()

    extracted_files: List[Path] = []
    try:
        with zipfile.ZipFile(zip_path, "r") as archive:
            corrupt = archive.testzip()
            if corrupt is not None:
                raise ValueError(f"Downloaded archive is corrupt (entry: {corrupt})")

            members = archive.infolist()
            validated: List[tuple[zipfile.ZipInfo, Path]] = []
            for info in members:
                if info.is_dir():
                    _validate_zip_member(info, staging_root)
                    continue
                target = _validate_zip_member(info, staging_root)
                validated.append((info, target))

            for info, target in validated:
                target.parent.mkdir(parents=True, exist_ok=True)
                with archive.open(info, "r") as src, open(target, "wb") as dst:
                    shutil.copyfileobj(src, dst)
                extracted_files.append(target)

        installed: List[Path] = []
        dest_root = dest_dir.resolve()
        for src_file in extracted_files:
            filename = src_file.name
            if not filename:
                continue
            final_path = (dest_root / filename).resolve()
            if not final_path.is_relative_to(dest_root):
                raise ValueError(f"Refusing to place file outside target bin directory: {filename}")
            os.replace(src_file, final_path)
            installed.append(final_path)
        return installed
    finally:
        shutil.rmtree(staging_dir, ignore_errors=True)


class RuntimeInstaller:
    """Background downloader and safe installer for llama-server binaries."""

    def __init__(self, bin_dir: Optional[Path] = None) -> None:
        self._bin_dir = Path(bin_dir) if bin_dir is not None else None
        self._lock = threading.RLock()
        self._cancel_event = threading.Event()
        self._thread: Optional[threading.Thread] = None
        self._state: Dict[str, Any] = {
            "state": "idle",
            "progress": 0.0,
            "downloaded_bytes": 0,
            "total_bytes": 0,
            "asset_name": "",
            "release_tag": "",
            "backend": "",
            "binary_path": "",
            "message": "",
            "error": "",
        }

    def bin_dir(self) -> Path:
        if self._bin_dir is not None:
            return self._bin_dir
        return get_writable_data_dir() / "bin"

    def get_status(self) -> Dict[str, Any]:
        with self._lock:
            snapshot = dict(self._state)
        binary = find_llama_server_binary()
        if binary is None:
            local_exe = self.bin_dir() / ("llama-server.exe" if os.name == "nt" else "llama-server")
            if local_exe.is_file():
                binary = local_exe.resolve()
        snapshot["binary_found"] = binary is not None
        if binary is not None and not snapshot["binary_path"]:
            snapshot["binary_path"] = str(binary)
        snapshot["bin_dir"] = str(self.bin_dir())
        return snapshot

    def start_install(self, hardware: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        with self._lock:
            if self._state["state"] in {"checking", "downloading", "extracting"}:
                return self.get_status()
            self._cancel_event.clear()
            self._state.update(
                {
                    "state": "checking",
                    "progress": 0.0,
                    "downloaded_bytes": 0,
                    "total_bytes": 0,
                    "asset_name": "",
                    "release_tag": "",
                    "backend": "",
                    "binary_path": "",
                    "message": "Checking latest llama.cpp release...",
                    "error": "",
                }
            )
            self._thread = threading.Thread(
                target=self._run_install,
                args=(hardware,),
                daemon=True,
                name="helxai-runtime-installer",
            )
            self._thread.start()
        return self.get_status()

    def cancel_install(self) -> Dict[str, Any]:
        self._cancel_event.set()
        with self._lock:
            if self._state["state"] in {"checking", "downloading", "extracting"}:
                self._state["state"] = "cancelled"
                self._state["message"] = "Runtime installation cancelled."
        return self.get_status()

    def _run_install(self, hardware: Optional[Dict[str, Any]]) -> None:
        part_path: Optional[Path] = None
        try:
            hw = hardware if isinstance(hardware, dict) else get_hardware_profile()
            headers = {
                "Accept": "application/vnd.github+json",
                "User-Agent": f"HelxAI/{__version__}",
            }
            resp = requests.get(LLAMA_CPP_RELEASES_API, headers=headers, timeout=10)
            resp.raise_for_status()
            release = resp.json()
            if not isinstance(release, dict):
                raise ValueError("Unexpected GitHub release payload")

            if self._cancel_event.is_set():
                self._mark_cancelled()
                return

            release_tag = str(release.get("tag_name") or "").strip()
            selected = select_windows_asset(release.get("assets") or [], hw)
            download_url = validate_release_asset_url(selected["url"])
            asset_name = selected["name"]
            expected_size = int(selected["size"] or 0)
            backend = selected["backend"]

            target_dir = self.bin_dir()
            target_dir.mkdir(parents=True, exist_ok=True)
            part_path = target_dir / f"{asset_name}.part"

            with self._lock:
                self._state.update(
                    {
                        "state": "downloading",
                        "release_tag": release_tag,
                        "asset_name": asset_name,
                        "backend": backend,
                        "total_bytes": expected_size,
                        "downloaded_bytes": 0,
                        "progress": 0.0,
                        "message": f"Downloading {asset_name} ({backend.upper()})...",
                    }
                )

            dl_resp = requests.get(
                download_url,
                headers={"User-Agent": f"HelxAI/{__version__}"},
                stream=True,
                timeout=30,
            )
            try:
                dl_resp.raise_for_status()
                header_len = int(dl_resp.headers.get("Content-Length") or 0)
                total_bytes = header_len or expected_size
                downloaded = 0
                with open(part_path, "wb") as out_file:
                    for chunk in dl_resp.iter_content(chunk_size=_CHUNK_SIZE):
                        if self._cancel_event.is_set():
                            self._mark_cancelled()
                            return
                        if not chunk:
                            continue
                        out_file.write(chunk)
                        downloaded += len(chunk)
                        pct = (
                            round(min(99.0, (downloaded / total_bytes) * 100.0), 1)
                            if total_bytes > 0
                            else 0.0
                        )
                        with self._lock:
                            self._state["downloaded_bytes"] = downloaded
                            self._state["total_bytes"] = total_bytes
                            self._state["progress"] = pct
            finally:
                dl_resp.close()

            if self._cancel_event.is_set():
                self._mark_cancelled()
                return

            with self._lock:
                self._state.update(
                    {
                        "state": "extracting",
                        "progress": 99.0,
                        "message": f"Verifying and extracting {asset_name}...",
                    }
                )

            installed_files = safe_extract_zip(part_path, target_dir)
            exe_name = "llama-server.exe" if os.name == "nt" else "llama-server"
            binary_path = target_dir / exe_name
            if not binary_path.is_file():
                matches = [p for p in installed_files if p.name.lower() in {"llama-server.exe", "llama-server"}]
                if matches:
                    binary_path = matches[0]
            if not binary_path.is_file():
                raise ValueError("Archive did not contain llama-server executable")

            with self._lock:
                self._state.update(
                    {
                        "state": "installed",
                        "progress": 100.0,
                        "binary_path": str(binary_path.resolve()),
                        "message": f"Installed llama-server ({release_tag or backend.upper()}).",
                        "error": "",
                    }
                )
        except Exception as error:
            if self._cancel_event.is_set():
                self._mark_cancelled()
                return
            with self._lock:
                self._state.update(
                    {
                        "state": "error",
                        "message": "Runtime installation failed.",
                        "error": str(error),
                    }
                )
        finally:
            if part_path is not None:
                try:
                    part_path.unlink(missing_ok=True)
                except OSError:
                    pass

    def _mark_cancelled(self) -> None:
        with self._lock:
            self._state.update(
                {
                    "state": "cancelled",
                    "progress": 0.0,
                    "message": "Runtime installation cancelled.",
                    "error": "",
                }
            )


_INSTALLER: Optional[RuntimeInstaller] = None
_INSTALLER_LOCK = threading.Lock()


def get_runtime_installer() -> RuntimeInstaller:
    global _INSTALLER
    with _INSTALLER_LOCK:
        if _INSTALLER is None:
            _INSTALLER = RuntimeInstaller()
        return _INSTALLER
