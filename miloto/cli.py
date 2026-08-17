"""Interfaz de línea de comandos para analizar y predecir MiLoto."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from miloto import RESULTS_URL, __version__
from miloto.dashboard import DEFAULT_HTML, DashboardState, serve_dashboard
from miloto.predictor import backtest, predict_groups
from miloto.scraper import load_draws, save_draws, scrape_history
from miloto.stats import compute_stats, describe_number, overdue_scores

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_DATA = ROOT / "data" / "miloto_results.json"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="python -m miloto",
        description="Analiza el histórico de MiLoto y propone 5 grupos de números.",
    )
    parser.add_argument("--version", action="version", version=f"miloto {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)

    fetch_cmd = sub.add_parser("fetch", help="Descarga el histórico desde baloto.com")
    fetch_cmd.add_argument("--url", default=RESULTS_URL)
    fetch_cmd.add_argument("--out", default=str(DEFAULT_DATA))

    analyze_cmd = sub.add_parser("analyze", help="Muestra frecuencias, atrasos y forma típica")
    analyze_cmd.add_argument("--data", default=str(DEFAULT_DATA))

    predict_cmd = sub.add_parser("predict", help="Genera 5 grupos candidatos")
    predict_cmd.add_argument("--data", default=str(DEFAULT_DATA))
    predict_cmd.add_argument("--seed", type=int, default=20260817)
    predict_cmd.add_argument("--json", action="store_true")

    backtest_cmd = sub.add_parser("backtest", help="Evalúa el modelo sorteo a sorteo")
    backtest_cmd.add_argument("--data", default=str(DEFAULT_DATA))
    backtest_cmd.add_argument("--min-history", type=int, default=180)
    backtest_cmd.add_argument("--seed", type=int, default=20260817)

    dash_cmd = sub.add_parser(
        "dashboard",
        help="Consulta el último sorteo, recalcula los grupos y abre el HTML",
    )
    dash_cmd.add_argument("--data", default=str(DEFAULT_DATA))
    dash_cmd.add_argument("--html", default=str(DEFAULT_HTML))
    dash_cmd.add_argument("--url", default=RESULTS_URL)
    dash_cmd.add_argument("--seed", type=int, default=20260817)
    dash_cmd.add_argument("--host", default="127.0.0.1")
    dash_cmd.add_argument("--port", type=int, default=8765)
    dash_cmd.add_argument("--no-browser", action="store_true")
    dash_cmd.add_argument(
        "--offline",
        action="store_true",
        help="No consulta baloto.com; usa el histórico local",
    )
    dash_cmd.add_argument(
        "--no-serve",
        action="store_true",
        help="Solo genera web/dashboard.html y termina",
    )

    args = parser.parse_args(argv)
    if args.command == "fetch":
        return _cmd_fetch(args)
    if args.command == "analyze":
        return _cmd_analyze(args)
    if args.command == "predict":
        return _cmd_predict(args)
    if args.command == "backtest":
        return _cmd_backtest(args)
    if args.command == "dashboard":
        return _cmd_dashboard(args)
    parser.error(f"Comando no soportado: {args.command}")
    return 2


def _cmd_fetch(args: argparse.Namespace) -> int:
    print(f"Descargando histórico desde {args.url} ...", file=sys.stderr)

    def on_page(page: int, total: int, rows: int) -> None:
        print(f"  página {page}/{total}: {rows} sorteos", file=sys.stderr)

    draws = scrape_history(base_url=args.url, on_page=on_page)
    path = save_draws(draws, args.out)
    print(f"Guardados {len(draws)} sorteos en {path}")
    print(f"Rango: #{draws[0]['draw_id']} ({draws[0]['date']}) → #{draws[-1]['draw_id']} ({draws[-1]['date']})")
    return 0


def _cmd_analyze(args: argparse.Namespace) -> int:
    draws = load_draws(args.data)
    stats = compute_stats(draws)
    expected = 5 / 39 * stats.n_draws
    print(f"Sorteos analizados: {stats.n_draws}")
    print(f"Último: #{stats.last_draw_id} {stats.last_date} → {format_numbers(stats.last_draw)}")
    print(f"Suma media histórica: {sum(stats.sums) / len(stats.sums):.1f} (esperada ~100)")
    print(f"Frecuencia esperada por número: {expected:.1f}")
    print()
    print("Más frecuentes:")
    for number, count in sorted(stats.frequency.items(), key=lambda item: (-item[1], item[0]))[:10]:
        print(f"  {number:02d}  {count:3d}  ({count - expected:+.1f} vs esperado)")
    print("Menos frecuentes:")
    for number, count in sorted(stats.frequency.items(), key=lambda item: (item[1], item[0]))[:10]:
        print(f"  {number:02d}  {count:3d}  ({count - expected:+.1f} vs esperado)")
    print("Más atrasados ahora:")
    ranking = sorted(overdue_scores(stats).items(), key=lambda item: (-item[1], item[0]))[:10]
    for number, _ in ranking:
        info = describe_number(number, stats)
        print(
            f"  {number:02d}  gap={info['current_gap']:2d}  media={info['mean_gap']:.1f}  "
            f"ratio={info['overdue_ratio']:.2f}x"
        )
    return 0


def _cmd_predict(args: argparse.Namespace) -> int:
    draws = load_draws(args.data)
    result = predict_groups(draws, seed=args.seed)
    if args.json:
        print(json.dumps(result, indent=2, ensure_ascii=False))
        return 0

    analysis = result["analysis"]
    print("MiLoto — 5 grupos candidatos")
    print(f"Histórico: {analysis['draws']} sorteos")
    print(
        f"Último sorteo: #{analysis['last_draw_id']} {analysis['last_date']} "
        f"→ {format_numbers(analysis['last_numbers'])}"
    )
    print(f"Calientes: {format_numbers(analysis['hot'])}")
    print(f"Atrasados: {format_numbers(analysis['overdue'])}")
    print()
    for group in result["groups"]:
        print(f"GRUPO {group['id']} — {group['title']}")
        print(f"  Números: {format_numbers(group['numbers'])}")
        print(f"  {group['reason']}")
        print()
    print(result["disclaimer"])
    return 0


def _cmd_backtest(args: argparse.Namespace) -> int:
    draws = load_draws(args.data)
    print("Ejecutando backtest walk-forward (esto puede tardar)...", file=sys.stderr)
    result = backtest(draws, min_history=args.min_history, seed=args.seed)
    print(json.dumps(result, indent=2, ensure_ascii=False))
    print()
    print(
        "Lectura: 'best_of_5' es el máximo de aciertos entre los 5 grupos "
        "en cada sorteo. Un juego justo debería parecerse al azar; si el "
        "modelo no lo supera de forma clara, confirma que no hay señal fuerte."
    )
    return 0


def _cmd_dashboard(args: argparse.Namespace) -> int:
    state = DashboardState(
        data_path=Path(args.data),
        html_path=Path(args.html),
        seed=args.seed,
        source_url=args.url,
    )
    print("Consultando el último sorteo en baloto.com..." if not args.offline else "Usando histórico local...", file=sys.stderr)
    payload = state.refresh(fetch=not args.offline)
    analysis = payload["analysis"]
    print(payload["status"])
    print(
        f"Último sorteo: #{analysis['last_draw_id']} {analysis['last_date_es']} "
        f"→ {format_numbers(analysis['last_numbers'])}"
    )
    for group in payload["groups"]:
        print(f"  Grupo {group['id']}: {format_numbers(group['numbers'])}  ({group['title']})")
    print(f"HTML: {state.html_path}")
    if args.no_serve:
        return 0
    httpd = serve_dashboard(
        host=args.host,
        port=args.port,
        open_browser=not args.no_browser,
        state=state,
    )
    print("Ctrl+C para detener el servidor.", file=sys.stderr)
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\nServidor detenido.", file=sys.stderr)
        httpd.shutdown()
    return 0


def format_numbers(numbers) -> str:
    return " - ".join(f"{int(n):02d}" for n in numbers)
