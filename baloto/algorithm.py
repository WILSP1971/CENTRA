"""Algoritmo estadístico para proponer 5 grupos de Baloto y Revancha.

Ambos sorteos usan las mismas reglas: 5 números distintos del 1 al 43
más Superbalota del 1 al 16. El mismo modelo se aplica por separado a
cada histórico (no se mezclan las urnas).

No existe un método que gane de forma consistente un sorteo aleatorio.
Este módulo combina señales empíricas del histórico oficial (frecuencia,
recencia, atraso, co-ocurrencia y equilibrio de la jugada) para construir
cinco boletos diversos y auditables.
"""

from __future__ import annotations

from collections import Counter, defaultdict
from math import exp, log
from statistics import mean, median, pstdev
from typing import Any, Iterable

MAIN_MIN, MAIN_MAX = 1, 43
SUPER_MIN, SUPER_MAX = 1, 16
PICKS = 5
GAMES = ("baloto", "revancha")
GAME_LABELS = {"baloto": "Baloto", "revancha": "Revancha"}

# Vida media (en sorteos) para ponderar más los resultados recientes.
RECENCY_HALFLIFE = 18.0


def _normalize(scores: dict[int, float]) -> dict[int, float]:
    if not scores:
        return {}
    lo = min(scores.values())
    hi = max(scores.values())
    if hi <= lo:
        return {key: 0.5 for key in scores}
    return {key: (value - lo) / (hi - lo) for key, value in scores.items()}


def _sorted_draws(draws: Iterable[dict[str, Any]]) -> list[dict[str, Any]]:
    return sorted(
        draws,
        key=lambda item: (item.get("date") or "", item.get("id") or 0, item.get("kind") or ""),
        reverse=True,
    )


def analyze(draws: list[dict[str, Any]]) -> dict[str, Any]:
    ordered = _sorted_draws(draws)
    if not ordered:
        raise ValueError("No hay sorteos para analizar.")

    n = len(ordered)
    freq = Counter()
    super_freq = Counter()
    last_seen: dict[int, int] = {}
    super_last_seen: dict[int, int] = {}
    recency = defaultdict(float)
    super_recency = defaultdict(float)
    pairs: Counter[tuple[int, int]] = Counter()
    sums: list[int] = []
    odd_counts: list[int] = []
    high_counts: list[int] = []
    consecutive_counts: list[int] = []
    spans: list[int] = []

    decay = log(2) / RECENCY_HALFLIFE

    for index, draw in enumerate(ordered):
        numbers = sorted(int(x) for x in draw["numbers"])
        superbalota = int(draw["superbalota"])
        weight = exp(-decay * index)

        for number in numbers:
            freq[number] += 1
            recency[number] += weight
            last_seen.setdefault(number, index)

        super_freq[superbalota] += 1
        super_recency[superbalota] += weight
        super_last_seen.setdefault(superbalota, index)

        for i, left in enumerate(numbers):
            for right in numbers[i + 1 :]:
                pairs[(left, right)] += 1

        total = sum(numbers)
        sums.append(total)
        odd_counts.append(sum(1 for x in numbers if x % 2 == 1))
        high_counts.append(sum(1 for x in numbers if x >= 22))
        consecutive_counts.append(
            sum(1 for a, b in zip(numbers, numbers[1:]) if b == a + 1)
        )
        spans.append(numbers[-1] - numbers[0])

    expected_main = n * PICKS / MAIN_MAX
    expected_super = n / SUPER_MAX

    gap = {}
    for number in range(MAIN_MIN, MAIN_MAX + 1):
        since = last_seen.get(number, n)
        expected_interval = n / max(freq.get(number, 0), 1)
        gap[number] = since / max(expected_interval, 1.0)

    super_gap = {}
    for number in range(SUPER_MIN, SUPER_MAX + 1):
        since = super_last_seen.get(number, n)
        expected_interval = n / max(super_freq.get(number, 0), 1)
        super_gap[number] = since / max(expected_interval, 1.0)

    pair_score = defaultdict(float)
    for (a, b), count in pairs.items():
        pair_score[a] += count
        pair_score[b] += count

    profile = {
        "sum_mean": mean(sums),
        "sum_median": median(sums),
        "sum_stdev": pstdev(sums) if len(sums) > 1 else 0.0,
        "odd_mean": mean(odd_counts),
        "high_mean": mean(high_counts),
        "consecutive_mean": mean(consecutive_counts),
        "span_mean": mean(spans),
        "expected_main": expected_main,
        "expected_super": expected_super,
    }

    hot = [num for num, _ in freq.most_common(10)]
    cold = sorted(
        range(MAIN_MIN, MAIN_MAX + 1),
        key=lambda num: (last_seen.get(num, n), -freq.get(num, 0)),
        reverse=True,
    )[:10]
    hot_super = [num for num, _ in super_freq.most_common(5)]

    return {
        "n": n,
        "freq": dict(freq),
        "super_freq": dict(super_freq),
        "recency": dict(recency),
        "super_recency": dict(super_recency),
        "gap": gap,
        "super_gap": super_gap,
        "pairs": dict(pairs),
        "pair_score": dict(pair_score),
        "last_seen": last_seen,
        "super_last_seen": super_last_seen,
        "profile": profile,
        "hot": hot,
        "cold": cold,
        "hot_super": hot_super,
        "latest": ordered[0],
        "recent": ordered[:12],
    }


def _combo_features(numbers: list[int]) -> dict[str, float]:
    ordered = sorted(numbers)
    return {
        "sum": float(sum(ordered)),
        "odd": float(sum(1 for x in ordered if x % 2 == 1)),
        "high": float(sum(1 for x in ordered if x >= 22)),
        "consecutive": float(sum(1 for a, b in zip(ordered, ordered[1:]) if b == a + 1)),
        "span": float(ordered[-1] - ordered[0]),
        "decades": float(len({(x - 1) // 10 for x in ordered})),
    }


def _balance_penalty(numbers: list[int], profile: dict[str, float]) -> float:
    features = _combo_features(numbers)
    sum_dev = abs(features["sum"] - profile["sum_mean"]) / max(profile["sum_stdev"], 1.0)
    odd_dev = abs(features["odd"] - profile["odd_mean"])
    high_dev = abs(features["high"] - profile["high_mean"])
    consec_dev = abs(features["consecutive"] - profile["consecutive_mean"])
    span_dev = abs(features["span"] - profile["span_mean"]) / 20.0
    decade_gap = max(0.0, 3.0 - features["decades"])
    return sum_dev + 0.45 * odd_dev + 0.35 * high_dev + 0.25 * consec_dev + span_dev + 0.4 * decade_gap


def _pick_from_ranking(
    ranking: list[int],
    profile: dict[str, float],
    forbidden: set[tuple[int, ...]] | None = None,
    avoid: set[int] | None = None,
) -> list[int]:
    """Toma candidatos en orden y ajusta para acercarse al perfil histórico."""
    forbidden = forbidden or set()
    avoid = avoid or set()
    pool = [n for n in ranking if n not in avoid] + [n for n in ranking if n in avoid]
    chosen: list[int] = []

    def try_finish(candidate: list[int]) -> list[int] | None:
        key = tuple(sorted(candidate))
        if key in forbidden or len(set(candidate)) != PICKS:
            return None
        return sorted(candidate)

    for number in pool:
        if number in chosen:
            continue
        trial = chosen + [number]
        if len(trial) < PICKS:
            chosen.append(number)
            continue
        finished = try_finish(trial)
        if finished:
            return finished
        chosen.append(number)

    # Si el ranking lineal no cierra, busca un reemplazo de bajo penalización.
    remaining = [n for n in pool if n not in chosen]
    base = chosen[:PICKS]
    best = try_finish(base)
    best_score = _balance_penalty(base, profile) if best else 10**9
    for idx in range(PICKS):
        for replacement in remaining:
            trial = base[:idx] + [replacement] + base[idx + 1 :]
            finished = try_finish(trial)
            if not finished:
                continue
            score = _balance_penalty(finished, profile)
            if score < best_score:
                best, best_score = finished, score
    if best:
        return best
    fallback = sorted(pool[:PICKS])
    return fallback


def _rank_super(
    stats: dict[str, Any],
    freq_w: float,
    recency_w: float,
    gap_w: float,
) -> list[int]:
    freq_n = _normalize(
        {n: float(stats["super_freq"].get(n, 0)) for n in range(SUPER_MIN, SUPER_MAX + 1)}
    )
    rec_n = _normalize(
        {n: float(stats["super_recency"].get(n, 0)) for n in range(SUPER_MIN, SUPER_MAX + 1)}
    )
    gap_n = _normalize(
        {n: float(stats["super_gap"].get(n, 0)) for n in range(SUPER_MIN, SUPER_MAX + 1)}
    )
    last_super = int(stats["latest"]["superbalota"])
    return sorted(
        range(SUPER_MIN, SUPER_MAX + 1),
        key=lambda n: (
            freq_w * freq_n[n] + recency_w * rec_n[n] + gap_w * gap_n[n],
            n != last_super,
            -n,
        ),
        reverse=True,
    )


def _score_super(
    stats: dict[str, Any],
    freq_w: float,
    recency_w: float,
    gap_w: float,
    exclude: set[int] | None = None,
) -> int:
    last_super = int(stats["latest"]["superbalota"])
    ranked = _rank_super(stats, freq_w, recency_w, gap_w)
    blocked = set(exclude or ())
    blocked.add(last_super)
    for number in ranked:
        if number not in blocked:
            return number
    return ranked[0]


def _pair_boost(selected: list[int], pairs: dict[tuple[int, int], int], number: int) -> float:
    if not selected:
        return 0.0
    total = 0.0
    for other in selected:
        a, b = (other, number) if other < number else (number, other)
        total += pairs.get((a, b), 0)
    return total / (len(selected) * 3.0)


def _consensus_pick(
    stats: dict[str, Any],
    composite: dict[int, float],
    forbidden: set[tuple[int, ...]],
) -> list[int]:
    pairs = stats["pairs"]
    profile = stats["profile"]
    last = set(stats["latest"]["numbers"])
    chosen: list[int] = []
    remaining = set(range(MAIN_MIN, MAIN_MAX + 1))

    while len(chosen) < PICKS:
        scored = []
        for number in remaining:
            bonus = _pair_boost(chosen, pairs, number)
            diversity = 0.08 if number not in last else -0.05
            scored.append((composite[number] + 0.22 * bonus + diversity, number))
        scored.sort(reverse=True)
        chosen.append(scored[0][1])
        remaining.remove(scored[0][1])

    key = tuple(sorted(chosen))
    if key in forbidden:
        # Cambia el número más débil por el siguiente mejor.
        weakest = min(chosen, key=lambda n: composite[n])
        for number, _ in sorted(composite.items(), key=lambda kv: kv[1], reverse=True):
            if number in chosen:
                continue
            trial = sorted(n if n != weakest else number for n in chosen)
            if tuple(trial) not in forbidden:
                chosen = trial
                break
    # Ajuste suave de equilibrio sin abandonar el consenso.
    current = sorted(chosen)
    best, best_pen = current, _balance_penalty(current, profile)
    candidates = [
        n
        for n, _ in sorted(composite.items(), key=lambda kv: kv[1], reverse=True)[:18]
        if n not in current
    ]
    for idx, old in enumerate(current):
        for new in candidates:
            trial = sorted(current[:idx] + [new] + current[idx + 1 :])
            if len(set(trial)) != PICKS or tuple(trial) in forbidden:
                continue
            pen = _balance_penalty(trial, profile)
            if pen < best_pen - 0.15:
                best, best_pen = trial, pen
    return best


def predict_groups(draws: list[dict[str, Any]], kind: str = "baloto") -> dict[str, Any]:
    filtered = [d for d in draws if kind == "all" or d.get("kind") == kind]
    if len(filtered) < 20:
        filtered = list(draws)
    stats = analyze(filtered)

    freq_n = _normalize(
        {n: float(stats["freq"].get(n, 0)) for n in range(MAIN_MIN, MAIN_MAX + 1)}
    )
    rec_n = _normalize(
        {n: float(stats["recency"].get(n, 0)) for n in range(MAIN_MIN, MAIN_MAX + 1)}
    )
    gap_n = _normalize(
        {n: float(stats["gap"].get(n, 0)) for n in range(MAIN_MIN, MAIN_MAX + 1)}
    )
    pair_n = _normalize(
        {n: float(stats["pair_score"].get(n, 0)) for n in range(MAIN_MIN, MAIN_MAX + 1)}
    )
    composite = {
        n: 0.34 * freq_n[n] + 0.28 * rec_n[n] + 0.18 * gap_n[n] + 0.20 * pair_n[n]
        for n in range(MAIN_MIN, MAIN_MAX + 1)
    }

    last_combo = tuple(sorted(stats["latest"]["numbers"]))
    forbidden: set[tuple[int, ...]] = {last_combo}
    last_set = set(last_combo)
    profile = stats["profile"]

    freq_rank = sorted(freq_n, key=lambda n: (freq_n[n], rec_n[n], -n), reverse=True)
    rec_rank = sorted(rec_n, key=lambda n: (rec_n[n], freq_n[n], -n), reverse=True)
    gap_rank = sorted(gap_n, key=lambda n: (gap_n[n], 1 - freq_n[n], -n), reverse=True)
    mid_rank = sorted(
        range(MAIN_MIN, MAIN_MAX + 1),
        key=lambda n: (1 - abs(freq_n[n] - 0.55), pair_n[n], rec_n[n]),
        reverse=True,
    )

    groups_spec = [
        {
            "id": 1,
            "name": "Calientes",
            "subtitle": "Mayor frecuencia histórica",
            "method": (
                "Números que más han salido en el histórico oficial de Baloto, "
                "con un ajuste ligero para no copiar el último sorteo."
            ),
            "numbers": _pick_from_ranking(freq_rank, profile, forbidden, last_set),
            "superbalota": _score_super(stats, 0.7, 0.2, 0.1),
        },
        {
            "id": 2,
            "name": "En racha",
            "subtitle": "Peso exponencial a sorteos recientes",
            "method": (
                f"Cada sorteo pierde la mitad de su peso cada {int(RECENCY_HALFLIFE)} "
                "tiradas. Privilegia números que están saliendo ahora."
            ),
            "numbers": _pick_from_ranking(rec_rank, profile, forbidden, last_set),
            "superbalota": _score_super(stats, 0.25, 0.65, 0.1),
        },
        {
            "id": 3,
            "name": "Atrasados",
            "subtitle": "Más tiempo sin aparecer vs. su ritmo",
            "method": (
                "Compara cuántos sorteos lleva cada número sin salir con el "
                "intervalo medio que le corresponde en el histórico."
            ),
            "numbers": _pick_from_ranking(gap_rank, profile, forbidden),
            "superbalota": _score_super(stats, 0.15, 0.15, 0.7),
        },
        {
            "id": 4,
            "name": "Equilibrio",
            "subtitle": "Perfil típico de una jugada ganadora",
            "method": (
                "Parte de frecuencias medias y ajusta par/impar, altos/bajos, "
                "suma y dispersión para parecerse a un sorteo real promedio."
            ),
            "numbers": _pick_from_ranking(mid_rank, profile, forbidden, last_set),
            "superbalota": _score_super(stats, 0.4, 0.3, 0.3),
        },
    ]

    for spec in groups_spec:
        forbidden.add(tuple(spec["numbers"]))

    consensus_numbers = _consensus_pick(stats, composite, forbidden)
    groups_spec.append(
        {
            "id": 5,
            "name": "Consenso inteligente",
            "subtitle": "Ensamble + co-ocurrencia de parejas",
            "method": (
                "Combina frecuencia, recencia, atraso y parejas que suelen "
                "salir juntas; luego corrige el boleto hacia el perfil histórico."
            ),
            "numbers": consensus_numbers,
            "superbalota": _score_super(stats, 0.4, 0.35, 0.25),
        }
    )

    used_supers: set[int] = set()
    super_weights = [
        (0.7, 0.2, 0.1),
        (0.25, 0.65, 0.1),
        (0.15, 0.15, 0.7),
        (0.4, 0.3, 0.3),
        (0.4, 0.35, 0.25),
    ]
    for spec, weights in zip(groups_spec, super_weights):
        spec["superbalota"] = _score_super(stats, *weights, exclude=used_supers)
        used_supers.add(spec["superbalota"])

    groups = []
    for spec in groups_spec:
        numbers = sorted(spec["numbers"])
        features = _combo_features(numbers)
        strength = mean(composite[n] for n in numbers)
        groups.append(
            {
                **spec,
                "numbers": numbers,
                "features": features,
                "strength": round(100 * strength, 1),
                "balance": round(max(0.0, 100 - 18 * _balance_penalty(numbers, profile)), 1),
            }
        )

    backtest = backtest_hits(filtered, tickets=3)
    return {
        "kind": kind if len([d for d in draws if d.get("kind") == kind]) >= 20 else "all",
        "stats": {
            "n": stats["n"],
            "hot": stats["hot"],
            "cold": stats["cold"],
            "hot_super": stats["hot_super"],
            "freq": stats["freq"],
            "super_freq": stats["super_freq"],
            "last_seen": stats["last_seen"],
            "profile": stats["profile"],
            "latest": stats["latest"],
            "recent": stats["recent"],
        },
        "groups": groups,
        "backtest": backtest,
        "composite": {str(k): round(v, 4) for k, v in composite.items()},
    }


def backtest_hits(draws: list[dict[str, Any]], tickets: int = 20) -> dict[str, Any]:
    """Evalúa cuántos aciertos habrían tenido las estrategias en sorteos recientes."""
    ordered = _sorted_draws(draws)
    if len(ordered) < tickets + 40:
        tickets = max(0, len(ordered) - 40)
    hits_main: list[int] = []
    hits_super: list[int] = []
    best_ticket_hits: list[int] = []

    for i in range(tickets):
        actual = ordered[i]
        history = ordered[i + 1 :]
        if len(history) < 30:
            break
        prediction = predict_groups_light(history)
        actual_set = set(actual["numbers"])
        ticket_hits = [
            len(actual_set.intersection(group["numbers"])) for group in prediction["groups"]
        ]
        hits_main.extend(ticket_hits)
        hits_super.append(
            sum(1 for group in prediction["groups"] if group["superbalota"] == actual["superbalota"])
        )
        best_ticket_hits.append(max(ticket_hits) if ticket_hits else 0)

    if not hits_main:
        return {"samples": 0}

    expected = PICKS * PICKS / MAIN_MAX
    return {
        "samples": tickets,
        "avg_hits_per_ticket": round(mean(hits_main), 3),
        "best_ticket_avg": round(mean(best_ticket_hits), 3),
        "random_expected": round(expected, 3),
        "super_hits_total": int(sum(hits_super)),
    }


def predict_groups_light(draws: list[dict[str, Any]]) -> dict[str, Any]:
    """Versión sin backtest anidado, usada en la evaluación retrospectiva."""
    stats = analyze(draws)
    freq_n = _normalize(
        {n: float(stats["freq"].get(n, 0)) for n in range(MAIN_MIN, MAIN_MAX + 1)}
    )
    rec_n = _normalize(
        {n: float(stats["recency"].get(n, 0)) for n in range(MAIN_MIN, MAIN_MAX + 1)}
    )
    gap_n = _normalize(
        {n: float(stats["gap"].get(n, 0)) for n in range(MAIN_MIN, MAIN_MAX + 1)}
    )
    pair_n = _normalize(
        {n: float(stats["pair_score"].get(n, 0)) for n in range(MAIN_MIN, MAIN_MAX + 1)}
    )
    composite = {
        n: 0.34 * freq_n[n] + 0.28 * rec_n[n] + 0.18 * gap_n[n] + 0.20 * pair_n[n]
        for n in range(MAIN_MIN, MAIN_MAX + 1)
    }
    profile = stats["profile"]
    last_combo = tuple(sorted(stats["latest"]["numbers"]))
    forbidden = {last_combo}
    last_set = set(last_combo)
    ranks = [
        sorted(freq_n, key=lambda n: (freq_n[n], rec_n[n]), reverse=True),
        sorted(rec_n, key=lambda n: (rec_n[n], freq_n[n]), reverse=True),
        sorted(gap_n, key=lambda n: (gap_n[n], 1 - freq_n[n]), reverse=True),
        sorted(
            range(MAIN_MIN, MAIN_MAX + 1),
            key=lambda n: (1 - abs(freq_n[n] - 0.55), pair_n[n]),
            reverse=True,
        ),
    ]
    groups = []
    for ranking in ranks:
        numbers = _pick_from_ranking(ranking, profile, forbidden, last_set)
        forbidden.add(tuple(numbers))
        groups.append({"numbers": numbers, "superbalota": _score_super(stats, 0.4, 0.35, 0.25)})
    groups.append(
        {
            "numbers": _consensus_pick(stats, composite, forbidden),
            "superbalota": _score_super(stats, 0.4, 0.35, 0.25),
        }
    )
    return {"groups": groups}


def predict_all(draws: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    """Aplica el mismo algoritmo a Baloto y a Revancha, cada uno con su histórico."""
    return {kind: predict_groups(draws, kind=kind) for kind in GAMES}
