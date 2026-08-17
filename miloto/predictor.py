"""Ensamble de señales históricas para proponer 5 grupos de MiLoto.

MiLoto sortea 5 números distintos del 1 al 39. Cada sorteo es (en principio)
independiente, así que ningún modelo puede garantizar aciertos. Este ensamble
solo organiza el histórico en combinaciones diversas y combinatoriamente típicas.
"""

from __future__ import annotations

import math
import random
from dataclasses import dataclass
from typing import Any, Iterable, Sequence

from miloto import PICK_SIZE, POOL_MAX, POOL_MIN
from miloto.stats import (
    POOL,
    DrawStats,
    combo_shape_score,
    compute_stats,
    min_max_normalize,
    overdue_scores,
    pair_affinity,
)

STRATEGY_WEIGHTS: dict[str, dict[str, float]] = {
    "calientes": {
        "freq": 0.45,
        "ema": 0.30,
        "recent": 0.15,
        "overdue": 0.05,
        "pairs": 0.03,
        "trans": 0.02,
    },
    "atrasados": {
        "freq": 0.18,
        "ema": 0.05,
        "recent": 0.05,
        "overdue": 0.55,
        "pairs": 0.10,
        "trans": 0.07,
    },
    "ensamble": {
        "freq": 0.22,
        "ema": 0.18,
        "recent": 0.18,
        "overdue": 0.18,
        "pairs": 0.14,
        "trans": 0.10,
    },
    "tendencia": {
        "freq": 0.10,
        "ema": 0.18,
        "recent": 0.42,
        "overdue": 0.05,
        "pairs": 0.10,
        "trans": 0.15,
    },
    "afinidad": {
        "freq": 0.12,
        "ema": 0.10,
        "recent": 0.13,
        "overdue": 0.15,
        "pairs": 0.35,
        "trans": 0.15,
    },
}

STRATEGY_META = {
    "calientes": {
        "title": "Calientes históricos",
        "reason": "Números con más apariciones y mayor media móvil en todo el archivo.",
    },
    "atrasados": {
        "title": "Atrasados / due",
        "reason": "Números que llevan más sorteos sin salir de lo que marca su intervalo medio.",
    },
    "ensamble": {
        "title": "Ensamble equilibrado",
        "reason": "Mezcla frecuencia, recencia, atraso y forma típica (suma, pares/impares, altos/bajos).",
    },
    "tendencia": {
        "title": "Tendencia reciente",
        "reason": "Peso fuerte en los últimos 40 sorteos y en lo que suele seguir al último resultado.",
    },
    "afinidad": {
        "title": "Afinidad de parejas",
        "reason": "Números que históricamente salen juntos y con el último sorteo, sin copiarlo.",
    },
}

STRATEGY_ORDER = ("calientes", "atrasados", "ensamble", "tendencia", "afinidad")


@dataclass(frozen=True)
class Ticket:
    name: str
    title: str
    reason: str
    numbers: tuple[int, ...]
    score: float
    shape: float
    highlights: tuple[str, ...]


def number_feature_matrix(stats: DrawStats) -> dict[str, dict[int, float]]:
    last_draw = set(stats.last_draw)
    pair_with_last = {number: 0.0 for number in POOL}
    for number in POOL:
        total = 0
        for other in last_draw:
            if number == other:
                continue
            pair = tuple(sorted((number, other)))
            total += stats.pair_counts.get(pair, 0)
        pair_with_last[number] = total / max(1, len(last_draw))

    return {
        "freq": min_max_normalize({n: float(stats.frequency.get(n, 0)) for n in POOL}),
        "ema": min_max_normalize(stats.ema),
        "recent": min_max_normalize(
            {n: float(stats.recent_frequency.get(n, 0)) for n in POOL}
        ),
        "overdue": min_max_normalize(overdue_scores(stats)),
        "pairs": min_max_normalize(pair_with_last),
        "trans": min_max_normalize(stats.transition),
    }


def score_numbers(features: dict[str, dict[int, float]], weights: dict[str, float]) -> dict[int, float]:
    scores = {number: 0.0 for number in POOL}
    for feature_name, weight in weights.items():
        column = features[feature_name]
        for number in POOL:
            scores[number] += weight * column[number]
    return scores


def _softmax_sample(items: Sequence[int], scores: Sequence[float], rng: random.Random, temperature: float) -> int:
    peak = max(scores)
    scaled = [math.exp((value - peak) / max(temperature, 1e-6)) for value in scores]
    total = sum(scaled)
    pick = rng.random() * total
    running = 0.0
    for item, weight in zip(items, scaled):
        running += weight
        if pick <= running:
            return item
    return items[-1]


def _ticket_objective(
    numbers: Sequence[int],
    scores: dict[int, float],
    stats: DrawStats,
    used: set[int],
) -> float:
    base = sum(scores[n] for n in numbers) / PICK_SIZE
    shape = combo_shape_score(numbers)
    affinity = pair_affinity(numbers, stats.pair_counts)
    overlap = len(set(numbers) & used) / PICK_SIZE
    duplicate = 1.0 if tuple(sorted(numbers)) in {tuple(d) for d in stats.draws} else 0.0
    return 0.48 * base + 0.24 * shape + 0.18 * affinity - 0.28 * overlap - 0.35 * duplicate


def build_ticket(
    scores: dict[int, float],
    stats: DrawStats,
    rng: random.Random,
    used: set[int],
    restarts: int = 36,
) -> tuple[tuple[int, ...], float]:
    best_ticket: tuple[int, ...] | None = None
    best_score = float("-inf")

    for _ in range(restarts):
        remaining = list(POOL)
        weighted = [
            scores[n] * (0.40 if n in used else 1.0) * (0.55 if n in stats.last_draw else 1.0)
            for n in remaining
        ]
        chosen = [_softmax_sample(remaining, weighted, rng, temperature=0.28)]
        remaining = [n for n in remaining if n != chosen[0]]

        while len(chosen) < PICK_SIZE:
            best_next = remaining[0]
            best_next_score = float("-inf")
            pair_ceiling = max(stats.pair_counts.values()) if stats.pair_counts else 1
            for candidate in remaining:
                pair_boost = sum(
                    stats.pair_counts.get(tuple(sorted((candidate, other))), 0)
                    for other in chosen
                ) / (len(chosen) * pair_ceiling)
                diversity = 0.0 if candidate in used else 0.12
                last_penalty = 0.08 if candidate in stats.last_draw else 0.0
                value = 0.70 * scores[candidate] + 0.22 * pair_boost + diversity - last_penalty
                if len(chosen) == PICK_SIZE - 1:
                    value += 0.16 * combo_shape_score(chosen + [candidate])
                if value > best_next_score:
                    best_next_score = value
                    best_next = candidate
            chosen.append(best_next)
            remaining.remove(best_next)

        ticket = tuple(sorted(chosen))
        objective = _ticket_objective(ticket, scores, stats, used)
        if objective > best_score:
            best_score = objective
            best_ticket = ticket

    assert best_ticket is not None
    return best_ticket, best_score


def _highlights(numbers: Sequence[int], stats: DrawStats, strategy: str) -> tuple[str, ...]:
    notes = []
    for number in numbers:
        freq = stats.frequency.get(number, 0)
        gap = stats.current_gap.get(number, 0)
        mean_gap = stats.mean_gap.get(number, 1.0)
        recent = stats.recent_frequency.get(number, 0)
        overdue = gap / max(mean_gap, 1.0)
        if strategy == "calientes":
            notes.append(f"{number:02d}: {freq} apariciones históricas")
        elif strategy == "atrasados":
            notes.append(f"{number:02d}: {gap} sorteos sin salir (media {mean_gap:.1f})")
        elif strategy == "tendencia":
            notes.append(f"{number:02d}: {recent} veces en los últimos 40 sorteos")
        elif strategy == "afinidad":
            notes.append(f"{number:02d}: atraso {overdue:.2f}x y afinidad con el último sorteo")
        else:
            notes.append(
                f"{number:02d}: freq {freq}, atraso {overdue:.2f}x, reciente {recent}"
            )
    return tuple(notes)


def predict_groups(
    raw_draws: Iterable[dict[str, Any]],
    seed: int = 20260817,
    group_count: int = 5,
) -> dict[str, Any]:
    stats = compute_stats(raw_draws)
    features = number_feature_matrix(stats)
    rng = random.Random(seed)
    used: set[int] = set()
    tickets: list[Ticket] = []

    for name in STRATEGY_ORDER[:group_count]:
        scores = score_numbers(features, STRATEGY_WEIGHTS[name])
        numbers, objective = build_ticket(scores, stats, rng, used)
        meta = STRATEGY_META[name]
        tickets.append(
            Ticket(
                name=name,
                title=meta["title"],
                reason=meta["reason"],
                numbers=numbers,
                score=round(objective, 4),
                shape=round(combo_shape_score(numbers), 4),
                highlights=_highlights(numbers, stats, name),
            )
        )
        used.update(numbers)

    analysis = {
        "draws": stats.n_draws,
        "last_draw_id": stats.last_draw_id,
        "last_date": stats.last_date,
        "last_numbers": list(stats.last_draw),
        "hot": [
            n for n, _ in sorted(stats.frequency.items(), key=lambda item: (-item[1], item[0]))[:8]
        ],
        "overdue": [
            n
            for n, _ in sorted(
                overdue_scores(stats).items(),
                key=lambda item: (-item[1], item[0]),
            )[:8]
        ],
        "sum_mean": round(sum(stats.sums) / len(stats.sums), 2),
    }
    return {
        "disclaimer": (
            "MiLoto es un juego de azar. Estas combinaciones son un análisis "
            "estadístico del histórico, no una predicción segura ni un consejo de apuesta."
        ),
        "analysis": analysis,
        "groups": [
            {
                "id": index,
                "name": ticket.name,
                "title": ticket.title,
                "reason": ticket.reason,
                "numbers": list(ticket.numbers),
                "score": ticket.score,
                "shape": ticket.shape,
                "highlights": list(ticket.highlights),
            }
            for index, ticket in enumerate(tickets, start=1)
        ],
    }


def matches(ticket: Sequence[int], draw: Sequence[int]) -> int:
    return len(set(ticket) & set(draw))


def backtest(
    raw_draws: Iterable[dict[str, Any]],
    min_history: int = 180,
    seed: int = 20260817,
) -> dict[str, Any]:
    """Walk-forward: predice cada sorteo con el historial previo y cuenta aciertos."""
    ordered = sorted(raw_draws, key=lambda item: item["draw_id"])
    if len(ordered) <= min_history + 1:
        raise ValueError("No hay suficientes sorteos para un backtest.")

    hit_counts = {0: 0, 1: 0, 2: 0, 3: 0, 4: 0, 5: 0}
    best_per_draw: list[int] = []
    random_hits = {0: 0, 1: 0, 2: 0, 3: 0, 4: 0, 5: 0}
    rng = random.Random(seed)

    for index in range(min_history, len(ordered)):
        history = ordered[:index]
        actual = ordered[index]["numbers"]
        prediction = predict_groups(history, seed=seed + index)
        best = max(matches(group["numbers"], actual) for group in prediction["groups"])
        best_per_draw.append(best)
        hit_counts[best] += 1

        random_tickets = [
            sorted(rng.sample(range(POOL_MIN, POOL_MAX + 1), PICK_SIZE)) for _ in range(5)
        ]
        random_best = max(matches(ticket, actual) for ticket in random_tickets)
        random_hits[random_best] += 1

    n = len(best_per_draw)
    return {
        "evaluated_draws": n,
        "min_history": min_history,
        "model_best_of_5": hit_counts,
        "random_best_of_5": random_hits,
        "model_avg_best": round(sum(best_per_draw) / n, 4),
        "random_avg_best": round(
            sum(k * v for k, v in random_hits.items()) / n,
            4,
        ),
        "model_pct_at_least_2": round(100.0 * sum(hit_counts[k] for k in range(2, 6)) / n, 2),
        "random_pct_at_least_2": round(
            100.0 * sum(random_hits[k] for k in range(2, 6)) / n, 2
        ),
    }
