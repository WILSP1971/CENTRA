import tempfile
import unittest
from pathlib import Path

from baloto.algorithm import predict_all
from baloto.report import render_html, write_and_open
from test_algorithm import fake_draw


class ReportTests(unittest.TestCase):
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
        self.history = {
            "source": "https://www.baloto.com/resultados",
            "jackpot": "53.600",
            "revancha_jackpot": "10.800",
            "next_draw": "Lunes 17 de Agosto",
            "draws": draws,
        }
        self.predictions = predict_all(draws)

    def test_html_contains_both_games(self):
        page = render_html(self.history, self.predictions)
        self.assertIn("panel-baloto", page)
        self.assertIn("panel-revancha", page)
        self.assertIn("Baloto — 5 grupos", page)
        self.assertIn("Revancha — 5 grupos", page)
        self.assertIn("$53.600", page)
        self.assertIn("$10.800", page)
        self.assertIn("Mismo algoritmo", page)

    def test_write_without_opening_browser(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "predicciones.html"
            written = write_and_open(
                self.history, self.predictions, path=path, open_browser=False
            )
            self.assertTrue(written.exists())
            text = written.read_text(encoding="utf-8")
            self.assertIn("Grupo 1", text)
            self.assertIn("Consenso inteligente", text)


if __name__ == "__main__":
    unittest.main()
