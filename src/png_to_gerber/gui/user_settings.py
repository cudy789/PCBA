"""Small preferences saved for this user, such as the startup tutorial."""

from __future__ import annotations

import os
from pathlib import Path

from PySide6.QtCore import QSettings

_ORG = "png-to-gerber"
_APP = "settings"
_SHOW_TUTORIAL = "help/showTutorialOnStartup"

_TRUE = {"1", "true", "yes", "on"}
_FALSE = {"0", "false", "no", "off"}


def user_settings() -> QSettings:
    """Ini file for this app.

    Tests set PNG_TO_GERBER_SETTINGS to a private file so they never write
    the preferences of the person running them.
    """
    override = os.environ.get("PNG_TO_GERBER_SETTINGS")
    if override:
        settings = QSettings(str(Path(override)), QSettings.Format.IniFormat)
    else:
        settings = QSettings(
            QSettings.Format.IniFormat,
            QSettings.Scope.UserScope,
            _ORG,
            _APP,
        )
    settings.setFallbacksEnabled(False)
    return settings


def _as_bool(value: object, default: bool) -> bool:
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return bool(value)
    if value is None:
        return default
    text = str(value).strip().lower()
    if text in _TRUE:
        return True
    if text in _FALSE:
        return False
    return default


def show_tutorial_on_startup() -> bool:
    """True until the user ticks Don't show on startup."""
    settings = user_settings()
    return _as_bool(settings.value(_SHOW_TUTORIAL, True), True)


def set_show_tutorial_on_startup(show: bool) -> None:
    settings = user_settings()
    settings.setValue(_SHOW_TUTORIAL, bool(show))
    settings.sync()
