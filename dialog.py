"""Dialogs for merging notes into Kiku groups and for reordering groups."""

from __future__ import annotations

import os

from aqt.qt import (
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QHBoxLayout,
    QIcon,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QPixmap,
    QPushButton,
    QSize,
    Qt,
    QVBoxLayout,
    QAbstractItemView,
    QWidget,
)

from . import core

THUMB = QSize(96, 64)


class GroupOrderList(QWidget):
    """A list of groups with move up/down buttons; also reorderable by drag and drop."""

    def __init__(self, groups: list[core.Group], media_dir: str, settings: core.Settings, parent=None):
        super().__init__(parent)
        self.list = QListWidget()
        self.list.setIconSize(THUMB)
        self.list.setDragDropMode(QAbstractItemView.DragDropMode.InternalMove)
        self.list.setWordWrap(True)
        for group in groups:
            item = QListWidgetItem(core.group_summary(group, settings))
            item.setData(Qt.ItemDataRole.UserRole, group.key)
            for src in core.group_image_sources(group, settings):
                pixmap = QPixmap(os.path.join(media_dir, src))
                if not pixmap.isNull():
                    item.setIcon(QIcon(pixmap.scaled(THUMB, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)))
                    break
            self.list.addItem(item)
        if groups:
            self.list.setCurrentRow(0)

        up, down = QPushButton("Move up"), QPushButton("Move down")
        up.clicked.connect(lambda: self._move(-1))
        down.clicked.connect(lambda: self._move(1))
        buttons = QVBoxLayout()
        buttons.addWidget(up)
        buttons.addWidget(down)
        buttons.addStretch()

        row = QHBoxLayout()
        row.addWidget(self.list, 1)
        row.addLayout(buttons)

        self._by_key = {g.key: g for g in groups}
        self.date_warning = QLabel(
            "⚠ Kiku shows dates by position, not by content: with this order, pages will show each other's dates. "
            "The page that comes first always shows the most recent date."
        )
        self.date_warning.setWordWrap(True)
        self.date_warning.setStyleSheet("color: #b9770e; font-weight: bold;")
        self.date_warning.setVisible(False)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addLayout(row, 1)
        layout.addWidget(self.date_warning)

        model = self.list.model()
        for signal in (model.rowsMoved, model.rowsInserted, model.rowsRemoved, model.layoutChanged):
            signal.connect(self._update_date_warning)

    def _move(self, delta: int) -> None:
        row = self.list.currentRow()
        target = row + delta
        if row < 0 or not 0 <= target < self.list.count():
            return
        item = self.list.takeItem(row)
        self.list.insertItem(target, item)
        self.list.setCurrentRow(target)

    def order(self) -> list[str]:
        return [self.list.item(i).data(Qt.ItemDataRole.UserRole) for i in range(self.list.count())]

    def _update_date_warning(self, *_args) -> None:
        if self.list.count() != len(self._by_key):
            return  # mid-move: an item was taken out and not yet put back
        ordered = [self._by_key[key] for key in self.order() if key in self._by_key]
        self.date_warning.setVisible(core.order_moves_dates(ordered))


def _order_hint() -> QLabel:
    label = QLabel("Pages are shown in this order (first = first page). New contexts come first by default.")
    label.setWordWrap(True)
    return label


class MergeDialog(QDialog):
    def __init__(self, plan, media_dir: str, settings: core.Settings, parent=None):
        super().__init__(parent)
        self.plan = plan
        self.setWindowTitle("Merge into Kiku groups")
        self.resize(640, 520)

        layout = QVBoxLayout(self)
        if plan.words_differ:
            warning = QLabel("⚠ The selected notes don't all have the same word. Check that they really are the same card.")
            warning.setWordWrap(True)
            warning.setStyleSheet("color: #c0392b; font-weight: bold;")
            layout.addWidget(warning)

        form = QFormLayout()
        self.survivor = QComboBox()
        for nid in plan.note_ids:
            self.survivor.addItem(plan.choices[nid].label, nid)
        self.survivor.setCurrentIndex(plan.note_ids.index(plan.survivor_id))
        self.survivor.setToolTip("This note and its card are kept, with their review history. The others are merged into it.")
        form.addRow("Keep card:", self.survivor)

        self.deck = QComboBox()
        for deck_id, name in plan.decks.items():
            self.deck.addItem(name, deck_id)
        self.deck.setCurrentIndex(list(plan.decks).index(plan.deck_id))
        form.addRow("Put it in deck:", self.deck)
        layout.addLayout(form)

        layout.addWidget(_order_hint())
        self.groups = GroupOrderList(plan.groups, media_dir, settings)
        layout.addWidget(self.groups, 1)

        self.fill = QCheckBox("Fill the kept note's empty fields from the other notes (original note first)")
        self.fill.setChecked(plan.fill_empty_fields)
        self.delete = QCheckBox("Delete the other notes after merging")
        self.delete.setChecked(plan.delete_others)
        layout.addWidget(self.fill)
        layout.addWidget(self.delete)

        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        buttons.button(QDialogButtonBox.StandardButton.Ok).setText("Merge")
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def accept(self) -> None:
        self.plan.survivor_id = self.survivor.currentData()
        self.plan.deck_id = self.deck.currentData()
        self.plan.order = self.groups.order()
        self.plan.fill_empty_fields = self.fill.isChecked()
        self.plan.delete_others = self.delete.isChecked()
        super().accept()


class ReorderDialog(QDialog):
    def __init__(self, plan, media_dir: str, settings: core.Settings, parent=None):
        super().__init__(parent)
        self.plan = plan
        self.setWindowTitle("Reorder Kiku groups")
        self.resize(640, 440)

        layout = QVBoxLayout(self)
        layout.addWidget(_order_hint())
        self.groups = GroupOrderList(plan.groups, media_dir, settings)
        layout.addWidget(self.groups, 1)

        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        buttons.button(QDialogButtonBox.StandardButton.Ok).setText("Save order")
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def accept(self) -> None:
        self.plan.order = self.groups.order()
        super().accept()
