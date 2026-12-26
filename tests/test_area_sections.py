"""Research hub reading lists follow public sections, independently of programme membership."""

from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from area_sections import website_sections


SITE = "https://www.museumofone.art/"
ART = "research-aesthetics-critical-inquiry"
INVESTIGATIONS = "institutional-archival-investigations"
METHODS = "research-methods-instruments"
MEMORY = "research-cultural-memory-translation"


def row(slug, edition=None):
    return {"source_url": SITE + slug + "/", "capture_path": f"website/web-{slug}.html",
            "edition_path": edition}


class AreaSectionsTests(unittest.TestCase):
    def test_website_order_without_local_captures(self):
        headings = {
            ART: [("Read now", 2)],
            INVESTIGATIONS: [
                ("Published applications in Korean experimental art", 4),
                ("Chinese Art & Documentary Evidence · 中国艺术与文献证据", 3),
                ("Research strands", 3), ("Published research: Korean art", 3), ("Study records", 0),
            ],
            METHODS: [("Methods and published reading", 8), ("Research tools and workspaces", 12)],
            MEMORY: [("Read now", 2), ("Texts in conversation", 1)],
        }
        for slug, expected in headings.items():
            sections = website_sections({"slug": slug}, [], [])
            self.assertEqual([(s["title"], len(s["links"])) for s in sections], expected)
            self.assertTrue(all(link["path"].startswith(SITE) for s in sections for link in s["links"]))

    def test_strands_and_study_status_are_distinct_from_published_research(self):
        sections = website_sections(INVESTIGATIONS, [row(INVESTIGATIONS)], [])
        strands, papers, studies = sections[-3:]
        self.assertEqual([link["path"] for link in strands["links"]], [
            SITE + INVESTIGATIONS + "/#" + fragment for fragment in
            ("korean-art-studies", "japanese-performance-records", "arts-participation-records")
        ])
        self.assertIn("no publicly released study records", strands["note"])
        self.assertEqual([link["path"] for link in papers["links"]], [
            SITE + slug + "/" for slug in ("rai-identity-chronology-korean-experimental-art",
                                           "rai-documentary-supplement", "rai-extended-case-studies")
        ])
        self.assertEqual(studies["links"], [])
        self.assertIn("cleared for public release", studies["note"])

    def test_prefer_local_edition_then_capture_and_preserve_programme_fragment(self):
        inventory = [row("rai-documentary-supplement", "items/24088574.html"),
                     row("research-methods"), row("encounter-differential")]
        reading, tools = website_sections(METHODS, inventory, [])
        self.assertEqual(reading["links"][2]["path"], "items/24088574.html")
        self.assertEqual(reading["links"][6]["path"], "website/web-research-methods.html#outputs-and-developments")
        self.assertEqual(tools["links"][4]["path"], "website/web-encounter-differential.html")

    def test_changed_ghost_body_takes_priority_and_stops_at_programmes(self):
        body = """
            <h2>Published applications in Korean experimental art</h2>
            <a href="/author/dorianvale/">Author</a>
            <a href="/new-work/">New <em>publication</em></a>
            <a href="https://doi.org/example">DOI</a>
            <a href="/new-work/?ref=source">Read &amp; download</a>
            <h2>New subject &amp; evidence</h2>
            <a href="https://museumofone.art/new-study/">Original study</a>
            <h2>Programmes in this area</h2><a href="/reiko-tomii/">Programme</a>
            <h2>Related field essays</h2>
        """
        source = {"source": {"url": SITE + INVESTIGATIONS + "/"}, "readable_html": body}
        sections = website_sections(INVESTIGATIONS, [row("new-work")], [source])
        self.assertEqual(sections[0]["links"], [{"title": "New publication", "path": "website/web-new-work.html"}])
        self.assertEqual(sections[1]["title"], "New subject & evidence")
        self.assertEqual(sections[1]["links"], [{"title": "Original study", "path": SITE + "new-study/"}])
        self.assertEqual([s["title"] for s in sections[2:]],
                         ["Research strands", "Published research: Korean art", "Study records"])
