"""Named reading lists on the website's four research hubs, before the programmes."""

from html.parser import HTMLParser
from urllib.parse import urljoin, urlsplit

from research_areas import _slug


_SITE = "https://www.museumofone.art/"
# The theme contributes lists that Ghost's public content API omits. Use the
# reviewed website order for those lists and when building without a Ghost mirror.
_REVIEWED = {
    "research-aesthetics-critical-inquiry": (
        ("Read now", (
            ("The Conversation: Dong-Yeon Koh × Dorian Vale", "dong-yeon-koh"),
            ("After the Interpretation Changes: Correction, Completion, and the Circulation of Museum Titles",
             "after-the-interpretation-changes"),
        )),
    ),
    "institutional-archival-investigations": (
        ("Published applications in Korean experimental art", (
            ("Relational Archival Investigation programme", "relational-archival-investigation"),
            ("Titles, Dates, and Reconstructed Works: Four Documentary Histories of Korean Experimental Art",
             "titles-dates-and-reconstructed-works"),
            ("When Documentation Becomes the Work: Photographs, Reperformance, and the Archival Lives of Korean Experimental Art",
             "when-documentation-becomes-the-work"),
            ("Post-Interpretive Criticism", "doctrine"),
        )),
        ("Chinese Art & Documentary Evidence · 中国艺术与文献证据", (
            ("Pictorial Continuity and the Limits of Documentary Reconstruction in Chinese Landscape Painting: The Eight Views of Xiaoxiang",
             "pictorial-continuity-and-the-limits-of-documentary-reconstruction-in-chinese-landscape-painting-the-eight-views-of-xiaoxiang"),
            ("Aesthetic Testimony and the Interpretation of Muqi’s Eight Views in Chinese Accounts of Kawabata Yasunari",
             "aesthetic-testimony-and-the-interpretation-of-muqis-eight-views-in-chinese-accounts-of-kawabata-yasunari"),
            ("Material History and Evidential Authority in Chinese Painting: A Methodology of Critical Reassessment",
             "material-history-and-evidential-authority-in-chinese-painting"),
        )),
        ("Research strands", (
            ("Korean Art & Archival Evidence", "institutional-archival-investigations/#korean-art-studies"),
            ("Japanese Art & Performance Records", "institutional-archival-investigations/#japanese-performance-records"),
            ("Arts Participation & Institutional Evidence", "institutional-archival-investigations/#arts-participation-records"),
        )),
        ("Published research: Korean art", (
            ("Relational Archival Investigation: Identity, Chronology, and Historical Judgment in Korean Experimental Art",
             "rai-identity-chronology-korean-experimental-art"),
            ("Documentary Evidence and Source Comparisons: Supplement 1 to Relational Archival Investigation",
             "rai-documentary-supplement"),
            ("Extended Case Studies and Methodological Demonstrations: Supplement 2 to Relational Archival Investigation",
             "rai-extended-case-studies"),
        )),
        ("Study records", ()),
    ),
    "research-methods-instruments": (
        ("Methods and published reading", (
            ("Relational Archival Investigation (RAI)", "relational-archival-investigation"),
            ("main paper", "rai-identity-chronology-korean-experimental-art"),
            ("documentary supplement", "rai-documentary-supplement"),
            ("extended case studies", "rai-extended-case-studies"),
            ("Phenomenological Methods and Diagnostic Reading", "research-methods"),
            ("Diagnostics Without Possession",
             "diagnostics-without-possession-an-operational-manual-for-post-interpretive-criticism-operational-reference-for-inter-rater-reliability"),
            ("programme’s published sequence", "research-methods/#outputs-and-developments"),
            ("Curatorial Context and Interpretation", "oindrilla-maity-surai"),
        )),
        ("Research tools and workspaces", (
            ("tools directory", "analytical-diagnostic-tools"),
            ("Phenomenological Indices", "phenomenological-indices-analysis"),
            ("Linguistic Diagnostics", "linguistic-diagnostics-analysis"),
            ("Theory Prism", "theory-prism"),
            ("Encounter Differential", "encounter-differential"),
            ("Curatorial Space",
             "experimental-curatorial-space-phenomenological-aesthetics-experience-environment-simulator"),
            ("Adjacency Mapper", "the-adjacency-contamination-mapper"),
            ("Spatiotemporal Comparison", "spatiotemporal-comparison"),
            ("Observatory · Curatorial/Museum Research", "post-interpretive-curatorial-museum-research"),
            ("Observatory research documentation", "research-curatorial-museum-research"),
            ("Encounter Differential research documentation", "research-encounter-differential"),
            ("Research Infrastructure", "research-infrastructure"),
        )),
    ),
    "research-cultural-memory-translation": (
        ("Read now", (
            ("Threads of Sand, Scar & Scripture", "publication-threads-of-sand"),
            ("Arabic translation record", "arabic-translation-threads-of-sand"),
        )),
        ("Texts in conversation", (
            ("Read the dialogues ↗", "the-dialogues"),
        )),
    ),
}

_NOTES = {
    "Research strands": "Japanese Art & Performance Records and Arts Participation & Institutional Evidence "
                        "have no publicly released study records.",
    "Study records": "Study overviews will appear here as they are cleared for public release. "
                     "Existing research remains available through the programme directory.",
}


class _BodySections(HTMLParser):
    """Keep headings and first-party reading links in document order."""

    def __init__(self, slug):
        super().__init__()
        self.url = _SITE + slug + "/"
        self.sections = []
        self.collecting = None
        self.done = False

    def handle_starttag(self, tag, attrs):
        if self.done or self.collecting or tag not in ("h2", "a"):
            return
        self.collecting = tag
        self.text = []
        self.href = dict(attrs).get("href")

    def handle_data(self, text):
        if self.collecting:
            self.text.append(text)

    def handle_endtag(self, tag):
        if tag != self.collecting:
            return
        self.collecting = None
        label = " ".join("".join(self.text).split())
        if not label:
            return
        if tag == "h2":
            if label == "Programmes in this area":
                self.done = True
            else:
                self.sections.append((label, []))
        elif self.sections and self.href:
            try:
                url = urljoin(self.url, self.href)
                slug = _slug(url)
                fragment = urlsplit(url).fragment
            except ValueError:
                return
            if not slug or "/" in slug or slug == _slug(self.url):
                return
            target = slug + ("/#" + fragment if fragment else "")
            links = self.sections[-1][1]
            if not any(key == target for _, key in links):
                links.append((label, target))


# Mirror the order on the rendered Investigations page, where the newest
# published study moves its strand first. These are public Ghost tag labels.
_STRANDS = {
    "Chinese Art & Documentary Evidence": ("Chinese Art & Documentary Evidence · 中国艺术与文献证据",
                                           "chinese-art-documentary-evidence"),
    "Korean Art & Archival Evidence": ("Published applications in Korean experimental art", "korean-art-studies"),
    "Japanese Art & Performance Records": ("Japanese Art & Performance Records", "japanese-performance-records"),
    "Arts Participation & Institutional Evidence": ("Arts Participation & Institutional Evidence",
                                                    "arts-participation-records"),
}


def _investigations(sections, captures):
    posts = [c["source"] for c in captures if c["source"].get("kind") == "post"]
    posts.sort(key=lambda row: row.get("published_at") or "", reverse=True)
    existing = dict(sections)
    groups, strands, anchors = [], [], {}
    by_date = []
    for subject, (title, anchor) in _STRANDS.items():
        rows = [row for row in posts if subject in (row.get("subjects") or [])]
        by_date.append(((rows[0].get("published_at") or "") if rows else "", subject, rows))
    if not any(rows for _, _, rows in by_date):
        return sections, {}
    for _, subject, rows in sorted(by_date, key=lambda value: value[0], reverse=True):
        title, anchor = _STRANDS[subject]
        links = existing.get(title, ())
        if rows:
            selected = [(row["title"], _slug(row["url"])) for row in rows]
            # Preserve links to the subject guide, programme and doctrine.
            slugs = {key for _, key in selected}
            before, after = [], []
            found = False
            for label, key in links:
                if key in slugs:
                    found = True
                else:
                    (after if found else before).append((label, key))
            links = before + selected + after
        if links:
            groups.append((title, links))
            anchors[title] = anchor
            strands.append((subject, "#" + anchor))
        else:
            strands.append((subject, "institutional-archival-investigations/#" + anchor))
    reserved = {title for title, _ in _STRANDS.values()}
    remainder = [(title, strands if title == "Research strands" else links)
                 for title, links in sections if title not in reserved]
    return groups + remainder, anchors


def website_sections(area, inventory, captures):
    """Resolve website reading lists to the archive without changing catalogue membership."""
    slug = area["slug"] if isinstance(area, dict) else area
    reviewed = _REVIEWED.get(slug, ())
    source = next((c for c in captures if _slug(c["source"]["url"]) == slug), {})
    parser = _BodySections(slug)
    parser.feed(source.get("readable_html") or source.get("source", {}).get("html") or "")
    parser.close()
    # These two hubs use Ghost-authored sections before any theme sections.
    sections = parser.sections or list(reviewed)
    if parser.sections:
        supplied = {title for title, _ in sections}
        for title, links in reviewed:
            if title in {"Read now", "Texts in conversation", "Research strands",
                         "Published research: Korean art", "Study records"} and title not in supplied:
                sections.append((title, links))

    anchors = {}
    if slug == "institutional-archival-investigations":
        sections, anchors = _investigations(sections, captures)

    local = {_slug(row["source_url"]): row.get("edition_path") or row["capture_path"] for row in inventory}

    def resolve(key):
        if key.startswith("#"):
            return key
        if key == "the-dialogues" and key in local:
            return "dialogues.html"
        target, _, fragment = key.partition("/#")
        if target == slug or target not in local:
            return _SITE + target + "/" + ("#" + fragment if fragment else "")
        return local[target] + ("#" + fragment if fragment else "")

    result = []
    for title, links in sections:
        section = {"title": title, "links": [{"title": name, "path": resolve(key)} for name, key in links]}
        if title in anchors:
            section["anchor"] = anchors[title]
        if title in _NOTES and (title, links) in reviewed:
            section["note"] = _NOTES[title]
        result.append(section)
    return result
