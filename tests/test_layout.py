"""Layout anti-clipping tests.

Regression context: on real Windows (scaled display + Vazirmatn's tall
line metrics) the header subtitle, the URL card row and the advanced
card were vertically squashed/clipped instead of the card column
scrolling. These tests pin the invariant that no card or control is
ever allocated less height than its size hint / minimum height, at
several window sizes and with enlarged fonts; excess content scrolls.

Run headless:
    QT_QPA_PLATFORM=offscreen python -m unittest discover -s tests -v
"""

import os
import re
import sys
import tempfile
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from PySide6.QtCore import QSettings  # noqa: E402
from PySide6.QtGui import QFontMetricsF  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from PySide6.QtWidgets import QApplication, QPushButton  # noqa: E402

import main as m  # noqa: E402

_app = None


def setUpModule():
    global _app
    m.configure_hidpi()
    _app = QApplication.instance() or QApplication(sys.argv)
    _app.setOrganizationName("LayoutTestOrg")
    _app.setApplicationName("LayoutTestApp")


def make_window(width=920, height=880):
    tmp = tempfile.mkdtemp()
    settings = QSettings(os.path.join(tmp, "settings.ini"), QSettings.IniFormat)
    window = m.PremiumXrayDownloader(
        settings=settings, history_path=os.path.join(tmp, "history.json"))
    window.resize(width, height)
    window.show()
    _app.processEvents()
    return window


CARD_NAMES = ("url_card", "path_card", "mode_card", "advanced_card", "prog_card")
CONTROL_NAMES = (
    "title_lbl", "subtitle_lbl", "url_title", "url_entry", "paste_btn",
    "add_queue_btn", "start_sched_btn", "queue_badge", "path_entry",
    "change_path_btn", "advanced_toggle_btn", "pause_btn", "stop_btn",
    "download_btn", "history_btn", "settings_btn", "theme_btn", "lang_btn",
)


class LayoutClippingTests(unittest.TestCase):
    def tearDown(self):
        for widget in _app.topLevelWidgets():
            widget.close()
            widget.deleteLater()
        _app.processEvents()

    def assert_no_clipping(self, window):
        QTest.qWait(60)  # let queued layout activations settle
        _app.processEvents()
        for name in CARD_NAMES + CONTROL_NAMES:
            widget = getattr(window, name)
            self.assertGreaterEqual(
                widget.height(), widget.sizeHint().height() - 1,
                f"{name} height {widget.height()} < sizeHint "
                f"{widget.sizeHint().height()}")
            self.assertGreaterEqual(
                widget.height(), widget.minimumHeight(),
                f"{name} height {widget.height()} < minimumHeight "
                f"{widget.minimumHeight()}")
        for btn in list(window.v_buttons.values()) + list(window.a_buttons.values()):
            self.assertGreaterEqual(btn.height(), 50)
        for btn in window.mode_buttons.values():
            self.assertGreaterEqual(btn.height(), 48)
        # Header: title + subtitle fully inside the header container.
        container = window.title_container
        for label in (window.title_lbl, window.subtitle_lbl):
            top_left = label.mapTo(container, label.rect().topLeft())
            self.assertGreaterEqual(top_left.y(), 0)
            self.assertLessEqual(top_left.y() + label.height(),
                                 container.height())
        # Scroll column: content keeps its full minimum height and the
        # scrollbar engages instead of compressing the cards.
        content = window.scroll_content
        self.assertGreaterEqual(content.height(),
                                content.minimumSizeHint().height() - 1)
        viewport_h = window.scroll_area.viewport().height()
        if content.height() > viewport_h:
            self.assertGreater(
                window.scroll_area.verticalScrollBar().maximum(), 0,
                "content taller than viewport but no scrollbar range")

    def test_default_size(self):
        self.assert_no_clipping(make_window(920, 880))

    def test_compact_header_gap_from_language_button(self):
        # سید: title + logo compact, clear of the language button;
        # logo LEFT of the text in both languages and the title and
        # subtitle lines EXACTLY the same rendered width (same left
        # AND right edge), not one long and one short.
        for lang in ("fa", "en"):
            window = make_window(920, 868)
            if window.current_lang != lang:
                window.toggle_language()
                _app.processEvents()
            self.assertLessEqual(window.hero_logo.width(), 56)
            self.assertLessEqual(window.hero_logo.height(), 56)
            # Header may grow a few px for the larger fitted title,
            # but stays compact.
            self.assertLessEqual(window.title_container.height(), 76)
            logo = window.hero_logo
            logo_pos = logo.mapTo(window, logo.rect().topLeft())
            title_pos = window.title_lbl.mapTo(
                window, window.title_lbl.rect().topLeft())
            subtitle_pos = window.subtitle_lbl.mapTo(
                window, window.subtitle_lbl.rect().topLeft())
            # Logo physically left of both text lines, lines share
            # one left edge beside the logo.
            self.assertLess(logo_pos.x() + logo.width(), title_pos.x(),
                            f"{lang} logo not left of title")
            self.assertLess(logo_pos.x() + logo.width(), subtitle_pos.x(),
                            f"{lang} logo not left of subtitle")
            self.assertEqual(title_pos.x(), subtitle_pos.x())
            # Equal-WIDTH lines: rendered text widths match within
            # 2px, so the right edges line up as well as the left.
            title_w = QFontMetricsF(window.title_lbl.font()).horizontalAdvance(
                window._header_title_text)
            subtitle_w = QFontMetricsF(
                window.subtitle_lbl.font()).horizontalAdvance(
                    window._header_subtitle_text)
            self.assertLessEqual(
                abs(title_w - subtitle_w), 2.0,
                f"{lang} header widths differ: title {title_w:.1f} "
                f"vs subtitle {subtitle_w:.1f}")
            self.assertLessEqual(
                abs((title_pos.x() + title_w)
                    - (subtitle_pos.x() + subtitle_w)), 2.0,
                f"{lang} header right edges misaligned")
            # Achieved with a larger bold title over a smaller
            # subtitle (equal font sizes cannot equalize width).
            title_px = window.title_lbl.font().pixelSize()
            subtitle_px = window.subtitle_lbl.font().pixelSize()
            self.assertGreater(title_px, 0)
            self.assertGreater(subtitle_px, 0)
            self.assertGreater(title_px, subtitle_px,
                               f"{lang} title not larger than subtitle")
            self.assertTrue(window.title_lbl.font().bold())
            # Brand group anchored to the left edge of the header.
            container = window.title_container
            cont_pos = container.mapTo(window, container.rect().topLeft())
            self.assertLessEqual(cont_pos.x(), 24)
            self.assertLessEqual(logo_pos.x(), 24)
            # Clear gap to the nearest header control (the language
            # button in FA, the first control in EN).
            nearest = min(
                btn.mapTo(window, btn.rect().topLeft()).x()
                for btn in (window.history_btn, window.settings_btn,
                            window.theme_btn, window.lang_btn))
            gap = nearest - (cont_pos.x() + container.width())
            self.assertGreaterEqual(gap, 24, f"{lang} header gap {gap}")
            # Compact header: content fits preferred size, no scrolling.
            self.assertEqual(
                window.scroll_area.verticalScrollBar().maximum(), 0)
            self.assert_no_clipping(window)
            window.close()
            _app.processEvents()

    def test_large_window_like_screenshot(self):
        self.assert_no_clipping(make_window(1150, 950))

    def test_scaled_display_logical_size(self):
        # 1150x950 physical at 125% scaling ~= 920x760 logical.
        self.assert_no_clipping(make_window(920, 760))

    def test_minimum_window_size_scrolls(self):
        window = make_window(780, 600)
        self.assert_no_clipping(window)
        self.assertGreater(
            window.scroll_area.verticalScrollBar().maximum(), 0)
        # Monitor + start button stay pinned and visible.
        self.assertTrue(window.prog_card.isVisible())
        self.assertTrue(window.download_btn.isVisible())

    def test_enlarged_font_metrics(self):
        window = make_window(920, 820)
        sheet = m.build_stylesheet(True)
        sheet = re.sub(
            r"font-size: (\d+)px",
            lambda mm: f"font-size: {round(int(mm.group(1)) * 1.3)}px",
            sheet)
        # Simulate app start under Windows display scaling: larger
        # metrics are in place before the window is shown/laid out.
        window.hide()
        window.setStyleSheet(sheet)
        m.ensure_control_heights(window.main_widget)
        window.resize(920, 820)
        window.show()
        _app.processEvents()
        # apply_styles() re-runs this after every stylesheet change.
        m.ensure_control_heights(window.main_widget)
        window.scroll_content.updateGeometry()
        self.assert_no_clipping(window)

    def test_advanced_collapsed_and_expanded(self):
        window = make_window(920, 880)
        self.assertFalse(window.advanced_body.isVisible())
        collapsed = window.advanced_card.height()
        # Header row + card margins only: no empty black strip.
        self.assertLessEqual(
            collapsed, window.advanced_toggle_btn.height() + 30)
        window.advanced_toggle_btn.setChecked(True)
        _app.processEvents()
        self.assertTrue(window.advanced_body.isVisible())
        self.assertGreaterEqual(window.advanced_body.height(),
                                window.advanced_body.sizeHint().height() - 1)
        self.assertGreater(window.advanced_card.height(), collapsed + 100)
        self.assert_no_clipping(window)
        window.advanced_toggle_btn.setChecked(False)
        _app.processEvents()
        self.assertEqual(window.advanced_card.height(), collapsed)

    def test_scheduler_panel_reveal_not_clipped(self):
        window = make_window(920, 880)
        window._set_sched_panel_open(True)
        QTest.qWait(400)
        _app.processEvents()
        self.assertTrue(window.sched_panel.isVisible())
        self.assertGreaterEqual(window.sched_panel.height(),
                                window.time_edit.height())
        self.assertGreaterEqual(window.time_edit.height(), 46)
        # Animation cap released after reveal.
        self.assertGreater(window.sched_panel.maximumHeight(), 1000)
        window._set_sched_panel_open(False)
        _app.processEvents()
        self.assertFalse(window.sched_panel.isVisible())
        self.assertEqual(window.sched_panel.maximumHeight(), 0)

    def test_preview_panel_not_clipped(self):
        window = make_window(920, 880)
        window.url_entry.setText("https://youtube.com/watch?v=abc")
        window._apply_preview({
            "url": "https://youtube.com/watch?v=abc", "kind": "video",
            "title": "A reasonably long video title for preview layout",
            "channel": "Channel", "duration": 3723, "view_count": 1234567,
            "qualities": {"720p": 100_000_000, "1080p": 200_000_000},
            "thumbnail_bytes": b"", "entries": [],
        })
        _app.processEvents()
        self.assertTrue(window.preview_panel.isVisible())
        self.assertGreaterEqual(window.preview_panel.height(), 88)
        self.assertGreaterEqual(window.preview_title.height(),
                                window.preview_title.minimumHeight())
        self.assert_no_clipping(window)

    def test_dialogs_not_clipped(self):
        window = make_window(920, 880)
        dialogs = [
            m.QueueDialog(window, [], "fa", True, lambda: None),
            m.SettingsDialog(window, "fa", True, dict(window.app_settings)),
            m.HistoryDialog(window, "fa", True, [], lambda: None),
            m.PlaylistPickerDialog(
                window, "fa", True,
                [{"index": i, "title": f"Item {i}", "duration": 60}
                 for i in range(1, 6)]),
        ]
        for dialog in dialogs:
            dialog.show()
            _app.processEvents()
            for btn in dialog.findChildren(QPushButton):
                self.assertGreaterEqual(
                    btn.height(), btn.minimumHeight(),
                    f"{type(dialog).__name__} button {btn.text()!r} clipped")
                self.assertGreaterEqual(btn.height(), 44)
            for cls in (m.QLineEdit, m.QComboBox, m.QSpinBox):
                for widget in dialog.findChildren(cls):
                    self.assertGreaterEqual(widget.height(), 46)
            dialog.close()


class PureLogicSmokeTests(unittest.TestCase):
    """Guard rails so layout work cannot break core helpers."""

    def test_geometry_helpers(self):
        self.assertEqual(m.clamp_window_size(920, 880, 1920, 1040), (920, 880))
        width, height = m.clamp_window_size(920, 880, 800, 600)
        self.assertLessEqual(width, 800)
        self.assertLessEqual(height, 600)
        x, y, w, h = m.clamp_rect_to_available(-50, 5000, 920, 880,
                                               (0, 0, 1280, 800))
        self.assertTrue(0 <= x and x + w <= 1280)
        self.assertTrue(0 <= y and y + h <= 800)

    def test_format_selector_caps_height(self):
        selector = m.build_format_selector("video", "720p")
        self.assertIn("height<=720", selector)
        self.assertEqual(m.build_format_selector("audio", "320kbps"),
                         "bestaudio/best")

    def test_timecode_and_proxy_validation(self):
        self.assertEqual(m.parse_timecode("01:30"), 90.0)
        with self.assertRaises(ValueError):
            m.parse_timecode("99:99")
        self.assertEqual(m.validate_proxy("socks5://127.0.0.1:1080"),
                         "socks5://127.0.0.1:1080")
        with self.assertRaises(ValueError):
            m.validate_proxy("not a proxy")


if __name__ == "__main__":
    unittest.main()
