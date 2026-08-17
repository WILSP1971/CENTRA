"""Estadísticas y señales usadas por el ensamble de predicción."""

from __future__ import annotations

import math
from collections import Counter, defaultdict
from dataclasses import dataclass
from itertools import combinations
from typing import Any, Iterable

from miloto import PICK_SIZE, POOL_MAX, POOL_MIN

POOL = tuple(range(POOL_MIN, POOL_MAX + 1))


@dataclass(frozen=True)
class DrawStats:
    draws: tuple[tuple[int, ...], ...]
    dates: tuple[str, ...]
    draw_ids: tuple[int, ...]
    frequency: dict[int, int]
    last_index: dict[int, int]
    mean_gap: dict[int, float]
    current_gap: dict[int, int]
    ema: dict[int, float]
    recent_frequency: dict[int, int]
    pair_counts: dict[tuple[int, int], int]
    transition: dict[int, float]
    sums: tuple[int, ...]

    @property
    def n_draws(self) -> int:
        return len(self.draws)

    @property
    def last_draw(self) -> tuple[int, ...]:
        return self.draws[-1]

    @property
    def last_date(self) -> str:
        return self.dates[-1]

    @property
    def last_draw_id(self) -> int:
        return self.draw_ids[-1]


def compute_stats(raw_draws: Iterable[dict[str, Any]], recent_window: int = 40) -> DrawStats:
    ordered = sorted(raw_draws, key=lambda item: item["draw_id"])
    draws = tuple(tuple(sorted(int(n) for n in item["numbers"])) for item in ordered)
    dates = tuple(str(item["date"]) for item in ordered)
    draw_ids = tuple(int(item["draw_id"]) for item in ordered)
    if not draws:
        raise ValueError("Se necesita al menos un sorteo.")

    frequency: Counter[int] = Counter()
    last_index: dict[int, int] = {}
    gaps: dict[int, list[int]] = defaultdict(list)
    pair_counts: Counter[tuple[int, int]] = Counter()
    next_given_prev: Counter[int] = Counter()
    prev_presence: Counter[int] = Counter()
    ema = {number: 0.0 for number in POOL}
    alpha = 2.0 / (20 + 1)

    for index, numbers in enumerate(draws):
        frequency.update(numbers)
        present = set(numbers)
        for number in POOL:
            appeared = 1.0 if number in present else 0.0
            ema[number] = alpha * appeared + (1.0 - alpha) * ema[number]
            if number in present:
                if number in last_index:
                    gaps[number].append(index - last_index[number])
                last_index[number] = index
        for pair in combinations(numbers, 2):
            pair_counts[pair] += 1
        if index > 0:
            previous = set(draws[index - 1])
            for previous_number in previous:
                prev_presence[previous_number] += 1
            for number in present:
                next_given_prev[number] += 1

    last = len(draws) - 1
    mean_gap = {
        number: (sum(gaps[number]) / len(gaps[number]) if gaps[number] else float(len(draws)))
        for number in POOL
    }
    current_gap = {number: last - last_index.get(number, -1) for number in POOL}

    window = draws[-min(recent_window, len(draws)) :]
    recent_frequency: Counter[int] = Counter()
    for numbers in window:
        recent_frequency.update(numbers)

    transition = {}
    denom = max(1, len(draws) - 1)
    for number in POOL:
        transition[number] = next_given_prev[number] / denom

    sums = tuple(sum(numbers) for numbers in draws)
    return DrawStats(
        draws=draws,
        dates=dates,
        draw_ids=draw_ids,
        frequency=dict(frequency),
        last_index=last_index,
        mean_gap=mean_gap,
        current_gap=current_gap,
        ema=ema,
        recent_frequency=dict(recent_frequency),
        pair_counts=dict(pair_counts),
        transition=transition,
        sums=sums,
    )


def min_max_normalize(values: dict[int, float]) -> dict[int, float]:
    if not values:
        return {}
    lo = min(values.values())
    hi = max(values.values())
    if math.isclose(hi, lo):
        return {key: 0.5 for key in values}
    return {key: (value - lo) / (hi - lo) for key, value in values.items()}


def overdue_scores(stats: DrawStats, cap: float = 4.0) -> dict[int, float]:
    scores = {}
    for number in POOL:
        expected = max(stats.mean_gap[number], 1.0)
        ratio = stats.current_gap[number] / expected
        scores[number] = min(ratio, cap)
    return scores


def combo_shape_score(numbers: Iterable[int]) -> float:
    """Qué tan 'típica' es una combinación respecto al histórico de MiLoto."""
    nums = sorted(int(n) for n in numbers)
    if len(nums) != PICK_SIZE or len(set(nums)) != PICK_SIZE:
        return 0.0

    total = sum(nums)
    sum_score = math.exp(-0.5 * ((total - 100.0) / 24.0) ** 2)
    odd = sum(n % 2 for n in nums)
    odd_score = {0: 0.20, 1: 0.50, 2: 0.90, 3: 1.00, 4: 0.70, 5: 0.30}[odd]
    low = sum(n <= 19 for n in nums)
    low_score = {0: 0.20, 1: 0.50, 2: 1.00, 3: 1.00, 4: 0.60, 5: 0.20}[low]
    consecutive = sum(b == a + 1 for a, b in zip(nums, nums[1:]))
    consec_score = {0: 1.00, 1: 0.85, 2: 0.40, 3: 0.10, 4: 0.05}.get(consecutive, 0.05)
    decades = len({(n - 1) // 10 for n in nums})
    decade_score = {1: 0.30, 2: 0.70, 3: 1.00, 4: 0.95}[decades]
    return (
        0.30 * sum_score
        + 0.20 * odd_score
        + 0.20 * low_score
        + 0.15 * consec_score
        + 0.15 * decade_score
    )


def pair_affinity(numbers: Iterable[int], pair_counts: dict[tuple[int, int], int]) -> float:
    pairs = list(combinations(sorted(int(n) for n in numbers), 2))
    if not pairs or not pair_counts:
        return 0.0
    ceiling = max(pair_counts.values())
    return sum(pair_counts.get(pair, 0) for pair in pairs) / (len(pairs) * ceiling)


def describe_number(number: int, stats: DrawStats) -> dict[str, Any]:
    expected = 5 / 39 * stats.n_draws
    return {
        "number": number,
        "frequency": stats.frequency.get(number, 0),
        "expected_frequency": round(expected, 2),
        "current_gap": stats.current_gap.get(number, stats.n_draws),
        "mean_gap": round(stats.mean_gap.get(number, float(stats.n_draws)), 2),
        "overdue_ratio": round(
            stats.current_gap.get(number, 0) / max(stats.mean_gap.get(number, 1.0), 1.0),
            2,
        ),
        "recent_frequency": stats.recent_frequency.get(number, 0),
    }
