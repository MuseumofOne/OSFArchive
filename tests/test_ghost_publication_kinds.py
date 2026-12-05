import json
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from ghost_publication_kinds import classifier_from_asset, fetch_publication_classifier

TYPES = {
    "art-history-study": {"label": "Art history study", "palette": "rosewood", "paper": True},
    "rai-supplement": {"label": "RAI supplement", "palette": "olive"},
    "dialogue": {"label": "Research dialogue", "palette": "amber"},
}
RULES = [
    {"kind": "rai-supplement", "tags": {"hash-rai-supplement": "#rai-supplement"}},
    {"kind": "dialogue", "slug": "a-dialogue"},
    {"kind": "art-history-study", "primaryTag": "art-history"},
    {"kind": "dialogue", "tags": {"dialogues": "The Dialogues"}},
]


def source(types=TYPES, rules=RULES):
    return "(() => {\nconst {types, rules} = " + json.dumps({"types": types, "rules": rules}) + ";\n})();"


class PublicationKindsTests(unittest.TestCase):
    def test_order_and_theme_selectors(self):
        classify = classifier_from_asset(source())
        self.assertEqual(classify({"slug": "a-dialogue", "tags": [
            {"slug": "hash-rai-supplement"}, {"slug": "art-history"},
        ]}), {"kind": "rai-supplement", "label": "RAI supplement", "palette": "olive"})
        self.assertEqual(classify({"slug": "a-dialogue"})["palette"], "amber")
        self.assertEqual(classify({"tags": [{"slug": "other"}], "primary_tag": {"slug": "art-history"}}),
                         {"kind": "art-history-study", "label": "Art history study", "palette": "rosewood"})
        self.assertEqual(classify({"tags": [{"name": "The Dialogues"}]})["label"], "Research dialogue")
        self.assertIsNone(classify({"tags": [{"slug": "other"}, {"slug": "art-history"}]}))

    def test_fetch_follows_live_version_and_ignores_other_origins(self):
        class Fetcher:
            def get(self, url, limit):
                self.call = (url, limit)
                return source().encode()

        f = Fetcher()
        classify = fetch_publication_classifier(f, '''
            <script src="https://example.test/assets/built/publication-kinds.min.js"></script>
            <script src="/assets/built/publication-kinds.min.js?v=active123"></script>
        ''')
        self.assertEqual(f.call, ("https://www.museumofone.art/assets/built/publication-kinds.min.js?v=active123", 131072))
        self.assertEqual(classify({"slug": "a-dialogue"})["kind"], "dialogue")

    def test_invalid_or_ambiguous_contract_fails(self):
        with self.assertRaisesRegex(ValueError, "palette"):
            classifier_from_asset(source({"dialogue": {"label": "Research dialogue", "palette": "red"}}))
        with self.assertRaisesRegex(ValueError, "unique"):
            fetch_publication_classifier(None, '''
                <script src="/assets/built/publication-kinds.min.js?v=one"></script>
                <script src="/assets/built/publication-kinds.min.js?v=two"></script>
            ''')
        with self.assertRaisesRegex(ValueError, "declaration"):
            classifier_from_asset("window.fake = true")
