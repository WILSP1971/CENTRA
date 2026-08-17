import json
import tempfile
import unittest
import urllib.request
from pathlib import Path
from threading import Thread

from miloto.dashboard import DashboardState, build_payload, render_html, refresh_payload, serve_dashboard
from miloto.parser import format_iso_date_es
from miloto.scraper import merge_draws, refresh_history, save_draws


FIXTURE = Path(__file__).parent / "fixtures" / "results_page.html"


def sample_draws():
    combos = [
        [1, 2, 3, 4, 5],
        [6, 7, 8, 9, 10],
        [11, 12, 13, 14, 15],
        [16, 17, 18, 19, 20],
        [21, 22, 23, 24, 25],
        [3, 8, 13, 18, 23],
        [4, 9, 14, 19, 24],
        [5, 10, 15, 20, 25],
        [1, 11, 21, 31, 39],
        [2, 12, 22, 32, 38],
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


class DashboardTests(unittest.TestCase):
    def test_format_spanish_date(self):
        self.assertEqual(format_iso_date_es("2026-08-14"), "viernes 14 de agosto de 2026")

    def test_merge_draws_keeps_latest_id(self):
        merged = merge_draws(
            [{"draw_id": 1, "numbers": [1, 2, 3, 4, 5], "date": "2026-01-01"}],
            [{"draw_id": 2, "numbers": [6, 7, 8, 9, 10], "date": "2026-01-02"}],
            [{"draw_id": 1, "numbers": [1, 2, 3, 4, 39], "date": "2026-01-01"}],
        )
        self.assertEqual([item["draw_id"] for item in merged], [1, 2])
        self.assertEqual(merged[0]["numbers"], [1, 2, 3, 4, 39])

    def test_refresh_history_adds_only_new_draw(self):
        html = FIXTURE.read_text(encoding="utf-8")
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "results.json"
            save_draws(
                [
                    {
                        "draw_id": 588,
                        "date": "2026-08-13",
                        "date_raw": "13 de Agosto de 2026",
                        "numbers": [13, 18, 22, 24, 34],
                    }
                ],
                path,
            )
            draws, new_ids = refresh_history(
                path,
                base_url="https://example.test/resultados/",
                delay_seconds=0,
                fetcher=lambda url: html,
            )
        self.assertIn(589, new_ids)
        self.assertEqual(draws[-1]["draw_id"], 589)
        self.assertEqual(draws[-1]["numbers"], [3, 7, 10, 19, 21])

    def test_html_contains_five_groups(self):
        payload = build_payload(sample_draws(), seed=11)
        html = render_html(payload)
        self.assertIn("5 grupos candidatos", html)
        self.assertEqual(len(payload["groups"]), 5)
        self.assertIn(format_iso_date_es("2026-01-10"), html)
        for group in payload["groups"]:
            self.assertIn(json.dumps(group["numbers"]), html)

    def test_refresh_payload_offline_writes_html(self):
        with tempfile.TemporaryDirectory() as tmp:
            data = Path(tmp) / "results.json"
            html_path = Path(tmp) / "dashboard.html"
            save_draws(sample_draws(), data)
            payload = refresh_payload(
                data_path=data,
                html_path=html_path,
                seed=3,
                fetch=False,
            )
            self.assertTrue(html_path.exists())
            text = html_path.read_text(encoding="utf-8")
            self.assertIn("5 grupos candidatos", text)
            self.assertEqual(payload["analysis"]["draws"], 10)
            self.assertIn("const PAYLOAD = {", text)

    def test_http_serves_api_data(self):
        with tempfile.TemporaryDirectory() as tmp:
            data = Path(tmp) / "results.json"
            html_path = Path(tmp) / "dashboard.html"
            save_draws(sample_draws(), data)
            state = DashboardState(
                data_path=data,
                html_path=html_path,
                seed=1,
                source_url="https://example.test/",
            )
            state.refresh(fetch=False)
            httpd = serve_dashboard(
                host="127.0.0.1",
                port=0,
                open_browser=False,
                state=state,
            )
            thread = Thread(target=httpd.serve_forever, daemon=True)
            thread.start()
            try:
                port = httpd.server_address[1]
                with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/data") as response:
                    payload = json.loads(response.read().decode("utf-8"))
                self.assertEqual(len(payload["groups"]), 5)
                self.assertEqual(payload["analysis"]["last_draw_id"], 10)
            finally:
                httpd.shutdown()
                httpd.server_close()


if __name__ == "__main__":
    unittest.main()
