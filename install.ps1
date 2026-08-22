# pdftrans-skill installer (Windows PowerShell)
#
# Usage 1 (recommended, one-liner remote install) - copy & run in PowerShell:
#   irm https://raw.githubusercontent.com/palelunar/pdftrans-skill/main/install.ps1 | iex
#
# Usage 2 (local script, per-tool selection):
#   .\install.ps1                        # install into every detected tool
#   .\install.ps1 -Tool claude           # Claude Code only
#   .\install.ps1 -Tool opencode         # opencode only
#   .\install.ps1 -Tool dsh -HarnessPath C:\path\to\deepseek-harness
param(
    [ValidateSet('all', 'claude', 'opencode', 'dsh')]
    [string]$Tool = 'all',
    [string]$HarnessPath = $env:DSH_HOME
)

$ErrorActionPreference = 'Stop'

# ---- Locate sources: local script uses the repo copy; remote (irm|iex) mode clones on the fly ----
$ScriptPath = $MyInvocation.MyCommand.Path
$LocalSrc1 = $null; $LocalSrc2 = $null; $TmpClone = $null
if ($ScriptPath) {
    $ScriptDir = Split-Path -Parent $ScriptPath
    $LocalSrc1 = Join-Path $ScriptDir 'claude-code\pdftrans'
    $LocalSrc2 = Join-Path $ScriptDir 'deepseek-harness\pdftrans'
} else {
    $TmpClone = Join-Path $env:TEMP ('pdftrans-install-' + [guid]::NewGuid().ToString('N'))
    Write-Host '[install] remote mode: downloading skill repo...' -ForegroundColor Cyan
    git clone --depth 1 https://github.com/palelunar/pdftrans-skill.git $TmpClone
    if ($LASTEXITCODE -ne 0) { throw 'Download failed. Check your network/proxy and retry, or use local script mode.' }
    $LocalSrc1 = Join-Path $TmpClone 'claude-code\pdftrans'
    $LocalSrc2 = Join-Path $TmpClone 'deepseek-harness\pdftrans'
}

$installed = $false

function Install-Into([string]$Src, [string]$DstDir, [string]$ToolName) {
    if (-not (Test-Path $Src)) { Write-Warning "Source dir not found: $Src (skipped)"; return }
    New-Item -ItemType Directory -Force -Path $DstDir | Out-Null
    $dst = Join-Path $DstDir 'pdftrans'
    if (Test-Path $dst) { Remove-Item $dst -Recurse -Force }
    Copy-Item $Src $dst -Recurse -Force
    Write-Host "[install] $ToolName -> $dst (installed; takes effect after restarting the session)" -ForegroundColor Green
    $script:installed = $true
}

try {
    switch ($Tool) {
        'claude'   { Install-Into $LocalSrc1 "$HOME\.claude\skills" 'Claude Code' }
        'opencode' { Install-Into $LocalSrc1 "$HOME\.config\opencode\skill" 'opencode' }
        'dsh' {
            if (-not $HarnessPath) { throw 'Provide -HarnessPath <deepseek-harness checkout path> or set env var DSH_HOME' }
            Install-Into $LocalSrc2 (Join-Path $HarnessPath '.agents\skills') 'DeepSeek Harness'
        }
        default {
            if (Test-Path "$HOME\.claude") { Install-Into $LocalSrc1 "$HOME\.claude\skills" 'Claude Code' }
            if (Test-Path "$HOME\.config\opencode") { Install-Into $LocalSrc1 "$HOME\.config\opencode\skill" 'opencode' }
            if ($HarnessPath -and (Test-Path $HarnessPath)) { Install-Into $LocalSrc2 (Join-Path $HarnessPath '.agents\skills') 'DeepSeek Harness' }
            if (-not $installed) { Write-Warning 'No supported tool directories detected. Local mode: .\install.ps1 -Tool claude | opencode | dsh -HarnessPath <path>' }
        }
    }
}
finally {
    if ($TmpClone -and (Test-Path $TmpClone)) { Remove-Item $TmpClone -Recurse -Force }
}

if ($installed) {
    Write-Host "[install] Done. Restart the tool's session, then say it in natural language (e.g. \"translate this PDF\") and pdftrans will be picked up automatically." -ForegroundColor Green
}
