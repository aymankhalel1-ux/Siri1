# -*- coding: utf-8 -*-
"""اختبارات تلقائية لوظائف وواجهة Noni AI Desktop 3.2."""

import importlib.util
import json
import os
import tempfile
import unittest
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

MODULE_PATH = Path(__file__).resolve().parent / "Noni_AI_Desktop_3.2.py"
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


if __name__ == "__main__":
    unittest.main(verbosity=2)
