"""Preserve public website navigation alongside, but outside, the source revision.

Only retain ordered identifiers of already eligible Ghost records. Rendered HTML,
query strings, unlisted links and internal Ghost tags never enter this projection.
"""
from html import escape
from html.parser import HTMLParser
from urllib.parse import urljoin, urlsplit

SITE = "https://www.museumofone.art/"
PROGRAMMES = "research-programmes"
PUBLICATIONS = "publications"
PAPERS = "research-working-papers"
CHINESE = "chinese-art-documentary-evidence"
BILINGUAL_PAPERS = "Research papers 研究论文"
HUBS = ("research-aesthetics-critical-inquiry", "institutional-archival-investigations",
        "research-methods-instruments", "research-cultural-memory-translation")
SECTIONS = {
    CHINESE: (BILINGUAL_PAPERS,),
    PROGRAMMES: ("Explore the programmes",),
    PUBLICATIONS: ("Publication records", "Translations in progress", "Publication texts and records",
                   "Foundational and Theoretical Essays", "Reference and Collections", "Volume Records"),
    PAPERS: ("Numbered working papers", "Chinese and Korean art histories", "RAI methodology and supplements"),
    **{slug: ("Programmes in this area",) for slug in HUBS},
}


def site_key(link):
    try:
        url = urlsplit(urljoin(SITE, link))
        if url.scheme == "https" and url.hostname in ("www.museumofone.art", "museumofone.art"):
            return url.path.strip("/")
    except ValueError:
        pass
    return ""


class WebsiteList(HTMLParser):
    def __init__(self, slug, eligible):
        super().__init__()
        self.slug = slug
        self.eligible = eligible
        self.group = self.heading = None
        self.in_title = False
        self.sections = {}

    def handle_starttag(self, tag, attrs):
        if tag == "h2":
            self.heading = []
        if tag == "h3":
            self.in_title = True
        if tag != "a" or not self.group:
            return
        link = dict(attrs).get("href")
        if not link or link.startswith("#"):
            return
        if (self.slug in HUBS or self.slug in (PROGRAMMES, CHINESE) or self.group == "Publication records") and not self.in_title:
            return
        key = site_key(link)
        if key == "art-critic-reflective-field-essays" and self.group == "Reference and Collections":
            # This website directory is a route, not an eligible Ghost work.
            self.sections.setdefault(self.group, []).append(key)
            return
        if key not in self.eligible or key == self.slug:
            return
        if self.slug == PAPERS and (key.startswith("research-") or key in (
                "reiko-tomii", "relational-archival-investigation", "doctrine",
                "institutional-archival-investigations", "publications")):
            return
        entries = self.sections.setdefault(self.group, [])
        if key not in entries:
            entries.append(key)

    def handle_data(self, value):
        if self.heading is not None:
            self.heading.append(value)

    def handle_endtag(self, tag):
        if tag == "h2" and self.heading is not None:
            name = " ".join("".join(self.heading).split())
            self.group = name if name in SECTIONS[self.slug] else None
            self.heading = None
        if tag == "h3":
            self.in_title = False


def capture_navigation(captures, fetch, fetch_error=OSError):
    eligible = {site_key(c["source"]["url"]): c for c in captures}
    for slug in SECTIONS:
        if slug not in eligible:
            continue
        parser = WebsiteList(slug, eligible)
        try:
            parser.feed(fetch(SITE + slug + "/").decode("utf-8"))
            parser.close()
        except (fetch_error, UnicodeError, ValueError):
            continue  # Keep the local, reviewed directory on a temporary outage.
        if parser.sections:
            eligible[slug]["website_navigation"] = parser.sections


# The reviewed order is also available offline before the first navigation capture.
REVIEWED = {'research-programmes': {'Explore the programmes': ['research-aesthetics-experience',
                                                    'research-critical-language',
                                                    'research-chinese-art-historiography',
                                                    'oindrilla-maity-surai',
                                                    'paul-gladston',
                                                    'research-methods',
                                                    'reiko-tomii',
                                                    'sudanese-art-and-aesthetics']},
 'publications': {'Publication records': ['after-the-interpretation-changes',
                                          'answerability',
                                          'publication-essays-from-field',
                                          'publication-canon-of-witnesses',
                                          'publication-threads-of-sand',
                                          'publication-foundational-essays',
                                          'publication-moral-evidence-of-space',
                                          'aesthetic-testimony-and-the-interpretation-of-muqis-eight-views-in-chinese-accounts-of-kawabata-yasunari',
                                          'pictorial-continuity-and-the-limits-of-documentary-reconstruction-in-chinese-landscape-painting-the-eight-views-of-xiaoxiang',
                                          'material-history-and-evidential-authority-in-chinese-painting',
                                          'when-interpretation-becomes-authority',
                                          'titles-dates-and-reconstructed-works',
                                          'when-documentation-becomes-the-work',
                                          'rai-extended-case-studies',
                                          'rai-documentary-supplement',
                                          'rai-identity-chronology-korean-experimental-art'],
                  'Translations in progress': ['arabic-translation-threads-of-sand'],
                  'Publication texts and records': ['research-working-papers',
                                                    'answerability',
                                                    'after-the-interpretation-changes'],
                  'Foundational and Theoretical Essays': ['absential-aesthetics-theory-on-ghosts-absence-and-the-afterlife-of-art',
                                                          'art-as-truth-a-treatise',
                                                          'finished-message-transfer-theory-mtt-a-treatise-on-the-reversal-of-meaning-the-displacement-of-intent-and-the-object-as-conduit',
                                                          'post-interpretive-criticism-a-philosophical-departure-from-post-criticism',
                                                          'the-afterlife-of-the-work-viewer-as-evidence-in-post-interpretive-criticism',
                                                          'the-first-break-since-postmodernism-the-rise-of-post-interpretive-criticism',
                                                          'language-as-custody-writing-without-harm-in-post-interpretive-criticism'],
                  'Reference and Collections': ['the-living-lexicon',
                                                'analytical-diagnostic-tools',
                                                'art-critic-reflective-field-essays'],
                  'Volume Records': ['post-interpretive-criticism-volume-i-foundational-essays',
                                     'post-interpretive-criticism-volume-ii-essays-from-the-field',
                                     'publication-canon-of-witnesses']},
 'research-working-papers': {'Numbered working papers': ['answerability', 'after-the-interpretation-changes'],
                             'Chinese and Korean art histories': ['material-history-and-evidential-authority-in-chinese-painting',
                                                                  'when-documentation-becomes-the-work',
                                                                  'titles-dates-and-reconstructed-works'],
                             'RAI methodology and supplements': ['rai-identity-chronology-korean-experimental-art',
                                                                 'rai-documentary-supplement',
                                                                 'rai-extended-case-studies']},
 'research-aesthetics-critical-inquiry': {'Programmes in this area': ['research-aesthetics-experience',
                                                                      'research-critical-language',
                                                                      'research-chinese-art-historiography',
                                                                      'paul-gladston']},
 'institutional-archival-investigations': {'Programmes in this area': ['reiko-tomii']},
 'research-methods-instruments': {'Programmes in this area': ['oindrilla-maity-surai', 'research-methods']},
 'research-cultural-memory-translation': {'Programmes in this area': ['sudanese-art-and-aesthetics']}}


def guide_navigation(capture, by_slug):
    """Keep additions from the theme outside the preserved Ghost content."""
    if site_key(capture["source"]["url"]) != CHINESE:
        return ""
    slugs = capture.get("website_navigation", {}).get(BILINGUAL_PAPERS)
    if not slugs:
        slugs = [key for key in REVIEWED[PUBLICATIONS]["Publication records"]
                 if key.startswith(("aesthetic-testimony-", "pictorial-continuity-", "material-history-"))]
        slugs += [key for key, row in by_slug.items()
                  if key not in slugs and row.get("collection")
                  and "Chinese Art & Documentary Evidence" in row.get("subjects", ())]
    links = [(by_slug[key]["title"], "../" + by_slug[key]["capture_path"])
             for key in dict.fromkeys(slugs) if key in by_slug and key != CHINESE]
    block = list_section(BILINGUAL_PAPERS, links, "research-papers")
    return block.replace("研究论文</h2>", '<span lang="zh-Hans">研究论文</span></h2>', 1)


def sections_for(captures, slug):
    capture = next((c for c in captures if site_key(c["source"]["url"]) == slug), {})
    order = capture.get("website_navigation") or REVIEWED.get(slug, {})
    return {label: order[label] for label in SECTIONS[slug] if label in order}


def list_section(title, links, anchor=""):
    if not links:
        return ""
    key = f' id="{escape(anchor)}"' if anchor else ""
    items = "".join(f'<li><a href="{escape(path)}">{escape(label)}</a></li>' for label, path in links)
    return f'<section class="ra-links-list"{key}><h2>{escape(title)}</h2><ul>{items}</ul></section>'


def web_map(inventory):
    return {site_key(row["source_url"]): row for row in inventory}


def entry(key, web):
    row = web[key]
    path = {PAPERS: "research-working-papers.html", "the-dialogues": "dialogues.html",
            PROGRAMMES: "programmes.html", PUBLICATIONS: "publications.html"}.get(key)
    return row["title"], path or row["edition_path"] or row["capture_path"]


def research_index(directory, areas, web, captures):
    order = sections_for(captures, PROGRAMMES).get("Explore the programmes", [])
    current = [key for a in areas for key in a["programmes"]]
    keys = list(dict.fromkeys(order or current))
    entries = [(directory[key]["title"], "#" + key) if key in directory else entry(key, web)
               for key in keys if key in directory or key in web]
    parts = [list_section("Explore the programmes", entries, "programme-index")]
    for title, keys in (
        ("One method. Three papers.", ("relational-archival-investigation", "rai-identity-chronology-korean-experimental-art",
                                      "rai-documentary-supplement", "rai-extended-case-studies")),
        ("Research infrastructure", ("research-infrastructure", "research-methods-instruments",
                                     "institutional-archival-investigations", "publications",
                                     "the-journal-of-post-interpretive-criticism", "the-dialogues")),
        ("Korean experimental art · 한국 실험미술", ("when-documentation-becomes-the-work",
                                           "titles-dates-and-reconstructed-works", "relational-archival-investigation")),
        ("Postwar Japanese art · 戦後日本美術", ("answerability", "reiko-tomii", "tomoki-akimaru")),
    ):
        if title.startswith("Korean") and web:
            parts.append('<h2>Korean art history and postwar Japanese art</h2>')
        links = [(web[k]["title"], k + ".html") if k in HUBS else entry(k, web) for k in keys if k in web]
        parts.append(list_section(title, links))
    related = [(directory[k]["title"], "#" + k) for k in directory if k not in keys]
    parts.append(list_section("Related archive pathways", related))
    return "".join(parts)


FIELDTAGS = (
    ("Doctrine & Foundational Essays", "Doctrine, Foundational Essays & Investigations", "doctrine-foundational-essays-investigations"),
    ("Art Criticism & Reflective Field Essays", "Art Criticism & Reflective Field Essays", "art-criticism-reflective-field-essays"),
    ("Canon of Witnesses", "Canon of Witnesses", "canon-of-witnesses"),
    ("Phenomenology", "Phenomenology", "04-phenomenology"),
)


def field_pages(captures, web, write, layout, pagehead):
    paths, links = [], []
    posts = [c["source"] for c in captures if c["source"]["kind"] == "post"]
    posts.sort(key=lambda r: r.get("published_at") or "", reverse=True)
    for title, subject, slug in FIELDTAGS:
        path = "tag-" + slug + ".html"
        records = [entry(site_key(r["url"]), web) for r in posts
                   if subject in r["subjects"] and site_key(r["url"]) in web]
        if records:
            body = pagehead("Explore the work", title, "In website order, most recent first.")
            body += list_section(f"{len(records)} website posts", records)
            body += f'<p><a href="{SITE}tag/{slug}/">Visit this section on Museum of One ↗</a></p>'
            write(path, layout(title, "Published work in " + title + " from Museum of One.", body, path))
            paths.append(path)
        links.append((title, path if records else SITE + "tag/" + slug + "/"))
    links.extend([("The Dialogues", "dialogues.html"), ("Digital Archive Library", "catalogue.html")])
    journal = "the-journal-of-post-interpretive-criticism"
    links.append(("The Journal of Post-Interpretive Criticism",
                  web[journal]["capture_path"] if journal in web else SITE + journal + "/"))
    return paths, list_section("Explore the work", links, "explore-the-work")


def publication_pages(captures, web, write, layout, pagehead):
    paths = []
    for key, title in ((PUBLICATIONS, "Publications"), (PAPERS, "Museum of One Research Working Papers")):
        path = key + ".html"
        desc = ("Publication records, translations, theoretical essays, reference works and volumes."
                if key == PUBLICATIONS else "Numbered working papers, art histories and methodology supplements.")
        body = pagehead("Museum of One", title, desc)
        body += '<nav class="ra-trail" aria-label="Publication resources">'
        if key in web:
            body += f'<a href="{web[key]["capture_path"]}">Archived page</a>'
        body += f'<a href="{SITE}{key}/">Read original ↗</a><a href="catalogue.html">Full catalogue</a></nav>'
        for group, slugs in sections_for(captures, key).items():
            links = [entry(k, web) for k in slugs if k in web]
            if group == "Reference and Collections" and "art-critic-reflective-field-essays" in slugs:
                links.append(("Art Criticism & Reflective Essays", SITE + "art-critic-reflective-field-essays/"))
            body += list_section(group, links, "publications-catalogue" if group == "Publication records" else "")
        if key not in web:
            body += '<p>The online directory is available on Museum of One. Browse the deposited editions in the catalogue.</p>'
        write(path, layout(title, desc, body, path, active="publications"))
        paths.append(path)
    return paths
