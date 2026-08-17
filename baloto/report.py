"""Genera y abre el tablero HTML con los 5 grupos de Baloto y Revancha."""

from __future__ import annotations

import html
import webbrowser
from datetime import datetime
from pathlib import Path
from typing import Any

from baloto.algorithm import GAME_LABELS, GAMES, MAIN_MAX, MAIN_MIN, SUPER_MAX, SUPER_MIN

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
        kind = GAME_LABELS.get(draw.get("kind"), str(draw.get("kind") or ""))
        rows.append(
            "<tr>"
            f"<td>#{draw['id']}</td>"
            f"<td>{html.escape(str(draw.get('date_label') or draw.get('date') or ''))}</td>"
            f"<td>{kind}</td>"
            f'<td class="mini-balls">{balls}</td>'
            "</tr>"
        )
    return "".join(rows)


def _group_cards(groups: list[dict[str, Any]], game: str) -> str:
    cards = []
    for group, (accent, ink) in zip(groups, GROUP_COLORS):
        balls = "".join(_ball(n) for n in group["numbers"])
        super_ball = _ball(group["superbalota"], "red")
        line = " - ".join(f"{n:02d}" for n in group["numbers"]) + f" ★ {group['superbalota']:02d}"
        cards.append(
            f"""
            <article class="card" style="--accent:{accent};--ink:{ink}">
              <div class="card-kicker">Grupo {group['id']} · {html.escape(GAME_LABELS[game])}</div>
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


def _backtest_html(backtest: dict[str, Any]) -> str:
    if not backtest.get("samples"):
        return "Sin muestra suficiente para evaluar."
    return (
        f"En los últimos {backtest['samples']} sorteos, cada boleto acertó "
        f"<strong>{backtest['avg_hits_per_ticket']}</strong> números en promedio "
        f"(azar esperado: {backtest['random_expected']}). "
        f"El mejor de los 5 grupos promedió "
        f"<strong>{backtest['best_ticket_avg']}</strong> aciertos."
    )


def _latest_panel(prediction: dict[str, Any], jackpot: str, kicker: str) -> str:
    latest = prediction["stats"]["latest"]
    balls = "".join(_ball(n) for n in latest["numbers"]) + _ball(latest["superbalota"], "red")
    return f"""
      <div class="panel">
        <div class="last-label">{html.escape(kicker)} · sorteo #{latest['id']}</div>
        <div class="last-title">{html.escape(str(latest.get('date_label') or latest.get('date') or ''))}</div>
        <div class="ticket">{balls}</div>
        <p class="jackpot">Acumulado ${html.escape(str(jackpot))} millones</p>
      </div>
    """


def _game_panel(game: str, prediction: dict[str, Any], active: bool) -> str:
    stats = prediction["stats"]
    profile = stats["profile"]
    hot = " ".join(_ball(n) for n in stats["hot"][:8])
    cold = " ".join(_ball(n) for n in stats["cold"][:8])
    hidden = "" if active else " hidden"
    label = GAME_LABELS[game]
    return f"""
    <section class="game-panel{hidden}" id="panel-{game}" data-game="{game}">
      <section class="grid">
        {_group_cards(prediction['groups'], game)}
      </section>
      <section class="stats">
        <div class="panel">
          <h3>Frecuencia {html.escape(label)} (1–{MAIN_MAX})</h3>
          <div class="heats">{_heat_grid(stats['freq'], MAIN_MAX)}</div>
          <h3 style="margin-top:22px">Superbalota (1–{SUPER_MAX})</h3>
          <div class="heats">{_heat_grid(stats['super_freq'], SUPER_MAX, 'red')}</div>
        </div>
        <div class="panel">
          <h3>Lectura del histórico {html.escape(label)}</h3>
          <p>{stats['n']} sorteos analizados con el mismo modelo.</p>
          <p>Calientes: {hot}</p>
          <p>Atrasados: {cold}</p>
          <p>Suma típica: {profile['sum_mean']:.1f} · Impares: {profile['odd_mean']:.1f} ·
             Altos (≥22): {profile['high_mean']:.1f}</p>
          <p>{_backtest_html(prediction.get('backtest') or {})}</p>
        </div>
      </section>
      <section class="panel" style="margin-top:18px">
        <h3>Sorteos recientes de {html.escape(label)}</h3>
        <table>
          <thead><tr><th>Sorteo</th><th>Fecha</th><th>Juego</th><th>Resultado</th></tr></thead>
          <tbody>{_recent_rows(stats['recent'])}</tbody>
        </table>
      </section>
    </section>
    """


def render_html(history: dict[str, Any], predictions: dict[str, Any]) -> str:
    generated = datetime.now().strftime("%d/%m/%Y %H:%M:%S")
    next_draw = history.get("next_draw") or "Lunes, miércoles y sábados"
    jackpots = {
        "baloto": history.get("jackpot") or "—",
        "revancha": history.get("revancha_jackpot") or "—",
    }
    counts = " y ".join(
        f"{predictions[kind]['stats']['n']} de {GAME_LABELS[kind]}" for kind in GAMES
    )
    tabs = "".join(
        f'<button type="button" class="tab{" active" if kind == "baloto" else ""}" '
        f'data-tab="{kind}">{GAME_LABELS[kind]} — 5 grupos</button>'
        for kind in GAMES
    )
    latest_panels = "".join(
        _latest_panel(
            predictions[kind],
            str(jackpots[kind]),
            f"Último {GAME_LABELS[kind]}",
        )
        for kind in GAMES
    )
    game_panels = "".join(
        _game_panel(kind, predictions[kind], active=(kind == "baloto")) for kind in GAMES
    )

    return f"""<!DOCTYPE html>
<html lang="es">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>Predicción Baloto y Revancha — 5 grupos</title>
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
    header {{ margin-bottom: 22px; }}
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
    .lead {{ color: var(--muted); max-width: 72ch; line-height: 1.5; }}
    .latest-grid {{
      display: grid;
      grid-template-columns: 1fr 1fr;
      gap: 18px;
      margin: 22px 0;
    }}
    .panel {{
      background: rgba(255,255,255,.06);
      border: 1px solid rgba(255,255,255,.12);
      border-radius: 24px;
      padding: 22px;
    }}
    .last-label {{ color: var(--muted); font-size: 13px; text-transform: uppercase; letter-spacing: .08em; }}
    .last-title {{ margin: 6px 0 14px; font-size: 22px; }}
    .jackpot {{ color: var(--yellow); font-weight: 700; margin: 12px 0 0; }}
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
    .tabs {{
      display: flex; gap: 10px; flex-wrap: wrap;
      margin: 8px 0 18px;
    }}
    .tab {{
      background: rgba(255,255,255,.06);
      color: #d7e3ff;
      border: 1px solid rgba(255,255,255,.16);
      border-radius: 999px;
      padding: 10px 18px;
      font-weight: 800;
      cursor: pointer;
    }}
    .tab.active {{
      background: var(--yellow);
      color: var(--blue);
      border-color: var(--yellow);
    }}
    .game-panel.hidden {{ display: none; }}
    .grid {{
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(280px, 1fr));
      gap: 18px;
      margin: 0 0 28px;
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
      .latest-grid, .stats {{ grid-template-columns: 1fr; }}
    }}
  </style>
</head>
<body>
  <div class="wrap">
    <header>
      <span class="badge">Actualizado desde baloto.com</span>
      <h1>5 grupos posibles para Baloto y Revancha</h1>
      <p class="lead">
        Mismo algoritmo sobre {html.escape(counts)}.
        Próximo sorteo: {html.escape(str(next_draw))}.
        Cada ejecución vuelve a leer el último resultado oficial.
      </p>
    </header>

    <div class="latest-grid">
      {latest_panels}
    </div>

    <div class="tabs" role="tablist">
      {tabs}
    </div>

    {game_panels}

    <div class="disclaimer">
      <strong>Juego responsable.</strong> Baloto y Revancha son sorteos aleatorios. Ningún algoritmo puede
      garantizar un premio: estas combinaciones son una lectura estadística del histórico oficial,
      útil para explorar patrones, no una predicción infalible. Prohibida la venta a menores de edad.
    </div>
    <footer>
      Generado el {html.escape(generated)} · Fuente {html.escape(str(history.get('source') or 'https://www.baloto.com/resultados'))}
      · Superbalota analizada del {SUPER_MIN} al {SUPER_MAX} · Balotas principales {MAIN_MIN}–{MAIN_MAX}
    </footer>
  </div>
  <script>
    document.querySelectorAll(".tab").forEach((button) => {{
      button.addEventListener("click", () => {{
        const tab = button.getAttribute("data-tab");
        document.querySelectorAll(".tab").forEach((item) => item.classList.toggle("active", item === button));
        document.querySelectorAll(".game-panel").forEach((panel) => {{
          panel.classList.toggle("hidden", panel.id !== "panel-" + tab);
        }});
      }});
    }});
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


def write_and_open(
    history: dict[str, Any],
    predictions: dict[str, Any],
    path: Path | None = None,
    open_browser: bool = True,
) -> Path:
    report_path = path or default_report_path()
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(render_html(history, predictions), encoding="utf-8")
    if open_browser:
        uri = report_path.resolve().as_uri()
        try:
            webbrowser.open(uri)
        except Exception as exc:  # pragma: no cover - depende del entorno gráfico
            print(f"No se pudo abrir el navegador ({exc}). Abra: {report_path}")
    return report_path
