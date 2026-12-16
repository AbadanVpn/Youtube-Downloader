#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""YouTube Downloader dashboard (PySide6 + yt-dlp).

Bilingual (Persian RTL / English), dark & light themes, animated graphics,
pre-download preview, queue, scheduler, subtitles, music cover/metadata,
SponsorBlock, trim, playlist item picker, history and proxy/cookie settings.
"""

import json
import math
import os
import re
import shutil
import sys
import threading
import urllib.request
import uuid
from datetime import datetime, timedelta
from urllib.parse import parse_qs, urlparse

# --- Hide the console window on Windows and set a stable taskbar identity ---
APP_USER_MODEL_ID = "AbadanVpn.YouTubeDownloader.1"


def _set_windows_taskbar_identity():
    """Stable AppUserModelID so Windows groups the taskbar button and
    shows our window icon instead of a generic/blank one."""
    if not sys.platform.startswith("win"):
        return False
    try:
        import ctypes

        kernel32 = ctypes.WinDLL("kernel32")
        user32 = ctypes.WinDLL("user32")
        hwnd = kernel32.GetConsoleWindow()
        if hwnd:
            user32.ShowWindow(hwnd, 0)
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(
            APP_USER_MODEL_ID)
        return True
    except Exception:
        return False  # taskbar identity is cosmetic; never block startup


_set_windows_taskbar_identity()

from PySide6.QtCore import (
    QByteArray,
    QEasingCurve,
    QEvent,
    QPoint,
    QPointF,
    QPropertyAnimation,
    QRect,
    QRectF,
    QSettings,
    QSize,
    QStandardPaths,
    Qt,
    QTimer,
    QUrl,
    Signal,
    QObject,
)
from PySide6.QtGui import (
    QBrush,
    QColor,
    QDesktopServices,
    QFont,
    QFontDatabase,
    QFontMetrics,
    QFontMetricsF,
    QGuiApplication,
    QIcon,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
    QRadialGradient,
)
from PySide6.QtWidgets import (
    QApplication,
    QButtonGroup,
    QCheckBox,
    QComboBox,
    QDialog,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QLayout,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QSpacerItem,
    QSpinBox,
    QSystemTrayIcon,
    QTimeEdit,
    QVBoxLayout,
    QWidget,
)

try:
    from PySide6.QtSvg import QSvgRenderer
except ImportError:  # pragma: no cover - QtSvg ships with PySide6
    QSvgRenderer = None

try:
    from yt_dlp import YoutubeDL
    from yt_dlp.utils import DownloadCancelled
except ImportError:
    _app = QApplication(sys.argv)
    QMessageBox.critical(None, "Error", "Please install yt-dlp first:\npip install yt-dlp")
    sys.exit(1)

try:
    import icons
except ImportError:
    _app = QApplication(sys.argv)
    QMessageBox.critical(None, "Error", "Missing 'icons.py' file next to this script!")
    sys.exit(1)

MAX_CONCURRENT_DOWNLOADS = 3  # default; user can change 1-5 in Settings
HISTORY_CAP = 200
SETTINGS_ORG = "AbadanVpn"
SETTINGS_APP = "YoutubeDownloader"

# Legacy developer-machine location, kept only as a last-resort fallback.
LEGACY_FFMPEG_PATH = r"C:\ffmpeg\ffmpeg-master-latest-win64-gpl-shared\bin\ffmpeg.exe"

VIDEO_QUALITIES = ["480p", "720p", "1080p", "1440p", "2160p", "4320p"]
SUBTITLE_CHOICES = ["none", "fa", "en", "both"]
COOKIE_BROWSERS = ["", "chrome", "edge", "firefox", "brave", "opera"]
VIDEO_QUALITY_SUFFIX = {"1080p": " (HD)", "1440p": " (2K)", "2160p": " (4K)", "4320p": " (8K)"}
AUDIO_QUALITIES = ["128kbps", "192kbps", "320kbps"]

LANGUAGES = {
    "fa": {
        "title": "داشبورد هوشمند دانلود از یوتیوب",
        # Shortened (YouTube is already in the title) so the runtime
        # equal-width fit lands on balanced sizes: the two header
        # lines must end at exactly the same x, neither long nor short.
        "subtitle": "ویدئو و موزیک، صف، زمان‌بندی و دانلود همزمان",
        "auto": "هوشمند (Auto)",
        "auto_hint": "حالت هوشمند: نوع محتوا از روی لینک تشخیص داده می‌شود و بهترین کیفیت مناسب انتخاب خواهد شد.",
        "url_title": "آدرس ویدئو، موزیک یا پلی‌لیست یوتیوب",
        "path_title": "محل ذخیره فایل‌های خروجی",
        "change_path": "انتخاب مسیر",
        "structure_title": "نوع ساختار فایل خروجی",
        "video_mode": "ویدئو کامل (Video)",
        "audio_mode": "استخراج صدا (Audio MP3)",
        "audio_only": "فقط صدا",
        "quality_title": "انتخاب سطح کیفیت",
        "monitor_title": "مانیتورینگ وضعیت هسته دانلود",
        "ready": "آماده برای دانلود جدید",
        "speed": "سرعت: 0 KB/s",
        "download_btn": "شروع دانلود آنی",
        "stop_btn": "توقف دانلود",
        "pause_btn": "مکث",
        "resume_btn": "ادامه دانلود",
        "paused_msg": "دانلود مکث شده است؛ برای ادامه «ادامه دانلود» را بزنید.",
        "processing": "در حال پردازش فایل (ادغام/تبدیل با FFmpeg)...",
        "connecting": "اتصال به شبکه یوتیوب...",
        "success_title": "موفقیت",
        "success_msg": "دانلود با موفقیت به پایان رسید.",
        "batch_done": "{} دانلود با موفقیت انجام شد.",
        "batch_done_errors": "{} دانلود موفق و {} دانلود ناموفق بود.\n\nاولین خطا:\n{}",
        "error_title": "خطای سیستم",
        "url_empty": "لطفاً آدرس یوتیوب را وارد کنید!",
        "url_invalid": "آدرس واردشده معتبر نیست؛ لینک کامل یوتیوب را وارد کنید (با https://).",
        "duplicate_msg": "این لینک قبلاً در صف یا در حال دانلود است.",
        "path_error": "مسیر ذخیره‌سازی قابل استفاده نیست:\n{}",
        "ffmpeg_missing": "FFmpeg پیدا نشد؛ برای استخراج MP3 و ادغام ویدئو/صدا، فایل ffmpeg.exe باید کنار برنامه باشد.",
        "stopped_msg": "دانلود توسط کاربر متوقف شد. فایل ناقص (.part) باقی می‌ماند و با دانلود دوباره ادامه پیدا می‌کند.",
        "light_mode_text": "پوسته روشن",
        "dark_mode_text": "پوسته تاریک",
        "add_queue": "افزودن به صف",
        "view_queue": "مشاهده صف",
        "start_sched": "زمان‌بندی",
        "cancel_sched": "لغو زمان‌بندی",
        "sched_active": "منتظر رسیدن به ساعت {} ...",
        "queue_empty": "صف دانلود خالی است!",
        "queue_count": "صف دانلود: {}",
        "queue_title": "مدیریت صف دانلود",
        "delete_btn": "حذف انتخاب‌شده",
        "clear_btn": "پاکسازی کل صف",
        "close_btn": "بستن پنجره",
        "queue_video": "ویدئو",
        "queue_audio": "صدا",
        "queue_auto": "هوشمند",
        "active_downloads": "دانلودهای فعال: {} از {}",
        "eta": "زمان باقی‌مانده: {}",
        "confirm_close": "دانلود یا زمان‌بندی فعالی وجود دارد. برنامه بسته شود؟",
        "warning": "هشدار",
        "paste": "چسباندن لینک از کلیپ‌بورد",
        "settings": "تنظیمات",
        "history": "تاریخچه",
        "mode_smart": "هوشمند",
        "mode_video": "ویدئو",
        "mode_audio": "صدا (MP3)",
        "preview_loading": "در حال دریافت اطلاعات ویدیو...",
        "preview_failed": "پیش‌نمایش دریافت نشد؛ دانلود همچنان ممکن است و کیفیت را دستی انتخاب کنید.",
        "preview_playlist": "پلی‌لیست · {} ویدیو",
        "views": "{} بازدید",
        "choose_items": "انتخاب آیتم‌ها",
        "items_selected": "{} آیتم انتخاب شده",
        "advanced": "گزینه‌های پیشرفته",
        "subtitles": "زیرنویس",
        "subs_none": "بدون زیرنویس",
        "subs_fa": "فارسی",
        "subs_en": "English",
        "subs_both": "فارسی + English",
        "embed_subs": "چسباندن زیرنویس به ویدیو",
        "cover_meta": "کاور و مشخصات آهنگ (MP3)",
        "sponsorblock": "حذف تبلیغات داخل ویدیو (SponsorBlock)",
        "trim": "برش بخش مشخص",
        "trim_start": "از (مثل 01:30)",
        "trim_end": "تا (مثل 03:45)",
        "trim_note": "خالی یعنی کل ویدیو. برش دقیق ممکن است کندتر باشد (بازکدگذاری در نقطه برش).",
        "trim_invalid": "زمان برش معتبر نیست؛ قالب mm:ss یا hh:mm:ss و «تا» باید بعد از «از» باشد.",
        "approx": "تقریبی",
        "settings_title": "تنظیمات برنامه",
        "proxy": "پروکسی (اختیاری)",
        "proxy_note": "مثل http://127.0.0.1:8080 یا socks5://127.0.0.1:1080 — روی پیش‌نمایش و دانلود اعمال می‌شود. پروکسی بدون رمز روی همین سیستم ذخیره می‌شود؛ اگر رمز داشته باشد فقط تا بستن برنامه نگه داشته می‌شود و ذخیره نمی‌شود.",
        "proxy_invalid": "آدرس پروکسی معتبر نیست؛ باید با http:// یا https:// یا socks5:// شروع شود و میزبان داشته باشد.",
        "cookies": "کوکی از مرورگر (برای ویدیوهای نیازمند ورود)",
        "cookies_none": "بدون کوکی",
        "cookies_note": "برنامه کوکی‌ها را خودش نمی‌خواند یا صادر نمی‌کند؛ yt-dlp مستقیم از مرورگر می‌خواند. مرورگر را ببندید؛ در ویندوز Chrome/Edge گاهی به‌خاطر رمزنگاری جدید خوانده نمی‌شوند و Firefox مطمئن‌تر است.",
        "concurrent": "دانلود همزمان (صف)",
        "speed_limit": "محدودیت سرعت (KB/s، صفر یعنی نامحدود)",
        "save": "ذخیره",
        "cancel": "انصراف",
        "history_title": "تاریخچه دانلودها",
        "history_empty": "هنوز دانلودی ثبت نشده است.",
        "open_file": "باز کردن فایل",
        "open_folder": "باز کردن پوشه",
        "remove_entry": "حذف از تاریخچه",
        "clear_history": "پاکسازی کل تاریخچه",
        "status_success": "موفق",
        "status_failed": "ناموفق",
        "playlist_picker_title": "انتخاب آیتم‌های پلی‌لیست",
        "select_all": "انتخاب همه",
        "select_none": "حذف انتخاب‌ها",
        "search_items": "جستجو در آیتم‌ها...",
        "selected_count": "{} از {} انتخاب شده",
        "footer_text": "یوتیوب دانلودر · ساخته‌شده با PySide6 و yt-dlp",
    },
    "en": {
        "title": "YouTube Downloader - Dashboard",
        # Shortened (YouTube is already in the title) so the runtime
        # equal-width fit lands on balanced sizes beside the logo.
        "subtitle": "Video & music, queue, scheduler & downloads",
        "auto": "Smart (Auto)",
        "auto_hint": "Smart mode: content type is detected from the link and a suitable quality is chosen automatically.",
        "url_title": "YouTube Video/Music/Playlist URL",
        "path_title": "Output Download Directory",
        "change_path": "Browse",
        "structure_title": "Output File Structure Type",
        "video_mode": "Full Video (Video)",
        "audio_mode": "Extract Audio (Audio MP3)",
        "audio_only": "Audio only",
        "quality_title": "Select Quality Level",
        "monitor_title": "Download Core Status Monitor",
        "ready": "Ready for new download",
        "speed": "Speed: 0 KB/s",
        "download_btn": "Start Immediate Download",
        "stop_btn": "Stop Download",
        "pause_btn": "Pause",
        "resume_btn": "Resume",
        "paused_msg": "Download paused; press Resume to continue.",
        "processing": "Processing file (merging/converting with FFmpeg)...",
        "connecting": "Connecting to YouTube...",
        "success_title": "Success",
        "success_msg": "Download completed successfully.",
        "batch_done": "{} download(s) completed successfully.",
        "batch_done_errors": "{} download(s) succeeded and {} failed.\n\nFirst error:\n{}",
        "error_title": "System Error",
        "url_empty": "YouTube URL is empty!",
        "url_invalid": "That does not look like a valid URL; paste the full YouTube link (starting with https://).",
        "duplicate_msg": "This link is already queued or downloading.",
        "path_error": "The save folder cannot be used:\n{}",
        "ffmpeg_missing": "FFmpeg was not found; ffmpeg.exe must sit next to the app for MP3 extraction and video/audio merging.",
        "stopped_msg": "Download stopped by user. The partial (.part) file is kept and resumes on the next download.",
        "light_mode_text": "Light Mode",
        "dark_mode_text": "Dark Mode",
        "add_queue": "Add to Queue",
        "view_queue": "View Queue",
        "start_sched": "Scheduler",
        "cancel_sched": "Cancel Schedule",
        "sched_active": "Waiting for {} ...",
        "queue_empty": "Download queue is empty!",
        "queue_count": "Queue: {}",
        "queue_title": "Download Queue Management",
        "delete_btn": "Delete Selected",
        "clear_btn": "Clear Entire Queue",
        "close_btn": "Close Window",
        "queue_video": "Video",
        "queue_audio": "Audio",
        "queue_auto": "Smart",
        "active_downloads": "Active Downloads: {} of {}",
        "eta": "ETA: {}",
        "confirm_close": "A download or schedule is active. Close the app anyway?",
        "warning": "Warning",
        "paste": "Paste link from clipboard",
        "settings": "Settings",
        "history": "History",
        "mode_smart": "Smart",
        "mode_video": "Video",
        "mode_audio": "Audio (MP3)",
        "preview_loading": "Fetching video info...",
        "preview_failed": "Preview unavailable; you can still download and pick quality manually.",
        "preview_playlist": "Playlist · {} videos",
        "views": "{} views",
        "choose_items": "Choose items",
        "items_selected": "{} items selected",
        "advanced": "Advanced options",
        "subtitles": "Subtitles",
        "subs_none": "No subtitles",
        "subs_fa": "Persian (فارسی)",
        "subs_en": "English",
        "subs_both": "Persian + English",
        "embed_subs": "Embed subtitles into video",
        "cover_meta": "Cover & track metadata (MP3)",
        "sponsorblock": "Remove in-video sponsors (SponsorBlock)",
        "trim": "Trim a segment",
        "trim_start": "From (e.g. 01:30)",
        "trim_end": "To (e.g. 03:45)",
        "trim_note": "Empty means the whole video. Precise cuts can be slower (re-encode at cut points).",
        "trim_invalid": "Invalid trim time; use mm:ss or hh:mm:ss and end must be after start.",
        "approx": "approx.",
        "settings_title": "App Settings",
        "proxy": "Proxy (optional)",
        "proxy_note": "e.g. http://127.0.0.1:8080 or socks5://127.0.0.1:1080 — applies to preview and downloads. A proxy without a password is stored on this computer; one with a password is kept only until the app closes and is never saved.",
        "proxy_invalid": "Invalid proxy; it must start with http://, https:// or socks5:// and include a host.",
        "cookies": "Cookies from browser (for sign-in-only videos)",
        "cookies_none": "No cookies",
        "cookies_note": "The app never reads or exports cookies itself; yt-dlp reads them directly from the browser. Close the browser first; on Windows Chrome/Edge may fail due to newer encryption, Firefox is most reliable.",
        "concurrent": "Parallel downloads (queue)",
        "speed_limit": "Speed limit (KB/s, 0 = unlimited)",
        "save": "Save",
        "cancel": "Cancel",
        "history_title": "Download History",
        "history_empty": "No downloads recorded yet.",
        "open_file": "Open file",
        "open_folder": "Open folder",
        "remove_entry": "Remove entry",
        "clear_history": "Clear history",
        "status_success": "Done",
        "status_failed": "Failed",
        "playlist_picker_title": "Choose playlist items",
        "select_all": "Select all",
        "select_none": "Select none",
        "search_items": "Search items...",
        "selected_count": "{} of {} selected",
        "footer_text": "YouTube Downloader · Built with PySide6 & yt-dlp",
    },
}


# --------------------------------------------------------------------------
# Pure helpers (kept Qt-free where possible so they can be unit-tested)
# --------------------------------------------------------------------------

def resource_path(name):
    """Path of a bundled resource, in dev and under PyInstaller onefile."""
    base = getattr(sys, "_MEIPASS", None) or os.path.dirname(os.path.abspath(__file__))
    return os.path.join(base, name)


# --------------------------------------------------------------------------
# Window geometry helpers (pure, unit-testable)
# --------------------------------------------------------------------------

PREFERRED_WINDOW_SIZE = (920, 868)
MIN_WINDOW_SIZE = (780, 600)


def clamp_window_size(preferred_w, preferred_h, avail_w, avail_h,
                      min_w=MIN_WINDOW_SIZE[0], min_h=MIN_WINDOW_SIZE[1],
                      fraction=0.94):
    """Largest size <= preferred that fits the *available* screen area
    (taskbar excluded), honouring the minimum unless the screen itself
    is smaller than that."""
    cap_w = max(1, int(avail_w * fraction))
    cap_h = max(1, int(avail_h * fraction))
    width = min(preferred_w, cap_w)
    height = min(preferred_h, cap_h)
    # Honour the minimum when the screen can physically fit it, even if
    # that exceeds the 94% cap (otherwise Qt forces the minimum anyway
    # and the window slides off-centre / under the taskbar).
    if avail_w >= min_w:
        width = max(width, min_w)
    if avail_h >= min_h:
        height = max(height, min_h)
    return width, height


def clamp_rect_to_available(x, y, width, height, avail):
    """Clamp a (x, y, w, h) rect fully inside avail=(ax, ay, aw, ah)."""
    ax, ay, aw, ah = avail
    width = max(1, min(width, aw))
    height = max(1, min(height, ah))
    x = min(max(x, ax), ax + aw - width)
    y = min(max(y, ay), ay + ah - height)
    return x, y, width, height


def centered_rect(width, height, avail):
    ax, ay, aw, ah = avail
    return (ax + max(0, (aw - width) // 2),
            ay + max(0, (ah - height) // 2), width, height)


def _available_rect(widget=None):
    """availableGeometry() (excludes taskbar) as a plain tuple."""
    screen = None
    if widget is not None:
        try:
            screen = widget.screen()
        except Exception:
            screen = None
    if screen is None:
        screen = QGuiApplication.primaryScreen()
    if screen is None:
        return (0, 0, 1280, 800)
    geo = screen.availableGeometry()
    return (geo.x(), geo.y(), geo.width(), geo.height())


def clamp_dialog_to_screen(dialog):
    """Size a dialog to its content, clamped inside the available area.

    Call again after the dialog layout is built: the size hint then
    reflects real font metrics (Vazirmatn is taller than the old font,
    especially on Windows), so the dialog grows instead of clipping.
    """
    try:
        _ax, _ay, avail_w, avail_h = _available_rect(dialog)
        cap_w, cap_h = int(avail_w * 0.94), int(avail_h * 0.94)
        hint = dialog.sizeHint()
        # Word-wrapped notes can report an enormous single-line width;
        # grow for taller font metrics, not for unwrapped text.
        desired_w = max(dialog.width(), min(hint.width(), 760))
        desired_h = max(dialog.height(), min(hint.height(), 820))
        min_size = dialog.minimumSize()
        dialog.setMinimumSize(
            min(max(min_size.width(), min(hint.width(), 760, cap_w)), cap_w),
            min(max(min_size.height(), min(hint.height(), 820, cap_h)), cap_h))
        width, height = clamp_window_size(
            desired_w, desired_h, avail_w, avail_h,
            min_w=dialog.minimumWidth(), min_h=dialog.minimumHeight())
        dialog.resize(width, height)
    except Exception:
        pass  # sizing polish must never break opening a dialog


# --------------------------------------------------------------------------
# App icon + bundled fonts + HiDPI
# --------------------------------------------------------------------------

ICON_SIZES = (16, 24, 32, 48, 64, 128, 256)
_app_icon_cache = None


def app_icon():
    """Multi-size window/taskbar/tray icon from assets/app_icon.png.

    A single small glyph renders as a near-invisible smudge on the
    Windows taskbar; supplying every size lets Windows pick a crisp one.
    """
    global _app_icon_cache
    if _app_icon_cache is not None:
        return _app_icon_cache
    icon = QIcon()
    path = resource_path(os.path.join("assets", "app_icon.png"))
    if os.path.isfile(path):
        source = QPixmap(path)
        if not source.isNull():
            for size in ICON_SIZES:
                icon.addPixmap(source.scaled(
                    size, size, Qt.KeepAspectRatio, Qt.SmoothTransformation))
    if icon.isNull():  # dev fallback if the asset is missing
        icon = svg_icon(icons.YOUTUBE_SVG, "#7c6cff", 64)
    _app_icon_cache = icon
    return icon


FONT_FILES = ("Vazirmatn-Regular.ttf", "Vazirmatn-Medium.ttf",
              "Vazirmatn-SemiBold.ttf", "Vazirmatn-Bold.ttf")
_fonts_loaded = False


def load_bundled_fonts():
    """Register every bundled Vazirmatn weight; return family names.

    Real Medium/SemiBold/Bold faces matter: with a Regular-only font Qt
    synthesizes fake bold, which looks smeared/pixelated, especially for
    Persian script.
    """
    global _fonts_loaded
    families = []
    for name in FONT_FILES:
        path = resource_path(os.path.join("assets", "fonts", name))
        if not os.path.isfile(path):
            continue
        font_id = QFontDatabase.addApplicationFont(path)
        if font_id >= 0:
            for family in QFontDatabase.applicationFontFamilies(font_id):
                if family not in families:
                    families.append(family)
    _fonts_loaded = bool(families)
    return families


# --------------------------------------------------------------------------
# Anti-clipping layout helpers
#
# On Windows (scaled display + Vazirmatn's tall line metrics) Qt's
# minimumSizeHint for stylesheet-padded buttons/inputs/labels can come
# out smaller than the height the text actually needs. Layouts then
# squeeze cards to those minimums instead of scrolling, cutting text in
# half. The cure is explicit, generous minimum heights on every control
# plus vertical size policies that forbid shrinking below the size hint,
# so excess content scrolls cleanly instead of compressing.
# --------------------------------------------------------------------------

def _text_line_height(pixel_size, bold=False):
    """Real line height of the bundled font at a stylesheet pixel size."""
    font = QFont("Vazirmatn")
    font.setPixelSize(pixel_size)
    font.setBold(bold)
    return QFontMetrics(font).height()


# The two header lines must form a clean rectangle: same left edge
# beside the logo AND same right edge. Equal font sizes cannot do
# that (the subtitle has far more characters), so the title is set
# larger/bold and the subtitle smaller, with both sizes chosen at
# runtime from real font metrics. Measuring at runtime keeps the
# widths equal under Windows Vazirmatn metrics and display scaling,
# where hard-coded sizes would drift apart again.
HEADER_TEXT_TARGET_WIDTH = 246.0


def _header_font(family, pixel_size, bold):
    font = QFont(family)
    font.setFamilies([family, "Vazirmatn", "Segoe UI", "Tahoma", "sans-serif"])
    # Logical pixels: Qt scales these with the display, and the fit
    # measures with the same metrics the label will render with.
    font.setPixelSize(int(pixel_size))
    font.setBold(bold)
    font.setStyleStrategy(QFont.PreferAntialias)
    try:
        font.setHintingPreference(QFont.PreferVerticalHinting)
    except Exception:
        pass
    return font


def fit_header_fonts(title, subtitle, family="Vazirmatn"):
    """Fonts whose rendered title/subtitle widths match within ~2px.

    Searches integer title/subtitle sizes (Qt stylesheets round
    fractional px anyway), preferring a compact block near
    HEADER_TEXT_TARGET_WIDTH with a clearly larger bold title. A
    tiny word-spacing nudge on the shorter line absorbs the last
    fraction of a pixel; letter-spacing is never used because it
    would break Persian letter joining.
    Returns (title_font, subtitle_font, (title_w, subtitle_w),
    (title_px, subtitle_px)).
    """
    best = None
    for title_px in range(15, 20):        # 15..19
        title_font = _header_font(family, title_px, True)
        title_w = QFontMetricsF(title_font).horizontalAdvance(title)
        for subtitle_px in range(11, 14):  # 11..13
            subtitle_font = _header_font(family, subtitle_px, False)
            subtitle_w = QFontMetricsF(subtitle_font).horizontalAdvance(
                subtitle)
            diff = abs(title_w - subtitle_w)
            # Word spacing can add at most ~1.5px per space to the
            # shorter line before it starts to look stretched.
            shorter = title if title_w < subtitle_w else subtitle
            residual = max(0.0, diff - 1.5 * shorter.count(" "))
            score = (
                residual * 10.0
                + abs((title_w + subtitle_w) / 2.0
                      - HEADER_TEXT_TARGET_WIDTH) * 0.08
                + abs(title_px - 17.0) * 0.35
                + abs(subtitle_px - 12.5) * 0.35
            )
            if best is None or score < best[0]:
                best = (score, title_px, subtitle_px, title_w, subtitle_w)
    _score, title_px, subtitle_px, title_w, subtitle_w = best
    title_font = _header_font(family, title_px, True)
    subtitle_font = _header_font(family, subtitle_px, False)
    # Final nudge: spread the shorter line by word spacing only.
    for _ in range(3):
        diff = title_w - subtitle_w
        if abs(diff) <= 0.1:
            break
        if diff < 0:  # title is shorter
            spaces = max(1, title.count(" "))
            title_font.setWordSpacing(min(
                1.5, title_font.wordSpacing() + (-diff) / spaces))
            title_w = QFontMetricsF(title_font).horizontalAdvance(title)
        else:         # subtitle is shorter
            spaces = max(1, subtitle.count(" "))
            subtitle_font.setWordSpacing(min(
                1.5, subtitle_font.wordSpacing() + diff / spaces))
            subtitle_w = QFontMetricsF(subtitle_font).horizontalAdvance(
                subtitle)
    return (title_font, subtitle_font, (title_w, subtitle_w),
            (title_px, subtitle_px))


def fit_wordwrap_label(label, width=None):
    """Minimum height = wrapped text height at the real width.

    A word-wrapped QLabel's minimumSizeHint is one line, so layouts
    happily allocate one line for two lines of text and clip the rest
    (preview title, hints, dialog notes). Pin the minimum to
    heightForWidth() so the container grows / scrolls instead.
    """
    if not label.wordWrap() or not label.text():
        return
    width = width or label.width()
    if width < 80:
        width = 560
    needed = label.heightForWidth(width)
    floor = label.property("minFloor") or 0
    if needed > 0:
        label.setMinimumHeight(max(floor, needed + 2))


def ensure_control_heights(root):
    """Give every control under *root* a clipping-proof minimum height."""
    button_heights = {
        "DownloadButton": 48 if isinstance(root, QDialog) else 56,
        "QualButton": 50,
        "SegmentBtn": 48,
        "PasteButton": 48,
        "TopBarBtn": 44,
        "AdvancedToggle": 42,
        "QueueBadge": 42,
        "CompactPause": 42,
        "CompactStop": 42,
    }
    for btn in root.findChildren(QPushButton):
        name = btn.objectName()
        if name in ("FooterBtn", "SocialBtn"):
            continue  # fixed-size icon-only buttons
        btn.setMinimumHeight(max(btn.minimumHeight(),
                                 button_heights.get(name, 44),
                                 btn.sizeHint().height()))
        policy = btn.sizePolicy()
        policy.setVerticalPolicy(QSizePolicy.Fixed)
        btn.setSizePolicy(policy)
    for cls in (QLineEdit, QComboBox, QSpinBox, QTimeEdit):
        for widget in root.findChildren(cls):
            widget.setMinimumHeight(max(widget.minimumHeight(), 46,
                                        widget.sizeHint().height()))
            policy = widget.sizePolicy()
            policy.setVerticalPolicy(QSizePolicy.Fixed)
            widget.setSizePolicy(policy)
    for check in root.findChildren(QCheckBox):
        check.setMinimumHeight(max(check.minimumHeight(), 36,
                                   check.sizeHint().height()))
        policy = check.sizePolicy()
        policy.setVerticalPolicy(QSizePolicy.Fixed)
        check.setSizePolicy(policy)
    label_heights = {
        # HeaderTitle/HeaderSubtitle are sized by fit_header_fonts()
        # at runtime; their floors derive from the fitted font below.
        "CardTitle": 32,
        "DialogTitle": _text_line_height(16, bold=True) + 6,
        "PreviewTitle": _text_line_height(14, bold=True) + 4,
    }
    for label in root.findChildren(QLabel):
        name = label.objectName()
        if name in ("IconChip", "PreviewThumb"):
            continue  # fixed-size graphics
        if name in ("HeaderTitle", "HeaderSubtitle"):
            # Fitted header fonts are larger than the old fixed 13px;
            # floor from the real metrics so descenders never clip.
            floor = math.ceil(QFontMetricsF(label.font()).height()) + 6
        else:
            floor = label_heights.get(name, _text_line_height(13) + 4)
        label.setProperty("minFloor", floor)
        label.setMinimumHeight(max(
            label.minimumHeight(), floor,
            0 if label.wordWrap() else label.sizeHint().height()))
        if label.wordWrap():
            fit_wordwrap_label(label)
        policy = label.sizePolicy()
        if policy.verticalPolicy() != QSizePolicy.Fixed:
            # Mutate in place so height-for-width (word wrap) survives.
            # Wrapped labels stay Minimum (height grows with lines);
            # single-line labels are Fixed at their padded line height.
            policy.setVerticalPolicy(
                QSizePolicy.Minimum if label.wordWrap() else QSizePolicy.Fixed)
            label.setSizePolicy(policy)


def configure_hidpi():
    """Crisp rendering on scaled Windows displays; call before QApplication."""
    try:
        QGuiApplication.setHighDpiScaleFactorRoundingPolicy(
            Qt.HighDpiScaleFactorRoundingPolicy.PassThrough)
    except Exception:
        pass
    try:
        if hasattr(Qt, "AA_UseHighDpiPixmaps"):
            QApplication.setAttribute(Qt.AA_UseHighDpiPixmaps, True)
    except Exception:
        pass


def find_ffmpeg_dir():
    """Directory containing ffmpeg, or None.

    The release zip ships ffmpeg.exe next to the exe, so look there first,
    then in the PyInstaller bundle / script folder, then the legacy dev
    location, then PATH (yt-dlp would find it there on its own).
    """
    exe_name = "ffmpeg.exe" if sys.platform.startswith("win") else "ffmpeg"
    candidates = []
    if getattr(sys, "frozen", False):
        candidates.append(os.path.dirname(os.path.abspath(sys.executable)))
    meipass = getattr(sys, "_MEIPASS", None)
    if meipass:
        candidates.append(meipass)
    candidates.append(os.path.dirname(os.path.abspath(__file__)))
    candidates.append(os.path.dirname(LEGACY_FFMPEG_PATH))
    for folder in candidates:
        if folder and os.path.isfile(os.path.join(folder, exe_name)):
            return folder
    on_path = shutil.which("ffmpeg")
    return os.path.dirname(on_path) if on_path else None


def is_valid_url(url):
    try:
        parsed = urlparse(url)
    except ValueError:
        return False
    return parsed.scheme in ("http", "https") and "." in parsed.netloc


def is_playlist_url(url):
    """True only for real playlist links.

    A watch link that merely carries &list= downloads just that video;
    downloading the whole playlist from such a link surprises users.
    """
    parsed = urlparse(url)
    query = parse_qs(parsed.query)
    if "/playlist" in parsed.path:
        return True
    return "list" in query and "v" not in query


def parse_height(quality):
    match = re.search(r"(\d+)p", quality or "")
    return int(match.group(1)) if match else None


def parse_bitrate(quality):
    match = re.search(r"(\d+)\s*kbps", quality or "")
    return match.group(1) if match else "320"


def decide_mode(item):
    """Resolve an item's effective mode ('video' or 'audio')."""
    if item.get("auto"):
        host = urlparse(item["url"]).netloc.lower()
        if host.startswith("music.") or any(
            key in item["url"].lower() for key in ("music", "audio", "podcast")
        ):
            return "audio"
        return "video"
    if item["mode"] == "video" and item.get("quality_video") == "audio_only":
        return "audio"
    return item["mode"]


def build_format_selector(mode, quality):
    if mode == "audio":
        return "bestaudio/best"
    height = parse_height(quality) or 720
    # Prefer MP4 video + M4A audio (merges cleanly); fall back to any codec
    # at or below the cap, then a pre-merged file at or below the cap.
    # The height cap must apply to every fallback, otherwise yt-dlp may
    # silently grab a much larger file than the user asked for.
    return (
        f"bestvideo[height<={height}][ext=mp4]+bestaudio[ext=m4a]"
        f"/bestvideo[height<={height}]+bestaudio"
        f"/best[height<={height}]"
        f"/best"
    )



def parse_timecode(text):
    """'mm:ss' / 'hh:mm:ss' / plain seconds -> seconds (float) or None.

    Empty text means "no bound" and returns None; malformed text raises
    ValueError so the UI can reject it before enqueueing.
    """
    text = (text or "").strip()
    if not text:
        return None
    parts = text.split(":")
    if len(parts) > 3 or any(not part.strip().isdigit() for part in parts):
        raise ValueError(text)
    values = [int(part) for part in parts]
    if len(values) >= 2 and (values[-1] >= 60 or (len(values) == 3 and values[1] >= 60)):
        raise ValueError(text)
    seconds = 0
    for value in values:
        seconds = seconds * 60 + value
    return float(seconds)


def validate_trim(start_text, end_text):
    """Return (start, end) seconds; raise ValueError on bad input/order."""
    start = parse_timecode(start_text)
    end = parse_timecode(end_text)
    if start is not None and end is not None and end <= start:
        raise ValueError("end<=start")
    return start, end


def validate_proxy(text):
    """Normalised proxy URL, '' for none; raise ValueError when invalid."""
    text = (text or "").strip()
    if not text:
        return ""
    parsed = urlparse(text)
    if parsed.scheme not in ("http", "https", "socks5", "socks5h") or not parsed.hostname:
        raise ValueError(text)
    try:
        _ = parsed.port  # raises on a non-numeric / out-of-range port
    except ValueError:
        raise ValueError(text)
    return text


def proxy_has_password(proxy):
    try:
        return bool(urlparse(proxy or "").password)
    except ValueError:
        return False


def subtitle_langs(choice):
    return {"fa": ["fa"], "en": ["en"], "both": ["fa", "en"]}.get(choice, [])


def format_duration(seconds):
    if not seconds:
        return ""
    seconds = int(seconds)
    hours, rem = divmod(seconds, 3600)
    minutes, secs = divmod(rem, 60)
    if hours:
        return f"{hours}:{minutes:02d}:{secs:02d}"
    return f"{minutes}:{secs:02d}"


def format_size(num_bytes):
    if not num_bytes:
        return ""
    size = float(num_bytes)
    for unit in ("B", "KB", "MB", "GB"):
        if size < 1024 or unit == "GB":
            return f"{size:.0f} {unit}" if unit in ("B", "KB") else f"{size:.1f} {unit}"
        size /= 1024
    return f"{size:.1f} GB"


def format_count(count):
    if count is None:
        return ""
    count = int(count)
    if count >= 1_000_000:
        return f"{count / 1_000_000:.1f}M"
    if count >= 1_000:
        return f"{count / 1_000:.1f}K"
    return str(count)


def _format_size_of(fmt):
    return fmt.get("filesize") or fmt.get("filesize_approx") or 0


def preview_qualities(formats):
    """{quality: approx_bytes or None} for qualities that actually exist.

    A pill counts as available when a video format exists in its height
    band (previous cap < height <= cap; the 480p band is height <= 480).
    The size estimate pairs the largest video format at/below the cap
    (preferring MP4, like the download selector) with the best M4A audio.
    """
    formats = formats or []
    video = [f for f in formats if f.get("height") and f.get("vcodec") not in (None, "none")]
    audio = [f for f in formats if f.get("acodec") not in (None, "none")
             and f.get("vcodec") in (None, "none")]
    m4a = [f for f in audio if f.get("ext") == "m4a"]
    best_audio_size = max((_format_size_of(f) for f in (m4a or audio)), default=0)
    result = {}
    previous = 0
    for quality in VIDEO_QUALITIES:
        cap = parse_height(quality)
        in_band = [f for f in video if previous < f["height"] <= cap]
        previous = cap
        if not in_band:
            continue
        at_cap = [f for f in video if f["height"] <= cap]
        mp4 = [f for f in at_cap if f.get("ext") == "mp4"]
        pool = mp4 or at_cap
        # Largest height first, then largest known size.
        best = max(pool, key=lambda f: (f["height"], _format_size_of(f)))
        total = _format_size_of(best)
        if best.get("acodec") in (None, "none"):
            total += best_audio_size
        result[quality] = total or None
    return result


def extract_preview(info, url):
    """Normalise a yt-dlp info dict into a small preview dict (Qt-free)."""
    info = info or {}
    entries = info.get("entries")
    if entries is not None or info.get("_type") == "playlist":
        flat_entries = []
        for index, entry in enumerate(entries or [], start=1):
            if not entry:
                continue
            flat_entries.append({
                "index": index,
                "title": entry.get("title") or f"#{index}",
                "duration": entry.get("duration"),
                "url": entry.get("url") or entry.get("webpage_url") or "",
            })
        return {
            "kind": "playlist",
            "url": url,
            "title": info.get("title") or "",
            "channel": info.get("channel") or info.get("uploader") or "",
            "duration": None,
            "view_count": None,
            "thumbnail": info.get("thumbnail") or "",
            "count": info.get("playlist_count") or len(flat_entries),
            "entries": flat_entries,
            "qualities": {},
        }
    thumbnail = info.get("thumbnail") or ""
    if not thumbnail and info.get("thumbnails"):
        thumbnail = info["thumbnails"][-1].get("url", "")
    return {
        "kind": "video",
        "url": url,
        "title": info.get("title") or "",
        "channel": info.get("channel") or info.get("uploader") or "",
        "duration": info.get("duration"),
        "view_count": info.get("view_count"),
        "thumbnail": thumbnail,
        "count": None,
        "entries": [],
        "qualities": preview_qualities(info.get("formats")),
    }


def compress_indices(indices):
    """[1,2,3,5,7,8] -> '1-3,5,7-8' (yt-dlp playlist_items syntax)."""
    indices = sorted({int(i) for i in indices})
    if not indices:
        return ""
    parts, start, prev = [], indices[0], indices[0]
    for value in indices[1:]:
        if value == prev + 1:
            prev = value
            continue
        parts.append(str(start) if start == prev else f"{start}-{prev}")
        start = prev = value
    parts.append(str(start) if start == prev else f"{start}-{prev}")
    return ",".join(parts)


def add_history_entry(entries, entry, cap=HISTORY_CAP):
    """Newest-first history list, capped. Pure helper for tests."""
    return ([entry] + list(entries or []))[:cap]


def collect_downloaded_files(info):
    """[(title, filepath)] from an extract_info(download=True) result."""
    files = []
    if not info:
        return files
    entries = info.get("entries")
    if entries is not None:
        for entry in entries:
            files.extend(collect_downloaded_files(entry))
        return files
    for download in info.get("requested_downloads") or []:
        path = download.get("filepath") or download.get("_filename")
        if path:
            files.append((info.get("title") or "", path))
    if not files and info.get("_filename"):
        files.append((info.get("title") or "", info["_filename"]))
    return files


def build_ydl_opts(item, progress_hook, match_filter, postprocessor_hook, ffmpeg_dir):
    """yt-dlp options for one queue item.

    Every per-download choice (subtitles, trim, SponsorBlock, playlist
    items, cover/metadata, proxy, cookies, speed limit) is snapshotted on
    the item at enqueue time, so editing the UI mid-queue never mutates
    already-queued downloads.
    """
    mode = decide_mode(item)
    playlist = is_playlist_url(item["url"])
    if playlist:
        outtmpl = "%(playlist_title)s/%(playlist_index)02d - %(title)s.%(ext)s"
    else:
        outtmpl = "%(title)s.%(ext)s"
    opts = {
        "outtmpl": os.path.join(item["path"], outtmpl),
        "progress_hooks": [progress_hook],
        "postprocessor_hooks": [postprocessor_hook],
        "match_filter": match_filter,
        "quiet": True,
        "no_warnings": True,
        "yes_playlist": playlist,
        "noplaylist": not playlist,
        "continuedl": True,
        "retries": 3,
        "fragment_retries": 3,
        "socket_timeout": 30,
        "windowsfilenames": True,
    }
    if ffmpeg_dir:
        opts["ffmpeg_location"] = ffmpeg_dir
    if item.get("proxy"):
        opts["proxy"] = item["proxy"]
    if item.get("cookies_browser"):
        opts["cookiesfrombrowser"] = (item["cookies_browser"],)
    if item.get("speed_limit_kbps"):
        opts["ratelimit"] = int(item["speed_limit_kbps"]) * 1024
    if playlist and item.get("playlist_items"):
        opts["playlist_items"] = item["playlist_items"]
    trim_start, trim_end = item.get("trim_start"), item.get("trim_end")
    if trim_start is not None or trim_end is not None:
        opts["download_sections"] = [{
            "start_time": float(trim_start or 0),
            "end_time": float(trim_end) if trim_end is not None else float("inf"),
            "title": None,
            "index": 1,
        }]
        opts["force_keyframes_at_cuts"] = True

    postprocessors = []
    if item.get("sponsorblock"):
        categories = ["sponsor", "selfpromo", "interaction"]
        postprocessors.append({
            "key": "SponsorBlock", "categories": categories, "when": "after_filter",
        })

    if mode == "audio":
        quality = item.get("quality_audio") if not item.get("auto") else "320kbps"
        if item.get("mode") == "video" and not item.get("auto"):
            quality = item.get("quality_audio", "320kbps")
        opts.update({
            "format": build_format_selector("audio", quality),
        })
        postprocessors.append({
            "key": "FFmpegExtractAudio",
            "preferredcodec": "mp3",
            "preferredquality": parse_bitrate(quality),
        })
        if item.get("cover_metadata", True):
            # Cover art + title/artist/album tags inside the MP3.
            # EmbedThumbnail needs mutagen for MP3 (in requirements.txt).
            opts["writethumbnail"] = True
            postprocessors.append({
                "key": "FFmpegMetadata", "add_metadata": True, "add_chapters": False,
            })
            postprocessors.append({"key": "EmbedThumbnail", "already_have_thumbnail": False})
    else:
        quality = item.get("quality_video", "720p")
        if item.get("auto"):
            quality = "1080p"
        opts.update({
            "format": build_format_selector("video", quality),
            "merge_output_format": "mp4",
        })

    langs = subtitle_langs(item.get("subtitles", "none"))
    if langs:
        # Manual subs first, automatic captions as fallback. If a language
        # simply has no subtitles yt-dlp warns and continues; embedding is
        # a no-op without subtitle files, so the download itself survives.
        opts["writesubtitles"] = True
        opts["writeautomaticsub"] = True
        opts["subtitleslangs"] = langs
        opts["subtitlesformat"] = "srt/best"
        if mode == "video" and item.get("embed_subs", True):
            postprocessors.append({
                "key": "FFmpegEmbedSubtitle", "already_have_subtitle": False,
            })

    if item.get("sponsorblock"):
        # Must run after embed-subtitles / extract-audio so cuts apply to
        # the final container (same ordering yt-dlp's CLI uses).
        postprocessors.append({
            "key": "ModifyChapters",
            "remove_sponsor_segments": ["sponsor", "selfpromo", "interaction"],
            "force_keyframes": bool(opts.get("force_keyframes_at_cuts")),
        })

    if postprocessors:
        opts["postprocessors"] = postprocessors
    return opts

def next_scheduler_datetime(target_time, now=None):
    """Next occurrence of a wall-clock time (today, or tomorrow if passed)."""
    now = now or datetime.now()
    candidate = now.replace(
        hour=target_time.hour(),
        minute=target_time.minute(),
        second=0,
        microsecond=0,
    )
    if candidate <= now:
        candidate += timedelta(days=1)
    return candidate


def format_speed(bytes_per_sec):
    if not bytes_per_sec:
        return "0 KB/s"
    if bytes_per_sec >= 1024 * 1024:
        return f"{bytes_per_sec / (1024 * 1024):.2f} MB/s"
    return f"{bytes_per_sec / 1024:.0f} KB/s"


def format_eta(seconds):
    if seconds is None:
        return "--:--"
    seconds = int(seconds)
    minutes, secs = divmod(seconds, 60)
    hours, minutes = divmod(minutes, 60)
    if hours:
        return f"{hours}:{minutes:02d}:{secs:02d}"
    return f"{minutes:02d}:{secs:02d}"


def progress_percent(status):
    """Percent from numeric byte counts; None when the total is unknown."""
    total = status.get("total_bytes") or status.get("total_bytes_estimate")
    downloaded = status.get("downloaded_bytes")
    if total and downloaded is not None:
        return max(0.0, min(100.0, downloaded * 100.0 / total))
    return None


# --------------------------------------------------------------------------
# Theme
# --------------------------------------------------------------------------

def build_stylesheet(dark):
    if dark:
        c = dict(
            bg="#0a0c11", card="#12151e", card_glass="rgba(19,23,34,0.86)", chip_violet="rgba(124,108,255,0.18)", chip_blue="rgba(59,130,246,0.18)", chip_green="rgba(52,211,153,0.16)", chip_amber="rgba(251,191,36,0.16)", chip_pink="rgba(244,114,182,0.16)", input="#0e1119", border="#212736",
            border_soft="#1a1f2c", text="#f4f6fb", muted="#98a2b8",
            btn="#1a1f2c", btn_hover="#232a3b", btn_pressed="#2b3348",
            trough="#1c212f", disabled_bg="#171b26", disabled_text="#5b657a",
            accent="#7c6cff", accent_hover="#8d7fff", accent_pressed="#6a58e8",
            accent_soft="rgba(124,108,255,0.16)",
            progress="qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #7c6cff, stop:0.55 #5b8cff, stop:1 #22d3ee)",
            primary="qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #7c6cff, stop:1 #5b8cff)",
            primary_hover="qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #8d7fff, stop:1 #6f9dff)",
            primary_pressed="qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #6a58e8, stop:1 #4a7bef)",
            red="#f87171", red_soft="rgba(220,38,38,0.14)",
            amber="#fbbf24", amber_soft="rgba(217,119,6,0.14)",
            green="#34d399", violet_text="#a78bfa",
        )
    else:
        c = dict(
            bg="#eef1f7", card="#ffffff", card_glass="rgba(255,255,255,0.84)", chip_violet="rgba(106,88,232,0.13)", chip_blue="rgba(37,99,235,0.12)", chip_green="rgba(5,150,105,0.12)", chip_amber="rgba(217,119,6,0.13)", chip_pink="rgba(219,39,119,0.11)", input="#f6f8fc", border="#d9e0ee",
            border_soft="#e6ebf5", text="#131722", muted="#5b657a",
            btn="#eef1f7", btn_hover="#e2e8f4", btn_pressed="#d3dcee",
            trough="#dde4f0", disabled_bg="#e8ecf4", disabled_text="#9aa4b8",
            accent="#6a58e8", accent_hover="#7c6cff", accent_pressed="#5a48d4",
            accent_soft="rgba(106,88,232,0.12)",
            progress="qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #6a58e8, stop:0.55 #4a7bef, stop:1 #0891b2)",
            primary="qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #6a58e8, stop:1 #4a7bef)",
            primary_hover="qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #7c6cff, stop:1 #5b8cff)",
            primary_pressed="qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #5a48d4, stop:1 #3d6cd8)",
            red="#dc2626", red_soft="rgba(220,38,38,0.08)",
            amber="#b45309", amber_soft="rgba(217,119,6,0.10)",
            green="#059669", violet_text="#6d28d9",
        )
    return f"""
        QWidget {{ color: {c['text']};
                   font-family: 'Vazirmatn', 'Segoe UI', Tahoma, sans-serif; font-size: 13px; }}
        QMainWindow {{ background-color: {c['bg']}; }}
        QDialog, QMessageBox {{ background-color: {c['card']}; }}
        QWidget#PlainFrame {{ background-color: transparent; border: none; }}
        QLabel {{ background-color: transparent; color: {c['text']}; }}
        /* Header font sizes are set at runtime by fit_header_fonts()
           so both lines render at exactly the same width; a fixed
           stylesheet size here would override that fit. */
        #HeaderTitle {{ font-weight: bold; }}
        QWidget#MainBackground {{ background-color: transparent; }}
        #HeaderSubtitle {{ color: {c['muted']}; }}
        #Card {{ background-color: transparent; border: none; border-radius: 16px; }}
        #IconChip {{ border-radius: 10px; }}
        #IconChip[chip="violet"] {{ background-color: {c['chip_violet']}; }}
        #IconChip[chip="blue"] {{ background-color: {c['chip_blue']}; }}
        #IconChip[chip="green"] {{ background-color: {c['chip_green']}; }}
        #IconChip[chip="amber"] {{ background-color: {c['chip_amber']}; }}
        #IconChip[chip="pink"] {{ background-color: {c['chip_pink']}; }}
        #CardTitle {{ color: {c['text']}; font-size: 13px; font-weight: bold; }}
        #AutoHint {{ color: {c['muted']}; font-size: 12px; }}
        QLineEdit {{ background-color: {c['input']}; color: {c['text']};
                     border: 1px solid {c['border']}; border-radius: 10px;
                     padding: 10px 12px; font-size: 13px;
                     selection-background-color: {c['accent']}; }}
        QLineEdit:focus {{ border: 1px solid {c['accent']}; }}
        QLineEdit[error="true"] {{ border: 1px solid {c['red']}; }}
        QLineEdit:read-only {{ color: {c['muted']}; }}
        QPushButton {{ background-color: {c['btn']}; color: {c['text']};
                       border: 1px solid {c['border']}; border-radius: 10px;
                       padding: 9px 14px; font-weight: bold; }}
        QPushButton:hover {{ background-color: {c['btn_hover']}; }}
        QPushButton:pressed {{ background-color: {c['btn_pressed']}; }}
        QPushButton:disabled {{ background-color: {c['disabled_bg']};
                                color: {c['disabled_text']}; border-color: {c['border_soft']}; }}
        #TopBarBtn {{ border-radius: 16px; padding: 9px 14px; }}
        #SocialBtn {{ border-radius: 14px; padding: 0; }}
        #AutoBtn {{ border-radius: 16px; padding: 7px 16px; color: {c['muted']}; }}
        #AutoBtn:checked {{ background-color: {c['accent']}; color: #ffffff;
                            border-color: {c['accent']}; }}
        #AutoBtn:checked:hover {{ background-color: {c['accent_hover']}; }}
        #PasteButton {{ color: {c['accent']}; padding: 10px 14px; }}
        #SecondaryButtonInline {{ color: {c['accent']}; font-size: 12px; padding: 9px 10px; }}
        #ViewQueueButtonInline {{ color: {c['green']}; font-size: 12px; padding: 9px 10px; }}
        #SchedActionButtonInline {{ background-color: {c['accent_soft']};
                                    color: {c['violet_text']};
                                    border: 1px solid {c['accent']};
                                    font-size: 12px; padding: 9px 10px; }}
        #SchedActionButtonInline:hover {{ background-color: {c['accent']}; color: #ffffff; }}
        #SchedActionButtonInline[active="true"] {{ background-color: {c['red_soft']};
                                    color: {c['red']}; border-color: {c['red']}; }}
        #QueueBadge {{ color: {c['violet_text']}; background-color: {c['accent_soft']};
                       border-radius: 16px; padding: 5px 12px;
                       font-weight: bold; font-size: 12px; }}
        QTimeEdit#InlineTime {{ background-color: {c['input']}; color: {c['text']};
                                border: 1px solid {c['border']}; border-radius: 10px;
                                padding: 9px 10px; font-size: 13px; font-weight: bold; }}
        QTimeEdit#InlineTime:focus {{ border: 1px solid {c['accent']}; }}
        QTimeEdit#InlineTime::up-button {{ subcontrol-origin: border;
            subcontrol-position: top right; width: 20px;
            border-left: 1px solid {c['border']}; border-bottom: 1px solid {c['border']};
            background: {c['btn']}; border-top-right-radius: 10px; }}
        QTimeEdit#InlineTime::up-button:hover {{ background: {c['btn_hover']}; }}
        QTimeEdit#InlineTime::up-arrow {{ image: none; width: 0; height: 0;
            border-left: 4px solid transparent; border-right: 4px solid transparent;
            border-bottom: 5px solid {c['muted']}; }}
        QTimeEdit#InlineTime::down-button {{ subcontrol-origin: border;
            subcontrol-position: bottom right; width: 20px;
            border-left: 1px solid {c['border']}; background: {c['btn']};
            border-bottom-right-radius: 10px; }}
        QTimeEdit#InlineTime::down-button:hover {{ background: {c['btn_hover']}; }}
        QTimeEdit#InlineTime::down-arrow {{ image: none; width: 0; height: 0;
            border-left: 4px solid transparent; border-right: 4px solid transparent;
            border-top: 5px solid {c['muted']}; }}
        QRadioButton {{ color: {c['text']}; font-size: 13px; spacing: 8px;
                        background-color: transparent; padding: 4px 2px; }}
        QRadioButton::indicator {{ width: 16px; height: 16px; border-radius: 9px;
                                   border: 2px solid {c['muted']}; background: transparent; }}
        QRadioButton::indicator:hover {{ border-color: {c['accent']}; }}
        QRadioButton::indicator:checked {{ border-color: {c['accent']};
            background: qradialgradient(cx:0.5, cy:0.5, radius:0.55, fx:0.5, fy:0.5,
                stop:0 #ffffff, stop:0.34 #ffffff, stop:0.46 {c['accent']},
                stop:1 {c['accent']}); }}
        QPushButton#QualButton {{ color: {c['muted']}; border-radius: 16px;
                                  padding: 6px 6px; font-size: 12px; }}
        QPushButton#QualButton:hover {{ color: {c['text']}; border-color: {c['accent']}; }}
        QPushButton#QualButton:checked {{ background-color: {c['accent']};
                                          color: #ffffff; border-color: {c['accent']}; }}
        QPushButton#QualButton:checked:hover {{ background-color: {c['accent_hover']}; }}
        #SpeedLabel {{ color: {c['violet_text']}; font-size: 13px; font-weight: bold; }}
        #PercentLabel {{ color: {c['muted']}; font-size: 13px; font-weight: bold; }}
        QProgressBar {{ background-color: transparent; border: none; }}
        QPushButton#DownloadButton {{ background-color: {c['primary']}; color: #ffffff;
                                      border: none; font-size: 15px;
                                      padding: 14px; border-radius: 14px; }}
        QPushButton#DownloadButton:hover {{ background-color: {c['primary_hover']}; }}
        QPushButton#DownloadButton:pressed {{ background-color: {c['primary_pressed']}; }}
        QPushButton#DownloadButton:disabled {{ background-color: {c['disabled_bg']};
                                               color: {c['disabled_text']}; }}
        QPushButton#StopButton, QPushButton#CompactStop {{ background-color: {c['red_soft']}; color: {c['red']};
                                  border: 1px solid {c['red']}; font-size: 14px;
                                  padding: 14px; border-radius: 14px; }}
        QPushButton#StopButton:hover:enabled, QPushButton#CompactStop:hover:enabled {{ background-color: #dc2626; color: #ffffff; }}
        QPushButton#PauseButton, QPushButton#CompactPause {{ background-color: {c['amber_soft']}; color: {c['amber']};
                                   border: 1px solid {c['amber']}; font-size: 14px;
                                   padding: 14px; border-radius: 14px; }}
        QPushButton#PauseButton:hover:enabled, QPushButton#CompactPause:hover:enabled {{ background-color: #d97706; color: #ffffff; }}
        QPushButton#StopButton:disabled, QPushButton#PauseButton:disabled, QPushButton#CompactStop:disabled, QPushButton#CompactPause:disabled {{
            background-color: {c['disabled_bg']}; color: {c['disabled_text']};
            border-color: {c['border_soft']}; }}
        QListWidget#PopupQueueList {{ background-color: {c['input']};
            border: 1px solid {c['border']}; border-radius: 12px;
            color: {c['text']}; padding: 6px; font-size: 13px; outline: none; }}
        QListWidget#PopupQueueList::item {{ padding: 8px 10px; border-radius: 8px; }}
        QListWidget#PopupQueueList::item:hover {{ background-color: {c['btn_hover']}; }}
        QListWidget#PopupQueueList::item:selected {{ background-color: {c['accent']};
                                                     color: #ffffff; }}
        QScrollBar:vertical {{ background: transparent; width: 12px; margin: 2px; }}
        QScrollBar::handle:vertical {{ background: {c['muted']}; border-radius: 6px;
                                       min-height: 30px; }}
        QScrollBar::handle:vertical:hover {{ background: {c['accent']}; }}
        QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0; }}
        QPushButton#PopupDeleteBtn {{ color: {c['red']}; border-color: {c['red']}; }}
        QPushButton#PopupDeleteBtn:hover {{ background-color: #dc2626; color: #ffffff; }}

        QScrollArea#MainScroll {{ background: transparent; border: none; }}
        QScrollArea#MainScroll > QWidget > QWidget {{ background: transparent; }}
        QPushButton#QueueBadge {{ border: 1px solid {c['accent']}; }}
        QPushButton#QueueBadge:hover {{ background-color: {c['accent']}; color: #ffffff; }}
        QPushButton#SegmentBtn {{ border-radius: 16px; padding: 10px 12px; color: {c['muted']};
                                  font-size: 13px; }}
        QPushButton#SegmentBtn:hover {{ color: {c['text']}; border-color: {c['accent']}; }}
        QPushButton#SegmentBtn:checked {{ background-color: {c['accent']}; color: #ffffff;
                                          border-color: {c['accent']}; }}
        QPushButton#SegmentBtn:checked:hover {{ background-color: {c['accent_hover']}; }}
        QPushButton#QualButton:disabled {{ background-color: {c['disabled_bg']};
                                           color: {c['disabled_text']};
                                           border-color: {c['border_soft']}; }}
        #PreviewTitle {{ font-size: 14px; font-weight: bold; }}
        #PreviewMeta {{ color: {c['muted']}; font-size: 12px; }}
        #PreviewStatus {{ color: {c['violet_text']}; font-size: 12px; font-weight: bold; }}
        #PreviewThumb {{ border-radius: 12px; background-color: {c['input']};
                         border: 1px solid {c['border']}; }}
        #MutedLabel {{ color: {c['muted']}; font-size: 12px; }}
        #FooterLabel {{ color: {c['muted']}; font-size: 11px; }}
        QPushButton#FooterBtn {{ border-radius: 12px; padding: 0; background-color: transparent;
                                 border-color: transparent; }}
        QPushButton#FooterBtn:hover {{ background-color: {c['btn_hover']}; }}
        QPushButton#AdvancedToggle {{ background-color: transparent; border: none;
                                      color: {c['text']}; font-size: 13px;
                                      padding: 6px 2px; text-align: left; }}
        QPushButton#AdvancedToggle:hover {{ color: {c['violet_text']}; }}
        QComboBox {{ background-color: {c['input']}; color: {c['text']};
                     border: 1px solid {c['border']}; border-radius: 10px;
                     padding: 9px 12px; font-size: 13px; }}
        QComboBox:focus {{ border: 1px solid {c['accent']}; }}
        QComboBox::drop-down {{ border: none; width: 26px; }}
        QComboBox::down-arrow {{ image: none; width: 0; height: 0;
            border-left: 5px solid transparent; border-right: 5px solid transparent;
            border-top: 6px solid {c['muted']}; }}
        QComboBox QAbstractItemView {{ background-color: {c['card']}; color: {c['text']};
            border: 1px solid {c['border']}; border-radius: 10px; padding: 4px;
            selection-background-color: {c['accent']}; selection-color: #ffffff; }}
        QCheckBox {{ color: {c['text']}; font-size: 13px; spacing: 8px;
                     background-color: transparent; padding: 5px 2px; }}
        QCheckBox::indicator {{ width: 18px; height: 18px; border-radius: 6px;
                                border: 2px solid {c['muted']}; background: transparent; }}
        QCheckBox::indicator:hover {{ border-color: {c['accent']}; }}
        QCheckBox::indicator:checked {{ background-color: {c['accent']};
                                        border-color: {c['accent']}; }}
        QSpinBox {{ background-color: {c['input']}; color: {c['text']};
                    border: 1px solid {c['border']}; border-radius: 10px;
                    padding: 9px 10px; font-size: 13px; font-weight: bold; }}
        QSpinBox:focus {{ border: 1px solid {c['accent']}; }}
        QSpinBox::up-button, QSpinBox::down-button {{ width: 20px; border: none;
                                                      background: {c['btn']}; }}
        QSpinBox::up-arrow {{ image: none; width: 0; height: 0;
            border-left: 4px solid transparent; border-right: 4px solid transparent;
            border-bottom: 5px solid {c['muted']}; }}
        QSpinBox::down-arrow {{ image: none; width: 0; height: 0;
            border-left: 4px solid transparent; border-right: 4px solid transparent;
            border-top: 5px solid {c['muted']}; }}
        QPushButton#CompactPause {{ padding: 9px 14px; font-size: 12px; border-radius: 16px; }}
        QPushButton#CompactStop {{ padding: 9px 14px; font-size: 12px; border-radius: 16px; }}
        #DialogTitle {{ font-size: 16px; font-weight: bold; }}
        #ErrorLabel {{ color: {c['red']}; font-size: 12px; font-weight: bold; }}
        QMessageBox QLabel {{ color: {c['text']}; }}
    """


def svg_icon(svg_content, color, size=20):
    """Render an SVG string to a crisp (2x) QIcon in the given colour."""
    svg = svg_content.replace('stroke="currentColor"', f'stroke="{color}"')
    svg = svg.replace('fill="currentColor"', f'fill="{color}"')
    if QSvgRenderer is not None:
        renderer = QSvgRenderer(QByteArray(svg.encode("utf-8")))
        scale = 2
        pixmap = QPixmap(size * scale, size * scale)
        pixmap.fill(Qt.transparent)
        painter = QPainter(pixmap)
        renderer.render(painter, QRectF(0, 0, size * scale, size * scale))
        painter.end()
        pixmap.setDevicePixelRatio(scale)
        return QIcon(pixmap)
    pixmap = QPixmap()
    pixmap.loadFromData(QByteArray(svg.encode("utf-8")), "SVG")
    return QIcon(pixmap)


# --------------------------------------------------------------------------
# Animated / custom-painted widgets (PySide6 built-ins only, no assets)
# --------------------------------------------------------------------------

def _lerp_color(a, b, t):
    return QColor(
        int(a.red() + (b.red() - a.red()) * t),
        int(a.green() + (b.green() - a.green()) * t),
        int(a.blue() + (b.blue() - a.blue()) * t),
        int(a.alpha() + (b.alpha() - a.alpha()) * t),
    )


class AnimatedBackground(QWidget):
    """Gradient-mesh backdrop with slowly drifting colour glows."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("MainBackground")
        self.dark = True
        self.phase = 0.0
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick)
        self._timer.start(50)  # 20 fps is plenty for a backdrop

    def set_dark(self, dark):
        self.dark = dark
        self.update()

    def _tick(self):
        if not self.isVisible() or self.window().isMinimized():
            return
        self.phase += 0.011
        self.update()

    def paintEvent(self, _event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        rect = QRectF(self.rect())
        base = QLinearGradient(rect.topLeft(), rect.bottomRight())
        if self.dark:
            base.setColorAt(0.0, QColor("#0b0d16"))
            base.setColorAt(0.55, QColor("#0a0c11"))
            base.setColorAt(1.0, QColor("#0d1019"))
            glows = [
                (QColor(124, 108, 255, 64), 0.16, 0.02, 0.62),
                (QColor(34, 211, 238, 40), 0.92, 0.10, 0.52),
                (QColor(244, 114, 182, 30), 0.78, 0.96, 0.58),
                (QColor(59, 130, 246, 34), 0.05, 0.92, 0.55),
            ]
        else:
            base.setColorAt(0.0, QColor("#f2f4fb"))
            base.setColorAt(0.55, QColor("#eef1f7"))
            base.setColorAt(1.0, QColor("#e9eef8"))
            glows = [
                (QColor(124, 108, 255, 52), 0.16, 0.02, 0.62),
                (QColor(34, 211, 238, 44), 0.92, 0.10, 0.52),
                (QColor(244, 114, 182, 34), 0.78, 0.96, 0.58),
                (QColor(59, 130, 246, 36), 0.05, 0.92, 0.55),
            ]
        painter.fillRect(rect, QBrush(base))
        span = max(rect.width(), rect.height())
        for index, (color, fx, fy, fr) in enumerate(glows):
            drift_x = math.sin(self.phase + index * 1.7) * rect.width() * 0.035
            drift_y = math.cos(self.phase * 0.8 + index * 2.3) * rect.height() * 0.035
            center = QPointF(rect.width() * fx + drift_x, rect.height() * fy + drift_y)
            radius = span * fr
            radial = QRadialGradient(center, radius)
            radial.setColorAt(0.0, color)
            faded = QColor(color)
            faded.setAlpha(0)
            radial.setColorAt(1.0, faded)
            painter.fillRect(rect, QBrush(radial))
        painter.end()


class GlowCard(QWidget):
    """Glassy card that brightens its border/glow on hover."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("Card")
        self.dark = True
        self._hover = 0.0
        self._hover_target = 0.0
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick)
        # NOTE: no QGraphicsDropShadowEffect here. A graphics effect on a
        # card inside a QScrollArea clips/mis-paints children on Windows
        # (squashed rows, black strips at the viewport edges); the hover
        # border/glow is painted directly instead.
        # Vertical Fixed: height is exactly the size hint, so the card's
        # minimumSizeHint equals its size hint. With Minimum, Qt's
        # scroll area sized the column to the (smaller) minimum hint
        # and squeezed rows below their text height instead of
        # scrolling -- the Windows clipping bug. Excess content now
        # scrolls; the stretch item absorbs spare viewport height.
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)

    def set_dark(self, dark):
        self.dark = dark
        self.update()

    def enterEvent(self, event):
        self._hover_target = 1.0
        self._timer.start(16)
        super().enterEvent(event)

    def leaveEvent(self, event):
        self._hover_target = 0.0
        self._timer.start(16)
        super().leaveEvent(event)

    def _tick(self):
        step = 0.12
        if self._hover < self._hover_target:
            self._hover = min(self._hover_target, self._hover + step)
        elif self._hover > self._hover_target:
            self._hover = max(self._hover_target, self._hover - step)
        if self._hover == self._hover_target:
            self._timer.stop()
        self.update()

    def paintEvent(self, _event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        rect = QRectF(self.rect()).adjusted(0.75, 0.75, -0.75, -0.75)
        if self.dark:
            fill_top = _lerp_color(QColor(24, 28, 42, 218), QColor(31, 36, 54, 232), self._hover)
            fill_bottom = _lerp_color(QColor(15, 18, 27, 222), QColor(19, 23, 36, 234), self._hover)
            border = _lerp_color(QColor(38, 44, 62, 255), QColor(124, 108, 255, 190), self._hover)
        else:
            fill_top = _lerp_color(QColor(255, 255, 255, 214), QColor(255, 255, 255, 238), self._hover)
            fill_bottom = _lerp_color(QColor(247, 249, 253, 208), QColor(250, 251, 255, 236), self._hover)
            border = _lerp_color(QColor(216, 224, 238, 255), QColor(106, 88, 232, 170), self._hover)
        gradient = QLinearGradient(rect.topLeft(), rect.bottomLeft())
        gradient.setColorAt(0.0, fill_top)
        gradient.setColorAt(1.0, fill_bottom)
        painter.setBrush(QBrush(gradient))
        painter.setPen(QPen(border, 1.4))
        painter.drawRoundedRect(rect, 18, 18)
        # Hairline highlight along the top edge (glass feel).
        highlight = QColor(255, 255, 255, 46 if self.dark else 120)
        painter.setPen(QPen(highlight, 1))
        painter.drawLine(
            QPointF(rect.left() + 18, rect.top() + 1),
            QPointF(rect.right() - 18, rect.top() + 1),
        )
        painter.end()


class HeroLogo(QWidget):
    """Animated emblem: gradient squircle, play mark, orbiting particles.

    States: idle (gentle float/pulse), downloading (faster orbit +
    equalizer bars), paused (amber, frozen bars), success (check draw-in),
    error (red flash). Pure QPainter; ~30 fps, tiny repaint area.
    """

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedSize(56, 56)
        self.dark = True
        self.state = "idle"
        self.phase = 0.0
        self.state_age = 0.0
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick)
        self._timer.start(33)

    def set_dark(self, dark):
        self.dark = dark
        self.update()

    def set_state(self, state):
        if state != self.state:
            self.state = state
            self.state_age = 0.0
            self.update()

    def _tick(self):
        if not self.isVisible() or self.window().isMinimized():
            return
        speed = {"downloading": 0.085, "idle": 0.028}.get(self.state, 0.012)
        self.phase += speed
        self.state_age += 0.033
        self.update()

    def paintEvent(self, _event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        # Draw in the original 78x78 design space, scaled down to the
        # compact widget size so every state (play/equalizer/check/
        # pause/error) shrinks proportionally and stays readable.
        scale = min(self.width(), self.height()) / 78.0
        painter.translate(self.width() / 2, self.height() / 2)
        painter.scale(scale, scale)
        painter.translate(-39, -39)
        w, h = 78, 78
        center = QPointF(w / 2, h / 2)
        float_y = math.sin(self.phase * 1.6) * 2.2 if self.state == "idle" else 0.0
        pulse = 1.0 + math.sin(self.phase * 2.2) * 0.022
        size = 52 * pulse
        box = QRectF(center.x() - size / 2, center.y() - size / 2 + float_y, size, size)

        palettes = {
            "idle": (QColor("#7c6cff"), QColor("#5b8cff"), QColor("#22d3ee")),
            "downloading": (QColor("#7c6cff"), QColor("#5b8cff"), QColor("#22d3ee")),
            "paused": (QColor("#f59e0b"), QColor("#f97316"), QColor("#fbbf24")),
            "success": (QColor("#10b981"), QColor("#059669"), QColor("#34d399")),
            "error": (QColor("#ef4444"), QColor("#dc2626"), QColor("#f87171")),
        }
        c1, c2, c3 = palettes.get(self.state, palettes["idle"])

        # Soft outer glow + expanding pulse ring.
        glow = QRadialGradient(center, w * 0.52)
        glow_color = QColor(c1)
        glow_color.setAlpha(96 if self.dark else 70)
        glow.setColorAt(0.0, glow_color)
        faded = QColor(c1)
        faded.setAlpha(0)
        glow.setColorAt(1.0, faded)
        painter.fillRect(QRectF(self.rect()), QBrush(glow))
        ring_t = (self.phase * 0.55) % 1.0
        ring_color = QColor(c3)
        ring_color.setAlpha(int(120 * (1.0 - ring_t)))
        painter.setPen(QPen(ring_color, 1.6))
        painter.setBrush(Qt.NoBrush)
        ring_r = size * (0.62 + 0.30 * ring_t)
        painter.drawEllipse(QPointF(center.x(), center.y() + float_y), ring_r, ring_r)

        # Orbiting particles.
        orbit_r = size * 0.74
        for index in range(5):
            angle = self.phase * (1.5 if self.state == "downloading" else 0.8) + index * (2 * math.pi / 5)
            px = center.x() + math.cos(angle) * orbit_r
            py = center.y() + float_y + math.sin(angle) * orbit_r * 0.92
            dot = QColor(c3 if index % 2 else c1)
            dot.setAlpha(150 + int(80 * math.sin(self.phase * 3 + index)))
            painter.setPen(Qt.NoPen)
            painter.setBrush(dot)
            r = 2.0 + (index % 3) * 0.7
            painter.drawEllipse(QPointF(px, py), r, r)

        # Gradient squircle with top sheen.
        gradient = QLinearGradient(box.topLeft(), box.bottomRight())
        gradient.setColorAt(0.0, c1)
        gradient.setColorAt(0.55, c2)
        gradient.setColorAt(1.0, c3)
        painter.setPen(QPen(QColor(255, 255, 255, 70), 1))
        painter.setBrush(QBrush(gradient))
        painter.drawRoundedRect(box, 16, 16)
        sheen = QLinearGradient(box.topLeft(), QPointF(box.left(), box.center().y()))
        sheen.setColorAt(0.0, QColor(255, 255, 255, 66))
        sheen.setColorAt(1.0, QColor(255, 255, 255, 0))
        painter.setPen(Qt.NoPen)
        painter.setBrush(QBrush(sheen))
        painter.drawRoundedRect(box.adjusted(1, 1, -1, -size * 0.45), 15, 15)

        cx, cy = center.x(), center.y() + float_y
        if self.state == "success":
            # Checkmark draw-in over ~0.45 s.
            t = min(1.0, self.state_age / 0.45)
            path = QPainterPath()
            p1 = QPointF(cx - 13, cy + 1)
            p2 = QPointF(cx - 4, cy + 10)
            p3 = QPointF(cx + 14, cy - 11)
            path.moveTo(p1)
            if t < 0.4:
                k = t / 0.4
                path.lineTo(QPointF(p1.x() + (p2.x() - p1.x()) * k,
                                    p1.y() + (p2.y() - p1.y()) * k))
            else:
                k = (t - 0.4) / 0.6
                path.lineTo(p2)
                path.lineTo(QPointF(p2.x() + (p3.x() - p2.x()) * k,
                                    p2.y() + (p3.y() - p2.y()) * k))
            painter.setPen(QPen(QColor("#ffffff"), 4.2, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
            painter.setBrush(Qt.NoBrush)
            painter.drawPath(path)
        elif self.state == "error":
            painter.setPen(QPen(QColor("#ffffff"), 4.2, Qt.SolidLine, Qt.RoundCap))
            painter.drawLine(QPointF(cx - 9, cy - 9), QPointF(cx + 9, cy + 9))
            painter.drawLine(QPointF(cx + 9, cy - 9), QPointF(cx - 9, cy + 9))
        elif self.state == "paused":
            painter.setPen(Qt.NoPen)
            painter.setBrush(QColor("#ffffff"))
            painter.drawRoundedRect(QRectF(cx - 11, cy - 12, 7.5, 24), 3, 3)
            painter.drawRoundedRect(QRectF(cx + 3.5, cy - 12, 7.5, 24), 3, 3)
        else:
            # Play triangle; while downloading, equalizer bars dance below it.
            tri = QPainterPath()
            tri.moveTo(cx - 8, cy - 13)
            tri.lineTo(cx + 14, cy)
            tri.lineTo(cx - 8, cy + 13)
            tri.closeSubpath()
            painter.setPen(Qt.NoPen)
            painter.setBrush(QColor(255, 255, 255, 242))
            painter.drawPath(tri)
            if self.state == "downloading":
                for index in range(5):
                    level = 0.35 + 0.65 * abs(math.sin(self.phase * 4.2 + index * 1.35))
                    bar_h = 4 + 9 * level
                    bx = cx - 16 + index * 7.4
                    painter.setBrush(QColor(255, 255, 255, 205))
                    painter.drawRoundedRect(
                        QRectF(bx, cy + 19 - bar_h, 4.2, bar_h), 2, 2
                    )
        painter.end()


class EqualizerWidget(QWidget):
    """Five dancing bars shown while a download is running."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedSize(46, 24)
        self.dark = True
        self.mode = "idle"  # idle | running | paused
        self.phase = 0.0
        self._levels = [0.25] * 5
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick)
        self._timer.start(50)

    def set_dark(self, dark):
        self.dark = dark
        self.update()

    def set_mode(self, mode):
        self.mode = mode
        self.update()

    def _tick(self):
        if not self.isVisible() or self.window().isMinimized():
            return
        if self.mode == "running":
            self.phase += 0.32
            self._levels = [
                0.22 + 0.78 * abs(math.sin(self.phase + i * 1.25)) for i in range(5)
            ]
            self.update()
        elif self.mode == "idle" and any(level > 0.26 for level in self._levels):
            self._levels = [max(0.25, level * 0.82) for level in self._levels]
            self.update()

    def paintEvent(self, _event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        colors = [QColor("#7c6cff"), QColor("#6d7cff"), QColor("#5b8cff"),
                  QColor("#38bdf8"), QColor("#22d3ee")]
        if self.mode == "paused":
            colors = [QColor("#f59e0b")] * 5
        bar_w, gap = 5.6, 3.4
        total_w = 5 * bar_w + 4 * gap
        x = (self.width() - total_w) / 2
        for index, level in enumerate(self._levels):
            bar_h = max(4.0, (self.height() - 4) * level)
            color = QColor(colors[index])
            color.setAlpha(255 if self.mode != "idle" else 110)
            painter.setPen(Qt.NoPen)
            painter.setBrush(color)
            painter.drawRoundedRect(
                QRectF(x + index * (bar_w + gap), self.height() - bar_h - 2, bar_w, bar_h),
                2.6, 2.6,
            )
        painter.end()


class AnimatedProgressBar(QProgressBar):
    """Smoothly interpolated gradient progress bar with a moving shimmer."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.dark = True
        self.active = False
        self._display = 0.0
        self._phase = 0.0
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick)
        self._timer.start(33)

    def set_dark(self, dark):
        self.dark = dark
        self.update()

    def set_active(self, active):
        self.active = active
        self.update()

    def setValue(self, value):  # noqa: N802 - Qt API name
        super().setValue(value)
        self.update()

    def _tick(self):
        if not self.isVisible() or self.window().isMinimized():
            return
        target = float(self.value())
        moved = abs(target - self._display) > 0.05
        if moved:
            self._display += (target - self._display) * 0.16
            if abs(target - self._display) <= 0.05:
                self._display = target
        if moved or (self.active and 0 < target < 100):
            self._phase += 0.045
            self.update()

    def paintEvent(self, _event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        rect = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        radius = rect.height() / 2
        trough = QColor("#1c212f") if self.dark else QColor("#dde4f0")
        painter.setPen(Qt.NoPen)
        painter.setBrush(trough)
        painter.drawRoundedRect(rect, radius, radius)
        fraction = max(0.0, min(1.0, self._display / 100.0))
        if fraction <= 0:
            painter.end()
            return
        fill = QRectF(rect.left(), rect.top(), max(rect.height(), rect.width() * fraction), rect.height())
        gradient = QLinearGradient(fill.topLeft(), fill.topRight())
        gradient.setColorAt(0.0, QColor("#7c6cff"))
        gradient.setColorAt(0.55, QColor("#5b8cff"))
        gradient.setColorAt(1.0, QColor("#22d3ee"))
        painter.save()
        clip = QPainterPath()
        clip.addRoundedRect(rect, radius, radius)
        painter.setClipPath(clip)
        painter.setBrush(QBrush(gradient))
        painter.drawRoundedRect(fill, radius, radius)
        if self.active and fraction < 1.0:
            # Travelling shimmer highlight.
            shimmer_x = fill.left() + ((self._phase % 1.3) / 1.3) * (fill.width() + 90) - 45
            shimmer = QLinearGradient(shimmer_x - 42, 0, shimmer_x + 42, 0)
            shimmer.setColorAt(0.0, QColor(255, 255, 255, 0))
            shimmer.setColorAt(0.5, QColor(255, 255, 255, 88))
            shimmer.setColorAt(1.0, QColor(255, 255, 255, 0))
            painter.fillRect(fill, QBrush(shimmer))
        painter.restore()
        # Glowing tip dot.
        tip = QPointF(fill.right() - radius * 0.55, rect.center().y())
        glow = QRadialGradient(tip, radius * 1.7)
        glow.setColorAt(0.0, QColor(34, 211, 238, 150))
        glow.setColorAt(1.0, QColor(34, 211, 238, 0))
        painter.setBrush(QBrush(glow))
        painter.drawEllipse(tip, radius * 1.7, radius * 1.7)
        painter.setBrush(QColor("#ffffff"))
        painter.drawEllipse(tip, 2.6, 2.6)
        painter.end()


class QueueDialog(QDialog):
    def __init__(self, parent, queue_list, current_lang, is_dark_mode, on_changed):
        super().__init__(parent)
        self.queue_list = queue_list
        self.current_lang = current_lang
        self.on_changed = on_changed
        ln = LANGUAGES[current_lang]

        self.setWindowTitle(ln["queue_title"])
        self.setMinimumSize(560, 420)
        self.resize(600, 440)
        clamp_dialog_to_screen(self)
        self.setLayoutDirection(
            Qt.RightToLeft if current_lang == "fa" else Qt.LeftToRight
        )
        self.setStyleSheet(build_stylesheet(is_dark_mode))

        layout = QVBoxLayout(self)
        layout.setContentsMargins(22, 20, 22, 20)
        layout.setSpacing(14)

        title = QLabel(ln["queue_title"])
        title.setStyleSheet("font-size: 16px; font-weight: bold;")
        layout.addWidget(title)

        self.list_widget = QListWidget()
        self.list_widget.setObjectName("PopupQueueList")
        layout.addWidget(self.list_widget)

        buttons = QHBoxLayout()
        buttons.setSpacing(10)
        self.delete_btn = QPushButton(ln["delete_btn"])
        self.delete_btn.setObjectName("PopupDeleteBtn")
        self.delete_btn.setCursor(Qt.PointingHandCursor)
        self.delete_btn.clicked.connect(self.delete_selected)
        self.clear_btn = QPushButton(ln["clear_btn"])
        self.clear_btn.setCursor(Qt.PointingHandCursor)
        self.clear_btn.clicked.connect(self.clear_all)
        self.close_btn = QPushButton(ln["close_btn"])
        self.close_btn.setCursor(Qt.PointingHandCursor)
        self.close_btn.clicked.connect(self.close)
        buttons.addWidget(self.delete_btn)
        buttons.addWidget(self.clear_btn)
        buttons.addStretch()
        buttons.addWidget(self.close_btn)
        layout.addLayout(buttons)

        self.refresh_list()
        ensure_control_heights(self)
        clamp_dialog_to_screen(self)

    def _describe(self, item):
        ln = LANGUAGES[self.current_lang]
        if item.get("auto"):
            kind, quality = ln["queue_auto"], ""
        elif decide_mode(item) == "audio":
            kind, quality = ln["queue_audio"], item.get("quality_audio", "")
        else:
            kind, quality = ln["queue_video"], item.get("quality_video", "")
        label = f"{kind} · {quality}" if quality else kind
        extras = []
        if item.get("subtitles") not in (None, "none"):
            extras.append("CC")
        if item.get("sponsorblock"):
            extras.append("SB")
        if item.get("trim_start") is not None or item.get("trim_end") is not None:
            extras.append("✂")
        if item.get("playlist_items"):
            extras.append(item["playlist_items"])
        if extras:
            label += " · " + " ".join(extras)
        title = item.get("title") or item["url"]
        return f"[{label}]  {title}"

    def refresh_list(self):
        ln = LANGUAGES[self.current_lang]
        self.list_widget.clear()
        if not self.queue_list:
            empty = QListWidgetItem(ln["queue_empty"])
            empty.setFlags(Qt.NoItemFlags)
            self.list_widget.addItem(empty)
            return
        for idx, item in enumerate(self.queue_list):
            entry = QListWidgetItem(f"{idx + 1}.  {self._describe(item)}")
            entry.setData(Qt.UserRole, item["id"])
            self.list_widget.addItem(entry)

    def delete_selected(self):
        current = self.list_widget.currentItem()
        if current is None:
            return
        # Delete by id, not row: the queue can change under the dialog
        # while downloads finish in the background.
        item_id = current.data(Qt.UserRole)
        self.queue_list[:] = [i for i in self.queue_list if i["id"] != item_id]
        self.refresh_list()
        self.on_changed()

    def clear_all(self):
        if self.queue_list:
            self.queue_list.clear()
            self.refresh_list()
            self.on_changed()


class SettingsDialog(QDialog):
    """Proxy / cookies-from-browser / parallelism / speed-limit settings."""

    def __init__(self, parent, lang, dark, values):
        super().__init__(parent)
        self.lang = lang
        ln = LANGUAGES[lang]
        self.setWindowTitle(ln["settings_title"])
        self.setMinimumSize(560, 520)
        self.resize(600, 560)
        clamp_dialog_to_screen(self)
        self.setLayoutDirection(Qt.RightToLeft if lang == "fa" else Qt.LeftToRight)
        self.setStyleSheet(build_stylesheet(dark))

        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 20, 24, 20)
        layout.setSpacing(12)

        title = QLabel(ln["settings_title"])
        title.setObjectName("DialogTitle")
        layout.addWidget(title)

        layout.addWidget(QLabel(ln["proxy"]))
        self.proxy_edit = QLineEdit(values.get("proxy", ""))
        self.proxy_edit.setPlaceholderText("http://127.0.0.1:8080")
        self.proxy_edit.setLayoutDirection(Qt.LeftToRight)
        layout.addWidget(self.proxy_edit)
        proxy_note = QLabel(ln["proxy_note"])
        proxy_note.setObjectName("MutedLabel")
        proxy_note.setWordWrap(True)
        layout.addWidget(proxy_note)

        layout.addWidget(QLabel(ln["cookies"]))
        self.cookies_combo = QComboBox()
        browser_names = {"": ln["cookies_none"], "chrome": "Chrome", "edge": "Edge",
                         "firefox": "Firefox", "brave": "Brave", "opera": "Opera"}
        for value in COOKIE_BROWSERS:
            self.cookies_combo.addItem(browser_names[value], value)
        index = self.cookies_combo.findData(values.get("cookies_browser", ""))
        self.cookies_combo.setCurrentIndex(max(0, index))
        layout.addWidget(self.cookies_combo)
        cookies_note = QLabel(ln["cookies_note"])
        cookies_note.setObjectName("MutedLabel")
        cookies_note.setWordWrap(True)
        layout.addWidget(cookies_note)

        numbers = QHBoxLayout()
        numbers.setSpacing(14)
        concurrent_box = QVBoxLayout()
        concurrent_box.addWidget(QLabel(ln["concurrent"]))
        self.concurrent_spin = QSpinBox()
        self.concurrent_spin.setRange(1, 5)
        self.concurrent_spin.setValue(int(values.get("concurrent", MAX_CONCURRENT_DOWNLOADS)))
        concurrent_box.addWidget(self.concurrent_spin)
        numbers.addLayout(concurrent_box, 1)
        speed_box = QVBoxLayout()
        speed_box.addWidget(QLabel(ln["speed_limit"]))
        self.speed_spin = QSpinBox()
        self.speed_spin.setRange(0, 102400)
        self.speed_spin.setValue(int(values.get("speed_limit_kbps", 0)))
        speed_box.addWidget(self.speed_spin)
        numbers.addLayout(speed_box, 1)
        layout.addLayout(numbers)

        self.error_label = QLabel()
        self.error_label.setObjectName("ErrorLabel")
        self.error_label.setWordWrap(True)
        self.error_label.hide()
        layout.addWidget(self.error_label)
        layout.addStretch()

        buttons = QHBoxLayout()
        buttons.setSpacing(10)
        buttons.addStretch()
        cancel_btn = QPushButton(ln["cancel"])
        cancel_btn.setCursor(Qt.PointingHandCursor)
        cancel_btn.clicked.connect(self.reject)
        save_btn = QPushButton(ln["save"])
        save_btn.setObjectName("DownloadButton")
        save_btn.setMinimumSize(130, 46)
        cancel_btn.setMinimumHeight(46)
        save_btn.setCursor(Qt.PointingHandCursor)
        save_btn.clicked.connect(self._save)
        buttons.addWidget(cancel_btn)
        buttons.addWidget(save_btn)
        layout.addLayout(buttons)
        ensure_control_heights(self)
        clamp_dialog_to_screen(self)

    def _save(self):
        ln = LANGUAGES[self.lang]
        try:
            self._proxy = validate_proxy(self.proxy_edit.text())
        except ValueError:
            self.error_label.setText(ln["proxy_invalid"])
            self.error_label.show()
            self.proxy_edit.setProperty("error", "true")
            self.proxy_edit.style().unpolish(self.proxy_edit)
            self.proxy_edit.style().polish(self.proxy_edit)
            return
        self.accept()

    def values(self):
        return {
            "proxy": getattr(self, "_proxy", validate_proxy(self.proxy_edit.text())),
            "cookies_browser": self.cookies_combo.currentData() or "",
            "concurrent": self.concurrent_spin.value(),
            "speed_limit_kbps": self.speed_spin.value(),
        }


class HistoryDialog(QDialog):
    """Persistent download history with open-file / open-folder actions."""

    def __init__(self, parent, lang, dark, entries, on_changed):
        super().__init__(parent)
        self.lang = lang
        self.entries = entries
        self.on_changed = on_changed
        ln = LANGUAGES[lang]
        self.setWindowTitle(ln["history_title"])
        self.setMinimumSize(620, 460)
        self.resize(660, 500)
        clamp_dialog_to_screen(self)
        self.setLayoutDirection(Qt.RightToLeft if lang == "fa" else Qt.LeftToRight)
        self.setStyleSheet(build_stylesheet(dark))

        layout = QVBoxLayout(self)
        layout.setContentsMargins(22, 20, 22, 20)
        layout.setSpacing(14)
        title = QLabel(ln["history_title"])
        title.setObjectName("DialogTitle")
        layout.addWidget(title)

        self.list_widget = QListWidget()
        self.list_widget.setObjectName("PopupQueueList")
        self.list_widget.itemDoubleClicked.connect(lambda _i: self.open_file())
        layout.addWidget(self.list_widget)

        buttons = QHBoxLayout()
        buttons.setSpacing(8)
        self.open_file_btn = QPushButton(ln["open_file"])
        self.open_file_btn.clicked.connect(self.open_file)
        self.open_folder_btn = QPushButton(ln["open_folder"])
        self.open_folder_btn.clicked.connect(self.open_folder)
        self.remove_btn = QPushButton(ln["remove_entry"])
        self.remove_btn.setObjectName("PopupDeleteBtn")
        self.remove_btn.clicked.connect(self.remove_selected)
        self.clear_btn = QPushButton(ln["clear_history"])
        self.clear_btn.clicked.connect(self.clear_all)
        close_btn = QPushButton(ln["close_btn"])
        close_btn.clicked.connect(self.close)
        for btn in (self.open_file_btn, self.open_folder_btn, self.remove_btn,
                    self.clear_btn):
            btn.setCursor(Qt.PointingHandCursor)
            buttons.addWidget(btn)
        buttons.addStretch()
        close_btn.setCursor(Qt.PointingHandCursor)
        buttons.addWidget(close_btn)
        layout.addLayout(buttons)
        self.refresh()
        ensure_control_heights(self)
        clamp_dialog_to_screen(self)

    def refresh(self):
        ln = LANGUAGES[self.lang]
        self.list_widget.clear()
        if not self.entries:
            empty = QListWidgetItem(ln["history_empty"])
            empty.setFlags(Qt.NoItemFlags)
            self.list_widget.addItem(empty)
            return
        for entry in self.entries:
            status = ln["status_success"] if entry.get("status") == "success" \
                else ln["status_failed"]
            when = (entry.get("date") or "")[:16].replace("T", " ")
            kind = entry.get("quality") or entry.get("mode") or ""
            label = f"[{status}] {entry.get('title') or entry.get('url', '')}"
            meta = " · ".join(part for part in (when, kind) if part)
            if meta:
                label += f"\n{meta}"
            if entry.get("path"):
                label += f"\n{entry['path']}"
            item = QListWidgetItem(label)
            item.setData(Qt.UserRole, entry.get("id"))
            self.list_widget.addItem(item)

    def _selected_entry(self):
        current = self.list_widget.currentItem()
        if current is None:
            return None
        entry_id = current.data(Qt.UserRole)
        return next((e for e in self.entries if e.get("id") == entry_id), None)

    def open_file(self):
        entry = self._selected_entry()
        if entry and entry.get("path"):
            QDesktopServices.openUrl(QUrl.fromLocalFile(entry["path"]))

    def open_folder(self):
        entry = self._selected_entry()
        if entry and entry.get("path"):
            folder = os.path.dirname(entry["path"]) or entry["path"]
            QDesktopServices.openUrl(QUrl.fromLocalFile(folder))

    def remove_selected(self):
        entry = self._selected_entry()
        if entry is None:
            return
        self.entries[:] = [e for e in self.entries if e.get("id") != entry.get("id")]
        self.refresh()
        self.on_changed()

    def clear_all(self):
        if self.entries:
            self.entries.clear()
            self.refresh()
            self.on_changed()


class PlaylistPickerDialog(QDialog):
    """Checklist of playlist entries (flat preview data, capped display)."""

    MAX_SHOWN = 500

    def __init__(self, parent, lang, dark, entries, preselected=None):
        super().__init__(parent)
        self.lang = lang
        self.entries = entries[: self.MAX_SHOWN]
        ln = LANGUAGES[lang]
        self.setWindowTitle(ln["playlist_picker_title"])
        self.setMinimumSize(580, 520)
        self.resize(620, 560)
        clamp_dialog_to_screen(self)
        self.setLayoutDirection(Qt.RightToLeft if lang == "fa" else Qt.LeftToRight)
        self.setStyleSheet(build_stylesheet(dark))

        layout = QVBoxLayout(self)
        layout.setContentsMargins(22, 20, 22, 20)
        layout.setSpacing(12)
        title = QLabel(ln["playlist_picker_title"])
        title.setObjectName("DialogTitle")
        layout.addWidget(title)

        self.search_edit = QLineEdit()
        self.search_edit.setPlaceholderText(ln["search_items"])
        self.search_edit.textChanged.connect(self._filter)
        layout.addWidget(self.search_edit)

        self.list_widget = QListWidget()
        self.list_widget.setObjectName("PopupQueueList")
        layout.addWidget(self.list_widget)
        preselected = set(preselected or [])
        for entry in self.entries:
            duration = format_duration(entry.get("duration"))
            label = f"{entry['index']}. {entry['title']}"
            if duration:
                label += f"  ·  {duration}"
            item = QListWidgetItem(label)
            item.setData(Qt.UserRole, entry["index"])
            item.setFlags(item.flags() | Qt.ItemIsUserCheckable)
            item.setCheckState(
                Qt.Checked if not preselected or entry["index"] in preselected
                else Qt.Unchecked
            )
            self.list_widget.addItem(item)
        self.list_widget.itemChanged.connect(lambda _i: self._update_count())

        self.count_label = QLabel()
        self.count_label.setObjectName("MutedLabel")
        layout.addWidget(self.count_label)

        buttons = QHBoxLayout()
        buttons.setSpacing(8)
        all_btn = QPushButton(ln["select_all"])
        all_btn.clicked.connect(lambda: self._set_all(Qt.Checked))
        none_btn = QPushButton(ln["select_none"])
        none_btn.clicked.connect(lambda: self._set_all(Qt.Unchecked))
        cancel_btn = QPushButton(ln["cancel"])
        cancel_btn.clicked.connect(self.reject)
        save_btn = QPushButton(ln["save"])
        save_btn.setObjectName("DownloadButton")
        save_btn.clicked.connect(self.accept)
        for btn in (all_btn, none_btn, cancel_btn, save_btn):
            btn.setCursor(Qt.PointingHandCursor)
        buttons.addWidget(all_btn)
        buttons.addWidget(none_btn)
        buttons.addStretch()
        buttons.addWidget(cancel_btn)
        buttons.addWidget(save_btn)
        layout.addLayout(buttons)
        self._update_count()
        ensure_control_heights(self)
        clamp_dialog_to_screen(self)

    def _filter(self, text):
        text = text.strip().lower()
        for row in range(self.list_widget.count()):
            item = self.list_widget.item(row)
            item.setHidden(bool(text) and text not in item.text().lower())

    def _set_all(self, state):
        for row in range(self.list_widget.count()):
            item = self.list_widget.item(row)
            if not item.isHidden():
                item.setCheckState(state)
        self._update_count()

    def _update_count(self):
        ln = LANGUAGES[self.lang]
        self.count_label.setText(
            ln["selected_count"].format(len(self.selected_indices()), len(self.entries))
        )

    def selected_indices(self):
        return [
            self.list_widget.item(row).data(Qt.UserRole)
            for row in range(self.list_widget.count())
            if self.list_widget.item(row).checkState() == Qt.Checked
        ]


class DownloadSignals(QObject):
    progress = Signal(dict)               # raw progress payload from a worker
    success = Signal(int, int, object)    # generation, item id, [(title, path)]
    error = Signal(int, int, str)         # generation, item id, message
    next_queue = Signal()
    preview_ready = Signal(int, object)   # preview generation, preview dict
    preview_failed = Signal(int, str)     # preview generation, url


class PremiumXrayDownloader(QMainWindow):
    def __init__(self, settings=None, history_path=None):
        super().__init__()
        # Download state. `generation` identifies the current batch; workers
        # from an older (stopped) batch are ignored and cancel themselves.
        self.generation = 0
        self.is_stopped = False
        self.is_paused = False
        self.pause_cond = threading.Condition()
        self.download_queue = []
        self.active_items = {}          # item id -> item
        self.progress_by_id = {}        # item id -> percent
        self.batch_success = 0
        self.batch_errors = []
        self.is_multi_download = False
        self._next_item_id = 1
        self.thread_lock = threading.Lock()
        self._tray = None

        self.scheduler_timer = QTimer(self)
        self.scheduler_timer.timeout.connect(self.check_scheduler_time)
        self.target_datetime = None
        self.is_scheduler_running = False
        self._sched_panel_open = False

        # Persisted preferences (restored below, saved on every change).
        self.current_lang = "fa"
        self.is_dark_mode = True
        self.mode_value = "video"       # smart | video | audio
        self.download_path = os.path.join(os.path.expanduser("~"), "Downloads")
        self.selected_video = "720p"
        self.selected_audio = "320kbps"
        self.subtitle_choice = "none"
        self.embed_subs = True
        self.cover_metadata = True
        self.sponsorblock = False
        self.advanced_open = False
        # Global settings (Settings dialog). Proxy/cookies/speed are also
        # snapshotted per queue item at enqueue time.
        self.app_settings = {
            "proxy": "",
            "cookies_browser": "",
            "concurrent": MAX_CONCURRENT_DOWNLOADS,
            "speed_limit_kbps": 0,
        }
        if settings is None:
            app = QApplication.instance()
            if app is not None and not app.organizationName():
                app.setOrganizationName(SETTINGS_ORG)
                app.setApplicationName(SETTINGS_APP)
            settings = QSettings(SETTINGS_ORG, SETTINGS_APP)
        self.settings = settings
        self._load_settings()

        self.history_path = history_path or self._default_history_path()
        self.history_entries = self._load_history()

        # Preview state (generation-guarded, cached per URL).
        self._preview_gen = 0
        self._preview_cache = {}
        self.current_preview = None
        self.preview_url = ""
        self.playlist_items = ""
        self.playlist_selected = []
        self._preview_dots = 0

        self.signals = DownloadSignals()
        self.signals.progress.connect(self.update_progress)
        self.signals.success.connect(self.download_success)
        self.signals.error.connect(self.download_error)
        self.signals.next_queue.connect(self.process_next_queue_item)
        self.signals.preview_ready.connect(self._on_preview_ready)
        self.signals.preview_failed.connect(self._on_preview_failed)

        self._preview_timer = QTimer(self)
        self._preview_timer.setSingleShot(True)
        self._preview_timer.setInterval(700)
        self._preview_timer.timeout.connect(self._start_preview_fetch)
        self._preview_loading_timer = QTimer(self)
        self._preview_loading_timer.setInterval(350)
        self._preview_loading_timer.timeout.connect(self._tick_preview_loading)

        self.setMinimumSize(*MIN_WINDOW_SIZE)
        self.apply_system_font()
        self.setWindowIcon(app_icon())
        self.setup_ui()
        self.apply_styles()
        self.update_language_ui()
        self.set_mode(self.mode_value, save=False)
        self.update_badge()
        self._restore_window_geometry()

    # -- persistence ---------------------------------------------------------

    @staticmethod
    def _default_history_path():
        base = QStandardPaths.writableLocation(QStandardPaths.AppDataLocation)
        if not base:
            base = os.path.join(os.path.expanduser("~"), ".youtube-downloader")
        return os.path.join(base, "history.json")

    def _load_settings(self):
        s = self.settings
        lang = s.value("language", self.current_lang)
        if lang in LANGUAGES:
            self.current_lang = lang
        self.is_dark_mode = s.value("dark_mode", True, type=bool)
        mode = s.value("mode", self.mode_value)
        if mode in ("smart", "video", "audio"):
            self.mode_value = mode
        path = s.value("download_path", self.download_path)
        if path and os.path.isdir(path):
            self.download_path = path
        video = s.value("quality_video", self.selected_video)
        if video in VIDEO_QUALITIES:
            self.selected_video = video
        audio = s.value("quality_audio", self.selected_audio)
        if audio in AUDIO_QUALITIES:
            self.selected_audio = audio
        subs = s.value("subtitles", self.subtitle_choice)
        if subs in SUBTITLE_CHOICES:
            self.subtitle_choice = subs
        self.embed_subs = s.value("embed_subs", True, type=bool)
        self.cover_metadata = s.value("cover_metadata", True, type=bool)
        self.sponsorblock = s.value("sponsorblock", False, type=bool)
        self.advanced_open = s.value("advanced_open", False, type=bool)
        try:
            proxy = validate_proxy(s.value("proxy", ""))
        except ValueError:
            proxy = ""
        # A proxy with a password is never persisted (see Settings dialog).
        self.app_settings["proxy"] = "" if proxy_has_password(proxy) else proxy
        browser = s.value("cookies_browser", "")
        if browser in COOKIE_BROWSERS:
            self.app_settings["cookies_browser"] = browser
        self.app_settings["concurrent"] = max(
            1, min(5, s.value("concurrent", MAX_CONCURRENT_DOWNLOADS, type=int)))
        self.app_settings["speed_limit_kbps"] = max(
            0, s.value("speed_limit_kbps", 0, type=int))

    def _save_settings(self):
        s = self.settings
        s.setValue("language", self.current_lang)
        s.setValue("dark_mode", self.is_dark_mode)
        s.setValue("mode", self.mode_value)
        s.setValue("download_path", self.path_entry.text().strip()
                   if hasattr(self, "path_entry") else self.download_path)
        s.setValue("quality_video", self.selected_video)
        s.setValue("quality_audio", self.selected_audio)
        s.setValue("subtitles", self.subtitle_choice)
        s.setValue("embed_subs", self.embed_subs)
        s.setValue("cover_metadata", self.cover_metadata)
        s.setValue("sponsorblock", self.sponsorblock)
        s.setValue("advanced_open", self.advanced_open)
        proxy = self.app_settings.get("proxy", "")
        if proxy and not proxy_has_password(proxy):
            s.setValue("proxy", proxy)
        else:
            s.remove("proxy")
        s.setValue("cookies_browser", self.app_settings.get("cookies_browser", ""))
        s.setValue("concurrent", self.app_settings.get("concurrent", MAX_CONCURRENT_DOWNLOADS))
        s.setValue("speed_limit_kbps", self.app_settings.get("speed_limit_kbps", 0))
        s.sync()

    # -- window geometry ---------------------------------------------------
    # The window must open fully inside the *available* area (screen minus
    # taskbar). The old fixed 960x940 slid under the taskbar on 1080p and
    # scaled displays, so size/position are now derived from
    # availableGeometry() and the saved geometry is clamped on restore.

    def _restore_window_geometry(self):
        avail = _available_rect(self)
        # Never let the minimum itself exceed the available area.
        self.setMinimumSize(min(MIN_WINDOW_SIZE[0], avail[2]),
                            min(MIN_WINDOW_SIZE[1], avail[3]))
        saved = self.settings.value("window/geometry")
        restored = False
        if saved is not None:
            try:
                restored = bool(self.restoreGeometry(saved))
            except Exception:
                restored = False
        if restored:
            # Screen containing the restored centre, else primary; then
            # clamp fully inside that screen's available area (handles
            # resolution / taskbar / monitor changes since last run).
            centre = self.geometry().center()
            screen = QGuiApplication.screenAt(centre)
            if screen is not None:
                geo = screen.availableGeometry()
                avail = (geo.x(), geo.y(), geo.width(), geo.height())
            x, y, width, height = clamp_rect_to_available(
                self.x(), self.y(), self.width(), self.height(), avail)
            width, height = clamp_window_size(
                width, height, avail[2], avail[3])
            x, y, width, height = clamp_rect_to_available(
                x, y, width, height, avail)
            self.setGeometry(x, y, width, height)
        else:
            width, height = clamp_window_size(
                PREFERRED_WINDOW_SIZE[0], PREFERRED_WINDOW_SIZE[1],
                avail[2], avail[3])
            self.setGeometry(*centered_rect(width, height, avail))
        if self.settings.value("window/maximized", False, type=bool):
            self.setWindowState(self.windowState() | Qt.WindowMaximized)

    def _save_window_geometry(self):
        try:
            self.settings.setValue("window/geometry", self.saveGeometry())
            self.settings.setValue("window/maximized", self.isMaximized())
            self.settings.sync()
        except Exception:
            pass

    def _load_history(self):
        try:
            with open(self.history_path, encoding="utf-8") as handle:
                data = json.load(handle)
            return data[:HISTORY_CAP] if isinstance(data, list) else []
        except (OSError, ValueError):
            return []

    def _save_history(self):
        try:
            os.makedirs(os.path.dirname(self.history_path), exist_ok=True)
            tmp_path = self.history_path + ".tmp"
            with open(tmp_path, "w", encoding="utf-8") as handle:
                json.dump(self.history_entries, handle, ensure_ascii=False)
            os.replace(tmp_path, self.history_path)
        except OSError:
            pass  # history is a convenience, never block downloads on it

    def _record_history(self, item, status, title="", path=""):
        entry = {
            "id": uuid.uuid4().hex,
            "date": datetime.now().isoformat(timespec="seconds"),
            "title": title or item.get("title") or "",
            "url": item["url"],
            "mode": decide_mode(item),
            "quality": (item.get("quality_audio") if decide_mode(item) == "audio"
                        else item.get("quality_video")) or "",
            "path": path,
            "status": status,
        }
        self.history_entries = add_history_entry(self.history_entries, entry)
        self._save_history()

    # -- setup -------------------------------------------------------------

    def apply_system_font(self):
        # Bundled Vazirmatn in four real weights (Regular/Medium/SemiBold/
        # Bold). The old Regular-only font forced Qt to synthesize fake
        # bold, which rendered Persian text smeared and pixelated.
        families = load_bundled_fonts()
        family = "Vazirmatn" if "Vazirmatn" in families else (
            families[0] if families else "Segoe UI")
        font = QFont(family, 10)
        font.setFamilies([family, "Segoe UI", "Tahoma", "sans-serif"])
        font.setStyleStrategy(QFont.PreferAntialias)
        # Vertical-only hinting keeps Persian letterforms/joins intact
        # (full hinting distorts them) while baselines stay aligned.
        try:
            font.setHintingPreference(QFont.PreferVerticalHinting)
        except Exception:
            pass
        QApplication.setFont(font)

    def _card(self):
        card = GlowCard()
        if not hasattr(self, "_cards"):
            self._cards = []
        self._cards.append(card)
        layout = QVBoxLayout(card)
        layout.setContentsMargins(16, 10, 16, 11)
        layout.setSpacing(7)
        # No SetMinimumSize constraint: it pins an explicit minimum
        # height that goes stale when panels show/hide or fonts grow.
        # Fixed vertical policies on card + controls already make
        # minimumSizeHint == sizeHint, so rows cannot be squeezed.
        return card, layout

    def _card_header(self, layout, chip="violet"):
        header = QHBoxLayout()
        header.setSpacing(10)
        icon_lbl = QLabel()
        icon_lbl.setObjectName("IconChip")
        icon_lbl.setProperty("chip", chip)
        icon_lbl.setFixedSize(32, 32)
        icon_lbl.setAlignment(Qt.AlignCenter)
        title_lbl = QLabel()
        title_lbl.setObjectName("CardTitle")
        header.addWidget(icon_lbl)
        header.addWidget(title_lbl)
        header.addStretch()
        layout.addLayout(header)
        return icon_lbl, title_lbl, header

    def setup_ui(self):
        self.main_widget = AnimatedBackground()
        self.setCentralWidget(self.main_widget)
        self.main_layout = QVBoxLayout(self.main_widget)
        self.main_layout.setContentsMargins(24, 12, 24, 10)
        self.main_layout.setSpacing(10)

        # Header: title + history/settings/theme/language -------------------
        self.header_layout = QHBoxLayout()
        self.header_layout.setSpacing(8)
        self.title_container = QWidget()
        self.title_container.setObjectName("PlainFrame")
        # Brand group is physically anchored on the left in both
        # languages: logo left of the text even in the RTL Persian UI,
        # so the header does not flip the logo next to the buttons.
        self.title_container.setLayoutDirection(Qt.LeftToRight)
        hero_layout = QHBoxLayout(self.title_container)
        hero_layout.setContentsMargins(0, 0, 0, 0)
        hero_layout.setSpacing(8)
        self.hero_logo = HeroLogo()
        hero_layout.addWidget(self.hero_logo, 0, Qt.AlignVCenter)
        title_text = QWidget()
        title_text.setObjectName("PlainFrame")
        self.title_text = title_text
        title_vbox = QVBoxLayout(title_text)
        title_vbox.setContentsMargins(0, 1, 0, 1)
        title_vbox.setSpacing(2)
        self.title_lbl = QLabel()
        self.title_lbl.setObjectName("HeaderTitle")
        # Both lines share the left edge beside the logo, and
        # fit_header_fonts() sizes them (larger bold title, smaller
        # subtitle) so their rendered widths — and therefore right
        # edges — match exactly: neither line longer than the other.
        # AlignAbsolute: plain AlignLeft is the *leading* edge, which
        # is the right side for Persian and would push the text away
        # from the logo toward the buttons.
        self.title_lbl.setAlignment(
            Qt.AlignAbsolute | Qt.AlignLeft | Qt.AlignVCenter)
        self.subtitle_lbl = QLabel()
        self.subtitle_lbl.setObjectName("HeaderSubtitle")
        self.subtitle_lbl.setAlignment(
            Qt.AlignAbsolute | Qt.AlignLeft | Qt.AlignVCenter)
        # Let the title shrink/clip at narrow widths instead of pushing
        # the top-bar buttons off-screen.
        for _lbl in (self.title_lbl, self.subtitle_lbl):
            _lbl.setMinimumWidth(0)
            _lbl.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        title_text.setMinimumWidth(0)
        # Compact header: logo (56) and smaller title+subtitle, still
        # tall enough for Vazirmatn's line metrics so descenders of
        # the Persian subtitle are never cut at the bottom.
        title_text.setMinimumHeight(64)
        self.title_container.setMinimumWidth(0)
        self.title_container.setMinimumHeight(68)
        self.title_container.setSizePolicy(
            QSizePolicy.Expanding, QSizePolicy.Fixed)
        title_vbox.addWidget(self.title_lbl)
        title_vbox.addWidget(self.subtitle_lbl)
        hero_layout.addWidget(title_text, 0, Qt.AlignVCenter)

        self.controls_layout = QHBoxLayout()
        self.controls_layout.setSpacing(8)
        self.history_btn = QPushButton()
        self.history_btn.setObjectName("TopBarBtn")
        self.history_btn.setCursor(Qt.PointingHandCursor)
        self.history_btn.clicked.connect(self.open_history)
        self.settings_btn = QPushButton()
        self.settings_btn.setObjectName("TopBarBtn")
        self.settings_btn.setCursor(Qt.PointingHandCursor)
        self.settings_btn.clicked.connect(self.open_settings)
        self.theme_btn = QPushButton()
        self.theme_btn.setObjectName("TopBarBtn")
        self.theme_btn.setCursor(Qt.PointingHandCursor)
        self.theme_btn.clicked.connect(self.toggle_theme)
        self.lang_btn = QPushButton()
        self.lang_btn.setObjectName("TopBarBtn")
        self.lang_btn.setCursor(Qt.PointingHandCursor)
        self.lang_btn.clicked.connect(self.toggle_language)
        for btn in (self.history_btn, self.settings_btn, self.theme_btn, self.lang_btn):
            self.controls_layout.addWidget(btn)
        self.main_layout.addLayout(self.header_layout)

        # Scrollable column of cards ----------------------------------------
        self.scroll_area = QScrollArea()
        self.scroll_area.setObjectName("MainScroll")
        self.scroll_area.setWidgetResizable(True)
        self.scroll_area.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.scroll_area.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        self.scroll_area.setFrameShape(QScrollArea.NoFrame)
        self.scroll_area.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        scroll_content = QWidget()
        scroll_content.setObjectName("PlainFrame")
        # Content keeps its full minimum height; when it exceeds the
        # viewport the area scrolls instead of compressing the cards.
        scroll_content.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Minimum)
        self.scroll_content = scroll_content
        column = QVBoxLayout(scroll_content)
        column.setContentsMargins(2, 2, 12, 4)
        column.setSpacing(10)
        self.scroll_area.setWidget(scroll_content)
        self.main_layout.addWidget(self.scroll_area, 1)

        # URL card (+ preview) ------------------------------------------------
        self.url_card, url_layout = self._card()
        self.url_icon_lbl, self.url_title, _ = self._card_header(url_layout, "blue")
        url_input_layout = QHBoxLayout()
        url_input_layout.setSpacing(10)
        self.paste_btn = QPushButton()
        self.paste_btn.setObjectName("PasteButton")
        self.paste_btn.setCursor(Qt.PointingHandCursor)
        self.paste_btn.clicked.connect(self.paste_url)
        self.url_entry = QLineEdit()
        self.url_entry.setPlaceholderText("https://youtube.com/watch?v=...")
        self.url_entry.setLayoutDirection(Qt.LeftToRight)
        self.url_entry.returnPressed.connect(self.start_download)
        self.url_entry.textChanged.connect(self._on_url_changed)
        url_input_layout.addWidget(self.paste_btn)
        url_input_layout.addWidget(self.url_entry, 1)
        url_layout.addLayout(url_input_layout)

        # Preview panel (hidden until a valid URL is entered)
        self.preview_panel = QWidget()
        self.preview_panel.setObjectName("PlainFrame")
        self.preview_panel.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        preview_layout = QHBoxLayout(self.preview_panel)
        preview_layout.setContentsMargins(0, 2, 0, 2)
        preview_layout.setSpacing(14)
        self.preview_thumb = QLabel()
        self.preview_thumb.setObjectName("PreviewThumb")
        self.preview_thumb.setFixedSize(156, 88)
        self.preview_thumb.setAlignment(Qt.AlignCenter)
        preview_layout.addWidget(self.preview_thumb, 0, Qt.AlignVCenter)
        preview_text = QVBoxLayout()
        preview_text.setSpacing(4)
        self.preview_title = QLabel()
        self.preview_title.setObjectName("PreviewTitle")
        # Single line + eliding: wrapped labels report a size
        # hint for a narrow width and inflate/clip the panel.
        self.preview_title.setWordWrap(False)
        self.preview_meta = QLabel()
        self.preview_meta.setObjectName("PreviewMeta")
        # Single line + eliding: wrapped labels report a size
        # hint for a narrow width and inflate/clip the panel.
        self.preview_meta.setWordWrap(False)
        self.preview_status = QLabel()
        self.preview_status.setObjectName("PreviewStatus")
        # Single line + eliding: wrapped labels report a size
        # hint for a narrow width and inflate/clip the panel.
        self.preview_status.setWordWrap(False)
        preview_text.addWidget(self.preview_title)
        preview_text.addWidget(self.preview_meta)
        preview_text.addWidget(self.preview_status)
        playlist_row = QHBoxLayout()
        playlist_row.setSpacing(10)
        self.choose_items_btn = QPushButton()
        self.choose_items_btn.setObjectName("SecondaryButtonInline")
        self.choose_items_btn.setCursor(Qt.PointingHandCursor)
        self.choose_items_btn.clicked.connect(self.open_playlist_picker)
        self.choose_items_btn.hide()
        self.items_selected_lbl = QLabel()
        self.items_selected_lbl.setObjectName("PreviewMeta")
        playlist_row.addWidget(self.choose_items_btn)
        playlist_row.addWidget(self.items_selected_lbl)
        playlist_row.addStretch()
        preview_text.addLayout(playlist_row)
        preview_text.addStretch()
        preview_layout.addLayout(preview_text, 1)
        self.preview_panel.hide()
        url_layout.addWidget(self.preview_panel)

        action_row = QHBoxLayout()
        action_row.setSpacing(10)
        self.add_queue_btn = QPushButton()
        self.add_queue_btn.setObjectName("SecondaryButtonInline")
        self.add_queue_btn.setCursor(Qt.PointingHandCursor)
        self.add_queue_btn.clicked.connect(self.add_to_queue)
        self.start_sched_btn = QPushButton()
        self.start_sched_btn.setObjectName("SchedActionButtonInline")
        self.start_sched_btn.setCursor(Qt.PointingHandCursor)
        self.start_sched_btn.clicked.connect(self.toggle_scheduler)
        # The queue badge itself opens the queue (no separate button).
        self.queue_badge = QPushButton()
        self.queue_badge.setObjectName("QueueBadge")
        self.queue_badge.setCursor(Qt.PointingHandCursor)
        self.queue_badge.clicked.connect(self.open_queue_popup)
        action_row.addWidget(self.add_queue_btn, 1)
        action_row.addWidget(self.start_sched_btn, 1)
        action_row.addWidget(self.queue_badge)
        url_layout.addLayout(action_row)

        # Scheduler time picker: revealed only when scheduling is engaged.
        self.sched_panel = QWidget()
        self.sched_panel.setObjectName("PlainFrame")
        self.sched_panel.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        sched_layout = QHBoxLayout(self.sched_panel)
        sched_layout.setContentsMargins(0, 0, 0, 0)
        sched_layout.setSpacing(10)
        self.time_edit = QTimeEdit()
        self.time_edit.setObjectName("InlineTime")
        self.time_edit.setTime(datetime.now().time())
        self.time_edit.setLayoutDirection(Qt.LeftToRight)
        self.time_edit.setAlignment(Qt.AlignCenter)
        sched_layout.addWidget(self.time_edit, 1)
        sched_layout.addStretch(2)
        self.sched_panel.setMaximumHeight(0)
        self.sched_panel.hide()
        url_layout.addWidget(self.sched_panel)
        column.addWidget(self.url_card)

        # Compact output-path row ---------------------------------------------
        self.path_card, path_layout = self._card()
        path_row = QHBoxLayout()
        path_row.setSpacing(10)
        self.path_icon_lbl = QLabel()
        self.path_icon_lbl.setObjectName("IconChip")
        self.path_icon_lbl.setProperty("chip", "amber")
        self.path_icon_lbl.setFixedSize(32, 32)
        self.path_icon_lbl.setAlignment(Qt.AlignCenter)
        self.path_title = QLabel()
        self.path_title.setObjectName("CardTitle")
        self.path_entry = QLineEdit(self.download_path)
        self.path_entry.setReadOnly(True)
        self.path_entry.setLayoutDirection(Qt.LeftToRight)
        self.change_path_btn = QPushButton()
        self.change_path_btn.setCursor(Qt.PointingHandCursor)
        self.change_path_btn.clicked.connect(self.choose_directory)
        path_row.addWidget(self.path_icon_lbl)
        path_row.addWidget(self.path_title)
        path_row.addWidget(self.path_entry, 1)
        path_row.addWidget(self.change_path_btn)
        path_layout.addLayout(path_row)
        column.addWidget(self.path_card)

        # Mode (segmented) + quality card --------------------------------------
        self.mode_card, mode_layout = self._card()
        self.struct_icon_lbl, self.structure_title, _ = self._card_header(mode_layout, "violet")
        segment_row = QHBoxLayout()
        segment_row.setSpacing(8)
        self.mode_buttons = {}
        self.mode_group = QButtonGroup(self)
        self.mode_group.setExclusive(True)
        for value in ("smart", "video", "audio"):
            btn = QPushButton()
            btn.setObjectName("SegmentBtn")
            btn.setCheckable(True)
            btn.setCursor(Qt.PointingHandCursor)
            btn.clicked.connect(lambda _c=False, v=value: self.set_mode(v))
            self.mode_group.addButton(btn)
            self.mode_buttons[value] = btn
            segment_row.addWidget(btn, 1)
        mode_layout.addLayout(segment_row)

        self.auto_hint_lbl = QLabel()
        self.auto_hint_lbl.setObjectName("AutoHint")
        self.auto_hint_lbl.setWordWrap(True)
        mode_layout.addWidget(self.auto_hint_lbl)

        quality_header = QHBoxLayout()
        quality_header.setSpacing(10)
        self.qual_icon_lbl = QLabel()
        self.qual_icon_lbl.setObjectName("IconChip")
        self.qual_icon_lbl.setProperty("chip", "pink")
        self.qual_icon_lbl.setFixedSize(32, 32)
        self.qual_icon_lbl.setAlignment(Qt.AlignCenter)
        self.quality_title = QLabel()
        self.quality_title.setObjectName("CardTitle")
        quality_header.addWidget(self.qual_icon_lbl)
        quality_header.addWidget(self.quality_title)
        quality_header.addStretch()
        mode_layout.addLayout(quality_header)

        self.video_frame = QWidget()
        self.video_frame.setObjectName("PlainFrame")
        v_qual_layout = QHBoxLayout(self.video_frame)
        v_qual_layout.setContentsMargins(0, 0, 0, 0)
        v_qual_layout.setSpacing(8)
        self.v_buttons = {}
        for value in VIDEO_QUALITIES:
            btn = QPushButton()
            btn.setObjectName("QualButton")
            btn.setCheckable(True)
            btn.setCursor(Qt.PointingHandCursor)
            btn.setMinimumHeight(48)
            btn.clicked.connect(lambda _c=False, v=value: self.select_quality(v, "video"))
            v_qual_layout.addWidget(btn, 1)
            self.v_buttons[value] = btn
        mode_layout.addWidget(self.video_frame)

        self.audio_frame = QWidget()
        self.audio_frame.setObjectName("PlainFrame")
        a_qual_layout = QHBoxLayout(self.audio_frame)
        a_qual_layout.setContentsMargins(0, 0, 0, 0)
        a_qual_layout.setSpacing(8)
        self.a_buttons = {}
        for value in AUDIO_QUALITIES:
            btn = QPushButton(value)
            btn.setObjectName("QualButton")
            btn.setCheckable(True)
            btn.setCursor(Qt.PointingHandCursor)
            btn.setMinimumHeight(50)
            btn.clicked.connect(lambda _c=False, v=value: self.select_quality(v, "audio"))
            a_qual_layout.addWidget(btn, 1)
            self.a_buttons[value] = btn
        mode_layout.addWidget(self.audio_frame)
        column.addWidget(self.mode_card)
        self.select_quality(self.selected_video, "video", save=False)
        self.select_quality(self.selected_audio, "audio", save=False)

        # Advanced options (collapsible) ---------------------------------------
        self.advanced_card, adv_layout = self._card()
        adv_header = QHBoxLayout()
        adv_header.setSpacing(10)
        self.adv_icon_lbl = QLabel()
        self.adv_icon_lbl.setObjectName("IconChip")
        self.adv_icon_lbl.setProperty("chip", "green")
        self.adv_icon_lbl.setFixedSize(32, 32)
        self.adv_icon_lbl.setAlignment(Qt.AlignCenter)
        self.advanced_toggle_btn = QPushButton()
        self.advanced_toggle_btn.setObjectName("AdvancedToggle")
        self.advanced_toggle_btn.setCursor(Qt.PointingHandCursor)
        self.advanced_toggle_btn.setCheckable(True)
        self.advanced_toggle_btn.setChecked(self.advanced_open)
        self.advanced_toggle_btn.toggled.connect(self._toggle_advanced)
        adv_header.addWidget(self.adv_icon_lbl)
        adv_header.addWidget(self.advanced_toggle_btn, 1)
        adv_layout.addLayout(adv_header)

        self.advanced_body = QWidget()
        self.advanced_body.setObjectName("PlainFrame")
        self.advanced_body.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        adv_body_layout = QVBoxLayout(self.advanced_body)
        adv_body_layout.setContentsMargins(0, 4, 0, 2)
        adv_body_layout.setSpacing(11)

        subs_row = QHBoxLayout()
        subs_row.setSpacing(10)
        self.subs_label = QLabel()
        self.subs_combo = QComboBox()
        for value in SUBTITLE_CHOICES:
            self.subs_combo.addItem("", value)
        self.subs_combo.setCurrentIndex(SUBTITLE_CHOICES.index(self.subtitle_choice))
        self.subs_combo.currentIndexChanged.connect(self._on_subtitle_changed)
        self.embed_subs_check = QCheckBox()
        self.embed_subs_check.setChecked(self.embed_subs)
        self.embed_subs_check.setEnabled(self.subtitle_choice != "none")
        self.embed_subs_check.toggled.connect(self._on_advanced_changed)
        subs_row.addWidget(self.subs_label)
        subs_row.addWidget(self.subs_combo, 1)
        subs_row.addWidget(self.embed_subs_check)
        adv_body_layout.addLayout(subs_row)

        checks_row = QHBoxLayout()
        checks_row.setSpacing(18)
        self.cover_check = QCheckBox()
        self.cover_check.setChecked(self.cover_metadata)
        self.cover_check.toggled.connect(self._on_advanced_changed)
        self.sponsor_check = QCheckBox()
        self.sponsor_check.setChecked(self.sponsorblock)
        self.sponsor_check.toggled.connect(self._on_advanced_changed)
        checks_row.addWidget(self.cover_check)
        checks_row.addWidget(self.sponsor_check)
        checks_row.addStretch()
        adv_body_layout.addLayout(checks_row)

        trim_row = QHBoxLayout()
        trim_row.setSpacing(10)
        self.trim_label = QLabel()
        self.trim_start_edit = QLineEdit()
        self.trim_start_edit.setLayoutDirection(Qt.LeftToRight)
        self.trim_start_edit.setAlignment(Qt.AlignCenter)
        self.trim_end_edit = QLineEdit()
        self.trim_end_edit.setLayoutDirection(Qt.LeftToRight)
        self.trim_end_edit.setAlignment(Qt.AlignCenter)
        trim_row.addWidget(self.trim_label)
        trim_row.addWidget(self.trim_start_edit, 1)
        trim_row.addWidget(self.trim_end_edit, 1)
        adv_body_layout.addLayout(trim_row)
        self.trim_note_lbl = QLabel()
        self.trim_note_lbl.setObjectName("MutedLabel")
        self.trim_note_lbl.setWordWrap(True)
        adv_body_layout.addWidget(self.trim_note_lbl)

        self.advanced_body.setVisible(self.advanced_open)
        adv_layout.addWidget(self.advanced_body)
        column.addWidget(self.advanced_card)
        column.addStretch()

        # Monitor card (fixed, with compact pause/stop) -------------------------
        self.prog_card, prog_layout = self._card()
        self.mon_icon_lbl, self.monitor_title, mon_header = self._card_header(prog_layout, "green")
        self.pause_btn = QPushButton()
        self.pause_btn.setObjectName("CompactPause")
        self.pause_btn.setCursor(Qt.PointingHandCursor)
        self.pause_btn.setEnabled(False)
        self.pause_btn.clicked.connect(self.toggle_pause)
        self.stop_btn = QPushButton()
        self.stop_btn.setObjectName("CompactStop")
        self.stop_btn.setCursor(Qt.PointingHandCursor)
        self.stop_btn.setEnabled(False)
        self.stop_btn.clicked.connect(self.stop_download)
        mon_header.addWidget(self.pause_btn)
        mon_header.addWidget(self.stop_btn)
        info_layout = QHBoxLayout()
        self.speed_label = QLabel()
        self.speed_label.setObjectName("SpeedLabel")
        self.speed_label.setWordWrap(True)
        self.percent_label = QLabel("0%")
        self.percent_label.setObjectName("PercentLabel")
        self.equalizer = EqualizerWidget()
        info_layout.addWidget(self.speed_label, 1)
        info_layout.addWidget(self.equalizer, 0, Qt.AlignVCenter)
        info_layout.addWidget(self.percent_label)
        prog_layout.addLayout(info_layout)
        self.progress_bar = AnimatedProgressBar()
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(0)
        self.progress_bar.setTextVisible(False)
        self.progress_bar.setFixedHeight(16)
        prog_layout.addWidget(self.progress_bar)
        self.main_layout.addWidget(self.prog_card)

        # Primary action + footer ------------------------------------------------
        self.download_btn = QPushButton()
        self.download_btn.setObjectName("DownloadButton")
        self.download_btn.setCursor(Qt.PointingHandCursor)
        self.download_btn.clicked.connect(self.start_download)
        self.main_layout.addWidget(self.download_btn)

        footer = QHBoxLayout()
        footer.setSpacing(6)
        self.github_btn = QPushButton()
        self.github_btn.setObjectName("FooterBtn")
        self.github_btn.setFixedSize(26, 26)
        self.github_btn.setCursor(Qt.PointingHandCursor)
        self.github_btn.setToolTip("GitHub")
        self.github_btn.clicked.connect(
            lambda: QDesktopServices.openUrl(QUrl("https://github.com/AbadanVpn"))
        )
        self.telegram_btn = QPushButton()
        self.telegram_btn.setObjectName("FooterBtn")
        self.telegram_btn.setFixedSize(26, 26)
        self.telegram_btn.setCursor(Qt.PointingHandCursor)
        self.telegram_btn.setToolTip("Telegram")
        self.telegram_btn.clicked.connect(
            lambda: QDesktopServices.openUrl(QUrl("https://t.me/abadanvpn"))
        )
        self.footer_lbl = QLabel()
        self.footer_lbl.setObjectName("FooterLabel")
        footer.addWidget(self.github_btn)
        footer.addWidget(self.telegram_btn)
        footer.addWidget(self.footer_lbl)
        footer.addStretch()
        self.main_layout.addLayout(footer)

        # Explicit minimum heights everywhere (see ensure_control_heights):
        # without them, scaled Windows displays squeeze rows and clip text.
        ensure_control_heights(self.main_widget)

        for btn in (self.pause_btn, self.stop_btn):
            btn.installEventFilter(self)


    def _fit_header_text(self):
        """Size title/subtitle fonts so both lines are equally wide.

        Runs on init, language change and theme change; measuring
        with the live font metrics keeps the right edges aligned on
        Windows/scaled displays too, not just on this machine.
        """
        title = getattr(self, "_header_title_text", "")
        subtitle = getattr(self, "_header_subtitle_text", "")
        if not title or not subtitle or not hasattr(self, "title_lbl"):
            return
        family = QApplication.font().family() or "Vazirmatn"
        title_font, subtitle_font, widths, sizes = fit_header_fonts(
            title, subtitle, family=family)
        for label, font, px in ((self.title_lbl, title_font, sizes[0]),
                                (self.subtitle_lbl, subtitle_font, sizes[1])):
            label.setFont(font)
            # The global QWidget stylesheet rule sets font-size: 13px
            # and would override setFont(); a per-label stylesheet
            # size wins over it (word spacing from the font survives).
            label.setStyleSheet(f"font-size: {px}px;")
        self._header_text_widths = widths
        self._header_text_sizes = sizes
        # Minimum heights from the fitted metrics (+ breathing room)
        # so the larger title's descenders are never clipped.
        heights = []
        for label, font in ((self.title_lbl, title_font),
                            (self.subtitle_lbl, subtitle_font)):
            height = math.ceil(QFontMetricsF(font).height()) + 6
            label.setMinimumHeight(height)
            heights.append(height)
        # vbox margins (1+1) + spacing (2) around the two lines.
        text_height = sum(heights) + 4
        self.title_text.setMinimumHeight(text_height)
        self.title_container.setMinimumHeight(max(68, text_height))
        for widget in (self.title_lbl, self.subtitle_lbl,
                       self.title_text, self.title_container):
            widget.updateGeometry()

    def apply_styles(self):
        self.setStyleSheet(build_stylesheet(self.is_dark_mode))
        if hasattr(self, "main_widget"):
            ensure_control_heights(self.main_widget)
            self._fit_header_text()
            self._fit_wrapped_labels()
            for card in getattr(self, "_cards", []):
                card.updateGeometry()
            if hasattr(self, "scroll_content"):
                self.scroll_content.updateGeometry()
        for widget in (self.main_widget, self.hero_logo, self.equalizer,
                       self.progress_bar):
            widget.set_dark(self.is_dark_mode)
        for card in getattr(self, "_cards", []):
            card.set_dark(self.is_dark_mode)

    # -- animated state feedback --------------------------------------------

    def _set_visual_state(self, state):
        """Drive logo/equalizer/progress animation from download state."""
        self.hero_logo.set_state(state)
        self.equalizer.set_mode(
            "running" if state == "downloading"
            else "paused" if state == "paused" else "idle"
        )
        self.progress_bar.set_active(state == "downloading")

    def _flash_visual_state(self, state, milliseconds=2600):
        self._set_visual_state(state)
        QTimer.singleShot(
            milliseconds,
            lambda: self._set_visual_state("idle") if not self.active_items else None,
        )

    def _shake_url_entry(self):
        entry = self.url_entry
        entry.setProperty("error", "true")
        entry.style().unpolish(entry)
        entry.style().polish(entry)
        origin = entry.pos()
        anim = QPropertyAnimation(entry, b"pos", self)
        anim.setDuration(360)
        anim.setEasingCurve(QEasingCurve.OutQuad)
        for t, dx in ((0.0, 0), (0.2, -9), (0.4, 8), (0.6, -5), (0.8, 3), (1.0, 0)):
            anim.setKeyValueAt(t, QPoint(origin.x() + dx, origin.y()))
        anim.finished.connect(lambda: entry.move(origin))
        anim.start(QPropertyAnimation.DeleteWhenStopped)
        QTimer.singleShot(1600, lambda: self._clear_url_error())

    def _clear_url_error(self):
        self.url_entry.setProperty("error", "false")
        self.url_entry.style().unpolish(self.url_entry)
        self.url_entry.style().polish(self.url_entry)

    def _pop_queue_badge(self):
        # Brief accent flash. (Was a QGraphicsDropShadowEffect glow;
        # graphics effects inside the scroll area clip on Windows.)
        self.queue_badge.setStyleSheet(
            "border: 2px solid #7c6cff; color: #7c6cff;")
        QTimer.singleShot(650, lambda: self.queue_badge.setStyleSheet(""))

    def eventFilter(self, watched, event):
        # Action-button icons turn white on hover (button fills with colour).
        if watched in (getattr(self, "pause_btn", None),
                       getattr(self, "stop_btn", None)):
            if event.type() in (QEvent.Enter, QEvent.Leave):
                self._hovered_action = watched if event.type() == QEvent.Enter else None
                self.refresh_icons()
        return super().eventFilter(watched, event)

    def toggle_theme(self):
        self.is_dark_mode = not self.is_dark_mode
        self.apply_styles()
        self.update_language_ui()
        self._save_settings()

    def toggle_language(self):
        self.current_lang = "en" if self.current_lang == "fa" else "fa"
        self.update_language_ui()
        self.update_badge()
        self._save_settings()

    def refresh_icons(self):
        icon_color = "#f4f6fb" if self.is_dark_mode else "#131722"
        accent = "#7c6cff" if self.is_dark_mode else "#6a58e8"
        muted = "#98a2b8" if self.is_dark_mode else "#5b657a"
        self.github_btn.setIcon(svg_icon(icons.GITHUB_SVG, muted, 16))
        self.telegram_btn.setIcon(svg_icon(icons.TELEGRAM_SVG, "#229ed9", 16))
        self.lang_btn.setIcon(svg_icon(icons.LANGUAGE_SVG, icon_color, 16))
        self.history_btn.setIcon(svg_icon(icons.HISTORY_SVG, icon_color, 16))
        self.settings_btn.setIcon(svg_icon(icons.SETTINGS_SVG, icon_color, 16))
        theme_svg = icons.SUN_SVG if self.is_dark_mode else icons.MOON_SVG
        self.theme_btn.setIcon(svg_icon(theme_svg, icon_color, 16))
        self.url_icon_lbl.setPixmap(svg_icon(icons.LINK_SVG, "#3b82f6", 18).pixmap(18, 18))
        self.paste_btn.setIcon(svg_icon(icons.CLIPBOARD_SVG, accent, 16))
        self.path_icon_lbl.setPixmap(svg_icon(icons.FOLDER_SVG, "#f59e0b", 18).pixmap(18, 18))
        self.change_path_btn.setIcon(svg_icon(icons.FOLDER_OPEN_SVG, icon_color, 16))
        self.struct_icon_lbl.setPixmap(svg_icon(icons.SETTINGS_SVG, accent, 18).pixmap(18, 18))
        self.qual_icon_lbl.setPixmap(svg_icon(icons.TRANSFORM_SVG, "#ec4899", 18).pixmap(18, 18))
        self.adv_icon_lbl.setPixmap(svg_icon(icons.BOLT_SVG, "#10b981", 18).pixmap(18, 18))
        self.mon_icon_lbl.setPixmap(svg_icon(icons.ACTIVITY_SVG, "#10b981", 18).pixmap(18, 18))
        self.add_queue_btn.setIcon(svg_icon(icons.PLUS_SVG, accent, 15))
        self.queue_badge.setIcon(svg_icon(icons.LIST_SVG, accent, 15))
        self.start_sched_btn.setIcon(svg_icon(icons.CLOCK_SVG, accent, 15))
        self.choose_items_btn.setIcon(svg_icon(icons.LIST_SVG, accent, 15))
        self.advanced_toggle_btn.setIcon(svg_icon(icons.CHEVRON_SVG, muted, 16))
        self.advanced_toggle_btn.setIconSize(QSize(16, 16))
        hovered = getattr(self, "_hovered_action", None)
        disabled = "#5b657a" if self.is_dark_mode else "#9aa4b8"
        stop_color = "#ffffff" if hovered is self.stop_btn and self.stop_btn.isEnabled() \
            else "#f87171" if self.stop_btn.isEnabled() else disabled
        pause_color = "#ffffff" if hovered is self.pause_btn and self.pause_btn.isEnabled() \
            else "#fbbf24" if self.pause_btn.isEnabled() else disabled
        self.stop_btn.setIcon(svg_icon(icons.PLAYER_STOP_SVG, stop_color, 15))
        pause_svg = icons.PLAYER_PLAY_SVG if self.is_paused else icons.PLAYER_PAUSE_SVG
        self.pause_btn.setIcon(svg_icon(pause_svg, pause_color, 15))
        download_color = "#ffffff" if self.download_btn.isEnabled() else disabled
        self.download_btn.setIcon(svg_icon(icons.DOWNLOAD_SVG, download_color, 19))

    def update_language_ui(self):
        ln = LANGUAGES[self.current_lang]
        self.main_widget.setLayoutDirection(
            Qt.RightToLeft if self.current_lang == "fa" else Qt.LeftToRight
        )
        self.setWindowTitle(ln["title"])
        self._header_title_text = ln["title"]
        self._header_subtitle_text = ln["subtitle"]
        self.title_lbl.setText(ln["title"])
        self.subtitle_lbl.setText(ln["subtitle"])
        self.title_lbl.setToolTip(ln["title"])
        self.subtitle_lbl.setToolTip(ln["subtitle"])
        self.lang_btn.setText("فارسی" if self.current_lang == "en" else "English")
        self.history_btn.setText(ln["history"])
        self.settings_btn.setText(ln["settings"])
        self.auto_hint_lbl.setText(ln["auto_hint"])
        self.url_title.setText(ln["url_title"])
        self.path_title.setText(ln["path_title"])
        self.change_path_btn.setText(ln["change_path"])
        self.structure_title.setText(ln["structure_title"])
        self.mode_buttons["smart"].setText(ln["mode_smart"])
        self.mode_buttons["video"].setText(ln["mode_video"])
        self.mode_buttons["audio"].setText(ln["mode_audio"])
        self.quality_title.setText(ln["quality_title"])
        self.monitor_title.setText(ln["monitor_title"])
        self.download_btn.setText(ln["download_btn"])
        self.stop_btn.setText(ln["stop_btn"])
        self.pause_btn.setText(ln["resume_btn"] if self.is_paused else ln["pause_btn"])
        self.paste_btn.setToolTip(ln["paste"])
        self.add_queue_btn.setText(ln["add_queue"])
        self.choose_items_btn.setText(ln["choose_items"])
        self.start_sched_btn.setText(
            ln["cancel_sched"] if self.is_scheduler_running else ln["start_sched"]
        )
        self.theme_btn.setText(ln["light_mode_text"] if self.is_dark_mode else ln["dark_mode_text"])
        self.advanced_toggle_btn.setText(ln["advanced"])
        self.subs_label.setText(ln["subtitles"])
        for index, value in enumerate(SUBTITLE_CHOICES):
            self.subs_combo.setItemText(index, ln[f"subs_{value}"])
        self.embed_subs_check.setText(ln["embed_subs"])
        self.cover_check.setText(ln["cover_meta"])
        self.sponsor_check.setText(ln["sponsorblock"])
        self.trim_label.setText(ln["trim"])
        self.trim_start_edit.setPlaceholderText(ln["trim_start"])
        self.trim_end_edit.setPlaceholderText(ln["trim_end"])
        self.trim_note_lbl.setText(ln["trim_note"])
        self.footer_lbl.setText(ln["footer_text"])
        align = Qt.AlignRight if self.current_lang == "fa" else Qt.AlignLeft
        for label in (self.preview_title, self.preview_meta, self.preview_status):
            label.setAlignment(align | Qt.AlignVCenter)
        self._refresh_quality_labels()
        if self.current_preview and self.preview_url == self.url_entry.text().strip():
            self._apply_preview(self.current_preview, keep_selection=True)
        if not self.active_items and not self.is_scheduler_running:
            self.speed_label.setText(ln["ready"])

        # Rebuild the header so title/controls sit on the correct side.
        while self.header_layout.count():
            self.header_layout.takeAt(0)
        # Title container takes the stretch (its labels clip gracefully
        # at narrow widths) so the buttons never get pushed off-screen.
        # Fixed breathing gap (>=24px with layout spacing) between the
        # compact title/logo group and the language button, both ways.
        header_gap = QSpacerItem(20, 1, QSizePolicy.Fixed, QSizePolicy.Minimum)
        if self.current_lang == "fa":
            self.header_layout.addLayout(self.controls_layout)
            self.header_layout.addItem(header_gap)
            self.header_layout.addWidget(self.title_container, 1)
        else:
            self.header_layout.addWidget(self.title_container, 1)
            self.header_layout.addItem(header_gap)
            self.header_layout.addLayout(self.controls_layout)
        # Header widgets only join the main tree here, so (re)apply the
        # anti-clipping minimum heights now that they are reachable.
        ensure_control_heights(self.main_widget)
        # Equal-width header lines for the new language's strings.
        self._fit_header_text()
        self._fit_wrapped_labels()
        self.refresh_icons()

    def _refresh_quality_labels(self):
        """Quality pill labels, with approx. sizes when a preview is loaded."""
        qualities = {}
        if self.current_preview and self.current_preview.get("kind") == "video":
            qualities = self.current_preview.get("qualities") or {}
        for value, btn in self.v_buttons.items():
            label = value + VIDEO_QUALITY_SUFFIX.get(value, "")
            if value in qualities and qualities[value]:
                label += "\n~" + format_size(qualities[value])
            btn.setText(label)

    def set_mode(self, value, save=True):
        if value not in ("smart", "video", "audio"):
            value = "video"
        self.mode_value = value
        for key, btn in self.mode_buttons.items():
            btn.setChecked(key == value)
        self.update_mode_ui()
        if save:
            self._save_settings()

    def update_mode_ui(self, *_args):
        self.auto_hint_lbl.setVisible(self.mode_value == "smart")
        self.video_frame.setVisible(self.mode_value == "video")
        self.audio_frame.setVisible(self.mode_value == "audio")
        self.quality_title.setVisible(self.mode_value != "smart")
        self.qual_icon_lbl.setVisible(self.mode_value != "smart")

    def select_quality(self, value, mode, save=True):
        buttons = self.v_buttons if mode == "video" else self.a_buttons
        for btn_value, btn in buttons.items():
            btn.setChecked(btn_value == value)
            # No QGraphicsDropShadowEffect glow: graphics effects inside
            # the scroll area clip/mis-paint on Windows. The checked
            # stylesheet state already highlights the selection.
        if mode == "video":
            self.selected_video = value
        else:
            self.selected_audio = value
        if save and hasattr(self, "settings"):
            self._save_settings()

    def choose_directory(self):
        path = QFileDialog.getExistingDirectory(
            self, LANGUAGES[self.current_lang]["path_title"], self.path_entry.text()
        )
        if path:
            self.path_entry.setText(path)
            self.download_path = path
            self._save_settings()

    def paste_url(self):
        text = QApplication.clipboard().text().strip()
        if text:
            self.url_entry.setText(text.splitlines()[0].strip())

    # -- advanced options / settings / history --------------------------------

    def _toggle_advanced(self, checked):
        self.advanced_open = checked
        self.advanced_body.setVisible(checked)
        # Collapsed = header only (no empty strip); expanded = full body.
        # Force the card/scroll content to recompute their minimums.
        self.advanced_card.updateGeometry()
        self.scroll_content.updateGeometry()
        self._save_settings()

    def _on_subtitle_changed(self, _index):
        self.subtitle_choice = self.subs_combo.currentData() or "none"
        self.embed_subs_check.setEnabled(self.subtitle_choice != "none")
        self._save_settings()

    def _on_advanced_changed(self, *_args):
        self.embed_subs = self.embed_subs_check.isChecked()
        self.cover_metadata = self.cover_check.isChecked()
        self.sponsorblock = self.sponsor_check.isChecked()
        self._save_settings()

    def open_settings(self):
        dialog = SettingsDialog(
            self, self.current_lang, self.is_dark_mode, dict(self.app_settings))
        if dialog.exec() == QDialog.Accepted:
            self.app_settings.update(dialog.values())
            self._save_settings()
            # Proxy/cookies may change preview results: refetch current URL.
            self._preview_cache.clear()
            if is_valid_url(self.url_entry.text().strip()):
                self._preview_timer.start(50)

    def open_history(self):
        dialog = HistoryDialog(
            self, self.current_lang, self.is_dark_mode,
            self.history_entries, self._save_history)
        dialog.exec()

    # -- pre-download preview ---------------------------------------------------

    def _on_url_changed(self, text):
        url = text.strip()
        self._preview_gen += 1
        self.playlist_items = ""
        self.playlist_selected = []
        self.items_selected_lbl.clear()
        if not url or not is_valid_url(url):
            self._preview_timer.stop()
            self._preview_loading_timer.stop()
            self.current_preview = None
            self.preview_url = ""
            self.preview_panel.hide()
            self._reset_quality_availability()
            return
        cached = self._preview_cache.get(url)
        if cached is not None:
            self._apply_preview(cached)
            return
        self._show_preview_loading()
        self._preview_timer.start()

    def _show_preview_loading(self):
        ln = LANGUAGES[self.current_lang]
        self.preview_panel.show()
        self.preview_thumb.clear()
        self.preview_title.clear()
        self.preview_meta.clear()
        self.preview_status.setText(ln["preview_loading"])
        self.choose_items_btn.hide()
        self._preview_dots = 0
        self._preview_loading_timer.start()

    def _tick_preview_loading(self):
        ln = LANGUAGES[self.current_lang]
        self._preview_dots = (self._preview_dots + 1) % 4
        base = ln["preview_loading"].rstrip(".")
        self.preview_status.setText(base + "." * self._preview_dots)

    def _start_preview_fetch(self):
        url = self.url_entry.text().strip()
        if not is_valid_url(url):
            return
        generation = self._preview_gen
        proxy = self.app_settings.get("proxy", "")
        browser = self.app_settings.get("cookies_browser", "")
        thread = threading.Thread(
            target=self._preview_worker, args=(generation, url, proxy, browser),
            daemon=True)
        thread.start()

    def _preview_worker(self, generation, url, proxy, browser):
        """Background metadata fetch; never touches widgets."""
        try:
            opts = {
                "quiet": True,
                "no_warnings": True,
                "skip_download": True,
                "socket_timeout": 15,
                "retries": 1,
                "extract_flat": "in_playlist" if is_playlist_url(url) else False,
                "yes_playlist": is_playlist_url(url),
                "noplaylist": not is_playlist_url(url),
            }
            if proxy:
                opts["proxy"] = proxy
            if browser:
                opts["cookiesfrombrowser"] = (browser,)
            with YoutubeDL(opts) as ydl:
                info = ydl.extract_info(url, download=False)
            preview = extract_preview(info, url)
            preview["thumbnail_bytes"] = self._fetch_thumbnail(
                preview.get("thumbnail"), proxy)
            self.signals.preview_ready.emit(generation, preview)
        except Exception:
            # Preview is best-effort: failure must never block downloading.
            self.signals.preview_failed.emit(generation, url)

    @staticmethod
    def _fetch_thumbnail(thumbnail_url, proxy):
        if not thumbnail_url:
            return b""
        try:
            if proxy:
                opener = urllib.request.build_opener(
                    urllib.request.ProxyHandler({"http": proxy, "https": proxy}))
            else:
                opener = urllib.request.build_opener()
            request = urllib.request.Request(
                thumbnail_url, headers={"User-Agent": "Mozilla/5.0"})
            with opener.open(request, timeout=10) as response:
                return response.read(2_000_000)
        except Exception:
            return b""

    def _on_preview_ready(self, generation, preview):
        if generation != self._preview_gen:
            return  # stale result for an older URL
        if preview["url"] != self.url_entry.text().strip():
            return
        self._preview_cache[preview["url"]] = preview
        self._apply_preview(preview)

    def _on_preview_failed(self, generation, url):
        if generation != self._preview_gen or url != self.url_entry.text().strip():
            return
        ln = LANGUAGES[self.current_lang]
        self._preview_loading_timer.stop()
        self.current_preview = None
        self.preview_url = ""
        self.preview_panel.show()
        self.preview_thumb.clear()
        self.preview_title.clear()
        self.preview_meta.clear()
        self.preview_status.setText(ln["preview_failed"])
        self.choose_items_btn.hide()
        self._reset_quality_availability()

    def _apply_preview(self, preview, keep_selection=False):
        ln = LANGUAGES[self.current_lang]
        self._preview_loading_timer.stop()
        self.current_preview = preview
        self.preview_url = preview["url"]
        self.preview_panel.show()
        self.preview_status.clear()
        full_title = preview.get("title") or ""
        self.preview_title.setToolTip(full_title)
        self.preview_title.setText(
            self.preview_title.fontMetrics().elidedText(
                full_title, Qt.ElideRight, 640))
        meta_parts = []
        if preview.get("channel"):
            meta_parts.append(preview["channel"])
        if preview.get("kind") == "playlist":
            meta_parts.append(ln["preview_playlist"].format(preview.get("count") or 0))
        else:
            if preview.get("duration"):
                meta_parts.append(format_duration(preview["duration"]))
            if preview.get("view_count") is not None:
                meta_parts.append(ln["views"].format(format_count(preview["view_count"])))
        meta_text = "  ·  ".join(meta_parts)
        self.preview_meta.setToolTip(meta_text)
        self.preview_meta.setText(
            self.preview_meta.fontMetrics().elidedText(
                meta_text, Qt.ElideRight, 640))
        thumbnail_bytes = preview.get("thumbnail_bytes") or b""
        if thumbnail_bytes:
            pixmap = QPixmap()
            if pixmap.loadFromData(thumbnail_bytes):
                self.preview_thumb.setPixmap(pixmap.scaled(
                    self.preview_thumb.size(), Qt.KeepAspectRatioByExpanding,
                    Qt.SmoothTransformation))
                self.preview_thumb.show()
            else:
                self.preview_thumb.clear()
                self.preview_thumb.hide()
        else:
            self.preview_thumb.clear()
            self.preview_thumb.hide()
        is_playlist = preview.get("kind") == "playlist" and bool(preview.get("entries"))
        self.choose_items_btn.setVisible(is_playlist)
        if not keep_selection:
            self.playlist_items = ""
            self.playlist_selected = []
            self.items_selected_lbl.clear()
        self._apply_quality_availability(preview)
        self._fit_wrapped_labels()
        self.url_card.updateGeometry()
        self.scroll_content.updateGeometry()

    def _apply_quality_availability(self, preview):
        qualities = preview.get("qualities") or {}
        if preview.get("kind") != "video" or not qualities:
            self._reset_quality_availability()
            return
        for value, btn in self.v_buttons.items():
            btn.setEnabled(value in qualities)
        if self.selected_video not in qualities:
            available = [q for q in VIDEO_QUALITIES if q in qualities]
            if available:
                cap = parse_height(self.selected_video) or 720
                at_or_below = [q for q in available if parse_height(q) <= cap]
                self.select_quality(
                    at_or_below[-1] if at_or_below else available[0], "video")
        self._refresh_quality_labels()

    def _reset_quality_availability(self):
        for btn in self.v_buttons.values():
            btn.setEnabled(True)
        self._refresh_quality_labels()

    def open_playlist_picker(self):
        if not self.current_preview or self.current_preview.get("kind") != "playlist":
            return
        ln = LANGUAGES[self.current_lang]
        dialog = PlaylistPickerDialog(
            self, self.current_lang, self.is_dark_mode,
            self.current_preview.get("entries") or [],
            preselected=self.playlist_selected)
        if dialog.exec() == QDialog.Accepted:
            self.playlist_selected = dialog.selected_indices()
            total = len(self.current_preview.get("entries") or [])
            if len(self.playlist_selected) >= total:
                self.playlist_items = ""
                self.items_selected_lbl.clear()
            else:
                self.playlist_items = compress_indices(self.playlist_selected)
                self.items_selected_lbl.setText(
                    ln["items_selected"].format(len(self.playlist_selected)))


    # -- queue ---------------------------------------------------------------

    def update_badge(self):
        ln = LANGUAGES[self.current_lang]
        self.queue_badge.setText(ln["queue_count"].format(len(self.download_queue)))
        if self.is_scheduler_running and not self.download_queue:
            self._cancel_scheduler()

    def open_queue_popup(self):
        dialog = QueueDialog(
            self, self.download_queue, self.current_lang, self.is_dark_mode,
            self.update_badge,
        )
        dialog.exec()
        self.update_badge()

    def _make_item(self, url):
        # Snapshot every per-download choice now; later UI edits must not
        # mutate items already waiting in the queue.
        try:
            trim_start, trim_end = validate_trim(
                self.trim_start_edit.text(), self.trim_end_edit.text())
        except ValueError:
            trim_start = trim_end = None
        preview_matches = self.preview_url == url and self.current_preview
        item = {
            "id": self._next_item_id,
            "url": url,
            "title": self.current_preview.get("title", "") if preview_matches else "",
            "mode": "audio" if self.mode_value == "audio" else "video",
            "quality_video": self.selected_video,
            "quality_audio": self.selected_audio,
            "auto": self.mode_value == "smart",
            "path": self.path_entry.text().strip(),
            "lang": self.current_lang,
            "subtitles": self.subtitle_choice,
            "embed_subs": self.embed_subs,
            "cover_metadata": self.cover_metadata,
            "sponsorblock": self.sponsorblock,
            "trim_start": trim_start,
            "trim_end": trim_end,
            "playlist_items": self.playlist_items if preview_matches else "",
            "proxy": self.app_settings.get("proxy", ""),
            "cookies_browser": self.app_settings.get("cookies_browser", ""),
            "speed_limit_kbps": self.app_settings.get("speed_limit_kbps", 0),
        }
        self._next_item_id += 1
        return item

    def _validate_new_item(self, url):
        """Return an item dict, or None after showing why it was rejected."""
        ln = LANGUAGES[self.current_lang]
        if not url:
            self._shake_url_entry()
            QMessageBox.warning(self, ln["warning"], ln["url_empty"])
            return None
        if not is_valid_url(url):
            self._shake_url_entry()
            QMessageBox.warning(self, ln["warning"], ln["url_invalid"])
            return None
        try:
            validate_trim(self.trim_start_edit.text(), self.trim_end_edit.text())
        except ValueError:
            QMessageBox.warning(self, ln["warning"], ln["trim_invalid"])
            return None
        queued = {i["url"] for i in self.download_queue}
        active = {i["url"] for i in self.active_items.values()}
        if url in queued or url in active:
            self._shake_url_entry()
            QMessageBox.warning(self, ln["warning"], ln["duplicate_msg"])
            return None
        item = self._make_item(url)
        try:
            os.makedirs(item["path"], exist_ok=True)
        except OSError as exc:
            QMessageBox.warning(self, ln["warning"], ln["path_error"].format(exc))
            return None
        return item

    def add_to_queue(self):
        item = self._validate_new_item(self.url_entry.text().strip())
        if item is None:
            return
        self.download_queue.append(item)
        self.url_entry.clear()
        self.update_badge()
        self._pop_queue_badge()

    # -- scheduler -----------------------------------------------------------

    def _set_sched_panel_open(self, open_panel):
        self._sched_panel_open = open_panel
        if open_panel:
            self.sched_panel.show()
            # Animate to the panel's real size hint (font-dependent),
            # then release the cap entirely so nothing can clip later.
            target = max(self.sched_panel.sizeHint().height(),
                         self.time_edit.minimumHeight(), 48)
            anim = QPropertyAnimation(self.sched_panel, b"maximumHeight", self)
            anim.setDuration(240)
            anim.setStartValue(0)
            anim.setEndValue(target)
            anim.setEasingCurve(QEasingCurve.OutCubic)
            anim.finished.connect(
                lambda: self.sched_panel.setMaximumHeight(16777215))
            anim.start(QPropertyAnimation.DeleteWhenStopped)
        else:
            self.sched_panel.setMaximumHeight(0)
            self.sched_panel.hide()

    def toggle_scheduler(self):
        ln = LANGUAGES[self.current_lang]
        if self.is_scheduler_running:
            self._cancel_scheduler()
            return
        if not self._sched_panel_open:
            # First click just reveals the time picker.
            self._set_sched_panel_open(True)
            return
        if not self.download_queue:
            QMessageBox.warning(self, ln["warning"], ln["queue_empty"])
            return
        self.target_datetime = next_scheduler_datetime(self.time_edit.time())
        self.is_scheduler_running = True
        self.scheduler_timer.start(500)
        self.start_sched_btn.setText(ln["cancel_sched"])
        self.start_sched_btn.setProperty("active", "true")
        self.start_sched_btn.style().unpolish(self.start_sched_btn)
        self.start_sched_btn.style().polish(self.start_sched_btn)
        when = self.target_datetime.strftime("%H:%M")
        if self.target_datetime.date() != datetime.now().date():
            when += self.target_datetime.strftime(" (%Y-%m-%d)")
        self.speed_label.setText(ln["sched_active"].format(when))
        if not self.active_items:
            self.download_btn.setEnabled(False)

    def _cancel_scheduler(self):
        ln = LANGUAGES[self.current_lang]
        self.is_scheduler_running = False
        self._set_sched_panel_open(False)
        self.scheduler_timer.stop()
        self.target_datetime = None
        self.start_sched_btn.setText(ln["start_sched"])
        self.start_sched_btn.setProperty("active", "false")
        self.start_sched_btn.style().unpolish(self.start_sched_btn)
        self.start_sched_btn.style().polish(self.start_sched_btn)
        if not self.active_items:
            self.download_btn.setEnabled(True)
            self.speed_label.setText(ln["ready"])

    def check_scheduler_time(self):
        if self.target_datetime and datetime.now() >= self.target_datetime:
            self._cancel_scheduler()
            self.is_multi_download = True
            self._begin_batch()
            self.signals.next_queue.emit()

    # -- download engine -----------------------------------------------------

    def _begin_batch(self):
        """Start a fresh batch when idle (new generation, cleared counters)."""
        if not self.active_items:
            self.generation += 1
            self.is_stopped = False
            self.batch_success = 0
            self.batch_errors = []
            self.progress_by_id = {}

    def start_download(self):
        url = self.url_entry.text().strip()
        if not url:
            if self.download_queue:
                self.is_multi_download = True
                self._begin_batch()
                self.signals.next_queue.emit()
            else:
                ln = LANGUAGES[self.current_lang]
                self._shake_url_entry()
                QMessageBox.warning(self, ln["warning"], ln["url_empty"])
            return
        item = self._validate_new_item(url)
        if item is None:
            return
        # A typed URL jumps to the front; queued items then follow in parallel.
        self.is_multi_download = bool(self.download_queue)
        self.download_queue.insert(0, item)
        self.url_entry.clear()
        self.update_badge()
        self._begin_batch()
        self.signals.next_queue.emit()

    def process_next_queue_item(self):
        ln = LANGUAGES[self.current_lang]
        started = []
        with self.thread_lock:
            limit = self.app_settings.get("concurrent", MAX_CONCURRENT_DOWNLOADS) \
                if self.is_multi_download else 1
            while self.download_queue and len(self.active_items) < limit:
                item = self.download_queue.pop(0)
                self.active_items[item["id"]] = item
                started.append(item)
            generation = self.generation
        if not started:
            self._maybe_finish_batch()
            return
        self.update_badge()
        self.download_btn.setEnabled(False)
        self.stop_btn.setEnabled(True)
        self.pause_btn.setEnabled(True)
        self._set_visual_state("paused" if self.is_paused else "downloading")
        self.refresh_icons()
        if len(self.active_items) > 1:
            self.speed_label.setText(
                ln["active_downloads"].format(
                    len(self.active_items), self.app_settings.get("concurrent", MAX_CONCURRENT_DOWNLOADS)
                )
            )
        else:
            self.speed_label.setText(ln["connecting"])
        for item in started:
            thread = threading.Thread(
                target=self.download_worker,
                args=(item, generation),
                daemon=True,
            )
            thread.start()

    def toggle_pause(self):
        # Pause blocks yt-dlp inside its progress/match hooks, so it takes
        # effect during transfer (and between playlist items). It cannot
        # interrupt the final FFmpeg merge/extract step.
        ln = LANGUAGES[self.current_lang]
        with self.pause_cond:
            self.is_paused = not self.is_paused
            paused = self.is_paused
            if not paused:
                self.pause_cond.notify_all()
        self.pause_btn.setText(ln["resume_btn"] if paused else ln["pause_btn"])
        self._set_visual_state("paused" if paused else "downloading")
        self.refresh_icons()
        if paused:
            self.speed_label.setText(ln["paused_msg"])

    def stop_download(self):
        ln = LANGUAGES[self.current_lang]
        # Invalidate running workers: their hooks raise DownloadCancelled at
        # the next chunk / playlist item, and any late signal is ignored.
        self.generation += 1
        self.is_stopped = True
        with self.pause_cond:
            self.is_paused = False
            self.pause_cond.notify_all()
        with self.thread_lock:
            self.download_queue.clear()
            self.active_items.clear()
            self.progress_by_id = {}
        self.update_badge()
        self.reset_ui()
        self._set_visual_state("idle")
        self.speed_label.setText(ln["stopped_msg"])

    def _is_cancelled(self, generation):
        return generation != self.generation or self.is_stopped

    def _wait_if_paused(self, generation):
        with self.pause_cond:
            while self.is_paused and not self._is_cancelled(generation):
                self.pause_cond.wait(0.5)
        if self._is_cancelled(generation):
            raise DownloadCancelled("Stopped by user")

    def download_worker(self, item, generation):
        """Runs in a worker thread: never touch widgets from here."""
        try:
            self._wait_if_paused(generation)
            os.makedirs(item["path"], exist_ok=True)
            ffmpeg_dir = find_ffmpeg_dir()
            if decide_mode(item) == "audio" and not ffmpeg_dir:
                raise RuntimeError(LANGUAGES[item["lang"]]["ffmpeg_missing"])

            def progress_hook(status):
                self._wait_if_paused(generation)
                if status.get("status") in ("downloading", "finished"):
                    info = status.get("info_dict") or {}
                    self.signals.progress.emit(
                        {
                            "generation": generation,
                            "item_id": item["id"],
                            "status": status["status"],
                            "percent": progress_percent(status),
                            "speed": status.get("speed"),
                            "eta": status.get("eta"),
                            "title": info.get("title") or "Video",
                        }
                    )

            def match_filter(info_dict, *, incomplete=False):
                self._wait_if_paused(generation)
                return None

            def postprocessor_hook(status):
                if status.get("status") == "started":
                    self.signals.progress.emit(
                        {
                            "generation": generation,
                            "item_id": item["id"],
                            "status": "processing",
                            "percent": 100.0,
                            "speed": None,
                            "eta": None,
                            "title": (status.get("info_dict") or {}).get("title", ""),
                        }
                    )

            opts = build_ydl_opts(
                item, progress_hook, match_filter, postprocessor_hook, ffmpeg_dir
            )
            with YoutubeDL(opts) as ydl:
                info = ydl.extract_info(item["url"], download=True)
            if not self._is_cancelled(generation):
                self.signals.success.emit(
                    generation, item["id"], collect_downloaded_files(info))
        except DownloadCancelled:
            pass  # user pressed Stop; UI already reset
        except Exception as exc:  # surfaced to the user, never swallowed
            if not self._is_cancelled(generation):
                message = str(exc).strip() or exc.__class__.__name__
                self.signals.error.emit(
                    generation, item["id"], f"{item['url']}\n{message}"[:600]
                )

    def update_progress(self, payload):
        if payload["generation"] != self.generation:
            return
        ln = LANGUAGES[self.current_lang]
        item_id = payload["item_id"]
        if payload["percent"] is not None:
            self.progress_by_id[item_id] = payload["percent"]
        if self.active_items:
            average = sum(
                self.progress_by_id.get(i, 0.0) for i in self.active_items
            ) / len(self.active_items)
        else:
            average = payload["percent"] or 0.0
        self.progress_bar.setValue(int(average))
        self.percent_label.setText(f"{average:.0f}%")

        title = payload["title"]
        if len(title) > 34:
            title = title[:31] + "..."
        if payload["status"] == "processing":
            text = ln["processing"]
        elif payload["status"] == "finished":
            text = ln["processing"]
        else:
            parts = [title, format_speed(payload["speed"])]
            if payload["eta"] is not None:
                parts.append(ln["eta"].format(format_eta(payload["eta"])))
            text = "  ·  ".join(p for p in parts if p)
        if len(self.active_items) > 1:
            text += "\n" + ln["active_downloads"].format(
                len(self.active_items), self.app_settings.get("concurrent", MAX_CONCURRENT_DOWNLOADS)
            )
        if not self.is_paused:
            self.speed_label.setText(text)
            if self.hero_logo.state not in ("downloading", "success"):
                self._set_visual_state("downloading")

    def download_success(self, generation, item_id, files=None):
        if generation != self.generation:
            return
        with self.thread_lock:
            item = self.active_items.pop(item_id, None)
            self.progress_by_id.pop(item_id, None)
            self.batch_success += 1
        if item is not None:
            if files:
                for title, path in files:
                    self._record_history(item, "success", title=title, path=path)
            else:
                self._record_history(item, "success")
        self.signals.next_queue.emit()

    def download_error(self, generation, item_id, message):
        if generation != self.generation:
            return
        with self.thread_lock:
            item = self.active_items.pop(item_id, None)
            self.progress_by_id.pop(item_id, None)
            self.batch_errors.append(message)
        if item is not None:
            self._record_history(item, "failed")
        self.signals.next_queue.emit()

    def _maybe_finish_batch(self):
        if self.active_items or self.download_queue:
            return
        if self.batch_success == 0 and not self.batch_errors:
            return
        ln = LANGUAGES[self.current_lang]
        success, errors = self.batch_success, self.batch_errors
        self.batch_success, self.batch_errors = 0, []
        self._notify_batch(success, errors)
        self.reset_ui()
        self.progress_bar.setValue(100 if not errors else 0)
        self.percent_label.setText("100%" if not errors else "0%")
        if errors:
            self.speed_label.setText(ln["error_title"])
            self._set_visual_state("error")
            QMessageBox.warning(
                self,
                ln["error_title"],
                ln["batch_done_errors"].format(success, len(errors), errors[0]),
            )
        else:
            self.speed_label.setText(ln["success_msg"])
            QMessageBox.information(
                self, ln["success_title"], ln["batch_done"].format(success)
            )
        self._flash_visual_state("error" if errors else "success")

    def _notify_batch(self, success, errors):
        """System-tray notification; the tray never keeps the app alive."""
        try:
            if not QSystemTrayIcon.isSystemTrayAvailable():
                return
            if self._tray is None:
                self._tray = QSystemTrayIcon(app_icon(), self)
                self._tray.setToolTip(LANGUAGES[self.current_lang]["title"])
            ln = LANGUAGES[self.current_lang]
            if errors:
                message = ln["batch_done_errors"].format(
                    success, len(errors), errors[0][:160])
                icon = QSystemTrayIcon.Warning
            else:
                message = ln["batch_done"].format(success)
                icon = QSystemTrayIcon.Information
            self._tray.show()
            self._tray.showMessage(ln["title"], message, icon, 6000)
        except Exception:
            pass  # notifications are best-effort

    def reset_ui(self):
        ln = LANGUAGES[self.current_lang]
        self.download_btn.setEnabled(not self.is_scheduler_running)
        self.stop_btn.setEnabled(False)
        self.pause_btn.setEnabled(False)
        self.is_paused = False
        self.is_multi_download = False
        self.pause_btn.setText(ln["pause_btn"])
        self._set_visual_state("idle")
        self.refresh_icons()
        self.progress_bar.setValue(0)
        self.percent_label.setText("0%")
        if not self.is_scheduler_running:
            self.speed_label.setText(ln["ready"])

    def _fit_wrapped_labels(self):
        """Re-pin word-wrapped labels to their wrapped height."""
        try:
            preview_w = max(240, self.url_card.width() - 32
                            - (168 if self.preview_thumb.isVisible() else 0))
            for label in (self.preview_title, self.preview_meta,
                          self.preview_status):
                fit_wordwrap_label(label, preview_w)
            fit_wordwrap_label(self.auto_hint_lbl,
                               max(240, self.mode_card.width() - 32))
            fit_wordwrap_label(self.trim_note_lbl,
                               max(240, self.advanced_card.width() - 32))
            fit_wordwrap_label(self.speed_label)
        except Exception:
            pass

    def _elide_header(self):
        # Narrow window: ellipsis instead of glyphs cut at the edge.
        for label, full in (
                (getattr(self, "title_lbl", None),
                 getattr(self, "_header_title_text", "")),
                (getattr(self, "subtitle_lbl", None),
                 getattr(self, "_header_subtitle_text", ""))):
            if label is not None and full and label.width() > 60:
                label.setText(label.fontMetrics().elidedText(
                    full, Qt.ElideRight, label.width() - 4))

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._fit_wrapped_labels()
        self._elide_header()

    def closeEvent(self, event):
        if self.active_items or self.is_scheduler_running:
            ln = LANGUAGES[self.current_lang]
            answer = QMessageBox.question(self, ln["title"], ln["confirm_close"])
            if answer != QMessageBox.Yes:
                event.ignore()
                return
        self._save_window_geometry()
        self._save_settings()
        event.accept()


if __name__ == "__main__":
    configure_hidpi()
    app = QApplication(sys.argv)
    app.setOrganizationName(SETTINGS_ORG)
    app.setApplicationName(SETTINGS_APP)
    app.setApplicationDisplayName("YouTube Downloader")
    app.setWindowIcon(app_icon())
    window = PremiumXrayDownloader()
    window.show()
    sys.exit(app.exec())
