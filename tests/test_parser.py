import unittest
from pathlib import Path

from miloto.parser import parse_results_page, parse_spanish_date
from miloto.scraper import scrape_history


FIXTURE = Path(__file__).parent / "fixtures" / "results_page.html"


class ParserTests(unittest.TestCase):
    def test_parse_spanish_date(self):
        self.assertEqual(parse_spanish_date("14 de Agosto de 2026").isoformat(), "2026-08-14")
        self.assertEqual(parse_spanish_date("20 de Octubre de 2023").isoformat(), "2023-10-20")
        self.assertEqual(parse_spanish_date("1 de Enero de 2026").isoformat(), "2026-01-01")

    def test_parse_results_page(self):
        html = FIXTURE.read_text(encoding="utf-8")
        parsed = parse_results_page(html)
        self.assertEqual(parsed["current_page"], 1)
        self.assertEqual(parsed["total_pages"], 59)
        self.assertEqual(len(parsed["draws"]), 2)
        first = parsed["draws"][0]
        self.assertEqual(first["draw_id"], 589)
        self.assertEqual(first["date"], "2026-08-14")
        self.assertEqual(first["numbers"], [3, 7, 10, 19, 21])

    def test_scrape_history_paginates_and_deduplicates(self):
        html = FIXTURE.read_text(encoding="utf-8")

        def fake_fetch(url: str) -> str:
            if "page=2" in url:
                return html.replace("Página 1 de 59", "Página 2 de 2").replace(
                    'resultados-miloto/589/',
                    'resultados-miloto/590/',
                ).replace("14 de Agosto de 2026", "17 de Agosto de 2026")
            return html.replace("Página 1 de 59", "Página 1 de 2")

        draws = scrape_history(
            base_url="https://example.test/resultados/",
            delay_seconds=0,
            fetcher=fake_fetch,
        )
        self.assertEqual([item["draw_id"] for item in draws], [588, 589, 590])


if __name__ == "__main__":
    unittest.main()
