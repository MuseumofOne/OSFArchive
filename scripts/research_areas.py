"""Research routes for the catalogue. Membership is editorial and may overlap.

The area cards and programme lists on www.museumofone.art/research-programmes/
and its four destinations are theme content, absent from Ghost's captured bodies.
Keep their reviewed order here. A related pathway is not a current programme.
"""

from collections import defaultdict
from html.parser import HTMLParser
from urllib.parse import urljoin, urlsplit

from publication_arrangement import METHODOLOGY, THEORY


_AESTHETICS = "research-aesthetics-critical-inquiry"
_INVESTIGATIONS = "institutional-archival-investigations"
_METHODS = "research-methods-instruments"
_MEMORY = "research-cultural-memory-translation"

# Reviewed against the public area cards, programme register and four area pages.
_AREAS = (
    (_AESTHETICS, "Aesthetics & Critical Inquiry", "Reading closely",
     "Art, experience and the language of criticism.", "aesthetics-plate",
     ("research-aesthetics-experience", "research-critical-language",
      "research-chinese-art-historiography", "paul-gladston"),
     ("research-intellectual-history",)),
    (_INVESTIGATIONS, "Institutional & Archival Investigations", "Following the record",
     "Sources, relationships and the making of historical claims.", "investigations-plate",
     ("reiko-tomii",), ("relational-archival-investigation",)),
    (_METHODS, "Methods & Research Instruments", "Making inquiry visible",
     "Protocols that make research inspectable and revisable.", "methods-plate",
     ("oindrilla-maity-surai", "research-methods"), ()),
    (_MEMORY, "Cultural Memory & Translation", "Across languages and time",
     "Witnessing, translation and the lives of cultural memory.", "memory",
     ("sudanese-art-and-aesthetics",),
     ("research-witness-material-memory", "arabic-translation-threads-of-sand")),
)
_PROGRAMME_AREA = {p: area for area, *_, current, related in _AREAS for p in current + related}

# The theme supplies these reading links independently of each Ghost page body.
_READ_NOW = {
    _AESTHETICS: ("dong-yeon-koh", "after-the-interpretation-changes"),
    _MEMORY: ("publication-threads-of-sand",),
}
_GHOST_ROUTES = {
    "area-aesthetics": _AESTHETICS,
    "area-investigations": _INVESTIGATIONS,
    "area-methods": _METHODS,
    "area-memory": _MEMORY,
    "strand-korean-art": _INVESTIGATIONS,
    "strand-japanese-performance": _INVESTIGATIONS,
    "strand-arts-participation": _INVESTIGATIONS,
}

# Exact subject terms only. The general Ghost tag "Doctrine, Foundational Essays
# & Investigations" is not evidence of an institutional investigation.
_SUBJECTS = {
    _AESTHETICS: {"aesthetics", "art criticism", "critical language", "aesthetic theory",
                  "art criticism & reflective field essays", "theory & treatises",
                  "chinese aesthetics", "classical chinese aesthetics",
                  "chinese art historiography"},
    _INVESTIGATIONS: {"art archives", "documentary evidence", "source criticism",
                      "chinese art & documentary evidence", "korean art & archival evidence",
                      "museum cataloguing", "institutional critique", "historical evidence",
                      "relational archival investigation", "institutional investigations"},
    _METHODS: {"methodology", "research methodology", "research methods",
               "diagnostic indices", "diagnostic instruments", "relational archival investigation"},
    _MEMORY: {"canon of witnesses", "cultural memory", "historical memory", "translation",
              "sudanese art", "witnessing", "the dialogues", "research dialogue"},
}


def _slug(url):
    try:
        parsed = urlsplit(url)
        if parsed.hostname in ("www.museumofone.art", "museumofone.art") and parsed.scheme in ("http", "https"):
            return parsed.path.strip("/")
    except ValueError:
        pass
    return ""


class _SiteLinks(HTMLParser):
    def __init__(self, capture):
        super().__init__()
        source = capture["source"]
        self.base = source["url"]
        self.targets = set()
        self.feed(capture.get("readable_html") or source.get("html") or "")
        self.close()
        self.targets.discard(_slug(self.base))
        self.targets.discard("")

    def handle_starttag(self, tag, attrs):
        if tag == "a" and (href := dict(attrs).get("href")):
            try:
                self.targets.add(_slug(urljoin(self.base, href)))
            except ValueError:
                pass  # A malformed third-party link cannot identify a local programme.


def programme_links(capture):
    """Return only explicit links to known programme pages in the captured body."""
    return _SiteLinks(capture).targets & _PROGRAMME_AREA.keys()


def build_areas(records, programmes, captures, inventory):
    """Route each canonical catalogue path once per area without changing its collection."""
    available = {_slug(p["url"]) for p in programmes}
    links = {_slug(c["source"]["url"]): _SiteLinks(c).targets for c in captures}
    routes = defaultdict(set)
    for area, works in _READ_NOW.items():
        for slug in works:
            routes[slug].add(area)
    # This study has only the broad "Art Historiography" tag, shared by Korean RAI papers.
    routes["material-history-and-evidential-authority-in-chinese-painting"].add(_AESTHETICS)
    # An area or programme's reading list can point to a work even if that work
    # lacks the reciprocal link. Treat these as browsing links, never authorship.
    for origin, targets in links.items():
        area = _PROGRAMME_AREA.get(origin, origin)
        if area in _SUBJECTS:
            for target in targets:
                routes[target].add(area)

    by_path = defaultdict(set)

    def include(path, slug, group, subjects, pathways=()):
        targets = links.get(slug, set())
        areas = routes[slug] | (targets & _SUBJECTS.keys())
        areas.update(_PROGRAMME_AREA[p] for p in set(pathways) | targets if p in _PROGRAMME_AREA)
        terms = {term.strip().casefold() for term in subjects}
        # Honour only exposed Ghost subjects and first-party tag links.
        keys = terms | {target[4:] for target in targets if target.startswith("tag/")}
        for key in keys:
            tag = key.removeprefix("#").removeprefix("hash-")
            if tag in _GHOST_ROUTES:
                areas.add(_GHOST_ROUTES[tag])
        for area, title, *_ in _AREAS:
            if terms & (_SUBJECTS[area] | {area, title.casefold(), title.casefold().replace("&", "and")}):
                areas.add(area)
        if group == METHODOLOGY:
            areas.add(_METHODS)
        elif group == THEORY:
            areas.add(_AESTHETICS)
        by_path[path].update(areas)

    for record in records:
        include(f"items/{record['id']}.html", _slug(record.get("institutional_url", "")),
                record["collection"], record.get("subjects", []),
                [_slug(p["url"]) for p in record.get("research_programmes", [])])
    for row in inventory:
        if row["collection"]:
            include(row["edition_path"] or row["capture_path"], _slug(row["source_url"]),
                    row["collection"], row.get("subjects", []))

    # Only apply the general criticism route after both published forms have
    # contributed their sources. A linked capture never creates a second entry.
    members = defaultdict(set)
    for path, memberships in by_path.items():
        for area in memberships or {_AESTHETICS}:
            members[area].add(path)

    return [
        dict(slug=slug, title=title, kicker=kicker, description=description,
             image=f"https://www.museumofone.art/assets/images/research-doors/{plate}-800.webp",
             programmes=[p for p in current if p in available],
             related=[p for p in related if p in available], paths=sorted(members[slug]))
        for slug, title, kicker, description, plate, current, related in _AREAS
    ]
