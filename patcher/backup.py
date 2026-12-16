"""Backup and restore manager for patched Affinity files."""

from __future__ import annotations

import json
import shutil
from datetime import datetime
from pathlib import Path
from typing import Dict, List


class BackupManager:
    """Tracks original files before patching and supports one-click restore."""

    def __init__(self, backup_root: Path) -> None:
        self.backup_root = backup_root
        self.session_dir: Path | None = None
        self.manifest: List[Dict[str, str]] = []
        self.created: List[str] = []

    def start_session(self, target_dir: Path) -> Path:
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        self.session_dir = self.backup_root / ts
        self.session_dir.mkdir(parents=True, exist_ok=True)
        self.target_dir = target_dir.resolve()
        self.manifest = []
        self.created = []
        return self.session_dir

    def record_created(self, file_path: Path) -> None:
        if self.session_dir is None:
            raise RuntimeError("Backup session not started.")
        resolved = str(file_path.resolve())
        if resolved not in self.created:
            self.created.append(resolved)

    def backup_file(self, file_path: Path) -> Path:
        if self.session_dir is None:
            raise RuntimeError("Backup session not started.")
        resolved = file_path.resolve()
        try:
            rel = resolved.relative_to(self.target_dir)
        except ValueError:
            rel = Path(resolved.name)

        dest = self.session_dir / "files" / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(resolved, dest)
        self.manifest.append(
            {
                "original": str(resolved),
                "backup": str(dest),
            }
        )
        return dest

    def save_manifest(self) -> Path:
        if self.session_dir is None:
            raise RuntimeError("Backup session not started.")
        manifest_path = self.session_dir / "manifest.json"
        payload = {
            "target_dir": str(self.target_dir),
            "created_at": datetime.now().isoformat(),
            "files": self.manifest,
            "created": self.created,
        }
        manifest_path.write_text(
            json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        return manifest_path

    @staticmethod
    def restore(session_dir: Path) -> int:
        manifest_path = session_dir / "manifest.json"
        if not manifest_path.exists():
            raise FileNotFoundError(f"找不到備份清單: {manifest_path}")
        payload = json.loads(manifest_path.read_text(encoding="utf-8"))
        restored = 0
        for item in payload.get("files", []):
            src = Path(item["backup"])
            dst = Path(item["original"])
            if src.exists():
                dst.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(src, dst)
                restored += 1
        for created_path in payload.get("created", []):
            target = Path(created_path)
            if target.exists():
                target.unlink()
                restored += 1
                try:
                    target.parent.rmdir()
                except OSError:
                    pass
        return restored

    @staticmethod
    def latest_session(backup_root: Path) -> Path | None:
        if not backup_root.exists():
            return None
        sessions = sorted(
            [p for p in backup_root.iterdir() if p.is_dir() and (p / "manifest.json").exists()],
            reverse=True,
        )
        return sessions[0] if sessions else None
