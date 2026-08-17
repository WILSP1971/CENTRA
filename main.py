#!/usr/bin/env python3
"""Actualiza el histórico de Baloto, predice 5 grupos y abre el HTML.

Uso desde VS Code:
  1. Abra esta carpeta como workspace.
  2. Ejecute "Predecir Baloto" (F5) o: python main.py
Cada corrida consulta https://www.baloto.com/resultados y refresca el tablero.
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from baloto.algorithm import predict_groups
from baloto.report import write_and_open
from baloto.scraper import update_history


def main() -> int:
    print("=" * 64)
    print("  Predictor Baloto — histórico oficial + 5 grupos")
    print("=" * 64)
    history = update_history()
    print("Calculando grupos con el algoritmo estadístico...")
    prediction = predict_groups(history["draws"], kind="baloto")
    report = write_and_open(history, prediction)
    print(f"Tablero HTML: {report}")
    print("Se intentó abrir el archivo en el navegador predeterminado.")
    print()
    for group in prediction["groups"]:
        nums = " - ".join(f"{n:02d}" for n in group["numbers"])
        superbalota = f"{group['superbalota']:02d}"
        print(f"  Grupo {group['id']} {group['name']:<22} {nums}  ★ {superbalota}")
    latest = prediction["stats"]["latest"]
    print()
    print(
        f"Último sorteo usado: #{latest['id']} "
        f"({latest.get('date_label') or latest.get('date')})"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
