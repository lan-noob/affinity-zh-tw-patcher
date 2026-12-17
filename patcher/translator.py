"""Translation engine: OpenCC s2twp + Adobe Illustrator zh-TW glossary + English fallback."""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path
from typing import Dict, List, Optional, Tuple

try:
    from opencc import OpenCC
except ImportError:
    OpenCC = None  # type: ignore[assignment]


# Matches printf/ObjC/C# placeholders and escape sequences so they are never altered.
_PLACEHOLDER_RE = re.compile(
    r"(%(?:\d+\$)?[-+#0 ]*(?:\d+|\*)?(?:\.(?:\d+|\*))?(?:hh|h|ll|l|j|z|t|L)?[@diuoxXfFeEgGaAcspn%]"
    r"|\{[0-9a-zA-Z_.,:\- ]+\}"
    r"|\(&[A-Za-z0-9]\)"
    r"|\\[nrt\"'\\])"
)

_HAS_CJK_RE = re.compile(r"[\u4e00-\u9fff]")


class AffinityTranslator:
    """Converts Affinity zh-Hans (and untranslated English) UI strings to Taiwan zh-TW."""

    def __init__(
        self,
        glossary_path: Optional[Path] = None,
        en_glossary_path: Optional[Path] = None,
    ) -> None:
        root_dir = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent.parent))
        base_dir = root_dir / "glossary"
        self.glossary_path = glossary_path or (base_dir / "ai_zh_tw.json")
        self.en_glossary_path = en_glossary_path or (base_dir / "en_to_zh_tw.json")

        self.key_overrides: Dict[str, str] = {}
        self.exact_overrides: Dict[str, str] = {}
        self.phrase_replacements: List[Tuple[str, str]] = []
        self.en_overrides: Dict[str, str] = {}

        self._load_glossaries()
        self._cc = self._init_opencc()

    def _init_opencc(self):
        if OpenCC is None:
            raise RuntimeError(
                "尚未安裝 OpenCC，請先執行: pip install -r requirements.txt"
            )
        return OpenCC("s2twp")

    def _load_glossaries(self) -> None:
        if self.glossary_path.exists():
            data = json.loads(self.glossary_path.read_text(encoding="utf-8"))
            self.key_overrides = data.get("key_overrides", {})
            self.exact_overrides = data.get("exact_overrides", {})
            phrases = data.get("phrase_replacements", {})
            # Longest phrase first to prevent partial shadowing (e.g. 剪贴蒙版 before 蒙版)
            self.phrase_replacements = sorted(
                phrases.items(), key=lambda kv: len(kv[0]), reverse=True
            )

        if self.en_glossary_path.exists():
            en_data = json.loads(self.en_glossary_path.read_text(encoding="utf-8"))
            self.en_overrides = en_data.get("exact_overrides", {})

    def translate(self, text: str, key: Optional[str] = None) -> str:
        """Translate a single UI string while preserving placeholders and mnemonics."""
        if not text or not text.strip():
            return text

        # Preserve leading/trailing whitespace
        leading = text[: len(text) - len(text.lstrip())]
        trailing = text[len(text.rstrip()) :]
        core = text.strip()

        # 0. Key-specific override (e.g., MoveToBackCommand.Text)
        if key and key in self.key_overrides:
            return f"{leading}{self.key_overrides[key]}{trailing}"

        # 1. Exact match on Simplified Chinese overrides
        if core in self.exact_overrides:
            return f"{leading}{self.exact_overrides[core]}{trailing}"

        # 2. English fallback when no CJK characters are present
        if not _HAS_CJK_RE.search(core):
            if core in self.en_overrides:
                return f"{leading}{self.en_overrides[core]}{trailing}"
            return text

        # 3. Protect placeholders before applying phrase replacements + OpenCC
        tokens: List[str] = []

        def _stash(match: re.Match[str]) -> str:
            idx = len(tokens)
            tokens.append(match.group(0))
            return f"\uE000{idx}\uE001"

        protected = _PLACEHOLDER_RE.sub(_stash, core)

        # Apply Adobe Illustrator Taiwan terminology phrase replacements first.
        # Stash replaced Traditional Chinese terms so OpenCC s2twp won't re-alter them.
        replaced_tokens: List[str] = []
        for src, dst in self.phrase_replacements:
            if src in protected:
                idx = len(replaced_tokens)
                replaced_tokens.append(dst)
                protected = protected.replace(src, f"\uE002{idx}\uE003")

        # Run OpenCC s2twp on remaining Simplified Chinese text
        converted = self._cc.convert(protected)

        # Restore glossary-replaced terms
        for idx, dst in enumerate(replaced_tokens):
            converted = converted.replace(f"\uE002{idx}\uE003", dst)

        # Restore placeholders
        for idx, tok in enumerate(tokens):
            converted = converted.replace(f"\uE000{idx}\uE001", tok)

        return f"{leading}{converted}{trailing}"
