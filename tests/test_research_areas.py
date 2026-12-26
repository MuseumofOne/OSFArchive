"""The four website research areas are routes through a single catalogue."""

import json
from pathlib import Path
import sys
import unittest
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from publication_arrangement import publication_inventory
from research_areas import build_areas, programme_links

ART = "research-aesthetics-critical-inquiry"
ARCHIVES = "institutional-archival-investigations"
METHODS = "research-methods-instruments"
MEMORY = "research-cultural-memory-translation"


def capture(slug, *subjects, body="", kind="post"):
    date = "2026-12-26T10:00:00Z"
    return {
        "archive_id": "web-" + slug, "original_published_at": date, "first_captured_at": date,
        "summary": "", "capture": {"captured_at": date}, "readable_html": body,
        "source": {"url": f"https://www.museumofone.art/{slug}/", "kind": kind, "title": slug,
                   "subjects": list(subjects), "published_at": date, "updated_at": date},
    }


class ResearchAreasTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.records = json.loads((ROOT / "data/catalogue.json").read_text())
        cls.programmes = json.loads((ROOT / "data/programmes.json").read_text())

    def memberships(self, *captures):
        rows = publication_inventory(captures, self.records)
        areas = build_areas(self.records, self.programmes, captures, rows)
        paths = {}
        for area in areas:
            self.assertEqual(area["paths"], sorted(set(area["paths"])))
            for path in area["paths"]:
                paths.setdefault(path, set()).add(area["slug"])
        expected = {f'items/{r["id"]}.html' for r in self.records}
        expected.update(row["capture_path"] for row in rows if row["collection"] and not row["edition_path"])
        self.assertEqual(set(paths), expected)
        return paths

    def test_website_order_current_programmes_and_distinct_related_routes(self):
        areas = build_areas(self.records, self.programmes, [], [])
        self.assertEqual([a["slug"] for a in areas], [ART, ARCHIVES, METHODS, MEMORY])
        self.assertEqual([a["programmes"] for a in areas], [
            ["research-aesthetics-experience", "research-critical-language",
             "research-chinese-art-historiography", "paul-gladston"],
            ["reiko-tomii"], ["oindrilla-maity-surai", "research-methods"], ["sudanese-art-and-aesthetics"],
        ])
        self.assertCountEqual(
            [p for a in areas for p in a["programmes"] + a["related"]],
            [urlsplit(p["url"]).path.strip("/") for p in self.programmes],
        )

    def test_deposited_paths_and_linked_capture_share_one_record(self):
        paths = self.memberships(capture("publication-threads-of-sand", "Translation"))
        self.assertEqual(paths["items/23395654.html"], {MEMORY})
        self.assertIn(ART, paths["items/21786998.html"])
        for edition in ("24088563", "24088573", "24088574", "24095308", "24095953"):
            self.assertTrue({METHODS, ARCHIVES} <= paths[f"items/{edition}.html"])

    def test_new_ghost_publications_and_subjects(self):
        examples = {
            "new-paper": (["Chinese Aesthetics", "Source Criticism"], {ART, ARCHIVES}),
            "material-history-and-evidential-authority-in-chinese-painting": (
                ["Art Historiography", "Source Criticism"], {ART, ARCHIVES}),
            "korean-paper": (["Art Historiography", "Relational Archival Investigation"], {ARCHIVES, METHODS}),
            "new-theory": (["Theory & treatises"], {ART}),
            "new-tool": (["Methodology"], {METHODS}),
            "new-translation": (["Cultural Memory and Translation"], {MEMORY}),
            "new-investigation": (["#area-investigations"], {ARCHIVES}),
            "new-strand": (["hash-strand-korean-art"], {ARCHIVES}),
            "new-essay": (["Doctrine, Foundational Essays & Investigations"], {ART}),
        }
        paths = self.memberships(*(capture(slug, *tags) for slug, (tags, _) in examples.items()))
        for slug, (_, expected) in examples.items():
            self.assertEqual(paths[f"website/web-{slug}.html"], expected, slug)

    def test_website_reading_links_and_programme_bodies(self):
        work = capture("devotion-without-doctrine", body="""
            <a href="/research-witness-material-memory/#read">Witness</a>
            <a href="https://museumofone.art/research-witness-material-memory/?q=x">Again</a>
            <a href="https://museumofone.art.example/reiko-tomii/">Other site</a>
            <a href="https://[invalid/research-methods/">Malformed</a>""")
        self.assertEqual(programme_links(work), {"research-witness-material-memory"})
        paths = self.memberships(
            work, capture("dong-yeon-koh", "Research dialogue"), capture("lu-peng", "Research dialogue"),
            capture("research-chinese-art-historiography", kind="page", body='<a href="/lu-peng/">Dialogue</a>'),
            capture("tool", body='<a href="/tag/hash-area-methods/">Methods</a>'),
            capture("about", kind="page"),
        )
        self.assertEqual(paths["website/web-devotion-without-doctrine.html"], {MEMORY})
        self.assertEqual(paths["website/web-tool.html"], {METHODS})
        for dialogue in ("dong-yeon-koh", "lu-peng"):
            self.assertEqual(paths[f"website/web-{dialogue}.html"], {ART, MEMORY})
