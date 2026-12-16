#!/usr/bin/env bash
# Affinity 繁體中文 GUI 補丁啟動腳本 (macOS)
set -euo pipefail

cd "$(dirname "$0")"

if ! command -v python3 >/dev/null 2>&1; then
  echo "[錯誤] 找不到 python3，請先安裝 Python 3.10 以上版本。" >&2
  exit 1
fi

python3 -m pip install -q -r requirements.txt

# 預設帶入 --codesign 以便修補 .app 後自動進行 ad-hoc 簽章
python3 patch.py --codesign "$@"
