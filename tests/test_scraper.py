import unittest

from baloto.scraper import parse_results_page, parse_spanish_date

SAMPLE_HTML = """
<html>
<h2>Resultado sorteo #2696</h2>
<strong>BALOTO</strong> $53.600 MILLONES - ACUMULADO
<strong>REVANCHA</strong> $10.800 MILLONES
<div class="gotham-book white-color mb-md-1 mb-lg-1">PRÓXIMO SORTEO</div>
<div class="gotham-black yellow-color">Lunes</div>
<div class="gotham-black yellow-color">17 de Agosto</div>
<table id="results-table">
<tbody>
<tr>
<td>
<img src="https://www.codificatuidea.com/baloto/static/img/baloto-kind.png" />
</td>
<td class="creation-date-results">15 de Agosto de 2026</td>
<td class="style-8448a179 creation-date-results" >02 - 10 - 15 - 23 - 30 - <span class="balota-red-results">02</span></td>
<td>
<a class="d-block btn" href="/resultados-baloto/2696">Ver detalle</a>
</td>
</tr>
<tr>
<td>
<img src="https://www.codificatuidea.com/baloto/static/img/revancha-kind.png" />
</td>
<td class="creation-date-results">15 de Agosto de 2026</td>
<td class="style-8448a179 creation-date-results" >03 - 06 - 13 - 16 - 28 - <span class="balota-red-results">08</span></td>
<td>
<a class="d-block btn" href="/resultados-revancha/2696">Ver detalle</a>
</td>
</tr>
</tbody>
</table>
<strong class="current">Página 1 de 124</strong>
</html>
"""


class ScraperParseTests(unittest.TestCase):
    def test_parse_spanish_date(self):
        self.assertEqual(parse_spanish_date("15 de Agosto de 2026"), "2026-08-15")
        self.assertEqual(parse_spanish_date("1 de Enero de 2024"), "2024-01-01")

    def test_parse_results_page(self):
        parsed = parse_results_page(SAMPLE_HTML)
        self.assertEqual(parsed["current_page"], 1)
        self.assertEqual(parsed["total_pages"], 124)
        self.assertEqual(parsed["latest_draw_id"], 2696)
        self.assertEqual(parsed["jackpot"], "53.600")
        self.assertEqual(parsed["next_draw"], "Lunes 17 de Agosto")
        self.assertEqual(len(parsed["draws"]), 2)
        baloto = parsed["draws"][0]
        self.assertEqual(baloto["kind"], "baloto")
        self.assertEqual(baloto["id"], 2696)
        self.assertEqual(baloto["numbers"], [2, 10, 15, 23, 30])
        self.assertEqual(baloto["superbalota"], 2)
        revancha = parsed["draws"][1]
        self.assertEqual(revancha["kind"], "revancha")
        self.assertEqual(revancha["superbalota"], 8)


if __name__ == "__main__":
    unittest.main()
