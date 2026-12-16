#!/usr/bin/env python3
"""Affinity Traditional Chinese (zh-TW) GUI Patcher CLI for Windows & macOS."""

from __future__ import annotations

import argparse
import csv
import platform
import subprocess
import sys
from pathlib import Path

from patcher.backup import BackupManager
from patcher.platforms import (
    default_culture_for_os,
    detect_affinity_targets,
    discover_resource_files,
    patch_target,
)
from patcher.translator import AffinityTranslator

DEFAULT_BACKUP_ROOT = Path.home() / ".affinity-zh-tw-backup"


def export_diff_csv(diffs, out_path: Path) -> None:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with out_path.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["file", "original_zh_hans", "translated_zh_tw"])
        for file_label, old_val, new_val in diffs:
            writer.writerow([file_label, old_val, new_val])


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Affinity 繁體中文 GUI 補丁工具（支援 Windows 與 macOS，參照 Adobe Illustrator 術語）"
    )
    parser.add_argument(
        "--target",
        type=Path,
        help="指定 Affinity 安裝資料夾（Windows）或 .app 路徑（macOS）。未指定時自動偵測。",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="僅預覽翻譯結果與統計，不實際修改任何檔案。",
    )
    parser.add_argument(
        "--export-diff",
        type=Path,
        help="將所有翻譯前後對照匯出成 CSV 檔案，方便審校術語。",
    )
    parser.add_argument(
        "--backup-dir",
        type=Path,
        default=DEFAULT_BACKUP_ROOT,
        help=f"備份存放目錄（預設: {DEFAULT_BACKUP_ROOT}）",
    )
    parser.add_argument(
        "--restore",
        nargs="?",
        const="latest",
        help="從備份還原原始檔案（可填 'latest' 或指定備份子目錄路徑）。",
    )
    parser.add_argument(
        "--codesign",
        action="store_true",
        help="（僅 macOS）修補完成後自動執行 ad-hoc 簽章（codesign --force --deep --sign -）。",
    )
    parser.add_argument(
        "--mode",
        choices=["add", "overwrite"],
        default="add",
        help="補丁模式：'add' 新增獨立的繁體中文選項（預設，保留簡體中文）；'overwrite' 直接覆蓋簡體中文。",
    )
    parser.add_argument(
        "--culture",
        default=default_culture_for_os(),
        help="在 'add' 模式下新增的語系代碼（Windows 預設 zh-TW 顯示為 中文(台灣)；macOS 預設 zh-Hant）。",
    )
    args = parser.parse_args()

    is_frozen_interactive = getattr(sys, "frozen", False) and len(sys.argv) == 1
    if is_frozen_interactive and platform.system() == "Darwin":
        args.codesign = True

    def _finish(code: int) -> int:
        if is_frozen_interactive:
            try:
                input("\n按 Enter 鍵結束...")
            except EOFError:
                pass
        return code

    # Restore mode
    if args.restore:
        if args.restore == "latest":
            session_dir = BackupManager.latest_session(args.backup_dir)
            if not session_dir:
                print(f"[錯誤] 在 {args.backup_dir} 找不到任何備份紀錄。", file=sys.stderr)
                return _finish(1)
        else:
            session_dir = Path(args.restore)
        count = BackupManager.restore(session_dir)
        print(f"[完成] 已從 {session_dir} 還原 {count} 個檔案。")
        return _finish(0)

    # Resolve targets
    if args.target:
        targets = [args.target]
    else:
        targets = detect_affinity_targets()

    if not targets:
        print(
            "[提示] 未在預設路徑偵測到 Affinity 安裝目錄。\n"
            "請使用 --target 指定安裝路徑，例如：\n"
            "  Windows: python patch.py --target \"C:\\Program Files\\Affinity\\Affinity\"\n"
            "  macOS:   python3 patch.py --target \"/Applications/Affinity.app\"",
            file=sys.stderr,
        )
        return _finish(1)

    translator = AffinityTranslator()
    backup_mgr = BackupManager(args.backup_dir)
    total_diffs = []

    for target in targets:
        if not target.exists():
            print(f"[略過] 找不到路徑: {target}", file=sys.stderr)
            continue

        files = discover_resource_files(target)
        print(f"\n[掃描] {target} -> 找到 {len(files)} 個語系資源檔")
        if not files:
            print("  (未發現 zh-Hans 語系檔，請確認是否為 MSI/EXE 或 .app 版本)")
            continue

        try:
            diffs = patch_target(
                target_dir=target,
                translator=translator,
                backup_mgr=backup_mgr,
                dry_run=args.dry_run,
                mode=args.mode,
                target_culture=args.culture,
            )
        except PermissionError:
            hint = (
                "請對執行檔按右鍵選擇「以系統管理員身分執行」後再試一次。"
                if platform.system() == "Windows"
                else "請在終端機加上 sudo 執行（例如 sudo ./Affinity-zh-Hant-Patcher-macos）。"
            )
            print(f"[權限不足] 無法寫入 {target}。{hint}", file=sys.stderr)
            return _finish(1)

        total_diffs.extend(diffs)
        mode_label = "預覽 (dry-run)" if args.dry_run else (f"已新增語系 {args.culture}" if args.mode == "add" else "已覆蓋簡體中文")
        print(f"[{mode_label}] 共轉換 {len(diffs)} 筆介面字串")

        if not args.dry_run and backup_mgr.session_dir:
            print(f"[備份] 原始檔案已備份至: {backup_mgr.session_dir}")

        if args.codesign and not args.dry_run and platform.system() == "Darwin" and target.suffix == ".app":
            print(f"[簽章] 正在對 {target} 執行 macOS ad-hoc 簽章...")
            subprocess.run(
                ["codesign", "--force", "--deep", "--sign", "-", str(target)],
                check=True,
            )
            print("[簽章] 完成。")

    if args.export_diff:
        export_diff_csv(total_diffs, args.export_diff)
        print(f"\n[匯出] 翻譯對照表已儲存至: {args.export_diff}")

    return _finish(0)


if __name__ == "__main__":
    raise SystemExit(main())
