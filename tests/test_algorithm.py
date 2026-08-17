import unittest

from baloto.algorithm import GAME_LABELS, GAMES, predict_all, predict_groups


def fake_draw(draw_id: int, numbers, superbalota: int, kind: str = "baloto", day: int = 1):
    month = 1 + (draw_id % 12)
    year = 2020 + (draw_id // 100)
    return {
        "id": draw_id,
        "kind": kind,
        "date": f"{year:04d}-{month:02d}-{day:02d}",
        "date_label": f"{day} de mes de {year}",
        "numbers": list(numbers),
        "superbalota": superbalota,
        "url": f"https://www.baloto.com/resultados-{kind}/{draw_id}",
    }


class PredictorTests(unittest.TestCase):
    def setUp(self):
        draws = []
        for i in range(80):
            nums = sorted(
                {
                    1 + (i * 3) % 43,
                    2 + (i * 5) % 43,
                    7 + (i * 2) % 43,
                    11 + (i * 7) % 43,
                    20 + (i * 11) % 23,
                }
            )
            while len(nums) < 5:
                extra = 1 + (len(nums) * 13 + i) % 43
                if extra not in nums:
                    nums.append(extra)
            draws.append(
                fake_draw(
                    2000 + i,
                    sorted(nums[:5]),
                    1 + (i % 16),
                    "baloto" if i % 2 == 0 else "revancha",
                )
            )
        self.draws = draws

    def test_five_valid_unique_groups(self):
        result = predict_groups(self.draws, kind="baloto")
        self.assertEqual(len(result["groups"]), 5)
        combos = set()
        for group in result["groups"]:
            numbers = group["numbers"]
            self.assertEqual(len(numbers), 5)
            self.assertEqual(len(set(numbers)), 5)
            self.assertTrue(all(1 <= n <= 43 for n in numbers))
            self.assertTrue(1 <= group["superbalota"] <= 16)
            combos.add(tuple(numbers))
        self.assertEqual(len(combos), 5)
        supers = {group["superbalota"] for group in result["groups"]}
        self.assertEqual(len(supers), 5)

    def test_does_not_copy_latest_draw(self):
        result = predict_groups(self.draws, kind="all")
        latest = tuple(sorted(result["stats"]["latest"]["numbers"]))
        for group in result["groups"]:
            self.assertNotEqual(tuple(group["numbers"]), latest)

    def test_same_algorithm_for_both_games(self):
        results = predict_all(self.draws)
        self.assertEqual(tuple(results), GAMES)
        names = None
        for kind in GAMES:
            prediction = results[kind]
            self.assertEqual(prediction["kind"], kind)
            self.assertEqual(len(prediction["groups"]), 5)
            self.assertTrue(all(draw["kind"] == kind for draw in prediction["stats"]["recent"]))
            group_names = [group["name"] for group in prediction["groups"]]
            if names is None:
                names = group_names
            else:
                self.assertEqual(group_names, names)
            latest = tuple(sorted(prediction["stats"]["latest"]["numbers"]))
            combos = {tuple(group["numbers"]) for group in prediction["groups"]}
            self.assertEqual(len(combos), 5)
            self.assertNotIn(latest, combos)
            self.assertEqual(len({group["superbalota"] for group in prediction["groups"]}), 5)
        self.assertNotEqual(
            [tuple(g["numbers"]) for g in results["baloto"]["groups"]],
            [tuple(g["numbers"]) for g in results["revancha"]["groups"]],
        )
        self.assertEqual(set(GAME_LABELS), set(GAMES))


if __name__ == "__main__":
    unittest.main()
