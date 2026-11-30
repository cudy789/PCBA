"""Startup tutorial, the Help menu, and searchable help."""

import re

from PySide6.QtCore import QUrl
from PySide6.QtGui import QKeySequence

from png_to_gerber.gui.guide_html import topic_id_from_url
from png_to_gerber.gui.help_topics import SECTIONS, TOPICS, TOPICS_BY_ID
from png_to_gerber.gui.help_window import HelpWindow
from png_to_gerber.gui.main_window import MainWindow
from png_to_gerber.gui.tutorial_dialog import TutorialDialog
from png_to_gerber.gui.tutorial_pages import TUTORIAL_STEPS
from png_to_gerber.gui.user_settings import (
    set_show_tutorial_on_startup,
    show_tutorial_on_startup,
)

_TOPIC_LINK = re.compile(r'href="topic:([^"]+)"')


def test_help_menu_opens_the_tutorial_and_the_reference(qtbot):
    win = MainWindow()
    qtbot.addWidget(win)
    win.show()
    titles = [action.text().replace("&", "") for action in win.menuBar().actions()]
    assert titles == ["File", "View", "Help"]
    help_menu = win.menuBar().actions()[-1].menu()
    labels = [action.text().replace("&", "") for action in help_menu.actions()]
    assert labels == ["Tutorial...", "Help topics..."]
    assert win.help_action.shortcut() == QKeySequence("F1")

    win.tutorial_action.trigger()
    guide = win._tutorial
    assert guide is not None and guide.isVisible()
    assert guide.skip_check.text() == "Don't show on startup"
    assert not guide.skip_check.isChecked()

    win.help_action.trigger()
    assert win._help is not None and win._help.isVisible()
    assert win._help.current_topic_id() == "what-this-is"


def test_tutorial_explains_openings_over_copper(qtbot):
    guide = TutorialDialog()
    qtbot.addWidget(guide)
    text = guide.page_text()
    lowered = text.lower()
    assert "a solder mask opening exposes copper only where the two regions overlap." in lowered
    assert "solder mask opening" in lowered
    assert "bright gold" in lowered
    assert "lighter green" in lowered
    assert "bare laminate" in lowered
    guide.steps.setCurrentRow(0)
    assert not guide.back_button.isEnabled()
    guide.steps.setCurrentRow(guide.steps.count() - 1)
    assert guide.next_button.text() == "Done"


def test_done_closes_the_tutorial(qtbot):
    guide = TutorialDialog()
    qtbot.addWidget(guide)
    guide.show()
    guide.steps.setCurrentRow(guide.steps.count() - 1)
    guide.next_button.click()
    assert not guide.isVisible()


def test_dont_show_on_startup_is_remembered_and_the_menu_still_opens_it(qtbot):
    assert show_tutorial_on_startup() is True
    win = MainWindow()
    qtbot.addWidget(win)
    win.show()
    win.offer_startup_tutorial()
    guide = win._tutorial
    assert guide is not None and guide.isVisible()
    guide.skip_check.setChecked(True)
    assert show_tutorial_on_startup() is False
    guide.close()
    win.close()

    again = MainWindow()
    qtbot.addWidget(again)
    again.show()
    again.offer_startup_tutorial()
    assert again._tutorial is None
    again.tutorial_action.trigger()
    assert again._tutorial is not None and again._tutorial.isVisible()
    assert again._tutorial.skip_check.isChecked()
    again._tutorial.skip_check.setChecked(False)
    assert show_tutorial_on_startup() is True


def test_startup_preference_round_trip():
    assert show_tutorial_on_startup() is True
    set_show_tutorial_on_startup(False)
    assert show_tutorial_on_startup() is False
    set_show_tutorial_on_startup(True)
    assert show_tutorial_on_startup() is True


def test_help_search_finds_the_copper_article_and_rejects_noise(qtbot):
    window = HelpWindow()
    qtbot.addWidget(window)
    window.search.setText("solder mask")
    assert window.current_topic_id() == "expose-copper"
    assert "expose-copper" in window.visible_topic_ids()
    page = window.browser.toPlainText()
    assert "A solder mask opening exposes copper only where the two regions overlap." in page
    assert "bright gold" in page
    assert "lighter green" in page

    window.search.setText("GAP closing")
    assert window.current_topic_id() == "matching"
    window.search.setText("eyedropper hex")
    assert window.current_topic_id() == "choosing-a-color"

    window.search.setText("zzzz-not-a-topic")
    assert window.visible_topic_ids() == []
    assert "No matches" in window.browser.toPlainText()
    assert window.status.text().startswith("No topics")

    window.search.clear()
    assert window.visible_topic_ids() == [topic.id for topic in TOPICS]


def test_help_links_open_the_named_article(qtbot):
    window = HelpWindow()
    qtbot.addWidget(window)
    url = QUrl("topic:expose-copper")
    assert topic_id_from_url(url) == "expose-copper"
    window.show_topic("what-this-is")
    window.browser.anchorClicked.emit(url)
    assert window.current_topic_id() == "expose-copper"
    assert window.search.text() == ""


def test_tutorial_link_opens_help_on_that_article(qtbot):
    win = MainWindow()
    qtbot.addWidget(win)
    win.show()
    guide = win.show_tutorial()
    url = QUrl("topic:before-you-order")
    guide.page.anchorClicked.emit(url)
    assert win._help is not None
    assert win._help.isVisible()
    assert win._help.current_topic_id() == "before-you-order"


def test_closing_the_program_closes_the_guide_windows(qtbot):
    win = MainWindow()
    qtbot.addWidget(win)
    win.show()
    guide = win.show_tutorial()
    help_window = win.show_help()
    win.close()
    assert not guide.isVisible()
    assert not help_window.isVisible()


def test_every_help_link_names_a_real_article():
    ids = set(TOPICS_BY_ID)
    assert len(TOPICS) == len(ids)
    assert {topic.section for topic in TOPICS} <= set(SECTIONS)
    linked = []
    for topic in TOPICS:
        linked.extend(_TOPIC_LINK.findall(topic.body))
    for _title, html in TUTORIAL_STEPS:
        linked.extend(_TOPIC_LINK.findall(html))
    assert linked
    assert set(linked) <= ids
    required = {
        "expose-copper",
        "paint-tools",
        "flatten-colors",
        "remove-background",
        "export-gerber",
        "cut-outline",
        "projects",
        "front-and-back",
        "preview-colors",
        "before-you-order",
    }
    assert required <= ids
