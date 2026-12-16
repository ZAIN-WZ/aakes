"""النافذة الرئيسية ونافذة الإعدادات."""

from __future__ import annotations

import copy
import re
import shlex
from pathlib import Path

from PySide6.QtCore import (
    QObject,
    QProcess,
    QRectF,
    QRunnable,
    QSize,
    Qt,
    QThreadPool,
    QTimer,
    Signal,
)
from PySide6.QtGui import (
    QColor,
    QCloseEvent,
    QKeySequence,
    QLinearGradient,
    QPainter,
    QRadialGradient,
    QShortcut,
)
from PySide6.QtWidgets import (
    QApplication,
    QDialog,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QTabWidget,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from . import theme
from .core import (
    APP_NAME,
    APP_VERSION,
    PRESETS,
    Config,
    Device,
    ToolError,
    Tools,
    build_launch_plan,
    choose_device,
    discover_tools,
    find_adb,
    find_scrcpy,
    friendly_error,
    is_executable,
    make_recording_path,
    scan_devices,
)
from .widgets import (
    ControlDeck,
    DeviceCard,
    LogView,
    StatusPill,
    Toast,
    WarningBanner,
    icon_button,
)


def _short_tool_version(version_line: str, fallback: str = "") -> str:
    match = re.search(r"scrcpy\s+([^\s<]+)", version_line)
    if match:
        return f"scrcpy {match.group(1)}"
    return version_line.strip() or fallback


class ScanSignals(QObject):
    finished = Signal(list)
    failed = Signal(str)


class DeviceScanTask(QRunnable):
    def __init__(self, adb_path: Path):
        super().__init__()
        self.adb_path = adb_path
        self.signals = ScanSignals()

    def run(self) -> None:
        try:
            devices = scan_devices(self.adb_path)
        except ToolError as exc:
            self.signals.failed.emit(str(exc))
        except Exception as exc:  # pragma: no cover - حماية أخيرة للواجهة
            self.signals.failed.emit(f"تعذّر قراءة الأجهزة: {exc}")
        else:
            self.signals.finished.emit(devices)


class SettingsDialog(QDialog):
    def __init__(self, config: Config, tools: Tools, parent: QWidget | None = None):
        super().__init__(parent)
        self.config = copy.deepcopy(config)
        self.tools = tools
        self.setObjectName("SettingsDialog")
        self.setWindowTitle(f"الإعدادات — {APP_NAME}")
        self.setWindowIcon(theme.app_icon())
        self.setModal(True)
        self.resize(720, 650)
        self.setMinimumSize(640, 560)
        self.setLayoutDirection(Qt.LayoutDirection.RightToLeft)

        self._path_timer = QTimer(self)
        self._path_timer.setSingleShot(True)
        self._path_timer.setInterval(220)
        self._path_timer.timeout.connect(self._update_path_statuses)

        root = QVBoxLayout(self)
        root.setContentsMargins(22, 20, 22, 18)
        root.setSpacing(14)

        header = QHBoxLayout()
        header.setSpacing(11)
        logo = QLabel()
        logo.setPixmap(theme.logo_pixmap(38))
        logo.setFixedSize(38, 38)
        header.addWidget(logo, 0, Qt.AlignmentFlag.AlignVCenter)
        titles = QVBoxLayout()
        titles.setSpacing(1)
        title = QLabel("الإعدادات")
        title.setObjectName("DialogTitle")
        subtitle = QLabel("اضبط المسارات والأوامر كما يناسب هاتفك.")
        subtitle.setObjectName("DialogSubtitle")
        titles.addWidget(title)
        titles.addWidget(subtitle)
        header.addLayout(titles, 1)
        root.addLayout(header)

        self.tabs = QTabWidget()
        self.tabs.addTab(self._build_paths_tab(), "المسارات")
        self.tabs.addTab(self._build_commands_tab(), "الأوامر")
        self.tabs.addTab(self._build_about_tab(), "حول")
        root.addWidget(self.tabs, 1)

        self.error_label = QLabel("")
        self.error_label.setObjectName("ErrorHint")
        self.error_label.setWordWrap(True)
        self.error_label.hide()
        root.addWidget(self.error_label)

        footer = QHBoxLayout()
        footer.setSpacing(9)
        footer.addStretch(1)
        self.save_button = QPushButton("حفظ التغييرات")
        self.save_button.setObjectName("PrimaryButton")
        self.save_button.setIcon(theme.svg_icon("check", theme.INK, 15))
        self.save_button.setIconSize(QSize(15, 15))
        self.save_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.save_button.setDefault(True)
        self.save_button.clicked.connect(self._save)
        self.cancel_button = QPushButton("إلغاء")
        self.cancel_button.setObjectName("GhostButton")
        self.cancel_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.cancel_button.clicked.connect(self.reject)
        footer.addWidget(self.save_button, 0)
        footer.addWidget(self.cancel_button, 0)
        root.addLayout(footer)

        self._update_path_statuses()

    # ─────────────────────────── تبويب المسارات ───────────────────────────
    def _make_scroll_page(self) -> tuple[QScrollArea, QVBoxLayout]:
        content = QWidget()
        layout = QVBoxLayout(content)
        layout.setContentsMargins(18, 16, 18, 16)
        layout.setSpacing(9)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll.setWidget(content)
        return scroll, layout

    def _build_paths_tab(self) -> QWidget:
        scroll, layout = self._make_scroll_page()

        title = QLabel("مكان الأدوات")
        title.setObjectName("SectionTitle")
        layout.addWidget(title)
        desc = QLabel(
            "يبدأ التطبيق بالبحث تلقائياً عن scrcpy وadb. إذا كانت نسختك في مكان مختلف، حدّدها هنا."
        )
        desc.setObjectName("SectionDescription")
        desc.setWordWrap(True)
        layout.addWidget(desc)
        layout.addSpacing(8)

        scrcpy_label = QLabel("ملف scrcpy التنفيذي")
        scrcpy_label.setObjectName("FieldLabel")
        layout.addWidget(scrcpy_label)
        scrcpy_row = QHBoxLayout()
        scrcpy_row.setSpacing(7)
        self.scrcpy_edit = QLineEdit()
        self.scrcpy_edit.setLayoutDirection(Qt.LayoutDirection.LeftToRight)
        self.scrcpy_edit.setAlignment(Qt.AlignmentFlag.AlignLeft)
        self.scrcpy_edit.setPlaceholderText("تلقائي (اتركه فارغاً)")
        self.scrcpy_edit.setText(self.config.scrcpy_path)
        self.scrcpy_edit.textChanged.connect(self._schedule_path_status)
        scrcpy_row.addWidget(self.scrcpy_edit, 1)
        scrcpy_browse = icon_button("folder", "اختيار ملف scrcpy", theme.MUTED, 34, 16)
        scrcpy_browse.clicked.connect(lambda: self._browse(scrcpy_browse, self.scrcpy_edit))
        scrcpy_row.addWidget(scrcpy_browse)
        scrcpy_auto = QPushButton("اكتشاف تلقائي")
        scrcpy_auto.setObjectName("TinyGhostButton")
        scrcpy_auto.setCursor(Qt.CursorShape.PointingHandCursor)
        scrcpy_auto.clicked.connect(lambda: self.scrcpy_edit.setText(""))
        scrcpy_row.addWidget(scrcpy_auto)
        layout.addLayout(scrcpy_row)
        self.scrcpy_status = QLabel("")
        self.scrcpy_status.setObjectName("PathStatus")
        self.scrcpy_status.setWordWrap(True)
        self.scrcpy_status.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        layout.addWidget(self.scrcpy_status)
        layout.addSpacing(16)

        adb_label = QLabel("ملف adb التنفيذي")
        adb_label.setObjectName("FieldLabel")
        layout.addWidget(adb_label)
        adb_row = QHBoxLayout()
        adb_row.setSpacing(7)
        self.adb_edit = QLineEdit()
        self.adb_edit.setLayoutDirection(Qt.LayoutDirection.LeftToRight)
        self.adb_edit.setAlignment(Qt.AlignmentFlag.AlignLeft)
        self.adb_edit.setPlaceholderText("تلقائي — بجوار scrcpy أو في النظام")
        self.adb_edit.setText(self.config.adb_path)
        self.adb_edit.textChanged.connect(self._schedule_path_status)
        adb_row.addWidget(self.adb_edit, 1)
        adb_browse = icon_button("folder", "اختيار ملف adb", theme.MUTED, 34, 16)
        adb_browse.clicked.connect(lambda: self._browse(adb_browse, self.adb_edit))
        adb_row.addWidget(adb_browse)
        adb_auto = QPushButton("اكتشاف تلقائي")
        adb_auto.setObjectName("TinyGhostButton")
        adb_auto.setCursor(Qt.CursorShape.PointingHandCursor)
        adb_auto.clicked.connect(lambda: self.adb_edit.setText(""))
        adb_row.addWidget(adb_auto)
        layout.addLayout(adb_row)
        self.adb_status = QLabel("")
        self.adb_status.setObjectName("PathStatus")
        self.adb_status.setWordWrap(True)
        self.adb_status.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        layout.addWidget(self.adb_status)
        hint = QLabel(
            "adb يُستخدم فقط لفحص الهاتف وعرض حالته. يمكنك تركه تلقائياً للوصول إلى adb الموجود بجوار scrcpy."
        )
        hint.setObjectName("SectionDescription")
        hint.setWordWrap(True)
        layout.addWidget(hint)
        layout.addStretch(1)
        return scroll

    def _browse(self, _button: QToolButton, field: QLineEdit) -> None:
        current = field.text().strip()
        start = Path.home()
        if current:
            candidate = Path(current).expanduser()
            start = candidate.parent if candidate.is_file() else candidate
            if not start.exists():
                start = Path.home()
        path, _ = QFileDialog.getOpenFileName(
            self,
            "اختيار الملف التنفيذي",
            str(start),
            "جميع الملفات (*)",
            options=QFileDialog.Option.DontUseNativeDialog,
        )
        if path:
            field.setText(path)

    def _schedule_path_status(self) -> None:
        self._path_timer.start()
        self.error_label.hide()

    def _update_path_statuses(self) -> None:
        scrcpy_text = self.scrcpy_edit.text().strip()
        if scrcpy_text:
            found = Path(scrcpy_text).expanduser() if is_executable(scrcpy_text) else None
            if found:
                self.scrcpy_status.setText(f"✓  صالح: {found}")
                self.scrcpy_status.setStyleSheet(f"color: {theme.GREEN}; font-size: 10px;")
            else:
                self.scrcpy_status.setText("✕  الملف غير موجود أو غير قابل للتنفيذ.")
                self.scrcpy_status.setStyleSheet(f"color: {theme.RED}; font-size: 10px;")
        else:
            found = find_scrcpy("")
            if found:
                self.scrcpy_status.setText(f"✓  تم العثور عليه تلقائياً: {found}")
                self.scrcpy_status.setStyleSheet(f"color: {theme.GREEN}; font-size: 10px;")
            else:
                self.scrcpy_status.setText("✕  لم يُعثر على scrcpy تلقائياً. حدّد مساره يدوياً.")
                self.scrcpy_status.setStyleSheet(f"color: {theme.AMBER}; font-size: 10px;")

        adb_text = self.adb_edit.text().strip()
        if adb_text:
            found_adb = Path(adb_text).expanduser() if is_executable(adb_text) else None
            if found_adb:
                self.adb_status.setText(f"✓  صالح: {found_adb}")
                self.adb_status.setStyleSheet(f"color: {theme.GREEN}; font-size: 10px;")
            else:
                self.adb_status.setText("✕  الملف غير موجود أو غير قابل للتنفيذ.")
                self.adb_status.setStyleSheet(f"color: {theme.RED}; font-size: 10px;")
        else:
            found_adb = find_adb("", find_scrcpy(self.scrcpy_edit.text().strip()))
            if found_adb:
                self.adb_status.setText(f"✓  سيُستخدم تلقائياً: {found_adb}")
                self.adb_status.setStyleSheet(f"color: {theme.GREEN}; font-size: 10px;")
            else:
                self.adb_status.setText("!  لم يُعثر على adb تلقائياً. يمكن ضبطه يدوياً.")
                self.adb_status.setStyleSheet(f"color: {theme.AMBER}; font-size: 10px;")

    # ─────────────────────────── تبويب الأوامر ───────────────────────────
    def _build_commands_tab(self) -> QWidget:
        scroll, layout = self._make_scroll_page()
        title = QLabel("أمر العرض")
        title.setObjectName("SectionTitle")
        layout.addWidget(title)
        desc = QLabel(
            "حرّر ما يأتي بعد ./scrcpy فقط. التنفيذ يتم دائماً عبر المسار الصحيح لـ scrcpy، بلا سطر أوامر ظاهر."
        )
        desc.setObjectName("SectionDescription")
        desc.setWordWrap(True)
        layout.addWidget(desc)
        layout.addSpacing(6)

        self.command_edits: dict[str, QLineEdit] = {}
        for preset in PRESETS:
            label = QLabel(preset.title)
            label.setObjectName("FieldLabel")
            layout.addWidget(label)
            row = QHBoxLayout()
            row.setDirection(QHBoxLayout.Direction.LeftToRight)
            row.setSpacing(7)
            prefix = QLabel("./scrcpy")
            prefix.setObjectName("CommandText")
            prefix.setFixedWidth(58)
            row.addWidget(prefix)
            edit = QLineEdit()
            edit.setLayoutDirection(Qt.LayoutDirection.LeftToRight)
            edit.setAlignment(Qt.AlignmentFlag.AlignLeft)
            edit.setText(self.config.args_for(preset))
            edit.setPlaceholderText(preset.default_args or "بدون وسائط")
            edit.textChanged.connect(self._clear_error)
            row.addWidget(edit, 1)
            reset = icon_button("refresh", "استعادة الأمر الافتراضي", theme.DIM, 32, 14)
            reset.clicked.connect(lambda _=False, e=edit, p=preset: e.setText(p.default_args))
            row.addWidget(reset)
            layout.addLayout(row)
            self.command_edits[preset.key] = edit
            layout.addSpacing(8)

        extra_label = QLabel("وسائط إضافية للعرض")
        extra_label.setObjectName("FieldLabel")
        layout.addWidget(extra_label)
        self.extra_edit = QLineEdit()
        self.extra_edit.setLayoutDirection(Qt.LayoutDirection.LeftToRight)
        self.extra_edit.setAlignment(Qt.AlignmentFlag.AlignLeft)
        self.extra_edit.setText(self.config.extra_args)
        self.extra_edit.setPlaceholderText("اختياري — مثال: --window-title=هاتفي")
        self.extra_edit.textChanged.connect(self._clear_error)
        layout.addWidget(self.extra_edit)
        extra_desc = QLabel("تُضاف في نهاية أمر العرض. اتركها فارغة إن لم تكن بحاجتها.")
        extra_desc.setObjectName("SectionDescription")
        extra_desc.setWordWrap(True)
        layout.addWidget(extra_desc)
        layout.addSpacing(12)

        reset_all = QPushButton("استعادة الأمر الافتراضي")
        reset_all.setObjectName("TinyGhostButton")
        reset_all.setCursor(Qt.CursorShape.PointingHandCursor)
        reset_all.clicked.connect(self._reset_commands)
        layout.addWidget(reset_all, 0, Qt.AlignmentFlag.AlignRight)
        layout.addStretch(1)
        return scroll

    def _reset_commands(self) -> None:
        for preset in PRESETS:
            self.command_edits[preset.key].setText(preset.default_args)
        self.extra_edit.setText("")
        self._clear_error()

    def _clear_error(self) -> None:
        self.error_label.hide()

    # ─────────────────────────── تبويب حول ───────────────────────────
    def _build_about_tab(self) -> QWidget:
        content = QWidget()
        layout = QVBoxLayout(content)
        layout.setContentsMargins(22, 22, 22, 22)
        layout.setSpacing(8)
        layout.setAlignment(Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignHCenter)

        logo = QLabel()
        logo.setPixmap(theme.logo_pixmap(78))
        logo.setFixedSize(78, 78)
        layout.addWidget(logo, 0, Qt.AlignmentFlag.AlignHCenter)
        name = QLabel(APP_NAME)
        name.setObjectName("DialogTitle")
        name.setAlignment(Qt.AlignmentFlag.AlignHCenter)
        layout.addWidget(name)
        version = QLabel(f"الإصدار {APP_VERSION}  ·  واجهة عربية لـ scrcpy")
        version.setObjectName("StatusCaption")
        version.setAlignment(Qt.AlignmentFlag.AlignHCenter)
        layout.addWidget(version)
        story = QLabel("جسر صغير وأنيق بين هاتفك وشاشتك. بلا تعقيد، وبلا خيارات لا تحتاجها.")
        story.setObjectName("AboutText")
        story.setAlignment(Qt.AlignmentFlag.AlignHCenter)
        story.setWordWrap(True)
        layout.addWidget(story)
        layout.addSpacing(12)

        shortcuts = QFrame()
        shortcuts.setObjectName("DeviceCard")
        shortcuts_layout = QVBoxLayout(shortcuts)
        shortcuts_layout.setContentsMargins(16, 12, 16, 12)
        shortcuts_layout.setSpacing(7)
        shortcuts_title = QLabel("اختصارات سريعة")
        shortcuts_title.setObjectName("FieldLabel")
        shortcuts_layout.addWidget(shortcuts_title)
        for key, action in (
            ("F5", "تحديث الأجهزة"),
            ("Ctrl + R", "إعادة تشغيل الجلسة"),
            ("Ctrl + ,", "فتح الإعدادات"),
            ("Ctrl + L", "مسح السجل"),
        ):
            row = QHBoxLayout()
            row.setSpacing(10)
            text = QLabel(action)
            text.setObjectName("ShortcutText")
            row.addWidget(text, 1)
            key_label = QLabel(key)
            key_label.setObjectName("KeyBadge")
            key_label.setLayoutDirection(Qt.LayoutDirection.LeftToRight)
            row.addWidget(key_label, 0)
            shortcuts_layout.addLayout(row)
        layout.addWidget(shortcuts, 0, Qt.AlignmentFlag.AlignHCenter)
        shortcuts.setFixedWidth(400)

        note = QLabel("يعمل محلياً بالكامل — لا تُرسل أي بيانات خارج جهازك.")
        note.setObjectName("SectionDescription")
        note.setAlignment(Qt.AlignmentFlag.AlignHCenter)
        note.setWordWrap(True)
        layout.addSpacing(8)
        layout.addWidget(note)
        credit = QLabel("scrcpy مشروع مفتوح المصدر من Genymobile.")
        credit.setObjectName("StatusCaption")
        credit.setAlignment(Qt.AlignmentFlag.AlignHCenter)
        credit.setOpenExternalLinks(True)
        credit.setText(
            '<a href="https://github.com/Genymobile/scrcpy" style="color:#7FA1A8; text-decoration:none;">'
            "scrcpy مشروع مفتوح المصدر من Genymobile.</a>"
        )
        layout.addWidget(credit)
        layout.addStretch(1)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setWidget(content)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        return scroll

    # ─────────────────────────── الحفظ ───────────────────────────
    def _show_error(self, message: str, tab_index: int, field: QLineEdit | None = None) -> None:
        self.error_label.setText(message)
        self.error_label.show()
        self.tabs.setCurrentIndex(tab_index)
        if field is not None:
            field.setFocus()
            field.selectAll()

    def _save(self) -> None:
        scrcpy_text = self.scrcpy_edit.text().strip()
        if scrcpy_text:
            if not is_executable(scrcpy_text):
                self._show_error("مسار scrcpy غير صالح. اختر الملف التنفيذي نفسه.", 0, self.scrcpy_edit)
                return
        elif not find_scrcpy(""):
            self._show_error(
                "لم يُعثر على scrcpy. حدّد مساره يدوياً قبل الحفظ، أو ثبّت scrcpy أولاً.",
                0,
                self.scrcpy_edit,
            )
            return

        adb_text = self.adb_edit.text().strip()
        if adb_text and not is_executable(adb_text):
            self._show_error("مسار adb غير صالح. اختر الملف التنفيذي نفسه.", 0, self.adb_edit)
            return

        try:
            shlex.split(self.extra_edit.text())
        except ValueError:
            self._show_error("وسائط إضافية تحتوي علامة اقتباس غير مغلقة.", 1, self.extra_edit)
            return

        new_args: dict[str, str] = {}
        for preset in PRESETS:
            edit = self.command_edits[preset.key]
            value = edit.text().strip()
            try:
                shlex.split(value)
            except ValueError:
                self._show_error(
                    f"أمر «{preset.title}» يحتوي علامة اقتباس غير مغلقة.", 1, edit
                )
                return
            if value != preset.default_args:
                new_args[preset.key] = value

        self.config.scrcpy_path = scrcpy_text
        self.config.adb_path = adb_text
        self.config.extra_args = self.extra_edit.text().strip()
        self.config.preset_args = new_args
        self.error_label.hide()
        self.accept()


class MainWindow(QWidget):
    def __init__(self):
        super().__init__()
        self.config = Config.load()
        self.tools = discover_tools(self.config)
        self.devices: list[Device] = []
        self._scanning = False
        self._manual_scan = False
        self._last_scan_error = ""
        self._last_device_signature: tuple[tuple[str, str], ...] | None = None
        self._known_online: set[str] = set()
        self._process: QProcess | None = None
        self._active_key: str | None = None
        self._stopping = False
        self._pending_restart_key: str | None = None
        self._recording_path: Path | None = None
        self._output_buffer = ""
        self._process_log = ""
        self._closing = False
        self._pool = QThreadPool(self)
        self._pool.setMaxThreadCount(2)
        self._shortcuts: list[QShortcut] = []

        self.setWindowTitle(f"{APP_NAME} — واجهة scrcpy")
        self.setWindowIcon(theme.app_icon())
        self.setMinimumSize(1000, 700)
        self._apply_initial_geometry()

        self._build_ui()
        self._setup_shortcuts()
        self._apply_config_to_ui()
        self._initial_log()
        self._update_header_status()

        self._scan_timer = QTimer(self)
        self._scan_timer.setInterval(7000)
        self._scan_timer.timeout.connect(self.refresh_devices)
        self._scan_timer.start()
        QTimer.singleShot(250, self.refresh_devices)

    # ─────────────────────────── بناء الواجهة ───────────────────────────
    def _apply_initial_geometry(self) -> None:
        screen = QApplication.primaryScreen()
        available = screen.availableGeometry() if screen else None
        width = self.config.window_width
        height = self.config.window_height
        if available:
            width = min(width, max(1000, available.width() - 60))
            height = min(height, max(700, available.height() - 60))
        self.resize(max(1000, width), max(700, height))
        if available:
            self.move(
                available.x() + (available.width() - self.width()) // 2,
                available.y() + (available.height() - self.height()) // 2,
            )

    def paintEvent(self, event) -> None:  # type: ignore[no-untyped-def]
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.fillRect(self.rect(), QColor(theme.BG))

        width = max(1, self.width())
        height = max(1, self.height())
        violet_glow = QRadialGradient(width * 0.86, height * 0.02, width * 0.58)
        violet_glow.setColorAt(0.0, QColor(105, 83, 255, 54))
        violet_glow.setColorAt(0.55, QColor(105, 83, 255, 14))
        violet_glow.setColorAt(1.0, QColor(105, 83, 255, 0))
        painter.fillRect(self.rect(), violet_glow)

        cyan_glow = QRadialGradient(width * 0.08, height * 0.88, width * 0.46)
        cyan_glow.setColorAt(0.0, QColor(52, 220, 204, 26))
        cyan_glow.setColorAt(0.65, QColor(52, 220, 204, 7))
        cyan_glow.setColorAt(1.0, QColor(52, 220, 204, 0))
        painter.fillRect(self.rect(), cyan_glow)

        top_line = QLinearGradient(0, 0, width, 0)
        top_line.setColorAt(0.0, QColor(255, 255, 255, 0))
        top_line.setColorAt(0.5, QColor(255, 255, 255, 22))
        top_line.setColorAt(1.0, QColor(255, 255, 255, 0))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.fillRect(QRectF(0, 0, width, 1), top_line)
        painter.end()

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(26, 16, 26, 16)
        root.setSpacing(12)

        header = QHBoxLayout()
        header.setSpacing(10)
        logo = QLabel()
        logo.setPixmap(theme.logo_pixmap(40))
        logo.setFixedSize(40, 40)
        header.addWidget(logo, 0, Qt.AlignmentFlag.AlignVCenter)
        brand = QVBoxLayout()
        brand.setSpacing(0)
        title = QLabel(APP_NAME)
        title.setObjectName("BrandTitle")
        subtitle = QLabel("واجهة عربية أنيقة لـ scrcpy")
        subtitle.setObjectName("BrandSubtitle")
        brand.addWidget(title)
        brand.addWidget(subtitle)
        header.addLayout(brand, 0)
        header.addStretch(1)
        self.status_pill = StatusPill(self)
        header.addWidget(self.status_pill, 0, Qt.AlignmentFlag.AlignVCenter)
        self.settings_button = icon_button("settings", "الإعدادات (Ctrl+,)", theme.MUTED, 36, 17)
        self.settings_button.clicked.connect(self.open_settings)
        header.addWidget(self.settings_button, 0, Qt.AlignmentFlag.AlignVCenter)
        root.addLayout(header)

        hero = QVBoxLayout()
        hero.setSpacing(2)
        hero_line = QHBoxLayout()
        hero_line.setSpacing(7)
        first = QLabel("هاتفك على شاشتك،")
        first.setObjectName("HeroTitle")
        accent = QLabel("مباشرة وبلا قصّ.")
        accent.setObjectName("HeroAccent")
        hero_line.addWidget(first, 0)
        hero_line.addWidget(accent, 0)
        hero_line.addStretch(1)
        badge = QLabel("عرض واحد بكل الخيارات")
        badge.setObjectName("HeroBadge")
        hero_line.addWidget(badge, 0, Qt.AlignmentFlag.AlignVCenter)
        hero.addLayout(hero_line)
        hero_subtitle = QLabel("اختر الهاتف من الأجهزة المتصلة واضبط الخيارات مسبقاً؛ ستُطبَّق كلها عند بدء العرض.")
        hero_subtitle.setObjectName("HeroSubtitle")
        hero.addWidget(hero_subtitle)
        root.addLayout(hero)

        self.warning_banner = WarningBanner(self)
        self.warning_banner.settings_requested.connect(self.open_settings)
        root.addWidget(self.warning_banner)

        self.device_card = DeviceCard(self)
        self.device_card.refresh_requested.connect(lambda: self.refresh_devices(manual=True))
        self.device_card.target_changed.connect(self._on_target_changed)
        root.addWidget(self.device_card)

        self.deck = ControlDeck(self)
        self.deck.start_requested.connect(self.start_session)
        self.deck.stop_requested.connect(self.stop_session)
        self.deck.restart_requested.connect(self.restart_session)
        self.deck.fullscreen_toggled.connect(self._on_fullscreen_toggled)
        self.deck.stretch_toggled.connect(self._on_stretch_toggled)
        self.deck.screen_off_toggled.connect(self._on_screen_off_toggled)
        self.deck.show_touches_toggled.connect(self._on_show_touches_toggled)
        self.deck.record_toggled.connect(self._on_record_toggled)
        self.deck.stay_awake_toggled.connect(self._on_stay_awake_toggled)
        self.deck.screensaver_toggled.connect(self._on_screensaver_toggled)
        self.deck.no_control_toggled.connect(self._on_no_control_toggled)
        self.deck.audio_changed.connect(self._on_audio_changed)
        self.deck.fps_changed.connect(self._on_fps_changed)
        self.deck.max_size_changed.connect(self._on_max_size_changed)
        self.deck.record_dir_changed.connect(self._on_record_dir_changed)
        self.deck.browse_record_requested.connect(self._browse_record_dir)
        root.addWidget(self.deck)

        self.log = LogView(self)
        self.log.notified.connect(lambda message: self.show_toast(message))
        root.addWidget(self.log, 1)

        self.toast = Toast(self)

    def _setup_shortcuts(self) -> None:
        refresh = QShortcut(QKeySequence("F5"), self)
        refresh.activated.connect(lambda: self.refresh_devices(manual=True))
        self._shortcuts.append(refresh)
        settings = QShortcut(QKeySequence("Ctrl+,"), self)
        settings.activated.connect(self.open_settings)
        self._shortcuts.append(settings)
        clear = QShortcut(QKeySequence("Ctrl+L"), self)
        clear.activated.connect(self.log.clear)
        self._shortcuts.append(clear)
        restart = QShortcut(QKeySequence("Ctrl+R"), self)
        restart.activated.connect(self.restart_session)
        self._shortcuts.append(restart)
        start = QShortcut(QKeySequence("Ctrl+Return"), self)
        start.activated.connect(self.deck.start_button.click)
        self._shortcuts.append(start)

    def _selected_device(self) -> Device | None:
        return choose_device(self.devices, self.config.target_serial)

    def _apply_config_to_ui(self) -> None:
        self.device_card.set_targets(self.devices, self.config.target_serial)
        self.warning_banner.setVisible(self.tools.scrcpy_path is None)
        self.device_card.set_device([], None, self.config.target_serial)
        self.deck.apply_options(self.config.options)
        self.deck.set_can_start(False)

    def _initial_log(self) -> None:
        self.log.append(f"مرحباً بك في {APP_NAME} — أسرع طريق بين هاتفك وشاشتك.", "info")
        if self.tools.scrcpy_path:
            version = _short_tool_version(self.tools.scrcpy_version, "scrcpy")
            self.log.append(f"{version} جاهز للعمل. اختر الهاتف ثم ابدأ العرض.", "success")
        else:
            self.log.append(
                "لم أعثر على scrcpy. افتح الإعدادات وحدّد مساره، ثم ابدأ العرض.", "error"
            )
        self.log.append(
            "تلميح: اضبط كل الخيارات قبل البدء؛ ستُطبَّق مع العرض الجديد.", "info"
        )

    # ─────────────────────────── فحص الأجهزة ───────────────────────────
    def refresh_devices(self, manual: bool = False) -> None:
        if self._scanning:
            if manual:
                self.show_toast("الفحص جارٍ بالفعل…")
            return
        if not self.tools.adb_path:
            message = "لم أعثر على adb. ثبّت platform-tools أو حدّد مساره من الإعدادات."
            self.device_card.set_error(message)
            self._update_header_status()
            if manual:
                self.show_toast(message, "error")
            return
        self._scanning = True
        self._manual_scan = manual
        self.device_card.set_refreshing(True)
        if not self.devices and self._active_key is None:
            self.status_pill.set_status("جارٍ الفحص…", "running")
        if self._active_key is None:
            self.log.set_status("يفحص الأجهزة", theme.AMBER)

        task = DeviceScanTask(self.tools.adb_path)
        task.signals.finished.connect(self._on_devices)
        task.signals.failed.connect(self._on_scan_failed)
        self._pool.start(task)

    def _on_devices(self, devices: list[Device]) -> None:
        self._scanning = False
        self.device_card.set_refreshing(False)
        previous_signature = self._last_device_signature
        previous_online = set(self._known_online)
        self.devices = devices
        online = [device for device in devices if device.online]
        if self._active_key is None and not self.config.target_serial.strip() and online:
            first = choose_device(devices, "")
            if first is not None:
                self.config.target_serial = first.serial
                self.config.save()
        selected = self._selected_device()
        self.device_card.set_targets(devices, self.config.target_serial)
        self.device_card.set_device(devices, selected, self.config.target_serial)
        if self._active_key is not None:
            self.device_card.target_combo.setEnabled(False)
        else:
            self.deck.set_can_start(selected is not None)
        signature = tuple(sorted((device.serial, device.state) for device in devices))
        self._last_device_signature = signature
        self._known_online = {device.serial for device in devices if device.online}

        if previous_signature is None:
            if selected:
                self.log.append(
                    f"تم العثور على هاتف: {selected.model} ({selected.kind}).", "success"
                )
            elif online:
                self.log.append("اختر الهاتف المطلوب من قائمة الأجهزة المتصلة.", "info")
            else:
                self.log.append("لا يوجد هاتف متصل بعد.", "warning")
        elif signature != previous_signature:
            if selected and selected.serial not in previous_online:
                self.log.append(
                    f"تم اكتشاف هاتف: {selected.model} ({selected.kind}).", "success"
                )
            elif previous_online and not self._known_online:
                self.log.append("انقطع اتصال الهاتف.", "warning")
            elif previous_online - self._known_online:
                self.log.append("تم فصل أحد الأجهزة.", "warning")

        self._update_header_status()
        self._restore_log_status()
        if self._manual_scan:
            if selected:
                self.show_toast(
                    f"تم تحديث الأجهزة — {selected.model} ({selected.kind})."
                )
            elif self.config.target_serial:
                self.show_toast("الهاتف المحدد غير متصل حالياً.", "error")
            else:
                self.show_toast("تم تحديث الأجهزة. لا يوجد هاتف متصل.")
        self._manual_scan = False

    def _on_scan_failed(self, message: str) -> None:
        self._scanning = False
        self.device_card.set_refreshing(False)
        self.device_card.set_error(message)
        if self._manual_scan or message != self._last_scan_error:
            self.log.append(message, "error")
        self._last_scan_error = message
        self._update_header_status()
        if self._active_key is None:
            self.log.set_status("تعذّر الفحص", theme.RED)
        if self._manual_scan:
            self.show_toast(message, "error")
        self._manual_scan = False

    # ─────────────────────────── اختيار الهاتف ───────────────────────────
    def _on_target_changed(self, serial: str) -> None:
        if self._active_key is not None:
            self.device_card.set_targets(self.devices, self.config.target_serial)
            self.show_toast("أوقف العرض قبل تغيير الهاتف.", "error")
            return
        serial = serial.strip()
        self.config.target_serial = serial
        self.config.save()
        selected = self._selected_device()
        self.device_card.set_targets(self.devices, self.config.target_serial)
        self.device_card.set_device(self.devices, selected, self.config.target_serial)
        self.deck.set_can_start(selected is not None)
        self._update_header_status()
        if selected is not None:
            self.log.append(
                f"اختيار الهاتف «{selected.model}» عبر {selected.kind}.", "success"
            )
            self.show_toast(f"اختيار الهاتف: {selected.model} ({selected.kind}).")
        else:
            self.log.append("لم يُحدَّد هاتف متصل. اختر هاتفاً من القائمة.", "warning")
            self.show_toast("اختر هاتفاً متصلاً من القائمة.", "error")

    # ─────────────────────────── حالة الواجهة ───────────────────────────
    def _update_header_status(self) -> None:
        online = [device for device in self.devices if device.online]
        selected = self._selected_device()
        tooltip_parts = []
        if self.tools.scrcpy_path:
            tooltip_parts.append(_short_tool_version(self.tools.scrcpy_version, "scrcpy"))
        if online:
            tooltip_parts.append(f"{len(online)} جهاز متصل")
        else:
            tooltip_parts.append("لا يوجد جهاز متصل")
        tooltip = "  ·  ".join(tooltip_parts)

        if self._active_key is not None:
            if self._stopping:
                self.status_pill.set_status("جارٍ الإيقاف…", "warning", tooltip)
            else:
                self.status_pill.set_status("العرض جارٍ", "running", tooltip)
            return
        if self._scanning and not self.devices:
            self.status_pill.set_status("جارٍ الفحص…", "running", tooltip)
            return
        if not self.tools.scrcpy_path:
            self.status_pill.set_status("بحاجة إلى إعداد", "error", "لم يُعثر على scrcpy")
            return
        if not self.tools.adb_path:
            self.status_pill.set_status("ADB غير متاح", "warning", "لم يُعثر على adb")
            return
        if selected:
            if selected.is_usb:
                text = "الهاتف متصل — USB"
            elif selected.is_emulator:
                text = "جاهز — محاكي"
            else:
                text = "جاهز — Wi-Fi"
            self.status_pill.set_status(text, "ready", tooltip)
        elif self.config.target_serial:
            self.status_pill.set_status("الهاتف المحدد غير متصل", "warning", tooltip)
        elif online:
            self.status_pill.set_status("اختر هاتفاً", "warning", tooltip)
        else:
            self.status_pill.set_status("بانتظار الهاتف", "warning", tooltip)

    def _restore_log_status(self) -> None:
        if self._active_key is not None:
            self.log.set_status("مباشر", theme.CYAN)
        else:
            self.log.set_status("جاهز", theme.DIM)

    def _set_session_ui(self, active: bool) -> None:
        self._active_key = "direct" if active else None
        self.device_card.target_combo.setEnabled(
            not active and any(device.online for device in self.devices)
        )
        self.deck.set_session(
            active,
            stopping=self._stopping,
            record_active=active and self.config.options.record,
        )
        if not active:
            self.deck.apply_options(self.config.options)
        self.deck.set_can_start(self._selected_device() is not None)
        self._update_header_status()
        if active:
            self.log.set_status("مباشر", theme.CYAN)
            self.status_pill.setToolTip("العرض المباشر يعمل الآن.")
        else:
            self.log.set_status("جاهز", theme.DIM)

    def _refresh_deck_state(self) -> None:
        busy = self._active_key is not None
        self.deck.set_session(
            busy,
            stopping=self._stopping,
            record_active=busy and self.config.options.record,
        )
        self.deck.set_can_start(self._selected_device() is not None)

    # ─────────────────────────── حفظ الخيارات ───────────────────────────
    def _sync_options_from_deck(self) -> None:
        options = self.config.options
        options.fullscreen = self.deck.fullscreen_button.isChecked()
        options.stretch = self.deck.stretch_button.isChecked()
        options.turn_screen_off = self.deck.screen_off_button.isChecked()
        options.show_touches = self.deck.show_touches_button.isChecked()
        options.record = self.deck.record_button.isChecked()
        options.stay_awake = self.deck.stay_awake_button.isChecked()
        options.disable_screensaver = self.deck.screensaver_button.isChecked()
        options.no_control = self.deck.no_control_button.isChecked()
        options.audio_mode = str(self.deck.audio_combo.currentData() or "device")
        options.max_fps = str(self.deck.fps_combo.currentData() or "")
        options.max_size = str(self.deck.max_size_combo.currentData() or "")
        options.record_dir = self.deck.record_dir()
        self.config.save()

    def _note_next_start(self, message: str) -> None:
        if self._active_key is not None:
            self.log.append(f"{message} يُطبَّق عند العرض القادم.", "info")
            self.show_toast("حُفظ. سيُطبَّق عند العرض القادم.")
        else:
            self.show_toast("حُفظ الخيار. سيُطبَّق عند بدء العرض.")

    def _on_stay_awake_toggled(self, _enabled: bool) -> None:
        self._sync_options_from_deck()
        self._note_next_start("خيار إبقاء الهاتف صاحياً")

    def _on_screensaver_toggled(self, _enabled: bool) -> None:
        self._sync_options_from_deck()
        self._note_next_start("خيار منع سكون الحاسوب")

    def _on_no_control_toggled(self, _enabled: bool) -> None:
        self._sync_options_from_deck()
        self._note_next_start("خيار العرض فقط")

    def _on_audio_changed(self, _value: str) -> None:
        self._sync_options_from_deck()
        self._note_next_start("مصدر الصوت")

    def _on_fps_changed(self, _value: str) -> None:
        self._sync_options_from_deck()
        self._note_next_start("حد الإطارات")

    def _on_max_size_changed(self, _value: str) -> None:
        self._sync_options_from_deck()
        self._note_next_start("أقصى دقة")

    def _on_record_dir_changed(self, path: str) -> None:
        self.config.options.record_dir = path.strip()[:500]
        self.config.save()
        if self._active_key is not None:
            self.log.append("سيُستخدم مجلد التسجيل الجديد في العرض القادم.", "info")
        self.show_toast("حُفظ مجلد التسجيل.")

    def _browse_record_dir(self) -> None:
        current = self.deck.record_dir()
        start = Path(current).expanduser() if current else Path.home()
        if not start.exists() or not start.is_dir():
            start = Path.home()
        folder = QFileDialog.getExistingDirectory(
            self,
            "اختيار مجلد التسجيل",
            str(start),
            options=QFileDialog.Option.DontUseNativeDialog | QFileDialog.Option.ShowDirsOnly,
        )
        if folder:
            self.deck.record_dir_edit.setText(folder)
            self._on_record_dir_changed(folder)

    # ─────────────────────────── تشغيل scrcpy ───────────────────────────
    def start_session(self) -> None:
        if self._active_key is not None:
            self.stop_session()
            return
        if not self.tools.scrcpy_path:
            self.warning_banner.show()
            self.show_toast("لم أعثر على scrcpy. حدّد مساره من الإعدادات أولاً.", "error")
            return
        device = self._selected_device()
        if device is None:
            self.deck.set_can_start(False)
            self.log.append("لا يوجد هاتف متصل محدد. حدّث الأجهزة واختر هاتفاً.", "warning")
            self.show_toast("اختر هاتفاً متصلاً من القائمة أولاً.", "error")
            return

        preset = PRESETS[0]
        options = self.config.options
        # يُثبَّت الهاتف المختار قبل البدء حتى تُبنى كل الأوامر عليه.
        self.config.target_serial = device.serial
        self.config.save()

        record_path: Path | None = None
        if options.record:
            try:
                record_path = make_recording_path(options.record_dir)
            except ToolError as exc:
                self.log.append(str(exc), "error")
                self.show_toast(str(exc), "error")
                return

        window_geometry = None
        if options.stretch and not options.fullscreen:
            window_geometry = self._stretch_geometry()

        try:
            plan = build_launch_plan(
                preset,
                self.config,
                self.tools.scrcpy_path,
                device=device,
                window_geometry=window_geometry,
                record_path=record_path,
            )
        except ToolError as exc:
            self.log.append(str(exc), "error")
            self.show_toast(str(exc), "error")
            return

        self._output_buffer = ""
        self._process_log = ""
        self._stopping = False
        self._pending_restart_key = None
        self._recording_path = record_path
        self.log.append(f"بدء العرض على {device.model} عبر {device.kind}.", "info")
        if options.turn_screen_off and options.no_control:
            options.no_control = False
            self.config.save()
            self.log.append(
                "إطفاء الشاشة يحتاج التحكم؛ أُلغي «عرض فقط» لهذه الجلسة.", "warning"
            )
        if record_path is not None:
            self.log.append(f"سيُسجَّل الفيديو إلى: {record_path}", "info")
        self.log.append(plan.display, "cmd")
        self._set_session_ui(True)

        process = QProcess(self)
        process.setProcessChannelMode(QProcess.ProcessChannelMode.MergedChannels)
        process.readyReadStandardOutput.connect(self._read_process_output)
        process.finished.connect(self._on_process_finished)
        process.errorOccurred.connect(self._on_process_error)
        process.started.connect(self._on_process_started)
        process.setWorkingDirectory(str(plan.cwd))
        process.setProgram(str(plan.program))
        process.setArguments(list(plan.args))
        self._process = process
        process.start()

    def _stretch_geometry(self) -> tuple[int, int, int, int] | None:
        """يحسب نافذة كبيرة تناسب الشاشة قبل البدء، بترتيب العرض والارتفاع والموضع."""
        screen = QApplication.primaryScreen()
        if screen is None:
            return None
        area = screen.availableGeometry()
        width = max(520, area.width() - 64)
        height = max(420, area.height() - 128)
        x = area.x() + (area.width() - width) // 2
        y = max(area.y(), area.y() + 58)
        return width, height, x, y

    # ─────────────────────────── خيارات ما قبل العرض ───────────────────────────
    def _on_fullscreen_toggled(self, _enabled: bool) -> None:
        if self._active_key is not None:
            return
        self._sync_options_from_deck()
        self._note_next_start("ملء الشاشة")

    def _on_stretch_toggled(self, _enabled: bool) -> None:
        if self._active_key is not None:
            return
        self._sync_options_from_deck()
        self._note_next_start("التمدد")

    def _on_screen_off_toggled(self, enabled: bool) -> None:
        if self._active_key is not None:
            return
        self._sync_options_from_deck()
        if enabled and self.deck.no_control_button.isChecked():
            self.log.append(
                "إطفاء الشاشة يحتاج التحكم؛ سيُلغى «عرض فقط» تلقائياً عند البدء.",
                "warning",
            )
        self._note_next_start("إطفاء الشاشة")

    def _on_show_touches_toggled(self, _enabled: bool) -> None:
        if self._active_key is not None:
            return
        self._sync_options_from_deck()
        self._note_next_start("إظهار اللمس")

    def _on_record_toggled(self, _enabled: bool) -> None:
        if self._active_key is not None:
            return
        self._sync_options_from_deck()
        self._note_next_start("التسجيل")

    # ─────────────────────────── إعادة التشغيل ───────────────────────────
    def restart_session(self) -> None:
        process = self._process
        if process is None or self._active_key is None or self._stopping:
            self.show_toast("لا يوجد عرض لإعادة تشغيله.")
            return
        self._pending_restart_key = self._active_key
        self.deck.set_restarting()
        self.log.append("إعادة تشغيل العرض…", "info")
        if process.state() != QProcess.ProcessState.NotRunning:
            process.terminate()
        QTimer.singleShot(2800, lambda target=process: self._force_kill(target))

    def _on_process_started(self) -> None:
        if self._closing:
            return
        self.log.set_status("مباشر", theme.CYAN)

    def _read_process_output(self) -> None:
        process = self._process
        if process is None:
            return
        data = bytes(process.readAllStandardOutput()).decode("utf-8", errors="replace")
        if not data:
            return
        self._output_buffer += data.replace("\r\n", "\n").replace("\r", "\n")
        while "\n" in self._output_buffer:
            line, self._output_buffer = self._output_buffer.split("\n", 1)
            self._emit_process_line(line)
        if len(self._output_buffer) > 8000:
            self._emit_process_line(self._output_buffer)
            self._output_buffer = ""

    def _emit_process_line(self, line: str) -> None:
        clean = line.rstrip()
        if not clean:
            return
        self._process_log = (self._process_log + clean + "\n")[-24000:]
        self.log.append(clean, "raw")

    def _on_process_error(self, error: QProcess.ProcessError) -> None:
        process = self._process
        if process is None or self._closing:
            return
        if error == QProcess.ProcessError.FailedToStart:
            message = process.errorString() or "تعذّر تشغيل scrcpy."
            self.log.append(f"تعذّر تشغيل scrcpy: {message}", "error")
            self.show_toast("تعذّر تشغيل scrcpy. تحقّق من المسار والصلاحيات.", "error")
            self._process = None
            self._pending_restart_key = None
            self._finalize_after_session()
            process.deleteLater()

    def _on_process_finished(self, exit_code: int, _status: QProcess.ExitStatus) -> None:
        process = self._process
        if process is None:
            return
        if self._output_buffer:
            self._emit_process_line(self._output_buffer)
            self._output_buffer = ""
        self._process = None
        restart_key = self._pending_restart_key
        self._pending_restart_key = None
        was_stopping = self._stopping
        log_tail = self._process_log
        self._stopping = False
        process.deleteLater()

        if self._closing:
            self._active_key = None
            return

        if restart_key is not None:
            self._report_recording()
            self._finalize_after_session()
            QTimer.singleShot(200, self.start_session)
            return

        if was_stopping:
            self.log.append("أُوقفت جلسة العرض بنجاح.", "success")
            self.show_toast("تم إيقاف العرض.")
        elif exit_code == 0:
            self.log.append("أُغلقت جلسة العرض.", "info")
        else:
            self.log.append(f"توقّف العرض برمز خروج {exit_code}.", "error")
            hint = friendly_error(log_tail)
            if hint:
                self.log.append(hint, "error")
                self.show_toast(hint, "error")
            else:
                self.show_toast("تعذّر إكمال العرض. راجع السجل للتفاصيل.", "error")
        self._report_recording()
        self._finalize_after_session()

    def _report_recording(self) -> None:
        """يعرض نتيجة ملف التسجيل الذي أنشأته جلسة scrcpy المنتهية."""
        path = self._recording_path
        self._recording_path = None
        if path is None:
            return
        try:
            size = path.stat().st_size if path.exists() else 0
        except OSError:
            size = 0
        if size > 0:
            self.log.append(f"حُفظ التسجيل في: {path}", "success")
            self.show_toast(f"حُفظ التسجيل: {path.name}")
        else:
            self.log.append("انتهى العرض دون إنشاء ملف تسجيل صالح.", "warning")

    def _finalize_after_session(self) -> None:
        self._recording_path = None
        self._stopping = False
        self._set_session_ui(False)
        self._update_header_status()

    def stop_session(self) -> None:
        process = self._process
        if process is None or self._active_key is None or self._stopping:
            return
        self._stopping = True
        self.log.append("جارٍ إيقاف العرض…", "warning")
        self._set_session_ui(True)
        if process.state() != QProcess.ProcessState.NotRunning:
            process.terminate()
        QTimer.singleShot(2800, lambda target=process: self._force_kill(target))

    def _force_kill(self, process: QProcess | None = None) -> None:
        target = process or self._process
        try:
            running = (
                target is not None
                and target.state() != QProcess.ProcessState.NotRunning
            )
        except RuntimeError:
            return
        if running:
            self.log.append("لم يستجب scrcpy؛ أجبرته على الإغلاق.", "warning")
            try:
                target.kill()
            except RuntimeError:
                pass

    # ─────────────────────────── الإعدادات ───────────────────────────
    def open_settings(self, tab: int | None = None) -> None:
        had_scrcpy = self.tools.scrcpy_path is not None
        old_extra_args = self.config.extra_args
        old_scrcpy_path = self.config.scrcpy_path
        dialog = SettingsDialog(self.config, self.tools, self)
        if tab is not None:
            dialog.tabs.setCurrentIndex(tab)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return
        self.config = dialog.config
        self.config.save()
        self.tools = discover_tools(self.config)
        self.warning_banner.setVisible(self.tools.scrcpy_path is None)
        selected = self._selected_device()
        self.device_card.set_targets(self.devices, self.config.target_serial)
        self.device_card.set_device(self.devices, selected, self.config.target_serial)
        self.deck.apply_options(self.config.options)
        self._refresh_deck_state()
        self._update_header_status()
        if self._active_key is not None and (
            old_extra_args != self.config.extra_args
            or old_scrcpy_path != self.config.scrcpy_path
        ):
            self.log.append(
                "تغيّر أمر العرض أو مساره؛ استخدم زر «إعادة» لتطبيقه.", "warning"
            )
            self.show_toast("حُفظت. استخدم زر «إعادة» لتطبيق أمر العرض الجديد.")
        if self.tools.scrcpy_path and not had_scrcpy:
            self.log.append(
                f"تم العثور على {_short_tool_version(self.tools.scrcpy_version, 'scrcpy')}.",
                "success",
            )
        elif not self.tools.scrcpy_path:
            self.log.append("لم يُعثر على scrcpy بعد. تحقّق من المسار.", "error")
        self.log.append("حُفظت الإعدادات.", "success")
        self.show_toast("تم حفظ الإعدادات بنجاح.")
        self.refresh_devices()

    # ─────────────────────────── مساعدات ───────────────────────────
    def show_toast(self, message: str, tone: str = "ok") -> None:
        if not message:
            return
        self.toast.show_message(message, tone)

    def resizeEvent(self, event) -> None:  # type: ignore[no-untyped-def]
        super().resizeEvent(event)
        if hasattr(self, "toast"):
            self.toast.reposition()

    def _save_window_state(self) -> None:
        geometry = self.normalGeometry() if self.isMaximized() else self.geometry()
        self.config.window_width = max(1000, geometry.width())
        self.config.window_height = max(700, geometry.height())
        try:
            self.config.save()
        except OSError:
            pass

    def closeEvent(self, event: QCloseEvent) -> None:
        if self._process is not None and not self._closing:
            box = QMessageBox(self)
            box.setWindowTitle(f"إنهاء {APP_NAME}")
            box.setText("هناك عرض يعمل الآن. هل تريد إيقافه وإغلاق التطبيق؟")
            box.setIcon(QMessageBox.Icon.Question)
            stop_button = box.addButton("إيقاف وإغلاق", QMessageBox.ButtonRole.DestructiveRole)
            box.addButton("البقاء", QMessageBox.ButtonRole.RejectRole)
            box.exec()
            if box.clickedButton() is not stop_button:
                event.ignore()
                return
            self._closing = True
            process = self._process
            if process is not None:
                if process.state() != QProcess.ProcessState.NotRunning:
                    process.terminate()
                if not process.waitForFinished(2500):
                    process.kill()
                    process.waitForFinished(500)
            self._process = None

        self._closing = True
        self._save_window_state()
        event.accept()
