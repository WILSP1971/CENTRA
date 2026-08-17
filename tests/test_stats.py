import unittest

from miloto.stats import combo_shape_score, compute_stats, overdue_scores


def make_draws():
    # Repeating patterns so frequencies and gaps are deterministic.
    combos = [
        [1, 2, 3, 4, 5],
        [6, 7, 8, 9, 10],
        [11, 12, 13, 14, 15],
        [1, 6, 11, 16, 21],
        [2, 7, 12, 17, 22],
        [3, 8, 13, 18, 23],
        [4, 9, 14, 19, 24],
        [5, 10, 15, 20, 25],
        [16, 17, 18, 19, 20],
        [21, 22, 23, 24, 25],
    ]
    return [
        {
            "draw_id": index + 1,
            "date": f"2026-01-{index + 1:02d}",
            "date_raw": f"{index + 1} de Enero de 2026",
            "numbers": combo,
        }
        for index, combo in enumerate(combos)
    ]


class StatsTests(unittest.TestCase):
    def test_frequency_and_last_draw(self):
        stats = compute_stats(make_draws(), recent_window=4)
        self.assertEqual(stats.n_draws, 10)
        self.assertEqual(stats.last_draw, (21, 22, 23, 24, 25))
        self.assertEqual(stats.frequency[1], 2)
        self.assertEqual(stats.frequency[25], 2)
        self.assertEqual(stats.current_gap[1], 6)
        self.assertEqual(stats.current_gap[21], 0)

    def test_overdue_ranks_missing_numbers_higher(self):
        stats = compute_stats(make_draws())
        scores = overdue_scores(stats)
        self.assertGreater(scores[1], scores[21])

    def test_typical_shape_beats_clustered_ticket(self):
        typical = combo_shape_score([3, 12, 18, 27, 35])
        clustered = combo_shape_score([1, 2, 3, 4, 5])
        self.assertGreater(typical, clustered)


if __name__ == "__main__":
    unittest.main()
