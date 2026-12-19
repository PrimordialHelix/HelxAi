import os
import re
import time
from html import unescape
from urllib.parse import quote_plus

import requests

try:
    from bs4 import BeautifulSoup
except ImportError:
    BeautifulSoup = None


def _strip_html(text: str) -> str:
    return re.sub(r"\s+", " ", unescape(re.sub(r"<[^>]+>", " ", text or ""))).strip()


REQUEST_TIMEOUT_SECONDS = 2
SEARCH_BUDGET_SECONDS = 3
MAX_RESULTS = 6


def _request(url: str, headers: dict, timeout: int = REQUEST_TIMEOUT_SECONDS) -> str:
    response = requests.get(url, headers=headers, timeout=timeout)
    response.raise_for_status()
    return response.text


def _dedupe(results):
    seen = set()
    deduped = []
    for item in results:
        key = re.sub(r"\s+", " ", (item or "").strip().lower())
        if not key or key in seen:
            continue
        seen.add(key)
        deduped.append((item or "").strip())
    return deduped


def _search_google_html(query: str, headers: dict):
    url = f"https://www.google.com/search?q={quote_plus(query)}&hl=en"
    html = _request(url, headers=headers)

    if BeautifulSoup is not None:
        soup = BeautifulSoup(html, "html.parser")
        results = []
        selectors = [".BNeawe", "div.VwiC3b", "div.s3v9rd", "div.yXK7lf"]
        for selector in selectors:
            for node in soup.select(selector):
                text = node.get_text(" ", strip=True)
                if text:
                    results.append(text)
                if len(_dedupe(results)) >= MAX_RESULTS:
                    return _dedupe(results)[:MAX_RESULTS]
        return _dedupe(results)[:MAX_RESULTS]

    results = []
    for pattern in [
        r'<div[^>]*class="[^"]*BNeawe[^"]*"[^>]*>(.*?)</div>',
        r'<div[^>]*class="[^"]*VwiC3b[^"]*"[^>]*>(.*?)</div>',
    ]:
        for match in re.findall(pattern, html, flags=re.IGNORECASE | re.DOTALL):
            text = _strip_html(match)
            if text:
                results.append(text)
            if len(_dedupe(results)) >= MAX_RESULTS:
                return _dedupe(results)[:MAX_RESULTS]
    return _dedupe(results)[:MAX_RESULTS]


def _search_duckduckgo_html(query: str, headers: dict):
    url = f"https://html.duckduckgo.com/html/?q={quote_plus(query)}"
    html = _request(url, headers=headers)

    if BeautifulSoup is not None:
        soup = BeautifulSoup(html, "html.parser")
        results = []
        for node in soup.select(".result__snippet, .result__title"):
            text = node.get_text(" ", strip=True)
            if text:
                results.append(text)
            if len(_dedupe(results)) >= MAX_RESULTS:
                return _dedupe(results)[:MAX_RESULTS]
        return _dedupe(results)[:MAX_RESULTS]

    results = []
    for pattern in [
        r'<a[^>]*class="[^"]*result__a[^"]*"[^>]*>(.*?)</a>',
        r'<a[^>]*class="[^"]*result__snippet[^"]*"[^>]*>(.*?)</a>',
        r'<div[^>]*class="[^"]*result__snippet[^"]*"[^>]*>(.*?)</div>',
    ]:
        for match in re.findall(pattern, html, flags=re.IGNORECASE | re.DOTALL):
            text = _strip_html(match)
            if text:
                results.append(text)
            if len(_dedupe(results)) >= MAX_RESULTS:
                return _dedupe(results)[:MAX_RESULTS]
    return _dedupe(results)[:MAX_RESULTS]


def _search_wikipedia(query: str, headers: dict):
    url = f"https://en.wikipedia.org/api/rest_v1/page/summary/{quote_plus(query)}"
    try:
        response = requests.get(url, headers=headers, timeout=REQUEST_TIMEOUT_SECONDS)
        if response.status_code != 200:
            return []
        data = response.json()
    except Exception:
        return []

    results = []
    extract = (data.get("extract") or "").strip()
    title = (data.get("title") or "").strip()
    if title:
        results.append(title)
    if extract:
        results.append(extract)
    return _dedupe(results)[:4]


def _search_serper(query: str, headers: dict):
    serper_key = os.getenv("SERPER_API_KEY", "").strip()
    if not serper_key:
        return None

    response = requests.post(
        "https://google.serper.dev/search",
        json={"q": query, "num": MAX_RESULTS},
        headers={"X-API-KEY": serper_key, "Content-Type": "application/json", **headers},
        timeout=REQUEST_TIMEOUT_SECONDS,
    )
    response.raise_for_status()
    data = response.json()
    results = []
    for item in data.get("organic", []):
        title = (item.get("title") or "").strip()
        snippet = (item.get("snippet") or "").strip()
        results.append(" - ".join(part for part in (title, snippet) if part))
    return _dedupe(results)[:MAX_RESULTS]


def _search_brave(query: str, headers: dict):
    brave_key = (
        os.getenv("BRAVE_API_KEY", "").strip()
        or os.getenv("BRAVE_SEARCH_API_KEY", "").strip()
    )
    if not brave_key:
        return None

    response = requests.get(
        "https://api.search.brave.com/res/v1/web/search",
        params={"q": query, "count": MAX_RESULTS},
        headers={"X-Subscription-Token": brave_key, "Accept": "application/json", **headers},
        timeout=REQUEST_TIMEOUT_SECONDS,
    )
    response.raise_for_status()
    data = response.json()
    results = []
    for item in data.get("web", {}).get("results", []):
        title = (item.get("title") or "").strip()
        description = (item.get("description") or "").strip()
        results.append(" - ".join(part for part in (title, description) if part))
    return _dedupe(results)[:MAX_RESULTS]


def _search_api(query: str, headers: dict):
    for search_fn in (_search_serper, _search_brave):
        try:
            results = search_fn(query, headers)
        except Exception:
            continue
        if results is not None:
            return results
    return None


def search_google(query: str):
    q = (query or "").strip()
    if not q:
        return []

    headers = {
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/123.0.0.0 Safari/537.36"
        ),
        "Accept-Language": "en-US,en;q=0.9",
    }

    try:
        api_results = _search_api(q, headers)
    except Exception:
        api_results = None
    if api_results is not None:
        return _dedupe(api_results)[:MAX_RESULTS]

    results = []
    started = time.perf_counter()
    for search_fn in (_search_google_html, _search_duckduckgo_html, _search_wikipedia):
        if time.perf_counter() - started >= SEARCH_BUDGET_SECONDS:
            break
        try:
            results.extend(search_fn(q, headers))
        except Exception:
            continue
        if len(_dedupe(results)) >= MAX_RESULTS:
            break

    return _dedupe(results)[:MAX_RESULTS]
