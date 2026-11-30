"""Shared HTML helpers for the tutorial and the help window.

Qt's text widget understands a small subset of HTML. The helpers stay inside
that subset so the same pages render on Windows and Linux.
"""

from __future__ import annotations

from PySide6.QtCore import QUrl
from PySide6.QtWidgets import QTextBrowser

DOCUMENT_CSS = """
h2 { color: #ffffff; font-size: 18px; }
h3 { color: #d7d7e2; font-size: 15px; }
p { color: #ececf1; }
li { color: #ececf1; }
a { color: #9db0ff; }
"""

BROWSER_STYLE = """
QTextBrowser {
    background: #252529;
    color: #ececf1;
    border: 1px solid #3f3f48;
}
"""


def link(topic_id: str, label: str) -> str:
    """A help link. The windows open `topic_id` instead of a web page."""
    return f'<a href="topic:{topic_id}">{label}</a>'


def bullets(items: list[str]) -> str:
    body = "".join(f"<li>{item}</li>" for item in items)
    return f"<ul>{body}</ul>"


def numbered(items: list[str]) -> str:
    body = "".join(f"<li>{item}</li>" for item in items)
    return f"<ol>{body}</ol>"


def note(html: str) -> str:
    """A shaded callout. `html` is a fragment, usually one paragraph."""
    return (
        '<table width="100%" cellpadding="10" cellspacing="0">'
        f'<tr><td bgcolor="#2a3148">{html}</td></tr></table><p></p>'
    )


def stack_diagram() -> str:
    """Finished board, from the legend ink down to the laminate."""
    rows = (
        ("#f2f2f2", "#221800", "Silkscreen", "Legend ink, printed above the solder mask. Usually white."),
        (
            "#1f8a4c",
            "#ffffff",
            "Solder mask opening",
            "Solder mask removed. Copper that overlaps the opening is exposed.",
        ),
        (
            "#da8c1e",
            "#221800",
            "Copper",
            "Metal foil. Exposed only where a solder mask opening overlaps it.",
        ),
        (
            "#c4b078",
            "#221800",
            "Laminate",
            "Board substrate. Visible through an opening that has no copper.",
        ),
    )
    body = []
    for background, foreground, title, detail in rows:
        body.append(
            "<tr><td "
            f'bgcolor="{background}"><font color="{foreground}"><b>{title}</b>'
            f" — {detail}</font></td></tr>"
        )
    return (
        '<table width="100%" cellpadding="8" cellspacing="4">'
        + "".join(body)
        + "</table><p></p>"
    )


def see_also(items: list[tuple[str, str]]) -> str:
    links = "".join(f"<li>{link(topic_id, label)}</li>" for topic_id, label in items)
    return f"<h3>See also</h3><ul>{links}</ul>"


def show_html(browser: QTextBrowser, html: str) -> None:
    document = browser.document()
    document.setDefaultStyleSheet(DOCUMENT_CSS)
    browser.setHtml(html)
    document.setDocumentMargin(12)


def topic_id_from_url(url: QUrl) -> str | None:
    """Return the help topic id from a `topic:` link, if that is what `url` is."""
    if url.scheme() != "topic":
        return None
    candidate = url.path().lstrip("/")
    if not candidate:
        candidate = url.authority()
    if not candidate:
        text = url.toString()
        if ":" in text:
            candidate = text.split(":", 1)[1].lstrip("/")
    return candidate or None
