"""مكوّنات الواجهة المخصّصة: البطاقات، الهاتف، السجل، والحركات الصغيرة."""

from __future__ import annotations

import html
import re
from typing import Callable

from PySide6.QtCore import (
    QEasingCurve,
    QPoint,
    QPropertyAnimation,
    QRectF,
    QSignalBlocker,
    QSize,
    Qt,
    QTimer,
    QVariantAnimation,
    Signal,
)
from PySide6.QtGui import (
    QColor,
    QCursor,
    QFont,
    QFontMetrics,
    QIcon,
    QPainter,
    QPen,
    QPixmap,
        QTextCursor,
    QTransform,
)
from PySide6.QtWidgets import (
    QAbstractButton,
    QApplication,
    QComboBox,
    QFrame,
    QGraphicsDropShadowEffect,
    QGraphicsOpacityEffect,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QSizePolicy,
    QTextEdit,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from . import theme
from .core import AdvancedOptions, Device, Preset


def repolish(widget: QWidget) -> None:
    style = widget.style()
    style.unpolish(widget)
    style.polish(widget)
    widget.update()


def icon_button(
    icon_name: str,
    tooltip: str,
    color: str = theme.MUTED,
    button_size: int = 34,
    icon_size: int = 17,
    object_name: str = "IconButton",
) -> QToolButton:
    button = QToolButton()
    button.setObjectName(object_name)
    button.setIcon(theme.svg_icon(icon_name, color, icon_size))
    button.setIconSize(QSize(icon_size, icon_size))
    button.setFixedSize(button_size, button_size)
    button.setCursor(Qt.CursorShape.PointingHandCursor)
    button.setToolTip(tooltip)
    return button


class ElidedLabel(QLabel):
    """نصّ عربي/تقني يتقلّص بأناقة عند ضيق المساحة."""

    def __init__(self, parent: QWidget | None = None, tooltip: bool = True):
        super().__init__(parent)
        self._full_text = ""
        self._show_tooltip = tooltip
        self.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        self.setMinimumWidth(0)

    def set_full_text(self, text: str) -> None:
        self._full_text = text
        if self._show_tooltip:
            self.setToolTip(text)
        self._refresh_elide()

    def full_text(self) -> str:
        return self._full_text

    def _refresh_elide(self) -> None:
        width = max(0, self.width() - 2)
        if width <= 0:
            super().setText(self._full_text)
            return
        elided = self.fontMetrics().elidedText(
            self._full_text, Qt.TextElideMode.ElideRight, width
        )
        super().setText(elided)

    def resizeEvent(self, event) -> None:  # type: ignore[no-untyped-def]
        super().resizeEvent(event)
        self._refresh_elide()


class PulseDot(QWidget):
    def __init__(self, parent: QWidget | None = None, size: int = 16):
        super().__init__(parent)
        self.setFixedSize(size, size)
        self._state = "muted"
        self._progress = 0.0
        self._animation = QVariantAnimation(self)
        self._animation.setStartValue(0.0)
        self._animation.setEndValue(1.0)
        self._animation.setDuration(1400)
        self._animation.setLoopCount(-1)
        self._animation.setEasingCurve(QEasingCurve.Type.InOutSine)
        self._animation.valueChanged.connect(self._on_animation)

    def _on_animation(self, value: object) -> None:
        self._progress = float(value)
        self.update()

    def set_state(self, state: str) -> None:
        self._state = state
        if state == "running":
            if self._animation.state() != QVariantAnimation.State.Running:
                self._animation.start()
        else:
            self._animation.stop()
            self._progress = 0.0
        self.update()

    def _color(self) -> QColor:
        return {
            "ready": QColor(theme.GREEN),
            "running": QColor(theme.CYAN),
            "warning": QColor(theme.AMBER),
            "error": QColor(theme.RED),
            "muted": QColor(theme.DIM),
        }.get(self._state, QColor(theme.DIM))

    def paintEvent(self, event) -> None:  # type: ignore[no-untyped-def]
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        color = self._color()
        center = self.rect().center()
        if self._state == "running":
            halo = QColor(color)
            halo.setAlphaF(0.30 * (1.0 - self._progress))
            radius = 3.0 + 4.4 * self._progress
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(halo)
            painter.drawEllipse(center, radius, radius)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(color)
        painter.drawEllipse(center, 3.1, 3.1)
        painter.end()


class StatusPill(QFrame):
    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self.setObjectName("StatusPill")
        self.setProperty("state", "ready")
        self.setFixedHeight(27)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(10, 0, 11, 0)
        layout.setSpacing(7)
        self.dot = PulseDot(self, 14)
        self.label = QLabel("جاهز")
        self.label.setObjectName("StatusText")
        layout.addWidget(self.dot)
        layout.addWidget(self.label)

    def set_status(self, text: str, state: str = "ready", tooltip: str = "") -> None:
        self.label.setText(text)
        self.dot.set_state(state)
        self.setProperty("state", state)
        colors = {
            "ready": theme.GREEN,
            "running": theme.CYAN,
            "warning": theme.AMBER,
            "error": theme.RED,
            "muted": theme.MUTED,
        }
        self.label.setStyleSheet(
            f"color: {colors.get(state, theme.MUTED)}; font-size: 11px; font-weight: 700;"
        )
        self.setToolTip(tooltip)
        repolish(self)


class Switch(QAbstractButton):
    """مفتاح تبديل صغير مرسوم بالكامل، بحركة ناعمة."""

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self.setCheckable(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFixedSize(40, 22)
        self._position = 0.0
        self._animation = QVariantAnimation(self)
        self._animation.setDuration(150)
        self._animation.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._animation.valueChanged.connect(self._on_animated)
        self.toggled.connect(self._animate)
        self.setAttribute(Qt.WidgetAttribute.WA_Hover, True)

    def jump_to(self, checked: bool) -> None:
        self._position = 1.0 if checked else 0.0
        self.update()

    def _animate(self, checked: bool) -> None:
        self._animation.stop()
        self._animation.setStartValue(self._position)
        self._animation.setEndValue(1.0 if checked else 0.0)
        self._animation.start()

    def _on_animated(self, value: object) -> None:
        self._position = float(value)
        self.update()

    def paintEvent(self, event) -> None:  # type: ignore[no-untyped-def]
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        track_on = QColor(theme.CYAN)
        track_off = QColor("#273449")
        if self.underMouse():
            track_off = QColor("#304059")
        track = QColor(
            int(track_off.red() + (track_on.red() - track_off.red()) * self._position),
            int(track_off.green() + (track_on.green() - track_off.green()) * self._position),
            int(track_off.blue() + (track_on.blue() - track_off.blue()) * self._position),
        )
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(track)
        painter.drawRoundedRect(QRectF(0, 1, 40, 20), 10, 10)
        knob_x = 3.0 + self._position * 18.0
        painter.setBrush(QColor("#F7FBFF"))
        painter.drawEllipse(QRectF(knob_x, 3, 16, 16))
        painter.end()

    def enterEvent(self, event) -> None:  # type: ignore[no-untyped-def]
        super().enterEvent(event)
        self.update()

    def leaveEvent(self, event) -> None:  # type: ignore[no-untyped-def]
        super().leaveEvent(event)
        self.update()


class IconTile(QFrame):
    def __init__(self, icon_name: str, accent: str = "cyan", parent: QWidget | None = None):
        super().__init__(parent)
        self.setObjectName("IconTile")
        self.setFixedSize(44, 44)
        self.setProperty("accent", accent)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        self.icon_label = QLabel()
        self.icon_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self.icon_label)
        self.set_icon(icon_name, accent)

    def set_icon(self, icon_name: str, accent: str) -> None:
        color = {
            "cyan": theme.CYAN,
            "violet": theme.VIOLET,
            "amber": theme.AMBER,
            "green": theme.GREEN,
            "muted": theme.MUTED,
        }.get(accent, theme.CYAN)
        self.icon_label.setPixmap(theme.svg_pixmap(icon_name, color, 22))
        self.setProperty("accent", accent)
        repolish(self)


class CommandChip(QFrame):
    copied = Signal()

    def __init__(self, command: str, parent: QWidget | None = None):
        super().__init__(parent)
        self.setObjectName("CommandChip")
        self._command = command
        self.setAttribute(Qt.WidgetAttribute.WA_NoMousePropagation, True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setToolTip("انقر لنسخ الأمر")
        self.setLayoutDirection(Qt.LayoutDirection.LeftToRight)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(9, 0, 5, 0)
        layout.setSpacing(4)
        self.label = ElidedLabel(tooltip=True)
        self.label.setObjectName("CommandText")
        self.label.setLayoutDirection(Qt.LayoutDirection.LeftToRight)
        self.label.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        self.label.setFixedHeight(27)
        self.copy_button = icon_button(
            "copy", "نسخ الأمر", theme.DIM, button_size=25, icon_size=13, object_name="ChipButton"
        )
        layout.addWidget(self.label, 1)
        layout.addWidget(self.copy_button, 0)
        self.copy_button.clicked.connect(self._copy)
        self.set_command(command)

    def set_command(self, command: str) -> None:
        self._command = command
        self.label.set_full_text(command)
        self.setToolTip("انقر لنسخ الأمر")

    def _copy(self) -> None:
        QApplication.clipboard().setText(self._command)
        self.copied.emit()

    def mouseReleaseEvent(self, event) -> None:  # type: ignore[no-untyped-def]
        if event.button() == Qt.MouseButton.LeftButton:
            self._copy()
        super().mouseReleaseEvent(event)


class PresetCard(QFrame):
    run_requested = Signal(str)
    copied = Signal()

    def __init__(self, preset: Preset, command: str, parent: QWidget | None = None):
        super().__init__(parent)
        self.preset = preset
        self._busy = False
        self._active = False
        self._stopping = False
        self.setObjectName("PresetCard")
        self.setProperty("accent", preset.accent)
        self.setProperty("hovered", False)
        self.setProperty("active", False)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setMinimumHeight(218)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)

        self._shadow = QGraphicsDropShadowEffect(self)
        self._shadow.setBlurRadius(26)
        self._shadow.setOffset(0, 9)
        self._shadow.setColor(QColor(0, 0, 0, 80))
        self.setGraphicsEffect(self._shadow)
        self._glow = QVariantAnimation(self)
        self._glow.setDuration(180)
        self._glow.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._glow.valueChanged.connect(self._apply_glow)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(17, 15, 17, 15)
        layout.setSpacing(0)

        head = QHBoxLayout()
        head.setSpacing(11)
        self.icon_tile = IconTile(preset.icon, preset.accent, self)
        head.addWidget(self.icon_tile, 0, Qt.AlignmentFlag.AlignTop)

        texts = QVBoxLayout()
        texts.setSpacing(3)
        title_row = QHBoxLayout()
        title_row.setSpacing(6)
        self.title = QLabel(preset.title)
        self.title.setObjectName("CardTitle")
        title_row.addWidget(self.title, 0)
        if preset.badge:
            badge = QLabel(preset.badge)
            badge.setObjectName("PreferredBadge")
            title_row.addWidget(badge, 0, Qt.AlignmentFlag.AlignVCenter)
        title_row.addStretch(1)
        key = QLabel(str(preset.number))
        key.setObjectName("KeyBadge")
        key.setAlignment(Qt.AlignmentFlag.AlignCenter)
        key.setToolTip(f"اختصار لوحة المفاتيح: {preset.number}")
        title_row.addWidget(key, 0, Qt.AlignmentFlag.AlignVCenter)
        texts.addLayout(title_row)

        self.subtitle = QLabel(preset.subtitle)
        self.subtitle.setObjectName("CardSubtitle")
        self.subtitle.setWordWrap(True)
        self.subtitle.setMinimumHeight(30)
        self.subtitle.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignTop)
        texts.addWidget(self.subtitle)
        head.addLayout(texts, 1)
        layout.addLayout(head)
        layout.addSpacing(12)

        self.command_chip = CommandChip(command, self)
        self.command_chip.setFixedHeight(30)
        self.command_chip.copied.connect(self.copied)
        layout.addWidget(self.command_chip)
        layout.addStretch(1)
        layout.addSpacing(9)

        self.run_button = QPushButton("تشغيل العرض")
        self.run_button.setObjectName("RunButton")
        self.run_button.setProperty("accent", preset.accent)
        self.run_button.setProperty("state", "run")
        self.run_button.setFixedHeight(36)
        self.run_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.run_button.setIcon(theme.svg_icon("play", theme.INK, 15))
        self.run_button.setIconSize(QSize(15, 15))
        self.run_button.clicked.connect(self._activate)
        layout.addWidget(self.run_button)

    def set_command(self, command: str) -> None:
        self.command_chip.set_command(command)

    def _apply_glow(self, value: object) -> None:
        progress = float(value)
        self._shadow.setBlurRadius(24 + 14 * progress)
        self._shadow.setColor(QColor(0, 0, 0, int(75 + 35 * progress)))

    def _hover(self, hovered: bool) -> None:
        if self.property("hovered") == hovered:
            return
        self.setProperty("hovered", hovered)
        repolish(self)
        self._glow.stop()
        self._glow.setStartValue(1.0 if hovered else 0.0)
        self._glow.setEndValue(0.0 if hovered else 1.0)
        self._glow.start()

    def enterEvent(self, event) -> None:  # type: ignore[no-untyped-def]
        super().enterEvent(event)
        self._hover(True)

    def leaveEvent(self, event) -> None:  # type: ignore[no-untyped-def]
        super().leaveEvent(event)
        self._hover(False)

    def mouseReleaseEvent(self, event) -> None:  # type: ignore[no-untyped-def]
        if (
            event.button() == Qt.MouseButton.LeftButton
            and self.rect().contains(event.position().toPoint())
            and not self._busy
        ):
            self._activate()
        super().mouseReleaseEvent(event)

    def _activate(self) -> None:
        if not self._busy:
            self.run_requested.emit(self.preset.key)

    def state(self) -> str:
        if self._active:
            return "stopping" if self._stopping else "running"
        return "busy" if self._busy else "idle"

    def set_run_state(self, active: bool, busy: bool, stopping: bool = False) -> None:
        self._active = active
        self._busy = busy
        self._stopping = stopping
        self.setProperty("active", active)
        repolish(self)
        self.run_button.setProperty("state", "stop" if active else "run")
        repolish(self.run_button)
        if active:
            self.run_button.setEnabled(not stopping)
            self.run_button.setText("جارٍ الإيقاف…" if stopping else "إيقاف العرض")
            self.run_button.setIcon(
                theme.svg_icon("stop", "#20060B" if not stopping else theme.MUTED, 14)
            )
        else:
            self.run_button.setText("تشغيل العرض")
            self.run_button.setEnabled(not busy)
            self.run_button.setIcon(theme.svg_icon("play", theme.INK, 15))
        self.run_button.setCursor(
            Qt.CursorShape.PointingHandCursor
            if self.run_button.isEnabled()
            else Qt.CursorShape.ArrowCursor
        )


class DeviceCard(QFrame):
    refresh_requested = Signal()
    target_changed = Signal(str)

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self.setObjectName("DeviceCard")
        self.setProperty("connected", "false")
        self.setMinimumHeight(82)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self._selected: Device | None = None
        self._online: list[Device] = []
        self._target_serial = ""
        self._populating_targets = False
        self._spinning = False
        self._angle = 0
        self._refresh_base = theme.svg_pixmap("refresh", theme.MUTED, 17)
        self._spin_timer = QTimer(self)
        self._spin_timer.setInterval(55)
        self._spin_timer.timeout.connect(self._tick_spinner)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(16, 11, 16, 11)
        layout.setSpacing(12)
        self.icon_tile = IconTile("plug", "muted", self)
        self.icon_tile.setFixedSize(42, 42)
        layout.addWidget(self.icon_tile, 0, Qt.AlignmentFlag.AlignVCenter)

        texts = QVBoxLayout()
        texts.setSpacing(1)
        caption_row = QHBoxLayout()
        caption_row.setSpacing(6)
        self.dot = PulseDot(self, 14)
        self.dot.set_state("muted")
        self.caption = QLabel("حالة الاتصال")
        self.caption.setObjectName("DeviceCaption")
        caption_row.addWidget(self.dot, 0)
        caption_row.addWidget(self.caption, 0)
        caption_row.addStretch(1)
        texts.addLayout(caption_row)
        self.name = ElidedLabel(tooltip=True)
        self.name.setObjectName("DeviceName")
        self.name.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        texts.addWidget(self.name)
        self.details = ElidedLabel(tooltip=True)
        self.details.setObjectName("DeviceDetails")
        self.details.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        texts.addWidget(self.details)
        layout.addLayout(texts, 1)

        chooser = QVBoxLayout()
        chooser.setSpacing(3)
        chooser_label = QLabel("الأجهزة المتصلة")
        chooser_label.setObjectName("SwitchLabel")
        chooser_label.setAlignment(Qt.AlignmentFlag.AlignRight)
        chooser.addWidget(chooser_label)
        self.target_combo = QComboBox(self)
        self.target_combo.setObjectName("DeviceCombo")
        self.target_combo.setFixedWidth(300)
        self.target_combo.setFixedHeight(30)
        self.target_combo.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        self.target_combo.setToolTip(
            "اختر الهاتف المتصل الذي تريد عرضه. تظهر طريقة الاتصال بجوار كل جهاز."
        )
        self.target_combo.currentIndexChanged.connect(self._on_target_changed)
        chooser.addWidget(self.target_combo)
        layout.addLayout(chooser, 0)

        self.refresh_button = icon_button(
            "refresh", "تحديث الأجهزة الآن (F5)", theme.MUTED, 32, 16
        )
        self.refresh_button.clicked.connect(self.refresh_requested)
        layout.addWidget(self.refresh_button, 0)
        self.set_device([], None)

    def set_targets(self, devices: list[Device], target_serial: str) -> None:
        self._target_serial = target_serial.strip()
        self._populating_targets = True
        self.target_combo.blockSignals(True)
        self.target_combo.clear()
        online = [device for device in devices if device.online]
        for device in online:
            label = f"{device.model}  ·  {device.kind}"
            self.target_combo.addItem(label, device.serial)
            index = self.target_combo.count() - 1
            self.target_combo.setItemData(
                index,
                f"{device.serial}  ·  {device.kind}",
                Qt.ItemDataRole.ToolTipRole,
            )
        target_online = any(device.serial == self._target_serial for device in online)
        if self._target_serial and not target_online:
            self.target_combo.addItem("الهاتف المحدد · غير متصل", self._target_serial)
            index = self.target_combo.count() - 1
            self.target_combo.setItemData(
                index, self._target_serial, Qt.ItemDataRole.ToolTipRole
            )
        if not online:
            self.target_combo.addItem("لا يوجد هاتف متصل", "")
        index = self.target_combo.findData(self._target_serial) if self._target_serial else 0
        self.target_combo.setCurrentIndex(max(0, index))
        self.target_combo.setEnabled(bool(online))
        self.target_combo.blockSignals(False)
        self._populating_targets = False

    def _on_target_changed(self, _index: int) -> None:
        if self._populating_targets:
            return
        serial = self.target_combo.currentData()
        self.target_changed.emit(str(serial or ""))

    def set_device(
        self,
        devices: list[Device],
        selected: Device | None,
        target_serial: str = "",
    ) -> None:
        self._online = [device for device in devices if device.online]
        self._selected = selected
        serial = target_serial.strip()
        target = None
        if serial:
            target = next((device for device in devices if device.serial == serial), None)
            if target is None or not target.online:
                self.setProperty("connected", "false")
                repolish(self)
                self.icon_tile.set_icon("plug", "muted")
                self.dot.set_state("warning")
                self.caption.setText("الهاتف المحدد")
                self.name.set_full_text(
                    target.model if target is not None else "الهاتف المحدد غير متصل"
                )
                self.details.set_full_text(
                    "اختر هاتفاً آخر من القائمة أو أعد توصيل الجهاز ثم حدّث الأجهزة."
                )
                return
            selected = target

        connected = selected is not None and selected.online
        self.setProperty("connected", "true" if connected else "false")
        repolish(self)
        if selected is not None:
            self.icon_tile.set_icon("plug", "green")
            self.dot.set_state("ready")
            self.caption.setText("الهاتف المختار")
            self.name.set_full_text(selected.model)
            parts: list[str] = [selected.kind]
            if selected.android_version:
                parts.append(f"أندرويد {selected.android_version}")
            if selected.resolution:
                parts.append(selected.resolution.replace("x", "×"))
            if selected.battery is not None:
                parts.append(f"البطارية {selected.battery}%")
            if len(self._online) > 1:
                parts.append(f"{len(self._online)} أجهزة متصلة")
            self.details.set_full_text("  ·  ".join(parts))
            return

        self.icon_tile.set_icon("plug", "muted")
        unauthorized = [d for d in devices if d.state == "unauthorized"]
        offline = [d for d in devices if d.state == "offline"]
        if unauthorized:
            self.dot.set_state("warning")
            self.caption.setText("بانتظار التصريح")
            self.name.set_full_text("الهاتف متصل لكنه غير مصرّح")
            self.details.set_full_text("افتح شاشة الهاتف واضغط «السماح» لتصحيح USB.")
        elif offline:
            self.dot.set_state("warning")
            self.caption.setText("الاتصال غير متاح")
            self.name.set_full_text("الهاتف غير متاح حالياً")
            self.details.set_full_text("افصل كابل USB وأعد توصيله، ثم حدّث الأجهزة.")
        elif self._online:
            self.dot.set_state("warning")
            self.caption.setText("اختر هاتفاً")
            self.name.set_full_text("حدّد الهاتف المطلوب من القائمة")
            self.details.set_full_text("تظهر بجوار كل هاتف طريقة اتصاله: USB أو Wi-Fi أو محاكي.")
        else:
            self.dot.set_state("muted")
            self.caption.setText("حالة الاتصال")
            self.name.set_full_text("لا يوجد هاتف متصل")
            self.details.set_full_text(
                "وصّل هاتفاً بكابل USB وفعّل «تصحيح USB»، أو شغّل المحاكي ثم اضغط تحديث."
            )

    def set_error(self, message: str) -> None:
        self.setProperty("connected", "false")
        repolish(self)
        self.icon_tile.set_icon("plug", "muted")
        self.dot.set_state("error")
        self.caption.setText("تعذّر الفحص")
        self.name.set_full_text("لم أتمكن من قراءة الأجهزة")
        self.details.set_full_text(message)

    def set_refreshing(self, refreshing: bool) -> None:
        self._spinning = refreshing
        self.refresh_button.setEnabled(not refreshing)
        if refreshing:
            self._angle = 0
            self._spin_timer.start()
        else:
            self._spin_timer.stop()
            self.refresh_button.setIcon(theme.svg_icon("refresh", theme.MUTED, 16))

    def _tick_spinner(self) -> None:
        self._angle = (self._angle + 30) % 360
        rotated = self._refresh_base.transformed(
            QTransform().rotate(self._angle), Qt.TransformationMode.SmoothTransformation
        )
        self.refresh_button.setIcon(QIcon(rotated))


class ControlDeck(QFrame):
    """لوحة الخيارات: تُضبط قبل العرض وتُطبَّق عند بدء الجلسة."""

    start_requested = Signal()
    stop_requested = Signal()
    restart_requested = Signal()
    fullscreen_toggled = Signal(bool)
    stretch_toggled = Signal(bool)
    screen_off_toggled = Signal(bool)
    show_touches_toggled = Signal(bool)
    record_toggled = Signal(bool)
    stay_awake_toggled = Signal(bool)
    screensaver_toggled = Signal(bool)
    no_control_toggled = Signal(bool)
    audio_changed = Signal(str)
    fps_changed = Signal(str)
    max_size_changed = Signal(str)
    record_dir_changed = Signal(str)
    browse_record_requested = Signal()

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self.setObjectName("ControlDeck")
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self._active = False
        self._can_start = False

        root = QVBoxLayout(self)
        root.setContentsMargins(14, 10, 14, 10)
        root.setSpacing(8)

        top = QHBoxLayout()
        top.setSpacing(8)
        self.dot = PulseDot(self, 14)
        self.dot.set_state("muted")
        top.addWidget(self.dot, 0, Qt.AlignmentFlag.AlignVCenter)
        state_box = QVBoxLayout()
        state_box.setSpacing(0)
        self.state_label = QLabel("جاهز للعرض")
        self.state_label.setObjectName("SessionState")
        self.hint_label = QLabel("اختر هاتفاً متصلاً من القائمة")
        self.hint_label.setObjectName("SessionHint")
        state_box.addWidget(self.state_label)
        state_box.addWidget(self.hint_label)
        top.addLayout(state_box, 0)
        self.record_chip = QLabel("● يسجّل الآن")
        self.record_chip.setObjectName("RecordChip")
        self.record_chip.setToolTip("التسجيل يعمل الآن مع هذه الجلسة.")
        self.record_chip.hide()
        top.addWidget(self.record_chip, 0, Qt.AlignmentFlag.AlignVCenter)
        top.addStretch(1)

        self.restart_button = self._make_chip("refresh", "إعادة", "DeckChip")
        self.restart_button.setCheckable(False)
        self.restart_button.setToolTip("إعادة تشغيل العرض بالخيارات الحالية.")
        self.restart_button.clicked.connect(self.restart_requested)
        top.addWidget(self.restart_button, 0)

        self.start_button = QPushButton("ابدأ العرض")
        self.start_button.setObjectName("StartDeckButton")
        self.start_button.setIcon(theme.svg_icon("play", theme.INK, 16))
        self.start_button.setIconSize(QSize(16, 16))
        self.start_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.start_button.setFixedHeight(34)
        self.start_button.setMinimumWidth(142)
        self.start_button.setEnabled(False)
        self.start_button.clicked.connect(self._on_primary)
        top.addWidget(self.start_button, 0)
        root.addLayout(top)

        root.addWidget(self._divider())

        screen_row = QHBoxLayout()
        screen_row.setSpacing(7)
        screen_row.addWidget(self._section("الشاشة"), 0)
        self.fullscreen_button = self._make_chip("maximize", "ملء الشاشة", "LiveChip")
        self.fullscreen_button.setCheckable(True)
        self.fullscreen_button.setToolTip("يفتح نافذة العرض بملء الشاشة عند البدء.")
        self.fullscreen_button.toggled.connect(self.fullscreen_toggled)
        screen_row.addWidget(self.fullscreen_button, 0)
        self.stretch_button = self._make_chip("stretch", "تمدد", "LiveChip")
        self.stretch_button.setCheckable(True)
        self.stretch_button.setToolTip(
            "يجعل الصورة تملأ نافذة العرض عند البدء. يعود العرض لنسبة الهاتف عند إيقافه."
        )
        self.stretch_button.toggled.connect(self.stretch_toggled)
        screen_row.addWidget(self.stretch_button, 0)
        self.screen_off_button = self._make_chip("moon", "إطفاء الشاشة", "LiveChip")
        self.screen_off_button.setCheckable(True)
        self.screen_off_button.setToolTip(
            "يطفئ شاشة الهاتف عند البدء مع استمرار العرض على الحاسوب. "
            "لا يُقفل الهاتف، وتعود الشاشة عند إنهاء العرض."
        )
        self.screen_off_button.toggled.connect(self.screen_off_toggled)
        screen_row.addWidget(self.screen_off_button, 0)
        self.show_touches_button = self._make_chip("touch", "إظهار اللمس", "StartupChip")
        self.show_touches_button.setCheckable(True)
        self.show_touches_button.setToolTip(
            "يعرض نقاط اللمس الفعلية على شاشة الهاتف أثناء العرض. "
            "يُطبَّق عند بدء العرض، ولا يعرض نقرات الفأرة من scrcpy."
        )
        self.show_touches_button.toggled.connect(self.show_touches_toggled)
        screen_row.addWidget(self.show_touches_button, 0)
        self.stay_awake_button = self._make_chip("sun", "إبقاء صاحي", "StartupChip")
        self.stay_awake_button.setCheckable(True)
        self.stay_awake_button.setToolTip("يمنع قفل الهاتف طوال العرض. يُطبَّق عند بدء العرض.")
        self.stay_awake_button.toggled.connect(self.stay_awake_toggled)
        screen_row.addWidget(self.stay_awake_button, 0)
        self.screensaver_button = self._make_chip("monitor", "منع السكون", "StartupChip")
        self.screensaver_button.setCheckable(True)
        self.screensaver_button.setToolTip(
            "يمنع الحاسوب من النوم أثناء العرض. يُطبَّق عند بدء العرض."
        )
        self.screensaver_button.toggled.connect(self.screensaver_toggled)
        screen_row.addWidget(self.screensaver_button, 0)
        self.no_control_button = self._make_chip("eye", "عرض فقط", "StartupChip")
        self.no_control_button.setCheckable(True)
        self.no_control_button.setToolTip(
            "يشاهد فقط بلا تحكم باللمس أو لوحة المفاتيح. لا يتوافق مع إطفاء الشاشة."
        )
        self.no_control_button.toggled.connect(self.no_control_toggled)
        screen_row.addWidget(self.no_control_button, 0)
        screen_row.addStretch(1)
        self.startup_hint = QLabel("تُطبَّق عند بدء العرض")
        self.startup_hint.setObjectName("DeckHint")
        screen_row.addWidget(self.startup_hint, 0)
        root.addLayout(screen_row)

        options_row = QHBoxLayout()
        options_row.setSpacing(7)
        options_row.addWidget(self._section("الصوت والصورة"), 0)
        self.audio_combo = self._make_combo(
            [
                ("صوت الجهاز", "device"),
                ("ميكروفون الهاتف", "mic"),
                ("بلا صوت", "none"),
            ],
            "device",
            150,
        )
        self.audio_combo.setToolTip("مصدر الصوت. يُطبَّق عند بدء العرض.")
        self.audio_combo.currentIndexChanged.connect(self._emit_audio)
        options_row.addWidget(self._labeled("الصوت", self.audio_combo), 0)
        self.fps_combo = self._make_combo(
            [
                ("بدون حد", ""),
                ("30", "30"),
                ("60", "60"),
                ("90", "90"),
                ("120", "120"),
            ],
            "",
            108,
        )
        self.fps_combo.setToolTip("حد الإطارات. يُطبَّق عند بدء العرض.")
        self.fps_combo.currentIndexChanged.connect(self._emit_fps)
        options_row.addWidget(self._labeled("FPS", self.fps_combo), 0)
        self.max_size_combo = self._make_combo(
            [
                ("دقة كاملة", ""),
                ("720", "720"),
                ("1080", "1080"),
                ("1440", "1440"),
            ],
            "",
            120,
        )
        self.max_size_combo.setToolTip("أقصى دقة للفيديو. تُطبَّق عند بدء العرض.")
        self.max_size_combo.currentIndexChanged.connect(self._emit_max_size)
        options_row.addWidget(self._labeled("الدقة", self.max_size_combo), 0)
        options_row.addStretch(1)
        root.addLayout(options_row)

        record_row = QHBoxLayout()
        record_row.setSpacing(7)
        record_row.addWidget(self._section("التسجيل"), 0)
        self.record_button = self._make_chip("record", "تسجيل", "LiveChip")
        self.record_button.setCheckable(True)
        self.record_button.setToolTip(
            "يسجّل الفيديو تلقائياً عند بدء العرض، ويتوقف عند إيقافه."
        )
        self.record_button.toggled.connect(self.record_toggled)
        record_row.addWidget(self.record_button, 0)
        folder_label = QLabel("المجلد")
        folder_label.setObjectName("DeckSmallLabel")
        record_row.addWidget(folder_label, 0)
        self.record_dir_edit = QLineEdit()
        self.record_dir_edit.setObjectName("DeckPath")
        self.record_dir_edit.setLayoutDirection(Qt.LayoutDirection.LeftToRight)
        self.record_dir_edit.setAlignment(Qt.AlignmentFlag.AlignLeft)
        self.record_dir_edit.setPlaceholderText("افتراضي: Videos في مجلد المستخدم")
        self.record_dir_edit.setFixedHeight(28)
        self.record_dir_edit.editingFinished.connect(
            lambda: self.record_dir_changed.emit(self.record_dir_edit.text().strip())
        )
        record_row.addWidget(self.record_dir_edit, 1)
        self.browse_button = icon_button(
            "folder", "اختيار مجلد التسجيل", theme.MUTED, 30, 15
        )
        self.browse_button.clicked.connect(self.browse_record_requested)
        record_row.addWidget(self.browse_button, 0)
        root.addLayout(record_row)

    def _make_chip(self, icon: str, text: str, object_name: str) -> QPushButton:
        button = QPushButton(text)
        button.setObjectName(object_name)
        button.setIcon(theme.svg_icon(icon, theme.TEXT_SOFT, 14))
        button.setIconSize(QSize(14, 14))
        button.setCursor(Qt.CursorShape.PointingHandCursor)
        button.setFixedHeight(29)
        return button

    def _make_combo(
        self, items: list[tuple[str, str]], current: str, width: int
    ) -> QComboBox:
        combo = QComboBox()
        combo.setObjectName("DeckCombo")
        for label, data in items:
            combo.addItem(label, data)
        index = combo.findData(current)
        combo.setCurrentIndex(max(0, index))
        combo.setFixedWidth(width)
        combo.setFixedHeight(28)
        combo.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        return combo

    def _labeled(self, text: str, widget: QWidget) -> QWidget:
        holder = QWidget()
        layout = QHBoxLayout(holder)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(5)
        label = QLabel(text)
        label.setObjectName("DeckSmallLabel")
        layout.addWidget(label, 0)
        layout.addWidget(widget, 0)
        return holder

    def _section(self, text: str) -> QLabel:
        label = QLabel(text)
        label.setObjectName("DeckSectionLabel")
        label.setFixedWidth(82)
        return label

    def _divider(self) -> QFrame:
        line = QFrame()
        line.setObjectName("DeckDivider")
        line.setFrameShape(QFrame.Shape.HLine)
        line.setFixedHeight(1)
        return line

    def _on_primary(self) -> None:
        if self._active:
            self.stop_requested.emit()
        else:
            self.start_requested.emit()

    def _emit_audio(self) -> None:
        self.audio_changed.emit(str(self.audio_combo.currentData() or "device"))

    def _emit_fps(self) -> None:
        self.fps_changed.emit(str(self.fps_combo.currentData() or ""))

    def _emit_max_size(self) -> None:
        self.max_size_changed.emit(str(self.max_size_combo.currentData() or ""))

    def set_record_dir(self, path: str) -> None:
        self.record_dir_edit.setText(path)
        self.record_dir_changed.emit(path)

    def record_dir(self) -> str:
        return self.record_dir_edit.text().strip()

    def apply_options(self, options: AdvancedOptions) -> None:
        toggles = (
            (self.fullscreen_button, options.fullscreen),
            (self.stretch_button, options.stretch),
            (self.screen_off_button, options.turn_screen_off),
            (self.show_touches_button, options.show_touches),
            (self.record_button, options.record),
            (self.stay_awake_button, options.stay_awake),
            (self.screensaver_button, options.disable_screensaver),
            (self.no_control_button, options.no_control),
        )
        for widget, value in toggles:
            with QSignalBlocker(widget):
                widget.setChecked(value)
        for combo, value in (
            (self.audio_combo, options.audio_mode),
            (self.fps_combo, options.max_fps),
            (self.max_size_combo, options.max_size),
        ):
            index = combo.findData(value)
            if index >= 0:
                with QSignalBlocker(combo):
                    combo.setCurrentIndex(index)
        with QSignalBlocker(self.record_dir_edit):
            self.record_dir_edit.setText(options.record_dir)

    def set_can_start(self, can_start: bool) -> None:
        self._can_start = can_start
        if self._active:
            return
        self.start_button.setEnabled(can_start)
        self.start_button.setToolTip(
            "" if can_start else "اختر هاتفاً متصلاً من القائمة أولاً."
        )
        self.hint_label.setText(
            "كل الخيارات تُطبَّق عند بدء العرض"
            if can_start
            else "اختر هاتفاً متصلاً من القائمة"
        )
        self.start_button.setCursor(
            Qt.CursorShape.PointingHandCursor
            if can_start
            else Qt.CursorShape.ArrowCursor
        )

    def set_session(
        self,
        active: bool,
        *,
        stopping: bool = False,
        record_active: bool = False,
    ) -> None:
        """يقفل الخيارات أثناء العرض: كل الإعدادات تُطبَّق عند البدء فقط."""
        self._active = active
        self.record_chip.setVisible(active and record_active)
        self.restart_button.setEnabled(active and not stopping)
        for widget in (
            self.fullscreen_button,
            self.stretch_button,
            self.screen_off_button,
            self.show_touches_button,
            self.record_button,
            self.stay_awake_button,
            self.screensaver_button,
            self.no_control_button,
            self.audio_combo,
            self.fps_combo,
            self.max_size_combo,
            self.record_dir_edit,
            self.browse_button,
        ):
            widget.setEnabled(not active)
        self.startup_hint.setText(
            "أوقف العرض لتعديل الخيارات" if active else "تُطبَّق عند بدء العرض"
        )
        if stopping:
            self.dot.set_state("warning")
            self.state_label.setText("جارٍ الإيقاف…")
            self.hint_label.setText("ينتظر إنهاء scrcpy")
            self.start_button.setText("انتظر…")
            self.start_button.setObjectName("StartDeckButton")
            self.start_button.setIcon(theme.svg_icon("play", theme.INK, 16))
            self.start_button.setEnabled(False)
        elif active:
            self.dot.set_state("running")
            self.state_label.setText("العرض جارٍ الآن")
            self.hint_label.setText("الخيارات مثبتة لهذه الجلسة")
            self.start_button.setText("إيقاف العرض")
            self.start_button.setObjectName("StopDeckButton")
            self.start_button.setIcon(theme.svg_icon("stop", theme.TEXT, 15))
            self.start_button.setEnabled(True)
        else:
            self.dot.set_state("muted")
            self.state_label.setText("جاهز للعرض")
            self.hint_label.setText(
                "كل الخيارات تُطبَّق عند بدء العرض"
                if self._can_start
                else "اختر هاتفاً متصلاً من القائمة"
            )
            self.start_button.setText("ابدأ العرض")
            self.start_button.setObjectName("StartDeckButton")
            self.start_button.setIcon(theme.svg_icon("play", theme.INK, 16))
            self.start_button.setEnabled(self._can_start)
        self.start_button.setToolTip(
            ""
            if self.start_button.isEnabled()
            else "اختر هاتفاً متصلاً من القائمة أولاً."
        )
        repolish(self.start_button)
        self.start_button.setCursor(
            Qt.CursorShape.PointingHandCursor
            if self.start_button.isEnabled()
            else Qt.CursorShape.ArrowCursor
        )

    def set_restarting(self) -> None:
        self.dot.set_state("warning")
        self.state_label.setText("جارٍ إعادة التشغيل…")
        self.hint_label.setText("سيعود العرض بعد لحظات")
        self.record_chip.hide()
        self.restart_button.setEnabled(False)
        self.start_button.setEnabled(False)


class WarningBanner(QFrame):
    settings_requested = Signal()

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self.setObjectName("WarningBanner")
        self.setMinimumHeight(42)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(12, 7, 12, 7)
        layout.setSpacing(9)
        icon = QLabel()
        icon.setPixmap(theme.svg_pixmap("alert", theme.AMBER, 17))
        layout.addWidget(icon, 0)
        self.label = QLabel("لم أعثر على scrcpy. حدّد مساره لتشغيل الأوضاع.")
        self.label.setObjectName("WarningText")
        self.label.setWordWrap(True)
        layout.addWidget(self.label, 1)
        button = QPushButton("تحديد المسار")
        button.setObjectName("TinyGhostButton")
        button.setCursor(Qt.CursorShape.PointingHandCursor)
        button.clicked.connect(self.settings_requested)
        layout.addWidget(button, 0)
        self.hide()

    def set_message(self, message: str) -> None:
        self.label.setText(message)


class LogView(QFrame):
    notified = Signal(str)

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self.setObjectName("ConsoleCard")
        self.setMinimumHeight(148)
        self.mono = theme.mono_font_family()
        self.ui = theme.ui_font_family()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(14, 10, 14, 8)
        layout.setSpacing(4)

        header = QHBoxLayout()
        header.setSpacing(7)
        icon = QLabel()
        icon.setPixmap(theme.svg_pixmap("terminal", theme.MUTED, 15))
        header.addWidget(icon, 0)
        title = QLabel("سجل التشغيل")
        title.setObjectName("ConsoleTitle")
        header.addWidget(title, 0)
        self.hint = QLabel("جاهز")
        self.hint.setObjectName("ConsoleHint")
        header.addWidget(self.hint, 0)
        header.addStretch(1)
        self.copy_button = icon_button(
            "copy", "نسخ السجل", theme.DIM, 28, 14, object_name="ChipButton"
        )
        self.clear_button = icon_button(
            "trash", "مسح السجل", theme.DIM, 28, 14, object_name="ChipButton"
        )
        self.copy_button.clicked.connect(self.copy_all)
        self.clear_button.clicked.connect(self.clear)
        header.addWidget(self.copy_button, 0)
        header.addWidget(self.clear_button, 0)
        layout.addLayout(header)

        self.edit = QTextEdit(self)
        self.edit.setObjectName("ConsoleText")
        self.edit.setReadOnly(True)
        self.edit.setAcceptRichText(True)
        self.edit.setFrameShape(QFrame.Shape.NoFrame)
        self.edit.setLineWrapMode(QTextEdit.LineWrapMode.WidgetWidth)
        self.edit.setPlaceholderText("سيظهر هنا كل ما يفعله scrcpy…")
        self.edit.document().setMaximumBlockCount(400)
        self.edit.document().setDocumentMargin(2)
        self.edit.setFont(QFont(self.mono, 9))
        self.edit.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        layout.addWidget(self.edit, 1)

    def set_status(self, text: str, color: str = theme.DIM) -> None:
        self.hint.setText(text)
        self.hint.setStyleSheet(f"color: {color}; font-size: 10px;")

    def _timestamp(self) -> str:
        from PySide6.QtCore import QTime

        return QTime.currentTime().toString("HH:mm:ss")

    def _insert(self, line_html: str) -> None:
        cursor = self.edit.textCursor()
        cursor.movePosition(QTextCursor.MoveOperation.End)
        if not self.edit.document().isEmpty():
            cursor.insertBlock()
        cursor.insertHtml(line_html)
        self.edit.setTextCursor(cursor)
        self.edit.ensureCursorVisible()

    def append(self, text: str, kind: str = "info") -> None:
        if not text:
            return
        stamp = self._timestamp()
        escaped = html.escape(text)
        escaped = re.sub(r"^( +)", lambda m: "&#160;" * len(m.group(1)), escaped)
        if kind == "raw":
            line = (
                '<p align="left" dir="ltr" style="margin:0; color:#8192A9; '
                f"font-family:'{self.mono}'; font-size:10px; white-space:pre-wrap;\">"
                '<span style="color:#35465F;">&#9474;</span>&nbsp;&nbsp;'
                f"{escaped}</p>"
            )
        elif kind == "cmd":
            line = (
                '<p align="left" dir="ltr" style="margin:0; color:#D7E3F1; '
                f"font-family:'{self.mono}'; font-size:10px;\">"
                f'<span style="color:#51637B;">[{stamp}]</span>&nbsp;'
                '<span style="color:#42E2D0;">$</span>&nbsp;'
                f"{escaped}</p>"
            )
        elif kind == "error":
            line = (
                '<p align="right" dir="rtl" style="margin:0; color:#FFC2C9; '
                f"font-family:'{self.ui}'; font-size:11px;\">"
                f'<span style="color:#6D7C92;">[{stamp}]</span>&nbsp;&nbsp;'
                '<span style="color:#FF6B7B;">●</span>&nbsp;&nbsp;'
                f"{escaped}</p>"
            )
        elif kind == "success":
            line = (
                '<p align="right" dir="rtl" style="margin:0; color:#BDEEDB; '
                f"font-family:'{self.ui}'; font-size:11px;\">"
                f'<span style="color:#6D7C92;">[{stamp}]</span>&nbsp;&nbsp;'
                '<span style="color:#4CE3A5;">●</span>&nbsp;&nbsp;'
                f"{escaped}</p>"
            )
        elif kind == "warning":
            line = (
                '<p align="right" dir="rtl" style="margin:0; color:#F0D0A7; '
                f"font-family:'{self.ui}'; font-size:11px;\">"
                f'<span style="color:#6D7C92;">[{stamp}]</span>&nbsp;&nbsp;'
                '<span style="color:#FFB85F;">●</span>&nbsp;&nbsp;'
                f"{escaped}</p>"
            )
        else:
            line = (
                '<p align="right" dir="rtl" style="margin:0; color:#B6C4D8; '
                f"font-family:'{self.ui}'; font-size:11px;\">"
                f'<span style="color:#6D7C92;">[{stamp}]</span>&nbsp;&nbsp;'
                '<span style="color:#42E2D0;">●</span>&nbsp;&nbsp;'
                f"{escaped}</p>"
            )
        self._insert(line)

    def copy_all(self) -> None:
        text = self.edit.toPlainText()
        if not text.strip():
            self.notified.emit("السجل فارغ حالياً.")
            return
        QApplication.clipboard().setText(text)
        self.notified.emit("تم نسخ السجل إلى الحافظة.")

    def clear(self) -> None:
        self.edit.clear()
        self.set_status("تم المسح", theme.DIM)


class Toast(QFrame):
    def __init__(self, parent: QWidget):
        super().__init__(parent)
        self.setObjectName("Toast")
        self.setProperty("tone", "ok")
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(13, 9, 15, 9)
        layout.setSpacing(9)
        self.icon_label = QLabel()
        self.icon_label.setFixedSize(17, 17)
        layout.addWidget(self.icon_label, 0)
        self.text_label = QLabel("")
        self.text_label.setObjectName("ToastText")
        self.text_label.setWordWrap(True)
        self.text_label.setFixedWidth(380)
        layout.addWidget(self.text_label, 1)
        self.setMaximumWidth(540)
        self.hide()
        self._opacity = QGraphicsOpacityEffect(self)
        self._opacity.setOpacity(0.0)
        self.setGraphicsEffect(self._opacity)
        self._fade = QPropertyAnimation(self._opacity, b"opacity", self)
        self._fade.setDuration(160)
        self._fade.finished.connect(self._on_fade_finished)
        self._hide_timer = QTimer(self)
        self._hide_timer.setSingleShot(True)
        self._hide_timer.timeout.connect(self._fade_out)

    def _position(self) -> None:
        parent = self.parentWidget()
        if not parent:
            return
        self.adjustSize()
        x = (parent.width() - self.width()) // 2
        y = parent.height() - self.height() - 24
        self.move(max(18, x), max(18, y))

    def show_message(self, text: str, tone: str = "ok", duration: int = 2600) -> None:
        self.setProperty("tone", tone)
        repolish(self)
        self.text_label.setText(text)
        metrics = self.text_label.fontMetrics()
        text_width = min(470, max(180, metrics.horizontalAdvance(text) + 8))
        self.text_label.setFixedWidth(text_width)
        color = theme.GREEN if tone == "ok" else theme.RED
        self.icon_label.setPixmap(
            theme.svg_pixmap("check" if tone == "ok" else "alert", color, 17)
        )
        self.adjustSize()
        self._position()
        self.raise_()
        self.show()
        self._fade.stop()
        self._opacity.setOpacity(0.0)
        self._fade.setStartValue(0.0)
        self._fade.setEndValue(1.0)
        self._fade.start()
        self._hide_timer.start(duration)

    def _fade_out(self) -> None:
        self._fade.stop()
        self._fade.setStartValue(self._opacity.opacity())
        self._fade.setEndValue(0.0)
        self._fade.start()

    def _on_fade_finished(self) -> None:
        if self._opacity.opacity() < 0.05:
            self.hide()

    def reposition(self) -> None:
        if self.isVisible():
            self._position()
