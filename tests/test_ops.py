"""Integration tests against a copy of a real collection.

Set KIKU_TEST_COLLECTION to a snapshot of a collection that uses the Kiku note type: copy
collection.anki2 while Anki is closed, or extract one from a backup (unzip the .colpkg, then
`zstd -d collection.anki21b`). Never open the live file with sqlite3 while Anki is running.
Each test works on its own temporary copy, so the snapshot is never modified.
"""

import os
import shutil
import tempfile
import unittest

from _load import load

core = load("core")
ops = load("ops")
from anki.collection import Collection  # noqa: E402

S = core.Settings()
SNAPSHOT = os.environ.get("KIKU_TEST_COLLECTION")


@unittest.skipUnless(SNAPSHOT, "KIKU_TEST_COLLECTION not set")
class OpsTest(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        path = os.path.join(self.dir, "collection.anki2")
        shutil.copy(SNAPSHOT, path)
        self.col = Collection(path)
        self.kiku = self.col.models.by_name("Kiku")

    def tearDown(self):
        self.col.close(downgrade=False)
        shutil.rmtree(self.dir)

    def add_note(self, deck_name, **values):
        note = self.col.new_note(self.kiku)
        for name, value in values.items():
            note[name] = value
        self.col.add_note(note, self.col.decks.id(deck_name))
        return note

    def give_progress(self, note, reps, ivl):
        card = note.cards()[0]
        card.type = card.queue = 2
        card.ivl, card.reps, card.due = ivl, reps, self.col.sched.today + 3
        self.col.update_card(card)
        return card

    def test_merge_keeps_studied_card_moves_it_to_the_original_deck_and_orders_new_context_first(self):
        original = self.add_note("Test::Original", Expression="テスト語", Sentence="元の<b>文</b>", SentenceFurigana="元[もと]の<b>文[ぶん]</b>",
                                 Picture='<img src="orig.webp">', SentenceAudio="[sound:orig.mp3]", SelectionText="a test")
        original.tags = ["kaishi"]
        self.col.update_note(original)
        mined = self.add_note("Test::Mined", Expression="テスト語", Sentence="アニメの文", Picture='<img src="anime.jpg">',
                              SentenceAudio="[sound:anime.mp3]", MiscInfo="Show S01E01")
        mined.tags = ["asbplayer", "leech"]
        self.col.update_note(mined)
        studied = self.give_progress(mined, reps=12, ivl=30)

        plan = ops.plan_merge(self.col, [mined.id, original.id], S)
        self.assertEqual(plan.survivor_id, mined.id)  # most progress
        self.assertEqual(plan.deck_id, self.col.decks.id("Test::Original"))  # the original's deck
        self.assertFalse(plan.words_differ)
        ops.apply_merge(self.col, plan, S)

        self.assertEqual(self.col.find_notes(f"nid:{original.id}"), [])
        kept = self.col.get_note(mined.id)
        card = kept.cards()[0]
        self.assertEqual((card.id, card.reps, card.ivl, card.due), (studied.id, 12, 30, studied.due))
        self.assertEqual(card.did, self.col.decks.id("Test::Original"))
        self.assertEqual(kept["Sentence"], f'<span data-group-id="{mined.id}">アニメの文</span>\n<span data-group-id="{original.id}">元の<b>文</b></span>')
        self.assertEqual(kept["Picture"], f'<img data-group-id="{mined.id}" src="anime.jpg">\n<img data-group-id="{original.id}" src="orig.webp">')
        self.assertEqual(kept["SentenceFurigana"], f'<span data-group-id="{mined.id}">アニメの文</span>\n<span data-group-id="{original.id}">元[もと]の<b>文[ぶん]</b></span>')
        self.assertEqual(kept["SelectionText"], "a test")  # empty field filled from the original
        self.assertEqual(sorted(kept.tags), ["asbplayer", "kaishi"])  # leech not copied, others combined

        self.col.undo()  # one undo step reverts everything
        self.assertEqual(self.col.find_notes(f"nid:{original.id}"), [original.id])
        restored = self.col.get_note(mined.id)
        self.assertEqual(restored["Sentence"], "アニメの文")
        self.assertEqual(restored.cards()[0].did, self.col.decks.id("Test::Mined"))

    def test_merging_into_an_already_grouped_note_keeps_its_groups(self):
        grouped = self.add_note("Test::Original", Expression="語", Sentence='<span data-group-id="1500">二</span>\n<span data-group-id="1000">一</span>')
        newer = self.add_note("Test::Mined", Expression="語", Sentence="三")
        plan = ops.plan_merge(self.col, [grouped.id, newer.id], S)
        ops.apply_merge(self.col, plan, S)
        kept = self.col.get_note(plan.survivor_id)
        self.assertEqual(kept["Sentence"], f'<span data-group-id="{newer.id}">三</span>\n<span data-group-id="1500">二</span>\n<span data-group-id="1000">一</span>')

    def test_reorder_real_merged_note_and_undo(self):
        nid = 1788310471744  # 裏, merged earlier: mined context first, Kaishi second
        note = self.col.get_note(nid)
        before = dict(note.items())
        card_before = note.cards()[0]
        plan = ops.plan_reorder(self.col, nid, S)
        self.assertEqual([g.gid for g in plan.groups], [1788310471744, 1708637440738])
        plan.order = list(reversed(plan.order))
        ops.apply_reorder(self.col, plan, S)

        after = self.col.get_note(nid)
        self.assertTrue(after["Sentence"].startswith('<span data-group-id="1788310471744">会社の<b>裏</b>に公園があります。</span>'))
        self.assertIn('<img data-group-id="1788310471744" alt=', after["Picture"].split("\n")[0])
        card_after = after.cards()[0]
        self.assertEqual((card_after.reps, card_after.ivl, card_after.due), (card_before.reps, card_before.ivl, card_before.due))

        self.col.undo()
        self.assertEqual(dict(self.col.get_note(nid).items()), before)

    def test_refuses_different_note_types(self):
        basic = self.col.models.by_name("Basic") or self.col.models.all()[0]
        other = self.col.new_note(basic)
        other[other.keys()[0]] = "x"
        self.col.add_note(other, self.col.decks.id("Test::Other"))
        kiku = self.add_note("Test::Original", Expression="語", Sentence="一")
        with self.assertRaises(ops.KikuGroupError):
            ops.plan_merge(self.col, [kiku.id, other.id], S)


if __name__ == "__main__":
    unittest.main()
