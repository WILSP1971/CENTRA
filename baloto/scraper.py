"""Descarga y actualiza el histórico oficial de Baloto.

Fuente: https://www.baloto.com/resultados
Cada ejecución consulta el último sorteo. Si hay novedades, completa
páginas nuevas hasta solapar con la caché local.
"""

from __future__ import annotations

import json
import re
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

RESULTS_URL = "https://www.baloto.com/resultados"
USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/124.0.0.0 Safari/537.36"
)
REQUEST_TIMEOUT = 25
MAX_RETRIES = 4
MAX_WORKERS = 8

MESES = {
    "enero": 1,
    "febrero": 2,
    "marzo": 3,
    "abril": 4,
    "mayo": 5,
    "junio": 6,
    "julio": 7,
    "agosto": 8,
    "septiembre": 9,
    "octubre": 10,
    "noviembre": 11,
    "diciembre": 12,
}

PAGE_RE = re.compile(r"Página\s+(\d+)\s+de\s+(\d+)", re.IGNORECASE)
DRAW_HEADER_RE = re.compile(r"Resultado sorteo\s+#(\d+)", re.IGNORECASE)
JACKPOT_RE = re.compile(
    r"BALOTO</strong>.*?\$([0-9.]+).*?MILLONES",
    re.IGNORECASE | re.DOTALL,
)
REVANCHA_JACKPOT_RE = re.compile(
    r"REVANCHA</strong>.*?\$([0-9.]+).*?MILLONES",
    re.IGNORECASE | re.DOTALL,
)
NEXT_DRAW_RE = re.compile(
    r"PRÓXIMO SORTEO</div>\s*<div[^>]*>([^<]+)</div>\s*<div[^>]*>([^<]+)</div>",
    re.IGNORECASE | re.DOTALL,
)
ROW_RE = re.compile(
    r'<tr>\s*<td>\s*<img[^>]+/(baloto|revancha)-kind\.png[^>]*>\s*</td>'
    r'\s*<td class="creation-date-results">([^<]+)</td>'
    r'\s*<td[^>]*>\s*(\d{2})\s*-\s*(\d{2})\s*-\s*(\d{2})\s*-\s*(\d{2})\s*-\s*(\d{2})'
    r'\s*-\s*<span class="balota-red-results">(\d{2})</span>\s*</td>'
    r'\s*<td>\s*<a[^>]+href="(/resultados-(?:baloto|revancha)/\d+)"',
    re.IGNORECASE | re.DOTALL,
)
DATE_RE = re.compile(
    r"(\d{1,2})\s+de\s+([A-Za-zÁÉÍÓÚáéíóú]+)\s+de\s+(\d{4})",
    re.IGNORECASE,
)


class ScrapeError(RuntimeError):
    """Fallo al leer o interpretar la página de resultados."""


def default_cache_path() -> Path:
    return Path(__file__).resolve().parent.parent / "data" / "historico.json"


def fetch_html(url: str, retries: int = MAX_RETRIES) -> str:
    last_error: Exception | None = None
    for attempt in range(1, retries + 1):
        request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
        try:
            with urllib.request.urlopen(request, timeout=REQUEST_TIMEOUT) as response:
                charset = response.headers.get_content_charset() or "utf-8"
                return response.read().decode(charset, errors="replace")
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            last_error = exc
            time.sleep(min(2 ** attempt, 8))
    raise ScrapeError(f"No se pudo descargar {url}: {last_error}") from last_error


def parse_spanish_date(label: str) -> str:
    match = DATE_RE.search(label.strip())
    if not match:
        return ""
    day = int(match.group(1))
    month_name = match.group(2).lower().replace("á", "a").replace("é", "e")
    year = int(match.group(3))
    month = MESES.get(month_name)
    if not month:
        return ""
    return f"{year:04d}-{month:02d}-{day:02d}"


def parse_results_page(html: str) -> dict[str, Any]:
    page_match = PAGE_RE.search(html)
    current_page = int(page_match.group(1)) if page_match else 1
    total_pages = int(page_match.group(2)) if page_match else 1

    header_match = DRAW_HEADER_RE.search(html)
    latest_draw_id = int(header_match.group(1)) if header_match else None

    jackpot = None
    jackpot_match = JACKPOT_RE.search(html)
    if jackpot_match:
        jackpot = jackpot_match.group(1)

    revancha_jackpot = None
    revancha_match = REVANCHA_JACKPOT_RE.search(html)
    if revancha_match:
        revancha_jackpot = revancha_match.group(1)

    next_draw = None
    next_match = NEXT_DRAW_RE.search(html)
    if next_match:
        next_draw = f"{next_match.group(1).strip()} {next_match.group(2).strip()}"

    draws: list[dict[str, Any]] = []
    for match in ROW_RE.finditer(html):
        kind = match.group(1).lower()
        date_label = match.group(2).strip()
        numbers = [int(match.group(i)) for i in range(3, 8)]
        superbalota = int(match.group(8))
        path = match.group(9)
        draw_id = int(path.rsplit("/", 1)[-1])
        draws.append(
            {
                "id": draw_id,
                "kind": kind,
                "date": parse_spanish_date(date_label),
                "date_label": date_label,
                "numbers": numbers,
                "superbalota": superbalota,
                "url": f"https://www.baloto.com{path}",
            }
        )

    if not draws:
        raise ScrapeError(
            "No se encontraron sorteos en la página. El HTML de Baloto pudo cambiar."
        )

    return {
        "current_page": current_page,
        "total_pages": total_pages,
        "latest_draw_id": latest_draw_id,
        "jackpot": jackpot,
        "revancha_jackpot": revancha_jackpot,
        "next_draw": next_draw,
        "draws": draws,
    }


def _draw_key(draw: dict[str, Any]) -> tuple[int, str]:
    return (int(draw["id"]), str(draw["kind"]))


def merge_draws(*groups: list[dict[str, Any]]) -> list[dict[str, Any]]:
    merged: dict[tuple[int, str], dict[str, Any]] = {}
    for group in groups:
        for draw in group:
            merged[_draw_key(draw)] = draw
    return sorted(
        merged.values(),
        key=lambda item: (
            item.get("date") or "",
            item["id"],
            1 if item.get("kind") == "baloto" else 0,
        ),
        reverse=True,
    )


def load_cache(path: Path | None = None) -> dict[str, Any] | None:
    cache_path = path or default_cache_path()
    if not cache_path.exists():
        return None
    try:
        return json.loads(cache_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None


def save_cache(payload: dict[str, Any], path: Path | None = None) -> Path:
    cache_path = path or default_cache_path()
    cache_path.parent.mkdir(parents=True, exist_ok=True)
    cache_path.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    return cache_path


def _fetch_page(page: int) -> dict[str, Any]:
    url = RESULTS_URL if page <= 1 else f"{RESULTS_URL}?page={page}"
    return parse_results_page(fetch_html(url))


def update_history(
    cache_path: Path | None = None,
    progress: Any = print,
) -> dict[str, Any]:
    """Consulta el último sorteo y actualiza el histórico local."""
    cache_path = cache_path or default_cache_path()
    cached = load_cache(cache_path) or {}
    cached_draws = list(cached.get("draws") or [])
    known_ids = {draw["id"] for draw in cached_draws}

    progress(f"Consultando último sorteo en {RESULTS_URL} ...")
    first = _fetch_page(1)
    latest_id = first.get("latest_draw_id") or max(d["id"] for d in first["draws"])
    total_pages = int(first["total_pages"])
    progress(
        f"Último sorteo oficial: #{latest_id} | "
        f"histórico web: {total_pages} páginas"
    )

    newest_cached = max(known_ids) if known_ids else 0
    collected = list(first["draws"])

    if not cached_draws:
        progress("Caché vacía: descargando todo el histórico oficial...")
        with ThreadPoolExecutor(max_workers=MAX_WORKERS) as pool:
            futures = {
                pool.submit(_fetch_page, page): page
                for page in range(2, total_pages + 1)
            }
            for future in as_completed(futures):
                page = futures[future]
                parsed = future.result()
                collected.extend(parsed["draws"])
                progress(f"  Página {page}/{total_pages} ({len(parsed['draws'])} filas)")
    elif latest_id > newest_cached:
        progress(
            f"Hay sorteos nuevos (#{newest_cached} → #{latest_id}). "
            "Descargando páginas recientes hasta solapar con la caché..."
        )
        for page in range(2, total_pages + 1):
            parsed = _fetch_page(page)
            collected.extend(parsed["draws"])
            progress(f"  Página {page}/{total_pages} ({len(parsed['draws'])} filas)")
            if any(draw["id"] in known_ids for draw in parsed["draws"]):
                progress("Solape con la caché alcanzado.")
                break
    else:
        progress("El histórico local ya incluye el último sorteo.")

    draws = merge_draws(cached_draws, collected)
    payload = {
        "source": RESULTS_URL,
        "updated_at": datetime.now(timezone.utc).isoformat(),
        "latest_draw_id": latest_id,
        "total_pages": total_pages,
        "jackpot": first.get("jackpot"),
        "revancha_jackpot": first.get("revancha_jackpot"),
        "next_draw": first.get("next_draw"),
        "draw_count": len(draws),
        "draws": draws,
    }
    save_cache(payload, cache_path)
    progress(f"Histórico actualizado: {len(draws)} resultados guardados.")
    return payload
