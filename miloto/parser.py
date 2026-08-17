"""Parseo de fechas en español y del HTML de resultados de MiLoto."""

from __future__ import annotations

import re
from datetime import date
from typing import Any

MONTHS = {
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

DATE_RE = re.compile(
    r"(\d{1,2})\s+de\s+([A-Za-zÁÉÍÓÚáéíóú]+)\s+de\s+(\d{4})",
    re.IGNORECASE,
)
SPAN_RE = re.compile(r"<span>\s*(\d+)\s*</span>", re.IGNORECASE)
DRAW_RE = re.compile(r"/miloto/resultados-miloto/(\d+)/")
PAGE_RE = re.compile(r"Página\s+(\d+)\s+de\s+(\d+)", re.IGNORECASE)
ROW_RE = re.compile(r"<tr>(.*?)</tr>", re.IGNORECASE | re.DOTALL)


def parse_spanish_date(text: str) -> date:
    match = DATE_RE.search(text)
    if not match:
        raise ValueError(f"No se pudo interpretar la fecha: {text!r}")
    day = int(match.group(1))
    month_name = match.group(2).lower()
    month = MONTHS.get(month_name)
    if month is None:
        raise ValueError(f"Mes no reconocido: {month_name!r}")
    year = int(match.group(3))
    return date(year, month, day)


MONTH_NAMES = {number: name for name, number in MONTHS.items()}
WEEKDAYS = (
    "lunes",
    "martes",
    "miércoles",
    "jueves",
    "viernes",
    "sábado",
    "domingo",
)


def format_iso_date_es(iso_date: str) -> str:
    parsed = date.fromisoformat(iso_date)
    return (
        f"{WEEKDAYS[parsed.weekday()]} {parsed.day} de "
        f"{MONTH_NAMES[parsed.month]} de {parsed.year}"
    )


def parse_results_page(html: str) -> dict[str, Any]:
    """Extrae sorteos y metadatos de paginación de una página de resultados."""
    page_match = PAGE_RE.search(html)
    current_page = int(page_match.group(1)) if page_match else 1
    total_pages = int(page_match.group(2)) if page_match else 1

    draws: list[dict[str, Any]] = []
    for row in ROW_RE.findall(html):
        if "td-results" not in row:
            continue
        date_match = DATE_RE.search(re.sub(r"<[^>]+>", " ", row))
        numbers = [int(value) for value in SPAN_RE.findall(row)]
        draw_match = DRAW_RE.search(row)
        if not date_match or not draw_match or len(numbers) < 5:
            continue
        parsed_date = parse_spanish_date(date_match.group(0))
        draws.append(
            {
                "draw_id": int(draw_match.group(1)),
                "date": parsed_date.isoformat(),
                "date_raw": date_match.group(0),
                "numbers": sorted(numbers[:5]),
            }
        )

    return {
        "current_page": current_page,
        "total_pages": total_pages,
        "draws": draws,
    }
