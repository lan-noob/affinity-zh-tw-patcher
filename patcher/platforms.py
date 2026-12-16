"""Platform auto-discovery and resource patching orchestrator for Windows & macOS."""

from __future__ import annotations

import os
import platform
import plistlib
from pathlib import Path
from typing import List

from .backup import BackupManager
from .formats import (
    DiffEntry,
    patch_json_file,
    patch_loctable_file,
    patch_resx_file,
    patch_strings_file,
    patch_stringsdict_file,
)
from .translator import AffinityTranslator
from .windows_dotnet import patch_resources_dll

ZH_HANS_DIR_NAMES = {"zh-hans", "zh-hans.lproj", "zh_cn", "zh-cn", "zh_cn.lproj"}


def default_culture_for_os() -> str:
    """Return the native Traditional Chinese culture code for the current OS."""
    return "zh-Hant" if platform.system() == "Darwin" else "zh-TW"


def detect_affinity_targets() -> List[Path]:
    """Auto-detect installed Affinity directories on Windows or macOS."""
    system = platform.system()
    found: List[Path] = []

    if system == "Windows":
        candidates = [
            Path(os.environ.get("ProgramFiles", r"C:\Program Files")) / "Affinity",
            Path(os.environ.get("ProgramFiles", r"C:\Program Files")) / "Serif",
            Path(os.environ.get("LOCALAPPDATA", "")) / "Programs" / "Affinity",
        ]
        for base in candidates:
            if base.exists() and base.is_dir():
                found.append(base)
    elif system == "Darwin":
        apps_dir = Path("/Applications")
        if apps_dir.exists():
            for app in sorted(apps_dir.glob("Affinity*.app")):
                if app.is_dir():
                    found.append(app)

    return found


def _is_inside_zh_hans(path: Path) -> bool:
    return any(part.lower() in ZH_HANS_DIR_NAMES for part in path.parts)


def discover_resource_files(target_dir: Path) -> List[Path]:
    """Find all candidate zh-Hans localization files inside an Affinity installation."""
    files: List[Path] = []
    for path in target_dir.rglob("*"):
        if not path.is_file():
            continue
        suffix = path.suffix.lower()
        name_lower = path.name.lower()

        # .loctable contains multiple languages in one file (including zh_CN / zh-Hans)
        if suffix == ".loctable":
            files.append(path)
            continue

        # Only patch files inside zh-Hans / zh-Hans.lproj / zh_CN folders
        if not _is_inside_zh_hans(path):
            continue

        if name_lower.endswith(".resources.dll") or suffix in (
            ".strings",
            ".stringsdict",
            ".json",
            ".resx",
        ):
            files.append(path)

    return sorted(files)


def _map_to_target_culture(path: Path, target_culture: str) -> Path:
    """Map a zh-Hans / zh-Hans.lproj path to target_culture (e.g. zh-Hant / zh-Hant.lproj)."""
    new_parts = []
    for part in path.parts:
        low = part.lower()
        if low in ("zh-hans", "zh_cn", "zh-cn"):
            new_parts.append(target_culture)
        elif low in ("zh-hans.lproj", "zh_cn.lproj", "zh-cn.lproj"):
            new_parts.append(f"{target_culture}.lproj")
        else:
            new_parts.append(part)
    return Path(*new_parts)


def _ensure_macos_info_plist_localization(
    target_dir: Path,
    target_culture: str,
    backup_mgr: BackupManager | None,
    dry_run: bool,
) -> None:
    """Append target_culture to CFBundleLocalizations in macOS Info.plist if that key exists."""
    info_plist = target_dir / "Contents" / "Info.plist"
    if not info_plist.exists():
        return
    raw = info_plist.read_bytes()
    fmt = plistlib.FMT_BINARY if raw.startswith(b"bplist") else plistlib.FMT_XML
    data = plistlib.loads(raw)
    if not isinstance(data, dict):
        return
    locs = data.get("CFBundleLocalizations")
    if isinstance(locs, list) and target_culture not in locs:
        if not dry_run:
            if backup_mgr:
                backup_mgr.backup_file(info_plist)
            locs.append(target_culture)
            info_plist.write_bytes(plistlib.dumps(data, fmt=fmt))


def patch_target(
    target_dir: Path,
    translator: AffinityTranslator,
    backup_mgr: BackupManager | None = None,
    dry_run: bool = False,
    mode: str = "add",
    target_culture: str | None = None,
) -> List[DiffEntry]:
    """Patch all discovered zh-Hans localization files under target_dir."""
    target_culture = target_culture or default_culture_for_os()
    files = discover_resource_files(target_dir)
    all_diffs: List[DiffEntry] = []

    if not files:
        return all_diffs

    if backup_mgr and not dry_run:
        backup_mgr.start_session(target_dir)

    is_add = mode == "add"

    for path in files:
        suffix = path.suffix.lower()
        name_lower = path.name.lower()

        if suffix == ".loctable":
            if backup_mgr and not dry_run:
                backup_mgr.backup_file(path)
            diffs = patch_loctable_file(
                path,
                translator,
                dry_run=dry_run,
                add_culture=target_culture if is_add else None,
            )
            all_diffs.extend(diffs)
            continue

        dest = _map_to_target_culture(path, target_culture) if is_add else path
        if backup_mgr and not dry_run:
            if dest.exists():
                backup_mgr.backup_file(dest)
            else:
                backup_mgr.record_created(dest)

        out_arg = dest if is_add else None
        if name_lower.endswith(".resources.dll"):
            diffs = patch_resources_dll(
                path,
                translator,
                dry_run=dry_run,
                output_path=out_arg,
                target_culture=target_culture if is_add else None,
            )
        elif suffix == ".strings":
            diffs = patch_strings_file(
                path, translator, dry_run=dry_run, output_path=out_arg
            )
        elif suffix == ".stringsdict":
            diffs = patch_stringsdict_file(
                path, translator, dry_run=dry_run, output_path=out_arg
            )
        elif suffix == ".json":
            diffs = patch_json_file(
                path, translator, dry_run=dry_run, output_path=out_arg
            )
        elif suffix == ".resx":
            diffs = patch_resx_file(
                path, translator, dry_run=dry_run, output_path=out_arg
            )
        else:
            diffs = []

        all_diffs.extend(diffs)

    if is_add and target_dir.suffix.lower() == ".app":
        _ensure_macos_info_plist_localization(
            target_dir, target_culture, backup_mgr, dry_run
        )

    if backup_mgr and not dry_run:
        backup_mgr.save_manifest()

    return all_diffs
