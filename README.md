# Affinity 繁體中文（zh-TW / zh-Hant）GUI 補丁包

專為 **Affinity（含 Canva 整合版 V3 與 V2）** 設計的跨平台繁體中文介面補丁工具，同時支援 **Windows** 與 **macOS**，並參照 **Adobe Illustrator** 台灣繁體中文術語慣例進行校正。

- **預設繁簡並存（`add` 模式）**：自動依作業系統新增獨立的繁體中文選項（Windows 為 `zh-TW`「中文(台灣)」，macOS 為 `zh-Hant`），保留原本的簡體中文，兩者可隨時於設定選單自由切換。亦支援 `--mode overwrite` 覆蓋模式。
- **不夾帶官方二進位檔案**：本專案僅包含補丁程式與台灣設計術語詞庫，安全合規。

---

## 一、給一般設計師（免安裝 Python / .NET 的獨立執行檔）

如果你不想安裝 Python 或開發工具，請直接前往本專案的 **[GitHub Releases](https://github.com/lan-noob/affinity-zh-tw-patcher/releases)** 頁面下載對應系統的獨立執行檔：

### Windows（需官網 EXE / MSI 安裝版）
1. 下載 `Affinity-zh-TW-Patcher-win-x64.exe`。
2. 對該執行檔按右鍵 → 選擇 **「以系統管理員身分執行」**。
3. 等待畫面顯示完成後按 Enter 結束。
4. 開啟 Affinity，前往 **Settings > General > Language**，選擇 **中文(台灣)** 並重新啟動軟體即可。

> **還原方式**：若想移除補丁，在 PowerShell 執行 `.\Affinity-zh-TW-Patcher-win-x64.exe --restore`。

### macOS（需官網 DMG 安裝版，實驗性支援）
1. 下載 `Affinity-zh-Hant-Patcher-macos.zip` 並解壓縮。
2. 開啟「終端機（Terminal）」，執行：
   ```bash
   chmod +x Affinity-zh-Hant-Patcher-macos
   sudo ./Affinity-zh-Hant-Patcher-macos
   ```
   *(程式會自動新增 `zh-Hant.lproj`、更新 `.loctable` 並執行 ad-hoc 簽章 `codesign --force --deep --sign -`。)*
3. 重新啟動 Affinity，於語言設定切換為 **繁體中文**（或依系統語言自動套用）。

---

## 二、給進階用戶／開發者（原始碼方式）

### 環境需求
- **Python 3.10+**
- **Windows**：若目標包含 `.resources.dll`（從原始碼執行時），需安裝 **.NET 8 SDK**（`winget install Microsoft.DotNet.SDK.8`）。
- **macOS**：Xcode Command Line Tools（提供 `codesign`）。

### 使用方式

```bash
# 1. 安裝相依套件
pip install -r requirements.txt

# 2. 先預覽翻譯與匯出對照表（不修改任何檔案）
python patch.py --dry-run --export-diff diff_preview.csv

# 3. 正式套用（Windows 預設 zh-TW；macOS 預設 zh-Hant）
# Windows（以系統管理員身分執行）：
.\run_windows.ps1 -Target "C:\Program Files\Affinity\Affinity"

# macOS：
chmod +x run_macos.sh
sudo ./run_macos.sh --target "/Applications/Affinity.app"

# 4. 一鍵還原原始檔案
python patch.py --restore
```

### 自訂術語詞庫
編輯以下兩個 JSON 後重新執行補丁即可：
- [glossary/ai_zh_tw.json](glossary/ai_zh_tw.json)：簡體中文 → Adobe Illustrator 台灣繁體中文對照表（如 `画板`→`工作區域`、`描边`→`筆畫`、`蒙版`→`遮色片`、`色板`→`色票`、`正片叠底`→`色彩增值`）
- [glossary/en_to_zh_tw.json](glossary/en_to_zh_tw.json)：英文殘留名詞補譯表

### 自行打包獨立執行檔
- **Windows**：執行 `powershell -ExecutionPolicy Bypass -File scripts/build_windows.ps1`，輸出位於 `dist/Affinity-zh-TW-Patcher-win-x64.exe`。
- **macOS**：執行 `bash scripts/build_macos.sh`，輸出位於 `dist/Affinity-zh-Hant-Patcher-macos.zip`。

---

## 三、相容性與已知限制

| 平台 / 安裝來源 | 支援狀態 | 說明 |
| :--- | :---: | :--- |
| **Windows — 官網 EXE / MSI 版** | ✅ **已實機驗證** | 已於 Affinity 3.3.3.5004 驗證通過，可新增「中文(台灣)」語系。 |
| **Windows — Microsoft Store / MSIX 版** | ❌ 不支援 | 受 Windows 數位簽章與 `WindowsApps` 完整性保護，請改裝官網 EXE / MSI 版。 |
| **macOS — 官網 DMG 版** | 🧪 **實驗性支援** | 已依 macOS `.lproj` / `.loctable` / `Info.plist` 規範實作並支援重簽，但**尚未於 macOS 實機測試**（歡迎 macOS 使用者回報測試結果）；部分編譯於 `.nib` 內的字串可能仍維持原文。 |
| **macOS — Mac App Store 版** | ❌ 不建議 | 受沙盒與 App Store 收據驗證限制，重簽後可能無法啟動或登入異常。 |

---

## 四、Affinity 更新後怎麼辦？

Affinity 每次版本更新都會覆蓋安裝目錄內的資源檔，因此**更新後需要重新執行一次補丁**。
- 本工具採用**動態抽取＋翻譯**（並非死綁舊版 DLL），只要重新執行一次獨立執行檔（約 10～15 秒）即可自動把新版新增的介面字串也一併繁化。
- 若使用獨立執行檔，平時可將執行檔保留在桌面或常用資料夾，更新完 Affinity 後右鍵再跑一次即可。

---

## 五、免責聲明

- 本專案為社群開發之非官方輔助工具，與 Canva / Serif 無任何隸屬關係。
- 補丁套用前會自動備份受影響的原始檔案至 `~/.affinity-zh-tw-backup/<時間戳記>`，可隨時透過 `--restore` 還原；使用前請自行評估風險。

---

## 相關教學資源

搭配 **Affinity (by Canva) 使用者教學指南（Adobe Illustrator 使用者專屬轉移手冊）** 一起使用效果最佳：

- 互動式網頁指南：https://lan-noob.github.io/canva-affinity-guide/
- 簡報 PDF 下載：https://lan-noob.github.io/canva-affinity-guide/Canva_Affinity_Tutorial_Slides.pdf
- 教學指南專案原始碼：https://github.com/lan-noob/canva-affinity-guide
