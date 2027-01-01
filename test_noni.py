# -*- coding: utf-8 -*-
"""اختبارات تلقائية لوظائف وواجهة Noni AI Desktop 3.4."""

import importlib.util
import json
import os
import tempfile
import unittest
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

MODULE_PATH = Path(__file__).resolve().parent / "Noni_AI_Desktop_3.4.py"
spec = importlib.util.spec_from_file_location("noni", MODULE_PATH)
noni = importlib.util.module_from_spec(spec)
spec.loader.exec_module(noni)


class TestParserAndHelpers(unittest.TestCase):
    def test_norm_arabic(self):
        self.assertEqual(noni.norm("أَفْتَحْ الآلَةَ الحَاسِبَةَ!"), "افتح الاله الحاسبه")
        self.assertEqual(noni.norm("إلى   المكتبة؟"), "الي المكتبه")

    def test_tokenize_strips_fillers(self):
        pairs = noni.tokenize("يا نوني من فضلك افتح يوتيوب لو سمحت")
        self.assertEqual([k for _, k in pairs], ["افتح", "يوتيوب"])

    def test_command_key_feminine_verbs(self):
        self.assertEqual(noni.command_key("افتحي يوتيوب"), noni.command_key("افتح يوتيوب"))
        self.assertEqual(noni.command_key("دوري علي فيلم"), noni.command_key("دور علي فيلم"))
        self.assertEqual(noni.command_key("اذهبي الي جوجل"), noni.command_key("اذهب الي جوجل"))
        self.assertEqual(noni.command_key("روحي التنزيلات"), noni.command_key("روح التنزيلات"))
        self.assertEqual(noni.command_key("شغلي اغنية"), noni.command_key("شغل اغنية"))
        self.assertEqual(noni.command_key("ابحثي عن ملف"), noni.command_key("ابحث عن ملف"))

    def test_parse_command_cases(self):
        cmds = {
            "افتح يوتيوب": {"type": "url", "target": "https://www.youtube.com"},
            "افتح برنامج التصميم": {"type": "app", "target": "design.exe"},
        }
        self.assertEqual(noni.parse_command("يا نوني", cmds), ("none", ""))
        self.assertEqual(noni.parse_command("خروج", cmds), ("exit", ""))
        self.assertEqual(noni.parse_command("اضف امر", cmds), ("add", ""))
        self.assertEqual(noni.parse_command("افتحي يوتيوب لو سمحتي", cmds), ("saved", "افتح يوتيوب"))
        self.assertEqual(noni.parse_command("افتح القرص دي", cmds), ("drive", "d"))
        self.assertEqual(noni.parse_command("القرص E", cmds), ("drive", "e"))
        self.assertEqual(noni.parse_command("افتح d", cmds), ("drive", "d"))
        self.assertEqual(noni.parse_command("افتح الرسام", cmds), ("app", "mspaint.exe"))
        self.assertEqual(noni.parse_command("افتح جوجل", cmds), ("url", "https://www.google.com"))
        self.assertEqual(noni.parse_command("شغلي فيلم ماتريكس", cmds), ("play", "ماتريكس"))
        self.assertEqual(noni.parse_command("ابحثي عن مجلد المشاريع", cmds), ("search_folder", "المشاريع"))
        self.assertEqual(noni.parse_command("دوري على ملف التقرير", cmds), ("search", "التقرير"))
        self.assertEqual(noni.parse_command("كلام عشوائي غير مفهوم", cmds), ("unknown", "كلام عشوائي غير مفهوم"))

    def test_url_and_ai_endpoint_safety(self):
        self.assertTrue(noni.is_safe_web_url("https://example.com/path"))
        self.assertTrue(noni.is_safe_web_url("http://example.com"))
        self.assertFalse(noni.is_safe_web_url("http://example.com", require_https=True))
        self.assertFalse(noni.is_safe_web_url("file:///etc/passwd"))
        self.assertFalse(noni.is_safe_web_url("javascript:alert(1)"))
        self.assertFalse(noni.is_safe_web_url("https://bad url.com"))

        self.assertTrue(noni.is_safe_ai_endpoint("https://api.openai.com/v1/chat/completions"))
        self.assertTrue(noni.is_safe_ai_endpoint("http://localhost:11434/v1/chat/completions"))
        self.assertTrue(noni.is_safe_ai_endpoint("http://127.0.0.1:8080/v1/chat/completions"))
        self.assertFalse(noni.is_safe_ai_endpoint("http://remote-host.com/v1/chat/completions"))
        self.assertFalse(noni.is_safe_ai_endpoint("file:///tmp/secret"))

    def test_extract_json_object(self):
        self.assertEqual(noni.extract_json_object('{"intent": "chat", "reply": "أهلاً"}')["intent"], "chat")
        fenced = '```json\n{"intent": "open_drive", "drive": "D"}\n```'
        self.assertEqual(noni.extract_json_object(fenced)["drive"], "D")
        noisy = 'Here is the result: {"intent": "search_file", "query": "report"} done.'
        self.assertEqual(noni.extract_json_object(noisy)["query"], "report")
        with self.assertRaises(ValueError):
            noni.extract_json_object("no json here")

    def test_validate_command_entry(self):
        self.assertIsNotNone(noni.validate_command_entry("", "url", "https://google.com"))
        self.assertIsNotNone(noni.validate_command_entry("اختبار", "url", "ftp://google.com"))
        self.assertIsNone(noni.validate_command_entry("اختبار", "url", "https://google.com"))
        self.assertIsNotNone(noni.validate_command_entry("اختبار", "folder", "/definitely/missing/dir"))
        self.assertIsNone(noni.validate_command_entry("اختبار", "app", "notepad.exe"))


class TestAssistantName(unittest.TestCase):
    def test_sanitize(self):
        self.assertEqual(noni.sanitize_assistant_name(""), "نوني")
        self.assertEqual(noni.sanitize_assistant_name("   "), "نوني")
        self.assertEqual(noni.sanitize_assistant_name(None), "نوني")
        self.assertEqual(noni.sanitize_assistant_name("  سوسو  "), "سوسو")
        long_name = "ا" * 80
        self.assertEqual(len(noni.sanitize_assistant_name(long_name)), noni.ASSISTANT_NAME_MAX)

    def test_wake_word(self):
        self.assertEqual(noni.wake_word_for("سوسو"), "يا سوسو")
        self.assertEqual(noni.wake_word_for(""), "يا نوني")

    def test_fillers_follow_the_name(self):
        try:
            noni.apply_assistant_fillers("سوسو")
            keys = [k for _, k in noni.tokenize("يا سوسو افتح يوتيوب")]
            self.assertEqual(keys, ["افتح", "يوتيوب"])
            cmds = {"افتح يوتيوب": {"type": "url", "target": "https://www.youtube.com"}}
            self.assertEqual(
                noni.parse_command("يا سوسو افتحي يوتيوب", cmds), ("saved", "افتح يوتيوب")
            )
        finally:
            noni.apply_assistant_fillers(noni.DEFAULT_ASSISTANT_NAME)
        keys = [k for _, k in noni.tokenize("يا نوني افتح يوتيوب")]
        self.assertEqual(keys, ["افتح", "يوتيوب"])


class TestStorageAndSearch(unittest.TestCase):
    def test_json_write_and_corrupt_backup(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "data.json"
            noni.write_json(path, {"a": 1})
            self.assertEqual(noni.read_json(path, {}), {"a": 1})

            path.write_text("{corrupt", encoding="utf-8")
            noni.LOAD_WARNINGS.clear()
            recovered = noni.read_json(path, {"default": True})
            self.assertEqual(recovered, {"default": True})
            backups = list(Path(tmp).glob("data.json.bad-*"))
            self.assertEqual(len(backups), 1)
            self.assertTrue(noni.LOAD_WARNINGS)

    def test_scan_directory_fast(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "تقرير_2026.pdf").write_text("x", encoding="utf-8")
            (root / "فيديو_رحلة.mp4").write_text("x", encoding="utf-8")
            (root / "مجلد_رحلة").mkdir()
            (root / "node_modules").mkdir()
            (root / "node_modules" / "رحلة_ignored.mp4").write_text("x", encoding="utf-8")

            all_hits = noni.scan_directory_fast("رحلة", [str(root)], ["node_modules"])
            self.assertEqual(len(all_hits), 2)

            media_hits = noni.scan_directory_fast("رحلة", [str(root)], ["node_modules"], media_only=True)
            self.assertEqual([Path(p).name for p in media_hits], ["فيديو_رحلة.mp4"])

            folder_hits = noni.scan_directory_fast("رحلة", [str(root)], ["node_modules"], folders_only=True)
            self.assertEqual([Path(p).name for p in folder_hits], ["مجلد_رحلة"])

            stopped = noni.scan_directory_fast(
                "رحلة", [str(root)], ["node_modules"], should_stop=lambda: True
            )
            self.assertEqual(stopped, [])

    def test_speech_idle_callback_fires(self):
        sp = noni.SpeechOutput(rate=180)
        hits = []
        sp.set_idle_callback(lambda: hits.append(1))
        self.assertFalse(sp.is_busy())
        sp._set_busy(True)
        self.assertTrue(sp.is_busy())
        self.assertEqual(hits, [])
        sp._set_busy(False)
        self.assertFalse(sp.is_busy())
        self.assertEqual(hits, [1])
        sp.shutdown()

    def test_speech_output_graceful_shutdown(self):
        sp = noni.SpeechOutput(rate=180)
        sp.set_rate(300)
        self.assertEqual(sp.rate, 260)
        sp.shutdown()


@unittest.skipUnless(noni.QT_AVAILABLE, "PySide6 not installed")
class TestHeadlessUI(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from PySide6.QtWidgets import QApplication
        cls.app = QApplication.instance() or QApplication([])

    def test_window_pages_dialog_and_filters(self):
        with tempfile.TemporaryDirectory() as tmp:
            orig_paths = (noni.COMMANDS_PATH, noni.CONFIG_PATH, noni.HISTORY_PATH)
            try:
                noni.COMMANDS_PATH = Path(tmp) / "commands.json"
                noni.CONFIG_PATH = Path(tmp) / "config.json"
                noni.HISTORY_PATH = Path(tmp) / "history.json"

                win = noni.NoniWindow()
                for page_key in ("home", "commands", "search", "history", "settings"):
                    win.show_page(page_key)
                    self.assertTrue(win.nav_buttons[page_key].property("active"))

                # اختبار بقاء نافذة الإضافة مفتوحة عند وجود خطأ
                dlg = noni.AddCommandDialog(win, initial_phrase="", kind="url", target="bad-url")
                dlg.accept()
                self.assertTrue(dlg.error_label.isVisible() or bool(dlg.error_label.text()))
                self.assertEqual(dlg.result(), 0)

                # اختبار التصفية الفورية للنتائج
                win.current_results = ["/tmp/alpha.mp4", "/tmp/beta.pdf"]
                win.result_filter.setText("alpha")
                win.apply_results_filter()
                self.assertEqual(win.results_list.count(), 1)

                # اختبار تسجيل عملية وتحديث الجدول
                win.log("اختبار أمر", "نجح")
                self.assertEqual(win.history_table.rowCount(), 1)
                self.assertEqual(win.history_table.item(0, 1).text(), "اختبار أمر")

                win.close()
            finally:
                noni.COMMANDS_PATH, noni.CONFIG_PATH, noni.HISTORY_PATH = orig_paths


@unittest.skipUnless(noni.QT_AVAILABLE, "PySide6 not installed")
class TestListenLoop(unittest.TestCase):
    """آلة حالة الاستماع المستمر — بدون ميكروفون: نتائج تعرف مُحقونة يدويًا."""

    @classmethod
    def setUpClass(cls):
        from PySide6.QtWidgets import QApplication
        cls.app = QApplication.instance() or QApplication([])

    def pump(self, ms=80):
        import time as _time
        end = _time.monotonic() + (ms / 1000.0)
        while _time.monotonic() < end:
            self.app.processEvents()

    def make_loop(self, cooldown=0.0, max_failures=3):
        loop = noni.ListenLoop(cooldown=cooldown, max_failures=max_failures)
        self.requests = []
        self.gave_up = []
        loop.listen_requested.connect(lambda: self.requests.append(1))
        loop.gave_up.connect(self.gave_up.append)
        return loop

    def test_restarts_after_each_command(self):
        loop = self.make_loop()
        loop.start()
        self.assertEqual(len(self.requests), 1)
        for _ in range(3):
            loop.note_heard()
            loop.note_speaking(True)
            self.pump()
            during = len(self.requests)
            loop.note_speaking(False)
            self.pump()
            self.assertEqual(len(self.requests), during + 1, "الحلقة ما رجعتش تستمع")
        loop.stop()

    def test_no_listen_while_speaking(self):
        loop = self.make_loop()
        loop.start()
        self.assertEqual(len(self.requests), 1)
        loop.note_speaking(True)
        self.pump(200)
        self.assertEqual(len(self.requests), 1, "فتح المايك أثناء النطق")
        loop.note_speaking(False)
        self.pump()
        self.assertEqual(len(self.requests), 2, "ما رجعش يستمع بعد النطق")
        loop.stop()

    def test_stops_after_three_consecutive_failures(self):
        loop = self.make_loop()
        loop.start()
        self.assertFalse(loop.note_failure("مفيش إنترنت"))
        self.assertFalse(loop.note_failure("خطأ خدمة"))
        self.assertTrue(loop.note_failure("خطأ خدمة"))
        self.assertEqual(len(self.gave_up), 1)
        self.assertFalse(loop.running)
        before = len(self.requests)
        self.pump(200)
        self.assertEqual(len(self.requests), before, "الحلقة كمّلت بعد ما وقفت")
        self.assertIn("3", self.gave_up[0])

    def test_soft_failure_keeps_loop_alive(self):
        loop = self.make_loop()
        loop.start()
        for _ in range(6):
            loop.note_soft_failure()
            self.pump()
        self.assertTrue(loop.running)
        self.assertEqual(self.gave_up, [])
        self.assertGreater(len(self.requests), 1)
        loop.stop()

    def test_success_resets_failure_counter(self):
        loop = self.make_loop()
        loop.start()
        self.assertFalse(loop.note_failure("خطأ"))
        self.assertFalse(loop.note_failure("خطأ"))
        loop.note_heard()
        self.assertEqual(loop.failures, 0)
        self.assertFalse(loop.note_failure("خطأ"))
        self.assertTrue(loop.running)
        loop.stop()

    def test_stop_ends_loop_immediately(self):
        loop = self.make_loop(cooldown=0.0)
        loop.start()
        loop.stop()
        before = len(self.requests)
        loop.note_heard()
        loop.note_speaking(False)
        self.pump(200)
        self.assertEqual(len(self.requests), before)
        self.assertFalse(loop.running)

    def test_soft_failure_classifier(self):
        self.assertTrue(noni.is_soft_listen_failure(noni.MIC_TIMEOUT_MESSAGE))
        self.assertTrue(noni.is_soft_listen_failure(noni.MIC_UNKNOWN_MESSAGE))
        self.assertFalse(noni.is_soft_listen_failure(noni.MIC_NO_INTERNET_MESSAGE))
        self.assertFalse(noni.is_soft_listen_failure(noni.MIC_SERVICE_MESSAGE))


@unittest.skipUnless(noni.QT_AVAILABLE, "PySide6 not installed")
class TestContinuousUI(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from PySide6.QtWidgets import QApplication
        cls.app = QApplication.instance() or QApplication([])

    def test_one_shot_listen_without_microphone_does_not_crash(self):
        import time as _time
        with tempfile.TemporaryDirectory() as tmp:
            orig_paths = (noni.COMMANDS_PATH, noni.CONFIG_PATH, noni.HISTORY_PATH)
            try:
                noni.COMMANDS_PATH = Path(tmp) / "commands.json"
                noni.CONFIG_PATH = Path(tmp) / "config.json"
                noni.HISTORY_PATH = Path(tmp) / "history.json"
                win = noni.NoniWindow()
                win.toggle_listening()  # الوضع المستمر مغلق => استماع مرة واحدة
                self.assertFalse(win.listen_loop.running)
                end = _time.monotonic() + 4.0
                while _time.monotonic() < end:
                    self.app.processEvents()
                    _time.sleep(0.02)
                self.assertIsNotNone(win.listen_worker)
                self.assertFalse(win.listen_worker.isRunning())
                self.app.processEvents()
                self.assertIn("جاهزة للاستماع", win.mic_state.text())
                win.close()
            finally:
                noni.COMMANDS_PATH, noni.CONFIG_PATH, noni.HISTORY_PATH = orig_paths

    def test_continuous_state_and_settings(self):
        with tempfile.TemporaryDirectory() as tmp:
            orig_paths = (noni.COMMANDS_PATH, noni.CONFIG_PATH, noni.HISTORY_PATH)
            try:
                noni.COMMANDS_PATH = Path(tmp) / "commands.json"
                noni.CONFIG_PATH = Path(tmp) / "config.json"
                noni.HISTORY_PATH = Path(tmp) / "history.json"
                win = noni.NoniWindow()
                # نستبدل خطوة المايك بواجهة فارغة: نختبر آلة الحالة لا الميكروفون
                win.listen_loop.listen_requested.disconnect()
                win.listen_loop.listen_requested.connect(lambda: None)

                self.assertFalse(win.listen_loop.running)
                self.assertEqual(win.listen_button.text(), "🎙 استماع")
                win.start_continuous_listening()
                self.assertTrue(win.listen_loop.running)
                self.assertEqual(win.listen_button.text(), "■ إيقاف")
                self.assertIn("أستمع باستمرار", win.mic_state.text())
                self.assertTrue(win.listen_button.isEnabled())

                win.stop_continuous_listening()
                self.assertFalse(win.listen_loop.running)
                self.assertEqual(win.listen_button.text(), "🎙 استماع")
                self.assertIn("جاهزة للاستماع", win.mic_state.text())

                # الإعدادات تحفظ الوضع والفاصل
                win.continuous_check.setChecked(True)
                win.cooldown_spin.setValue(1200)
                win.save_settings()
                self.assertTrue(win.config["continuous_mode"])
                self.assertAlmostEqual(win.config["continuous_cooldown"], 1.2, places=3)
                self.assertAlmostEqual(win.listen_loop.cooldown, 1.2, places=3)
                win.close()
            finally:
                noni.COMMANDS_PATH, noni.CONFIG_PATH, noni.HISTORY_PATH = orig_paths


@unittest.skipUnless(noni.QT_AVAILABLE, "PySide6 not installed")
class TestAssistantNameUI(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from PySide6.QtWidgets import QApplication
        cls.app = QApplication.instance() or QApplication([])

    def test_rename_applies_everywhere_and_persists(self):
        with tempfile.TemporaryDirectory() as tmp:
            orig_paths = (noni.COMMANDS_PATH, noni.CONFIG_PATH, noni.HISTORY_PATH)
            try:
                noni.COMMANDS_PATH = Path(tmp) / "commands.json"
                noni.CONFIG_PATH = Path(tmp) / "config.json"
                noni.HISTORY_PATH = Path(tmp) / "history.json"
                win = noni.NoniWindow()
                self.assertEqual(win.assistant_name, "نوني")
                self.assertEqual(win.wake_word(), "يا نوني")

                win.assistant_name_input.setText("  سوسو  ")
                win.save_settings()
                self.assertEqual(win.assistant_name, "سوسو")
                self.assertIn("سوسو", win.windowTitle())
                self.assertEqual(win.brand_label.text(), "سوسو")
                self.assertIn("سوسو", win.page_title.text())
                self.assertIn("سوسو", win.speak_check.text())
                self.assertEqual(win.wake_word(), "يا سوسو")

                # بعد إعادة التشغيل: الاسم محفوظ في config.json
                saved = json.loads(Path(noni.CONFIG_PATH).read_text(encoding="utf-8"))
                self.assertEqual(saved["assistant_name"], "سوسو")
                win.close()
                win2 = noni.NoniWindow()
                self.assertEqual(win2.assistant_name, "سوسو")
                self.assertIn("سوسو", win2.windowTitle())
                # اسم فارغ يرجع للافتراضي
                win2.assistant_name_input.setText("   ")
                win2.save_settings()
                self.assertEqual(win2.assistant_name, "نوني")
                win2.close()
            finally:
                noni.COMMANDS_PATH, noni.CONFIG_PATH, noni.HISTORY_PATH = orig_paths
                noni.apply_assistant_fillers(noni.DEFAULT_ASSISTANT_NAME)


if __name__ == "__main__":
    unittest.main(verbosity=2)
