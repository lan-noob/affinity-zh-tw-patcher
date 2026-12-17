"""End-to-end verification tests for Affinity zh-TW patcher."""

from __future__ import annotations

import json
import plistlib
import tempfile
import unittest
from pathlib import Path

from patcher.backup import BackupManager
from patcher.platforms import default_culture_for_os, patch_target
from patcher.translator import AffinityTranslator


class TestAffinityPatcher(unittest.TestCase):
    def setUp(self) -> None:
        self.translator = AffinityTranslator()

    def test_default_culture_for_os(self) -> None:
        import platform

        expected = "zh-Hant" if platform.system() == "Darwin" else "zh-TW"
        self.assertEqual(default_culture_for_os(), expected)

    def test_illustrator_terminology_and_placeholders(self) -> None:
        self.assertEqual(self.translator.translate("画板"), "工作區域")
        self.assertEqual(self.translator.translate("创建剪贴蒙版 (&M)"), "建立剪裁遮色片 (&M)")
        self.assertEqual(self.translator.translate("正片叠底"), "色彩增值")
        self.assertEqual(self.translator.translate("导出 %@ 到 %1$@"), "轉存 %@ 到 %1$@")
        self.assertEqual(self.translator.translate("Artboard"), "工作區域")
        self.assertEqual(self.translator.translate("Expand Stroke"), "外框筆畫")

    def test_key_overrides_and_help_wording(self) -> None:
        self.assertEqual(
            self.translator.translate("返回", key="MoveToBackCommand.Text"),
            "移至最後",
        )
        self.assertEqual(
            self.translator.translate("返回", key="Move to Back"),
            "移至最後",
        )
        self.assertEqual(self.translator.translate("返回"), "返回")
        self.assertEqual(self.translator.translate("帮助"), "說明")
        self.assertEqual(self.translator.translate("帮助改进产品"), "幫助改進產品")

    def test_macos_and_json_patch_and_restore(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            app_dir = root / "Affinity.app" / "Contents" / "Resources" / "zh-Hans.lproj"
            app_dir.mkdir(parents=True)

            # 1. Text .strings
            strings_file = app_dir / "Localizable.strings"
            strings_file.write_text(
                '"menu.export" = "导出画板";\n"menu.mask" = "添加图层蒙版";\n',
                encoding="utf-8",
            )

            # 2. Binary .loctable
            loctable_file = root / "Affinity.app" / "Contents" / "Resources" / "Main.loctable"
            loctable_data = {
                "en": {"k1": "Stroke"},
                "zh_CN": {"k1": "描边", "k2": "转为曲线"},
            }
            loctable_file.write_bytes(plistlib.dumps(loctable_data, fmt=plistlib.FMT_BINARY))

            # 3. JSON
            json_file = app_dir / "ui.json"
            json_file.write_text(
                json.dumps({"panel": "色板", "mode": "正片叠底"}, ensure_ascii=False),
                encoding="utf-8",
            )

            backup_mgr = BackupManager(root / "backups")
            diffs = patch_target(
                root / "Affinity.app",
                self.translator,
                backup_mgr=backup_mgr,
                mode="overwrite",
            )
            self.assertGreaterEqual(len(diffs), 6)

            # Verify patched contents
            self.assertIn("轉存工作區域", strings_file.read_text(encoding="utf-8"))
            self.assertIn("圖層遮色片", strings_file.read_text(encoding="utf-8"))

            patched_loc = plistlib.loads(loctable_file.read_bytes())
            self.assertEqual(patched_loc["en"]["k1"], "Stroke")
            self.assertEqual(patched_loc["zh_CN"]["k1"], "筆畫")
            self.assertEqual(patched_loc["zh_CN"]["k2"], "建立外框")

            patched_json = json.loads(json_file.read_text(encoding="utf-8"))
            self.assertEqual(patched_json["panel"], "色票")
            self.assertEqual(patched_json["mode"], "色彩增值")

            # Verify restore
            restored_count = BackupManager.restore(backup_mgr.session_dir)
            self.assertEqual(restored_count, 3)
            self.assertIn("导出画板", strings_file.read_text(encoding="utf-8"))

    def test_add_mode_and_restore(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            app_dir = root / "Affinity.app" / "Contents" / "Resources" / "zh-Hans.lproj"
            app_dir.mkdir(parents=True)

            strings_file = app_dir / "Localizable.strings"
            strings_file.write_text(
                '"menu.export" = "导出画板";\n',
                encoding="utf-8",
            )

            loctable_file = root / "Affinity.app" / "Contents" / "Resources" / "Main.loctable"
            loctable_data = {
                "en": {"k1": "Stroke"},
                "zh_CN": {"k1": "描边"},
            }
            loctable_file.write_bytes(plistlib.dumps(loctable_data, fmt=plistlib.FMT_BINARY))

            backup_mgr = BackupManager(root / "backups")
            diffs = patch_target(
                root / "Affinity.app",
                self.translator,
                backup_mgr=backup_mgr,
                mode="add",
                target_culture="zh-TW",
            )
            self.assertGreaterEqual(len(diffs), 2)

            # zh-Hans must remain untouched
            self.assertIn("导出画板", strings_file.read_text(encoding="utf-8"))

            # zh-TW.lproj must be created with Traditional Chinese
            tw_strings = root / "Affinity.app" / "Contents" / "Resources" / "zh-TW.lproj" / "Localizable.strings"
            self.assertTrue(tw_strings.exists())
            self.assertIn("轉存工作區域", tw_strings.read_text(encoding="utf-8"))

            # .loctable must retain zh_CN and add zh-TW / zh_TW / zh-Hant
            patched_loc = plistlib.loads(loctable_file.read_bytes())
            self.assertEqual(patched_loc["zh_CN"]["k1"], "描边")
            self.assertEqual(patched_loc["zh-TW"]["k1"], "筆畫")
            self.assertEqual(patched_loc["zh_TW"]["k1"], "筆畫")
            self.assertEqual(patched_loc["zh-Hant"]["k1"], "筆畫")

            # Restore must remove created files and restore .loctable
            restored_count = BackupManager.restore(backup_mgr.session_dir)
            self.assertGreaterEqual(restored_count, 2)
            self.assertFalse(tw_strings.exists())
            restored_loc = plistlib.loads(loctable_file.read_bytes())
            self.assertNotIn("zh-TW", restored_loc)
            self.assertEqual(restored_loc["zh_CN"]["k1"], "描边")


if __name__ == "__main__":
    unittest.main()
