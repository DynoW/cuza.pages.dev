from __future__ import annotations

import logging
import unittest

import requests

logging.disable(logging.CRITICAL)

from cuza_scraper.sources import (
    determine_exam_type,
    extract_zip_links,
    fetch_page,
    normalize_url,
    source_urls,
)


class FakeResponse:
    def __init__(self, text: str = "", status: int = 200) -> None:
        self.text = text
        self.status = status

    @property
    def ok(self) -> bool:
        return 200 <= self.status < 400

    @property
    def status_code(self) -> int:
        return self.status

    def raise_for_status(self) -> None:
        if self.status >= 400:
            raise requests.HTTPError(f"HTTP {self.status}")


class FakeSession:
    def __init__(self, handler) -> None:
        self.handler = handler

    def get(self, url: str, **kwargs) -> FakeResponse:
        return self.handler(url)


class FakeWorker:
    def __init__(self, responses: dict[str, FakeResponse]) -> None:
        self.responses = responses

    def fetch_source(self, url: str, stream: bool = False) -> FakeResponse:
        return self.responses.get(url, FakeResponse("", 404))


class ProxyFetchTests(unittest.TestCase):
    def test_fetch_page_uses_worker_proxy(self) -> None:
        worker = FakeWorker(
            {"https://example.com/page": FakeResponse("<html>proxy</html>")}
        )
        html, actual = fetch_page(
            FakeSession(lambda url: FakeResponse("direct")),
            "https://example.com/page",
            worker=worker,
        )
        self.assertEqual(html, "<html>proxy</html>")
        self.assertEqual(actual, "https://example.com/page")

    def test_proxy_falls_back_to_http(self) -> None:
        worker = FakeWorker(
            {
                "https://example.com/page": FakeResponse("", 404),
                "http://example.com/page": FakeResponse("<html>http</html>"),
            }
        )
        html, actual = fetch_page(
            FakeSession(lambda url: FakeResponse("direct")),
            "https://example.com/page",
            worker=worker,
        )
        self.assertEqual(html, "<html>http</html>")
        self.assertEqual(actual, "http://example.com/page")


class UrlTests(unittest.TestCase):
    def test_normalize_url_ignores_scheme_and_trailing_slash(self) -> None:
        self.assertEqual(
            normalize_url("http://subiecte.edu.ro/a/b.zip"),
            normalize_url("https://subiecte.edu.ro/a/b.zip/"),
        )

    def test_source_urls_use_archive_only_for_past_years(self) -> None:
        self.assertTrue(
            source_urls(2025, now_year=2026)[0].startswith(
                "https://subiecte2025.edu.ro/2025/"
            )
        )
        self.assertTrue(
            source_urls(2026, now_year=2026)[0].startswith(
                "https://subiecte.edu.ro/2026/"
            )
        )
        self.assertTrue(
            source_urls(2027, now_year=2026)[0].startswith(
                "https://subiecte.edu.ro/2027/"
            )
        )

    def test_force_archive(self) -> None:
        self.assertTrue(
            source_urls(2027, now_year=2026)[0].startswith(
                "https://subiecte.edu.ro/2027/"
            )
        )
        self.assertTrue(
            source_urls(2027, force_archive=True, now_year=2026)[0].startswith(
                "https://subiecte2027.edu.ro/2027/"
            )
        )
        self.assertTrue(
            source_urls(2025, force_archive=False, now_year=2026)[0].startswith(
                "https://subiecte.edu.ro/2025/"
            )
        )


class FetchTests(unittest.TestCase):
    def test_https_falls_back_to_http(self) -> None:
        def handler(url: str) -> FakeResponse:
            if url.startswith("https://"):
                raise requests.ConnectionError("no TLS")
            return FakeResponse("<html>ok</html>")

        html, actual = fetch_page(
            FakeSession(handler), "https://example.com/page"
        )
        self.assertEqual(html, "<html>ok</html>")
        self.assertEqual(actual, "http://example.com/page")

    def test_successful_https(self) -> None:
        html, actual = fetch_page(
            FakeSession(lambda url: FakeResponse("<html>ok</html>")),
            "https://example.com/page",
        )
        self.assertEqual(html, "<html>ok</html>")
        self.assertEqual(actual, "https://example.com/page")

    def test_both_schemes_fail(self) -> None:
        def handler(url: str) -> FakeResponse:
            raise requests.ConnectionError("down")

        html, actual = fetch_page(
            FakeSession(handler), "https://example.com/page"
        )
        self.assertEqual(html, "")
        self.assertEqual(actual, "https://example.com/page")


class LinkExtractionTests(unittest.TestCase):
    def test_filters_by_filename_not_directory_year(self) -> None:
        html = """
        <a href="Bac_2027_E_a_Limba_si_literatura_romana_modele.zip">a</a>
        <a href="Bac_2027_E_b_Limbi_materne_modele.zip">b</a>
        <a href="Bac_2027_E_a_Limba_si_literatura_romana__pt_minoritatea_maghiara_modele.zip">c</a>
        <a href="E_a_2026_Simulare.zip">d</a>
        <a href="Eb_2026_ses_speciala.zip">e</a>
        <a href="Bac_2027_E_c_Istorie_model.zip">f</a>
        <a href="notes.zip">g</a>
        """
        links = extract_zip_links(
            html, "https://subiecte.edu.ro/2027/model/", 2027
        )
        self.assertEqual(
            [link.rsplit("/", 1)[-1] for link in links],
            [
                "Bac_2027_E_a_Limba_si_literatura_romana_modele.zip",
                "Bac_2027_E_c_Istorie_model.zip",
            ],
        )

    def test_absolute_urls_are_kept(self) -> None:
        html = (
            '<a href="https://subiecte.edu.ro/2027/x/'
            'Bac_2027_E_d_Fizica_modele.zip">x</a>'
        )
        links = extract_zip_links(html, "https://subiecte.edu.ro/", 2027)
        self.assertEqual(
            links,
            [
                "https://subiecte.edu.ro/2027/x/Bac_2027_E_d_Fizica_modele.zip"
            ],
        )

    def test_simulare_2026_can_still_match_for_2026(self) -> None:
        html = '<a href="E_a_2026_Simulare.zip">x</a>'
        links = extract_zip_links(
            html, "https://subiecte.edu.ro/2026/simulare/", 2026
        )
        self.assertEqual(
            links,
            ["https://subiecte.edu.ro/2026/simulare/E_a_2026_Simulare.zip"],
        )

    def test_subiecte_in_path_is_not_a_subject_code(self) -> None:
        html = '<a href="Eb_2026_ses_speciala.zip">x</a>'
        links = extract_zip_links(
            html,
            "https://subiecte.edu.ro/2026/bacalaureat/Subiecte_si_bareme/",
            2026,
        )
        self.assertEqual(links, [])


class ExamTypeTests(unittest.TestCase):
    def test_exam_types(self) -> None:
        cases = [
            (
                "https://subiecte.edu.ro/2027/bacalaureat/modeledesubiecte/probescrise/",
                "Bac_2027_E_c_Istorie_model.zip",
                "Model",
            ),
            (
                "https://subiecte.edu.ro/2026/simulare/simulare_bac_XII/",
                "E_a_2026_Simulare.zip",
                "Simulare",
            ),
            (
                "https://subiecte.edu.ro/2026/simulare/simulare_bac_XII/",
                "Ea_2026_simulare_II.zip",
                "-",
            ),
            (
                "https://subiecte.edu.ro/2026/bacalaureat/Subiecte_si_bareme/",
                "Ea_2026_ses_iunie.zip",
                "Sesiunea-I",
            ),
            (
                "https://subiecte.edu.ro/2026/bacalaureat/Subiecte_si_bareme/",
                "Ea_2026_sesiune_august.zip",
                "Sesiunea-II",
            ),
            (
                "https://subiecte.edu.ro/2026/bacalaureat/Subiecte_si_bareme/",
                "Ea_2026_ses_speciala.zip",
                "Sesiunea-speciala",
            ),
            (
                "https://subiecte.edu.ro/2026/bacalaureat/Subiecte_si_bareme/",
                "Ea_2026_ses_iunie_rezerva.zip",
                "Sesiunea-I-rezerva",
            ),
            (
                "https://subiecte.edu.ro/2026/bacalaureat/Subiecte_si_bareme/",
                "Ea_2026_ses_speciala_rezerva.zip",
                "Sesiunea-speciala-rezerva",
            ),
            (
                "https://subiecte.edu.ro/2026/bacalaureat/Subiecte_si_bareme/",
                "Ea_2026_sesiune_august_rezerva.zip",
                "Sesiunea-II-rezerva",
            ),
            (
                "https://subiecte.edu.ro/2026/bacalaureat/Subiecte_si_bareme/",
                "unknown.zip",
                "-",
            ),
        ]
        for page, filename, expected in cases:
            with self.subTest(filename=filename):
                self.assertEqual(
                    determine_exam_type(page, filename), expected
                )


if __name__ == "__main__":
    unittest.main()
