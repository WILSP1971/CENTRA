#!/usr/bin/env python3
"""Punto de entrada para VS Code: actualiza MiLoto y abre el dashboard HTML.

En VS Code: abre este archivo y pulsa F5, o el botón Run (▶️).
También puedes usar Terminal > Run Task > "MiLoto: actualizar y abrir dashboard".
"""

from miloto.cli import main

if __name__ == "__main__":
    raise SystemExit(main(["dashboard"]))
