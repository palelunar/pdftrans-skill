# pdftrans-skill 一键安装脚本 (Windows PowerShell)
# 用法:
#   .\install.ps1                 # 安装到所有能检测到的工具
#   .\install.ps1 -Tool claude    # 仅 Claude Code
#   .\install.ps1 -Tool opencode  # 仅 opencode
#   .\install.ps1 -Tool dsh -HarnessPath C:\path\to\deepseek-harness
param(
    [ValidateSet('all', 'claude', 'opencode', 'dsh')]
    [string]$Tool = 'all',
    [string]$HarnessPath = $env:DSH_HOME
)

$ErrorActionPreference = 'Stop'
$RepoDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$ClaudeSrc = Join-Path $RepoDir 'claude-code\pdftrans'
$DshSrc    = Join-Path $RepoDir 'deepseek-harness\pdftrans'
$installed = $false

function Install-Into([string]$Src, [string]$DstDir, [string]$ToolName) {
    if (-not (Test-Path $Src)) { Write-Warning "找不到源目录 $Src，跳过"; return }
    New-Item -ItemType Directory -Force -Path $DstDir | Out-Null
    $dst = Join-Path $DstDir 'pdftrans'
    if (Test-Path $dst) { Remove-Item $dst -Recurse -Force }
    Copy-Item $Src $dst -Recurse -Force
    Write-Host "[install] $ToolName -> $dst (已安装，重启会话生效)" -ForegroundColor Green
    $script:installed = $true
}

switch ($Tool) {
    'claude'   { Install-Into $ClaudeSrc "$HOME\.claude\skills" 'Claude Code' }
    'opencode' { Install-Into $ClaudeSrc "$HOME\.config\opencode\skill" 'opencode' }
    'dsh' {
        if (-not $HarnessPath) { throw '请提供 -HarnessPath <deepseek-harness checkout 路径> 或设置环境变量 DSH_HOME' }
        Install-Into $DshSrc (Join-Path $HarnessPath '.agents\skills') 'DeepSeek Harness'
    }
    default {
        if (Test-Path "$HOME\.claude") { Install-Into $ClaudeSrc "$HOME\.claude\skills" 'Claude Code' }
        if (Test-Path "$HOME\.config\opencode") { Install-Into $ClaudeSrc "$HOME\.config\opencode\skill" 'opencode' }
        if ($HarnessPath -and (Test-Path $HarnessPath)) { Install-Into $DshSrc (Join-Path $HarnessPath '.agents\skills') 'DeepSeek Harness' }
        if (-not $installed) { Write-Warning '未检测到已安装的工具目录。可用: .\install.ps1 -Tool claude | opencode | dsh -HarnessPath <路径>' }
    }
}

if ($installed) {
    Write-Host "[install] 完成。重启对应工具的会话后，用自然语言说“翻译这个 PDF”即可自动调用 pdftrans。" -ForegroundColor Green
}
