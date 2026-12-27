"""Render source web records separately from the curated publication catalogue."""

from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from archive_design import asset_url
from site_directory import guide_navigation
from html import escape, unescape
from publication_presentation import kind_label
import json, shutil, re
from urllib.parse import urlsplit
from identities import entity_uri
from website_sync import digest
from website_metadata import capture_schema
from publication_arrangement import ENCOUNTER_LINKS, RAI_SERIES, canonical_key, mirror_quality
from image_dimensions import dimensions
from publication_arrangement import (BOOKS, ESSAYS, THEORY, METHODOLOGY,
                                     collection_anchor, load_publication_captures, publication_grid, publication_inventory)

# The live theme generates these anchors from specific authored headings.
# Archive readers use the preserved headings without the live theme.
PROGRAMME_OUTPUT_ALIASES = {
    "arabic-translation-threads-of-sand",
    "oindrilla-maity-surai",
    "paul-gladston",
    "reiko-tomii",
    "research-aesthetics-experience",
    "research-intellectual-history",
    "research-methods",
    "research-witness-material-memory",
    "sudanese-art-and-aesthetics",
}
PREPARATORY_STUDY_ALIASES = {"research-methods", "research-witness-material-memory"}


def capture_fragments(source, body):
    anchors = set(re.findall(r'id="([^"]+)"', body))
    fragments = {anchor: anchor for anchor in anchors}
    slug = canonical_key(source)[1].rsplit("/", 1)[-1]
    if slug in PROGRAMME_OUTPUT_ALIASES and "outputs-and-developments" in anchors:
        fragments.setdefault("programme-outputs", "outputs-and-developments")
    if slug in PREPARATORY_STUDY_ALIASES and "preparatory-curatorial-micro-study" in anchors:
        fragments.setdefault("preparatory-curatorial-study", "preparatory-curatorial-micro-study")
    return fragments


def access_asset(asset, file, out, origin, catalogue):
    """Keep original fixity in recovery; reconcile obsolete links in access JSON."""
    a = dict(asset)
    original = file.read_bytes()
    if digest(original) != a["sha256"]:
        raise ValueError("Capture asset checksum mismatch")
    retired = "museumofone." + "omeka.net"
    if (
        file.suffix.lower() not in (".json", ".txt", ".csv")
        or retired not in original.decode("utf-8", errors="replace").lower()
    ):
        target = out / a["archive_path"]
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(file, target)
        return a, 0
    changes = []

    def walk(value, context=None):
        if isinstance(value, dict):
            doi = value.get("DOI") or value.get("doi")
            title = value.get("title")
            matches = [
                r
                for r in catalogue
                if doi and r.get("doi") == doi and title == r.get("title")
            ]
            if len(matches) == 1:
                context = matches[0]["id"]
            return {k: walk(v, context) for k, v in value.items()}
        if isinstance(value, list):
            return [walk(v, context) for v in value]
        if isinstance(value, str) and retired in value.lower():
            u = urlsplit(value)
            if u.hostname != retired:
                raise ValueError("Unresolved retired reference in uploaded text")
            if u.path in ("", "/") and not u.query and not u.fragment:
                target = origin + "/"
            elif context:
                target = origin + "/items/" + str(context) + ".html"
            else:
                raise ValueError("No evidence-backed item destination")
            changes.append(target)
            return target
        return value

    try:
        if file.suffix.lower() != ".json":
            raise ValueError("Not structured citation JSON")
        updated = walk(json.loads(original))
        body = (json.dumps(updated, ensure_ascii=False, indent=2) + "\n").encode()
        if not changes or retired in body.decode().lower():
            raise ValueError("Unresolved retired reference")
    except (ValueError, TypeError):
        a.pop("archive_path", None)
        a.update(
            storage="encrypted_recovery_only",
            availability="withheld",
            reason="Original bytes retained in encrypted recovery. Public file withheld because obsolete archive references have no verified replacement.",
        )
        return a, 0
    source_hash = a["sha256"]
    source_bytes = a["bytes"]
    h = digest(body)
    path = "assets/website-captures/" + h + ".json"
    target = out / path
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(body)
    a.update(
        storage="local_access_derivative",
        archive_path=path,
        sha256=h,
        bytes=len(body),
        source_sha256=source_hash,
        source_bytes=source_bytes,
        access_derivative=True,
        reason=f"Access derivative: {len(changes)} obsolete archive links replaced using the citation’s exact DOI and title match to a curated item. Original uploaded bytes remain unchanged in encrypted recovery; source and access-copy checksums are recorded separately.",
    )
    return a, len(changes)


def capture_publication_date(capture):
    try:
        date = datetime.fromisoformat(capture["original_published_at"].replace("Z", "+00:00"))
    except (AttributeError, ValueError):
        return datetime.min.replace(tzinfo=timezone.utc)
    return date if date.tzinfo else date.replace(tzinfo=timezone.utc)


def inline_pdf_reader_pages(body, assets, origin):
    """Use verified local images in the sanitized reader, with links as fallback."""
    images = {
        asset["url"]: asset for asset in assets
        if asset["storage"] == "local_archival_file"
        and asset.get("mime_type") == "image/webp"
        and re.fullmatch(r"assets/website-captures/[a-f0-9]{64}\.webp", asset.get("archive_path", ""))
        and asset.get("pixel_dimensions")
    }
    embedded = set()

    def inline(match):
        image = images.get(unescape(match.group(1)))
        if not image:
            return match.group()
        path = image["archive_path"]
        embedded.add(path)
        size = image["pixel_dimensions"]
        return (
            f'<img loading="lazy" decoding="async" src="{escape(origin + "/" + path, quote=True)}" '
            f'width="{size["width"]}" height="{size["height"]}" alt="{escape(unescape(match.group(2)), quote=True)}">'
        )

    body = re.sub(r'<p class="capture-pdf-page-image"><a href="([^"]+)">([^<]+) — image at source</a></p>', inline, body)
    return body, embedded


KOREAN_SUMMARY_SOURCES = {
    "https://www.museumofone.art/titles-dates-and-reconstructed-works/",
    "https://www.museumofone.art/rai-identity-chronology-korean-experimental-art/",
    "https://www.museumofone.art/rai-documentary-supplement/",
    "https://www.museumofone.art/rai-extended-case-studies/",
}


# These access copies belong only to the verified published editions below.
# Never associate a future attachment or a different record with an old DOI.
_SCHOLAR_PAPERS = {
    "web-6b2ff953055d780001b92230": {
        "sha256": "1392145174140ef65a3690e9daf6d8c68117a9a31d903d7e6bf4260b40e1168e",
        "publication_date": "2026/12/27",
        "doi": "10.5281/zenodo.25685677",
        "pages": "17",
        "filename": "Aesthetic_Testimony_Final_Version.pdf",
    },
    "web-6b2ff859055d780001b92211": {
        "sha256": "98586b1fdea35a7861d35e7b431447d952f9f5e4db512cb8bdf6a40a6af4a24a",
        "publication_date": "2026/12/27",
        "doi": "10.5281/zenodo.25685691",
        "pages": "60",
        "filename": "Pictorial_Continuity_Scholar.pdf",
        "reading_sha256": "19476d7c8e72abc7c1d5422911e1e23c957c913188207e38a12c62eba05e180c",
    },
    "web-6b0f817630138f00011f640f": {
        "sha256": "730fd9ab289f8321580bd1a9a4be411119003d087b0a71c68feaad3179d4a7c3",
        "publication_date": "2026/12/02",
        "doi": "10.5281/zenodo.24735562",
        "pages": "30",
        "filename": "Material_History_Scholar.pdf",
        "reading_sha256": "5c1ef482d3e74f41c071ebbfcf01f28e5199642d456ed0d0fe20510e2653902a",
    },
    "web-69851b296aed6c000177227d": {
        "sha256": "2ec9f51dd31611c3a2fa4e15c6598472367256e5327edc631dd59274ae06e234",
        "publication_date": "2026",
        "pages": "39",
        "filename": "Quantifying_Critical_Posture_v2_Dorian_Vale.pdf",
    },
    "web-6984e7546aed6c000177226b": {
        "sha256": "cdca8346f6920bf1a529c37a21b46c7cf4ed15793564b11195f5926d1e9f0c2c",
        "publication_date": "2026",
        "doi": "10.5281/zenodo.18498483",
        "pages": "11",
        "filename": "Extending_Post_Interpretive_Criticism_v2_Dorian_Vale.pdf",
    },
    "web-69622b8199234f0001489a19": {
        "sha256": "ac51dc3ab977ac80dcf449ddf662302229e5e2d161124cee2cda9bc8a3571f3a",
        "publication_date": "2026",
        "doi": "10.5281/zenodo.18205916",
        "pages": "14",
        "filename": "Husserl_to_Dufrenne_v2_Dorian_Vale.pdf",
    },
    "web-696117a199234f0001489997": {
        "sha256": "7c9c510cbb44148902a9e94ef7d69d5b9af6b741ff3dd0f2e8a7db4595a09388",
        "publication_date": "2026/01/09",
        "doi": "10.5281/zenodo.18155622",
        "pages": "22",
        "filename": "Measuring_Proximity_v2_Dorian_Vale.pdf",
    },
    "web-6af43ce93196ad00010bd7f5": {
        "sha256": "f632ab874dc2a2fbd12d3410135f0656ed15bbc4f21204cca17ebdf0943b9aa4",
        "publication_date": "2026/11/11",
        "doi": "10.5281/zenodo.24130993",
        "pages": "9",
        "filename": "When_Interpretation_Becomes_Authority_Dialogue_v1.0.pdf",
    },
}


def dialogue_pdf_links(assets, out, origin):
    """Keep the four works distinct. Never advertise a collection as a single paper."""
    editions = {
        "9d59aac956b9e2498513a1251b88d530e120ed628a45620c65a1cc4880a0dbfe": (
            "01. Lü Peng’s response",
            None, None,
        ),
        "1c084b96c4f088b97914fd40d2e5a32f9d2d272ddd7c36d03f3e63c078eafa01": (
            "02. Dorian Vale’s reply",
            "Lu_Peng_Dialogue_02_Reading.pdf",
            "446dbfc252a2161453ec480d23924d0b6a6d653f2b913e4444288fd0d14a1622",
        ),
        "14cf20974a8eda75e45a732047863a3c5ef06442ae2b6c7b6b400f4cd3f417de": (
            "03. Lü Peng’s second response",
            "Lu_Peng_Dialogue_03_Reading.pdf",
            "d7b9e4cc7eb6f40f30fd4b1363513c370637bc9e3c69cc191f8ac72ca4085df1",
        ),
        "c168d43fa589f6fb1c83c68e363bb9a55d0cc37778023154a675f3366a7efe7b": (
            "04. Dorian Vale’s second reply",
            None, None,
        ),
    }
    paths = {a["sha256"]: a["archive_path"] for a in assets
             if a.get("sha256") in editions and a.get("archive_path")}
    links = []
    for sha, (title, filename, reading_sha) in editions.items():
        if sha not in paths:
            continue
        path = paths[sha]
        source = (out / path).read_bytes()
        if digest(source) != sha:
            raise ValueError(f"Unexpected dialogue source for {title}")
        if filename:
            data = (Path(__file__).resolve().parents[1] / "reading-copies" / filename).read_bytes()
            if len(data) >= 5_000_000 or digest(data) != reading_sha:
                raise ValueError(f"Invalid reading PDF for {title}")
            path = "website/" + filename
            (out / path).parent.mkdir(parents=True, exist_ok=True)
            (out / path).write_bytes(data)
        pdf = origin + "/" + path
        links.append(f'<link rel="item" type="application/pdf" title="{escape(title, quote=True)}" '
                     f'href="{escape(pdf, quote=True)}">\n')
    return "".join(links)


def scholar_access(rid, title, assets, out, origin):
    """Place the searchable PDF beside its HTML article without editing the capture."""
    spec = _SCHOLAR_PAPERS.get(rid)
    if not spec:
        return ""
    path = next((a["archive_path"] for a in assets if a.get("archive_path")
                 and a.get("sha256") == spec["sha256"]), None)
    if not path:
        return ""
    source = out / path
    if digest(source.read_bytes()) != spec["sha256"]:
        raise ValueError(f"Unexpected PDF for {rid}")
    if "reading_sha256" in spec:
        source = Path(__file__).resolve().parents[1] / "reading-copies" / spec["filename"]
    data = source.read_bytes()
    if len(data) >= 5_000_000 or digest(data) != spec.get("reading_sha256", spec["sha256"]):
        raise ValueError(f"Invalid Scholar PDF for {rid}")
    public_path = "website/" + spec["filename"]
    target = out / public_path
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(data)
    pdf = origin + "/" + public_path
    fields = {
        "title": title, "author": "Dorian Vale", "author_institution": "Museum of One",
        "publication_date": spec["publication_date"], "publisher": "Museum of One",
        "language": "en", "doi": spec.get("doi"), "firstpage": "1",
        "lastpage": spec["pages"], "pdf_url": pdf,
    }
    return "".join(f'<meta name="citation_{key}" content="{escape(value, quote=True)}">\n'
                   for key, value in fields.items() if value) + (
        f'<link rel="alternate" type="application/pdf" href="{escape(pdf, quote=True)}">\n'
    )


def build_website_pages(work, out, write, layout, origin, *, methodology=None, methodology_desc=None,
                        captures=None, inventory=None, carousel_sha=None):
    work = Path(work)
    out = Path(out)
    # A fresh whitelist is rebuilt each time, never leave a withdrawn readable file.
    for p in [out / "website", out / "assets/website-captures"]:
        if p.exists():
            shutil.rmtree(p)
    current = load_publication_captures(work) if captures is None else captures
    source_map = {
        p["source"]["url"]: origin + "/website/" + p["archive_id"] + ".html"
        for p in current
    }
    fragment_map = {
        p["source"]["url"]: capture_fragments(p["source"]["url"], p["readable_html"])
        for p in current
    }
    report = (
        json.loads((work / "report.json").read_text())
        if (work / "report.json").exists()
        else {"mode": "not_reconciled", "eligible_records": 0}
    )
    catalogue = json.loads(
        (Path(__file__).resolve().parents[1] / "data/catalogue.json").read_text()
    )
    e = lambda x: escape(str(x or ""), quote=True)
    paths = []
    metadata = []
    derivatives = set()
    link_changes = 0
    if isinstance(catalogue, dict):
        catalogue = catalogue["records"]
    inventory = publication_inventory(current, catalogue) if inventory is None else inventory
    by_id = {row["id"]: row for row in inventory}
    groups = (BOOKS, ESSAYS, THEORY, METHODOLOGY)
    arranged = {group: [row for row in inventory if row["collection"] == group] for group in groups}
    references = [row for row in inventory if row["collection"] is None]
    assert sum(map(len, arranged.values())) + len(references) == len(current)
    e = lambda x: escape(str(x or ""), quote=True)
    standalone = sum(bool(row['collection']) and not row['edition_path'] for row in inventory)
    linked = sum(bool(row['edition_path']) for row in inventory)
    intro = '<div class="page-head"><div class="eyebrow">Website captures</div><h1>Published website records</h1><p>Browse captured Museum of One writing, research, tools and reference pages.</p></div>'
    if carousel_sha:
        intro += '<p><a class="text-link" href="homepage-carousel.html">View the archived Museum of One homepage carousel ↗</a></p>'
    intro += (
        f'<p><strong><span data-capture-total="all">{len(current)}</span> public website captures</strong> · Last reconciliation {e(report.get("checked_at", "Not yet run"))}</p>'
        f'<p><span data-capture-total="standalone">{standalone}</span> standalone catalogue {"record" if standalone == 1 else "records"}, '
        f'<span data-capture-total="linked">{linked}</span> {"capture" if linked == 1 else "captures"} linked to deposited editions, and '
        f'<span data-capture-total="reference">{len(references)}</span> website reference {"page" if len(references) == 1 else "pages"}.</p>'
        '<p><a href="metadata/website-sync.json">Reconciliation report</a> · '
        '<a href="metadata/publication-arrangement.json">Classification inventory</a></p>'
        '<nav aria-label="Website publication collections">'
        + " · ".join(f'<a href="#{collection_anchor(group)}">{e(group)}</a>' for group in groups)
        + ' · <a href="#website-reference">Website reference pages</a></nav>'
    )
    captures_by_slug = {canonical_key(row["source_url"])[1].rsplit("/", 1)[-1]: row for row in inventory}
    for group, rows in arranged.items():
        anchor = collection_anchor(group)
        intro += f'<section class="section" id="{anchor}"><div class="section-head"><h2>{e(group)}</h2><span data-capture-count="{anchor}">{len(rows)} website {"capture" if len(rows) == 1 else "captures"}</span></div>'
        intro += publication_grid(rows) + "</section>"
    intro += (f'<section class="section" id="website-reference"><div class="section-head"><h2>Website reference pages</h2>'
              f'<span data-capture-count="website-reference">{len(references)} website {"capture" if len(references) == 1 else "captures"}</span></div>'
              '<p>Programme pages, directories and institutional information.</p>')
    intro += publication_grid(references) + "</section>"

    if methodology is not None:
        methods = arranged[METHODOLOGY]
        rai = [row for row in methods if not row["edition_path"]
               and canonical_key(row["source_url"])[1].rsplit("/", 1)[-1] in RAI_SERIES]
        papers = [row for row in methods if row not in rai and not row["edition_path"] and row["role"] != "Research tool or guide"]
        tools = [row for row in methods if row not in rai and not row["edition_path"] and row["role"] == "Research tool or guide"]
        sections = '<section class="section"><h2>Website publications and research demonstrations</h2>' + publication_grid(papers) + "</section>"
        sections += '<section class="section"><h2>Research tools and guides</h2>' + publication_grid(tools) + "</section>"
        encounter = captures_by_slug.get("research-encounter-differential")
        if encounter:
            sections += '<p><a href="' + e(encounter["capture_path"]) + '">Encounter Differential programme ↗</a></p>'
        methodology = methodology.replace('<div data-methodology-rai></div>', publication_grid(rai) if rai else '')
        write("methodology.html", layout("Methodology", methodology_desc,
              methodology.replace('<div data-methodology-website></div>', sections),
              "methodology.html", active="methodology"))
        paths.append("methodology.html")

    write("metadata/publication-arrangement.json", json.dumps({
        "website_capture_count": len(inventory),
        "deposited_edition_count": len(catalogue),
        "collections": {group: len(rows) for group, rows in arranged.items()},
        "reference_count": len(references),
        "records": inventory,
    }, ensure_ascii=False, indent=2))
    capture_titles = Counter((p['source']['title'], p['capture']['captured_at'][:10]) for p in current)
    entities = json.loads((Path(__file__).resolve().parents[1] / 'data/entities.json').read_text())
    entities_by_source = defaultdict(list)
    for entity in entities:
        for link in entity.get('web_links', []):
            entities_by_source[link['url']].append((entity, link))
    for p in current:
        r = p["source"]
        rid = p["archive_id"]
        arrangement = by_id[rid]
        page = "website/" + rid + ".html"
        url = origin + "/" + page
        assets = []
        replacements = {}
        for a in p["attachments"]:
            a = dict(a)
            path = a.get("archive_path")
            if a["storage"] == "local_archival_file":
                file = work / "public" / path
                if not file.is_file():
                    raise ValueError("Capture asset missing")
                a, count = access_asset(a, file, out, origin, catalogue)
                path = a.get("archive_path")
                if a.get("access_derivative") and path not in derivatives:
                    derivatives.add(path)
                    link_changes += count
            if path:
                if a.get("mime_type", "").startswith("image/"):
                    pixels = dimensions(str(out / path))
                    if pixels:
                        a["pixel_dimensions"] = {
                            "width": pixels[0],
                            "height": pixels[1],
                            "basis": "oriented stored image header",
                        }
                elif a["storage"] == "existing_verified_archive_file" and path.endswith(
                    ".pdf"
                ):
                    a["mime_type"] = "application/pdf"
                replacements[a["url"]] = origin + "/" + path
            assets.append(a)
        body = p["readable_html"]
        if r["url"] == "https://www.museumofone.art/research-programmes/":
            for prefix, title, language in (
                ("Korean experimental art", "한국 실험미술", "ko"),
                ("Postwar Japanese art", "戦後日本美術", "ja"),
            ):
                body = re.sub(
                    rf"(<h3(?: [^>]*)?>{prefix} · ){title}(?=</h3>)",
                    rf'\1<span lang="{language}">{title}</span>',
                    body,
                )
            body = body.replace(
                "Japanese art history (日本美術史).",
                'Japanese art history (<span lang="ja">日本美術史</span>).',
            )
        if r["url"] in KOREAN_SUMMARY_SOURCES:
            body = re.sub(
                r'(<h2(?: id="[^"]+")?)>한국어 연구 개요</h2>',
                r'\1 lang="ko">한국어 연구 개요</h2>',
                body,
            )
        if r["url"] == "https://www.museumofone.art/titles-dates-and-reconstructed-works/":
            opener = "이 워킹페이퍼는 김용익, 박석원, 이강소, 김구림의 작품에 관한 기록을 비교한다."
            body = body.replace("<p>" + opener, '<p lang="ko">' + opener)
        if r["url"] == "https://www.museumofone.art/tomoki-akimaru/":
            body = body.replace(
                ">Japanese edition (日本語)</a>",
                '>Japanese edition (<span lang="ja">日本語</span>)</a>',
            )
        embedded_reader_images = set()
        if 'class="capture-pdf-reader"' in body:
            body, embedded_reader_images = inline_pdf_reader_pages(body, assets, origin)
        for source, target in {**source_map, **replacements}.items():
            body = body.replace('href="' + e(source) + '"', 'href="' + e(target) + '"')
        for source, target in source_map.items():
            fragments = fragment_map[source]

            def local_section(match):
                fragment = fragments.get(unescape(match[1]))
                return 'href="' + e(target) + "#" + e(fragment) + '"' if fragment else match[0]

            body = re.sub(
                'href="' + re.escape(e(source)) + '#([^"]+)"',
                local_section,
                body,
            )
        raw = (r["html"] or "").encode()
        capture_files = [
            {
                "path": page,
                "role": "Readable web capture",
            },
            {
                "path": "website/" + rid + ".source.html.txt",
                "role": "Original published content HTML, inert source download",
                "bytes": len(raw),
                "sha256": digest(raw),
            },
        ]
        rawpath = out / capture_files[1]["path"]
        rawpath.parent.mkdir(exist_ok=True, parents=True)
        rawpath.write_bytes(raw)
        # Self-canonical wrapper is the catalogue record; inert text download avoids
        # executing authored app code or third-party widgets in the archive origin.
        fields = [
            ("Source publication", p["original_published_at"]),
            ("Current source publication field", r["published_at"]),
            ("Source modified", r["updated_at"]),
            ("First archive capture", p["first_captured_at"]),
            ("Selected capture", p["capture"]["captured_at"]),
            ("Revision count", p["revision_count"]),
            (
                "Work language supplied in publication metadata",
                " · ".join(p["language"])
                if isinstance(p.get("language"), list)
                else p.get("language") or "Not explicitly supplied",
            ),
            (
                "Source role",
                r["kind"] + " on the website; no book/edition identity inferred",
            ),
        ]
        fields.extend([
            ("Source HTML document language", arrangement["source_document_language"] or "Unverified"),
            ("Subjects from public website tags", " · ".join(arrangement["source_subjects"]) or "None supplied"),
            ("Subjects added by the archive", " · ".join(arrangement["editorial_subjects"]) or "None added"),
        ])
        if arrangement["document_language_checked"]:
            fields.append(("Source HTML language checked", arrangement["document_language_checked"]))
        if arrangement["edition_path"]:
            fields.append(("Relationship to deposited edition", {
                "exact_edition": "The catalogue’s institutional metadata review records this deposited edition DOI.",
                "version_family": "The catalogue’s institutional metadata review records the concept DOI for this version family.",
                "work": "The catalogue links the source at work level.",
            }[arrangement["edition_relationship"]]))
        label = kind_label(arrangement.get("publication_kind"))
        kind_line = f'<p class="archive-publication-kind-line">{label}</p>' if label else ""
        content = (
            '<div class="website-record"><div class="page-head"><div class="eyebrow">Website capture / '
            + e(rid)
            + "</div>"
            + kind_line
            + "<h1>"
            + e(r["title"])
            + "</h1><p>"
            + e(p["summary"])
            + '</p><p><a href="'
            + e(r["url"])
            + '">Canonical website source ↗</a> · <a href="../website-records.html">All website captures</a> · <a href="'
            + rid
            + '.source.html.txt" download>Original content HTML ↓</a></p></div>'
            + guide_navigation(p, captures_by_slug)
            + '<div class="reading"><dl class="metadata">'
        )
        content += (
            "".join(
                "<div><dt>" + e(k) + "</dt><dd>" + e(v) + "</dd></div>"
                for k, v in fields
            )
            + "</dl>"
        )
        content += (
            "<h2>Credited website creators</h2><p>"
            + e(
                "; ".join(x["name"] + " (" + x["role"] + ")" for x in r["creators"])
                or "Not supplied"
            )
            + "</p>"
        )
        content += "<h2>Rights and access</h2><p>This is a stored copy of a public website publication, captured under the website owner’s archive instruction. Original source rights, image credits, citations and third-party exclusions remain applicable. Public access does not grant a new licence. External embeds and unpreserved files are explicitly identified below. Interactive source is retained as an inert HTML download; a live software environment is not guaranteed.</p>"
        if r.get("feature_image_caption"):
            from website_sync import Readable

            content += "<h2>Source feature-image credit</h2>" + "".join(
                Readable(r["feature_image_caption"]).parts
            )
        content_language = (
            ' lang="' + e(arrangement["source_document_language"]) + '"'
            if arrangement["source_document_language"] else ""
        )
        content += (
            '<h2>Published content</h2><section class="website-captured-content"' + content_language + '>'
            + body
            + "</section>"
        )
        content += '<h2>Files, images and media</h2><ul class="source-list">'
        for a in assets:
            target = (
                origin + "/" + a["archive_path"] if a.get("archive_path") else a["url"]
            )
            label = a.get("label") or a["url"].split("/")[-1]
            content += (
                '<li><a href="'
                + e(target)
                + '">'
                + e(label)
                + "</a><small>"
                + e(a["storage"].replace("_", " "))
                + " · "
                + e(a["availability"])
                + "</small><small>"
                + e(a["reason"])
                + "</small>"
            )
            if a.get("sha256"):
                content += (
                    "<small>"
                    + e(a.get("bytes"))
                    + " bytes · SHA-256 "
                    + e(a["sha256"])
                    + "</small>"
                )
            if a.get("source_sha256"):
                content += (
                    "<small>Original uploaded source: "
                    + e(a["source_bytes"])
                    + " bytes · SHA-256 "
                    + e(a["source_sha256"])
                    + " · encrypted recovery only</small>"
                )
            if a.get("archive_path") and a["archive_path"] not in embedded_reader_images and (a.get("mime_type") or "").startswith(
                "image/"
            ):
                content += (
                    '<img loading="lazy" style="max-width:100%;height:auto" src="'
                    + e(target)
                    + '" alt="'
                    + e(label)
                    + '">'
                )
            if a.get("archive_path") and (a.get("mime_type") or "").startswith(
                ("audio/", "video/")
            ):
                tag = "audio" if a["mime_type"].startswith("audio/") else "video"
                content += (
                    "<"
                    + tag
                    + ' controls preload="none" src="'
                    + e(target)
                    + '">'
                    + e(label)
                    + "</"
                    + tag
                    + ">"
                )
            content += "</li>"
        content += '</ul><h2>Source-declared metadata</h2><p>Transcribed declarations retain their source scope. Identifiers are not promoted to independently verified edition assignments.</p><dl class="metadata">'
        content += (
            "".join(
                "<div><dt>"
                + e(v["name"])
                + "</dt><dd>"
                + e(v["content"])
                + "</dd></div>"
                for v in r["source_declared_metadata"]
            )
        )
        related_doi = arrangement.get("related_publication_doi")
        if related_doi:
            doi = related_doi["doi"]
            content += (
                f'<div><dt>{e(related_doi["scope_label"])}</dt><dd>'
                f'<a href="https://doi.org/{e(doi)}">{e(doi)}</a> · '
                f'<a href="{e(related_doi["source_url"])}">Original page declaration</a> · '
                f'<a href="{e(related_doi["registry_url"])}">DataCite registration</a>'
                f' (checked {e(related_doi["reviewed"])})</dd></div>'
            )
        if r.get("source_declared_citations"):
            citations = " · ".join(
                '<a href="' + e(v["url"]) + '">' + e(v["name"]) + "</a>"
                for v in r["source_declared_citations"]
            )
            content += "<div><dt>Sources cited by the original page</dt><dd>" + citations + "</dd></div>"
        content += "</dl>"
        content += (
            "<p>Source content SHA-256: <code>"
            + e(p["capture"]["content_hash"])
            + "</code></p>"
        )
        if p["validation_issues"]:
            content += (
                "<h2>Fields requiring qualification</h2><ul>"
                + "".join("<li>" + e(v) + "</li>" for v in p["validation_issues"])
                + "</ul>"
            )
        linked = entities_by_source[r['url']]
        if linked:
            content += '<section class="item-section"><h2>People in this exchange</h2><ul class="source-list">'
            for entity, link in linked:
                content += ('<li><a href="../entities/' + e(entity['id']) + '.html">' + e(entity['label']) + '</a><p>' + e(link['note']) + '</p><small>' + e(link['relation']) + ' · ' + e(link['status']) + '</small></li>')
            content += '</ul></section>'
        content += "</div></div>"
        schema = capture_schema(p, assets, capture_files[1], url, origin)
        if linked:
            schema['mentions'] = [{'@id': entity_uri(entity['id'], origin)} for entity, _ in linked]
        if arrangement["edition_path"]:
            content = content.replace("</h1>", '</h1><p><a href="../' + e(arrangement["edition_path"]) + '">View the linked deposited edition ↗</a></p>', 1)
        slug = canonical_key(r["url"])[1].rsplit("/", 1)[-1]
        if slug in ENCOUNTER_LINKS:
            target_slug, label = ENCOUNTER_LINKS[slug]
            target = captures_by_slug.get(target_slug)
            if target:
                content = content.replace("</h1>", '</h1><p><a href="../' + e(target["capture_path"]) + '">' + e(label) + ' ↗</a></p>', 1)
        selected_date = p['capture']['captured_at'][:10]
        capture_label = selected_date
        if capture_titles[r['title'], selected_date] > 1 and p.get('original_published_at'):
            capture_label += ', source published ' + p['original_published_at'][:10]
        description = p['summary'] or 'Stored public website record and its source metadata.'
        if arrangement['edition_path']:
            description = 'Archived website record. ' + description
        # Resolve reader attachments against the same disk or web archive.
        # Preserve the original HTML download and canonical metadata unchanged.
        for attr in ("href", "src"):
            content = content.replace(f'{attr}="{e(origin)}/assets/website-captures/',
                                      f'{attr}="../assets/website-captures/')
        html = layout(
            r['title'] + ' — Website capture (' + capture_label + ')',
            description,
            content,
            page,
            base="../",
            schema=schema,
        )
        style = asset_url(Path(__file__).resolve().parents[1], "website-captures.css")
        html = html.replace(
            "</head>",
            f'<link rel="stylesheet" href="../{style}"></head>',
        )
        citation = scholar_access(rid, r["title"], assets, out, origin)
        if rid == "web-6b031692ba83ce00017364d5":
            citation = dialogue_pdf_links(assets, out, origin)
        if citation:
            html = html.replace("</head>", citation + "</head>", 1)
        write(page, html)
        paths.append(page)
        # Hash final generated presentation and original inert source separately.
        capture_files[0].update(
            bytes=(out / page).stat().st_size, sha256=digest((out / page).read_bytes())
        )
        metadata.append(
            {k: v for k, v in p.items() if k not in ("readable_html", "text")}
            | {
                "source": {k: v for k, v in r.items() if k != "html"},
                "attachments": assets,
                "files": capture_files,
                "arrangement": arrangement,
                "url": url,
            }
        )
    write(
        "website-records.html",
        layout(
            "Website captures",
            "Automatically captured public Museum of One website records and uploaded files.",
            intro,
            "website-records.html",
        ),
    )
    paths.append("website-records.html")
    report.update(
        public_access_derivative_files=len(derivatives),
        retired_link_replacements=link_changes,
        website_mirror_quality=mirror_quality(inventory),
    )
    if carousel_sha:
        report["homepage_carousel_sha256"] = carousel_sha
    write(
        "metadata/website-captures.json",
        json.dumps(metadata, ensure_ascii=False, indent=2),
    )
    write(
        "metadata/website-sync.json", json.dumps(report, ensure_ascii=False, indent=2)
    )
    return paths
