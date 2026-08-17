"""Dashboard HTML y servidor local para visualizar los 5 grupos de MiLoto."""

from __future__ import annotations

import json
import sys
import threading
import webbrowser
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

from miloto import POOL_MAX, POOL_MIN, RESULTS_URL
from miloto.parser import format_iso_date_es
from miloto.predictor import predict_groups
from miloto.scraper import load_draws, load_draws_or_empty, refresh_history, save_draws
from miloto.stats import POOL, compute_stats, overdue_scores

ROOT = Path(__file__).resolve().parent.parent
TEMPLATE = Path(__file__).resolve().parent / "static" / "dashboard.html"
DEFAULT_HTML = ROOT / "web" / "dashboard.html"
DEFAULT_DATA = ROOT / "data" / "miloto_results.json"


def build_payload(
    draws: list[dict[str, Any]],
    seed: int = 20260817,
    source_url: str = RESULTS_URL,
    new_draw_ids: list[int] | None = None,
    fetch_error: str | None = None,
    fetched_at: datetime | None = None,
) -> dict[str, Any]:
    prediction = predict_groups(draws, seed=seed)
    stats = compute_stats(draws)
    overdue = overdue_scores(stats)
    stamp = fetched_at or datetime.now().astimezone()
    new_draw_ids = new_draw_ids or []

    if fetch_error:
        status = (
            "No se pudo consultar baloto.com. Se muestran los grupos con el "
            f"histórico local. Detalle: {fetch_error}"
        )
        warning = True
    elif new_draw_ids:
        newest = max(new_draw_ids)
        status = (
            f"Histórico actualizado desde baloto.com. "
            f"Nuevo sorteo incorporado: #{newest}."
            if len(new_draw_ids) == 1
            else (
                f"Histórico actualizado desde baloto.com. "
                f"{len(new_draw_ids)} sorteos nuevos (hasta #{newest})."
            )
        )
        warning = False
    else:
        status = (
            "Consulta a baloto.com completada. El último sorteo ya estaba en el archivo; "
            "los 5 grupos se recalcularon con ese resultado."
        )
        warning = False

    frequencies = []
    for number in POOL:
        frequencies.append(
            {
                "number": number,
                "count": stats.frequency.get(number, 0),
                "gap": stats.current_gap.get(number, 0),
                "overdue": round(overdue.get(number, 0.0), 2),
                "recent": stats.recent_frequency.get(number, 0),
            }
        )

    analysis = prediction["analysis"]
    analysis["last_date_es"] = format_iso_date_es(analysis["last_date"])
    return {
        **prediction,
        "analysis": analysis,
        "frequencies": frequencies,
        "pool": [POOL_MIN, POOL_MAX],
        "source_url": source_url,
        "fetched_at": stamp.isoformat(timespec="seconds"),
        "fetched_at_es": stamp.strftime("%d/%m/%Y %H:%M:%S"),
        "new_draw_ids": new_draw_ids,
        "fetch_error": fetch_error,
        "warning": warning,
        "status": status,
    }


def render_html(payload: dict[str, Any]) -> str:
    template = TEMPLATE.read_text(encoding="utf-8")
    encoded = json.dumps(payload, ensure_ascii=False).replace("<", "\\u003c")
    if "__PAYLOAD__" not in template:
        raise ValueError("La plantilla HTML no contiene el marcador __PAYLOAD__.")
    return template.replace("__PAYLOAD__", encoded)


def write_dashboard(payload: dict[str, Any], path: str | Path = DEFAULT_HTML) -> Path:
    destination = Path(path)
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(render_html(payload), encoding="utf-8")
    return destination


def refresh_payload(
    data_path: str | Path = DEFAULT_DATA,
    html_path: str | Path = DEFAULT_HTML,
    seed: int = 20260817,
    source_url: str = RESULTS_URL,
    fetch: bool = True,
    fetcher=None,
) -> dict[str, Any]:
    """Consulta la web (si fetch=True), predice y escribe el HTML."""
    fetch_error = None
    new_draw_ids: list[int] = []
    if fetch:
        try:
            draws, new_draw_ids = refresh_history(
                data_path,
                base_url=source_url,
                fetcher=fetcher,
            )
        except Exception as error:  # noqa: BLE001 - queremos degradar a caché local
            fetch_error = str(error)
            draws = load_draws_or_empty(data_path)
            if not draws:
                raise
    else:
        draws = load_draws(data_path)

    payload = build_payload(
        draws,
        seed=seed,
        source_url=source_url,
        new_draw_ids=new_draw_ids,
        fetch_error=fetch_error,
    )
    write_dashboard(payload, html_path)
    save_draws(draws, data_path)
    return payload


class DashboardState:
    def __init__(
        self,
        data_path: Path,
        html_path: Path,
        seed: int,
        source_url: str,
        fetcher=None,
    ) -> None:
        self.data_path = data_path
        self.html_path = html_path
        self.seed = seed
        self.source_url = source_url
        self.fetcher = fetcher
        self.payload: dict[str, Any] = {}

    def refresh(self, fetch: bool = True) -> dict[str, Any]:
        self.payload = refresh_payload(
            data_path=self.data_path,
            html_path=self.html_path,
            seed=self.seed,
            source_url=self.source_url,
            fetch=fetch,
            fetcher=self.fetcher,
        )
        return self.payload


def make_handler(state: DashboardState):
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            path = urlparse(self.path).path
            if path in {"/", "/index.html", "/dashboard.html"}:
                self._send(200, "text/html; charset=utf-8", render_html(state.payload).encode("utf-8"))
            elif path == "/api/data":
                self._send_json(state.payload)
            elif path in {"/api/refresh", "/refresh"}:
                try:
                    payload = state.refresh(fetch=True)
                except Exception as error:  # noqa: BLE001
                    self._send_json({"ok": False, "error": str(error)}, status=500)
                    return
                if path == "/refresh":
                    self.send_response(302)
                    self.send_header("Location", "/")
                    self.end_headers()
                    return
                self._send_json(payload)
            else:
                self._send(404, "text/plain; charset=utf-8", b"Not found")

        def log_message(self, format: str, *args: Any) -> None:
            sys.stderr.write("%s - %s\n" % (self.address_string(), format % args))

        def _send_json(self, payload: dict[str, Any], status: int = 200) -> None:
            body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
            self._send(status, "application/json; charset=utf-8", body)

        def _send(self, status: int, content_type: str, body: bytes) -> None:
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

    return Handler


def serve_dashboard(
    host: str = "127.0.0.1",
    port: int = 8765,
    open_browser: bool = True,
    state: DashboardState | None = None,
) -> ThreadingHTTPServer:
    if state is None:
        raise ValueError("Se requiere un DashboardState.")
    httpd = ThreadingHTTPServer((host, port), make_handler(state))
    url = f"http://{host}:{port}/"
    print(f"Dashboard MiLoto en {url}", file=sys.stderr)
    print(f"HTML generado: {state.html_path}", file=sys.stderr)
    if open_browser:
        threading.Timer(0.4, lambda: webbrowser.open(url)).start()
    return httpd
