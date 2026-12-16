$ErrorActionPreference = "Stop"
$RepoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
Set-Location $RepoRoot

# Refresh PATH so newly installed dotnet SDK is visible
$env:Path = [System.Environment]::GetEnvironmentVariable("Path", "Machine") + ";" + [System.Environment]::GetEnvironmentVariable("Path", "User")

if (-not (Get-Command dotnet -ErrorAction SilentlyContinue)) {
    Write-Error "找不到 dotnet 指令，請先安裝 .NET 8 SDK。"
    exit 1
}

Write-Host "[1/3] 建置獨立版 DotNetResPatcher.exe..."
dotnet publish "tools/dotnet_res_patcher/DotNetResPatcher.csproj" `
    -c Release `
    -r win-x64 `
    --self-contained true `
    -p:PublishSingleFile=true `
    -p:IncludeNativeLibrariesForSelfExtract=true `
    -o "tools/dotnet_res_patcher/publish"

Write-Host "[2/3] 安裝 Python 相依套件與 PyInstaller..."
python -m pip install -q -r requirements.txt pyinstaller

Write-Host "[3/3] 打包 Windows 單檔執行檔..."
python -m PyInstaller `
    --noconfirm `
    --clean `
    --onefile `
    --name "Affinity-zh-TW-Patcher-win-x64" `
    --add-data "glossary;glossary" `
    --add-binary "tools/dotnet_res_patcher/publish/DotNetResPatcher.exe;." `
    --collect-data opencc `
    patch.py

Write-Host "[完成] 輸出檔案: $RepoRoot\dist\Affinity-zh-TW-Patcher-win-x64.exe"
