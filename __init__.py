"""Kiku Group Tools: merge notes into Kiku field groups and reorder groups from the card browser.

Right-click selected notes in Browse > Kiku groups.
"""

from __future__ import annotations

try:
    from aqt import gui_hooks, mw
except ImportError:  # imported outside Anki, e.g. by the tests
    mw = None

if mw is not None:
    from aqt.operations import CollectionOp
    from aqt.qt import QMenu
    from aqt.utils import showWarning, tooltip

    from . import core, ops
    from .dialog import MergeDialog, ReorderDialog

    def _settings() -> core.Settings:
        return core.Settings.from_config(mw.addonManager.getConfig(__name__))

    def _merge(browser, note_ids: list[int]) -> None:
        settings = _settings()
        try:
            plan = ops.plan_merge(mw.col, note_ids, settings)
        except ops.KikuGroupError as error:
            showWarning(str(error), parent=browser)
            return
        dialog = MergeDialog(plan, mw.col.media.dir(), settings, parent=browser)
        if not dialog.exec():
            return
        count = len(plan.note_ids)
        CollectionOp(browser, lambda col: ops.apply_merge(col, plan, settings)).success(
            lambda _: tooltip(f"Merged {count} notes into one Kiku card. Edit > Undo reverts it.", parent=browser)
        ).run_in_background()

    def _reorder(browser, note_id: int) -> None:
        settings = _settings()
        try:
            plan = ops.plan_reorder(mw.col, note_id, settings)
        except ops.KikuGroupError as error:
            showWarning(str(error), parent=browser)
            return
        dialog = ReorderDialog(plan, mw.col.media.dir(), settings, parent=browser)
        if not dialog.exec() or dialog.plan.order == [g.key for g in plan.groups]:
            return
        CollectionOp(browser, lambda col: ops.apply_reorder(col, plan, settings)).success(
            lambda _: tooltip("Kiku groups reordered.", parent=browser)
        ).run_in_background()

    def _on_context_menu(browser, menu: QMenu) -> None:
        note_ids = list(browser.selected_notes())
        if not note_ids:
            return
        submenu = menu.addMenu("Kiku groups")
        merge = submenu.addAction(f"Merge {len(note_ids)} selected notes…" if len(note_ids) > 1 else "Merge selected notes…")
        merge.setEnabled(len(note_ids) > 1)
        merge.triggered.connect(lambda: _merge(browser, note_ids))
        reorder = submenu.addAction("Reorder groups…")
        reorder.setEnabled(len(note_ids) == 1 and ops.note_has_groups(mw.col, note_ids[0], _settings()))
        reorder.triggered.connect(lambda: _reorder(browser, note_ids[0]))

    gui_hooks.browser_will_show_context_menu.append(_on_context_menu)
