from io import BytesIO
from types import SimpleNamespace

import pytest

from helxai.server.server import HelxHTTPRequestHandler


def _request_body(body: bytes, content_length: str | None = None):
    headers = {"Content-Length": content_length or str(len(body))}
    return SimpleNamespace(headers=headers, rfile=BytesIO(body))


def test_read_json_body_accepts_an_object():
    request = _request_body(b'{"message":"hello"}')

    assert HelxHTTPRequestHandler._read_json_body(request) == {"message": "hello"}


@pytest.mark.parametrize(
    ("body", "content_length", "error"),
    [
        (b"{", None, "Request body must contain valid UTF-8 JSON"),
        (b"[]", None, "JSON body must be an object"),
        (b"{}", "65537", "JSON body exceeds 64 KB"),
    ],
)
def test_read_json_body_rejects_invalid_or_oversized_input(body, content_length, error):
    request = _request_body(body, content_length)

    with pytest.raises(ValueError, match=error):
        HelxHTTPRequestHandler._read_json_body(request)
