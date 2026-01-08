from __future__ import annotations

import html as html_module
import re
import urllib.parse
import urllib.request
from html.parser import HTMLParser

try:
    from bs4 import BeautifulSoup  # type: ignore
except Exception:
    BeautifulSoup = None

GESETZE_BASE_URL = "https://www.gesetze-im-internet.de/cgi-bin/htsearch"
VERWALTUNGSVORSCHRIFTEN_BASE_URL = (
    "https://www.verwaltungsvorschriften-im-internet.de/cgi-bin/htsearch"
)
DEFAULT_CONFIG = "Gesamt_bmjhome2005"
VERWALTUNGSVORSCHRIFTEN_CONFIG = "Gesamt_vwvbund"
USER_AGENT = "gesetze-im-internet-mcp/0.1 (fastmcp)"
ALLOWED_HOSTS = {
    "gesetze-im-internet.de",
    "www.gesetze-im-internet.de",
    "verwaltungsvorschriften-im-internet.de",
    "www.verwaltungsvorschriften-im-internet.de",
}


class _SearchResultsParser(HTMLParser):
    def __init__(self, base_url: str) -> None:
        super().__init__()
        self._base_url = base_url
        self._in_dt = False
        self._in_dd = False
        self._in_a = False
        self._title_buffer: list[str] = []
        self._dd_buffer: list[str] = []
        self._current_url: str | None = None
        self._last_result: dict[str, str] | None = None
        self.results: list[dict[str, str]] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag == "dt":
            self._in_dt = True
            self._current_url = None
            self._title_buffer = []
            return
        if tag == "a" and self._in_dt:
            self._in_a = True
            self._title_buffer = []
            href = None
            for key, value in attrs:
                if key == "href":
                    href = value
                    break
            if href:
                self._current_url = urllib.parse.urljoin(self._base_url, href)
            return
        if tag == "dd":
            self._in_dd = True
            self._dd_buffer = []

    def handle_endtag(self, tag: str) -> None:
        if tag == "a" and self._in_a:
            self._in_a = False
            title = "".join(self._title_buffer).strip()
            if self._current_url and title:
                result = {"title": title, "url": self._current_url}
                self.results.append(result)
                self._last_result = result
            self._current_url = None
            self._title_buffer = []
            return
        if tag == "dt":
            self._in_dt = False
            return
        if tag == "dd":
            self._in_dd = False
            snippet = " ".join(part.strip() for part in self._dd_buffer).strip()
            if snippet and self._last_result is not None:
                self._last_result["snippet"] = snippet
            self._dd_buffer = []

    def handle_data(self, data: str) -> None:
        if self._in_a:
            self._title_buffer.append(data)
        elif self._in_dd:
            self._dd_buffer.append(data)


def _fetch_html(url: str) -> str:
    request = urllib.request.Request(
        url,
        headers={"User-Agent": USER_AGENT, "Accept-Language": "de,en;q=0.8"},
    )
    with urllib.request.urlopen(request, timeout=20) as response:
        raw = response.read()
        encoding = response.headers.get_content_charset() or "iso-8859-1"
    return raw.decode(encoding, errors="replace")


def _parse_results(html_text: str, base_url: str) -> list[dict[str, str]]:
    lower = html_text.lower()
    if "no matches were found" in lower or "keine treffer" in lower:
        return []

    if BeautifulSoup is not None:
        soup = BeautifulSoup(html_text, "html.parser")
        results: list[dict[str, str]] = []
        for dt in soup.find_all("dt"):
            link = dt.find("a")
            if not link or not link.get("href"):
                continue
            title = link.get_text(" ", strip=True)
            if not title:
                continue
            url = urllib.parse.urljoin(base_url, link.get("href"))
            snippet = None
            dd = dt.find_next_sibling("dd")
            if dd:
                snippet = dd.get_text(" ", strip=True)
            result = {"title": title, "url": url}
            if snippet:
                result["snippet"] = snippet
            results.append(result)
        return results

    parser = _SearchResultsParser(base_url)
    parser.feed(html_text)
    return parser.results


def _normalize_text(text: str) -> str:
    lines: list[str] = []
    for raw in text.splitlines():
        line = " ".join(raw.split())
        if line:
            lines.append(line)
    return "\n".join(lines)


class _TextExtractor(HTMLParser):
    _BLOCK_TAGS = {
        "p",
        "div",
        "br",
        "li",
        "dd",
        "dt",
        "h1",
        "h2",
        "h3",
        "h4",
        "h5",
        "h6",
        "tr",
    }
    _SKIP_TAGS = {"script", "style", "noscript"}

    def __init__(self) -> None:
        super().__init__()
        self._parts: list[str] = []
        self._skip_depth = 0

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag in self._SKIP_TAGS:
            self._skip_depth += 1
            return
        if self._skip_depth > 0:
            return
        if tag in self._BLOCK_TAGS:
            self._parts.append("\n")

    def handle_endtag(self, tag: str) -> None:
        if tag in self._SKIP_TAGS:
            self._skip_depth = max(0, self._skip_depth - 1)
            return
        if self._skip_depth > 0:
            return
        if tag in self._BLOCK_TAGS:
            self._parts.append("\n")

    def handle_data(self, data: str) -> None:
        if self._skip_depth > 0:
            return
        self._parts.append(data)

    def text(self) -> str:
        return "".join(self._parts)


def _extract_title_fallback(html_text: str) -> str:
    match = re.search(r"<title>(.*?)</title>", html_text, re.IGNORECASE | re.DOTALL)
    if not match:
        return ""
    title = html_module.unescape(match.group(1))
    title = " ".join(title.split())
    return title


def _extract_law_text(html_text: str) -> tuple[str, str]:
    title = _extract_title_fallback(html_text)
    extractor = _TextExtractor()
    extractor.feed(html_text)
    return title, _normalize_text(extractor.text())


def gesetze_full_text_search(
    query: str, operator: str = "and", max_results: int = 20
) -> dict[str, object]:
    """
    Search gesetze-im-internet.de with AND/OR support

    Args:
        query: The search query
        operator: The search operator (and or or)
        max_results: The maximum number of results to return

    Returns:
        A dictionary containing the search results, most relevant first and cascading down to the least relevant.
    """
    if not isinstance(query, str) or not query.strip():
        raise ValueError("query must be a non-empty string")

    normalized_operator = operator.strip().lower()
    if normalized_operator not in {"and", "or"}:
        raise ValueError("operator must be 'and' or 'or'")

    params = {
        "config": DEFAULT_CONFIG,
        "method": normalized_operator,
        "words": query.strip(),
        "suche": "Suchen",
    }
    search_url = f"{GESETZE_BASE_URL}?{urllib.parse.urlencode(params)}"
    html_text = _fetch_html(search_url)
    all_results = _parse_results(html_text, GESETZE_BASE_URL)

    returned = all_results
    truncated = False
    if max_results and max_results > 0:
        returned = all_results[:max_results]
        truncated = len(all_results) > len(returned)

    return {
        "query": query.strip(),
        "operator": normalized_operator,
        "url": search_url,
        "count": len(all_results),
        "returned": len(returned),
        "truncated": truncated,
        "results": returned,
    }


def verwaltungsvorschriften_full_text_search(
    query: str,
    operator: str = "and",
    max_results: int = 20,
) -> dict[str, object]:
    """
    Search verwaltungsvorschriften-im-internet.de with AND/OR support

    Args:
        query: The search query
        operator: The search operator (and or or)
        max_results: The maximum number of results to return

    Returns:
        A dictionary containing the search results, most relevant first and cascading down to the least relevant.
    """
    if not isinstance(query, str) or not query.strip():
        raise ValueError("query must be a non-empty string")

    normalized_operator = operator.strip().lower()
    if normalized_operator not in {"and", "or"}:
        raise ValueError("operator must be 'and' or 'or'")

    params = {
        "config": VERWALTUNGSVORSCHRIFTEN_CONFIG,
        "method": normalized_operator,
        "words": query.strip(),
        "suche": "Suchen",
    }
    search_url = f"{VERWALTUNGSVORSCHRIFTEN_BASE_URL}?{urllib.parse.urlencode(params)}"
    html_text = _fetch_html(search_url)
    all_results = _parse_results(html_text, VERWALTUNGSVORSCHRIFTEN_BASE_URL)

    returned = all_results
    truncated = False
    if max_results and max_results > 0:
        returned = all_results[:max_results]
        truncated = len(all_results) > len(returned)

    return {
        "query": query.strip(),
        "operator": normalized_operator,
        "url": search_url,
        "count": len(all_results),
        "returned": len(returned),
        "truncated": truncated,
        "results": returned,
    }


def gesetze_read(url: str, max_chars: int = 20000) -> dict[str, object]:
    """
    Fetch and parse a law page from gesetze-im-internet.de or verwaltungsvorschriften-im-internet.de.

    Args:
        url: Full URL to a law page returned by full_text_search.
        max_chars: Maximum number of characters to return in text. Use 0 for no limit.
    """
    if not isinstance(url, str) or not url.strip():
        raise ValueError("url must be a non-empty string")

    parsed = urllib.parse.urlparse(url)
    if parsed.scheme not in {"http", "https"}:
        raise ValueError("url must start with http or https")
    host = parsed.netloc.lower()
    if host not in ALLOWED_HOSTS:
        raise ValueError(
            "url must be on gesetze-im-internet.de or verwaltungsvorschriften-im-internet.de"
        )

    html_text = _fetch_html(url)
    title, text = _extract_law_text(html_text)

    truncated = False
    if max_chars and max_chars > 0 and len(text) > max_chars:
        text = text[:max_chars].rstrip()
        truncated = True

    return {
        "url": url,
        "title": title,
        "text": text,
        "text_length": len(text),
        "truncated": truncated,
    }
