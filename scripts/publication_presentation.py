"""Render an optional editorial publication label beside the archive's own type."""

from html import escape


PALETTES = frozenset({"rosewood", "olive", "amber"})


def _escape(value):
    # The catalogue explorer also emits a Ghost Handlebars partial.
    return escape(value, quote=True).replace("{{", "&#123;&#123;").replace("}}", "&#125;&#125;")


def kind_attributes(kind):
    if not isinstance(kind, dict) or not all(
        isinstance(kind.get(key), str) and kind[key].strip() for key in ("kind", "label", "palette")
    ) or kind["palette"] not in PALETTES:
        return ""
    return f' data-publication-kind="{_escape(kind["kind"])}" data-publication-palette="{_escape(kind["palette"])}"'


def kind_label(kind, record_type=""):
    attributes = kind_attributes(kind)
    if not attributes:
        return _escape(record_type)
    if record_type and record_type.casefold() == kind["label"].casefold():
        return f'<span class="archive-publication-kind"{attributes}>{_escape(record_type)}</span>'
    badge = f'<span class="archive-publication-kind"{attributes}>{_escape(kind["label"])}</span>'
    return f'{_escape(record_type)} · {badge}' if record_type else badge
