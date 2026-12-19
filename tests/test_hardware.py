"""Offline tests for cross-platform hardware detection and model fit classification."""

from types import SimpleNamespace

from helxai.system import hardware


def test_detect_gpu_info_parses_nvidia_smi_and_uses_no_window_flag(monkeypatch):
    captured = {}

    def _fake_run(cmd, **kwargs):
        captured["cmd"] = cmd
        captured["kwargs"] = kwargs
        return SimpleNamespace(returncode=0, stdout="NVIDIA GeForce RTX 4070, 12288\n")

    monkeypatch.setattr(hardware.subprocess, "run", _fake_run)
    monkeypatch.setattr(hardware.os, "name", "nt")

    gpu = hardware.detect_gpu_info()
    assert gpu["name"] == "NVIDIA GeForce RTX 4070"
    assert gpu["vendor"] == "NVIDIA"
    assert gpu["vram_gb"] == 12.0
    assert gpu["available"] is True
    assert captured["cmd"][0] == "nvidia-smi"
    assert captured["kwargs"]["shell"] is False
    assert "creationflags" in captured["kwargs"]


def test_detect_gpu_info_falls_back_to_cpu_only(monkeypatch):
    def _missing_smi(*args, **kwargs):
        raise FileNotFoundError("nvidia-smi not found")

    monkeypatch.setattr(hardware.subprocess, "run", _missing_smi)
    gpu = hardware.detect_gpu_info()
    assert gpu == {
        "name": "CPU only",
        "vendor": "None",
        "vram_gb": 0.0,
        "available": False,
    }


def test_fit_budget_and_model_classification():
    assert hardware.compute_fit_budget_gb(ram_total_gb=16.0, gpu_vram_gb=8.0) == 6.8
    assert hardware.compute_fit_budget_gb(ram_total_gb=16.0, gpu_vram_gb=0.0) == 10.4

    gpu_profile = {"ram": {"total_gb": 16.0}, "gpu": {"vram_gb": 8.0}}
    assert hardware.classify_model_fit(4.7, gpu_profile) == {
        "status": "fits_gpu",
        "label": "Runs on your PC",
    }
    assert hardware.classify_model_fit(9.0, gpu_profile) == {
        "status": "fits_ram",
        "label": "Runs on CPU (RAM)",
    }
    assert hardware.classify_model_fit(21.5, gpu_profile) == {
        "status": "too_large",
        "label": "Needs more memory",
    }

    cpu_profile = {"ram": {"total_gb": 8.0}, "gpu": {"vram_gb": 0.0}}
    assert hardware.classify_model_fit(2.0, cpu_profile) == {
        "status": "fits_ram",
        "label": "Runs on CPU (RAM)",
    }
    assert hardware.classify_model_fit(11.2, cpu_profile) == {
        "status": "too_large",
        "label": "Needs more memory",
    }


def test_get_hardware_profile_structure(tmp_path, monkeypatch):
    monkeypatch.setattr(
        hardware,
        "detect_gpu_info",
        lambda: {"name": "CPU only", "vendor": "None", "vram_gb": 0.0, "available": False},
    )
    monkeypatch.setattr(
        hardware,
        "detect_ram_info",
        lambda: {"total_gb": 16.0, "available_gb": 9.5},
    )

    profile = hardware.get_hardware_profile(tmp_path)
    assert profile["cpu"]["logical_cores"] >= 1
    assert profile["ram"] == {"total_gb": 16.0, "available_gb": 9.5}
    assert profile["gpu"]["name"] == "CPU only"
    assert profile["storage"]["total_gb"] >= 0.0
    assert profile["fit_budget_gb"] == 10.4
