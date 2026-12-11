#!/usr/bin/env python3
"""نقطة تشغيل تطبيق «عاكس» — واجهة عربية لـ scrcpy."""

from __future__ import annotations

import sys

from PySide6.QtCore import QLibraryInfo, QLocale, Qt, QTranslator
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import QApplication

from scrcpy_deck import theme
from scrcpy_deck.core import APP_ID, APP_NAME, APP_VERSION
from scrcpy_deck.window import MainWindow


def _install_arabic_translations(app: QApplication) -> list[QTranslator]:
    """يجعل حوارات Qt القياسية (مثل منتقي الملفات) عربية أيضاً."""
    translators: list[QTranslator] = []
    translations_path = QLibraryInfo.path(QLibraryInfo.LibraryPath.TranslationsPath)
    for name in ("qtbase_ar", "qt_ar"):
        translator = QTranslator(app)
        if translator.load(name, translations_path):
            app.installTranslator(translator)
            translators.append(translator)
    return translators


def main() -> int:
    QGuiApplication.setDesktopFileName(APP_ID)
    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    app.setApplicationDisplayName(APP_NAME)
    app.setApplicationVersion(APP_VERSION)
    app.setOrganizationName("Aakes")
    app.setDesktopFileName(APP_ID)
    app.setStyle("Fusion")
    app.setFont(theme.application_font())
    app.setPalette(theme.dark_palette())
    app.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
    app.setStyleSheet(theme.stylesheet())
    QLocale.setDefault(QLocale(QLocale.Language.Arabic, QLocale.Country.SaudiArabia))

    translators = _install_arabic_translations(app)
    window = MainWindow()
    window.show()
    result = app.exec()
    del translators
    return result


if __name__ == "__main__":
    raise SystemExit(main())
