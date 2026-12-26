"""Shared research navigation. All public routes work without JavaScript."""
from html import escape
from pathlib import PurePosixPath


CREDITS = """<details><summary>Photography credits</summary><ul><li>Library of Congress reading room · <a href="https://www.loc.gov/item/2011633411/">Carol M. Highsmith Archive, Library of Congress, Prints and Photographs Division</a> · <a href="https://www.loc.gov/item/2011633411/#rights-and-access">No known restrictions on publication</a> · Resized for web</li><li>Repository shelves at Kew · <a href="https://commons.wikimedia.org/wiki/File:Boxes_of_documents_on_repository_shelving_at_The_National_Archives.jpg">The National Archives (UK)</a> · <a href="https://creativecommons.org/licenses/by/3.0/">CC BY 3.0</a> · Resized for web</li><li>Digitising a bound volume · <a href="https://commons.wikimedia.org/wiki/File:Book_scanner_digitization_National_library_of_the_Czech_republic.jpg">Skot</a> · <a href="https://creativecommons.org/licenses/by-sa/4.0/">CC BY-SA 4.0</a> · Resized for web</li><li>Across languages and time · <a href="https://unsplash.com/photos/a-pile-of-old-letters-sitting-on-top-of-a-table-OlS6Bhba4Mk">Olha Vilkha</a> · <a href="https://unsplash.com/license">Unsplash License</a></li></ul></details>"""


def area_entrance(areas, origin=""):
    """Ghost has its own copies of the same four licensed photographs."""
    if not areas:
        return ""
    prefix = origin.rstrip("/") + "/" if origin else ""
    cards = []
    for number, area in enumerate(areas, 1):
        photo = PurePosixPath(area["image"]).name
        image = ("{{asset 'images/research-doors/" + photo + "'}}" if origin
                 else "assets/research-doors/" + photo)
        height = {"aesthetics-plate-800.webp": 594, "investigations-plate-800.webp": 536}.get(photo, 533)
        cards.append(
            f'<a class="ra-door" href="{escape(prefix + area["slug"])}.html">'
            f'<span class="ra-kicker">{number:02d}　{escape(area["kicker"])}</span>'
            f'<span class="ra-title">{escape(area["title"])}</span>'
            f'<img src="{image}" width="800" height="{height}" loading="lazy" decoding="async" alt="">'
            f'<span class="ra-desc">{escape(area["description"])}</span>'
            '<span class="ra-action">Explore area <span aria-hidden="true">→</span></span></a>'
        )
    return (
        '<section class="ra-hub" aria-label="Research areas" data-research-areas>'
        '<div class="ra-heading"><strong>Four ways into the research</strong>'
        f'<a href="{escape(prefix)}programmes.html#programme-register">Programme directory →</a></div>'
        '<nav class="ra-grid" aria-label="Browse by research area">' + "".join(cards) + '</nav>'
        '<div class="ra-foot"><span>Photographs introduce the fields. Each record identifies its own evidence.</span>'
        + CREDITS + '</div></section>'
    )

def area_index(areas, inventory):
    """Use catalogue identities for counting, with backlinks on both representations."""
    index = {}
    for area in areas:
        for path in area["paths"]:
            index.setdefault(path, []).append(area)
    for entry in inventory:
        if entry.get("edition_path") in index:
            index[entry["capture_path"]] = index[entry["edition_path"]]
    return index


def breadcrumbs(areas, prefix="../"):
    links = "".join(f'<a href="{prefix}{escape(a["slug"])}.html">{escape(a["title"])}</a>' for a in areas)
    return f'<nav class="ra-trail" aria-label="Research areas"><a href="{prefix}programmes.html">Research areas</a>{links}</nav>'


def programme_register(areas, directory):
    """Keep the current programmes distinct from further archive pathways."""
    current = sum(len(a["programmes"]) for a in areas)
    related = sum(len(a["related"]) for a in areas)
    result = (f'<section class="ra-register" id="programme-register"><h2>Programme directory</h2>'
              f'<p>{current} current programmes · {related} related pathways in the archive</p>')
    for area in areas:
        result += f'<h3><a href="{escape(area["slug"])}.html">{escape(area["title"])}</a></h3>'
        result += programme_list(area, directory, "")
    return result + "</section>"


def programme_list(area, directory, prefix="programmes.html"):
    sections = []
    for field, label in (("programmes", "Current programmes"), ("related", "Related pathways")):
        if not area[field]:
            continue
        links = "".join(f'<li><a href="{prefix}#{escape(slug)}">{escape(directory[slug]["title"])}</a></li>'
                        for slug in area[field])
        sections.append(f'<div><strong>{label}</strong><ul>{links}</ul></div>')
    return '<div class="ra-strands">' + "".join(sections) + '</div>'


def build_area_pages(areas, directory, records, website_cards, groups, write, layout, origin):
    catalogue = {f'items/{r["id"]}.html': r for r in records}
    catalogue.update((r["capture_path"], r) for r in website_cards)
    if set(catalogue) != {p for area in areas for p in area["paths"]}:
        raise ValueError("Research area coverage differs from the catalogue")
    pages = []
    for number, area in enumerate(areas, 1):
        slug = area["slug"]
        page = slug + ".html"
        original = f'https://www.museumofone.art/{slug}/'
        title = escape(area["title"])
        count = len(area["paths"])
        content = (
            '<article class="ra-area"><header class="ra-lead">'
            f'<a href="programmes.html">← All research areas</a><p>{number:02d}　{escape(area["kicker"])}</p>'
            f'<h1>{title}</h1><p>{escape(area["description"])}</p>'
            f'<a href="{original}">Visit this area on Museum of One ↗</a></header>'
            + programme_list(area, directory)
            + f'<div class="ra-scope"><h2>{count} catalogue {"record" if count == 1 else "records"}</h2>'
            f'<a href="catalogue.html?area={slug}">Filter these records →</a></div>'
            '<p>Works can appear in several areas. Each work is listed once here, with linked editions kept together.</p>'
        )
        items = []
        for group in groups:
            paths = [p for p in area["paths"] if catalogue[p]["collection"] == group]
            if not paths:
                continue
            content += f'<h3>{escape(group)} <span>· {len(paths)}</span></h3><ol class="ra-list">'
            for path in sorted(paths, key=lambda p: catalogue[p].get("date") or "", reverse=True):
                record = catalogue[path]
                label = "Deposited edition" if path.startswith("items/") else "Website record"
                year = (record.get("date") or "")[:4]
                details = " · ".join(filter(None, [year, label]))
                content += (f'<li><a class="ra-record" href="{escape(path)}"><span>{escape(record["title"])}</span>'
                            f'<small>{escape(details)}</small></a></li>')
                items.append({"@type": "ListItem", "position": len(items) + 1,
                              "url": origin + "/" + path, "name": record["title"]})
            content += '</ol>'
        if len(items) != count or len(set(area["paths"])) != count:
            raise ValueError(f"Invalid record total for {slug}")
        content += breadcrumbs([a for a in areas if a != area], "") + '</article>'
        graph = {"@context": "https://schema.org", "@type": "CollectionPage", "name": area["title"],
                 "url": origin + "/" + page, "description": area["description"], "inLanguage": "en",
                 "isPartOf": {"@id": origin + "/#website"}, "isBasedOn": original,
                 "mainEntity": {"@type": "ItemList", "numberOfItems": count, "itemListElement": items}}
        write(page, layout(area["title"], area["description"], content, page, active="programmes", schema=graph))
        pages.append(page)
    return pages
