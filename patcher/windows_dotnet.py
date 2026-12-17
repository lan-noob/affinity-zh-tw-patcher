"""Windows .NET satellite assembly (*.resources.dll) patcher bridge."""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import List

from .formats import DiffEntry
from .translator import AffinityTranslator

_PROJECT_DIR = Path(__file__).resolve().parent.parent / "tools" / "dotnet_res_patcher"


def _find_bundled_patcher_exe() -> Path | None:
    meipass = getattr(sys, "_MEIPASS", None)
    if meipass:
        bundled = Path(meipass) / "DotNetResPatcher.exe"
        if bundled.exists():
            return bundled
    published = _PROJECT_DIR / "publish" / "DotNetResPatcher.exe"
    if published.exists():
        return published
    return None


def is_dotnet_available() -> bool:
    return _find_bundled_patcher_exe() is not None or shutil.which("dotnet") is not None


def _run_patcher_cmd(patcher_args: List[str]) -> None:
    exe = _find_bundled_patcher_exe()
    if exe is not None:
        cmd = [str(exe), *patcher_args]
    else:
        cmd = ["dotnet", "run", "--project", str(_PROJECT_DIR), "--", *patcher_args]
    subprocess.run(cmd, check=True, capture_output=True, text=True)


def patch_resources_dll(
    dll_path: Path,
    translator: AffinityTranslator,
    dry_run: bool = False,
    output_path: Path | None = None,
    target_culture: str | None = None,
) -> List[DiffEntry]:
    """Extract strings from a .resources.dll, translate them, and optionally write back."""
    if not is_dotnet_available():
        raise RuntimeError(
            "偵測到 .resources.dll，但系統尚未安裝 .NET 8 SDK (`dotnet`)，"
            "且未找到內建的 DotNetResPatcher.exe。"
        )

    diffs: List[DiffEntry] = []
    dest = output_path or dll_path

    with tempfile.TemporaryDirectory(prefix="affinity_res_") as tmp:
        tmp_dir = Path(tmp)
        extracted_json = tmp_dir / "extracted.json"
        translated_json = tmp_dir / "translated.json"
        patched_dll = tmp_dir / "patched.resources.dll"

        _run_patcher_cmd(["extract", str(dll_path), str(extracted_json)])

        data = json.loads(extracted_json.read_text(encoding="utf-8"))
        for res_name, entries in data.items():
            for key, old_val in list(entries.items()):
                new_val = translator.translate(old_val, key=key)
                if new_val != old_val:
                    diffs.append((f"{dll_path}::{res_name}::{key}", old_val, new_val))
                    entries[key] = new_val

        if (diffs or output_path is not None) and not dry_run:
            translated_json.write_text(
                json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8"
            )
            apply_args = [
                "apply",
                str(dll_path),
                str(translated_json),
                str(patched_dll),
            ]
            if target_culture:
                apply_args.append(target_culture)
            _run_patcher_cmd(apply_args)
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(patched_dll, dest)

    return diffs
