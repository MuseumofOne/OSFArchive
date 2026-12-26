"""Public section order is distinct from collection classification."""
from pathlib import Path
from unittest import TestCase
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from site_directory import capture_navigation, sections_for, REVIEWED, SITE, HUBS, PROGRAMMES, PUBLICATIONS


class DirectoryTest(TestCase):
    def test_rendered_lists_keep_order_and_only_current_public_records(self):
        records = [{"source": {"url": SITE + key + "/"}} for key in (PUBLICATIONS, "first", "second")]
        page = b"""<h2>Publication records</h2>
        <h3><a href="/second/">Second</a></h3><h3><a href="/private/">Private</a></h3>
        <h3><a href="https://example.org/first/">Third party</a></h3>
        <h3><a href="/second/">Duplicate</a></h3>
        <h3><a href="/first/?ref=page">First</a></h3><h2>Resources</h2>"""
        capture_navigation(records, lambda url: page)
        self.assertEqual(sections_for(records, PUBLICATIONS), {"Publication records": ["second", "first"]})
        self.assertNotIn("website_navigation", records[0]["source"])

    def test_current_and_reviewed_programmes(self):
        listing = REVIEWED[PROGRAMMES]["Explore the programmes"]
        by_area = [slug for key in HUBS for slug in REVIEWED[key]["Programmes in this area"]]
        self.assertEqual(len(listing), 8)
        self.assertCountEqual(listing, by_area)
        self.assertEqual(listing[2], "research-chinese-art-historiography")

    def test_unavailable_page_preserves_local_directory(self):
        def offline(url):
            raise OSError("offline")
        records = [{"source": {"url": SITE + PUBLICATIONS + "/"}}]
        capture_navigation(records, offline)
        self.assertEqual(sections_for(records, PUBLICATIONS), REVIEWED[PUBLICATIONS])


    def test_chinese_guide_uses_the_rendered_order_and_only_local_records(self):
        from site_directory import CHINESE, guide_navigation
        rows = [{"source": {"url": SITE + slug + "/"}} for slug in (CHINESE, "paper", "earlier")]
        page = """<h2>Research papers <span lang="zh-Hans">研究论文</span></h2>
        <h3><a href="/paper/">New paper</a></h3><h3><a href="/earlier/">Earlier</a></h3>
        <h3><a href="/not-public/">Unavailable</a></h3>"""
        capture_navigation(rows, lambda url: page.encode())
        data = {key: {"title": key, "capture_path": f"website/{key}.html"} for key in ("earlier", "paper")}
        html = guide_navigation(rows[0], data)
        self.assertLess(html.index("../website/paper.html"), html.index("../website/earlier.html"))
        self.assertNotIn("not-public", html)
        self.assertIn('lang="zh-Hans"', html)
