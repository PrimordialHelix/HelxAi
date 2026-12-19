from unittest.mock import Mock, patch

import requests

from helxai.features.tools.google_search import search_google


def test_serper_results_are_used_before_brave():
    serper_response = Mock()
    serper_response.json.return_value = {
        "organic": [
            {"title": "Result", "snippet": "Useful details"},
            {"title": "Result", "snippet": "Useful details"},
        ]
    }

    with patch.dict(
        "os.environ",
        {"SERPER_API_KEY": "serper-test-key", "BRAVE_API_KEY": "brave-test-key"},
    ), patch("helxai.features.tools.google_search.requests.post", return_value=serper_response) as post, patch(
        "helxai.features.tools.google_search.requests.get"
    ) as get:
        result = search_google("test query")

    assert result == ["Result - Useful details"]
    post.assert_called_once()
    assert post.call_args.args[0] == "https://google.serper.dev/search"
    assert post.call_args.kwargs["timeout"] == 2
    get.assert_not_called()


def test_brave_is_used_when_serper_fails():
    brave_response = Mock()
    brave_response.json.return_value = {
        "web": {"results": [{"title": "Brave result", "description": "A useful summary"}]}
    }

    with patch.dict(
        "os.environ",
        {"SERPER_API_KEY": "serper-test-key", "BRAVE_API_KEY": "brave-test-key"},
    ), patch(
        "helxai.features.tools.google_search.requests.post",
        side_effect=requests.HTTPError("Serper rate limited"),
    ) as post, patch(
        "helxai.features.tools.google_search.requests.get", return_value=brave_response
    ) as get:
        result = search_google("test query")

    assert result == ["Brave result - A useful summary"]
    post.assert_called_once()
    assert get.call_args.args[0] == "https://api.search.brave.com/res/v1/web/search"
    assert get.call_args.kwargs["headers"]["X-Subscription-Token"] == "brave-test-key"
    assert get.call_args.kwargs["timeout"] == 2


def test_network_errors_return_empty_results():
    with patch.dict("os.environ", {"SERPER_API_KEY": "", "BRAVE_API_KEY": ""}), patch(
        "helxai.features.tools.google_search.requests.get",
        side_effect=requests.ConnectionError("offline"),
    ):
        assert search_google("test query") == []
