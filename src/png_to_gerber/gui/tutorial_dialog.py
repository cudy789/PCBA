"""Getting-started window: a few short pages, plus the startup checkbox."""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QFontMetrics
from PySide6.QtWidgets import (
    QCheckBox,
    QDialog,
    QHBoxLayout,
    QListWidget,
    QPushButton,
    QTextBrowser,
    QVBoxLayout,
)

from .guide_html import BROWSER_STYLE, show_html, topic_id_from_url
from .icons import app_icon
from .tutorial_pages import TUTORIAL_STEPS
from .user_settings import set_show_tutorial_on_startup, show_tutorial_on_startup


class TutorialDialog(QDialog):
    """A short guide shown at startup, and again from Help > Tutorial.

    Links inside a page emit `topic_requested` with a help-topic id so the
    main window can open the longer article.
    """

    topic_requested = Signal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("tutorialDialog")
        self.setWindowTitle("Tutorial — PNG to Gerber")
        self.setWindowIcon(app_icon())
        self.setModal(False)
        self.setMinimumSize(760, 520)
        self.resize(860, 640)
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose, False)
        self._placed = False

        self.steps = QListWidget(self)
        self.steps.setObjectName("tutorialSteps")
        self.steps.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        for index, (title, _html) in enumerate(TUTORIAL_STEPS, start=1):
            self.steps.addItem(f"{index}.  {title}")
        metrics = QFontMetrics(self.steps.font())
        text_width = max(
            metrics.horizontalAdvance(self.steps.item(index).text())
            for index in range(self.steps.count())
        )
        self.steps.setFixedWidth(text_width + 36)
        self.steps.currentRowChanged.connect(self._show_step)

        self.page = QTextBrowser(self)
        self.page.setObjectName("tutorialPage")
        self.page.setOpenLinks(False)
        self.page.setOpenExternalLinks(False)
        self.page.setStyleSheet(BROWSER_STYLE)
        self.page.anchorClicked.connect(self._open_topic)

        body = QHBoxLayout()
        body.setContentsMargins(0, 0, 0, 0)
        body.setSpacing(10)
        body.addWidget(self.steps)
        body.addWidget(self.page, stretch=1)

        self.skip_check = QCheckBox("Don't show on startup", self)
        self.skip_check.setObjectName("dontShowOnStartup")
        self.skip_check.setToolTip(
            "When selected, this window stays closed at startup. "
            "Help > Tutorial opens it."
        )
        self.skip_check.toggled.connect(self._on_skip_toggled)
        self._load_skip_checkbox()

        self.back_button = QPushButton("Back", self)
        self.back_button.clicked.connect(self._go_back)
        self.next_button = QPushButton("Next", self)
        self.next_button.setDefault(True)
        self.next_button.clicked.connect(self._go_next)
        self.close_button = QPushButton("Close", self)
        self.close_button.clicked.connect(self.close)

        buttons = QHBoxLayout()
        buttons.addWidget(self.skip_check)
        buttons.addStretch(1)
        buttons.addWidget(self.back_button)
        buttons.addWidget(self.next_button)
        buttons.addWidget(self.close_button)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(10)
        layout.addLayout(body, stretch=1)
        layout.addLayout(buttons)

        self.steps.setCurrentRow(0)

    def showEvent(self, event):
        super().showEvent(event)
        self._load_skip_checkbox()
        self._place_once()

    def page_text(self) -> str:
        """Plain text of every page, for tests and for reading the whole guide."""
        current = self.steps.currentRow()
        parts = []
        for row in range(self.steps.count()):
            self.steps.setCurrentRow(row)
            parts.append(self.page.toPlainText())
        if current >= 0:
            self.steps.setCurrentRow(current)
        return "\n".join(parts)

    def _show_step(self, row: int) -> None:
        if row < 0 or row >= len(TUTORIAL_STEPS):
            return
        _title, html = TUTORIAL_STEPS[row]
        show_html(self.page, html)
        last = len(TUTORIAL_STEPS) - 1
        self.back_button.setEnabled(row > 0)
        self.next_button.setText("Done" if row == last else "Next")

    def _go_back(self) -> None:
        self.steps.setCurrentRow(max(0, self.steps.currentRow() - 1))

    def _go_next(self) -> None:
        row = self.steps.currentRow()
        if row >= len(TUTORIAL_STEPS) - 1:
            self.close()
            return
        self.steps.setCurrentRow(row + 1)

    def _load_skip_checkbox(self) -> None:
        self.skip_check.blockSignals(True)
        self.skip_check.setChecked(not show_tutorial_on_startup())
        self.skip_check.blockSignals(False)

    def _on_skip_toggled(self, checked: bool) -> None:
        set_show_tutorial_on_startup(not checked)

    def _open_topic(self, url) -> None:
        topic_id = topic_id_from_url(url)
        if topic_id:
            self.topic_requested.emit(topic_id)

    def _place_once(self) -> None:
        parent = self.parentWidget()
        if self._placed or parent is None or not parent.isVisible():
            return
        self._placed = True
        frame = parent.frameGeometry()
        self.move(frame.x() + 36, frame.y() + 36)
