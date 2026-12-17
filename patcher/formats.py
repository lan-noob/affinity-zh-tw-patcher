"""Resource file readers/writers for macOS (.strings, .stringsdict, .loctable) and cross-platform (.json, .resx)."""

from __future__ import annotations

import copy
import json
import plistlib
import re
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any, List, Tuple

from .translator import AffinityTranslator

DiffEntry = Tuple[str, str, str]  # (file_path, original, translated)

# Matches standard Apple .strings key-value pairs: "key" = "value";
_STRINGS_LINE_RE = re.compile(
    r'^(\s*"((?:\\.|[^"\\])*)"\s*=\s*")((?:\\.|[^"\\])*)("\s*;.*)$'
)


def _translate_obj(
    obj: Any,
    translator: AffinityTranslator,
    file_label: str,
    diffs: List[DiffEntry],
    key: str | None = None,
) -> Any:
    if isinstance(obj, str):
        new_val = translator.translate(obj, key=key)
        if new_val != obj:
            diffs.append((file_label, obj, new_val))
        return new_val
    if isinstance(obj, list):
        return [_translate_obj(item, translator, file_label, diffs) for item in obj]
    if isinstance(obj, dict):
        return {
            k: _translate_obj(
                v, translator, file_label, diffs, key=k if isinstance(k, str) else None
            )
            for k, v in obj.items()
        }
    return obj


def patch_json_file(
    path: Path,
    translator: AffinityTranslator,
    dry_run: bool = False,
    output_path: Path | None = None,
) -> List[DiffEntry]:
    diffs: List[DiffEntry] = []
    raw = path.read_text(encoding="utf-8")
    data = json.loads(raw)
    updated = _translate_obj(data, translator, str(path), diffs)
    if (diffs or output_path is not None) and not dry_run:
        dest = output_path or path
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(
            json.dumps(updated, ensure_ascii=False, indent=2), encoding="utf-8"
        )
    return diffs


def patch_strings_file(
    path: Path,
    translator: AffinityTranslator,
    dry_run: bool = False,
    output_path: Path | None = None,
) -> List[DiffEntry]:
    """Patch macOS .strings file (supports binary/XML plist and UTF-16/UTF-8 text)."""
    diffs: List[DiffEntry] = []
    raw_bytes = path.read_bytes()
    dest = output_path or path

    # 1. Try binary/XML plist first (common in compiled macOS apps)
    if raw_bytes.startswith(b"bplist") or raw_bytes.lstrip().startswith(b"<?xml"):
        fmt = (
            plistlib.FMT_BINARY
            if raw_bytes.startswith(b"bplist")
            else plistlib.FMT_XML
        )
        data = plistlib.loads(raw_bytes)
        updated = _translate_obj(data, translator, str(path), diffs)
        if (diffs or output_path is not None) and not dry_run:
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(plistlib.dumps(updated, fmt=fmt))
        return diffs

    # 2. Fallback to text .strings (UTF-16 with BOM or UTF-8)
    encoding = "utf-8"
    if raw_bytes.startswith((b"\xff\xfe", b"\xfe\xff")):
        encoding = "utf-16"
    elif raw_bytes.startswith(b"\xef\xbb\xbf"):
        encoding = "utf-8-sig"

    text = raw_bytes.decode(encoding)
    out_lines: List[str] = []
    for line in text.splitlines(keepends=True):
        m = _STRINGS_LINE_RE.match(line.rstrip("\r\n"))
        if m:
            prefix, raw_key, val, suffix = m.groups()
            new_val = translator.translate(val, key=raw_key)
            if new_val != val:
                diffs.append((str(path), val, new_val))
            ending = "\r\n" if line.endswith("\r\n") else ("\n" if line.endswith("\n") else "")
            out_lines.append(f"{prefix}{new_val}{suffix}{ending}")
        else:
            out_lines.append(line)

    if (diffs or output_path is not None) and not dry_run:
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes("".join(out_lines).encode(encoding))
    return diffs


def patch_stringsdict_file(
    path: Path,
    translator: AffinityTranslator,
    dry_run: bool = False,
    output_path: Path | None = None,
) -> List[DiffEntry]:
    """Patch macOS .stringsdict plist file."""
    diffs: List[DiffEntry] = []
    raw_bytes = path.read_bytes()
    fmt = (
        plistlib.FMT_BINARY if raw_bytes.startswith(b"bplist") else plistlib.FMT_XML
    )
    data = plistlib.loads(raw_bytes)
    updated = _translate_obj(data, translator, str(path), diffs)
    if (diffs or output_path is not None) and not dry_run:
        dest = output_path or path
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(plistlib.dumps(updated, fmt=fmt))
    return diffs


def patch_loctable_file(
    path: Path,
    translator: AffinityTranslator,
    dry_run: bool = False,
    add_culture: str | None = None,
) -> List[DiffEntry]:
    """Patch Apple .loctable binary plist (adds zh-Hant/zh_TW or overwrites zh_CN/zh-Hans)."""
    diffs: List[DiffEntry] = []
    raw_bytes = path.read_bytes()
    fmt = (
        plistlib.FMT_BINARY if raw_bytes.startswith(b"bplist") else plistlib.FMT_XML
    )
    data = plistlib.loads(raw_bytes)
    if not isinstance(data, dict):
        return diffs

    zh_keys = [k for k in data.keys() if k.lower() in ("zh_cn", "zh-hans", "zh_hans")]
    if add_culture:
        if zh_keys:
            source_obj = copy.deepcopy(data[zh_keys[0]])
            translated = _translate_obj(
                source_obj, translator, f"{path}[{zh_keys[0]}->{add_culture}]", diffs
            )
            data[add_culture] = translated
            if add_culture.lower() in ("zh-tw", "zh-hant"):
                data["zh_TW"] = copy.deepcopy(translated)
                data["zh-Hant"] = copy.deepcopy(translated)
    else:
        for lang_key in zh_keys:
            data[lang_key] = _translate_obj(
                data[lang_key], translator, f"{path}[{lang_key}]", diffs
            )

    if diffs and not dry_run:
        path.write_bytes(plistlib.dumps(data, fmt=fmt))
    return diffs


def patch_resx_file(
    path: Path,
    translator: AffinityTranslator,
    dry_run: bool = False,
    output_path: Path | None = None,
) -> List[DiffEntry]:
    """Patch .NET .resx XML resource file."""
    diffs: List[DiffEntry] = []
    tree = ET.parse(path)
    root = tree.getroot()
    for data_el in root.findall("data"):
        val_el = data_el.find("value")
        if val_el is not None and val_el.text:
            old_val = val_el.text
            res_key = data_el.attrib.get("name")
            new_val = translator.translate(old_val, key=res_key)
            if new_val != old_val:
                diffs.append((str(path), old_val, new_val))
                val_el.text = new_val
    if (diffs or output_path is not None) and not dry_run:
        dest = output_path or path
        dest.parent.mkdir(parents=True, exist_ok=True)
        tree.write(dest, encoding="utf-8", xml_declaration=True)
    return diffs
