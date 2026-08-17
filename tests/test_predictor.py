import unittest

from miloto.predictor import backtest, matches, predict_groups


def synthetic_history(count: int = 80):
    draws = []
    for index in range(count):
        start = (index % 30) + 1
        numbers = [(start + offset - 1) % 39 + 1 for offset in range(5)]
        draws.append(
            {
                "draw_id": index + 1,
                "date": f"2025-{(index % 12) + 1:02d}-{(index % 28) + 1:02d}",
                "date_raw": "1 de Enero de 2025",
                "numbers": sorted(numbers),
            }
        )
    return draws


class PredictorTests(unittest.TestCase):
    def test_predict_returns_five_valid_groups(self):
        result = predict_groups(synthetic_history(), seed=7)
        groups = result["groups"]
        self.assertEqual(len(groups), 5)
        all_numbers = []
        for group in groups:
            numbers = group["numbers"]
            self.assertEqual(len(numbers), 5)
            self.assertEqual(numbers, sorted(numbers))
            self.assertEqual(len(set(numbers)), 5)
            self.assertTrue(all(1 <= n <= 39 for n in numbers))
            all_numbers.extend(numbers)
        self.assertGreaterEqual(len(set(all_numbers)), 15)

    def test_predictions_are_deterministic_with_seed(self):
        first = predict_groups(synthetic_history(), seed=11)
        second = predict_groups(synthetic_history(), seed=11)
        self.assertEqual(
            [g["numbers"] for g in first["groups"]],
            [g["numbers"] for g in second["groups"]],
        )

    def test_matches_counts_overlap(self):
        self.assertEqual(matches([1, 2, 3, 4, 5], [3, 5, 7, 9, 11]), 2)

    def test_backtest_runs_on_short_history(self):
        report = backtest(synthetic_history(50), min_history=20, seed=3)
        self.assertEqual(report["evaluated_draws"], 30)
        self.assertEqual(sum(report["model_best_of_5"].values()), 30)


if __name__ == "__main__":
    unittest.main()
