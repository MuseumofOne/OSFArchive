"""Read the ordered classification rules shipped by the active public Ghost theme."""

from html.parser import HTMLParser
import json
import re
from urllib.parse import urljoin, urlsplit

SITE = "https://www.museumofone.art/"
ASSET = "/assets/built/publication-kinds.min.js"
PALETTES = {"rosewood", "olive", "amber"}
IDENTIFIER = re.compile(r"[a-z0-9][a-z0-9-]*\Z")
DECLARATION = re.compile(r"^\s*const\s*\{\s*types\s*,\s*rules\s*\}\s*=\s*", re.MULTILINE)


class ClassificationAsset(HTMLParser):
    def __init__(self):
        super().__init__()
        self.urls = set()

    def handle_starttag(self, tag, attrs):
        source = dict(attrs).get("src") if tag == "script" else None
        if not source:
            return
        try:
            url = urljoin(SITE, source)
            parsed = urlsplit(url)
        except ValueError:
            return
        if (parsed.scheme == "https" and parsed.netloc == urlsplit(SITE).netloc
                and parsed.path == ASSET and not parsed.fragment
                and (not parsed.query or re.fullmatch(r"v=[A-Za-z0-9_-]{1,100}", parsed.query))):
            self.urls.add(url)


def classifier_from_asset(source):
    """Decode the generated JSON declaration as data, without executing JavaScript."""
    matches = list(DECLARATION.finditer(source))
    if len(matches) != 1:
        raise ValueError("Ghost publication taxonomy declaration is absent or ambiguous")
    data, end = json.JSONDecoder().raw_decode(source, matches[0].end())
    if not source[end:].lstrip().startswith(";") or not isinstance(data, dict):
        raise ValueError("Ghost publication taxonomy is not a JSON declaration")
    types, rules = data.get("types"), data.get("rules")
    if not isinstance(types, dict) or not types or not isinstance(rules, list) or not rules:
        raise ValueError("Ghost publication taxonomy is incomplete")

    categories = {}
    for kind, entry in types.items():
        if not IDENTIFIER.fullmatch(kind) or not isinstance(entry, dict):
            raise ValueError("Ghost publication type is invalid")
        palette, label = entry.get("palette"), entry.get("label")
        if (not isinstance(palette, str) or palette not in PALETTES
                or not isinstance(label, str) or not 1 <= len(label) <= 120
                or label.strip() != label or not label.isprintable()):
            raise ValueError("Ghost publication label or palette is invalid")
        categories[kind] = {"kind": kind, "label": label, "palette": palette}

    for rule in rules:
        if not isinstance(rule, dict) or not isinstance(rule.get("kind"), str) or rule["kind"] not in categories:
            raise ValueError("Ghost publication rule is invalid")
        criteria = set(rule) - {"kind"}
        if criteria in ({"slug"}, {"primaryTag"}):
            value = rule[next(iter(criteria))]
            if isinstance(value, str) and IDENTIFIER.fullmatch(value):
                continue
        if criteria == {"tags"}:
            tags = rule["tags"]
            if isinstance(tags, dict) and tags and all(
                IDENTIFIER.fullmatch(slug) and isinstance(name, str) and name
                for slug, name in tags.items()
            ):
                continue
        raise ValueError("Ghost publication rule has an unsupported selector")

    def classify(record):
        tags = record.get("tags") or []
        primary = record.get("primary_tag") or (tags[0] if tags else {})
        for rule in rules:
            if "slug" in rule:
                matches = record.get("slug") == rule["slug"]
            elif "primaryTag" in rule:
                matches = primary.get("slug") == rule["primaryTag"]
            else:
                selectors = rule["tags"]
                matches = any(tag.get("slug") in selectors or tag.get("name") in selectors.values() for tag in tags)
            if matches:
                return categories[rule["kind"]].copy()
        return None

    return classify


def fetch_publication_classifier(fetcher, homepage_html=None):
    """Follow the active homepage's versioned, same-origin classifier asset."""
    parser = ClassificationAsset()
    parser.feed(homepage_html if homepage_html is not None else fetcher.get(SITE).decode("utf-8"))
    if len(parser.urls) != 1:
        raise ValueError("Ghost homepage has no unique publication taxonomy asset")
    payload = fetcher.get(next(iter(parser.urls)), limit=131072).decode("utf-8")
    return classifier_from_asset(payload)
