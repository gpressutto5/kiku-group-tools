import unittest

from _load import load

core = load("core")
S = core.Settings()


def fields(**values):
    return {name: values.get(name, "") for name in S.context_fields} | {"Expression": values.get("Expression", "裏")}


class SplitFieldTest(unittest.TestCase):
    def test_keeps_grouped_elements_whole_and_splits_ungrouped_runs(self):
        parts = core.split_field('a<span data-group-id="20">x<b>y</b></span>b')
        self.assertEqual([(p.html, p.grouped) for p in parts], [("a", False), ('<span data-group-id="20">x<b>y</b></span>', True), ("b", False)])

    def test_self_closing_grouped_image(self):
        parts = core.split_field('<img data-group-id="5" src="a.jpg"><img src="b.jpg">')
        self.assertEqual([p.grouped for p in parts], [True, False])


class MergeTest(unittest.TestCase):
    def test_two_plain_notes_newest_first(self):
        old = (1000, fields(Sentence="古い", Picture='<img src="old.webp">', SentenceAudio="[sound:old.mp3]"))
        new = (2000, fields(Sentence="新しい", Picture='<img src="new.jpg">', SentenceAudio="[sound:new.mp3]"))
        groups = core.combine_groups([old, new], S)
        self.assertEqual([g.gid for g in groups], [2000, 1000])
        out = core.render_fields(groups, set(old[1]), S)
        self.assertEqual(out["Sentence"], '<span data-group-id="2000">新しい</span>\n<span data-group-id="1000">古い</span>')
        self.assertEqual(out["Picture"], '<img data-group-id="2000" src="new.jpg">\n<img data-group-id="1000" src="old.webp">')
        self.assertEqual(out["SentenceFurigana"], "")

    def test_furigana_filled_with_plain_sentence_when_one_side_lacks_it(self):
        old = (1000, fields(Sentence="古い", SentenceFurigana="古[ふる]い"))
        new = (2000, fields(Sentence="新しい"))
        out = core.render_fields(core.combine_groups([old, new], S), set(old[1]), S)
        self.assertEqual(out["SentenceFurigana"], '<span data-group-id="2000">新しい</span>\n<span data-group-id="1000">古[ふる]い</span>')

    def test_existing_groups_are_kept_and_new_context_goes_first(self):
        merged = (1000, fields(Sentence='<span data-group-id="1500">二</span>\n<span data-group-id="1000">一</span>'))
        new = (2000, fields(Sentence="三"))
        groups = core.combine_groups([merged, new], S)
        out = core.render_fields(groups, set(new[1]), S)
        self.assertEqual(out["Sentence"], '<span data-group-id="2000">三</span>\n<span data-group-id="1500">二</span>\n<span data-group-id="1000">一</span>')

    def test_clashing_ids_from_different_notes_get_a_fresh_id(self):
        a = (1000, fields(Sentence='<span data-group-id="5">a</span>'))
        b = (2000, fields(Sentence='<span data-group-id="5">b</span>'))
        gids = sorted(g.gid for g in core.combine_groups([a, b], S))
        self.assertEqual(len(set(gids)), 2)

    def test_ungrouped_content_next_to_groups_becomes_its_own_group(self):
        groups = core.collect_groups(1000, fields(Sentence='<span data-group-id="900">old</span>stray'), S)
        self.assertEqual(sorted(g.gid for g in groups), [900, 1000])


class ReorderTest(unittest.TestCase):
    def test_reversing_swaps_ids_so_kiku_shows_the_new_order(self):
        note = fields(
            Sentence='<span data-group-id="2000">新</span>\n<span data-group-id="1000">古</span>',
            Picture='<img data-group-id="2000" src="n.jpg">\n<img data-group-id="1000" src="o.webp">',
        )
        groups = core.collect_groups(1000, note, S)
        out = core.render_fields(list(reversed(groups)), set(note), S)
        self.assertEqual(out["Sentence"], '<span data-group-id="2000">古</span>\n<span data-group-id="1000">新</span>')
        self.assertEqual(out["Picture"], '<img data-group-id="2000" src="o.webp">\n<img data-group-id="1000" src="n.jpg">')

    def test_unchanged_order_keeps_fields_identical(self):
        sentence = '<span data-group-id="2000">新</span>\n<span data-group-id="1000">古</span>'
        note = fields(Sentence=sentence)
        out = core.render_fields(core.collect_groups(1000, note, S), set(note), S)
        self.assertEqual(out["Sentence"], sentence)


class HelpersTest(unittest.TestCase):
    def test_order_moves_dates_only_when_dated_ids_change_page(self):
        new, old = core.Group("n", 1788310471744, 1), core.Group("o", 1708637440738, 2)
        self.assertFalse(core.order_moves_dates([new, old]))
        self.assertTrue(core.order_moves_dates([old, new]))
        self.assertFalse(core.order_moves_dates([core.Group("a", 1, 1), core.Group("b", 2, 1)]))

    def test_tags_deduplicated_without_special_tags(self):
        self.assertEqual(core.merged_tags([["asbplayer"], ["Asbplayer", "leech", "yomitan"]], S), ["asbplayer", "yomitan"])

    def test_gid_label_shows_dates_for_note_ids(self):
        self.assertEqual(core.gid_label(1708637440738), "2024-02-22")
        self.assertEqual(core.gid_label(5), "5")


if __name__ == "__main__":
    unittest.main()
