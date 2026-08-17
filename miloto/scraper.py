"""Descarga el histórico de resultados de MiLoto desde baloto.com."""

from __future__ import annotations

import json
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any, Callable

from miloto.parser import parse_results_page

DEFAULT_URL = "https://www.baloto.com/miloto/resultados/"
USER_AGENT = "CENTRA-MiLoto-Analyzer/1.0 (+https://github.com/WILSP1971/CENTRA)"


def fetch_url(url: str, timeout: int = 30) -> str:
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return response.read().decode("utf-8", "replace")


def scrape_history(
    base_url: str = DEFAULT_URL,
    delay_seconds: float = 0.15,
    fetcher: Callable[[str], str] | None = None,
    on_page: Callable[[int, int, int], None] | None = None,
) -> list[dict[str, Any]]:
    """Recorre todas las páginas del histórico y devuelve sorteos únicos ordenados."""
    get = fetcher or fetch_url
    first_html = _fetch_with_retry(get, base_url)
    first_page = parse_results_page(first_html)
    total_pages = first_page["total_pages"]
    collected: list[dict[str, Any]] = list(first_page["draws"])
    if on_page:
        on_page(1, total_pages, len(first_page["draws"]))

    for page in range(2, total_pages + 1):
        time.sleep(delay_seconds)
        separator = "&" if "?" in base_url else "?"
        html = _fetch_with_retry(get, f"{base_url}{separator}page={page}")
        parsed = parse_results_page(html)
        collected.extend(parsed["draws"])
        if on_page:
            on_page(page, total_pages, len(parsed["draws"]))

    unique: dict[int, dict[str, Any]] = {}
    for draw in collected:
        unique[draw["draw_id"]] = draw
    return sorted(unique.values(), key=lambda item: item["draw_id"])


def save_draws(draws: list[dict[str, Any]], path: str | Path) -> Path:
    destination = Path(path)
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(
        json.dumps(draws, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    return destination


def load_draws(path: str | Path) -> list[dict[str, Any]]:
    payload = json.loads(Path(path).read_text(encoding="utf-8"))
    if not isinstance(payload, list) or not payload:
        raise ValueError(f"El archivo {path} no contiene sorteos.")
    return payload


def _fetch_with_retry(fetcher: Callable[[str], str], url: str, attempts: int = 4) -> str:
    last_error: Exception | None = None
    for attempt in range(attempts):
        try:
            return fetcher(url)
        except (urllib.error.URLError, TimeoutError, OSError) as error:
            last_error = error
            time.sleep(2 ** attempt)
    raise RuntimeError(f"No se pudo descargar {url}: {last_error}") from last_error
