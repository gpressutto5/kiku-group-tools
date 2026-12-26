"""Pure logic for Kiku field groups (https://kiku.youyoumu.my.id/field-grouping.html).

Kiku pairs values from different fields that belong to the same context by giving them the same
``data-group-id``. Text fields wrap each context in ``<span data-group-id="...">``; picture fields put
the attribute directly on each ``<img>``. Kiku shows groups in descending ID order, one page each.

This module has no Anki dependency so it can be unit-tested on its own.
"""

from __future__ import annotations

import html as html_lib
import re
from dataclasses import dataclass, field
from datetime import datetime, timezone

GROUP_ATTR_RE = re.compile(r"""\bdata-group-id\s*=\s*(["']?)(\d+)\1""", re.IGNORECASE)
_TOKEN_RE = re.compile(r"(<[^>]+>)", re.DOTALL)
_START_TAG_RE = re.compile(r"^<\s*([a-zA-Z][\w:-]*)\b", re.DOTALL)
_END_TAG_RE = re.compile(r"^<\s*/\s*([a-zA-Z][\w:-]*)\s*>", re.DOTALL)
_IMG_RE = re.compile(r"<img\b[^>]*>", re.IGNORECASE | re.DOTALL)
_ANY_TAG_RE = re.compile(r"<[^>]+>", re.DOTALL)
_SRC_RE = re.compile(r"""\bsrc\s*=\s*(["'])(.*?)\1""", re.IGNORECASE | re.DOTALL)
_VOID_TAGS = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "param", "source", "track", "wbr"}


@dataclass(frozen=True)
class Settings:
    context_fields: tuple[str, ...] = ("Picture", "Sentence", "SentenceFurigana", "SentenceAudio", "SentenceTranslation", "MiscInfo")
    image_fields: tuple[str, ...] = ("Picture",)
    sentence_field: str = "Sentence"
    furigana_field: str = "SentenceFurigana"
    word_field: str = "Expression"
    special_tags: tuple[str, ...] = ("leech", "marked", "potential_leech")

    @classmethod
    def from_config(cls, config: dict | None) -> "Settings":
        config = config or {}
        defaults = cls()
        return cls(
            context_fields=tuple(config.get("context_fields", defaults.context_fields)),
            image_fields=tuple(config.get("image_fields", defaults.image_fields)),
            sentence_field=config.get("sentence_field", defaults.sentence_field),
            furigana_field=config.get("furigana_field", defaults.furigana_field),
            word_field=config.get("word_field", defaults.word_field),
            special_tags=tuple(t.lower() for t in config.get("special_tags", defaults.special_tags)),
        )


@dataclass
class Fragment:
    """A piece of a field: an element that already carries a group ID, or an ungrouped run."""

    html: str
    grouped: bool


@dataclass
class Group:
    """One context: the fragments of every context field that belong together."""

    key: str  # unique and stable within one operation, e.g. "1708637440738:1708637440738"
    gid: int  # the group ID it had (or will get, for ungrouped content)
    note_id: int  # note the context comes from
    fields: dict[str, list[Fragment]] = field(default_factory=dict)

    def field_html(self, name: str) -> str:
        return "".join(f.html for f in self.fields.get(name, []))

    def has(self, name: str) -> bool:
        return has_visible_content(self.field_html(name)) or bool(_IMG_RE.search(self.field_html(name)))


def has_visible_content(value: str) -> bool:
    text = html_lib.unescape(_ANY_TAG_RE.sub("", value or "")).replace("\u00a0", "")
    return text.strip() != ""


def plain_text(value: str) -> str:
    value = re.sub(r"<br\s*/?>", " ", value or "", flags=re.IGNORECASE)
    value = re.sub(r"\[[^\]]*\]", "", _ANY_TAG_RE.sub("", value))  # drop tags and furigana/sound brackets
    return re.sub(r"\s+", " ", html_lib.unescape(value)).strip()


def normalize_word(value: str) -> str:
    return re.sub(r"\s+", "", plain_text(value)).lower()


def group_ids(value: str) -> set[int]:
    return {int(m.group(2)) for m in GROUP_ATTR_RE.finditer(value or "")}


def gid_label(gid: int) -> str:
    """Kiku renders timestamp-like IDs as dates; note IDs are millisecond timestamps."""
    for scale in (1000, 1):
        try:
            when = datetime.fromtimestamp(gid / scale)
        except (OverflowError, OSError, ValueError):
            continue
        if 2000 <= when.year <= 2100:
            return when.strftime("%Y-%m-%d")
    return str(gid)


_KIKU_DATE_MIN = int(datetime(2000, 1, 1, tzinfo=timezone.utc).timestamp() * 1000)
_KIKU_DATE_MAX = int(datetime(2100, 1, 1, tzinfo=timezone.utc).timestamp() * 1000)


def kiku_shows_date(gid: int) -> bool:
    """Kiku labels a page with a date when its group ID is a millisecond timestamp in 2000-2099."""
    return _KIKU_DATE_MIN <= gid < _KIKU_DATE_MAX


def order_moves_dates(ordered: list[Group]) -> bool:
    """Whether saving this order puts a date label on a different page's content.

    Kiku shows pages by descending group ID and labels each with the date its ID encodes, so any order
    other than descending ID reassigns IDs, and the dates stay in position instead of following the content.
    """
    ids = assign_ids(ordered)
    return any(g.gid != gid and (kiku_shows_date(g.gid) or kiku_shows_date(gid)) for g, gid in zip(ordered, ids))


def split_field(value: str) -> list[Fragment]:
    """Split a field into grouped elements and ungrouped runs, preserving order.

    Elements that carry ``data-group-id`` are kept whole (including nested markup) so groups are never
    nested; everything between them is collected into ungrouped runs.
    """
    if not value:
        return []

    out: list[Fragment] = []
    ungrouped: list[str] = []
    grouped: list[str] | None = None
    depth = 0

    def flush() -> None:
        if ungrouped:
            out.append(Fragment("".join(ungrouped), grouped=False))
            ungrouped.clear()

    for token in _TOKEN_RE.split(value):
        if token == "":
            continue
        if grouped is not None:
            grouped.append(token)
            start, end = _START_TAG_RE.match(token), _END_TAG_RE.match(token)
            if end:
                depth -= 1
            elif start and not _is_self_closing(token, start.group(1)):
                depth += 1
            if depth <= 0:
                out.append(Fragment("".join(grouped), grouped=True))
                grouped, depth = None, 0
            continue

        start = _START_TAG_RE.match(token)
        if start and GROUP_ATTR_RE.search(token):
            flush()
            if _is_self_closing(token, start.group(1)):
                out.append(Fragment(token, grouped=True))
            else:
                grouped, depth = [token], 1
            continue
        ungrouped.append(token)

    if grouped is not None:
        out.append(Fragment("".join(grouped), grouped=True))
    flush()
    return out


def _is_self_closing(token: str, tag: str) -> bool:
    return tag.lower() in _VOID_TAGS or token.rstrip().endswith("/>")


def fragment_gid(fragment: Fragment) -> int:
    match = GROUP_ATTR_RE.search(fragment.html)
    assert match, "fragment_gid called on an ungrouped fragment"
    return int(match.group(2))


def collect_groups(note_id: int, fields: dict[str, str], settings: Settings) -> list[Group]:
    """Every context of one note: its existing groups, plus its ungrouped content as one more group."""
    by_gid: dict[int, Group] = {}
    ungrouped: dict[str, list[Fragment]] = {}

    for name in settings.context_fields:
        if name not in fields:
            continue
        for fragment in split_field(fields[name]):
            if fragment.grouped:
                gid = fragment_gid(fragment)
                group = by_gid.setdefault(gid, Group(key=f"{note_id}:{gid}", gid=gid, note_id=note_id))
                group.fields.setdefault(name, []).append(fragment)
            elif has_visible_content(fragment.html) or _IMG_RE.search(fragment.html):
                ungrouped.setdefault(name, []).append(fragment)

    if ungrouped:
        # The note's own content gets its note ID, unless that ID is already one of its groups
        gid = note_id if note_id not in by_gid else max([*by_gid, note_id]) + 1
        by_gid[gid] = Group(key=f"{note_id}:ungrouped", gid=gid, note_id=note_id, fields=ungrouped)

    return sorted(by_gid.values(), key=lambda g: g.gid, reverse=True)


def combine_groups(notes: list[tuple[int, dict[str, str]]], settings: Settings) -> list[Group]:
    """All contexts of several notes, newest (largest ID) first, with ID clashes between notes resolved."""
    groups: list[Group] = []
    for note_id, fields in notes:
        groups.extend(collect_groups(note_id, fields, settings))

    seen: dict[int, int] = {}
    next_free = max([g.gid for g in groups] + [0]) + 1
    for group in sorted(groups, key=lambda g: (g.gid, g.note_id)):
        owner = seen.get(group.gid)
        if owner is not None and owner != group.note_id:
            # Two notes use the same group ID for different contexts: give this one a fresh ID
            group.gid = next_free
            next_free += 1
        seen[group.gid] = group.note_id

    return sorted(groups, key=lambda g: g.gid, reverse=True)


def assign_ids(ordered: list[Group]) -> list[int]:
    """IDs that make Kiku show the groups in the given order (it sorts by ID, descending).

    The existing IDs are reused, largest first, so an unchanged order keeps every ID as it was.
    """
    return sorted((g.gid for g in ordered), reverse=True)


def _with_gid(fragment: Fragment, gid: int, image_field: bool) -> str:
    if fragment.grouped:
        return GROUP_ATTR_RE.sub(lambda m: f"data-group-id={m.group(1)}{gid}{m.group(1)}", fragment.html, count=1)
    if image_field:
        return _IMG_RE.sub(lambda m: m.group(0)[:4] + f' data-group-id="{gid}"' + m.group(0)[4:], fragment.html)
    return f'<span data-group-id="{gid}">{fragment.html}</span>' if has_visible_content(fragment.html) else ""


def render_fields(ordered: list[Group], available_fields: set[str], settings: Settings) -> dict[str, str]:
    """Field values for the given groups in the given order. Only fields of the note type are returned."""
    ids = assign_ids(ordered)
    any_furigana = any(g.has(settings.furigana_field) for g in ordered)
    result: dict[str, str] = {}

    for name in settings.context_fields:
        if name not in available_fields:
            continue
        image_field = name in settings.image_fields
        parts: list[str] = []
        for group, gid in zip(ordered, ids):
            fragments = group.fields.get(name, [])
            if name == settings.furigana_field and any_furigana and not group.has(name):
                # Kiku shows the furigana field instead of the sentence whenever it is non-empty, so a
                # context without furigana would show no sentence: use its plain sentence instead
                fragments = group.fields.get(settings.sentence_field, [])
            rendered = "".join(_with_gid(f, gid, image_field) for f in fragments)
            if rendered.strip():
                parts.append(rendered)
        result[name] = "\n".join(parts)

    return result


def merged_tags(tag_lists: list[list[str]], settings: Settings) -> list[str]:
    seen: set[str] = set()
    result: list[str] = []
    for tags in tag_lists:
        for tag in tags:
            key = tag.strip().lower()
            if key and key not in seen and key not in settings.special_tags:
                seen.add(key)
                result.append(tag.strip())
    return result


def group_summary(group: Group, settings: Settings) -> str:
    sentence = plain_text(group.field_html(settings.sentence_field)) or "(no sentence)"
    source = plain_text(group.field_html("MiscInfo"))
    text = f"{gid_label(group.gid)}  {sentence}"
    return f"{text}\n{source[:90]}" if source else text


def group_image_sources(group: Group, settings: Settings) -> list[str]:
    sources: list[str] = []
    for name in settings.image_fields:
        for img in _IMG_RE.findall(group.field_html(name)):
            match = _SRC_RE.search(img)
            if match:
                sources.append(html_lib.unescape(match.group(2)))
    return sources
