# Affinity 繁體中文 GUI 補丁啟動腳本 (Windows PowerShell)
param(
    [string]$Target = "",
    [ValidateSet("add", "overwrite")]
    [string]$Mode = "add",
    [string]$Culture = "zh-TW",
    [switch]$DryRun,
    [switch]$Restore
)

$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot

if (-not (Get-Command python -ErrorAction SilentlyContinue)) {
    Write-Error "找不到 Python，請先安裝 Python 3.10 以上版本。"
    exit 1
}

python -m pip install -q -r requirements.txt

$argsList = @("patch.py", "--mode", $Mode, "--culture", $Culture)
if ($Target -ne "") { $argsList += @("--target", $Target) }
if ($DryRun) { $argsList += "--dry-run" }
if ($Restore) { $argsList += "--restore" }

python @argsList
