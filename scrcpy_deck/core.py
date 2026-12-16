"""المنطق الأساسي لتطبيق «عاكس»: اكتشاف الأدوات، الأجهزة، الأوامر والإعدادات."""

from __future__ import annotations

import json
import os
import re
import shlex
import shutil
import stat
import subprocess
from dataclasses import asdict, dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Iterable

APP_ID = "scrcpy-deck"
APP_NAME = "عاكس"
APP_SUBTITLE = "واجهة عربية أنيقة لـ scrcpy"
APP_VERSION = "1.3.1"

PROJECT_ROOT = Path(__file__).resolve().parent.parent
ASSETS_DIR = PROJECT_ROOT / "assets"

CONFIG_DIR = Path(os.environ.get("XDG_CONFIG_HOME", str(Path.home() / ".config"))) / APP_ID
CONFIG_FILE = CONFIG_DIR / "config.json"


@dataclass(frozen=True)
class Preset:
    key: str
    number: int
    title: str
    subtitle: str
    accent: str
    icon: str
    default_args: str
    badge: str = ""

    @property
    def default_command(self) -> str:
        return f"./scrcpy {self.default_args}".strip()


# وضع واحد بسيط: عرض كامل للهاتف أو المحاكي، وكل التخصيص من الخيارات.
PRESETS: tuple[Preset, ...] = (
    Preset(
        key="direct",
        number=1,
        title="عرض مباشر",
        subtitle="اعرض الهاتف أو المحاكي كاملاً عبر ADB، من دون قصّ أو تعديل.",
        accent="cyan",
        icon="phone",
        default_args="",
    ),
)

PRESET_KEYS = {preset.key for preset in PRESETS}
PRESET_BY_KEY = {preset.key: preset for preset in PRESETS}

AUDIO_MODES = {"device", "mic", "none"}
FPS_VALUES = {"", "30", "60", "90", "120"}
MAX_SIZE_VALUES = {"", "720", "1080", "1440"}


@dataclass
class AdvancedOptions:
    """خيارات إضافية تُطبَّق على العرض، وتُحفظ بين الجلسات."""

    fullscreen: bool = False
    stretch: bool = False
    turn_screen_off: bool = False
    show_touches: bool = False
    stay_awake: bool = False
    disable_screensaver: bool = False
    no_control: bool = False
    audio_mode: str = "device"
    max_fps: str = ""
    max_size: str = ""
    record: bool = False
    record_dir: str = ""

    @classmethod
    def from_dict(cls, raw: object) -> "AdvancedOptions":
        options = cls()
        if not isinstance(raw, dict):
            return options
        for name in (
            "fullscreen",
            "stretch",
            "turn_screen_off",
            "show_touches",
            "stay_awake",
            "disable_screensaver",
            "no_control",
            "record",
        ):
            value = raw.get(name)
            if isinstance(value, bool):
                setattr(options, name, value)
        # ترحيل الإعدادات القديمة: render_fit="stretched" صار خيار تمدد.
        if isinstance(raw.get("render_fit"), str) and raw["render_fit"] == "stretched":
            options.stretch = True
        audio_mode = raw.get("audio_mode")
        if isinstance(audio_mode, str) and audio_mode in AUDIO_MODES:
            options.audio_mode = audio_mode
        max_fps = str(raw.get("max_fps", ""))
        if max_fps in FPS_VALUES:
            options.max_fps = max_fps
        max_size = str(raw.get("max_size", ""))
        if max_size in MAX_SIZE_VALUES:
            options.max_size = max_size
        record_dir = raw.get("record_dir")
        if isinstance(record_dir, str):
            options.record_dir = record_dir.strip()[:500]
        return options

    def to_dict(self) -> dict[str, object]:
        return asdict(self)

    def args(self) -> list[str]:
        args: list[str] = []
        if self.turn_screen_off:
            args.append("--turn-screen-off")
        if self.show_touches:
            args.append("--show-touches")
        if self.stay_awake:
            args.append("--stay-awake")
        if self.disable_screensaver:
            args.append("--disable-screensaver")
        # إطفاء الشاشة يحتاج قناة التحكم؛ «عرض فقط» يتنازل عنها عند تفعيله.
        if self.no_control and not self.turn_screen_off:
            args.append("--no-control")
        if self.audio_mode == "mic":
            args.append("--audio-source=mic")
        elif self.audio_mode == "none":
            args.append("--no-audio")
        if self.max_fps:
            args.append(f"--max-fps={self.max_fps}")
        if self.fullscreen:
            args.append("--fullscreen")
        return args


@dataclass
class Config:
    scrcpy_path: str = ""
    adb_path: str = ""
    target_serial: str = ""
    extra_args: str = ""
    preset_args: dict[str, str] = field(default_factory=dict)
    options: AdvancedOptions = field(default_factory=AdvancedOptions)
    window_width: int = 1220
    window_height: int = 810

    @classmethod
    def load(cls, path: Path | None = None) -> "Config":
        path = path or CONFIG_FILE
        config = cls()
        try:
            raw = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError, TypeError):
            return config
        if not isinstance(raw, dict):
            return config

        if isinstance(raw.get("scrcpy_path"), str):
            config.scrcpy_path = raw["scrcpy_path"]
        if isinstance(raw.get("adb_path"), str):
            config.adb_path = raw["adb_path"]
        if isinstance(raw.get("target_serial"), str):
            config.target_serial = raw["target_serial"].strip()
        if isinstance(raw.get("extra_args"), str):
            config.extra_args = raw["extra_args"]
        config.options = AdvancedOptions.from_dict(raw.get("options"))
        if isinstance(raw.get("window_width"), int):
            config.window_width = max(960, min(3200, raw["window_width"]))
        if isinstance(raw.get("window_height"), int):
            config.window_height = max(680, min(2400, raw["window_height"]))

        preset_args = raw.get("preset_args")
        if isinstance(preset_args, dict):
            for key, value in preset_args.items():
                if key in PRESET_KEYS and isinstance(value, str):
                    config.preset_args[key] = value
        return config

    def save(self, path: Path | None = None) -> None:
        path = path or CONFIG_FILE
        path.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "scrcpy_path": self.scrcpy_path,
            "adb_path": self.adb_path,
            "target_serial": self.target_serial,
            "extra_args": self.extra_args,
            "preset_args": self.preset_args,
            "options": self.options.to_dict(),
            "window_width": self.window_width,
            "window_height": self.window_height,
        }
        tmp = path.with_suffix(".json.tmp")
        tmp.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        tmp.replace(path)

    def args_for(self, preset: Preset) -> str:
        return self.preset_args.get(preset.key, preset.default_args)

    def reset_presets(self) -> None:
        self.preset_args.clear()


@dataclass
class Device:
    serial: str
    state: str
    model: str
    is_usb: bool
    is_emulator: bool
    android_version: str = ""
    resolution: str = ""
    battery: int | None = None

    @property
    def online(self) -> bool:
        return self.state == "device"

    @property
    def kind(self) -> str:
        if self.is_emulator:
            return "محاكي"
        if self.is_usb:
            return "USB"
        return "Wi-Fi"

    def resolution_size(self) -> tuple[int, int] | None:
        match = re.search(r"(\d{3,5})\s*[x×]\s*(\d{3,5})", self.resolution)
        if not match:
            return None
        width, height = int(match.group(1)), int(match.group(2))
        if width < 100 or height < 100:
            return None
        return width, height


@dataclass
class Tools:
    scrcpy_path: Path | None = None
    adb_path: Path | None = None
    scrcpy_version: str = ""
    adb_version: str = ""


@dataclass(frozen=True)
class LaunchPlan:
    program: Path
    args: tuple[str, ...]
    cwd: Path
    display: str


class ToolError(RuntimeError):
    """خطأ مفهوم للمستخدم أثناء تشغيل أداة خارجية."""


def _expand(path: str | Path) -> Path:
    return Path(path).expanduser()


def is_executable(path: str | Path | None) -> bool:
    if not path:
        return False
    candidate = _expand(path)
    try:
        mode = candidate.stat().st_mode
    except OSError:
        return False
    return candidate.is_file() and stat.S_ISREG(mode) and os.access(candidate, os.X_OK)


def _first_executable(candidates: Iterable[Path | None]) -> Path | None:
    seen: set[Path] = set()
    for candidate in candidates:
        if not candidate:
            continue
        try:
            resolved = candidate.expanduser().resolve()
        except OSError:
            resolved = candidate.expanduser()
        if resolved in seen:
            continue
        seen.add(resolved)
        if is_executable(resolved):
            return resolved
    return None


def find_scrcpy(configured: str = "") -> Path | None:
    """يبحث عن scrcpy في المسار المحدد، بجوار التطبيق، ثم في المسارات الشائعة."""
    home = Path.home()
    candidates: list[Path | None] = [
        _expand(configured) if configured.strip() else None,
        PROJECT_ROOT / "scrcpy",
        PROJECT_ROOT / "bin" / "scrcpy",
        PROJECT_ROOT / "vendor" / "scrcpy" / "scrcpy",
        PROJECT_ROOT / "vendor" / "scrcpy",
        Path.cwd() / "scrcpy",
    ]

    which = shutil.which("scrcpy")
    if which:
        candidates.append(Path(which))

    candidates.extend(
        [
            home / ".local" / "bin" / "scrcpy",
            home / ".local" / "share" / APP_ID / "scrcpy" / "scrcpy",
            home / ".local" / "share" / APP_ID / "bin" / "scrcpy",
            Path("/usr/local/bin/scrcpy"),
            Path("/usr/bin/scrcpy"),
            Path("/opt/scrcpy/scrcpy"),
            Path("/snap/bin/scrcpy"),
        ]
    )

    patterns = (
        "scrcpy-linux-*/scrcpy-linux-*/scrcpy",
        "scrcpy-linux-*/scrcpy",
        "scrcpy*/scrcpy",
        "Downloads/scrcpy-linux-*/scrcpy-linux-*/scrcpy",
        "Downloads/scrcpy*/scrcpy",
        "Downloads/scrcpy*/*/scrcpy",
        "Desktop/scrcpy-linux-*/scrcpy-linux-*/scrcpy",
        "Desktop/scrcpy*/scrcpy",
        "التنزيلات/scrcpy-linux-*/scrcpy-linux-*/scrcpy",
        "التنزيلات/scrcpy*/scrcpy",
    )
    globbed: list[Path] = []
    for pattern in patterns:
        try:
            globbed.extend(home.glob(pattern))
        except OSError:
            continue
    # أحدث نسخة محمّلة أولاً
    unique_globbed = {p.resolve(): p for p in globbed if is_executable(p)}
    candidates.extend(
        path for path in sorted(unique_globbed.values(), key=lambda p: p.stat().st_mtime, reverse=True)
    )
    return _first_executable(candidates)


def find_adb(configured: str = "", scrcpy_path: Path | None = None) -> Path | None:
    home = Path.home()
    candidates: list[Path | None] = []
    if configured.strip():
        candidates.append(_expand(configured))
    if scrcpy_path:
        candidates.append(scrcpy_path.parent / "adb")
    which = shutil.which("adb")
    if which:
        candidates.append(Path(which))
    candidates.extend(
        [
            home / ".local" / "bin" / "adb",
            home / "Android" / "Sdk" / "platform-tools" / "adb",
            home / "Android" / "platform-tools" / "adb",
            Path("/usr/local/bin/adb"),
            Path("/usr/bin/adb"),
        ]
    )
    return _first_executable(candidates)


def tool_version(program: Path | None, kind: str = "scrcpy") -> str:
    if not program:
        return ""
    command = [str(program), "version"] if kind == "adb" else [str(program), "--version"]
    try:
        result = subprocess.run(
            command,
            capture_output=True,
            text=True,
            timeout=4,
            errors="replace",
        )
    except (OSError, subprocess.TimeoutExpired):
        return ""
    output = (result.stdout or result.stderr or "").strip()
    return output.splitlines()[0].strip() if output else ""


def discover_tools(config: Config) -> Tools:
    scrcpy_path = find_scrcpy(config.scrcpy_path)
    adb_path = find_adb(config.adb_path, scrcpy_path)
    return Tools(
        scrcpy_path=scrcpy_path,
        adb_path=adb_path,
        scrcpy_version=tool_version(scrcpy_path, "scrcpy"),
        adb_version=tool_version(adb_path, "adb"),
    )


def _run_adb(adb_path: Path, args: list[str], timeout: float = 6.0) -> str:
    command = [str(adb_path), *args]
    try:
        result = subprocess.run(
            command,
            capture_output=True,
            text=True,
            timeout=timeout,
            errors="replace",
        )
    except FileNotFoundError as exc:
        raise ToolError("لم أعثر على أداة adb. حدّد مسارها من الإعدادات.") from exc
    except subprocess.TimeoutExpired as exc:
        raise ToolError("استغرق adb وقتاً طويلاً دون استجابة. أعد المحاولة.") from exc
    except OSError as exc:
        raise ToolError(f"تعذّر تشغيل adb: {exc}") from exc

    if result.returncode != 0:
        detail = (result.stderr or result.stdout or "").strip()
        raise ToolError(detail or "أعاد adb خطأً غير معروف.")
    return result.stdout or ""


def parse_adb_devices(output: str) -> list[Device]:
    devices: list[Device] = []
    for raw_line in output.splitlines():
        line = raw_line.strip()
        if not line or line.startswith("List of devices") or line.startswith("*"):
            continue
        parts = line.split()
        if len(parts) < 2:
            continue
        serial, state = parts[0], parts[1]
        attrs: dict[str, str] = {}
        for part in parts[2:]:
            if ":" in part:
                key, value = part.split(":", 1)
                attrs[key] = value
        is_emulator = serial.startswith("emulator-")
        is_usb = (not is_emulator) and ("usb" in attrs or ":" not in serial)
        model = attrs.get("model") or attrs.get("device") or serial
        model = model.replace("_", " ").strip()
        devices.append(
            Device(
                serial=serial,
                state=state,
                model=model,
                is_usb=is_usb,
                is_emulator=is_emulator,
            )
        )
    return devices


def _query_device_details(adb_path: Path, device: Device) -> Device:
    if not device.online:
        return device
    command = (
        "getprop ro.product.model; "
        "getprop ro.build.version.release; "
        "wm size; "
        "dumpsys battery | grep -m1 'level:'"
    )
    try:
        output = _run_adb(
            adb_path,
            ["-s", device.serial, "shell", command],
            timeout=5.0,
        )
    except ToolError:
        return device

    lines = [line.strip() for line in output.splitlines() if line.strip()]
    if lines:
        reported_model = lines[0].replace("_", " ").strip()
        if reported_model:
            device.model = reported_model
    for line in lines[1:4]:
        if re.fullmatch(r"\d+(?:\.\d+){0,2}", line):
            device.android_version = line
            break
    size_match = re.search(r"(\d{3,5})x(\d{3,5})", output)
    if size_match:
        device.resolution = f"{size_match.group(1)}x{size_match.group(2)}"
    battery_match = re.search(r"level:\s*(\d{1,3})", output)
    if battery_match:
        try:
            device.battery = max(0, min(100, int(battery_match.group(1))))
        except ValueError:
            pass
    return device


def scan_devices(adb_path: Path | None, with_details: bool = True) -> list[Device]:
    if not adb_path:
        raise ToolError("لم أعثر على adb. ثبّت platform-tools أو حدّد مسار adb من الإعدادات.")
    output = _run_adb(adb_path, ["devices", "-l"])
    devices = parse_adb_devices(output)
    if with_details:
        # تفاصيل أول جهازين فقط، حفاظاً على سرعة التحديث
        for device in devices[:2]:
            _query_device_details(adb_path, device)
    return devices


def choose_device(devices: list[Device], target_serial: str = "") -> Device | None:
    online = [device for device in devices if device.online]
    serial = target_serial.strip()
    if serial:
        for device in online:
            if device.serial == serial:
                return device
        return None
    # عند عدم وجود اختيار محفوظ، نفضّل هاتف USB ثم أول جهاز متاح.
    for device in online:
        if device.is_usb:
            return device
    return online[0] if online else None


def _remove_device_selectors(args: list[str]) -> list[str]:
    filtered: list[str] = []
    skip_next = False
    for arg in args:
        if skip_next:
            skip_next = False
            continue
        if arg in ("-d", "--select-usb", "-e", "--select-tcpip"):
            continue
        if arg.startswith("--select-usb=") or arg.startswith("--select-tcpip="):
            continue
        if arg in ("-s", "--serial"):
            skip_next = True
            continue
        if arg.startswith("--serial="):
            continue
        filtered.append(arg)
    return filtered


def _remove_max_size(args: list[str]) -> list[str]:
    filtered: list[str] = []
    skip_next = False
    for arg in args:
        if skip_next:
            skip_next = False
            continue
        if arg in ("-m", "--max-size"):
            skip_next = True
            continue
        if arg.startswith("--max-size="):
            continue
        filtered.append(arg)
    return filtered


def _remove_render_fit(args: list[str]) -> list[str]:
    filtered: list[str] = []
    skip_next = False
    for arg in args:
        if skip_next:
            skip_next = False
            continue
        if arg == "--render-fit":
            skip_next = True
            continue
        if arg.startswith("--render-fit="):
            continue
        filtered.append(arg)
    return filtered


def _remove_crop(args: list[str]) -> list[str]:
    filtered: list[str] = []
    skip_next = False
    for arg in args:
        if skip_next:
            skip_next = False
            continue
        if arg == "--crop":
            skip_next = True
            continue
        if arg.startswith("--crop="):
            continue
        filtered.append(arg)
    return filtered


def _remove_record(args: list[str]) -> list[str]:
    filtered: list[str] = []
    skip_next = False
    for arg in args:
        if skip_next:
            skip_next = False
            continue
        if arg == "--record":
            skip_next = True
            continue
        if arg.startswith("--record="):
            continue
        filtered.append(arg)
    return filtered


def make_recording_path(directory: str) -> Path:
    base = Path(directory).expanduser() if directory.strip() else Path.home() / "Videos"
    if not base.is_absolute():
        base = (Path.home() / base).resolve()
    try:
        base.mkdir(parents=True, exist_ok=True)
    except OSError as exc:
        raise ToolError(f"تعذّر إنشاء مجلد التسجيل: {base}") from exc
    if not base.is_dir() or not os.access(base, os.W_OK):
        raise ToolError(f"مجلد التسجيل غير قابل للكتابة: {base}")
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    path = base / f"aakes-{stamp}.mp4"
    counter = 2
    while path.exists():
        path = base / f"aakes-{stamp}-{counter}.mp4"
        counter += 1
    return path


def build_args(
    preset: Preset,
    config: Config,
    extra_args: str | None = None,
    device: Device | None = None,
) -> list[str]:
    try:
        args = shlex.split(config.args_for(preset))
        extra = shlex.split(config.extra_args if extra_args is None else extra_args)
    except ValueError as exc:
        raise ToolError("توجد علامة اقتباس غير مغلقة داخل أحد الأوامر.") from exc

    serial = device.serial if device is not None else config.target_serial.strip()
    if serial:
        args = _remove_device_selectors(args)
        args.extend(["-s", serial])

    options = config.options
    if options.max_size:
        args = _remove_max_size(args)
        args.append(f"--max-size={options.max_size}")

    # لا قصّ 16:9: نعرض كامل شاشة الجهاز. التمدد خيار يُطبَّق عند بدء العرض فقط.
    args = _remove_crop(args)
    extra = _remove_crop(extra)
    args = _remove_render_fit(args)
    extra = _remove_render_fit(extra)
    if options.stretch:
        args.append("--render-fit=stretched")
    args.extend(options.args())
    args.extend(extra)
    return args


def preview_command(
    preset: Preset,
    config: Config,
    extra_args: str | None = None,
    device: Device | None = None,
) -> str:
    try:
        args = build_args(preset, config, extra_args, device)
    except ToolError:
        args = [config.args_for(preset)]
    return shlex.join(["./scrcpy", *args])


def build_launch_plan(
    preset: Preset,
    config: Config,
    scrcpy_path: Path | None,
    extra_args: str | None = None,
    device: Device | None = None,
    window_geometry: tuple[int, int, int, int] | None = None,
    record_path: Path | None = None,
) -> LaunchPlan:
    if not scrcpy_path or not is_executable(scrcpy_path):
        raise ToolError("لم أعثر على scrcpy. حدّد مساره من الإعدادات أولاً.")
    args = build_args(preset, config, extra_args, device)
    if window_geometry is not None:
        width, height, x, y = window_geometry
        args.extend(
            [
                f"--window-width={max(320, width)}",
                f"--window-height={max(320, height)}",
                f"--window-x={x}",
                f"--window-y={y}",
            ]
        )
    if record_path is not None:
        args = _remove_record(args)
        args.append(f"--record={record_path}")
    program = _expand(scrcpy_path).resolve()
    display = shlex.join(["./scrcpy", *args])
    return LaunchPlan(
        program=program,
        args=tuple(args),
        cwd=program.parent,
        display=display,
    )


def friendly_error(log_text: str) -> str | None:
    text = log_text.lower()
    if "unauthorized" in text:
        return "الهاتف متصل لكنه غير مصرّح. افتح شاشته واضغط «السماح» لتصحيح USB، ثم أعد المحاولة."
    if "offline" in text:
        return "الهاتف يظهر كغير متاح. افصل كابل USB وأعد توصيله، ثم حدّث الأجهزة."
    if "more than one" in text or "multiple devices" in text or "several devices" in text:
        return "يوجد أكثر من جهاز متصل. اختر الهاتف المطلوب من القائمة ثم أعد المحاولة."
    if (
        "could not find any adb device" in text
        or "no adb device found" in text
        or "no device found" in text
        or "no devices/emulators found" in text
    ):
        return "لم يعثر scrcpy على أي هاتف متصل. وصّل الهاتف وفعّل «تصحيح USB»، أو شغّل المحاكي ثم اختره من القائمة."
    if "cannot request to turn screen off if control is disabled" in text:
        return "إطفاء الشاشة يحتاج التحكم؛ أزل خيار «عرض فقط» ثم أعد المحاولة."
    if "could not find scrcpy-server" in text or ("scrcpy-server" in text and "not found" in text):
        return "ملف scrcpy-server غير موجود بجوار scrcpy. تأكد من فكّ ضغط الحزمة كاملة."
    if "permission denied" in text and "adb" in text:
        return "تعذّر تشغيل adb. تحقّق من صلاحيات الملف ومن الإعدادات."
    if "could not open video stream" in text or "failed to start video stream" in text:
        return "تعذّر بدء بث الفيديو. جرّب إعادة توصيل الهاتف أو إعادة تشغيل adb."
    return None


def unique_paths(paths: Iterable[Path]) -> list[Path]:
    seen: set[Path] = set()
    result: list[Path] = []
    for path in paths:
        key = path.expanduser().resolve()
        if key not in seen:
            seen.add(key)
            result.append(path)
    return result
