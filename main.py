#!/usr/bin/env python3
"""Actualiza el histórico de Baloto, predice 5 grupos por sorteo y abre el HTML.

Uso desde VS Code:
  1. Abra esta carpeta como workspace.
  2. Ejecute "Predecir Baloto y Revancha" (F5) o: python main.py
Cada corrida consulta https://www.baloto.com/resultados y refresca el tablero.
El mismo algoritmo se aplica a Baloto y a Revancha.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from baloto.algorithm import GAME_LABELS, GAMES, predict_all
from baloto.report import write_and_open
from baloto.scraper import update_history


def _print_groups(kind: str, prediction: dict) -> None:
    label = GAME_LABELS[kind]
    latest = prediction["stats"]["latest"]
    print()
    print(f"  {label}  —  último #{latest['id']} ({latest.get('date_label') or latest.get('date')})")
    for group in prediction["groups"]:
        nums = " - ".join(f"{n:02d}" for n in group["numbers"])
        superbalota = f"{group['superbalota']:02d}"
        print(f"    Grupo {group['id']} {group['name']:<22} {nums}  ★ {superbalota}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Predictor Baloto / Revancha")
    parser.add_argument(
        "--no-open",
        action="store_true",
        help="Genera el HTML sin abrir el navegador",
    )
    args = parser.parse_args(argv)

    print("=" * 64)
    print("  Predictor Baloto y Revancha — mismo algoritmo, dos urnas")
    print("=" * 64)
    history = update_history()
    print("Calculando 5 grupos para Baloto y 5 para Revancha...")
    predictions = predict_all(history["draws"])
    report = write_and_open(history, predictions, open_browser=not args.no_open)
    print(f"Tablero HTML: {report}")
    if args.no_open:
        print("Navegador omitido (--no-open).")
    else:
        print("Se intentó abrir el archivo en el navegador predeterminado.")
    for kind in GAMES:
        _print_groups(kind, predictions[kind])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
