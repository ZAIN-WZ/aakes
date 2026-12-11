"""الهوية البصرية: الألوان، الخطوط، الأيقونات وقواعد Qt Style Sheets."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from PySide6.QtCore import QRectF, QSize, Qt
from PySide6.QtGui import (
    QColor,
    QFont,
    QFontDatabase,
    QIcon,
    QPainter,
    QPalette,
    QPixmap,
)
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import QApplication

from .core import ASSETS_DIR

# ────────────────────────────── الألوان ──────────────────────────────
BG = "#070A11"
BG_SOFT = "#0A0F19"
SURFACE = "#0E1522"
SURFACE_RAISED = "#111A2A"
BORDER = "#1B2638"
BORDER_SOFT = "#162031"
TEXT = "#F2F6FD"
TEXT_SOFT = "#C8D3E3"
MUTED = "#8D9BB2"
DIM = "#5F6E86"
CYAN = "#42E2D0"
VIOLET = "#8C7DFF"
AMBER = "#FFB85F"
GREEN = "#4CE3A5"
RED = "#FF6B7B"
INK = "#061016"

ACCENTS = {
    "cyan": CYAN,
    "violet": VIOLET,
    "amber": AMBER,
    "green": GREEN,
    "red": RED,
}


# ────────────────────────────── الخطوط ──────────────────────────────
def _pick_family(candidates: tuple[str, ...], fallback: str) -> str:
    families = set(QFontDatabase.families())
    for family in candidates:
        if family in families:
            return family
    return fallback


def ui_font_family() -> str:
    return _pick_family(
        ("Vazirmatn", "Noto Sans Arabic", "Droid Arabic Kufi", "Noto Naskh Arabic", "DejaVu Sans"),
        "Sans Serif",
    )


def mono_font_family() -> str:
    return _pick_family(
        ("Hack", "JetBrains Mono", "Fira Code", "Cascadia Mono", "DejaVu Sans Mono", "Monospace"),
        "Monospace",
    )


def application_font() -> QFont:
    font = QFont(ui_font_family())
    font.setPointSizeF(10.5)
    font.setStyleStrategy(QFont.StyleStrategy.PreferAntialias)
    return font


def dark_palette() -> QPalette:
    palette = QPalette()
    palette.setColor(QPalette.ColorRole.Window, QColor(BG))
    palette.setColor(QPalette.ColorRole.WindowText, QColor(TEXT))
    palette.setColor(QPalette.ColorRole.Base, QColor("#0A111D"))
    palette.setColor(QPalette.ColorRole.AlternateBase, QColor(SURFACE))
    palette.setColor(QPalette.ColorRole.ToolTipBase, QColor("#182235"))
    palette.setColor(QPalette.ColorRole.ToolTipText, QColor(TEXT))
    palette.setColor(QPalette.ColorRole.Text, QColor(TEXT))
    palette.setColor(QPalette.ColorRole.Button, QColor(SURFACE))
    palette.setColor(QPalette.ColorRole.ButtonText, QColor(TEXT))
    palette.setColor(QPalette.ColorRole.BrightText, QColor("#FFFFFF"))
    palette.setColor(QPalette.ColorRole.Link, QColor(CYAN))
    palette.setColor(QPalette.ColorRole.Highlight, QColor("#2B8F88"))
    palette.setColor(QPalette.ColorRole.HighlightedText, QColor("#02110E"))
    palette.setColor(QPalette.ColorRole.PlaceholderText, QColor("#53637B"))
    disabled = QColor("#56657D")
    for role in (
        QPalette.ColorRole.WindowText,
        QPalette.ColorRole.Text,
        QPalette.ColorRole.ButtonText,
    ):
        palette.setColor(QPalette.ColorGroup.Disabled, role, disabled)
    return palette


# ────────────────────────────── الأيقونات ──────────────────────────────
def _dpr() -> float:
    app = QApplication.instance()
    if app and app.primaryScreen():
        return float(app.primaryScreen().devicePixelRatio())
    return 1.0


@lru_cache(maxsize=256)
def svg_pixmap(name: str, color: str | None = None, size: int = 20) -> QPixmap:
    path = ASSETS_DIR / "icons" / f"{name}.svg"
    renderer = QSvgRenderer(str(path))
    ratio = max(1.0, _dpr())
    px_size = max(1, int(round(size * ratio)))
    pixmap = QPixmap(px_size, px_size)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    renderer.render(painter, QRectF(0, 0, px_size, px_size))
    painter.end()
    if color:
        tinted = QPixmap(px_size, px_size)
        tinted.fill(Qt.GlobalColor.transparent)
        tint_painter = QPainter(tinted)
        tint_painter.drawPixmap(0, 0, pixmap)
        tint_painter.setCompositionMode(QPainter.CompositionMode.CompositionMode_SourceIn)
        tint_painter.fillRect(tinted.rect(), QColor(color))
        tint_painter.end()
        pixmap = tinted
    pixmap.setDevicePixelRatio(ratio)
    return pixmap


def svg_icon(name: str, color: str | None = None, size: int = 20) -> QIcon:
    return QIcon(svg_pixmap(name, color, size))


@lru_cache(maxsize=16)
def logo_pixmap(size: int = 40) -> QPixmap:
    renderer = QSvgRenderer(str(ASSETS_DIR / "app-icon.svg"))
    ratio = max(1.0, _dpr())
    px_size = max(1, int(round(size * ratio)))
    pixmap = QPixmap(px_size, px_size)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    renderer.render(painter, QRectF(0, 0, px_size, px_size))
    painter.end()
    pixmap.setDevicePixelRatio(ratio)
    return pixmap


@lru_cache(maxsize=2)
def app_icon() -> QIcon:
    icon = QIcon()
    for size in (16, 24, 32, 48, 64, 128, 256):
        renderer = QSvgRenderer(str(ASSETS_DIR / "app-icon.svg"))
        pixmap = QPixmap(size, size)
        pixmap.fill(Qt.GlobalColor.transparent)
        painter = QPainter(pixmap)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        renderer.render(painter, QRectF(0, 0, size, size))
        painter.end()
        icon.addPixmap(pixmap)
    return icon


# ────────────────────────────── الأنماط ──────────────────────────────
STYLESHEET = """
QWidget {
    color: #F2F6FD;
    font-size: 13px;
}
QMainWindow, QDialog {
    background-color: #080C14;
}
QDialog#SettingsDialog {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:1,
        stop:0 #0C1220, stop:0.55 #090E18, stop:1 #070B12);
}
QDialog QLabel {
    background: transparent;
}
QLabel {
    background: transparent;
}
QToolTip {
    background-color: #182235;
    color: #EAF1FA;
    border: 1px solid #2A3952;
    border-radius: 8px;
    padding: 6px 10px;
    font-size: 11px;
}
QFrame#Header {
    background: transparent;
}
QLabel#BrandTitle {
    font-size: 22px;
    font-weight: 800;
    color: #F6F9FE;
}
QLabel#BrandSubtitle {
    font-size: 10px;
    color: #6F7F98;
}
QLabel#HeroTitle {
    font-size: 28px;
    font-weight: 800;
    color: #F4F8FE;
}
QLabel#HeroAccent {
    font-size: 28px;
    font-weight: 800;
    color: #4EE5D3;
}
QLabel#HeroSubtitle {
    font-size: 12px;
    color: #8494AC;
}
QLabel#HeroBadge {
    color: #7F91AA;
    font-size: 10px;
    font-weight: 600;
    background-color: rgba(255, 255, 255, 0.032);
    border: 1px solid #202D42;
    border-radius: 10px;
    padding: 4px 10px;
}
QLabel#StatusText {
    font-size: 11px;
    font-weight: 600;
}
QLabel#CardTitle {
    font-size: 16px;
    font-weight: 700;
    color: #F1F6FC;
}
QLabel#CardSubtitle {
    font-size: 11px;
    color: #8493A9;
    line-height: 1.5;
}
QLabel#KeyBadge {
    color: #8292AA;
    font-family: "@MONO@";
    font-size: 10px;
    font-weight: 600;
    background-color: rgba(255, 255, 255, 0.028);
    border: 1px solid #243149;
    border-radius: 8px;
    padding: 2px 7px;
}
QLabel#PreferredBadge {
    color: #CFC8FF;
    font-size: 9px;
    font-weight: 600;
    background-color: rgba(140, 125, 255, 0.10);
    border: 1px solid rgba(140, 125, 255, 0.24);
    border-radius: 8px;
    padding: 2px 7px;
}
QLabel#CommandText {
    color: #95A7C0;
    font-family: "@MONO@";
    font-size: 10px;
}
QLabel#DeviceName {
    font-size: 14px;
    font-weight: 700;
    color: #F0F5FD;
}
QLabel#DeviceDetails {
    font-size: 11px;
    color: #8292A9;
}
QLabel#DeviceCaption {
    font-size: 9px;
    font-weight: 700;
    color: #62728A;
}
QLabel#SwitchLabel {
    font-size: 10px;
    font-weight: 600;
    color: #8E9DB3;
}
QLabel#ConsoleTitle {
    font-size: 12px;
    font-weight: 700;
    color: #C9D5E7;
}
QLabel#ConsoleHint {
    font-size: 10px;
    color: #5E6E86;
}
QLabel#ErrorHint {
    color: #FF8A96;
    font-size: 11px;
}
QLabel#SectionTitle {
    font-size: 14px;
    font-weight: 700;
    color: #EEF4FC;
}
QLabel#SectionDescription {
    font-size: 11px;
    color: #7F8FA7;
}
QLabel#FieldLabel {
    font-size: 11px;
    font-weight: 600;
    color: #B8C5D8;
}
QLabel#OptionTitle {
    font-size: 11px;
    font-weight: 600;
    color: #D3DFEF;
}
QLabel#OptionDescription {
    font-size: 10px;
    color: #7B8BA2;
}
QLabel#StatusCaption {
    font-size: 10px;
    color: #7788A0;
}
QLabel#PathStatus {
    font-size: 10px;
    color: #7C8CA3;
}
QLabel#DialogTitle {
    font-size: 21px;
    font-weight: 800;
    color: #F4F8FE;
}
QLabel#DialogSubtitle {
    font-size: 11px;
    color: #8494AC;
}
QLabel#AboutText {
    color: #8C9BB2;
    font-size: 11px;
}
QLabel#ShortcutText {
    color: #A7B6CB;
    font-size: 11px;
}
QLabel#ToastText {
    color: #EAF2FC;
    font-size: 11px;
    font-weight: 600;
}

QFrame#PresetCard {
    background-color: #0E1624;
    border: 1px solid #1B273A;
    border-radius: 18px;
}
QFrame#PresetCard[hovered="true"] {
    background-color: #101A2B;
    border-color: #2A3A53;
}
QFrame#PresetCard[accent="cyan"][hovered="true"] { border-color: #2F8C85; }
QFrame#PresetCard[accent="violet"][hovered="true"] { border-color: #5D51B8; }
QFrame#PresetCard[accent="amber"][hovered="true"] { border-color: #9A6B33; }
QFrame#PresetCard[active="true"][accent="cyan"] { border-color: #38C9B9; background-color: #0C191F; }
QFrame#PresetCard[active="true"][accent="violet"] { border-color: #7A6BF0; background-color: #121328; }
QFrame#PresetCard[active="true"][accent="amber"] { border-color: #E8A44F; background-color: #1A150F; }

QFrame#IconTile {
    border-radius: 13px;
}
QFrame#IconTile[accent="cyan"] {
    background-color: rgba(66, 226, 208, 0.10);
    border: 1px solid rgba(66, 226, 208, 0.16);
}
QFrame#IconTile[accent="violet"] {
    background-color: rgba(140, 125, 255, 0.10);
    border: 1px solid rgba(140, 125, 255, 0.17);
}
QFrame#IconTile[accent="amber"] {
    background-color: rgba(255, 184, 95, 0.10);
    border: 1px solid rgba(255, 184, 95, 0.17);
}
QFrame#IconTile[accent="green"] {
    background-color: rgba(76, 227, 165, 0.08);
    border: 1px solid rgba(76, 227, 165, 0.16);
}
QFrame#IconTile[accent="muted"] {
    background-color: rgba(255, 255, 255, 0.035);
    border: 1px solid rgba(255, 255, 255, 0.06);
}

QFrame#CommandChip {
    background-color: rgba(4, 9, 17, 0.66);
    border: 1px solid #1A2537;
    border-radius: 9px;
}
QFrame#CommandChip:hover {
    border-color: #26354C;
}

QPushButton#RunButton {
    border: none;
    border-radius: 10px;
    padding: 0 12px;
    font-size: 11px;
    font-weight: 700;
    color: #05110E;
}
QPushButton#RunButton[accent="cyan"] { background-color: #43E2D0; }
QPushButton#RunButton[accent="violet"] { background-color: #8D7EFF; color: #0B081E; }
QPushButton#RunButton[accent="amber"] { background-color: #FFB85F; color: #1B1002; }
QPushButton#RunButton[accent="cyan"]:hover { background-color: #70F0E1; }
QPushButton#RunButton[accent="violet"]:hover { background-color: #A79BFF; }
QPushButton#RunButton[accent="amber"]:hover { background-color: #FFCA84; }
QPushButton#RunButton:pressed { padding-top: 2px; }
QPushButton#RunButton:disabled {
    background-color: #192334;
    color: #61718A;
}
QPushButton#RunButton[state="stop"] {
    background-color: #FF6B7B;
    color: #20060B;
}
QPushButton#RunButton[state="stop"]:hover { background-color: #FF8D99; }
QPushButton#RunButton[state="stop"]:disabled { background-color: #392029; color: #9E7480; }

QPushButton#PrimaryButton {
    background-color: #43E2D0;
    color: #041310;
    border: none;
    border-radius: 10px;
    padding: 10px 22px;
    font-size: 12px;
    font-weight: 700;
}
QPushButton#PrimaryButton:hover { background-color: #6EF0E0; }
QPushButton#PrimaryButton:pressed { background-color: #31BDAE; }

QPushButton#GhostButton {
    background-color: rgba(255, 255, 255, 0.035);
    color: #C9D5E6;
    border: 1px solid #223048;
    border-radius: 10px;
    padding: 10px 20px;
    font-size: 12px;
    font-weight: 600;
}
QPushButton#GhostButton:hover {
    background-color: rgba(255, 255, 255, 0.07);
    border-color: #314360;
}
QPushButton#GhostButton:pressed { background-color: rgba(255, 255, 255, 0.025); }

QPushButton#TinyGhostButton {
    background-color: transparent;
    color: #93A2B8;
    border: 1px solid #223048;
    border-radius: 8px;
    padding: 5px 10px;
    font-size: 10px;
    font-weight: 600;
}
QPushButton#TinyGhostButton:hover {
    color: #D7E2F1;
    border-color: #344862;
    background-color: rgba(255, 255, 255, 0.04);
}
QPushButton#DangerTinyButton {
    background-color: rgba(255, 107, 123, 0.08);
    color: #FF98A3;
    border: 1px solid rgba(255, 107, 123, 0.19);
    border-radius: 8px;
    padding: 5px 10px;
    font-size: 10px;
    font-weight: 600;
}
QPushButton#DangerTinyButton:hover {
    background-color: rgba(255, 107, 123, 0.15);
}

QToolButton#IconButton {
    background-color: rgba(255, 255, 255, 0.032);
    border: 1px solid rgba(255, 255, 255, 0.065);
    border-radius: 10px;
}
QToolButton#IconButton:hover {
    background-color: rgba(255, 255, 255, 0.075);
    border-color: rgba(255, 255, 255, 0.13);
}
QToolButton#IconButton:pressed {
    background-color: rgba(255, 255, 255, 0.02);
}
QToolButton#IconButton:disabled {
    background-color: rgba(255, 255, 255, 0.018);
    border-color: rgba(255, 255, 255, 0.035);
}
QToolButton#ChipButton {
    background: transparent;
    border: none;
    border-radius: 7px;
}
QToolButton#ChipButton:hover {
    background-color: rgba(255, 255, 255, 0.075);
}
QToolButton#ChipButton:pressed {
    background-color: rgba(255, 255, 255, 0.03);
}

QFrame#DeviceCard {
    background-color: rgba(14, 21, 34, 0.84);
    border: 1px solid #1B2638;
    border-radius: 16px;
}
QFrame#DeviceCard[connected="true"] {
    border-color: #1E3B3C;
}
QFrame#DeviceCard[connected="false"] {
    border-color: #1B2638;
}
QFrame#ControlDeck {
    background-color: rgba(12, 18, 30, 0.82);
    border: 1px solid #1A2638;
    border-radius: 14px;
}
QFrame#DeckDivider {
    background-color: #1A2638;
    border: none;
}
QLabel#SessionState {
    font-size: 11px;
    font-weight: 700;
    color: #D9E4F3;
}
QLabel#SessionHint {
    font-size: 9px;
    color: #66768E;
}
QLabel#DeckSectionLabel {
    font-size: 9px;
    font-weight: 800;
    color: #6C7C93;
}
QLabel#DeckSmallLabel {
    font-size: 9px;
    color: #7C8CA3;
}
QLabel#DeckHint {
    font-size: 9px;
    color: #56657B;
}
QLabel#RecordChip {
    background-color: rgba(255, 107, 123, 0.10);
    border: 1px solid rgba(255, 107, 123, 0.24);
    border-radius: 8px;
    padding: 2px 7px;
    font-size: 9px;
    font-weight: 700;
    color: #FF9AA5;
}
QPushButton#LiveChip,
QPushButton#StartupChip,
QPushButton#DeckChip {
    background-color: rgba(255, 255, 255, 0.032);
    border: 1px solid rgba(255, 255, 255, 0.07);
    border-radius: 8px;
    padding: 0 9px;
    color: #B9C7DA;
    font-size: 10px;
    font-weight: 600;
}
QPushButton#LiveChip:hover,
QPushButton#StartupChip:hover,
QPushButton#DeckChip:hover {
    background-color: rgba(255, 255, 255, 0.075);
    border-color: rgba(255, 255, 255, 0.13);
    color: #EDF4FD;
}
QPushButton#LiveChip:checked {
    background-color: rgba(66, 226, 208, 0.13);
    border-color: rgba(66, 226, 208, 0.34);
    color: #D9FBF6;
}
QPushButton#StartupChip:checked {
    background-color: rgba(140, 125, 255, 0.13);
    border-color: rgba(140, 125, 255, 0.32);
    color: #E4DFFF;
}
QPushButton#LiveChip:disabled,
QPushButton#StartupChip:disabled,
QPushButton#DeckChip:disabled {
    background-color: rgba(255, 255, 255, 0.016);
    border-color: rgba(255, 255, 255, 0.035);
    color: #526176;
}
QPushButton#StartDeckButton {
    background-color: #42E2D0;
    border: 1px solid #62F0E0;
    border-radius: 9px;
    color: #061016;
    font-size: 11px;
    font-weight: 800;
    padding: 0 14px;
}
QPushButton#StartDeckButton:hover {
    background-color: #5AEDDC;
}
QPushButton#StartDeckButton:disabled {
    background-color: #1E3B3C;
    border-color: #24494A;
    color: #5B7B7C;
}
QPushButton#StopDeckButton {
    background-color: rgba(255, 107, 123, 0.10);
    border: 1px solid rgba(255, 107, 123, 0.28);
    border-radius: 9px;
    color: #FF9AA5;
    font-size: 11px;
    font-weight: 800;
    padding: 0 14px;
}
QPushButton#StopDeckButton:hover {
    background-color: rgba(255, 107, 123, 0.18);
    color: #FFB7BF;
}
QComboBox#DeckCombo {
    background-color: #09101B;
    border: 1px solid #1D2A40;
    border-radius: 8px;
    color: #DDE7F5;
    padding: 3px 8px;
    font-size: 10px;
}
QComboBox#DeckCombo:hover {
    border-color: #2B3C57;
}
QComboBox#DeckCombo::drop-down {
    border: none;
    width: 18px;
}
QLineEdit#DeckPath {
    padding: 3px 9px;
    font-size: 10px;
}
QFrame#StatusPill {
    background-color: rgba(255, 255, 255, 0.035);
    border: 1px solid #202D42;
    border-radius: 12px;
}
QFrame#StatusPill[state="ready"] {
    background-color: rgba(76, 227, 165, 0.055);
    border-color: rgba(76, 227, 165, 0.14);
}
QFrame#StatusPill[state="running"] {
    background-color: rgba(66, 226, 208, 0.07);
    border-color: rgba(66, 226, 208, 0.18);
}
QFrame#StatusPill[state="error"] {
    background-color: rgba(255, 107, 123, 0.07);
    border-color: rgba(255, 107, 123, 0.16);
}
QFrame#StatusPill[state="warning"] {
    background-color: rgba(255, 184, 95, 0.06);
    border-color: rgba(255, 184, 95, 0.15);
}

QFrame#WarningBanner {
    background-color: rgba(255, 184, 95, 0.065);
    border: 1px solid rgba(255, 184, 95, 0.20);
    border-radius: 12px;
}
QLabel#WarningText {
    color: #F2C88D;
    font-size: 11px;
}
QFrame#ConsoleCard {
    background-color: rgba(9, 14, 23, 0.86);
    border: 1px solid #192538;
    border-radius: 16px;
}
QTextEdit#ConsoleText {
    background: transparent;
    border: none;
    color: #94A5BD;
    selection-background-color: #27445C;
    selection-color: #F2F7FF;
}
QFrame#Toast {
    background-color: rgba(19, 30, 47, 0.97);
    border: 1px solid #2A3C57;
    border-radius: 12px;
}
QFrame#Toast[tone="error"] {
    background-color: rgba(40, 19, 25, 0.98);
    border-color: rgba(255, 107, 123, 0.32);
}
QFrame#Toast[tone="ok"] {
    border-color: rgba(76, 227, 165, 0.26);
}

QLineEdit {
    background-color: #09101B;
    border: 1px solid #1D2A40;
    border-radius: 9px;
    padding: 8px 11px;
    color: #E6EEF9;
    font-family: "@MONO@";
    font-size: 10px;
    selection-background-color: #27505B;
    selection-color: #F5FAFF;
}
QLineEdit:hover {
    border-color: #263650;
}
QLineEdit:focus {
    border-color: #3AB8AD;
    background-color: #0A121E;
}
QLineEdit:disabled {
    color: #5D6D84;
    background-color: #0A1019;
}

QTabWidget::pane {
    border: 1px solid #1A2638;
    border-radius: 13px;
    background-color: rgba(12, 18, 30, 0.62);
    top: -1px;
}
QTabBar::tab {
    background: transparent;
    color: #8493A9;
    padding: 8px 16px;
    border-radius: 8px;
    margin: 0 2px 8px 2px;
    font-size: 11px;
    font-weight: 600;
}
QTabBar::tab:selected {
    color: #F2F7FE;
    background-color: rgba(255, 255, 255, 0.055);
}
QTabBar::tab:hover:!selected {
    color: #C6D2E3;
}

QScrollBar:vertical {
    background: transparent;
    width: 8px;
    margin: 7px 2px 7px 2px;
}
QScrollBar::handle:vertical {
    background: #243149;
    min-height: 24px;
    border-radius: 4px;
}
QScrollBar::handle:vertical:hover {
    background: #31415E;
}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
    height: 0px;
}
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {
    background: transparent;
}
QScrollBar:horizontal {
    background: transparent;
    height: 8px;
    margin: 2px 7px;
}
QScrollBar::handle:horizontal {
    background: #243149;
    min-width: 24px;
    border-radius: 4px;
}
QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {
    width: 0px;
}

QScrollArea {
    background: transparent;
    border: none;
}
QScrollArea > QWidget > QWidget {
    background: transparent;
}
QMessageBox {
    background-color: #0C121E;
}
QMessageBox QLabel {
    color: #E9F0FA;
    font-size: 12px;
}
QFileDialog {
    background-color: #080C14;
}
QFileDialog QListView, QFileDialog QTreeView {
    background-color: #09101B;
    border: 1px solid #1D2A40;
    border-radius: 8px;
    outline: none;
}
QFileDialog QListView::item:selected, QFileDialog QTreeView::item:selected {
    background-color: #1B3B3C;
    color: #EAF8F6;
}
QFileDialog QHeaderView::section {
    background-color: #0D1523;
    color: #A7B5C9;
    border: none;
    padding: 5px;
}
QFileDialog QToolButton {
    background-color: transparent;
    border: none;
    border-radius: 6px;
    padding: 3px;
}
QFileDialog QToolButton:hover {
    background-color: rgba(255, 255, 255, 0.07);
}
QFileDialog QComboBox, QComboBox {
    background-color: #09101B;
    border: 1px solid #1D2A40;
    border-radius: 8px;
    color: #DDE7F5;
    padding: 5px 9px;
    min-height: 20px;
}
QComboBox:hover { border-color: #2B3C57; }
QComboBox QAbstractItemView {
    background-color: #0B1320;
    border: 1px solid #24344D;
    selection-background-color: #1C3A3B;
    color: #DDE7F5;
    outline: none;
}
"""


def stylesheet() -> str:
    return STYLESHEET.replace("@MONO@", mono_font_family())
