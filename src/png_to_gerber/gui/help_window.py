"""Searchable help window. One article per feature, written for beginners."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QSplitter,
    QTextBrowser,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
)

from .guide_html import BROWSER_STYLE, show_html, topic_id_from_url
from .help_topics import SECTIONS, TOPICS, TOPICS_BY_ID, Topic
from .icons import app_icon

_EMPTY_HTML = (
    "<h2>No matches</h2>"
    "<p>No topics match this search.</p>"
)


def _score(topic: Topic, query: str, words: list[str]) -> int:
    """Lower is a better match. Title beats summary, summary beats the body."""
    title = topic.title.lower()
    summary = topic.summary.lower()
    if query and query in title:
        return 0
    if words and all(word in title for word in words):
        return 1
    if query and query in summary:
        return 2
    if words and all(word in summary for word in words):
        return 3
    return 4


class HelpWindow(QDialog):
    """A non-modal reference window with a search box and one article at a time."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("helpWindow")
        self.setWindowTitle("Help — PNG to Gerber")
        self.setWindowIcon(app_icon())
        self.setModal(False)
        self.setMinimumSize(760, 480)
        self.resize(920, 640)
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose, False)
        self._placed = False
        self._items: dict[str, QTreeWidgetItem] = {}
        self._sections: list[QTreeWidgetItem] = []

        self.search = QLineEdit(self)
        self.search.setObjectName("helpSearch")
        self.search.setPlaceholderText("Search topics")
        self.search.setClearButtonEnabled(True)
        self.search.textChanged.connect(self._apply_search)
        search_label = QLabel("&Search", self)
        search_label.setBuddy(self.search)
        search_row = QHBoxLayout()
        search_row.addWidget(search_label)
        search_row.addWidget(self.search, stretch=1)

        self.tree = QTreeWidget(self)
        self.tree.setObjectName("helpTopics")
        self.tree.setHeaderHidden(True)
        self.tree.setMinimumWidth(260)
        self.tree.setTextElideMode(Qt.TextElideMode.ElideRight)
        self.tree.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.tree.currentItemChanged.connect(self._on_current)

        self.browser = QTextBrowser(self)
        self.browser.setObjectName("helpBrowser")
        self.browser.setOpenLinks(False)
        self.browser.setOpenExternalLinks(False)
        self.browser.setStyleSheet(BROWSER_STYLE)
        self.browser.anchorClicked.connect(self._open_topic)

        splitter = QSplitter(Qt.Orientation.Horizontal, self)
        splitter.addWidget(self.tree)
        splitter.addWidget(self.browser)
        splitter.setStretchFactor(0, 0)
        splitter.setStretchFactor(1, 1)
        splitter.setSizes([300, 620])

        self.status = QLabel(self)
        self.status.setObjectName("helpStatus")

        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(8)
        layout.addLayout(search_row)
        layout.addWidget(splitter, stretch=1)
        layout.addWidget(self.status)

        self._fill_tree()
        self._apply_search("")
        QShortcut(QKeySequence.StandardKey.Find, self, self.search.setFocus)

    def showEvent(self, event):
        super().showEvent(event)
        self._place_once()

    def keyPressEvent(self, event):
        # Esc clears a search in progress. A second Esc, or Esc elsewhere, closes.
        if (
            event.key() == Qt.Key.Key_Escape
            and self.search.hasFocus()
            and self.search.text()
        ):
            self.search.clear()
            event.accept()
            return
        super().keyPressEvent(event)

    def show_topic(self, topic_id: str) -> None:
        item = self._items.get(topic_id)
        if item is None:
            return
        self.search.clear()
        parent = item.parent()
        if parent is not None:
            parent.setExpanded(True)
        self.tree.setCurrentItem(item)
        self.tree.scrollToItem(item)

    def current_topic_id(self) -> str | None:
        item = self.tree.currentItem()
        if item is None:
            return None
        return item.data(0, Qt.ItemDataRole.UserRole)

    def visible_topic_ids(self) -> list[str]:
        found = []
        for section in self._sections:
            for index in range(section.childCount()):
                child = section.child(index)
                if not child.isHidden():
                    found.append(child.data(0, Qt.ItemDataRole.UserRole))
        return found

    def _fill_tree(self) -> None:
        buckets: dict[str, list[Topic]] = {name: [] for name in SECTIONS}
        extras: list[Topic] = []
        for topic in TOPICS:
            if topic.section in buckets:
                buckets[topic.section].append(topic)
            else:
                extras.append(topic)
        ordered = [name for name in SECTIONS if buckets[name]]
        if extras:
            buckets["More"] = extras
            ordered.append("More")
        for name in ordered:
            section = QTreeWidgetItem([name])
            section.setFlags(Qt.ItemFlag.ItemIsEnabled)
            font = section.font(0)
            font.setBold(True)
            section.setFont(0, font)
            self.tree.addTopLevelItem(section)
            self._sections.append(section)
            for topic in buckets[name]:
                child = QTreeWidgetItem([topic.title])
                child.setData(0, Qt.ItemDataRole.UserRole, topic.id)
                child.setToolTip(0, f"{topic.title}\n{topic.summary}")
                section.addChild(child)
                self._items[topic.id] = child
            section.setExpanded(True)

    def _apply_search(self, text: str) -> None:
        query = " ".join(text.lower().split())
        words = query.split()
        shown = 0
        best_item = None
        best_score = 99
        first = None
        for section in self._sections:
            any_visible = False
            for index in range(section.childCount()):
                child = section.child(index)
                topic = TOPICS_BY_ID[child.data(0, Qt.ItemDataRole.UserRole)]
                match = not words or all(word in topic.search_text for word in words)
                child.setHidden(not match)
                if not match:
                    continue
                shown += 1
                any_visible = True
                if first is None:
                    first = child
                score = _score(topic, query, words)
                if score < best_score:
                    best_score = score
                    best_item = child
            section.setHidden(not any_visible)
            if any_visible:
                section.setExpanded(True)
        total = len(TOPICS)
        if not words:
            self.status.setText(f"{total} topics")
        elif shown == 0:
            self.status.setText("No topics match.")
        else:
            self.status.setText(f"{shown} of {total} topics")
        if shown == 0:
            self.tree.setCurrentItem(None)
            show_html(self.browser, _EMPTY_HTML)
            return
        # Keep the article the reader already has open when it still matches,
        # so typing another letter does not jump the page back to the top.
        chosen = best_item if words else self.tree.currentItem()
        if chosen is None or chosen.isHidden() or not chosen.data(0, Qt.ItemDataRole.UserRole):
            chosen = first
        chosen_id = chosen.data(0, Qt.ItemDataRole.UserRole) if chosen is not None else None
        if chosen is not None and chosen_id != self.current_topic_id():
            self.tree.setCurrentItem(chosen)

    def _on_current(self, current, _previous) -> None:
        if current is None:
            return
        topic_id = current.data(0, Qt.ItemDataRole.UserRole)
        if topic_id:
            self._show_topic_id(topic_id)

    def _show_topic_id(self, topic_id: str | None) -> None:
        topic = TOPICS_BY_ID.get(topic_id or "")
        if topic is None:
            return
        summary = f"<p><i>{topic.summary}</i></p>"
        show_html(self.browser, f"<h2>{topic.title}</h2>{summary}{topic.body}")

    def _open_topic(self, url) -> None:
        topic_id = topic_id_from_url(url)
        if topic_id:
            self.show_topic(topic_id)

    def _place_once(self) -> None:
        parent = self.parentWidget()
        if self._placed or parent is None or not parent.isVisible():
            return
        self._placed = True
        frame = parent.frameGeometry()
        self.move(frame.x() + 56, frame.y() + 48)
