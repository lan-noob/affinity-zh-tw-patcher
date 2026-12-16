#!/usr/bin/env bash
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$REPO_ROOT"

echo "[1/2] 安裝 Python 相依套件與 PyInstaller..."
python3 -m pip install -q -r requirements.txt pyinstaller

echo "[2/2] 打包 macOS 獨立執行檔..."
python3 -m PyInstaller \
  --noconfirm \
  --clean \
  --onefile \
  --name "Affinity-zh-Hant-Patcher-macos" \
  --add-data "glossary:glossary" \
  --collect-data opencc \
  patch.py

(cd dist && zip -q -r Affinity-zh-Hant-Patcher-macos.zip Affinity-zh-Hant-Patcher-macos)
echo "[完成] 輸出檔案: $REPO_ROOT/dist/Affinity-zh-Hant-Patcher-macos.zip"
