# -*- coding: utf-8 -*-
"""
Noni AI Desktop 3.5 — نسخة الملف الواحد المطوّرة
================================================
كل كود البرنامج في هذا الملف فقط. عند التشغيل تُنشأ تلقائيًا بجواره:
commands.json  - الأوامر التي تضيفها أو تتعلمها نوني
config.json    - الإعدادات
history.json   - سجل النشاط

التثبيت على Windows:
    py -m pip install PySide6 SpeechRecognition PyAudio pyttsx3

اختياري (لحفظ مفتاح API في مخزن النظام الآمن):
    py -m pip install keyring

التشغيل:
    py Noni_AI_Desktop_3.5.py

أبرز تحسينات الإصدار 3.5:
- سرعة الرد: محرك النطق الافتراضي أصبح صوت الجهاز (فوري، بدون إنترنت)،
  مع كاش محلي لملفات edge-tts حتى تُنطق الجمل المتكررة فورًا.
- إقلاع أسرع: لا تهيئة لمحرك الصوت ولا عدّ للأصوات ولا فحص للأقراص قبل ظهور النافذة،
  وقياس زمن الإقلاع يُكتب في noni-startup.log.
- ملف أخطاء: أي خطأ غير ملتقط (رئيسي أو في خيط عامل) يُكتب بتفاصيله الكاملة في
  noni-errors.log مع زر «افتح ملف الأخطاء» في المحادثة.
- تخطي A: و B: في فحص الأقراص (كان يمكن أن يعلّق الواجهة على ويندوز).
- تشغيل صوت edge-tts عبر winmm/MCI مباشرة بدل تشغيل PowerShell لكل جملة.

أبرز تحسينات الإصدار 3.3:
- نطق عربي حقيقي عبر edge-tts (ar-EG) مع رجوع تلقائي لأصوات الجهاز، وإعداد tts_engine.
- إزالة حفظ مفتاح API كنص: keyring فقط، مع نقل المفتاح القديم تلقائيًا.
- رسائل أخطاء صوتية محددة (ميكروفون/إنترنت/مهلة/خدمة/صلاحية).
- تشغيل على لينكس: الأقراص ونقاط التركيب، فتح الملفات، تشغيل البرامج، وتنبيه espeak-ng.
- حزمة PyInstaller بصيغة onedir مع استثناءات Qt غير المستخدمة.

أبرز تحسينات الإصدار 3.2:
- إصلاح خيط النطق الصوتي (عامل مخصص مع Queue وتهيئة آمنة على Windows SAPI5).
- بحث أسرع بكثير باستخدام os.scandir مع بث النتائج فورًا وزر إلغاء وفلترة فورية.
- التحقق من صحة المدخلات داخل نافذة إضافة/تعديل الأمر بدون فقدان البيانات.
- توحيد مسارات البحث بين البحث اليدوي والصوتي + تخزين مؤقت لعدد الأقراص لتسريع الواجهة.
- تقوية الأمان: إعادة التحقق من الروابط عند التنفيذ وقصر نقطة API على https:// أو localhost.
- دعم استخراج JSON المرن والتراجع التلقائي عن response_format للمزودات البديلة.
- تصميم عصري داكن عالي التباين مع فقاعات محادثة، حالة نشطة للقائمة، جدول للسجل، واختصارات لوحة مفاتيح.
- دعم التحويل عبر PyInstaller (--onefile) ومزيد من إعدادات التحكم في صفحة الإعدادات.
"""

from __future__ import annotations

import time as _time_boot

# أول لحظة في عمر البرنامج — أساس قياس زمن الإقلاع في noni-startup.log
IMPORT_T0 = _time_boot.perf_counter()

import hashlib
import html
import json
import os
import queue
import re
import subprocess
import sys
import threading
import time
import traceback
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
import webbrowser
from datetime import datetime
from difflib import SequenceMatcher
from pathlib import Path
from typing import Callable, Optional

try:
    from PySide6.QtCore import QObject, Qt, QThread, Signal, QTimer
    from PySide6.QtGui import QFont, QKeySequence, QShortcut
    from PySide6.QtWidgets import (
        QAbstractItemView, QApplication, QCheckBox, QComboBox, QDialog,
        QDialogButtonBox, QFileDialog, QFormLayout, QFrame, QGridLayout,
        QHBoxLayout, QHeaderView, QLabel, QLineEdit, QListWidget,
        QMainWindow, QMessageBox, QProgressBar, QPushButton, QScrollArea,
        QSpinBox, QStackedWidget, QTableWidget, QTableWidgetItem, QTextEdit,
        QVBoxLayout, QWidget,
    )
    QT_AVAILABLE = True
except ImportError:
    QT_AVAILABLE = False

try:
    import speech_recognition as sr
except ImportError:
    sr = None

try:
    import pyttsx3
except ImportError:
    pyttsx3 = None

try:
    import keyring
except ImportError:
    keyring = None

try:
    import pythoncom
except ImportError:
    pythoncom = None

try:
    import edge_tts
except ImportError:
    edge_tts = None

try:
    import asyncio
    import shutil
    import tempfile
except ImportError:  # pragma: no cover - stdlib always present
    pass


def resolve_app_dir() -> Path:
    """يدعم التشغيل العادي والتجميع عبر PyInstaller (--onefile)."""
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent


APP_DIR = resolve_app_dir()
COMMANDS_PATH = APP_DIR / "commands.json"
CONFIG_PATH = APP_DIR / "config.json"
HISTORY_PATH = APP_DIR / "history.json"
APP_VERSION = "3.5"
ERROR_LOG_PATH = APP_DIR / "noni-errors.log"
STARTUP_LOG_PATH = APP_DIR / "noni-startup.log"
TTS_CACHE_DIR = APP_DIR / "tts-cache"
TTS_CACHE_MAX_FILES = 400
HISTORY_TABLE_LIMIT = 300
# A: و B: محركات أقراص مرنة: فحصها على ويندوز قد يعلّق الواجهة ثواني
WINDOWS_DRIVE_LETTERS = "CDEFGHIJKLMNOPQRSTUVWXYZ"

# ----------------------------------------------------------------------------
# قياس زمن الإقلاع — يُكتب سطر واحد لكل تشغيل في noni-startup.log
# ----------------------------------------------------------------------------
STARTUP_MARKS: list[tuple[str, float]] = []


def mark_startup(stage: str) -> float:
    """يسجّل مرحلة إقلاع بالمللي ثانية من أول لحظة في الملف."""
    elapsed = (time.perf_counter() - IMPORT_T0) * 1000.0
    STARTUP_MARKS.append((stage, elapsed))
    return elapsed


def startup_summary() -> dict:
    """مراحل الإقلاع بترتيب حدوثها: {المرحلة: المللي ثانية}."""
    return {stage: round(ms, 1) for stage, ms in STARTUP_MARKS}


def startup_line() -> str:
    """سطر الإقلاع كما يُكتب في الملف."""
    summary = startup_summary()
    total = summary.get("window_shown")
    if total is None:
        total = max(summary.values()) if summary else 0.0
    parts = " ".join(f"{stage}={ms:.0f}ms" for stage, ms in summary.items())
    return f"{datetime.now():%Y-%m-%d %H:%M:%S} | total={total:.0f}ms | {parts}"


def write_startup_log(path: Optional[Path] = None) -> str:
    """يضيف سطر زمن الإقلاع إلى الملف. يرجع السطر كما كُتب."""
    target = Path(path) if path is not None else STARTUP_LOG_PATH
    line = startup_line()
    try:
        target.parent.mkdir(parents=True, exist_ok=True)
        with open(target, "a", encoding="utf-8") as handle:
            handle.write(line + "\n")
    except OSError:
        pass
    return line


# ----------------------------------------------------------------------------
# ملف الأخطاء — لا يضيع أي خطأ بعد الآن
# ----------------------------------------------------------------------------
ERROR_NOTIFIERS: list = []
ERROR_HOOK_INSTALLED = False


def add_error_notifier(callback):
    """يسجّل دالة تُبلَّغ برسالة عربية قصيرة عند كل خطأ (تستخدمها الواجهة)."""
    if callback not in ERROR_NOTIFIERS:
        ERROR_NOTIFIERS.append(callback)


def format_exception_report(exc_type, exc_value, tb, context: str = "") -> str:
    """تقرير خطأ كامل: وقت، نسخة، سياق، وتتبّع كامل."""
    stamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    head = f"===== {stamp} | Noni {APP_VERSION} | {context or 'error'} ====="
    try:
        body = "".join(traceback.format_exception(exc_type, exc_value, tb)).rstrip()
    except Exception:
        body = f"{exc_type}: {exc_value}"
    return f"{head}\n{body}"


def log_exception(exc_type, exc_value, tb, context: str = "", path: Optional[Path] = None) -> str:
    """يكتب الخطأ كاملًا في noni-errors.log ويرجع نص التقرير."""
    report = format_exception_report(exc_type, exc_value, tb, context)
    target = Path(path) if path is not None else ERROR_LOG_PATH
    try:
        target.parent.mkdir(parents=True, exist_ok=True)
        with open(target, "a", encoding="utf-8") as handle:
            handle.write(report + "\n\n")
    except OSError:
        pass
    return report


def short_error_message(exc_value=None) -> str:
    """رسالة قصيرة للمحادثة بدل تتبّع كامل."""
    if exc_value is None:
        detail = "خطأ غير معروف"
    else:
        detail = f"{type(exc_value).__name__}: {exc_value}"
    if len(detail) > 160:
        detail = detail[:157] + "..."
    return (
        f"حصل خطأ غير متوقع ({detail}). سجّلت التفاصيل كاملة في ملف الأخطاء، "
        "مفيش حاجة ضاعت. اضغط «افتح ملف الأخطاء» وابعتلي الملف."
    )


def _notify_error(message: str):
    for callback in list(ERROR_NOTIFIERS):
        try:
            callback(message)
        except Exception:
            pass


def install_error_hooks() -> None:
    """sys.excepthook + خيوط العامل + رسائل Qt الحرجة ← ملف الأخطاء.

    آمنة للتكرار: تُعيد تثبيت الخطافات لو غيّرها شيء آخر.
    """
    global ERROR_HOOK_INSTALLED
    ERROR_HOOK_INSTALLED = True

    def handle(exc_type, exc_value, tb, context: str = "main"):
        log_exception(exc_type, exc_value, tb, context)
        _notify_error(short_error_message(exc_value))

    def sys_hook(exc_type, exc_value, tb):
        if issubclass(exc_type, KeyboardInterrupt):
            sys.__excepthook__(exc_type, exc_value, tb)
            return
        handle(exc_type, exc_value, tb, "main")

    def thread_hook(args):
        name = getattr(getattr(args, "thread", None), "name", "") or "worker"
        handle(args.exc_type, args.exc_value, args.exc_traceback, f"thread:{name}")

    sys.excepthook = sys_hook
    threading.excepthook = thread_hook

    if QT_AVAILABLE:
        try:
            from PySide6.QtCore import QtMsgType, qInstallMessageHandler
        except Exception:
            return

        def qt_handler(mode, context, message):
            if mode in (QtMsgType.QtCriticalMsg, QtMsgType.QtFatalMsg):
                log_exception(RuntimeError, RuntimeError(f"Qt: {message}"), None, "qt")

        qInstallMessageHandler(qt_handler)


mark_startup("imports_done")


DEFAULT_EXCLUDED_DIRS = [
    "$Recycle.Bin", "System Volume Information", "Windows",
    "ProgramData", "AppData", "node_modules", ".git",
    "__pycache__", ".venv", "venv", "WinSxS",
]

DEFAULT_SEARCH_ROOTS = (
    ["C:\\", "D:\\"] if os.name == "nt" else [str(Path.home())]
)

DEFAULT_CONFIG = {
    "language": "ar-EG",
    "search_roots": list(DEFAULT_SEARCH_ROOTS),
    "excluded_dirs": list(DEFAULT_EXCLUDED_DIRS),
    "max_search_results": 100,
    "speech_timeout": 6,
    "phrase_time_limit": 10,
    "speech_rate": 165,
    "tts_engine": "device",
    "tts_voice": "ar-EG-SalmaNeural",
    "speak_replies": True,
    "continuous_mode": False,
    "continuous_cooldown": 0.8,
    "assistant_name": "نوني",
    "confirm_before_open": True,
    "ai_enabled": False,
    "ai_base_url": "https://api.openai.com/v1/chat/completions",
    "ai_model": "gpt-4o-mini",
    "ai_api_key": "",
    "ai_timeout": 25,
}

DEFAULT_COMMANDS = {
    "افتح يوتيوب": {"type": "url", "target": "https://www.youtube.com"},
    "افتح جوجل": {"type": "url", "target": "https://www.google.com"},
    "افتح المفكرة": {"type": "app", "target": "notepad.exe"},
    "افتح الاله الحاسبه": {"type": "app", "target": "calc.exe"},
    "افتح التنزيلات": {"type": "folder", "target": str(Path.home() / "Downloads")},
    "افتح سطح المكتب": {"type": "folder", "target": str(Path.home() / "Desktop")},
}

MEDIA_EXTENSIONS = {
    ".mp4", ".mkv", ".avi", ".mov", ".wmv", ".mpeg", ".mpg",
    ".mp3", ".wav", ".m4a", ".flac", ".aac", ".wma", ".webm",
}

ALLOWED_AI_INTENTS = {
    "search_file", "search_folder", "play_media", "open_url",
    "open_app", "open_drive", "chat", "unknown",
}

TYPE_LABELS = {
    "url": "موقع إلكتروني",
    "app": "برنامج",
    "folder": "مجلد",
    "file": "ملف",
}


# ----------------------------------------------------------------------------
# دوال مساعدة نقية (بدون واجهة — سهلة الاختبار وإعادة الاستخدام)
# ----------------------------------------------------------------------------
def norm(value: str) -> str:
    value = unicodedata.normalize("NFKC", (value or "").strip().lower())
    value = re.sub(r"[\u0640\u064B-\u065F\u0670]", "", value)
    value = value.replace("أ", "ا").replace("إ", "ا").replace("آ", "ا")
    value = value.replace("ى", "ي").replace("ة", "ه")
    value = re.sub(r"[،,:;.!؟?\"'(){}\[\]]", " ", value)
    return re.sub(r"\s+", " ", value).strip()


def _words(*items: str) -> set[str]:
    return {norm(item) for item in items}


OPEN_VERBS = _words("افتح", "افتحي", "اذهب", "اذهبي", "روح", "روحي")
PLAY_VERBS = _words("شغل", "شغلي")
SEARCH_VERBS = _words("ابحث", "ابحثي", "دور", "دوري")
FOLDER_WORDS = _words("مجلد", "المجلد", "فولدر", "الفولدر")
FILE_WORDS = _words("ملف", "الملف")
MEDIA_WORDS = _words("فيلم", "الفيلم", "اغنية", "الأغنية", "فيديو", "الفيديو")
DRIVE_WORDS = _words("القرص", "قرص", "درايف", "الدرايف", "بارتشن", "drive")
DRIVE_LETTERS = {"سي": "c", "دي": "d", "اي": "e", "اف": "f", "جي": "g"}
EXIT_COMMANDS = _words(
    "خروج", "ايقاف المساعد", "اغلق البرنامج", "اقفل البرنامج", "اقفلي البرنامج"
)
ADD_COMMANDS = _words(
    "اضيف امر", "اضف امر", "اضافه امر", "علميني امر", "تعلمي امر", "امر جديد"
)
DEFAULT_ASSISTANT_NAME = "نوني"
ASSISTANT_NAME_MAX = 30
BASE_LEADING_FILLERS = ("من فضلك", "لو سمحت", "لو سمحتي", "ممكن")
BASE_TRAILING_FILLERS = ("من فضلك", "لو سمحت", "لو سمحتي")


def sanitize_assistant_name(value) -> str:
    """اسم المساعد من مكان واحد: تنظيف بسيط وحد أقصى واسم افتراضي عند الفراغ."""
    raw = str(value or "")
    cleaned = "".join(ch for ch in raw if ch.isprintable())
    cleaned = " ".join(cleaned.split())[:ASSISTANT_NAME_MAX].strip()
    return cleaned or DEFAULT_ASSISTANT_NAME


def wake_word_for(name) -> str:
    """كلمة التنبيه للخطوة القادمة: «يا <اسم المساعد>»."""
    return f"يا {sanitize_assistant_name(name)}"


def assistant_filler_variants(name: str) -> list[str]:
    clean = sanitize_assistant_name(name)
    return [f"يا {clean}", clean]


def build_fillers(name: str) -> tuple[list[list[str]], list[list[str]]]:
    leading = assistant_filler_variants(name) + list(BASE_LEADING_FILLERS)
    trailing = assistant_filler_variants(name) + list(BASE_TRAILING_FILLERS)
    return [norm(x).split() for x in leading], [norm(x).split() for x in trailing]


LEADING_FILLERS, TRAILING_FILLERS = build_fillers(DEFAULT_ASSISTANT_NAME)


def apply_assistant_fillers(name: str):
    """يجعل «يا <الاسم>» و«<الاسم>» حشوًا يُحذف من الأمر — بالاسم الحالي."""
    global LEADING_FILLERS, TRAILING_FILLERS
    LEADING_FILLERS, TRAILING_FILLERS = build_fillers(name)

FEMININE_VERB_MAP = {
    norm("افتحي"): norm("افتح"),
    norm("شغلي"): norm("شغل"),
    norm("ابحثي"): norm("ابحث"),
    norm("دوري"): norm("دور"),
    norm("اذهبي"): norm("اذهب"),
    norm("روحي"): norm("روح"),
}

APP_ALIASES = {norm(name): target for name, target in {
    "المفكرة": "notepad.exe", "notepad": "notepad.exe",
    "الحاسبة": "calc.exe", "الآلة الحاسبة": "calc.exe", "calculator": "calc.exe",
    "الرسام": "mspaint.exe", "paint": "mspaint.exe",
    "مدير المهام": "taskmgr.exe", "task manager": "taskmgr.exe",
}.items()}

SITE_ALIASES = {norm(name): url for name, url in {
    "يوتيوب": "https://www.youtube.com", "youtube": "https://www.youtube.com",
    "جوجل": "https://www.google.com", "google": "https://www.google.com",
}.items()}


def is_safe_web_url(url: str, require_https: bool = False) -> bool:
    """يتحقق أن الرابط ويب صالح وآمن (http/https أو https فقط) وله مضيف واضح."""
    raw = (url or "").strip()
    if not raw or any(ch.isspace() for ch in raw):
        return False
    parsed = urllib.parse.urlparse(raw)
    allowed_schemes = ("https",) if require_https else ("http", "https")
    if parsed.scheme.lower() not in allowed_schemes:
        return False
    return bool(parsed.netloc)


def is_safe_ai_endpoint(url: str) -> bool:
    """يسمح بـ https:// أو http:// على localhost فقط لحماية مفتاح API."""
    raw = (url or "").strip()
    if not raw or any(ch.isspace() for ch in raw):
        return False
    parsed = urllib.parse.urlparse(raw)
    scheme = parsed.scheme.lower()
    host = (parsed.hostname or "").lower()
    if scheme == "https" and bool(host):
        return True
    if scheme == "http" and host in {"localhost", "127.0.0.1", "::1"}:
        return True
    return False


def extract_json_object(text: str) -> dict:
    """يستخرج كائن JSON من رد النموذج حتى لو كان ملفوفًا بـ markdown code fence."""
    cleaned = (text or "").strip()
    if cleaned.startswith("```"):
        cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned, flags=re.I)
        cleaned = re.sub(r"\s*```$", "", cleaned)
    try:
        parsed = json.loads(cleaned)
    except json.JSONDecodeError:
        start = cleaned.find("{")
        end = cleaned.rfind("}")
        if start == -1 or end <= start:
            raise ValueError("AI response does not contain a JSON object")
        parsed = json.loads(cleaned[start:end + 1])
    if not isinstance(parsed, dict):
        raise ValueError("AI response is not a JSON object")
    return parsed


def validate_command_entry(phrase: str, kind: str, target: str) -> Optional[str]:
    """يرجع نص الخطأ بالعربية أو None إذا كانت البيانات صالحة."""
    if not phrase or not target:
        return "أدخل عبارة الأمر والهدف."
    if kind not in TYPE_LABELS:
        return "نوع الإجراء غير مدعوم."
    if kind == "url" and not is_safe_web_url(target):
        return "يجب أن يبدأ الرابط بـ http:// أو https:// ويحتوي على اسم موقع صحيح."
    if kind in {"folder", "file"}:
        path = Path(os.path.expandvars(target)).expanduser()
        if not path.exists():
            return "المسار الذي اخترته غير موجود."
    if kind == "app" and os.path.isabs(target) and not Path(target).exists():
        return "ملف البرنامج غير موجود."
    return None


def detect_available_drives() -> list[str]:
    """الأقراص على ويندوز (حروف)، ونقاط التركيب على لينكس/ماك."""
    if os.name == "nt":
        return [
            f"{letter}:\\"
            for letter in WINDOWS_DRIVE_LETTERS
            if Path(f"{letter}:\\").exists()
        ]
    roots: list[str] = []
    if Path("/").exists():
        roots.append("/")
    for base in (
        Path("/media") / (os.environ.get("USER") or ""),
        Path("/run/media") / (os.environ.get("USER") or ""),
        Path("/media"),
        Path("/mnt"),
        Path("/Volumes"),
    ):
        try:
            if base.is_dir():
                for child in sorted(base.iterdir()):
                    if child.is_dir() and str(child) not in roots:
                        roots.append(str(child))
        except OSError:
            continue
    home = str(Path.home())
    if home not in roots:
        roots.append(home)
    return roots


def drive_candidates(letter: str) -> list[str]:
    """مسارات محتملة لاسم قرص/نقطة تركيب: D أو D: أو /mnt/d أو اسم مجلد."""
    letter = (letter or "").strip().rstrip(":")
    if os.name == "nt":
        return [f"{letter.upper()}:\\"]
    candidates = [
        f"/mnt/{letter.lower()}",
        f"/mnt/{letter}",
        f"/media/{letter}",
        f"/media/{os.environ.get('USER') or ''}/{letter}",
        f"/run/media/{os.environ.get('USER') or ''}/{letter}",
        f"/Volumes/{letter}",
        f"/{letter}",
    ]
    if os.path.isabs(letter):
        candidates.insert(0, letter)
    return candidates


def find_drive_path(letter: str) -> Optional[str]:
    for candidate in drive_candidates(letter):
        if candidate and Path(candidate).exists():
            return candidate
    return None


def open_path_in_os(path: Path):
    """يفتح ملفًا أو مجلدًا بالبرنامج الافتراضي بطريقة متوافقة مع أنظمة التشغيل."""
    if os.name == "nt":
        os.startfile(str(path))  # type: ignore[attr-defined]
    elif sys.platform == "darwin":
        subprocess.Popen(["open", str(path)], shell=False)
    else:
        opener = shutil.which("xdg-open") or shutil.which("gio")
        if opener:
            args = [opener, str(path)] if opener.endswith("xdg-open") else [opener, "open", str(path)]
            subprocess.Popen(args, shell=False)
        else:
            webbrowser.open(Path(path).resolve().as_uri())


def tokenize(text: str) -> list[tuple[str, str]]:
    """أزواج (الكلمة الأصلية، الكلمة الموحدة) بعد حذف عبارات المجاملة."""
    pairs = [(word, norm(word)) for word in (text or "").split()]
    pairs = [(word, key) for word, key in pairs if key]

    changed = True
    while changed:
        changed = False
        keys = [key for _, key in pairs]
        for filler in LEADING_FILLERS:
            if len(keys) >= len(filler) and keys[:len(filler)] == filler:
                pairs, changed = pairs[len(filler):], True
                break
        else:
            for filler in TRAILING_FILLERS:
                if len(keys) >= len(filler) and keys[-len(filler):] == filler:
                    pairs, changed = pairs[:-len(filler)], True
                    break
    return pairs


def command_key(text: str) -> str:
    """صيغة موحدة للمقارنة: "افتحي يوتيوب" و"افتح يوتيوب" تتساويان."""
    keys = norm(text).split()
    if keys and keys[0] in FEMININE_VERB_MAP:
        keys[0] = FEMININE_VERB_MAP[keys[0]]
    return " ".join(keys)


def find_saved_command(text: str, commands: dict) -> Optional[str]:
    stripped = " ".join(word for word, _ in tokenize(text))
    wanted = command_key(stripped)
    if not wanted:
        return None
    exact = norm(text)
    for phrase in commands:
        if norm(phrase) == exact:
            return phrase
    for phrase in commands:
        if command_key(phrase) == wanted:
            return phrase
    return None


def parse_command(text: str, commands: dict) -> tuple[str, str]:
    """يرجع (نوع_الإجراء، القيمة). النوع unknown يعني أن القواعد المحلية لم تفهمه."""
    pairs = tokenize(text)
    keys = [key for _, key in pairs]
    phrase = " ".join(keys)
    if not keys:
        return "none", ""
    if phrase in EXIT_COMMANDS:
        return "exit", ""
    saved = find_saved_command(text, commands)
    if saved is not None:
        return "saved", saved
    if phrase in ADD_COMMANDS:
        return "add", ""

    verb, rest = keys[0], pairs[1:]
    rest_keys = keys[1:]

    if verb in OPEN_VERBS or verb in DRIVE_WORDS:
        tail = keys if verb in DRIVE_WORDS else rest_keys
        if len(tail) == 2 and tail[0] in DRIVE_WORDS:
            letter = DRIVE_LETTERS.get(tail[1], tail[1])
            if re.fullmatch(r"[a-z]", letter):
                return "drive", letter
        if len(tail) == 1 and tail[0] in {"c", "d", "e", "f", "g"}:
            return "drive", tail[0]

    def query_of(items):
        return " ".join(word for word, _ in items).strip()

    if verb in PLAY_VERBS:
        if rest and rest[0][1] in MEDIA_WORDS:
            rest = rest[1:]
        return "play", query_of(rest)

    if verb in SEARCH_VERBS and rest and rest[0][1] in {"عن", "علي"}:
        rest = rest[1:]
        folders = bool(rest) and rest[0][1] in FOLDER_WORDS
        if rest and rest[0][1] in FOLDER_WORDS | FILE_WORDS:
            rest = rest[1:]
        return ("search_folder" if folders else "search"), query_of(rest)

    if verb in OPEN_VERBS and rest:
        target = " ".join(rest_keys)
        if target in APP_ALIASES:
            return "app", APP_ALIASES[target]
        if target in SITE_ALIASES:
            return "url", SITE_ALIASES[target]
        folders = rest[0][1] in FOLDER_WORDS
        if rest[0][1] in FOLDER_WORDS | FILE_WORDS:
            rest = rest[1:]
        return ("open_folder" if folders else "open"), query_of(rest)

    return "unknown", phrase


def scan_directory_fast(
    query: str,
    roots: list[str],
    excluded: list[str],
    limit: int = 100,
    folders_only: bool = False,
    media_only: bool = False,
    should_stop: Optional[Callable[[], bool]] = None,
    on_batch: Optional[Callable[[list[str], int], None]] = None,
) -> list[str]:
    """بحث سريع باستخدام os.scandir (تكراري بدون recursion limit) مع بث النتائج على دفعات."""
    norm_query = norm(query)
    if not norm_query:
        return []
    excluded_set = {norm(x) for x in excluded if norm(x)}
    found: list[str] = []
    batch: list[str] = []
    scanned = 0
    seen_roots: set[str] = set()
    limit = max(1, int(limit))

    stack: list[str] = []
    for root_text in roots:
        expanded = str(Path(os.path.expandvars(root_text)).expanduser())
        if expanded in seen_roots or not os.path.isdir(expanded):
            continue
        seen_roots.add(expanded)
        stack.append(expanded)

    # نحافظ على ترتيب الإدخال عند السحب من المكدس
    stack.reverse()

    while stack:
        if should_stop and should_stop():
            break
        current = stack.pop()
        try:
            with os.scandir(current) as entries:
                subdirs: list[str] = []
                for entry in entries:
                    if should_stop and should_stop():
                        break
                    scanned += 1
                    name = entry.name
                    try:
                        is_dir = entry.is_dir(follow_symlinks=False)
                    except OSError:
                        continue

                    if is_dir:
                        if name.startswith("$") or norm(name) in excluded_set:
                            continue
                        if not media_only and norm_query in norm(name):
                            found.append(entry.path)
                            batch.append(entry.path)
                        subdirs.append(entry.path)
                    elif not folders_only:
                        if media_only and Path(name).suffix.lower() not in MEDIA_EXTENSIONS:
                            continue
                        if norm_query in norm(name):
                            found.append(entry.path)
                            batch.append(entry.path)

                    if len(found) >= limit:
                        break

                if len(found) < limit and subdirs:
                    stack.extend(reversed(subdirs))
        except (OSError, PermissionError):
            continue

        if on_batch and (len(batch) >= 10 or (scanned % 800 == 0 and scanned > 0)):
            on_batch(batch, scanned)
            batch = []

        if len(found) >= limit:
            break

    if on_batch and batch:
        on_batch(batch, scanned)
    return found[:limit]


# ----------------------------------------------------------------------------
# التخزين الآمن
# ----------------------------------------------------------------------------
LOAD_WARNINGS: list[str] = []


def write_json(path: Path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_name(path.name + ".tmp")
    temp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(temp, path)


def read_json(path: Path, default):
    fresh = json.loads(json.dumps(default, ensure_ascii=False))
    if not path.exists():
        write_json(path, fresh)
        return fresh
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
        if not isinstance(data, type(default)):
            raise ValueError("unexpected JSON type")
        return data
    except Exception:
        backup = path.with_name(f"{path.name}.bad-{datetime.now():%Y%m%d-%H%M%S}")
        try:
            os.replace(path, backup)
            LOAD_WARNINGS.append(
                f"تعذرت قراءة {path.name}، وحُفظت نسخة منه باسم {backup.name}."
            )
        except OSError:
            LOAD_WARNINGS.append(f"تعذرت قراءة {path.name}، وتمت إعادة تهيئته.")
        write_json(path, fresh)
        return fresh


KEYRING_SERVICE = "NoniAIDesktop"


KEYRING_MISSING_MESSAGE = (
    "حفظ مفتاح API يحتاج مكتبة keyring. ثبّتها بالأمر: py -m pip install keyring "
    "ثم أعد المحاولة. لم يُحفظ المفتاح."
)


def store_api_key(config: dict, key: str) -> bool:
    """يحفظ المفتاح في مخزن النظام فقط. لا يوجد أي حفظ كنص داخل config.

    يرجع True عند النجاح، وFalse إذا كانت keyring غير متاحة أو فشلت — وفي هذه
    الحالة لا يُكتب المفتاح في config.json إطلاقًا.
    """
    config["ai_api_key"] = ""
    if keyring is None:
        return False
    try:
        if key:
            keyring.set_password(KEYRING_SERVICE, "api_key", key)
        elif keyring.get_password(KEYRING_SERVICE, "api_key"):
            keyring.delete_password(KEYRING_SERVICE, "api_key")
        return True
    except Exception:
        return False


def load_api_key(config: dict) -> str:
    """يقرأ المفتاح من مخزن النظام فقط — لا يقرأ أي مفتاح نصي من config."""
    if keyring is None:
        return ""
    try:
        return keyring.get_password(KEYRING_SERVICE, "api_key") or ""
    except Exception:
        return ""


def migrate_plaintext_api_key(config: dict) -> str:
    """ينقل مفتاحًا نصيًا قديمًا من config.json إلى keyring ثم يفرّغ الحقل.

    يرجع:
      "migrated"  — نُقل المفتاح إلى keyring وأصبح الحقل فارغًا (احفظ config).
      "no_key"    — لا يوجد مفتاح نصي في config.
      "no_keyring"— يوجد مفتاح نصي لكن keyring غير متاحة، فلم يُلمس شيء.
    """
    plain = str(config.get("ai_api_key", "") or "").strip()
    if not plain:
        return "no_key"
    if keyring is None:
        return "no_keyring"
    try:
        keyring.set_password(KEYRING_SERVICE, "api_key", plain)
    except Exception:
        return "no_keyring"
    config["ai_api_key"] = ""
    return "migrated"


# ----------------------------------------------------------------------------
# مخرجات الصوت (عامل مخصص دائم يحل مشكلة SAPI5 على Windows)
# ----------------------------------------------------------------------------
TTS_ENGINES = ("device", "edge", "silent")
TTS_ENGINE_LABELS = {
    "device": "جهاز (فوري)",
    "edge": "edge (أجمل وأبطأ)",
    "silent": "صامت",
}
# الإعدادات القديمة (auto / sapi) تُقرأ كـ«جهاز»
TTS_ENGINE_LEGACY = {
    "auto": "device",
    "sapi": "device",
    "device": "device",
    "edge": "edge",
    "silent": "silent",
}
EDGE_DEFAULT_VOICE = "ar-EG-SalmaNeural"
EDGE_VOICE_SUGGESTIONS = [
    "ar-EG-SalmaNeural",
    "ar-EG-ShakirNeural",
    "ar-SA-ZariyahNeural",
    "ar-SA-HamedNeural",
]
NO_ARABIC_VOICE_MESSAGE = "مفيش صوت عربي متثبت على الجهاز"
NO_TTS_ENGINE_MESSAGE = (
    "مفيش محرك نطق متاح: ثبّت edge-tts (py -m pip install edge-tts) "
    "أو ثبّت أصوات SAPI العربية على ويندوز."
)
EDGE_FALLBACK_MESSAGE = (
    "تعذر النطق عبر edge-tts (غالبًا بسبب الإنترنت). سأستخدم صوت الجهاز."
)
EDGE_FIRST_TIME_MESSAGE = (
    "بحمّل الصوت من الإنترنت — الجملة دي أول مرة، وبعد كده هتشتغل فورًا."
)


def normalize_tts_engine(value) -> str:
    """يحوّل إعداد محرك النطق (بما فيه auto/sapi القديمة) إلى القيم الثلاث."""
    return TTS_ENGINE_LEGACY.get(str(value or "").strip().lower(), "device")


def tts_cache_key(text: str, voice: str, rate_percent: int = 0) -> str:
    """مفتاح ثابت لكل (نص + صوت + سرعة): نفس الجملة = نفس الملف."""
    payload = "\x1f".join([
        (text or "").strip(),
        (voice or "").strip(),
        str(int(rate_percent)),
    ])
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def tts_cache_path(key: str, cache_dir: Optional[Path] = None) -> Path:
    base = Path(cache_dir) if cache_dir is not None else TTS_CACHE_DIR
    return base / f"{key}.mp3"


def tts_cache_stats(cache_dir: Optional[Path] = None) -> tuple:
    """(عدد الملفات، الحجم بالبايت) في كاش الصوت."""
    base = Path(cache_dir) if cache_dir is not None else TTS_CACHE_DIR
    count = 0
    size = 0
    try:
        for item in base.glob("*.mp3"):
            try:
                if item.is_file():
                    count += 1
                    size += item.stat().st_size
            except OSError:
                continue
    except OSError:
        return 0, 0
    return count, size


def prune_tts_cache(cache_dir: Optional[Path] = None, max_files: int = TTS_CACHE_MAX_FILES) -> int:
    """يحذف الأقدم حتى يبقى عدد ملفات الكاش معقولًا. يرجع عدد المحذوف."""
    base = Path(cache_dir) if cache_dir is not None else TTS_CACHE_DIR
    try:
        files = [item for item in base.glob("*.mp3") if item.is_file()]
    except OSError:
        return 0
    if len(files) <= max_files:
        return 0
    try:
        files.sort(key=lambda item: item.stat().st_mtime)
    except OSError:
        return 0
    removed = 0
    for item in files[: len(files) - max_files]:
        try:
            item.unlink()
            removed += 1
        except OSError:
            continue
    return removed


def clear_tts_cache_dir(cache_dir: Optional[Path] = None) -> int:
    """يمسح كاش الصوت بالكامل. يرجع عدد الملفات المحذوفة."""
    base = Path(cache_dir) if cache_dir is not None else TTS_CACHE_DIR
    removed = 0
    try:
        items = list(base.glob("*.mp3"))
    except OSError:
        return 0
    for item in items:
        try:
            item.unlink()
            removed += 1
        except OSError:
            continue
    return removed


def play_audio_windows(path: str) -> bool:
    """يشغّل mp3 عبر winmm/MCI مباشرة وينتظر انتهاءه — بدون تشغيل PowerShell.

    تشغيل PowerShell لكل جملة كان يكلّف مئات المللي ثانية قبل أن يبدأ الصوت.
    """
    if os.name != "nt":
        return False
    try:
        import ctypes

        winmm = ctypes.WinDLL("winmm")
    except Exception:
        return False
    alias = f"noni{os.getpid()}{threading.get_ident() % 10000}"
    buffer = ctypes.create_unicode_buffer(512)

    def send(command: str) -> int:
        try:
            return int(winmm.mciSendStringW(ctypes.c_wchar_p(command), buffer, 511, None))
        except Exception:
            return -1

    opened = False
    try:
        if send(f'open "{path}" type mpegvideo alias {alias}') != 0:
            if send(f'open "{path}" alias {alias}') != 0:
                return False
        opened = True
        return send(f"play {alias} wait") == 0
    finally:
        if opened:
            send(f"close {alias}")


def is_arabic_voice_id(voice_id: str, voice_name: str = "") -> bool:
    """هل يبدو الصوت عربيًا؟ (SAPI: ar-EG / Arabic؛ espeak: ar)."""
    probe = f"{voice_id or ''} {voice_name or ''}".lower()
    return bool(
        re.search(r"(^|[^a-z])ar([-_]|$)|arabic|عرب", probe)
    )


def speech_rate_to_edge_percent(rate: int, baseline: int = 165) -> int:
    """يحوّل سرعة pyttsx3 (كلمة/دقيقة) إلى نسبة تغيير لـ edge-tts."""
    try:
        value = int(rate)
    except (TypeError, ValueError):
        value = baseline
    percent = int(round((value - baseline) / float(baseline) * 100))
    return max(-50, min(50, percent))


class SpeechOutput:
    """نطق غير معطِّل للواجهة: طابور + عامل مخصص.

    المحركات:
      edge — Microsoft edge-tts (صوت عربي حقيقي ar-EG، يحتاج إنترنت).
      sapi — pyttsx3 (SAPI5 على ويندوز، espeak-ng على لينكس).
      auto — يجرّب edge أولًا ثم يرجع إلى sapi.
    """

    def __init__(self, rate: int = 165, engine: str = "device", voice: str = EDGE_DEFAULT_VOICE):
        self.edge_available = edge_tts is not None
        self.sapi_available = pyttsx3 is not None
        self.available = self.edge_available or self.sapi_available
        self.rate = int(rate)
        self.engine = normalize_tts_engine(engine)
        self.voice = (voice or EDGE_DEFAULT_VOICE).strip() or EDGE_DEFAULT_VOICE
        self.active_engine = ""
        self.warnings: list[str] = []
        self.cache_dir = TTS_CACHE_DIR
        self.cache_hits = 0
        self.cache_misses = 0
        self._status_cb = None
        self._edge_failed = not self.edge_available
        self._sapi_engine = None
        self._sapi_voices: list[tuple[str, str]] = []
        self._sapi_arabic = None
        self._queue: queue.Queue[Optional[tuple[str, int]]] = queue.Queue()
        self._started = False
        self._lock = threading.Lock()
        self._idle_cb = None
        self._busy = False
        self._thread: Optional[threading.Thread] = None
        self._tmpdir: Optional[str] = None
        if not self.available and self.engine != "silent":
            self.warnings.append(NO_TTS_ENGINE_MESSAGE)

    # -------------------- إعدادات --------------------
    def set_rate(self, rate: int):
        self.rate = max(100, min(260, int(rate)))

    def set_engine(self, engine: str):
        self.engine = normalize_tts_engine(engine)
        self._edge_failed = self.engine == "edge" and not self.edge_available
        if self.engine == "edge" and not self.edge_available:
            self.warnings.append(
                "محرك edge-tts مطلوب لكن الحزمة غير مثبتة (py -m pip install edge-tts). "
                "هستخدم صوت الجهاز."
            )

    def set_voice(self, voice: str):
        self.voice = (voice or EDGE_DEFAULT_VOICE).strip() or EDGE_DEFAULT_VOICE

    def set_status_callback(self, callback):
        """تُستدعى من خيط النطق برسالة قصيرة تُعرض في شريط الحالة."""
        with self._lock:
            self._status_cb = callback

    def _notify_status(self, text: str):
        with self._lock:
            callback = self._status_cb
        if callback is None:
            return
        try:
            callback(text)
        except Exception:
            pass

    def will_speak(self) -> bool:
        """هل سيخرج صوت فعلًا؟ (المحرك الصامت أو غياب أي محرك = لا)"""
        return self.available and self.engine != "silent"

    def pop_warnings(self) -> list[str]:
        with self._lock:
            items, self.warnings = self.warnings, []
            return items

    # -------------------- إشعار انتهاء النطق --------------------
    def set_idle_callback(self, callback):
        """يُستدعى بعد انتهاء كل جملة من خيط النطق (تستخدمه حلقة الاستماع المستمر)."""
        with self._lock:
            self._idle_cb = callback

    def is_busy(self) -> bool:
        with self._lock:
            return self._busy

    def _set_busy(self, busy: bool):
        with self._lock:
            self._busy = bool(busy)
            callback = None if busy else self._idle_cb
        if callback is not None:
            try:
                callback()
            except Exception:
                pass

    # -------------------- استكشاف أصوات SAPI --------------------
    def probe_sapi_voices(self, timeout: float = 4.0) -> list[tuple[str, str]]:
        """يعدّد أصوات pyttsx3 مرة واحدة في خيط منفصل حتى لا تتجمد الواجهة."""
        if not self.sapi_available:
            return []
        if self._sapi_voices:
            return self._sapi_voices
        result: list[tuple[str, str]] = []
        done = threading.Event()

        def worker():
            engine = None
            try:
                engine = pyttsx3.init()
                for item in engine.getProperty("voices") or []:
                    result.append((str(getattr(item, "id", "")), str(getattr(item, "name", ""))))
            except Exception:
                pass
            finally:
                try:
                    if engine is not None:
                        engine.stop()
                except Exception:
                    pass
                done.set()

        thread = threading.Thread(target=worker, daemon=True)
        thread.start()
        done.wait(timeout)
        self._sapi_voices = result
        self._sapi_arabic = any(is_arabic_voice_id(vid, name) for vid, name in result)
        if not result and os.name != "nt" and not (shutil.which("espeak-ng") or shutil.which("espeak")):
            self.warnings.append(
                "محرك النطق المحلي محتاج espeak-ng على لينكس: sudo apt install espeak-ng"
            )
        if result and not self._sapi_arabic and not self.edge_available:
            self.warnings.append(NO_ARABIC_VOICE_MESSAGE)
        return result

    # -------------------- edge-tts --------------------
    def _synth_edge(self, text: str, path: str) -> bool:
        if not self.edge_available:
            return False
        percent = speech_rate_to_edge_percent(self.rate)

        async def synth():
            communicate = edge_tts.Communicate(text, self.voice, rate=f"{percent:+d}%")
            await communicate.save(path)

        try:
            asyncio.run(synth())
        except Exception:
            return False
        return os.path.exists(path) and os.path.getsize(path) > 0

    def _play_audio_file(self, path: str) -> bool:
        """يشغّل mp3 وينتظر انتهاءه. يرجع False إذا لم يجد مشغّلًا مناسبًا."""
        # ويندوز: MCI مباشرة — أسرع بمراحل من تشغيل PowerShell لكل جملة
        if play_audio_windows(path):
            return True
        players = []
        for name in ("ffplay", "mpv"):
            found = shutil.which(name)
            if found:
                players.append(found)
        for player in players:
            args = (
                [player, "-nodisp", "-autoexit", "-loglevel", "quiet", path]
                if player.endswith("ffplay")
                else [player, "--no-video", "--really-quiet", path]
            )
            try:
                if subprocess.run(args, timeout=120).returncode == 0:
                    return True
            except Exception:
                continue
        if os.name == "nt":
            script = (
                "Add-Type -AssemblyName presentationCore; "
                f"$p = New-Object System.Windows.Media.MediaPlayer; $p.Open([uri]'{path}'); "
                "Start-Sleep -Milliseconds 250; $p.Play(); "
                "$limit = 0; while (-not $p.NaturalDuration.HasTimeSpan -and $limit -lt 40) "
                "{ Start-Sleep -Milliseconds 100; $limit++ }; "
                "if ($p.NaturalDuration.HasTimeSpan) "
                "{ Start-Sleep -Seconds ([int][math]::Ceiling($p.NaturalDuration.TimeSpan.TotalSeconds)); } "
                "else { Start-Sleep -Seconds 6 }; $p.Stop()"
            )
            try:
                if subprocess.run(
                    ["powershell", "-NoProfile", "-Command", script], timeout=180
                ).returncode == 0:
                    return True
            except Exception:
                return False
        return False

    def _speak_edge(self, text: str) -> bool:
        """الجملة المتخزنة تُنطق فورًا؛ الجديدة تُحمّل مرة واحدة ثم تُخزَّن."""
        if not self.edge_available:
            return False
        key = tts_cache_key(text, self.voice, speech_rate_to_edge_percent(self.rate))
        cached = tts_cache_path(key, self.cache_dir)
        try:
            if cached.is_file() and cached.stat().st_size > 0:
                self.cache_hits += 1
                if self._play_audio_file(str(cached)):
                    return True
        except OSError:
            pass

        self.cache_misses += 1
        self._notify_status(EDGE_FIRST_TIME_MESSAGE)
        try:
            Path(self.cache_dir).mkdir(parents=True, exist_ok=True)
            temp = cached.with_name(cached.stem + ".part.mp3")
            if not self._synth_edge(text, str(temp)):
                try:
                    temp.unlink()
                except OSError:
                    pass
                return False
            os.replace(temp, cached)
            prune_tts_cache(self.cache_dir)
            return self._play_audio_file(str(cached))
        except OSError:
            # مجلد الكاش غير قابل للكتابة: ننطق من ملف مؤقت عادي
            try:
                if self._tmpdir is None:
                    self._tmpdir = tempfile.mkdtemp(prefix="noni-tts-")
                path = os.path.join(self._tmpdir, f"say-{threading.get_ident()}.mp3")
                if not self._synth_edge(text, path):
                    return False
                return self._play_audio_file(path)
            except Exception:
                return False
        except Exception:
            return False

    # -------------------- SAPI / espeak --------------------
    def _ensure_sapi_engine(self):
        if self._sapi_engine is not None:
            return self._sapi_engine
        if not self.sapi_available:
            return None
        if os.name == "nt" and pythoncom is not None:
            try:
                pythoncom.CoInitialize()
            except Exception:
                pass
        try:
            engine = pyttsx3.init()
            engine.setProperty("volume", 1.0)
            engine.setProperty("rate", self.rate)
        except Exception:
            self.sapi_available = False
            self.warnings.append(
                "تعذر تشغيل محرك النطق المحلي (pyttsx3). على لينكس ثبّت espeak-ng: "
                "sudo apt install espeak-ng."
            )
            return None
        voices = []
        try:
            voices = engine.getProperty("voices") or []
        except Exception:
            voices = []
        self._sapi_voices = [
            (str(getattr(v, "id", "")), str(getattr(v, "name", ""))) for v in voices
        ]
        arabic = [v for v in voices if is_arabic_voice_id(getattr(v, "id", ""), getattr(v, "name", ""))]
        self._sapi_arabic = bool(arabic)
        if arabic:
            try:
                engine.setProperty("voice", arabic[0].id)
            except Exception:
                pass
        elif voices and self._edge_failed:
            self.warnings.append(NO_ARABIC_VOICE_MESSAGE)
        self._sapi_engine = engine
        return engine

    def _speak_sapi(self, text: str, rate: int) -> bool:
        engine = self._ensure_sapi_engine()
        if engine is None:
            return False
        try:
            engine.setProperty("rate", rate)
            engine.say(text)
            engine.runAndWait()
            return True
        except Exception:
            return False

    # -------------------- العامل --------------------
    def _ensure_worker(self):
        with self._lock:
            if self._started or not self.available:
                return
            self._started = True
            self._thread = threading.Thread(target=self._run, daemon=True)
            self._thread.start()

    def _run(self):
        try:
            while True:
                item = self._queue.get()
                if item is None:
                    break
                text, rate = item
                if not text:
                    continue
                self._set_busy(True)
                use_edge = self.engine == "edge" and not self._edge_failed
                spoke = False
                if use_edge:
                    spoke = self._speak_edge(text)
                    if spoke:
                        self.active_engine = "edge"
                    else:
                        self._edge_failed = True
                        if self.sapi_available and EDGE_FALLBACK_MESSAGE not in self.warnings:
                            self.warnings.append(EDGE_FALLBACK_MESSAGE)
                if not spoke and self.engine != "silent":
                    self._speak_sapi(text, rate)
                    self.active_engine = "sapi" if self._sapi_engine is not None else ""
                self._set_busy(False)
        finally:
            self._set_busy(False)
            engine = self._sapi_engine
            self._sapi_engine = None
            try:
                if engine is not None:
                    engine.stop()
            except Exception:
                pass
            if self._tmpdir:
                shutil.rmtree(self._tmpdir, ignore_errors=True)
                self._tmpdir = None
            if os.name == "nt" and pythoncom is not None:
                try:
                    pythoncom.CoUninitialize()
                except Exception:
                    pass

    def say(self, text: str):
        if not self.will_speak() or not text.strip():
            return
        self._ensure_worker()
        # نتفادى تراكم جمل كثيرة قديمة في الطابور
        while self._queue.qsize() >= 3:
            try:
                self._queue.get_nowait()
            except queue.Empty:
                break
        self._queue.put((text.strip(), self.rate))

    def shutdown(self):
        if not self._started:
            return
        self._queue.put(None)
        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=1.0)


# ----------------------------------------------------------------------------
# مكونات Qt (تُحمّل فقط عند توفر PySide6)
# ----------------------------------------------------------------------------
MIC_NO_DEVICE_MESSAGE = (
    "مفيش ميكروفون متاح. وصّل ميكروفون أو ثبّت PyAudio: py -m pip install pyaudio."
)
MIC_PERMISSION_MESSAGE = (
    "ويندوز مانع الوصول للميكروفون. افتح الإعدادات ← الخصوصية ← الميكروفون وفعّل السماح للتطبيقات."
)
MIC_NO_INTERNET_MESSAGE = (
    "التعرف على الكلام بيستخدم خدمة Google ومحتاج إنترنت. اتأكد من الاتصال وحاول تاني."
)
MIC_SERVICE_MESSAGE = (
    "خدمة التعرف على الكلام رجّعت خطأ. جرّب تاني بعد شوية أو اكتب الأمر بدل الكلام."
)
MIC_TIMEOUT_MESSAGE = "لم أسمع كلامًا. حاول مرة أخرى."
MIC_UNKNOWN_MESSAGE = "لم أتمكن من فهم الكلام. تحدث بوضوح أقرب للميكروفون."


SOFT_LISTEN_FAILURES = (MIC_TIMEOUT_MESSAGE, MIC_UNKNOWN_MESSAGE)


def is_soft_listen_failure(message: str) -> bool:
    """فشل «هادئ» لا يستدعي إيقاف الحلقة: مهلة بلا كلام أو كلام غير مفهوم."""
    return str(message or "").strip() in SOFT_LISTEN_FAILURES


def recognition_error_message(exc: BaseException, stage: str = "listen") -> str:
    """رسالة عربية محددة لكل نوع فشل في الاستماع أو التعرف."""
    if sr is not None:
        if isinstance(exc, sr.WaitTimeoutError):
            return MIC_TIMEOUT_MESSAGE
        if isinstance(exc, sr.UnknownValueError):
            return MIC_UNKNOWN_MESSAGE
        if isinstance(exc, sr.RequestError):
            detail = str(getattr(exc, "error", "") or exc).lower()
            network_words = ("connection", "network", "timeout", "timed out", "unreachable", "internet")
            if any(word in detail for word in network_words):
                return MIC_NO_INTERNET_MESSAGE
            return MIC_SERVICE_MESSAGE
    if isinstance(exc, PermissionError):
        return MIC_PERMISSION_MESSAGE
    if isinstance(exc, (OSError, AttributeError)) and stage == "microphone":
        return MIC_NO_DEVICE_MESSAGE
    text = str(exc).lower()
    if "pyaudio" in text or "no default input device" in text or "invalid input device" in text:
        return MIC_NO_DEVICE_MESSAGE
    if "permission" in text or "access is denied" in text or "not allowed" in text:
        return MIC_PERMISSION_MESSAGE
    if "connection" in text or "network" in text or "timed out" in text:
        return MIC_NO_INTERNET_MESSAGE
    if stage == "microphone":
        return MIC_NO_DEVICE_MESSAGE
    return MIC_SERVICE_MESSAGE


if QT_AVAILABLE:

    class SpeechIdleBridge(QObject):
        """جسر آمن: النطق يعمل في خيط بايثون، والإشارة تصل للواجهة في خيطها."""

        idle = Signal()


    class SpeechStatusBridge(QObject):
        """رسائل شريط الحالة القادمة من خيط النطق."""

        message = Signal(str)


    class ErrorBridge(QObject):
        """خطأ غير ملتقط في أي خيط ← رسالة قصيرة في المحادثة."""

        raised = Signal(str)


    class ListenLoop(QObject):
        """آلة حالة الاستماع المستمر: استمع ← نفّذ ← انطق ← استمع مرة أخرى.

        لا تفتح الميكروفون أثناء النطق إطلاقًا، ولا تكرر «أستمع إليك» في المحادثة.
        """

        listen_requested = Signal()
        gave_up = Signal(str)
        state_changed = Signal(str)

        def __init__(self, cooldown: float = 0.8, max_failures: int = 3, parent=None):
            super().__init__(parent)
            self.cooldown = max(0.0, float(cooldown))
            self.max_failures = max(1, int(max_failures))
            self.running = False
            self.failures = 0
            self.speaking = False
            self.waiting = False
            self.last_reason = ""
            self._timer = QTimer(self)
            self._timer.setSingleShot(True)
            self._timer.timeout.connect(self._on_cooldown_done)

        # ---------- التحكم ----------
        def start(self):
            if self.running:
                return
            self.running = True
            self.failures = 0
            self.speaking = False
            self.waiting = False
            self.last_reason = ""
            self.state_changed.emit("running")
            self._request_next()

        def stop(self):
            was_running = self.running
            self.running = False
            self.speaking = False
            self.waiting = False
            self._timer.stop()
            if was_running:
                self.state_changed.emit("idle")

        # ---------- إشارات من الواجهة ----------
        def note_speaking(self, speaking: bool):
            """الواجهة تخبرنا أن النطق بدأ أو انتهى."""
            self.speaking = bool(speaking)
            if not self.running:
                return
            if self.speaking:
                self._timer.stop()
                self.waiting = False
            else:
                self._arm_cooldown()

        def note_heard(self):
            """تم التعرف على أمر — نصفّر عدّاد الفشل."""
            self.failures = 0

        def note_soft_failure(self):
            """مهلة بلا كلام أو كلام غير مفهوم: نعيد الاستماع بصمت بدون عدّها فشلًا."""
            self.failures = 0
            self._arm_cooldown()

        def note_failure(self, reason: str = "") -> bool:
            """فشل حقيقي (إنترنت/خدمة/مايك). يعيد True لو الحلقة اتوقفت."""
            self.failures += 1
            self.last_reason = str(reason or "").strip()
            if self.failures >= self.max_failures:
                self.running = False
                self.speaking = False
                self.waiting = False
                self._timer.stop()
                self.state_changed.emit("idle")
                detail = f" آخر سبب: {self.last_reason}" if self.last_reason else ""
                self.gave_up.emit(
                    f"وقفت الاستماع المستمر بعد {self.max_failures} محاولات فاشلة متتالية."
                    f"{detail}"
                )
                return True
            self._arm_cooldown()
            return False

        # ---------- داخلي ----------
        def _request_next(self):
            if not self.running or self.speaking or self.waiting:
                return
            self.listen_requested.emit()

        def _arm_cooldown(self):
            if not self.running or self.speaking:
                return
            self.waiting = True
            self._timer.start(int(max(0.0, self.cooldown) * 1000))

        def _on_cooldown_done(self):
            self.waiting = False
            self._request_next()


    class ListenWorker(QThread):
        heard = Signal(str)
        status = Signal(str)
        failed = Signal(str)

        def __init__(self, language="ar-EG", timeout=6, phrase_limit=10):
            super().__init__()
            self.language = language
            self.timeout = int(timeout)
            self.phrase_limit = int(phrase_limit)

        def run(self):
            if sr is None:
                self.failed.emit(
                    "حزمة SpeechRecognition غير مثبتة: py -m pip install SpeechRecognition"
                )
                return
            recognizer = sr.Recognizer()
            try:
                source_ctx = sr.Microphone()
            except Exception as exc:
                self.failed.emit(recognition_error_message(exc, stage="microphone"))
                return
            try:
                with source_ctx as source:
                    self.status.emit("أستمع إليك الآن...")
                    recognizer.adjust_for_ambient_noise(source, duration=0.35)
                    audio = None
                    deadline = time.monotonic() + max(1, int(self.timeout))
                    while audio is None:
                        if self.isInterruptionRequested():
                            return
                        remaining = deadline - time.monotonic()
                        if remaining <= 0:
                            raise sr.WaitTimeoutError()
                        try:
                            audio = recognizer.listen(
                                source,
                                timeout=min(1.0, remaining),
                                phrase_time_limit=self.phrase_limit,
                            )
                        except sr.WaitTimeoutError:
                            continue
                    if self.isInterruptionRequested():
                        return
            except Exception as exc:
                self.failed.emit(recognition_error_message(exc, stage="listen"))
                return
            self.status.emit("أحلل الكلام... (خدمة Google — تحتاج إنترنت)")
            try:
                result = recognizer.recognize_google(audio, language=self.language)
            except Exception as exc:
                self.failed.emit(recognition_error_message(exc, stage="recognize"))
                return
            self.heard.emit(result)


    class SearchWorker(QThread):
        batch_found = Signal(object, list, int)
        done = Signal(object, list, bool)
        status = Signal(str)

        def __init__(
            self,
            query: str,
            roots: list[str],
            excluded: list[str],
            limit: int = 100,
            folders_only: bool = False,
            media_only: bool = False,
        ):
            super().__init__()
            self.query_text = query
            self.roots = list(roots)
            self.excluded = list(excluded)
            self.limit = int(limit)
            self.folders_only = folders_only
            self.media_only = media_only
            self.play = False
            self.from_voice = False

        def run(self):
            self.status.emit(f"أبحث عن «{self.query_text}» ...")

            def emit_batch(items: list[str], scanned: int):
                if not self.isInterruptionRequested():
                    self.batch_found.emit(self, items, scanned)

            results = scan_directory_fast(
                query=self.query_text,
                roots=self.roots,
                excluded=self.excluded,
                limit=self.limit,
                folders_only=self.folders_only,
                media_only=self.media_only,
                should_stop=self.isInterruptionRequested,
                on_batch=emit_batch,
            )
            cancelled = self.isInterruptionRequested()
            self.done.emit(self, results, cancelled)


    class AIIntentWorker(QThread):
        """محلل نوايا سحابي اختياري يرجع JSON مقيدًا فقط."""
        finished_intent = Signal(dict)
        failed = Signal(str)

        def __init__(self, text: str, base_url: str, model: str, api_key: str, timeout: int = 25):
            super().__init__()
            self.user_text = text
            self.base_url = base_url.strip()
            self.model = model.strip()
            self.api_key = api_key.strip()
            self.timeout = max(5, int(timeout))

        def _post(self, payload: dict) -> dict:
            data = json.dumps(payload).encode("utf-8")
            request = urllib.request.Request(
                self.base_url,
                data=data,
                headers={
                    "Content-Type": "application/json",
                    "Authorization": f"Bearer {self.api_key}",
                },
                method="POST",
            )
            with urllib.request.urlopen(request, timeout=self.timeout) as response:
                return json.loads(response.read().decode("utf-8"))

        def run(self):
            if not is_safe_ai_endpoint(self.base_url):
                self.failed.emit("عنوان خدمة الذكاء الاصطناعي غير آمن. استخدم https:// أو localhost.")
                return

            system_prompt = (
                "You are an intent parser for a desktop assistant. "
                "Return ONLY valid JSON with keys intent, query, drive, reply. "
                "Allowed intent values: search_file, search_folder, play_media, "
                "open_url, open_app, open_drive, chat, unknown. "
                "Never return shell commands, code, paths to execute, or destructive actions. "
                "For open_url only return a normal public https URL in query. "
                "For open_app, query must be a common app name, not a command line. "
                "For open_drive, drive must be one letter A-Z. "
                "For search/play intents, query is only the requested name. "
                "For chat, reply is a short Arabic answer. "
                "If unclear, use unknown. User language is usually Egyptian Arabic."
            )
            payload = {
                "model": self.model,
                "temperature": 0,
                "messages": [
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": self.user_text},
                ],
                "response_format": {"type": "json_object"},
            }
            try:
                try:
                    result = self._post(payload)
                except urllib.error.HTTPError as http_err:
                    # بعض المزودات البديلة أو النماذج المحلية لا تدعم response_format
                    if http_err.code == 400:
                        payload.pop("response_format", None)
                        result = self._post(payload)
                    else:
                        raise
                content = result["choices"][0]["message"]["content"]
                intent = extract_json_object(content)
                if intent.get("intent") not in ALLOWED_AI_INTENTS:
                    intent = {"intent": "unknown"}
                self.finished_intent.emit(intent)
            except Exception as exc:
                self.failed.emit(str(exc))


    class AddCommandDialog(QDialog):
        def __init__(self, parent=None, initial_phrase="", kind="url", target="", editing=False):
            super().__init__(parent)
            self.setWindowTitle("تعديل أمر" if editing else "إضافة أمر جديد")
            self.setMinimumWidth(520)
            self.setLayoutDirection(Qt.RightToLeft)

            root = QVBoxLayout(self)
            root.setContentsMargins(20, 18, 20, 18)
            root.setSpacing(12)

            title = QLabel("تعديل أمر محفوظ" if editing else "علّم نوني أمرًا جديدًا")
            title.setObjectName("CardTitle")
            root.addWidget(title)

            form = QFormLayout()
            form.setSpacing(10)

            self.phrase = QLineEdit(initial_phrase)
            self.phrase.setPlaceholderText("مثال: افتح برنامج التصميم")

            self.kind = QComboBox()
            for key, label in TYPE_LABELS.items():
                self.kind.addItem(label, key)
            idx = self.kind.findData(kind)
            self.kind.setCurrentIndex(max(0, idx))
            self.kind.currentIndexChanged.connect(self._update_browse_state)

            self.target = QLineEdit(target)
            self.target.setPlaceholderText("الرابط أو المسار الكامل")
            self.browse_btn = QPushButton("استعراض...")
            self.browse_btn.clicked.connect(self.browse_target)

            target_row = QHBoxLayout()
            target_row.setContentsMargins(0, 0, 0, 0)
            target_row.addWidget(self.target, 1)
            target_row.addWidget(self.browse_btn)
            target_wrap = QWidget()
            target_wrap.setLayout(target_row)

            form.addRow("عبارة الأمر:", self.phrase)
            form.addRow("نوع الإجراء:", self.kind)
            form.addRow("الهدف:", target_wrap)
            root.addLayout(form)

            self.error_label = QLabel("")
            self.error_label.setObjectName("ErrorLabel")
            self.error_label.setWordWrap(True)
            self.error_label.hide()
            root.addWidget(self.error_label)

            buttons = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel)
            buttons.button(QDialogButtonBox.Save).setText("حفظ")
            buttons.button(QDialogButtonBox.Save).setObjectName("PrimaryButton")
            buttons.button(QDialogButtonBox.Cancel).setText("إلغاء")
            buttons.accepted.connect(self.accept)
            buttons.rejected.connect(self.reject)
            root.addWidget(buttons)

            self._update_browse_state()

        def _update_browse_state(self):
            kind = self.kind.currentData()
            is_url = kind == "url"
            self.browse_btn.setEnabled(not is_url)
            if is_url:
                self.target.setPlaceholderText("https://example.com")
            elif kind == "app":
                self.target.setPlaceholderText("notepad.exe أو مسار البرنامج")
            else:
                self.target.setPlaceholderText("اختر مسار المجلد أو الملف")

        def browse_target(self):
            kind = self.kind.currentData()
            if kind == "folder":
                value = QFileDialog.getExistingDirectory(self, "اختر المجلد")
            elif kind == "file":
                value, _ = QFileDialog.getOpenFileName(self, "اختر الملف")
            elif kind == "app":
                filter_str = (
                    "Programs (*.exe);;All files (*.*)"
                    if os.name == "nt"
                    else "All files (*)"
                )
                value, _ = QFileDialog.getOpenFileName(self, "اختر البرنامج", "", filter_str)
            else:
                value = ""
            if value:
                self.target.setText(value)

        def accept(self):
            phrase, kind, target = self.data()
            error = validate_command_entry(phrase, kind, target)
            if error:
                self.error_label.setText(error)
                self.error_label.show()
                return
            super().accept()

        def data(self) -> tuple[str, str, str]:
            return norm(self.phrase.text()), self.kind.currentData(), self.target.text().strip()


    class NoniWindow(QMainWindow):
        def __init__(self):
            super().__init__()
            self.setWindowTitle(f"Noni AI Desktop {APP_VERSION}")
            self.resize(1220, 780)
            self.setMinimumSize(940, 620)
            self.setLayoutDirection(Qt.RightToLeft)

            self.config = {**DEFAULT_CONFIG, **read_json(CONFIG_PATH, DEFAULT_CONFIG)}
            self.commands = read_json(COMMANDS_PATH, DEFAULT_COMMANDS)
            self.history = read_json(HISTORY_PATH, [])
            self.assistant_name = sanitize_assistant_name(
                self.config.get("assistant_name", DEFAULT_ASSISTANT_NAME)
            )
            self.config["assistant_name"] = self.assistant_name
            apply_assistant_fillers(self.assistant_name)
            self.setWindowTitle(f"{self.assistant_name} • Noni AI Desktop {APP_VERSION}")
            self.speaker = SpeechOutput(
                rate=self.config.get("speech_rate", 165),
                engine=self.config.get("tts_engine", "device"),
                voice=self.config.get("tts_voice", EDGE_DEFAULT_VOICE),
            )
            self.continuous_mode = bool(self.config.get("continuous_mode", False))
            self._speech_bridge = SpeechIdleBridge()
            self._speech_bridge.idle.connect(self.on_speech_finished)
            self.speaker.set_idle_callback(self._speech_bridge.idle.emit)
            self._speech_status_bridge = SpeechStatusBridge()
            self._speech_status_bridge.message.connect(self.on_speech_status)
            self.speaker.set_status_callback(self._speech_status_bridge.message.emit)
            self._error_bridge = ErrorBridge()
            self._error_bridge.raised.connect(self.report_error)
            add_error_notifier(self._error_bridge.raised.emit)
            self.listen_loop = ListenLoop(
                cooldown=float(self.config.get("continuous_cooldown", 0.8) or 0.0)
            )
            self.listen_loop.listen_requested.connect(self.start_listening)
            self.listen_loop.gave_up.connect(self.on_loop_gave_up)
            self.listen_loop.state_changed.connect(self.on_loop_state)

            self.listen_worker: Optional[ListenWorker] = None
            self.search_worker: Optional[SearchWorker] = None
            self.workers: set[QThread] = set()
            self.pending_local: Optional[tuple[str, str]] = None
            self.ai_worker: Optional[AIIntentWorker] = None
            self.pending_ai_text: Optional[str] = None
            self.current_results: list[str] = []
            self._cached_drives: list[str] = []
            self._search_scanned = 0
            self._mic_pulse_state = False

            self.pulse_timer = QTimer(self)
            self.pulse_timer.setInterval(550)
            self.pulse_timer.timeout.connect(self._tick_mic_pulse)

            # تنبيهات الصوت تُجمع في خيط النطق وتُعرض هنا في خيط الواجهة فقط
            self.speech_warning_timer = QTimer(self)
            self.speech_warning_timer.setInterval(1200)
            self.speech_warning_timer.timeout.connect(self.flush_speech_warnings)

            self.build_ui()
            self.setup_shortcuts()
            self.speech_warning_timer.start()
            self.apply_style()
            self.refresh_commands()
            self.refresh_history()
            self.show_page("home")

            self._setup_status_bar()
            self.add_welcome_message()
            for warning in LOAD_WARNINGS:
                self.add_chat("النظام", warning)

            migration = migrate_plaintext_api_key(self.config)
            if migration == "migrated":
                write_json(CONFIG_PATH, self.config)
                self.add_chat(
                    "النظام",
                    "تم نقل مفتاح API القديم من config.json إلى مخزن النظام الآمن، وأصبح الحقل فارغًا في الملف.",
                )
            elif migration == "no_keyring":
                self.add_chat(
                    "النظام",
                    "يوجد مفتاح API محفوظ كنص داخل config.json. ثبّت مكتبة keyring "
                    "(py -m pip install keyring) ثم أعد تشغيل البرنامج ليُنقل تلقائيًا. "
                    "لن يُستخدم المفتاح النصي قبل ذلك.",
                )

            mark_startup("window_built")
            # فحص الأقراص والإحصاءات يجري بعد ظهور النافذة: لا يعطّل الإقلاع
            QTimer.singleShot(150, self.run_deferred_startup)

        # -------------------- أعمال مؤجلة بعد ظهور النافذة --------------------
        def run_deferred_startup(self):
            """عمل بطيء نسبيًا لا يجب أن يسبق ظهور النافذة."""
            mark_startup("deferred_start")
            self.refresh_drives_cache()
            self.refresh_stats()
            mark_startup("deferred_done")
            write_startup_log()

        def on_speech_status(self, message: str):
            """رسالة من خيط النطق إلى شريط الحالة (مثل تحميل جملة جديدة)."""
            self.set_status(message)

        def report_error(self, message: str):
            """يُستدعى عبر إشارة Qt عند أي خطأ غير ملتقط."""
            self.add_chat("النظام", message)
            self.log("خطأ غير متوقع", message[:200])
            if hasattr(self, "error_button"):
                self.error_button.setVisible(True)
            self.set_status("حصل خطأ — التفاصيل كاملة في ملف الأخطاء.")

        def open_error_log(self):
            if not ERROR_LOG_PATH.exists():
                try:
                    ERROR_LOG_PATH.write_text("", encoding="utf-8")
                except OSError:
                    self.reply("ملف الأخطاء لسه فاضي، ومش قادرة أنشئه في مجلد البرنامج.")
                    return
                self.reply("ملف الأخطاء لسه فاضي — مفيش أخطاء مسجلة.")
                return
            ok, message = self.open_target("file", str(ERROR_LOG_PATH))
            if not ok:
                self.reply(message)

        def ensure_api_key_loaded(self):
            """قراءة مفتاح API من مخزن النظام عند فتح الإعدادات فقط (ليست في الإقلاع)."""
            if getattr(self, "_api_key_loaded", False):
                return
            self._api_key_loaded = True
            key = load_api_key(self.config)
            if key and hasattr(self, "ai_key_input"):
                self.ai_key_input.setText(key)
            self.refresh_tts_cache_label()

        def refresh_tts_cache_label(self):
            label = getattr(self, "tts_cache_label", None)
            if label is None:
                return
            count, size = tts_cache_stats()
            if count:
                label.setText(
                    f"كاش الصوت: {count} جملة ({size / (1024 * 1024):.1f} ميجا) — "
                    "الجمل المتكررة تُنطق فورًا بدون إنترنت."
                )
            else:
                label.setText("كاش الصوت فاضي — أول جملة على edge تتحمّل مرة واحدة بس.")

        def clear_tts_cache(self):
            removed = clear_tts_cache_dir()
            self.refresh_tts_cache_label()
            self.set_status(f"تم مسح {removed} ملف صوت من الكاش.")

        # -------------------- شريط الحالة --------------------
        def _setup_status_bar(self):
            """شريط حالة بسطر واحد: نص عربي كامل أو مقصوص بنقاط، بلا خروج عن الشاشة."""
            self._status_text = "\u200fجاهزة — اضغط \u2066Ctrl+M\u2069 للتحدث أو اكتب أمرًا."
            self.status_label = QLabel("")
            self.status_label.setObjectName("StatusText")
            self.status_label.setAlignment(Qt.AlignLeft | Qt.AlignVCenter)
            self.status_label.setTextInteractionFlags(Qt.NoTextInteraction)
            bar = self.statusBar()
            bar.setLayoutDirection(Qt.LeftToRight)
            bar.addWidget(self.status_label, 1)
            self._render_status()

        def set_status(self, text: str, *_args):
            self._status_text = str(text or "")
            self._render_status()

        def _render_status(self):
            label = getattr(self, "status_label", None)
            if label is None:
                return
            text = getattr(self, "_status_text", "")
            available = max(120, label.width() - 18)
            label.setText(label.fontMetrics().elidedText(text, Qt.ElideRight, available))

        def resizeEvent(self, event):
            super().resizeEvent(event)
            self._render_status()

        # -------------------- بناء الواجهة --------------------
        def build_ui(self):
            central = QWidget()
            central.setObjectName("CentralWidget")
            self.setCentralWidget(central)
            root = QHBoxLayout(central)
            root.setContentsMargins(0, 0, 0, 0)
            root.setSpacing(0)

            sidebar = self._build_sidebar()
            root.addWidget(sidebar)

            right = QWidget()
            right_layout = QVBoxLayout(right)
            right_layout.setContentsMargins(28, 22, 28, 18)
            right_layout.setSpacing(16)
            root.addWidget(right, 1)

            header = QHBoxLayout()
            header.setSpacing(12)
            title_box = QVBoxLayout()
            title_box.setSpacing(2)
            self.page_title = QLabel(f"مرحبًا، أنا {self.assistant_name}")
            self.page_title.setObjectName("PageTitle")
            self.page_subtitle = QLabel("تحدث معي أو اكتب الأمر الذي تريد تنفيذه.")
            self.page_subtitle.setObjectName("Muted")
            title_box.addWidget(self.page_title)
            title_box.addWidget(self.page_subtitle)
            header.addLayout(title_box)
            header.addStretch()

            self.ai_badge = QLabel("")
            self.ai_badge.setObjectName("BadgePill")
            header.addWidget(self.ai_badge)

            self.header_mic = QPushButton("🎙  تحدث معي")
            self.header_mic.setObjectName("PrimaryButton")
            self.header_mic.setCursor(Qt.PointingHandCursor)
            self.header_mic.setToolTip("بدء الاستماع الصوتي (Ctrl+M)")
            self.header_mic.clicked.connect(self.toggle_listening)
            header.addWidget(self.header_mic)
            right_layout.addLayout(header)

            self.pages = QStackedWidget()
            right_layout.addWidget(self.pages, 1)

            self.page_home = self.make_home_page()
            self.page_commands = self.make_commands_page()
            self.page_search = self.make_search_page()
            self.page_history = self.make_history_page()
            self.page_settings = self.make_settings_page()

            for page in (
                self.page_home,
                self.page_commands,
                self.page_search,
                self.page_history,
                self.page_settings,
            ):
                self.pages.addWidget(page)

            self.page_map = {
                "home": (0, f"مرحبًا، أنا {self.assistant_name}", "تحدث معي أو اكتب الأمر الذي تريد تنفيذه."),
                "commands": (1, "الأوامر المحفوظة", "أضف أو عدّل أو احذف أو شغّل أوامرك الشخصية."),
                "search": (2, "البحث في الكمبيوتر", "بحث سريع بالاسم مع بث النتائج فورًا وإمكانية الإلغاء."),
                "history": (3, "سجل النشاط", "راجع الأوامر التي طلبتها ونتائج تنفيذها."),
                "settings": (4, "الإعدادات", "تحكم في الصوت والأداء والبحث والذكاء الاصطناعي."),
            }

        def _build_sidebar(self) -> QFrame:
            sidebar = QFrame()
            sidebar.setObjectName("Sidebar")
            sidebar.setFixedWidth(240)
            side = QVBoxLayout(sidebar)
            side.setContentsMargins(16, 22, 16, 18)
            side.setSpacing(6)

            brand_row = QHBoxLayout()
            brand_row.setSpacing(10)
            logo = QLabel("✦")
            logo.setObjectName("BrandLogo")
            logo.setAlignment(Qt.AlignCenter)
            logo.setFixedSize(40, 40)
            brand_text = QVBoxLayout()
            brand_text.setSpacing(0)
            self.brand_label = QLabel(self.assistant_name)
            brand = self.brand_label
            brand.setObjectName("Brand")
            ver = QLabel(f"الإصدار {APP_VERSION} • سطح المكتب")
            ver.setObjectName("MutedSmall")
            brand_text.addWidget(brand)
            brand_text.addWidget(ver)
            brand_row.addWidget(logo)
            brand_row.addLayout(brand_text, 1)
            side.addLayout(brand_row)
            side.addSpacing(22)

            nav_label = QLabel("التنقل")
            nav_label.setObjectName("SectionLabel")
            side.addWidget(nav_label)

            self.nav_buttons: dict[str, QPushButton] = {}
            pages = [
                ("⌂   الرئيسية", "home", "Ctrl+1"),
                ("⌘   الأوامر المحفوظة", "commands", "Ctrl+2"),
                ("⌕   البحث في الملفات", "search", "Ctrl+3"),
                ("◷   سجل النشاط", "history", "Ctrl+4"),
                ("⚙   الإعدادات", "settings", "Ctrl+5"),
            ]
            for label, key, shortcut_hint in pages:
                button = QPushButton(label)
                button.setObjectName("NavButton")
                button.setCursor(Qt.PointingHandCursor)
                button.setToolTip(shortcut_hint)
                button.setProperty("active", False)
                button.clicked.connect(lambda checked=False, k=key: self.show_page(k))
                side.addWidget(button)
                self.nav_buttons[key] = button

            side.addStretch()

            status_card = QFrame()
            status_card.setObjectName("StatusCard")
            sc_layout = QVBoxLayout(status_card)
            sc_layout.setContentsMargins(12, 12, 12, 12)
            sc_layout.setSpacing(6)
            self.mic_state = QLabel("●  جاهزة للاستماع")
            self.mic_state.setObjectName("MicIdle")
            self.sidebar_hint = QLabel("صوت: \u2066Ctrl+M\u2069  •  أمر: \u2066Ctrl+K\u2069")
            self.sidebar_hint.setObjectName("MutedSmall")
            sc_layout.addWidget(self.mic_state)
            sc_layout.addWidget(self.sidebar_hint)
            side.addWidget(status_card)
            return sidebar

        def card(self, title: str, description: str = "") -> QFrame:
            frame = QFrame()
            frame.setObjectName("Card")
            layout = QVBoxLayout(frame)
            layout.setContentsMargins(18, 16, 18, 16)
            layout.setSpacing(6)
            t = QLabel(title)
            t.setObjectName("CardTitle")
            layout.addWidget(t)
            if description:
                d = QLabel(description)
                d.setObjectName("Muted")
                d.setWordWrap(True)
                layout.addWidget(d)
            return frame

        def _stat_card(self, icon: str, heading: str, value_label: QLabel, accent: str) -> QFrame:
            frame = QFrame()
            frame.setObjectName("StatCard")
            frame.setStyleSheet(f"#StatCard {{ border-top: 3px solid {accent}; }}")
            layout = QVBoxLayout(frame)
            layout.setContentsMargins(16, 14, 16, 14)
            layout.setSpacing(6)

            top = QHBoxLayout()
            lbl = QLabel(heading)
            lbl.setObjectName("Muted")
            badge = QLabel(icon)
            badge.setAlignment(Qt.AlignCenter)
            badge.setFixedSize(28, 28)
            badge.setStyleSheet(
                f"background: {accent}22; color: {accent}; border-radius: 8px; font-weight: 700;"
            )
            top.addWidget(lbl)
            top.addStretch()
            top.addWidget(badge)
            layout.addLayout(top)

            value_label.setObjectName("StatValue")
            layout.addWidget(value_label)
            return frame

        def make_home_page(self) -> QWidget:
            page = QWidget()
            layout = QVBoxLayout(page)
            layout.setContentsMargins(0, 0, 0, 0)
            layout.setSpacing(14)

            stats = QGridLayout()
            stats.setHorizontalSpacing(14)
            self.stat_commands = QLabel("0")
            self.stat_history = QLabel("0")
            self.stat_drives = QLabel("0")
            self.stat_mode = QLabel("محلي")
            cards = [
                ("⌘", "الأوامر المحفوظة", self.stat_commands, "#8B75FF"),
                ("◷", "عمليات مسجلة", self.stat_history, "#38BDF8"),
                ("▤", "أقراص متاحة", self.stat_drives, "#10B981"),
                ("✦", "وضع الفهم", self.stat_mode, "#F59E0B"),
            ]
            for col, (icon, heading, label, color) in enumerate(cards):
                stats.addWidget(self._stat_card(icon, heading, label, color), 0, col)
            layout.addLayout(stats)

            chat_card = QFrame()
            chat_card.setObjectName("Card")
            chat_layout = QVBoxLayout(chat_card)
            chat_layout.setContentsMargins(18, 16, 18, 16)
            chat_layout.setSpacing(12)

            chat_header = QHBoxLayout()
            chat_header.addWidget(QLabel("المحادثة", objectName="CardTitle"))
            chat_header.addStretch()
            clear_chat_btn = QPushButton("مسح المحادثة")
            clear_chat_btn.setObjectName("GhostButton")
            clear_chat_btn.setCursor(Qt.PointingHandCursor)
            clear_chat_btn.clicked.connect(self.reset_chat)
            chat_header.addWidget(clear_chat_btn)

            self.error_button = QPushButton("⚠ افتح ملف الأخطاء")
            self.error_button.setObjectName("GhostButton")
            self.error_button.setCursor(Qt.PointingHandCursor)
            self.error_button.setToolTip("يفتح noni-errors.log بجوار البرنامج")
            self.error_button.clicked.connect(self.open_error_log)
            self.error_button.setVisible(False)
            chat_header.addWidget(self.error_button)
            chat_layout.addLayout(chat_header)

            self.chat = QTextEdit()
            self.chat.setObjectName("ChatBox")
            self.chat.setReadOnly(True)
            self.chat.setMinimumHeight(250)
            chat_layout.addWidget(self.chat, 1)

            command_row = QHBoxLayout()
            command_row.setSpacing(10)
            self.command_input = QLineEdit()
            self.command_input.setObjectName("CommandInput")
            self.command_input.setPlaceholderText(
                "اكتب أمرًا... مثال: افتحي القرص D أو ابحث عن ملف التقرير"
            )
            self.command_input.returnPressed.connect(self.submit_text_command)

            self.listen_button = QPushButton("🎙 استماع")
            self.listen_button.setObjectName("SecondaryButton")
            self.listen_button.setCursor(Qt.PointingHandCursor)
            self.listen_button.setToolTip("استماع صوتي (Ctrl+M) — الضغط مرة أخرى يوقف الاستماع المستمر")
            self.listen_button.clicked.connect(self.toggle_listening)

            self.send_button = QPushButton("تنفيذ ↵")
            self.send_button.setObjectName("PrimaryButton")
            self.send_button.setCursor(Qt.PointingHandCursor)
            self.send_button.clicked.connect(self.submit_text_command)

            command_row.addWidget(self.command_input, 1)
            command_row.addWidget(self.listen_button)
            command_row.addWidget(self.send_button)
            chat_layout.addLayout(command_row)
            layout.addWidget(chat_card, 1)

            quick = QHBoxLayout()
            quick.setSpacing(8)
            quick_lbl = QLabel("إجراءات سريعة:")
            quick_lbl.setObjectName("MutedSmall")
            quick.addWidget(quick_lbl)
            actions = [
                ("▶ يوتيوب", "افتح يوتيوب"),
                ("⌕ جوجل", "افتح جوجل"),
                ("▤ القرص D", "افتح القرص D"),
                ("↓ التنزيلات", "افتح التنزيلات"),
                ("⌨ الحاسبة", "افتح الآلة الحاسبة"),
                ("+ إضافة أمر", "__add__"),
            ]
            for label, command in actions:
                b = QPushButton(label)
                b.setObjectName("ChipButton")
                b.setCursor(Qt.PointingHandCursor)
                if command == "__add__":
                    b.clicked.connect(self.add_command)
                else:
                    b.clicked.connect(lambda checked=False, c=command: self._run_quick_command(c))
                quick.addWidget(b)
            quick.addStretch()
            layout.addLayout(quick)
            return page

        def make_commands_page(self) -> QWidget:
            page = QWidget()
            layout = QVBoxLayout(page)
            layout.setContentsMargins(0, 0, 0, 0)
            layout.setSpacing(12)

            toolbar = QHBoxLayout()
            toolbar.setSpacing(10)
            self.command_filter = QLineEdit()
            self.command_filter.setPlaceholderText("ابحث في الأوامر المحفوظة...")
            self.command_filter.textChanged.connect(self.refresh_commands)

            self.commands_count = QLabel("0 أمر")
            self.commands_count.setObjectName("BadgePill")

            run_btn = QPushButton("▶ تشغيل")
            run_btn.setObjectName("SecondaryButton")
            run_btn.setCursor(Qt.PointingHandCursor)
            run_btn.clicked.connect(self.run_selected_command)

            add_btn = QPushButton("+ إضافة أمر")
            add_btn.setObjectName("PrimaryButton")
            add_btn.setCursor(Qt.PointingHandCursor)
            add_btn.clicked.connect(self.add_command)

            edit_btn = QPushButton("تعديل")
            edit_btn.setCursor(Qt.PointingHandCursor)
            edit_btn.clicked.connect(self.edit_command)

            delete_btn = QPushButton("حذف")
            delete_btn.setObjectName("DangerButton")
            delete_btn.setCursor(Qt.PointingHandCursor)
            delete_btn.clicked.connect(self.delete_command)

            toolbar.addWidget(self.command_filter, 1)
            toolbar.addWidget(self.commands_count)
            toolbar.addWidget(run_btn)
            toolbar.addWidget(add_btn)
            toolbar.addWidget(edit_btn)
            toolbar.addWidget(delete_btn)
            layout.addLayout(toolbar)

            self.commands_table = QTableWidget(0, 3)
            self.commands_table.setHorizontalHeaderLabels(["عبارة الأمر", "النوع", "الهدف"])
            self.commands_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeToContents)
            self.commands_table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeToContents)
            self.commands_table.horizontalHeader().setSectionResizeMode(2, QHeaderView.Stretch)
            self.commands_table.verticalHeader().setVisible(False)
            self.commands_table.setAlternatingRowColors(True)
            self.commands_table.setShowGrid(False)
            self.commands_table.setSelectionBehavior(QAbstractItemView.SelectRows)
            self.commands_table.setSelectionMode(QAbstractItemView.SingleSelection)
            self.commands_table.setEditTriggers(QAbstractItemView.NoEditTriggers)
            self.commands_table.cellDoubleClicked.connect(lambda r, c: self.edit_command())
            layout.addWidget(self.commands_table, 1)

            note = QLabel("انقر نقرًا مزدوجًا لتعديل أي أمر، أو استخدم زر «تشغيل» لتجربته فورًا.")
            note.setObjectName("MutedSmall")
            layout.addWidget(note)
            return page

        def make_search_page(self) -> QWidget:
            page = QWidget()
            layout = QVBoxLayout(page)
            layout.setContentsMargins(0, 0, 0, 0)
            layout.setSpacing(12)

            box = self.card("البحث السريع في الملفات والمجلدات")
            form = QVBoxLayout()
            form.setSpacing(10)

            row = QHBoxLayout()
            row.setSpacing(10)
            self.search_input = QLineEdit()
            self.search_input.setPlaceholderText("اسم الفيلم أو الملف أو المجلد...")
            self.search_input.returnPressed.connect(self.start_search)
            self.search_button = QPushButton("بحث")
            self.search_button.setObjectName("PrimaryButton")
            self.search_button.setCursor(Qt.PointingHandCursor)
            self.search_button.clicked.connect(self.start_search)
            self.cancel_search_button = QPushButton("إلغاء")
            self.cancel_search_button.setObjectName("DangerButton")
            self.cancel_search_button.setCursor(Qt.PointingHandCursor)
            self.cancel_search_button.setEnabled(False)
            self.cancel_search_button.clicked.connect(self.cancel_search)
            row.addWidget(self.search_input, 1)
            row.addWidget(self.search_button)
            row.addWidget(self.cancel_search_button)
            form.addLayout(row)

            options = QHBoxLayout()
            options.setSpacing(16)
            self.folders_only = QCheckBox("المجلدات فقط")
            self.media_only = QCheckBox("فيديو وصوت فقط")
            self.folders_only.toggled.connect(
                lambda checked: self.media_only.setChecked(False) if checked else None
            )
            self.media_only.toggled.connect(
                lambda checked: self.folders_only.setChecked(False) if checked else None
            )
            self.search_roots_label = QLabel("")
            self.search_roots_label.setObjectName("MutedSmall")
            options.addWidget(self.folders_only)
            options.addWidget(self.media_only)
            options.addStretch()
            options.addWidget(self.search_roots_label)
            form.addLayout(options)

            self.search_progress = QProgressBar()
            self.search_progress.setRange(0, 0)
            self.search_progress.setFixedHeight(4)
            self.search_progress.setTextVisible(False)
            self.search_progress.hide()
            form.addWidget(self.search_progress)

            box.layout().addLayout(form)
            layout.addWidget(box)

            filter_row = QHBoxLayout()
            self.result_filter = QLineEdit()
            self.result_filter.setPlaceholderText("تصفية النتائج المعروضة فورًا...")
            self.result_filter.textChanged.connect(self.apply_results_filter)
            self.search_count_label = QLabel("0 نتيجة")
            self.search_count_label.setObjectName("BadgePill")
            filter_row.addWidget(self.result_filter, 1)
            filter_row.addWidget(self.search_count_label)
            layout.addLayout(filter_row)

            self.results_list = QListWidget()
            self.results_list.setAlternatingRowColors(True)
            self.results_list.itemDoubleClicked.connect(lambda item: self.open_selected_result())
            layout.addWidget(self.results_list, 1)

            buttons = QHBoxLayout()
            buttons.setSpacing(10)
            open_btn = QPushButton("فتح المحدد")
            open_btn.setObjectName("PrimaryButton")
            open_btn.setCursor(Qt.PointingHandCursor)
            open_btn.clicked.connect(lambda: self.open_selected_result())
            play_btn = QPushButton("تشغيل كفيديو/صوت")
            play_btn.setCursor(Qt.PointingHandCursor)
            play_btn.clicked.connect(lambda: self.open_selected_result(play=True))
            reveal_btn = QPushButton("فتح المجلد الحاوي")
            reveal_btn.setCursor(Qt.PointingHandCursor)
            reveal_btn.clicked.connect(self.open_containing_folder)
            buttons.addWidget(open_btn)
            buttons.addWidget(play_btn)
            buttons.addWidget(reveal_btn)
            buttons.addStretch()
            layout.addLayout(buttons)
            return page

        def make_history_page(self) -> QWidget:
            page = QWidget()
            layout = QVBoxLayout(page)
            layout.setContentsMargins(0, 0, 0, 0)
            layout.setSpacing(12)

            row = QHBoxLayout()
            row.setSpacing(10)
            self.history_filter = QLineEdit()
            self.history_filter.setPlaceholderText("ابحث في سجل النشاط...")
            self.history_filter.textChanged.connect(self.refresh_history)
            self.history_count = QLabel("0 عملية")
            self.history_count.setObjectName("BadgePill")
            refresh_btn = QPushButton("تحديث")
            refresh_btn.setCursor(Qt.PointingHandCursor)
            refresh_btn.clicked.connect(self.refresh_history)
            clear_btn = QPushButton("مسح السجل")
            clear_btn.setObjectName("DangerButton")
            clear_btn.setCursor(Qt.PointingHandCursor)
            clear_btn.clicked.connect(self.clear_history)
            row.addWidget(self.history_filter, 1)
            row.addWidget(self.history_count)
            row.addWidget(refresh_btn)
            row.addWidget(clear_btn)
            layout.addLayout(row)

            self.history_table = QTableWidget(0, 3)
            self.history_table.setHorizontalHeaderLabels(["الوقت", "الأمر", "النتيجة"])
            self.history_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeToContents)
            self.history_table.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
            self.history_table.horizontalHeader().setSectionResizeMode(2, QHeaderView.Stretch)
            self.history_table.verticalHeader().setVisible(False)
            self.history_table.setAlternatingRowColors(True)
            self.history_table.setShowGrid(False)
            self.history_table.setSelectionBehavior(QAbstractItemView.SelectRows)
            self.history_table.setEditTriggers(QAbstractItemView.NoEditTriggers)
            layout.addWidget(self.history_table, 1)
            return page

        def make_settings_page(self) -> QWidget:
            scroll = QScrollArea()
            scroll.setWidgetResizable(True)
            scroll.setFrameShape(QFrame.NoFrame)

            container = QWidget()
            layout = QVBoxLayout(container)
            layout.setContentsMargins(0, 0, 4, 8)
            layout.setSpacing(14)

            def settings_card(title: str, subtitle: str = ""):
                frame = QFrame()
                frame.setObjectName("Card")
                outer = QVBoxLayout(frame)
                outer.setContentsMargins(20, 16, 20, 18)
                outer.setSpacing(12)
                header = QLabel(title)
                header.setObjectName("SectionCardTitle")
                outer.addWidget(header)
                if subtitle:
                    sub = QLabel(subtitle)
                    sub.setObjectName("MutedSmall")
                    sub.setWordWrap(True)
                    outer.addWidget(sub)
                return frame, outer

            voice_group, voice_outer = settings_card(
                "إعدادات الصوت والاستماع",
                "تحكم في لغة التعرف وسرعة النطق وتأكيد الأوامر. التعرف على الكلام يستخدم خدمة Google ويحتاج إنترنت.",
            )
            voice_form = QFormLayout()
            voice_form.setSpacing(10)
            voice_form.setLabelAlignment(Qt.AlignRight | Qt.AlignVCenter)

            self.language_combo = QComboBox()
            self.language_combo.setMaximumWidth(260)
            self.language_combo.addItem("العربية المصرية", "ar-EG")
            self.language_combo.addItem("العربية (السعودية)", "ar-SA")
            self.language_combo.addItem("English (US)", "en-US")
            idx = self.language_combo.findData(self.config.get("language", "ar-EG"))
            self.language_combo.setCurrentIndex(max(0, idx))

            self.assistant_name_input = QLineEdit(self.assistant_name)
            self.assistant_name_input.setMaxLength(ASSISTANT_NAME_MAX)
            self.assistant_name_input.setMaximumWidth(260)
            self.assistant_name_input.setPlaceholderText(DEFAULT_ASSISTANT_NAME)

            self.speak_check = QCheckBox(f"{self.assistant_name} تتحدث بالردود صوتيًا")
            self.speak_check.setChecked(self.config.get("speak_replies", True))

            self.continuous_check = QCheckBox(
                "الاستماع المستمر (تستمع لوحدها بعد كل أمر حتى توقفها)"
            )
            self.continuous_check.setChecked(bool(self.config.get("continuous_mode", False)))

            self.cooldown_spin = QSpinBox()
            self.cooldown_spin.setMaximumWidth(180)
            self.cooldown_spin.setRange(0, 5000)
            self.cooldown_spin.setSingleStep(100)
            self.cooldown_spin.setSuffix(" مللي ث")
            try:
                cooldown_ms = int(round(float(self.config.get("continuous_cooldown", 0.8)) * 1000))
            except (TypeError, ValueError):
                cooldown_ms = 800
            self.cooldown_spin.setValue(max(0, cooldown_ms))
            self.confirm_check = QCheckBox("طلب تأكيد قبل فتح الملفات والمجلدات")
            self.confirm_check.setChecked(self.config.get("confirm_before_open", True))

            self.speech_rate_spin = QSpinBox()
            self.speech_rate_spin.setMaximumWidth(180)
            self.speech_rate_spin.setRange(100, 260)
            self.speech_rate_spin.setSuffix(" كلمة/د")
            self.speech_rate_spin.setValue(int(self.config.get("speech_rate", 165)))

            self.speech_timeout_spin = QSpinBox()
            self.speech_timeout_spin.setMaximumWidth(180)
            self.speech_timeout_spin.setRange(2, 20)
            self.speech_timeout_spin.setSuffix(" ث")
            self.speech_timeout_spin.setValue(int(self.config.get("speech_timeout", 6)))

            self.phrase_limit_spin = QSpinBox()
            self.phrase_limit_spin.setMaximumWidth(180)
            self.phrase_limit_spin.setRange(3, 30)
            self.phrase_limit_spin.setSuffix(" ث")
            self.phrase_limit_spin.setValue(int(self.config.get("phrase_time_limit", 10)))

            self.tts_engine_combo = QComboBox()
            self.tts_engine_combo.setMinimumWidth(340)
            for engine_key in TTS_ENGINES:
                self.tts_engine_combo.addItem(TTS_ENGINE_LABELS[engine_key], engine_key)
            self.tts_engine_combo.setToolTip(
                "جهاز (فوري): صوت الويندوز نفسه، يرد فورًا وبدون إنترنت.\n"
                "edge (أجمل وأبطأ): صوت عربي أحلى، والجملة الجديدة تتحمّل من النت أول مرة "
                "ثم تُخزَّن وتصبح فورية.\n"
                "صامت: بدون صوت خالص."
            )
            tts_idx = self.tts_engine_combo.findData(
                normalize_tts_engine(self.config.get("tts_engine", "device"))
            )
            self.tts_engine_combo.setCurrentIndex(max(0, tts_idx))

            self.tts_voice_combo = QComboBox()
            self.tts_voice_combo.setMinimumWidth(340)
            self.tts_voice_combo.setEditable(True)
            for voice_name in EDGE_VOICE_SUGGESTIONS:
                self.tts_voice_combo.addItem(voice_name)
            current_voice = self.config.get("tts_voice", EDGE_DEFAULT_VOICE)
            if self.tts_voice_combo.findText(current_voice) < 0:
                self.tts_voice_combo.addItem(current_voice)
            self.tts_voice_combo.setCurrentText(current_voice)
            self.tts_voice_combo.setLayoutDirection(Qt.LeftToRight)

            voice_form.addRow("اسم المساعد:", self.assistant_name_input)
            voice_form.addRow("لغة التعرف على الكلام:", self.language_combo)
            engine_hint = QLabel(
                "«جهاز (فوري)» يرد من غير إنترنت ومن غير أي انتظار. "
                "«edge» صوته أحلى، لكن الجملة الجديدة بتتحمّل من النت أول مرة بس وبعدها بتتخزن."
            )
            engine_hint.setObjectName("MutedSmall")
            engine_hint.setWordWrap(True)
            engine_hint.setMaximumWidth(560)
            voice_form.addRow("محرك النطق:", self.tts_engine_combo)
            voice_form.addRow("", engine_hint)
            voice_form.addRow("صوت edge-tts:", self.tts_voice_combo)
            voice_form.addRow("سرعة النطق:", self.speech_rate_spin)
            voice_form.addRow("مهلة انتظار الصوت:", self.speech_timeout_spin)
            voice_form.addRow("فاصل قبل الاستماع التالي:", self.cooldown_spin)
            voice_form.addRow("الحد الأقصى للجملة:", self.phrase_limit_spin)
            voice_outer.addLayout(voice_form)
            voice_outer.addWidget(self.speak_check)
            voice_outer.addWidget(self.continuous_check)
            voice_outer.addWidget(self.confirm_check)

            cache_row = QHBoxLayout()
            cache_row.setSpacing(10)
            self.tts_cache_label = QLabel("")
            self.tts_cache_label.setObjectName("MutedSmall")
            self.tts_cache_label.setWordWrap(True)
            clear_cache_btn = QPushButton("مسح كاش الصوت")
            clear_cache_btn.setObjectName("GhostButton")
            clear_cache_btn.setCursor(Qt.PointingHandCursor)
            clear_cache_btn.clicked.connect(self.clear_tts_cache)
            cache_row.addWidget(self.tts_cache_label, 1)
            cache_row.addWidget(clear_cache_btn)
            voice_outer.addLayout(cache_row)
            self.refresh_tts_cache_label()
            layout.addWidget(voice_group)

            search_group, sg = settings_card(
                "مسارات وأداء البحث",
                "تُستخدم هذه المسارات لكلٍ من البحث اليدوي والصوتي.",
            )
            self.roots_list = QListWidget()
            self.roots_list.setMaximumHeight(120)
            for root_item in self.config.get("search_roots", []):
                self.roots_list.addItem(f"\u2066{root_item}\u2069")
            root_buttons = QHBoxLayout()
            add_root = QPushButton("+ إضافة مسار")
            add_root.setCursor(Qt.PointingHandCursor)
            add_root.clicked.connect(self.add_search_root)
            remove_root = QPushButton("حذف المحدد")
            remove_root.setObjectName("DangerButton")
            remove_root.setCursor(Qt.PointingHandCursor)
            remove_root.clicked.connect(
                lambda: self.roots_list.takeItem(self.roots_list.currentRow())
                if self.roots_list.currentRow() >= 0
                else None
            )
            root_buttons.addWidget(add_root)
            root_buttons.addWidget(remove_root)
            root_buttons.addStretch()
            sg.addWidget(self.roots_list)
            sg.addLayout(root_buttons)

            sf = QFormLayout()
            sf.setSpacing(10)
            sf.setLabelAlignment(Qt.AlignRight | Qt.AlignVCenter)
            self.max_results_spin = QSpinBox()
            self.max_results_spin.setMaximumWidth(180)
            self.max_results_spin.setRange(10, 1000)
            self.max_results_spin.setValue(int(self.config.get("max_search_results", 100)))
            self.excluded_input = QLineEdit(
                ", ".join(self.config.get("excluded_dirs", DEFAULT_EXCLUDED_DIRS))
            )
            self.excluded_input.setLayoutDirection(Qt.LeftToRight)
            sf.addRow("أقصى عدد نتائج:", self.max_results_spin)
            sf.addRow("مجلدات مستبعدة:", self.excluded_input)
            sg.addLayout(sf)
            layout.addWidget(search_group)

            ai_group, ai_outer = settings_card(
                "الذكاء الاصطناعي السحابي (اختياري)",
                "يُقبل https:// أو localhost فقط لحماية مفتاح API. يُحفظ المفتاح في مخزن النظام عبر مكتبة keyring فقط، ولا يُكتب أبدًا كنص داخل config.json.",
            )
            ai_form = QFormLayout()
            ai_form.setSpacing(10)
            ai_form.setLabelAlignment(Qt.AlignRight | Qt.AlignVCenter)
            self.ai_enabled_check = QCheckBox("تفعيل فهم الأوامر بالذكاء الاصطناعي")
            self.ai_enabled_check.setChecked(self.config.get("ai_enabled", False))
            self.ai_url_input = QLineEdit(
                self.config.get("ai_base_url", "https://api.openai.com/v1/chat/completions")
            )
            self.ai_url_input.setLayoutDirection(Qt.LeftToRight)
            self.ai_model_input = QLineEdit(self.config.get("ai_model", "gpt-4o-mini"))
            self.ai_model_input.setLayoutDirection(Qt.LeftToRight)
            # مفتاح API يُقرأ من مخزن النظام عند فتح صفحة الإعدادات فقط —
            # قراءته أثناء الإقلاع تضيف ثواني على ويندوز.
            self._api_key_loaded = False
            self.ai_key_input = QLineEdit("")
            self.ai_key_input.setLayoutDirection(Qt.LeftToRight)
            self.ai_key_input.setEchoMode(QLineEdit.Password)
            self.ai_key_input.setPlaceholderText("اختياري — يُحفظ في مخزن النظام الآمن")

            key_row = QHBoxLayout()
            key_row.setContentsMargins(0, 0, 0, 0)
            toggle_key_btn = QPushButton("إظهار")
            toggle_key_btn.setCheckable(True)
            toggle_key_btn.setCursor(Qt.PointingHandCursor)
            toggle_key_btn.toggled.connect(
                lambda checked: (
                    self.ai_key_input.setEchoMode(QLineEdit.Normal if checked else QLineEdit.Password),
                    toggle_key_btn.setText("إخفاء" if checked else "إظهار"),
                )
            )
            key_row.addWidget(self.ai_key_input, 1)
            key_row.addWidget(toggle_key_btn)
            key_wrap = QWidget()
            key_wrap.setLayout(key_row)

            self.ai_timeout_spin = QSpinBox()
            self.ai_timeout_spin.setMaximumWidth(180)
            self.ai_timeout_spin.setRange(5, 120)
            self.ai_timeout_spin.setSuffix(" ث")
            self.ai_timeout_spin.setValue(int(self.config.get("ai_timeout", 25)))

            ai_outer.addWidget(self.ai_enabled_check)
            ai_form.addRow("API endpoint:", self.ai_url_input)
            ai_form.addRow("Model:", self.ai_model_input)
            ai_form.addRow("API key:", key_wrap)
            ai_form.addRow("مهلة الاتصال:", self.ai_timeout_spin)
            ai_outer.addLayout(ai_form)
            layout.addWidget(ai_group)

            actions_row = QHBoxLayout()
            save_btn = QPushButton("حفظ الإعدادات")
            save_btn.setObjectName("PrimaryButton")
            save_btn.setCursor(Qt.PointingHandCursor)
            save_btn.clicked.connect(self.save_settings)
            open_dir_btn = QPushButton("فتح مجلد البيانات")
            open_dir_btn.setCursor(Qt.PointingHandCursor)
            open_dir_btn.clicked.connect(self.open_app_dir)
            refresh_drives_btn = QPushButton("تحديث الأقراص")
            refresh_drives_btn.setCursor(Qt.PointingHandCursor)
            refresh_drives_btn.clicked.connect(lambda: (self.refresh_drives_cache(), self.refresh_stats()))
            actions_row.addWidget(save_btn)
            actions_row.addWidget(open_dir_btn)
            actions_row.addWidget(refresh_drives_btn)
            actions_row.addStretch()
            layout.addLayout(actions_row)
            layout.addStretch()

            scroll.setWidget(container)
            return scroll

        def setup_shortcuts(self):
            QShortcut(QKeySequence("Ctrl+M"), self, activated=self.toggle_listening)
            QShortcut(QKeySequence("Ctrl+K"), self, activated=self._focus_command_input)
            QShortcut(QKeySequence("Ctrl+F"), self, activated=self._focus_search_input)
            QShortcut(QKeySequence("Escape"), self, activated=self.on_escape)
            for idx, key in enumerate(("home", "commands", "search", "history", "settings"), start=1):
                QShortcut(
                    QKeySequence(f"Ctrl+{idx}"),
                    self,
                    activated=lambda k=key: self.show_page(k),
                )

        def _focus_command_input(self):
            self.show_page("home")
            self.command_input.setFocus()

        def _focus_search_input(self):
            self.show_page("search")
            self.search_input.setFocus()

        def apply_style(self):
            self.setStyleSheet("""
                QMainWindow, #CentralWidget, QDialog {
                    background: #0B0E17;
                    color: #EBF0FA;
                    font-family: 'Segoe UI', 'Cairo', 'Tajawal', 'DejaVu Sans', sans-serif;
                    font-size: 10pt;
                }
                QLabel, QCheckBox {
                    background: transparent;
                    color: #EBF0FA;
                }
                QScrollArea, QScrollArea > QWidget > QWidget, QStackedWidget, QStackedWidget > QWidget {
                    background: transparent;
                }
                #Sidebar {
                    background: #101522;
                    border-left: 1px solid #1E273E;
                }
                #BrandLogo {
                    background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #7C5CFF, stop:1 #4F8CFF);
                    color: #FFFFFF;
                    border-radius: 11px;
                    font-size: 16pt;
                    font-weight: 800;
                }
                #Brand {
                    color: #F4F6FF;
                    font-size: 16pt;
                    font-weight: 800;
                    letter-spacing: 1px;
                }
                #SectionLabel {
                    color: #6B7898;
                    font-size: 8.5pt;
                    font-weight: 700;
                    padding: 4px 10px 4px 10px;
                }
                #SectionCardTitle {
                    color: #C4B5FD;
                    font-size: 12pt;
                    font-weight: 700;
                }
                #PageTitle {
                    font-size: 21pt;
                    font-weight: 800;
                    color: #F8FAFF;
                }
                #Muted { color: #94A2C2; }
                #MutedSmall { color: #7C8AA8; font-size: 8.8pt; }
                #Card, #StatCard {
                    background: #131A2B;
                    border: 1px solid #222C46;
                    border-radius: 14px;
                }
                #CardTitle { font-size: 12.5pt; font-weight: 700; color: #F4F6FF; }
                #StatValue { font-size: 21pt; font-weight: 800; color: #F8FAFF; }
                #StatusCard {
                    background: #0D121F;
                    border: 1px solid #1E273E;
                    border-radius: 12px;
                }
                #MicIdle { color: #34D399; font-weight: 700; font-size: 9.5pt; }
                #MicListening { color: #22D3EE; font-weight: 700; font-size: 9.5pt; }
                #MicBusy { color: #FBBF24; font-weight: 700; font-size: 9.5pt; }
                #BadgePill {
                    background: #1A2238;
                    border: 1px solid #2C3A5B;
                    color: #C4CEEC;
                    border-radius: 11px;
                    padding: 5px 12px;
                    font-size: 8.8pt;
                    font-weight: 700;
                }
                #ErrorLabel {
                    background: #2C151E;
                    border: 1px solid #6E2B3E;
                    color: #FCA5A5;
                    border-radius: 8px;
                    padding: 8px 12px;
                }
                QPushButton {
                    background: #1C253B;
                    border: 1px solid #2E3B5B;
                    border-radius: 9px;
                    padding: 8px 14px;
                    color: #EDF1FC;
                    font-weight: 600;
                }
                QPushButton:hover { background: #26324E; border-color: #41527A; }
                QPushButton:disabled { color: #64708C; background: #141A29; border-color: #20293F; }
                #PrimaryButton {
                    background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #7C5CFF, stop:1 #5A7BFF);
                    border: 1px solid #9681FF;
                    color: #FFFFFF;
                    font-weight: 700;
                }
                #PrimaryButton:hover {
                    background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #8D72FF, stop:1 #6E8BFF);
                }
                #SecondaryButton { background: #182136; border-color: #303F63; }
                #GhostButton {
                    background: transparent;
                    border: 1px solid #24304C;
                    color: #9AA8C7;
                    padding: 5px 12px;
                    font-size: 9pt;
                }
                #GhostButton:hover { background: #1B243B; color: #EDF1FC; }
                #ChipButton {
                    background: #141C30;
                    border: 1px solid #263352;
                    border-radius: 15px;
                    padding: 6px 14px;
                    font-size: 9.2pt;
                    color: #D2DBF3;
                }
                #ChipButton:hover { background: #1F2A46; border-color: #7C5CFF; color: #FFFFFF; }
                #DangerButton {
                    background: #271620;
                    border: 1px solid #592638;
                    color: #FDA4AF;
                }
                #DangerButton:hover { background: #361C2B; border-color: #88324F; }
                #NavButton {
                    text-align: right;
                    padding: 11px 14px;
                    background: transparent;
                    border: 0;
                    border-right: 3px solid transparent;
                    border-radius: 10px;
                    color: #A2B0CF;
                    font-weight: 600;
                }
                #NavButton:hover { background: #182035; color: #F4F6FF; }
                #NavButton[active="true"] {
                    background: #1E2744;
                    color: #FFFFFF;
                    border-right: 3px solid #8B75FF;
                    font-weight: 700;
                }
                QLineEdit, QTextEdit, QListWidget, QTableWidget, QComboBox, QSpinBox {
                    background: #0D1220;
                    border: 1px solid #26314D;
                    border-radius: 9px;
                    padding: 8px 11px;
                    color: #EDF1FC;
                    selection-background-color: #7057D9;
                    alternate-background-color: #111829;
                }
                QLineEdit:focus, QComboBox:focus, QSpinBox:focus {
                    border: 1px solid #8B75FF;
                }
                QComboBox QAbstractItemView {
                    background: #131A2B;
                    border: 1px solid #2C3A5B;
                    color: #EDF1FC;
                    selection-background-color: #5B4CC4;
                }
                #ChatBox {
                    background: #0C111E;
                    border: 1px solid #1E2740;
                    border-radius: 12px;
                    padding: 10px;
                }
                #CommandInput {
                    padding: 10px 14px;
                    border-radius: 10px;
                    font-size: 10.5pt;
                }
                QTableWidget {
                    gridline-color: transparent;
                    outline: 0;
                }
                QTableWidget::item {
                    padding: 8px 10px;
                    border-bottom: 1px solid #1C253B;
                }
                QTableWidget::item:selected, QListWidget::item:selected {
                    background: #2C275A;
                    color: #FFFFFF;
                }
                QListWidget::item { padding: 7px 10px; border-radius: 6px; }
                QHeaderView { background: #192136; }
                QHeaderView::section {
                    background: #192136;
                    color: #C7D1EC;
                    padding: 10px;
                    border: 0;
                    border-bottom: 1px solid #2A3656;
                    font-weight: 700;
                }
                QCheckBox { spacing: 9px; color: #D7DFF5; }
                QCheckBox::indicator {
                    width: 16px;
                    height: 16px;
                    border-radius: 5px;
                    border: 1px solid #35456B;
                    background: #0D1220;
                }
                QCheckBox::indicator:hover { border-color: #8B75FF; }
                QCheckBox::indicator:checked {
                    background: #F4F3FF;
                    border: 4px solid #7C5CFF;
                }
                QProgressBar {
                    background: #182136;
                    border: 0;
                    border-radius: 2px;
                }
                QProgressBar::chunk {
                    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #7C5CFF, stop:1 #22D3EE);
                    border-radius: 2px;
                }
                QStatusBar {
                    background: #0F1422;
                    color: #9DAAC8;
                    border-top: 1px solid #1C253B;
                    padding: 2px 10px;
                }
                QScrollBar:vertical {
                    background: transparent;
                    width: 8px;
                    margin: 2px;
                }
                QScrollBar::handle:vertical {
                    background: #2A3552;
                    border-radius: 4px;
                    min-height: 24px;
                }
                QScrollBar::handle:vertical:hover { background: #3D4D75; }
                QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }
                QScrollBar:horizontal {
                    background: transparent;
                    height: 8px;
                    margin: 2px;
                }
                QScrollBar::handle:horizontal {
                    background: #2A3552;
                    border-radius: 4px;
                    min-width: 24px;
                }
                QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal { width: 0; }
            """)

        # -------------------- التنقل والحالة --------------------
        def show_page(self, key: str):
            index, title, subtitle = self.page_map[key]
            self.pages.setCurrentIndex(index)
            self.page_title.setText(title)
            self.page_subtitle.setText(subtitle)
            for nav_key, btn in self.nav_buttons.items():
                is_active = nav_key == key
                btn.setProperty("active", is_active)
                btn.style().unpolish(btn)
                btn.style().polish(btn)
            if key == "commands":
                self.refresh_commands()
            elif key == "history":
                self.refresh_history()
            elif key == "search":
                self.update_search_roots_label()
            elif key == "settings":
                self.ensure_api_key_loaded()

        def _set_mic_idle(self):
            if getattr(self, "listen_loop", None) is not None and self.listen_loop.running:
                self._set_mic_visual("busy", "●  أستمع باستمرار")
            else:
                self._set_mic_visual("idle", "●  جاهزة للاستماع")

        def _set_mic_visual(self, mode: str, text: str):
            self.mic_state.setText(text)
            obj_name = {"idle": "MicIdle", "listening": "MicListening", "busy": "MicBusy"}[mode]
            self.mic_state.setObjectName(obj_name)
            self.mic_state.style().unpolish(self.mic_state)
            self.mic_state.style().polish(self.mic_state)

            is_listening = mode == "listening"
            looping = bool(getattr(self, "listen_loop", None) and self.listen_loop.running)
            self.header_mic.setEnabled(not is_listening or looping)
            self.listen_button.setEnabled(not is_listening or looping)
            self.header_mic.setText("●  جارٍ الاستماع..." if is_listening else "🎙  تحدث معي")
            if is_listening:
                self.pulse_timer.start()
            else:
                self.pulse_timer.stop()

        def _tick_mic_pulse(self):
            self._mic_pulse_state = not self._mic_pulse_state
            dot = "◉" if self._mic_pulse_state else "●"
            self.mic_state.setText(f"{dot}  يستمع الآن...")

        def refresh_drives_cache(self):
            self._cached_drives = detect_available_drives()

        def refresh_stats(self):
            self.stat_commands.setText(str(len(self.commands)))
            self.stat_history.setText(str(len(self.history)))
            self.stat_drives.setText(str(len(self._cached_drives)))
            ai_on = bool(self.config.get("ai_enabled", False))
            self.stat_mode.setText("AI + محلي" if ai_on else "محلي")
            self.ai_badge.setText("✦ AI مفعّل" if ai_on else "● الوضع المحلي")
            self.update_search_roots_label()

        def update_search_roots_label(self):
            if not hasattr(self, "search_roots_label"):
                return
            roots = self.config.get("search_roots", [])
            if not roots:
                self.search_roots_label.setText("لا توجد مسارات بحث محددة")
            elif len(roots) <= 2:
                joined = " ، ".join(f"\u2066{r}\u2069" for r in roots)
                self.search_roots_label.setText("المسارات: " + joined)
            else:
                self.search_roots_label.setText(f"المسارات: {len(roots)} مجلدات/أقراص")

        # -------------------- المحادثة والسجل --------------------
        def add_welcome_message(self):
            self.add_chat(
                self.assistant_name,
                "أهلًا بك! جرّب أن تقول أو تكتب: «افتح يوتيوب»، «افتح القرص D»، "
                "«ابحث عن ملف التقرير»، أو أضف أوامرك الخاصة من صفحة الأوامر المحفوظة.",
            )

        def reset_chat(self):
            self.chat.clear()
            self.add_welcome_message()

        def add_chat(self, who: str, message: str):
            safe = html.escape(str(message)).replace("\n", "<br>")
            stamp = datetime.now().strftime("%H:%M")
            if who == "أنت":
                block = (
                    f'<table width="100%" cellspacing="0" cellpadding="0" style="margin:6px 0;">'
                    f'<tr><td width="22%"></td>'
                    f'<td width="77%" bgcolor="#231E49" style="padding:10px 14px;">'
                    f'<span style="color:#C4B5FD; font-size:8.5pt; font-weight:bold;">أنت • \u2066{stamp}\u2069</span><br>'
                    f'<span style="color:#F5F7FF;">{safe}</span>'
                    f'</td><td width="1%" bgcolor="#8B75FF"></td></tr></table>'
                )
            elif who == "النظام":
                block = (
                    f'<table width="100%" cellspacing="0" cellpadding="0" style="margin:4px 0;">'
                    f'<tr><td width="1%" bgcolor="#F59E0B"></td>'
                    f'<td bgcolor="#1A2033" style="padding:7px 12px;">'
                    f'<span style="color:#FBBF24; font-size:8.5pt; font-weight:bold;">⚙ النظام • \u2066{stamp}\u2069: </span>'
                    f'<span style="color:#B6C2DE; font-size:9.3pt;">{safe}</span>'
                    f'</td></tr></table>'
                )
            else:
                block = (
                    f'<table width="100%" cellspacing="0" cellpadding="0" style="margin:6px 0;">'
                    f'<tr><td width="22%"></td>'
                    f'<td width="77%" bgcolor="#151D31" style="padding:10px 14px;">'
                    f'<span style="color:#38BDF8; font-size:8.5pt; font-weight:bold;">✦ {html.escape(who)} • \u2066{stamp}\u2069</span><br>'
                    f'<span style="color:#EBF0FA;">{safe}</span>'
                    f'</td><td width="1%" bgcolor="#38BDF8"></td></tr></table>'
                )
            self.chat.append(block)
            bar = self.chat.verticalScrollBar()
            bar.setValue(bar.maximum())

        def flush_speech_warnings(self):
            for warning in self.speaker.pop_warnings():
                self.add_chat("النظام", warning)
                self.log("تنبيه الصوت", warning)

        def reply(self, message: str):
            self.add_chat(self.assistant_name, message)
            speak = bool(self.config.get("speak_replies", True))
            will_speak = speak and self.speaker.will_speak()
            looping = getattr(self, "listen_loop", None) is not None and self.listen_loop.running
            if looping and will_speak:
                # المايك مقفول طوال النطق: ننتظر إشارة انتهاء النطق لا مؤقتًا ثابتًا
                self.listen_loop.note_speaking(True)
            if speak:
                self.speaker.say(message)
            if looping and not will_speak:
                self.listen_loop.note_speaking(False)
            self.set_status(message)

        def log(self, command: str, result: str):
            entry = {
                "time": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                "command": command,
                "result": result,
            }
            self.history.insert(0, entry)
            self.history = self.history[:500]
            write_json(HISTORY_PATH, self.history)
            if hasattr(self, "history_table") and not norm(self.history_filter.text()):
                self.history_table.insertRow(0)
                time_item = QTableWidgetItem(f"\u2066{entry['time']}\u2069")
                time_item.setTextAlignment(Qt.AlignLeft | Qt.AlignVCenter)
                self.history_table.setItem(0, 0, time_item)
                self.history_table.setItem(0, 1, QTableWidgetItem(str(entry["command"])))
                self.history_table.setItem(0, 2, QTableWidgetItem(str(entry["result"])))
                while self.history_table.rowCount() > 500:
                    self.history_table.removeRow(self.history_table.rowCount() - 1)
                self.history_count.setText(f"{len(self.history)} عملية")
            else:
                self.refresh_history()
            self.refresh_stats()

        def refresh_history(self):
            if not hasattr(self, "history_table"):
                return
            query = norm(self.history_filter.text()) if hasattr(self, "history_filter") else ""
            self.history_table.setUpdatesEnabled(False)
            try:
                self.history_table.setRowCount(0)
                shown = 0
                # أحدث HISTORY_TABLE_LIMIT عملية فقط: الجدول لا يكبر بلا حدود
                entries = self.history[-HISTORY_TABLE_LIMIT:]
                for entry in entries:
                    cmd = str(entry.get("command", ""))
                    res = str(entry.get("result", ""))
                    if query and query not in norm(cmd) and query not in norm(res):
                        continue
                    row = self.history_table.rowCount()
                    self.history_table.insertRow(row)
                    time_item = QTableWidgetItem(f"\u2066{entry.get('time', '')}\u2069")
                    time_item.setTextAlignment(Qt.AlignLeft | Qt.AlignVCenter)
                    self.history_table.setItem(row, 0, time_item)
                    self.history_table.setItem(row, 1, QTableWidgetItem(cmd))
                    self.history_table.setItem(row, 2, QTableWidgetItem(res))
                    shown += 1
                if len(self.history) > len(entries):
                    self.history_count.setText(
                        f"{shown} عملية (أحدث {len(entries)} من {len(self.history)})"
                    )
                else:
                    self.history_count.setText(f"{shown} عملية")
            finally:
                self.history_table.setUpdatesEnabled(True)

        def clear_history(self):
            if not self.history:
                return
            answer = QMessageBox.question(self, "تأكيد", "هل تريد مسح سجل النشاط بالكامل؟")
            if answer == QMessageBox.Yes:
                self.history = []
                write_json(HISTORY_PATH, self.history)
                self.refresh_history()
                self.refresh_stats()

        # -------------------- إدارة الأوامر --------------------
        def refresh_commands(self):
            if not hasattr(self, "commands_table"):
                return
            query = norm(self.command_filter.text()) if hasattr(self, "command_filter") else ""
            self.commands_table.setUpdatesEnabled(False)
            try:
                self.commands_table.setRowCount(0)
                shown = 0
                for phrase, item in sorted(self.commands.items()):
                    target = str(item.get("target", ""))
                    if query and query not in norm(phrase) and query not in norm(target):
                        continue
                    row = self.commands_table.rowCount()
                    self.commands_table.insertRow(row)
                    kind_key = str(item.get("type", ""))
                    phrase_item = QTableWidgetItem(phrase)
                    type_item = QTableWidgetItem(TYPE_LABELS.get(kind_key, kind_key))
                    target_item = QTableWidgetItem(f"\u2066{target}\u2069")
                    target_item.setTextAlignment(Qt.AlignLeft | Qt.AlignVCenter)
                    self.commands_table.setItem(row, 0, phrase_item)
                    self.commands_table.setItem(row, 1, type_item)
                    self.commands_table.setItem(row, 2, target_item)
                    shown += 1
                self.commands_count.setText(f"{shown} أمر")
            finally:
                self.commands_table.setUpdatesEnabled(True)
            self.refresh_stats()

        def selected_command_phrase(self) -> Optional[str]:
            row = self.commands_table.currentRow()
            if row < 0:
                return None
            item = self.commands_table.item(row, 0)
            return item.text() if item else None

        def save_command(self, dialog: AddCommandDialog, old_phrase: Optional[str] = None):
            phrase, kind, target = dialog.data()
            if phrase != old_phrase and phrase in self.commands:
                answer = QMessageBox.question(
                    self, "أمر موجود", f"هل تريد استبدال الأمر: {phrase}؟"
                )
                if answer != QMessageBox.Yes:
                    return
            if old_phrase is not None:
                self.commands.pop(old_phrase, None)
            self.commands[phrase] = {"type": kind, "target": target}
            write_json(COMMANDS_PATH, self.commands)
            self.refresh_commands()
            self.reply(f"تم حفظ الأمر: {phrase}")

        def add_command(self, initial=""):
            initial = initial if isinstance(initial, str) else ""
            dialog = AddCommandDialog(self, initial_phrase=initial)
            if dialog.exec() == QDialog.Accepted:
                self.save_command(dialog)

        def edit_command(self):
            phrase = self.selected_command_phrase()
            if not phrase:
                QMessageBox.information(self, "اختيار أمر", "اختر أمرًا من الجدول أولًا.")
                return
            item = self.commands[phrase]
            dialog = AddCommandDialog(
                self,
                initial_phrase=phrase,
                kind=item.get("type", "url"),
                target=item.get("target", ""),
                editing=True,
            )
            if dialog.exec() == QDialog.Accepted:
                self.save_command(dialog, phrase)

        def run_selected_command(self):
            phrase = self.selected_command_phrase()
            if not phrase:
                QMessageBox.information(self, "اختيار أمر", "اختر أمرًا من الجدول أولًا.")
                return
            item = self.commands.get(phrase, {})
            self.open_and_report(item.get("type", ""), item.get("target", ""), phrase)

        def delete_command(self):
            phrase = self.selected_command_phrase()
            if not phrase:
                return
            answer = QMessageBox.question(self, "تأكيد الحذف", f"هل تريد حذف الأمر: {phrase}؟")
            if answer == QMessageBox.Yes:
                self.commands.pop(phrase, None)
                write_json(COMMANDS_PATH, self.commands)
                self.refresh_commands()

        # -------------------- الاستماع الصوتي --------------------
        def toggle_listening(self):
            """Ctrl+M أو زر الاستماع: يبدأ الوضع المستمر أو يوقفه."""
            if self.listen_loop.running:
                self.stop_continuous_listening(user=True)
            elif self.config.get("continuous_mode", False):
                self.start_continuous_listening()
            else:
                self.start_listening()

        def start_continuous_listening(self):
            self.continuous_mode = True
            try:
                self.listen_loop.cooldown = max(
                    0.0, float(self.config.get("continuous_cooldown", 0.8) or 0.0)
                )
            except (TypeError, ValueError):
                self.listen_loop.cooldown = 0.8
            self.listen_loop.start()

        def stop_continuous_listening(self, user: bool = True):
            self.listen_loop.stop()
            worker = self.listen_worker
            if worker is not None and worker.isRunning():
                worker.requestInterruption()
            self.continuous_mode = False
            self._set_mic_idle()
            self.listen_button.setText("🎙 استماع")
            if user:
                self.set_status(
                    "تم إيقاف الاستماع المستمر. اضغط Ctrl+M للبدء من جديد.", 6000
                )

        def on_loop_state(self, state: str):
            if state == "running":
                self._set_mic_visual("busy", "●  أستمع باستمرار")
                self.listen_button.setText("■ إيقاف")
                self.set_status(
                    "الاستماع المستمر شغّال — اضغط إيقاف أو Esc للتوقف.", 6000
                )
            else:
                self._set_mic_idle()
                self.listen_button.setText("🎙 استماع")

        def on_loop_gave_up(self, message: str):
            self.continuous_mode = False
            self._set_mic_idle()
            self.listen_button.setText("🎙 استماع")
            self.add_chat("النظام", message)
            self.set_status(message, 9000)

        def apply_assistant_name(self, name: str) -> str:
            """اسم واحد لكل مكان: العنوان، الرئيسية، الشريط الجانبي، المحادثة، كلمة التنبيه."""
            self.assistant_name = sanitize_assistant_name(name)
            self.config["assistant_name"] = self.assistant_name
            apply_assistant_fillers(self.assistant_name)
            self.setWindowTitle(f"{self.assistant_name} • Noni AI Desktop {APP_VERSION}")
            home = self.page_map.get("home", (0, "", ""))
            self.page_map["home"] = (home[0], f"مرحبًا، أنا {self.assistant_name}", home[2])
            if self.pages.currentIndex() == home[0]:
                self.page_title.setText(f"مرحبًا، أنا {self.assistant_name}")
            if hasattr(self, "brand_label"):
                self.brand_label.setText(self.assistant_name)
            if hasattr(self, "speak_check"):
                self.speak_check.setText(f"{self.assistant_name} تتحدث بالردود صوتيًا")
            if hasattr(self, "assistant_name_input"):
                self.assistant_name_input.setText(self.assistant_name)
            return self.assistant_name

        def wake_word(self) -> str:
            return wake_word_for(self.assistant_name)

        def on_speech_finished(self):
            if self.listen_loop.running and self.listen_loop.speaking:
                self.listen_loop.note_speaking(False)

        def on_escape(self):
            if self.listen_loop.running:
                self.stop_continuous_listening(user=True)
                return
            self.cancel_search()

        def start_listening(self):
            if self.listen_worker and self.listen_worker.isRunning():
                return
            self.listen_worker = ListenWorker(
                self.config.get("language", "ar-EG"),
                self.config.get("speech_timeout", 6),
                self.config.get("phrase_time_limit", 10),
            )
            self.listen_worker.status.connect(self.on_listen_status)
            self.listen_worker.heard.connect(self.on_heard)
            self.listen_worker.failed.connect(self.on_listen_failed)
            if self.listen_loop.running:
                self._set_mic_visual("listening", "●  أستمع باستمرار...")
            else:
                self._set_mic_visual("listening", "●  يستمع الآن...")
            self.listen_worker.start()

        def on_listen_status(self, message: str):
            self.set_status(message)

        def on_heard(self, text: str):
            self._set_mic_idle()
            self.add_chat("أنت", text)
            if self.listen_loop.running:
                self.listen_loop.note_heard()
            self.process_command(text)
            if (
                self.listen_loop.running
                and not self.listen_loop.speaking
                and not self.listen_loop.waiting
            ):
                # أمر لم يُنتج نطقًا: نكمل الحلقة بعد الفاصل بدل أن تتوقف
                self.listen_loop.note_soft_failure()

        def on_listen_failed(self, message: str):
            self._set_mic_idle()
            self.set_status(message, 7000)
            if not self.listen_loop.running:
                self.add_chat("النظام", message)
                return
            # في الوضع المستمر: شريط الحالة فقط، بدون تكرار في المحادثة ولا في السجل
            if is_soft_listen_failure(message):
                self.listen_loop.note_soft_failure()
            else:
                self.listen_loop.note_failure(message)

        # -------------------- تنفيذ الأوامر --------------------
        def _run_quick_command(self, command: str):
            self.add_chat("أنت", command)
            self.process_command(command)

        def submit_text_command(self):
            text = self.command_input.text().strip()
            if not text:
                return
            self.command_input.clear()
            self.add_chat("أنت", text)
            self.process_command(text)

        def open_target(self, kind: str, target: str) -> tuple[bool, str]:
            try:
                if kind == "url":
                    if not is_safe_web_url(target):
                        return False, "الرابط غير صالح أو غير آمن."
                    webbrowser.open(target)
                elif kind in {"folder", "file"}:
                    path = Path(os.path.expandvars(target)).expanduser()
                    if not path.exists():
                        return False, "المسار غير موجود."
                    if self.config.get("confirm_before_open", True):
                        answer = QMessageBox.question(
                            self, "تأكيد الفتح", f"هل تريد فتح هذا المسار؟\n{path}"
                        )
                        if answer != QMessageBox.Yes:
                            return False, "تم إلغاء العملية."
                    open_path_in_os(path)
                elif kind == "app":
                    if os.path.isabs(target) and not Path(target).exists():
                        return False, "ملف البرنامج غير موجود."
                    command = [target]
                    if not os.path.isabs(target) and os.name != "nt":
                        resolved = shutil.which(target)
                        if resolved:
                            command = [resolved]
                        elif Path(target).exists():
                            # ملف موجود لكن غير تنفيذي: افتحه بالبرنامج الافتراضي
                            open_path_in_os(Path(target))
                            return True, "تم تنفيذ الأمر."
                        else:
                            return False, f"البرنامج «{target}» غير موجود على هذا الجهاز."
                    elif os.name != "nt" and not os.access(target, os.X_OK):
                        open_path_in_os(Path(target))
                        return True, "تم تنفيذ الأمر."
                    try:
                        subprocess.Popen(command, shell=False)
                    except FileNotFoundError:
                        return False, f"البرنامج «{target}» غير موجود على هذا الجهاز."
                else:
                    return False, "نوع الأمر غير مدعوم."
                return True, "تم تنفيذ الأمر."
            except Exception as exc:
                return False, f"تعذر التنفيذ: {exc}"

        def open_drive(self, letter: str):
            letter = letter.upper().replace(":", "")
            if not re.fullmatch(r"[A-Z]", letter):
                self.reply("اسم القرص غير صحيح.")
                return
            found = find_drive_path(letter)
            if not found:
                self.reply(f"القرص {letter} غير موجود.")
                return
            path = Path(found)
            ok, message = self.open_target("folder", str(path))
            self.reply(message)
            self.log(f"فتح القرص {letter}", message)

        # -------------------- البحث السريع --------------------
        def launch_search(
            self,
            query: str,
            roots: list[str],
            folders_only: bool = False,
            play: bool = False,
            media_only: bool = False,
            from_voice: bool = False,
        ):
            if self.search_worker and self.search_worker.isRunning():
                self.search_worker.requestInterruption()
            self._search_scanned = 0
            worker = SearchWorker(
                query=query,
                roots=roots,
                excluded=self.config.get("excluded_dirs", DEFAULT_EXCLUDED_DIRS),
                limit=self.config.get("max_search_results", 100),
                folders_only=folders_only,
                media_only=play or media_only,
            )
            worker.play = play
            worker.from_voice = from_voice
            self.search_worker = worker
            self.workers.add(worker)
            worker.status.connect(self.set_status)
            worker.batch_found.connect(self.on_search_batch)
            worker.done.connect(self.on_search_done)
            worker.finished.connect(self.forget_finished_workers)

            self.search_button.setEnabled(False)
            self.cancel_search_button.setEnabled(True)
            self.search_progress.show()
            if not from_voice:
                self.current_results = []
                self.results_list.clear()
                self.search_count_label.setText("جارٍ البحث...")
            worker.start()

        def cancel_search(self):
            if self.search_worker and self.search_worker.isRunning():
                self.search_worker.requestInterruption()
                self.set_status("تم إرسال طلب إلغاء البحث...", 3000)

        def forget_finished_workers(self):
            self.workers = {w for w in self.workers if not w.isFinished()}

        def start_search(self):
            query = self.search_input.text().strip()
            if not norm(query):
                return
            roots = self.config.get("search_roots", DEFAULT_SEARCH_ROOTS)
            self.launch_search(
                query=query,
                roots=roots,
                folders_only=self.folders_only.isChecked(),
                media_only=self.media_only.isChecked(),
                from_voice=False,
            )

        def on_search_batch(self, worker: SearchWorker, items: list[str], scanned: int):
            if worker is not self.search_worker:
                return
            self._search_scanned = scanned
            if not worker.from_voice and items:
                self.current_results.extend(items)
                flt = norm(self.result_filter.text())
                for path_str in items:
                    if not flt or flt in norm(path_str):
                        self.results_list.addItem(path_str)
                self.search_count_label.setText(f"{len(self.current_results)} نتيجة")
            self.set_status(
                f"أبحث عن «{worker.query_text}» — فُحص {scanned:,} عنصرًا..."
            )

        def on_search_done(self, worker: SearchWorker, results: list[str], cancelled: bool):
            if worker is not self.search_worker:
                return
            self.search_button.setEnabled(True)
            self.cancel_search_button.setEnabled(False)
            self.search_progress.hide()

            if cancelled:
                self.set_status(
                    f"تم إلغاء البحث ({len(results)} نتيجة حتى التوقف).", 6000
                )
                return

            if worker.from_voice:
                self.handle_voice_search_results(results, worker.query_text, worker.play)
            else:
                self.show_search_results(results)

        def show_search_results(self, results: list[str]):
            self.current_results = list(results)
            self.apply_results_filter()
            self.set_status(
                f"انتهى البحث: {len(results)} نتيجة (فُحص {self._search_scanned:,} عنصرًا).",
                7000,
            )
            if not results:
                self.reply("لم أجد نتائج مطابقة.")

        def apply_results_filter(self):
            flt = norm(self.result_filter.text())
            self.results_list.clear()
            filtered = [p for p in self.current_results if not flt or flt in norm(p)]
            self.results_list.addItems(filtered)
            if flt and len(filtered) != len(self.current_results):
                self.search_count_label.setText(f"{len(filtered)} / {len(self.current_results)}")
            else:
                self.search_count_label.setText(f"{len(self.current_results)} نتيجة")

        def open_selected_result(self, play: bool = False):
            selected = self.results_list.currentItem()
            if not selected:
                return
            path = Path(selected.text())
            if play and path.suffix.lower() not in MEDIA_EXTENSIONS:
                self.reply("الملف المحدد ليس ملف فيديو أو صوت معروفًا.")
                return
            ok, message = self.open_target("file" if path.is_file() else "folder", str(path))
            self.reply(message)
            self.log(f"فتح {path}", message)

        def open_containing_folder(self):
            selected = self.results_list.currentItem()
            if not selected:
                return
            path = Path(selected.text())
            folder = path if path.is_dir() else path.parent
            ok, message = self.open_target("folder", str(folder))
            self.reply(message)
            self.log(f"فتح مجلد {folder.name}", message)

        def search_and_open(self, query: str, folders_only: bool = False, play: bool = False):
            self.launch_search(
                query=query,
                roots=self.config.get("search_roots", DEFAULT_SEARCH_ROOTS),
                folders_only=folders_only,
                play=play,
                from_voice=True,
            )

        def handle_voice_search_results(self, results: list[str], query: str, play: bool):
            if not results:
                self.reply(f"لم أجد شيئًا باسم {query}.")
                self.log(query, "لا توجد نتائج")
                return
            if len(results) == 1:
                path = Path(results[0])
                if play and path.suffix.lower() not in MEDIA_EXTENSIONS:
                    self.reply("وجدت الملف لكنه ليس ملف فيديو أو صوت.")
                    return
                ok, message = self.open_target("file" if path.is_file() else "folder", str(path))
                self.reply(f"{message} ({path.name})")
                self.log(query, message)
                return
            self.show_page("search")
            self.current_results = list(results)
            self.result_filter.clear()
            self.apply_results_filter()
            self.reply(f"وجدت {len(results)} نتائج. اختر النتيجة المناسبة من قائمة البحث.")

        # -------------------- الذكاء الاصطناعي السحابي --------------------
        def ask_ai_to_parse(self, text: str):
            if self.ai_worker and self.ai_worker.isRunning():
                self.reply("أنا ما زلت أعالج الأمر السابق، انتظر لحظة.")
                return
            key = load_api_key(self.config)
            endpoint = self.config.get("ai_base_url", "").strip()
            model = self.config.get("ai_model", "").strip()
            if not key or not endpoint or not model:
                if self.pending_local:
                    self.run_action(*self.pending_local, text)
                    return
                self.reply(
                    "فعّل الذكاء الاصطناعي وأدخل عنوان الخدمة والموديل ومفتاح API من الإعدادات، "
                    "أو استخدم الأوامر المحلية."
                )
                return
            self.pending_ai_text = text
            self._set_mic_visual("busy", "●  يحلل الطلب...")
            self.set_status("أحلل طلبك بالذكاء الاصطناعي...")
            self.ai_worker = AIIntentWorker(
                text, endpoint, model, key, self.config.get("ai_timeout", 25)
            )
            self.ai_worker.finished_intent.connect(self.on_ai_intent)
            self.ai_worker.failed.connect(self.on_ai_failed)
            self.ai_worker.start()

        def on_ai_failed(self, error: str):
            self._set_mic_idle()
            original = self.pending_ai_text or ""
            self.set_status("تعذر الاتصال بخدمة الذكاء الاصطناعي.", 7000)
            self.add_chat("النظام", f"تعذر تحليل الأمر سحابيًا ({error[:120]}). سأحاول فهمه محليًا.")
            self.run_pending(original)

        def on_ai_intent(self, intent: dict):
            self._set_mic_idle()
            original = self.pending_ai_text or ""
            kind = intent.get("intent", "unknown")
            query = str(intent.get("query", "")).strip()
            if kind == "open_drive":
                drive = str(intent.get("drive", "")).strip().upper()
                if re.fullmatch(r"[A-Z]", drive):
                    self.open_drive(drive)
                    return
            if kind == "search_file" and query:
                self.reply(f"أبحث عن الملف: {query}")
                self.search_and_open(query)
                return
            if kind == "search_folder" and query:
                self.reply(f"أبحث عن المجلد: {query}")
                self.search_and_open(query, folders_only=True)
                return
            if kind == "play_media" and query:
                self.reply(f"أبحث عن الوسائط لتشغيل: {query}")
                self.search_and_open(query, play=True)
                return
            if kind == "open_url" and is_safe_web_url(query, require_https=True):
                ok, message = self.open_target("url", query)
                self.reply(message)
                self.log(original, message)
                return
            if kind == "open_app" and norm(query) in APP_ALIASES:
                self.run_action("app", APP_ALIASES[norm(query)], original)
                return
            if kind == "chat" and intent.get("reply"):
                self.reply(str(intent["reply"])[:1200])
                self.log(original, "محادثة")
                return
            self.run_pending(original)

        def run_pending(self, original: str):
            if self.pending_local:
                self.run_action(*self.pending_local, original)
            else:
                self.process_local_fallback(original)

        def open_and_report(self, kind: str, target: str, command: str):
            ok, message = self.open_target(kind, target)
            self.reply(message)
            self.log(command, message)

        def process_local_fallback(self, text: str):
            words = norm(text).split()
            for name, url in SITE_ALIASES.items():
                if name in words:
                    self.open_and_report("url", url, text)
                    return
            padded = f" {' '.join(words)} "
            for name, target in APP_ALIASES.items():
                if f" {name} " in padded:
                    self.open_and_report("app", target, text)
                    return
            wanted = command_key(text)
            scored = [
                (SequenceMatcher(None, wanted, command_key(p)).ratio(), p)
                for p in self.commands
            ]
            score, phrase = max(scored, default=(0.0, None))
            if score >= 0.80 and phrase:
                answer = QMessageBox.question(self, "تأكيد الأمر", f"هل تقصد: {phrase}؟")
                if answer == QMessageBox.Yes:
                    self.run_action("saved", phrase, text)
                    return
            self.reply("لم أتعرف على الطلب. جرّب صياغة أبسط، أو أضف العبارة إلى الأوامر المحفوظة.")

        def run_action(self, action: str, value: str, text: str):
            if action == "exit":
                self.reply("إلى اللقاء.")
                self.close()
            elif action == "add":
                self.add_command()
            elif action == "saved":
                item = self.commands.get(value, {})
                self.open_and_report(item.get("type", ""), item.get("target", ""), text)
            elif action == "drive":
                self.open_drive(value)
            elif action in {"app", "url"}:
                self.open_and_report(action, value, text)
            elif not norm(value):
                self.reply("قل أو اكتب الاسم الذي تريده.")
            elif action == "play":
                self.reply(f"أبحث عن {value} لتشغيله...")
                self.search_and_open(value, play=True)
            else:
                self.reply(f"أبحث عن {value}...")
                self.search_and_open(value, folders_only=action.endswith("folder"))

        def process_command(self, text: str):
            action, value = parse_command(text, self.commands)
            if action == "none":
                return
            self.pending_local = None
            use_ai = self.config.get("ai_enabled", False)
            if use_ai and action in {"open", "unknown"}:
                if self.ai_worker and self.ai_worker.isRunning():
                    self.reply("أنا ما زلت أعالج الأمر السابق، انتظر لحظة.")
                    return
                if action == "open":
                    self.pending_local = (action, value)
                self.ask_ai_to_parse(text)
            elif action == "unknown":
                self.process_local_fallback(text)
            else:
                self.run_action(action, value, text)

        # -------------------- الإعدادات --------------------
        def add_search_root(self):
            path = QFileDialog.getExistingDirectory(self, "اختر مسار البحث")
            if path:
                existing = [
                    self.roots_list.item(i).text().strip("\u2066\u2069")
                    for i in range(self.roots_list.count())
                ]
                if path not in existing:
                    self.roots_list.addItem(f"\u2066{path}\u2069")

        def open_app_dir(self):
            ok, msg = self.open_target("folder", str(APP_DIR))
            if not ok:
                self.reply(msg)

        def save_settings(self):
            endpoint = self.ai_url_input.text().strip()
            if self.ai_enabled_check.isChecked() and not is_safe_ai_endpoint(endpoint):
                QMessageBox.warning(
                    self,
                    "عنوان غير آمن",
                    "يجب أن يبدأ عنوان خدمة الذكاء الاصطناعي بـ https:// أو http://localhost.",
                )
                return

            if hasattr(self, "assistant_name_input"):
                self.apply_assistant_name(self.assistant_name_input.text())
            self.config["language"] = self.language_combo.currentData()
            self.config["speak_replies"] = self.speak_check.isChecked()
            self.config["confirm_before_open"] = self.confirm_check.isChecked()
            self.config["speech_rate"] = self.speech_rate_spin.value()
            self.config["tts_engine"] = normalize_tts_engine(self.tts_engine_combo.currentData())
            self.config["tts_voice"] = self.tts_voice_combo.currentText().strip() or EDGE_DEFAULT_VOICE
            self.config["speech_timeout"] = self.speech_timeout_spin.value()
            self.config["phrase_time_limit"] = self.phrase_limit_spin.value()
            self.config["continuous_mode"] = self.continuous_check.isChecked()
            self.config["continuous_cooldown"] = max(0.0, self.cooldown_spin.value() / 1000.0)
            self.config["max_search_results"] = self.max_results_spin.value()
            self.config["excluded_dirs"] = [
                part.strip()
                for part in self.excluded_input.text().split(",")
                if part.strip()
            ]
            self.config["ai_enabled"] = self.ai_enabled_check.isChecked()
            self.config["ai_base_url"] = endpoint
            self.config["ai_model"] = self.ai_model_input.text().strip()
            self.config["ai_timeout"] = self.ai_timeout_spin.value()
            if not getattr(self, "_api_key_loaded", False):
                # لو المستخدم حفظ قبل ما الصفحة تحمّل المفتاح: نقرأه الآن بدل مسحه
                self.ensure_api_key_loaded()
            typed_key = self.ai_key_input.text().strip()
            secure = store_api_key(self.config, typed_key)
            if typed_key and not secure:
                self.ai_key_input.clear()
                self.ai_key_input.setPlaceholderText(KEYRING_MISSING_MESSAGE)
            self.config["search_roots"] = [
                self.roots_list.item(i).text().strip("\u2066\u2069")
                for i in range(self.roots_list.count())
            ]
            self.speaker.set_rate(self.config["speech_rate"])
            self.speaker.set_engine(self.config["tts_engine"])
            self.speaker.set_voice(self.config["tts_voice"])
            self.listen_loop.cooldown = self.config["continuous_cooldown"]
            if not self.config["continuous_mode"] and self.listen_loop.running:
                self.stop_continuous_listening(user=False)
            self.flush_speech_warnings()
            self.refresh_tts_cache_label()
            write_json(CONFIG_PATH, self.config)
            self.reply("تم حفظ الإعدادات بنجاح.")
            if typed_key and not secure:
                self.add_chat("النظام", KEYRING_MISSING_MESSAGE)
            elif typed_key and secure:
                self.add_chat("النظام", "تم حفظ مفتاح API في مخزن النظام الآمن.")
            self.refresh_stats()

        def closeEvent(self, event):
            self.pulse_timer.stop()
            self.listen_loop.stop()
            self.speaker.shutdown()
            for worker in list(self.workers):
                worker.requestInterruption()
            for worker in [*self.workers, self.listen_worker, self.ai_worker]:
                if worker and worker.isRunning() and not worker.wait(1200):
                    worker.terminate()
                    worker.wait(800)
            event.accept()


def main():
    if not QT_AVAILABLE:
        print("مكتبة PySide6 غير مثبتة. ثبّتها عبر: py -m pip install PySide6")
        sys.exit(1)
    if os.name != "nt":
        print("ملاحظة: تعمل النسخة على لينكس أيضًا. للنطق المحلي ثبّت espeak-ng، ولفتح الملفات ثبّت xdg-utils.")
    app = QApplication(sys.argv)
    app.setApplicationName(f"Noni AI Desktop {APP_VERSION}")
    app.setFont(QFont("Segoe UI", 10))
    mark_startup("app_ready")
    install_error_hooks()
    window = NoniWindow()
    window.show()
    app.processEvents()  # نرسم النافذة مرة واحدة قبل قياس زمن الظهور
    mark_startup("window_shown")
    # سطر الإقلاع يُكتب بعد الأعمال المؤجلة (run_deferred_startup)
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
