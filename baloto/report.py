"""Genera y abre el tablero HTML con los 5 grupos predichos."""

from __future__ import annotations

import html
import webbrowser
from datetime import datetime
from pathlib import Path
from typing import Any

from baloto.algorithm import MAIN_MAX, MAIN_MIN, SUPER_MAX, SUPER_MIN

GROUP_COLORS = [
    ("#fff200", "#0c2577"),
    ("#4cc9f0", "#062447"),
    ("#ff7b54", "#3b1408"),
    ("#7cffb2", "#06301c"),
    ("#d4a1ff", "#2a1050"),
]


def default_report_path() -> Path:
    return Path(__file__).resolve().parent.parent / "output" / "predicciones.html"


def _ball(number: int, kind: str = "yellow") -> str:
    css = "ball super" if kind == "red" else "ball"
    return f'<span class="{css}">{int(number):02d}</span>'


def _heat_grid(freq: dict[int, int], limit: int, accent: str = "yellow") -> str:
    peak = max((freq.get(n, 0) for n in range(1, limit + 1)), default=1) or 1
    cells = []
    for number in range(1, limit + 1):
        count = int(freq.get(number, 0))
        intensity = 0.12 + 0.88 * (count / peak)
        if accent == "red":
            bg = f"rgba(222,32,39,{intensity:.2f})"
            fg = "#fff" if intensity > 0.45 else "#ffd9dc"
        else:
            bg = f"rgba(255,242,0,{intensity:.2f})"
            fg = "#0c2577" if intensity > 0.35 else "#d7e3ff"
        cells.append(
            f'<div class="heat" style="background:{bg};color:{fg}" '
            f'title="#{number:02d}: {count} veces">'
            f"<strong>{number:02d}</strong><small>{count}</small></div>"
        )
    return "".join(cells)


def _recent_rows(recent: list[dict[str, Any]]) -> str:
    rows = []
    for draw in recent:
        balls = "".join(_ball(n) for n in draw["numbers"]) + _ball(draw["superbalota"], "red")
        kind = "Baloto" if draw.get("kind") == "baloto" else "Revancha"
        rows.append(
            "<tr>"
            f"<td>#{draw['id']}</td>"
            f"<td>{html.escape(str(draw.get('date_label') or draw.get('date') or ''))}</td>"
            f"<td>{kind}</td>"
            f'<td class="mini-balls">{balls}</td>'
            "</tr>"
        )
    return "".join(rows)


def _group_cards(groups: list[dict[str, Any]]) -> str:
    cards = []
    for group, (accent, ink) in zip(groups, GROUP_COLORS):
        balls = "".join(_ball(n) for n in group["numbers"])
        super_ball = _ball(group["superbalota"], "red")
        line = " - ".join(f"{n:02d}" for n in group["numbers"]) + f" ★ {group['superbalota']:02d}"
        cards.append(
            f"""
            <article class="card" style="--accent:{accent};--ink:{ink}">
              <div class="card-kicker">Grupo {group['id']}</div>
              <h2>{html.escape(group['name'])}</h2>
              <p class="subtitle">{html.escape(group['subtitle'])}</p>
              <div class="ticket">{balls}{super_ball}</div>
              <button class="copy" data-line="{html.escape(line)}" type="button">Copiar jugada</button>
              <div class="meta">
                <span>Fuerza {group['strength']}</span>
                <span>Equilibrio {group['balance']}</span>
                <span>Suma {int(group['features']['sum'])}</span>
                <span>Impares {int(group['features']['odd'])}</span>
              </div>
              <p class="method">{html.escape(group['method'])}</p>
            </article>
            """
        )
    return "".join(cards)


def render_html(history: dict[str, Any], prediction: dict[str, Any]) -> str:
    stats = prediction["stats"]
    latest = stats["latest"]
    profile = stats["profile"]
    backtest = prediction.get("backtest") or {}
    generated = datetime.now().strftime("%d/%m/%Y %H:%M:%S")
    jackpot = history.get("jackpot") or "—"
    next_draw = history.get("next_draw") or "Lunes, miércoles y sábados"
    kind_label = "Baloto" if prediction.get("kind") == "baloto" else "Baloto + Revancha"

    backtest_html = "Sin muestra suficiente para evaluar."
    if backtest.get("samples"):
        backtest_html = (
            f"En los últimos {backtest['samples']} sorteos, cada boleto acertó "
            f"<strong>{backtest['avg_hits_per_ticket']}</strong> números en promedio "
            f"(azar esperado: {backtest['random_expected']}). "
            f"El mejor de los 5 grupos promedió "
            f"<strong>{backtest['best_ticket_avg']}</strong> aciertos."
        )

    hot = " ".join(_ball(n) for n in stats["hot"][:8])
    cold = " ".join(_ball(n) for n in stats["cold"][:8])
    latest_balls = "".join(_ball(n) for n in latest["numbers"]) + _ball(
        latest["superbalota"], "red"
    )

    return f"""<!DOCTYPE html>
<html lang="es">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>Predicción Baloto — 5 grupos</title>
  <style>
    :root {{
      --navy: #071433;
      --blue: #0c2577;
      --yellow: #fff200;
      --red: #de2027;
      --paper: #f4f7ff;
      --muted: #9db0d6;
    }}
    * {{ box-sizing: border-box; }}
    body {{
      margin: 0;
      font-family: "Segoe UI", Tahoma, sans-serif;
      background:
        radial-gradient(circle at top right, #16357a 0%, transparent 32%),
        linear-gradient(180deg, #050b1c 0%, #0a1a40 45%, #071028 100%);
      color: #eef3ff;
      min-height: 100vh;
    }}
    .wrap {{ width: min(1180px, 94vw); margin: 0 auto; padding: 32px 0 64px; }}
    header {{
      display: grid;
      grid-template-columns: 1.3fr .7fr;
      gap: 24px;
      align-items: center;
      margin-bottom: 28px;
    }}
    .badge {{
      display: inline-block;
      background: var(--yellow);
      color: var(--blue);
      font-weight: 800;
      letter-spacing: .08em;
      font-size: 12px;
      padding: 6px 12px;
      border-radius: 999px;
      text-transform: uppercase;
    }}
    h1 {{ font-size: clamp(28px, 5vw, 48px); margin: 12px 0 8px; }}
    .lead {{ color: var(--muted); max-width: 62ch; line-height: 1.5; }}
    .panel {{
      background: rgba(255,255,255,.06);
      border: 1px solid rgba(255,255,255,.12);
      border-radius: 24px;
      padding: 22px;
    }}
    .last-label {{ color: var(--muted); font-size: 13px; text-transform: uppercase; letter-spacing: .08em; }}
    .last-title {{ margin: 6px 0 14px; font-size: 22px; }}
    .ticket, .mini-balls {{ display: flex; gap: 8px; flex-wrap: wrap; align-items: center; }}
    .ball {{
      width: 52px; height: 52px; border-radius: 50%;
      display: grid; place-items: center;
      font-weight: 800; color: #0c2577;
      background: radial-gradient(circle at 30% 30%, #fff 0%, #fff200 42%, #e6c200 100%);
      box-shadow: 0 8px 16px rgba(0,0,0,.25);
    }}
    .ball.super {{
      color: #fff;
      background: radial-gradient(circle at 30% 30%, #ff8a8a 0%, #de2027 48%, #8f1014 100%);
    }}
    .mini-balls .ball {{ width: 34px; height: 34px; font-size: 13px; box-shadow: none; }}
    .grid {{
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(280px, 1fr));
      gap: 18px;
      margin: 28px 0;
    }}
    .card {{
      background: linear-gradient(180deg, rgba(255,255,255,.1), rgba(255,255,255,.04));
      border: 1px solid rgba(255,255,255,.12);
      border-top: 4px solid var(--accent);
      border-radius: 22px;
      padding: 20px;
      min-height: 100%;
    }}
    .card-kicker {{
      font-size: 12px; letter-spacing: .14em; text-transform: uppercase;
      color: var(--accent); font-weight: 800;
    }}
    .card h2 {{ margin: 6px 0 4px; }}
    .subtitle {{ color: var(--muted); margin-top: 0; }}
    .card .ticket {{ margin: 16px 0 10px; }}
    .card .ball {{ width: 46px; height: 46px; }}
    .copy {{
      background: transparent;
      color: var(--accent);
      border: 1px solid var(--accent);
      border-radius: 999px;
      padding: 6px 12px;
      font-weight: 700;
      cursor: pointer;
      margin-bottom: 12px;
    }}
    .copy:hover {{ background: var(--accent); color: var(--ink); }}
    .meta {{
      display: flex; flex-wrap: wrap; gap: 8px;
      margin-bottom: 10px;
    }}
    .meta span {{
      background: rgba(0,0,0,.22);
      border-radius: 999px;
      padding: 4px 10px;
      font-size: 12px;
      color: #d5e4ff;
    }}
    .method {{ color: #d7e3ff; font-size: 14px; line-height: 1.45; }}
    .stats {{
      display: grid;
      grid-template-columns: 1.2fr .8fr;
      gap: 18px;
    }}
    .heats {{
      display: grid;
      grid-template-columns: repeat(auto-fill, minmax(42px, 1fr));
      gap: 6px;
      margin-top: 12px;
    }}
    .heat {{
      border-radius: 10px;
      min-height: 48px;
      display: flex;
      flex-direction: column;
      align-items: center;
      justify-content: center;
      font-size: 13px;
      border: 1px solid rgba(255,255,255,.08);
    }}
    .heat small {{ font-size: 10px; opacity: .8; }}
    table {{ width: 100%; border-collapse: collapse; }}
    th, td {{ text-align: left; padding: 10px 8px; border-bottom: 1px solid rgba(255,255,255,.08); }}
    th {{ color: var(--muted); font-size: 12px; text-transform: uppercase; letter-spacing: .06em; }}
    .disclaimer {{
      margin-top: 28px;
      padding: 18px 20px;
      border-radius: 18px;
      background: rgba(222, 32, 39, .12);
      border: 1px solid rgba(222, 32, 39, .35);
      color: #ffd9dc;
      line-height: 1.5;
    }}
    footer {{ margin-top: 18px; color: var(--muted); font-size: 13px; }}
    @media (max-width: 800px) {{
      header, .stats {{ grid-template-columns: 1fr; }}
    }}
  </style>
</head>
<body>
  <div class="wrap">
    <header>
      <div>
        <span class="badge">Actualizado desde baloto.com</span>
        <h1>5 grupos posibles para el próximo Baloto</h1>
        <p class="lead">
          Análisis de {stats['n']} sorteos oficiales de {html.escape(kind_label)}.
          Acumulado reportado: <strong>${html.escape(str(jackpot))} millones</strong>.
          Próximo sorteo: {html.escape(str(next_draw))}.
        </p>
      </div>
      <div class="panel">
        <div class="last-label">Último sorteo #{latest['id']}</div>
        <div class="last-title">{html.escape(str(latest.get('date_label') or latest.get('date') or ''))}</div>
        <div class="ticket">{latest_balls}</div>
      </div>
    </header>

    <section class="grid">
      {_group_cards(prediction['groups'])}
    </section>

    <section class="stats">
      <div class="panel">
        <h3>Frecuencia de balotas (1–{MAIN_MAX})</h3>
        <div class="heats">{_heat_grid(stats['freq'], MAIN_MAX)}</div>
        <h3 style="margin-top:22px">Superbalota (1–{SUPER_MAX})</h3>
        <div class="heats">{_heat_grid(stats['super_freq'], SUPER_MAX, 'red')}</div>
      </div>
      <div class="panel">
        <h3>Lectura del histórico</h3>
        <p>Calientes: {hot}</p>
        <p>Atrasados: {cold}</p>
        <p>Suma típica: {profile['sum_mean']:.1f} · Impares: {profile['odd_mean']:.1f} ·
           Altos (≥22): {profile['high_mean']:.1f}</p>
        <p>{backtest_html}</p>
      </div>
    </section>

    <section class="panel" style="margin-top:18px">
      <h3>Sorteos recientes usados por el modelo</h3>
      <table>
        <thead><tr><th>Sorteo</th><th>Fecha</th><th>Juego</th><th>Resultado</th></tr></thead>
        <tbody>{_recent_rows(stats['recent'])}</tbody>
      </table>
    </section>

    <div class="disclaimer">
      <strong>Juego responsable.</strong> Baloto es un sorteo aleatorio. Ningún algoritmo puede
      garantizar un premio: estas combinaciones son una lectura estadística del histórico oficial,
      útil para explorar patrones, no una predicción infalible. Prohibida la venta a menores de edad.
    </div>
    <footer>
      Generado el {html.escape(generated)} · Fuente {html.escape(str(history.get('source') or 'https://www.baloto.com/resultados'))}
      · Superbalota analizada del {SUPER_MIN} al {SUPER_MAX} · Balotas principales {MAIN_MIN}–{MAIN_MAX}
    </footer>
  </div>
  <script>
    document.querySelectorAll(".copy").forEach((button) => {{
      button.addEventListener("click", async () => {{
        const line = button.getAttribute("data-line") || "";
        try {{
          await navigator.clipboard.writeText(line);
          button.textContent = "Copiado";
          setTimeout(() => button.textContent = "Copiar jugada", 1400);
        }} catch (err) {{
          button.textContent = line;
        }}
      }});
    }});
  </script>
</body>
</html>
"""


def write_and_open(history: dict[str, Any], prediction: dict[str, Any], path: Path | None = None) -> Path:
    report_path = path or default_report_path()
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(render_html(history, prediction), encoding="utf-8")
    uri = report_path.resolve().as_uri()
    try:
        webbrowser.open(uri)
    except Exception as exc:  # pragma: no cover - depende del entorno gráfico
        print(f"No se pudo abrir el navegador ({exc}). Abra: {report_path}")
    return report_path
