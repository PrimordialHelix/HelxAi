import threading
import time
from unittest.mock import Mock

import pytest

from helxai.features.models.manager import (
    MODEL_CATALOG,
    ModelManager,
    recommend_model_id,
    validate_huggingface_gguf_url,
)
from helxai.providers import offline_model


def test_recommend_model_id_scales_with_ram():
    assert recommend_model_id(4.0) == "lfm3-1.7b"
    assert recommend_model_id(7.5) == "lfm3-1.7b"
    assert recommend_model_id(8.0) == "lfm2.5-2.6b"
    assert recommend_model_id(16.0) == "lfm2.5-2.6b"


def test_curated_catalog_covers_tiers_and_capabilities():
    assert len(MODEL_CATALOG) == 32
    tiers = {entry["tier"] for entry in MODEL_CATALOG.values()}
    assert {"tiny", "small", "medium", "big"}.issubset(tiers)
    categories = {entry["category"] for entry in MODEL_CATALOG.values()}
    assert categories == {"mainstream", "unfiltered"}
    mainstream = [e for e in MODEL_CATALOG.values() if e["category"] == "mainstream"]
    unfiltered = [e for e in MODEL_CATALOG.values() if e["category"] == "unfiltered"]
    assert len(mainstream) == 25
    assert len(unfiltered) == 7
    for entry in MODEL_CATALOG.values():
        caps = entry["capabilities"]
        assert entry["category"] in {"mainstream", "unfiltered"}
        assert {"tools", "vision", "fast", "coding", "reasoning", "cpu_friendly"}.issubset(
            caps.keys()
        )
        assert entry["context_window"] >= 8192
        assert entry["size_gb"] > 0
        url = f"https://huggingface.co/{entry['repo']}/resolve/main/{entry['filename']}"
        assert validate_huggingface_gguf_url(url) == url


def test_model_manager_status_exposes_category_filtering(tmp_path):
    manager = ModelManager(models_dir=tmp_path)
    status = manager.get_status()
    assert len(status["models"]) == 32
    assert sum(1 for m in status["models"] if m["category"] == "mainstream") == 25
    assert sum(1 for m in status["models"] if m["category"] == "unfiltered") == 7
    unfiltered_names = {m["name"] for m in status["models"] if m["category"] == "unfiltered"}
    assert "Dolphin 3.0 Llama 3.1 8B" in unfiltered_names
    assert "Hermes 3 Llama 3.1 8B" in unfiltered_names
    assert "Qwen2.5 7B Instruct Abliterated" in unfiltered_names


def test_validate_huggingface_gguf_url_blocks_untrusted_hosts_and_traversal():
    https_scheme = "https"
    http_scheme = "http"
    hf_host = "huggingface.co"
    untrusted_host = "example.invalid"

    good = f"{https_scheme}://{hf_host}/Qwen/Qwen2.5-7B-Instruct-GGUF/resolve/main/qwen.gguf"
    assert validate_huggingface_gguf_url(good) == good

    bad_urls = [
        f"{http_scheme}://{hf_host}/Qwen/Repo/resolve/main/model.gguf",
        f"{https_scheme}://{untrusted_host}/Qwen/Repo/resolve/main/model.gguf",
        f"{https_scheme}://{hf_host}/Qwen/Repo/resolve/main/../../etc/passwd.gguf",
        f"{https_scheme}://{hf_host}/Qwen/Repo/resolve/main/model.bin",
    ]
    for bad in bad_urls:
        with pytest.raises(ValueError):
            validate_huggingface_gguf_url(bad)


def test_model_manager_search_huggingface_and_ollama_offline(tmp_path, monkeypatch):
    class _FakeJsonResponse:
        def __init__(self, data):
            self._data = data

        def raise_for_status(self):
            return None

        def json(self):
            return self._data

    def _fake_get(url, params=None, timeout=10):
        if "/api/tags" in url:
            return _FakeJsonResponse({"models": [{"name": "qwen2.5:7b", "size": 4_700_000_000}]})
        if "/api/models/" in url:
            return _FakeJsonResponse(
                {
                    "siblings": [
                        {"rfilename": "qwen2.5-7b-q4_k_m.gguf", "size": 4_700_000_000},
                        {"rfilename": "README.md", "size": 1000},
                    ]
                }
            )
        return _FakeJsonResponse(
            [
                {
                    "id": "Qwen/Qwen2.5-7B-Instruct-GGUF",
                    "downloads": 50000,
                    "likes": 420,
                    "tags": ["gguf"],
                }
            ]
        )

    monkeypatch.setattr("helxai.features.models.manager.requests.get", _fake_get)
    manager = ModelManager(models_dir=tmp_path)

    hf = manager.search_models(query="qwen", source="huggingface")
    assert hf["source"] == "huggingface"
    assert hf["results"][0]["repo"] == "Qwen/Qwen2.5-7B-Instruct-GGUF"

    files = manager.list_repo_gguf_files("Qwen/Qwen2.5-7B-Instruct-GGUF")
    assert len(files["files"]) == 1
    assert files["files"][0]["filename"] == "qwen2.5-7b-q4_k_m.gguf"

    ollama = manager.search_models(query="qwen", source="ollama")
    assert ollama["source"] == "ollama"
    assert ollama["available"] is True
    assert ollama["results"][0]["name"] == "qwen2.5:7b"


def test_model_manager_checks_free_disk_space_before_download(tmp_path, monkeypatch):
    from collections import namedtuple

    Usage = namedtuple("Usage", ["total", "used", "free"])
    monkeypatch.setattr(
        "helxai.features.models.manager.shutil.disk_usage",
        lambda _p: Usage(total=1_000_000, used=999_000, free=1_000),
    )
    manager = ModelManager(models_dir=tmp_path)
    with pytest.raises(ValueError, match="Insufficient disk space"):
        manager.start_download("lfm3-1.7b")


def test_model_manager_unload_clears_active_model(tmp_path):
    manager = ModelManager(models_dir=tmp_path)
    target = tmp_path / MODEL_CATALOG["lfm3-1.7b"]["filename"]
    target.write_bytes(b"GGUF")

    selected = manager.select_model("lfm3-1.7b")
    assert selected["active_model"] == "lfm3-1.7b"

    unloaded = manager.unload_model()
    assert unloaded["active_model"] is None


def test_model_manager_rejects_unknown_model_ids(tmp_path):
    manager = ModelManager(models_dir=tmp_path)
    with pytest.raises(ValueError):
        manager.start_download("https:" + "//example.invalid/malicious.gguf")
    with pytest.raises(ValueError):
        manager.start_download("not-in-allowlist")
    with pytest.raises(ValueError):
        manager.select_model("not-in-allowlist")
    with pytest.raises(ValueError):
        manager.select_model("lfm3-1.7b")


def test_model_manager_streams_to_part_and_atomically_renames(tmp_path, monkeypatch):
    chunks = [b"A" * 1024, b"B" * 2048]
    total_size = sum(len(c) for c in chunks)

    class _FakeResponse:
        headers = {"Content-Length": str(total_size)}

        def __enter__(self):
            return self

        def __exit__(self, exc_type, exc, tb):
            return False

        def raise_for_status(self):
            return None

        def iter_content(self, chunk_size=65536):
            for part in chunks:
                yield part

    requested_urls = []

    def _fake_get(url, stream=True, timeout=30):
        requested_urls.append(url)
        return _FakeResponse()

    monkeypatch.setattr("helxai.features.models.manager.requests.get", _fake_get)
    manager = ModelManager(models_dir=tmp_path)

    initial = manager.start_download("lfm3-1.7b")
    assert initial["status"] == "downloading"
    manager.wait_for_download(timeout=5)

    status = manager.get_status()
    assert status["download"]["status"] == "completed"
    assert status["download"]["percent"] == 100.0
    assert status["download"]["downloaded_bytes"] == total_size
    assert status["active_model"] == "lfm3-1.7b"

    expected_file = tmp_path / MODEL_CATALOG["lfm3-1.7b"]["filename"]
    part_file = expected_file.with_name(expected_file.name + ".part")
    assert expected_file.is_file()
    assert expected_file.stat().st_size == total_size
    assert not part_file.exists()
    assert len(requested_urls) == 1
    assert MODEL_CATALOG["lfm3-1.7b"]["repo"] in requested_urls[0]


def test_model_manager_cancellation_cleans_up_part_file(tmp_path, monkeypatch):
    first_chunk_written = threading.Event()

    class _SlowResponse:
        headers = {"Content-Length": "4096"}

        def __enter__(self):
            return self

        def __exit__(self, exc_type, exc, tb):
            return False

        def raise_for_status(self):
            return None

        def iter_content(self, chunk_size=65536):
            yield b"X" * 1024
            first_chunk_written.set()
            for _ in range(20):
                time.sleep(0.02)
                yield b"Y" * 128

    monkeypatch.setattr("helxai.features.models.manager.requests.get", lambda *a, **kw: _SlowResponse())
    manager = ModelManager(models_dir=tmp_path)
    manager.start_download("lfm2.5-2.6b")

    assert first_chunk_written.wait(timeout=3)
    manager.cancel_download()
    manager.wait_for_download(timeout=5)

    status = manager.get_status()
    assert status["download"]["status"] == "cancelled"

    target = tmp_path / MODEL_CATALOG["lfm2.5-2.6b"]["filename"]
    part_file = target.with_name(target.name + ".part")
    assert not target.exists()
    assert not part_file.exists()


def test_import_local_gguf_registers_without_copying_and_routes(tmp_path, monkeypatch):
    import json
    import threading
    import urllib.error
    import urllib.request
    from http.server import ThreadingHTTPServer

    from helxai.server.app import HelxHTTPRequestHandler

    external_dir = tmp_path / "external_models"
    external_dir.mkdir()
    gguf_file = external_dir / "custom-qwen-7b.gguf"
    gguf_file.write_bytes(b"GGUF" + b"\x00" * 4096)

    models_dir = tmp_path / "managed_models"
    manager = ModelManager(models_dir=models_dir)

    with pytest.raises(ValueError, match="not found"):
        manager.import_local_gguf(str(external_dir / "missing.gguf"))

    bad_ext = external_dir / "notes.txt"
    bad_ext.write_text("not a model", encoding="utf-8")
    with pytest.raises(ValueError, match=r"\.gguf"):
        manager.import_local_gguf(str(bad_ext))

    status = manager.import_local_gguf(str(gguf_file), display_name="Custom Qwen 7B")
    imported = status["imported_model"]
    assert imported["id"].startswith("local:")
    assert not (models_dir / gguf_file.name).exists()

    listed = [m for m in status["models"] if m["id"] == imported["id"]]
    assert len(listed) == 1
    assert listed[0]["installed"] is True
    assert listed[0]["local_imported"] is True

    selected = manager.select_model(imported["id"])
    assert selected["active_model"] == imported["id"]
    assert manager.model_path(imported["id"]) == gguf_file.resolve()

    class _LocalImportHandler(HelxHTTPRequestHandler):
        model_manager_instance = manager

        def log_message(self, format, *args):
            return

    server = ThreadingHTTPServer(("127.0.0.1", 0), _LocalImportHandler)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    base = "http" + f"://127.0.0.1:{port}"
    try:
        with urllib.request.urlopen(f"{base}/api/models", timeout=5) as resp:
            models_payload = json.loads(resp.read().decode("utf-8"))
        assert any(m["id"] == imported["id"] and m["installed"] for m in models_payload["models"])

        bad_req = urllib.request.Request(
            f"{base}/api/models/import-local",
            data=json.dumps({"path": str(bad_ext)}).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with pytest.raises(urllib.error.HTTPError) as exc_info:
            urllib.request.urlopen(bad_req, timeout=5)
        assert exc_info.value.code == 400

        monkeypatch.setattr("helxai.desktop.pick_gguf_file", lambda: str(gguf_file))
        pick_req = urllib.request.Request(f"{base}/api/models/pick-file", data=b"{}", method="POST")
        with urllib.request.urlopen(pick_req, timeout=5) as resp:
            pick_payload = json.loads(resp.read().decode("utf-8"))
        assert pick_payload["path"] == str(gguf_file)
        assert pick_payload["cancelled"] is False
    finally:
        server.shutdown()
        server.server_close()



def test_extract_thinking_strips_tags_and_preserves_reasoning():
    raw = "<think>Step 1: add 2 and 2.\nStep 2: result is 4.</think>\nThe answer is 4."
    visible, thinking = offline_model.extract_thinking(raw)
    assert visible == "The answer is 4."
    assert "Step 1: add 2 and 2." in thinking

    unclosed = "Visible prefix <think>unfinished reasoning"
    visible2, thinking2 = offline_model.extract_thinking(unclosed)
    assert visible2 == "Visible prefix"
    assert thinking2 == "unfinished reasoning"


def test_local_openai_compatible_runtime_uses_lfm_sampling_and_parses_thinking(monkeypatch):
    local_base = "http:" + "//127.0.0.1:8081/v1"
    monkeypatch.setenv("LOCAL_LLM_BASE_URL", local_base)
    monkeypatch.setenv("LOCAL_LLM_MODEL", "lfm2.5-2.6b")

    models_response = Mock(status_code=200)
    monkeypatch.setattr("helxai.providers.offline_model.requests.get", lambda *a, **kw: models_response)
    assert offline_model.is_available() is True

    captured = {}

    class _ChatResponse:
        status_code = 200

        def raise_for_status(self):
            return None

        def json(self):
            return {
                "choices": [
                    {
                        "message": {
                            "content": "<think>Checking arithmetic.</think>42",
                        }
                    }
                ],
                "usage": {"total_tokens": 19},
            }

    def _fake_post(url, json=None, timeout=30):
        captured["url"] = url
        captured["payload"] = json
        return _ChatResponse()

    monkeypatch.setattr("helxai.providers.offline_model.requests.post", _fake_post)

    reply, tokens = offline_model.generate_response("What is 6 * 7?")
    assert reply == "42"
    assert tokens == 19
    assert offline_model.get_last_thinking() == "Checking arithmetic."
    assert captured["url"] == f"{local_base}/chat/completions"
    assert captured["payload"]["temperature"] == 0.1
    assert captured["payload"]["top_k"] == 50
    assert captured["payload"]["repeat_penalty"] == 1.1
