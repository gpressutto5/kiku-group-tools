"""Collection operations: merging notes into Kiku groups and reordering groups.

Each apply_* function makes all its changes as a single undo step (Edit > Undo in Anki).
"""

from __future__ import annotations

from dataclasses import dataclass, field

from anki.collection import Collection, OpChanges
from anki.notes import Note, NoteId

from . import core


@dataclass
class NoteChoice:
    note_id: int
    word: str
    deck_id: int
    deck_name: str
    reps: int
    interval: int
    card_ids: list[int]

    @property
    def label(self) -> str:
        progress = f"{self.reps} reviews, {self.interval}d interval" if self.reps else "not studied yet"
        return f"{self.word}  ({self.deck_name}, {progress}, note {self.note_id})"


@dataclass
class MergePlan:
    note_ids: list[int]  # oldest first
    choices: dict[int, NoteChoice]
    groups: list[core.Group]  # default order: newest context first
    survivor_id: int
    deck_id: int
    decks: dict[int, str]
    words_differ: bool
    delete_others: bool = True
    fill_empty_fields: bool = True
    order: list[str] = field(default_factory=list)  # group keys, in display order


@dataclass
class ReorderPlan:
    note_id: int
    groups: list[core.Group]
    order: list[str] = field(default_factory=list)


class KikuGroupError(Exception):
    pass


def _choice(col: Collection, note: Note, settings: core.Settings) -> NoteChoice:
    cards = note.cards()
    if not cards:
        raise KikuGroupError(f"Note {note.id} has no cards.")
    main = max(cards, key=lambda c: (c.reps, c.ivl))
    deck_id = cards[0].current_deck_id()
    word = core.plain_text(note[settings.word_field]) if settings.word_field in note else str(note.id)
    return NoteChoice(
        note_id=note.id,
        word=word,
        deck_id=deck_id,
        deck_name=col.decks.name(deck_id),
        reps=sum(c.reps for c in cards),
        interval=main.ivl,
        card_ids=[c.id for c in cards],
    )


def _fields(note: Note) -> dict[str, str]:
    return dict(note.items())


def plan_merge(col: Collection, note_ids: list[int], settings: core.Settings) -> MergePlan:
    note_ids = sorted(set(note_ids))
    if len(note_ids) < 2:
        raise KikuGroupError("Select at least two notes to merge.")

    notes = [col.get_note(NoteId(nid)) for nid in note_ids]
    if len({n.mid for n in notes}) != 1:
        raise KikuGroupError("All selected notes must use the same note type.")
    names = set(notes[0].keys())
    if not names.intersection(settings.context_fields):
        raise KikuGroupError("This note type has none of the configured Kiku context fields.")

    choices = {n.id: _choice(col, n, settings) for n in notes}
    groups = core.combine_groups([(n.id, _fields(n)) for n in notes], settings)

    # Keep the card with the most study progress, so its schedule and history survive untouched.
    # Ties (e.g. nothing studied yet) keep the oldest note, as a natural merge into the original would.
    survivor = max(note_ids, key=lambda nid: (choices[nid].reps, -nid))
    words = {core.normalize_word(n[settings.word_field]) for n in notes if settings.word_field in n}

    return MergePlan(
        note_ids=note_ids,
        choices=choices,
        groups=groups,
        survivor_id=survivor,
        deck_id=choices[note_ids[0]].deck_id,  # the original (oldest) note's deck
        decks={c.deck_id: c.deck_name for c in choices.values()},
        words_differ=len(words) > 1,
        order=[g.key for g in groups],
    )


def merged_note_values(col: Collection, plan: MergePlan, settings: core.Settings) -> tuple[Note, list[str]]:
    """The survivor note with merged fields and tags applied in memory (not saved)."""
    notes = {nid: col.get_note(NoteId(nid)) for nid in plan.note_ids}
    survivor = notes[plan.survivor_id]
    by_key = {g.key: g for g in plan.groups}
    ordered = [by_key[k] for k in plan.order]

    for name, value in core.render_fields(ordered, set(survivor.keys()), settings).items():
        survivor[name] = value

    filled: list[str] = []
    if plan.fill_empty_fields:
        for name in survivor.keys():
            if name in settings.context_fields or name == settings.word_field or survivor[name].strip():
                continue
            for nid in plan.note_ids:  # oldest first: the original note's values win
                if nid != plan.survivor_id and notes[nid][name].strip():
                    survivor[name] = notes[nid][name]
                    filled.append(name)
                    break

    survivor.tags = core.merged_tags([survivor.tags] + [notes[n].tags for n in plan.note_ids if n != plan.survivor_id], settings)
    return survivor, filled


def apply_merge(col: Collection, plan: MergePlan, settings: core.Settings) -> OpChanges:
    survivor, _ = merged_note_values(col, plan, settings)
    cards = plan.choices[plan.survivor_id].card_ids

    pos = col.add_custom_undo_entry("Merge into Kiku groups")
    col.update_note(survivor)
    if any(col.get_card(cid).current_deck_id() != plan.deck_id for cid in cards):
        col.set_deck(cards, plan.deck_id)
    if plan.delete_others:
        col.remove_notes([NoteId(n) for n in plan.note_ids if n != plan.survivor_id])
    return col.merge_undo_entries(pos)


def plan_reorder(col: Collection, note_id: int, settings: core.Settings) -> ReorderPlan:
    note = col.get_note(NoteId(note_id))
    groups = core.collect_groups(note.id, _fields(note), settings)
    if len(groups) < 2:
        raise KikuGroupError("This note has fewer than two Kiku groups to reorder.")
    return ReorderPlan(note_id=note.id, groups=groups, order=[g.key for g in groups])


def note_has_groups(col: Collection, note_id: int, settings: core.Settings) -> bool:
    note = col.get_note(NoteId(note_id))
    return any(core.group_ids(note[name]) for name in settings.context_fields if name in note)


def apply_reorder(col: Collection, plan: ReorderPlan, settings: core.Settings) -> OpChanges:
    note = col.get_note(NoteId(plan.note_id))
    by_key = {g.key: g for g in plan.groups}
    for name, value in core.render_fields([by_key[k] for k in plan.order], set(note.keys()), settings).items():
        note[name] = value
    pos = col.add_custom_undo_entry("Reorder Kiku groups")
    col.update_note(note)
    return col.merge_undo_entries(pos)
