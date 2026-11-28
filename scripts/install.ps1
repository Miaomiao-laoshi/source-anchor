<#
.SYNOPSIS
  Install or uninstall Source Anchor for DSH, Antigravity, Claude Code, or shared ~/.agents.
.EXAMPLE
  .\scripts\install.ps1 -Target dsh
  .\scripts\install.ps1 -Target all
  .\scripts\install.ps1 -Target dsh -Uninstall
#>
[CmdletBinding()]
param(
    [string[]]$Target = @("dsh"),
    [string]$HomeDir = "",
    [string]$DshHome = "",
    [switch]$Uninstall
)

$ErrorActionPreference = "Stop"
$RepoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$SkillSrc = Join-Path $RepoRoot "skills\source-anchor"
$RuleSrc = Join-Path $RepoRoot "rules\AGENTS.md"
$StartMarker = "<!-- source-anchor:start -->"
$EndMarker = "<!-- source-anchor:end -->"
$AllowedTargets = @("dsh", "antigravity", "claude", "agents", "all")

$CustomHome = $HomeDir.Length -gt 0
$ResolvedHome = if ($CustomHome) { $HomeDir } else { $HOME }
$ResolvedDshHome = if ($DshHome.Length -gt 0) {
    $DshHome
} elseif (-not $CustomHome -and $env:DSH_HOME) {
    $env:DSH_HOME
} else {
    Join-Path $ResolvedHome ".dsh"
}
$ResolvedAgentsHome = if (-not $CustomHome -and $env:DSH_AGENTS_HOME) {
    $env:DSH_AGENTS_HOME
} else {
    Join-Path $ResolvedHome ".agents"
}

$ParsedTargets = @()
foreach ($raw in $Target) {
    foreach ($part in ($raw -split ",")) {
        $trimmed = $part.Trim().ToLowerInvariant()
        if ($trimmed.Length -eq 0) { continue }
        if ($AllowedTargets -notcontains $trimmed) {
            throw "Invalid target '$trimmed'. Allowed values: $($AllowedTargets -join ', ')"
        }
        $ParsedTargets += $trimmed
    }
}
if ($ParsedTargets.Count -eq 0) {
    $ParsedTargets = @("dsh")
}

$ResolvedTargets = if ($ParsedTargets -contains "all") {
    @("dsh", "antigravity", "claude", "agents")
} else {
    $ParsedTargets | Select-Object -Unique
}

function Copy-DirectoryClean {
    param([string]$Source, [string]$Destination)
    if (-not (Test-Path $Destination)) {
        New-Item -ItemType Directory -Path $Destination -Force | Out-Null
    }
    $srcResolved = (Resolve-Path $Source).Path
    Get-ChildItem -Path $srcResolved -Recurse -Force | ForEach-Object {
        $rel = $_.FullName.Substring($srcResolved.Length).TrimStart('\', '/')
        $targetPath = Join-Path $Destination $rel
        if ($_.PSIsContainer) {
            if (-not (Test-Path $targetPath)) {
                New-Item -ItemType Directory -Path $targetPath -Force | Out-Null
            }
        } else {
            $parentDir = Split-Path -Parent $targetPath
            if (-not (Test-Path $parentDir)) {
                New-Item -ItemType Directory -Path $parentDir -Force | Out-Null
            }
            Copy-Item -Path $_.FullName -Destination $targetPath -Force
        }
    }
}

function Remove-DirectorySafe {
    param([string]$TargetDir)
    if (-not (Test-Path $TargetDir)) { return }
    Get-ChildItem -Path $TargetDir -Recurse -File -Force | ForEach-Object {
        Remove-Item -Path $_.FullName -Force -ErrorAction SilentlyContinue
    }
    try {
        Remove-Item -Path $TargetDir -Recurse -Force -ErrorAction Stop
    } catch {
        Write-Warning "Could not remove watched directory '$TargetDir' directly (contents cleared): $_"
    }
}

function Set-MarkedBlock {
    param([string]$FilePath, [string]$Body)
    $parent = Split-Path -Parent $FilePath
    if (-not (Test-Path $parent)) {
        New-Item -ItemType Directory -Path $parent -Force | Out-Null
    }
    $block = "$StartMarker`n$($Body.TrimEnd())`n$EndMarker`n"
    if (-not (Test-Path $FilePath)) {
        [System.IO.File]::WriteAllText($FilePath, $block, [System.Text.UTF8Encoding]::new($false))
        return
    }
    $existing = [System.IO.File]::ReadAllText($FilePath, [System.Text.UTF8Encoding]::new($false))
    $pattern = "(?s)$([regex]::Escape($StartMarker)).*?$([regex]::Escape($EndMarker))\r?\n?"
    if ($existing -match $pattern) {
        $updated = [regex]::Replace($existing, $pattern, { param($m) $block }, 1)
    } else {
        $trimmed = $existing.TrimEnd("`r", "`n")
        $updated = if ($trimmed.Length -gt 0) { "$trimmed`n`n$block" } else { $block }
    }
    [System.IO.File]::WriteAllText($FilePath, $updated, [System.Text.UTF8Encoding]::new($false))
}

function Remove-MarkedBlock {
    param([string]$FilePath)
    if (-not (Test-Path $FilePath)) { return }
    $existing = [System.IO.File]::ReadAllText($FilePath, [System.Text.UTF8Encoding]::new($false))
    $pattern = "(?s)\r?\n*$([regex]::Escape($StartMarker)).*?$([regex]::Escape($EndMarker))\r?\n?"
    $updated = [regex]::Replace($existing, $pattern, "").Trim()
    if ($updated.Length -eq 0) {
        Remove-Item -Path $FilePath -Force
    } else {
        [System.IO.File]::WriteAllText($FilePath, "$updated`n", [System.Text.UTF8Encoding]::new($false))
    }
}

$RuleBody = [System.IO.File]::ReadAllText($RuleSrc, [System.Text.UTF8Encoding]::new($false))

foreach ($t in $ResolvedTargets) {
    switch ($t) {
        "dsh" {
            $skillDest = Join-Path $ResolvedDshHome "skills\source-anchor"
            $agentsDest = Join-Path $ResolvedDshHome "AGENTS.md"
            if ($Uninstall) {
                Remove-DirectorySafe -TargetDir $skillDest
                Remove-MarkedBlock -FilePath $agentsDest
                Write-Host "[dsh] Removed $skillDest and source-anchor block from $agentsDest"
            } else {
                Copy-DirectoryClean -Source $SkillSrc -Destination $skillDest
                Set-MarkedBlock -FilePath $agentsDest -Body $RuleBody
                Write-Host "[dsh] Installed skill -> $skillDest"
                Write-Host "[dsh] Installed guardrails -> $agentsDest"
            }
        }
        "antigravity" {
            $pluginDest = Join-Path $ResolvedHome ".gemini\config\plugins\source-anchor"
            if ($Uninstall) {
                Remove-DirectorySafe -TargetDir $pluginDest
                Write-Host "[antigravity] Removed $pluginDest"
            } else {
                if (-not (Test-Path $pluginDest)) {
                    New-Item -ItemType Directory -Path $pluginDest -Force | Out-Null
                }
                Copy-Item -Path (Join-Path $RepoRoot "plugin.json") -Destination (Join-Path $pluginDest "plugin.json") -Force
                Copy-DirectoryClean -Source (Join-Path $RepoRoot "assets") -Destination (Join-Path $pluginDest "assets")
                Copy-DirectoryClean -Source (Join-Path $RepoRoot "rules") -Destination (Join-Path $pluginDest "rules")
                Copy-DirectoryClean -Source (Join-Path $RepoRoot "skills") -Destination (Join-Path $pluginDest "skills")
                Write-Host "[antigravity] Installed plugin -> $pluginDest"
            }
        }
        "claude" {
            $skillDest = Join-Path $ResolvedHome ".claude\skills\source-anchor"
            $claudeMd = Join-Path $ResolvedHome ".claude\CLAUDE.md"
            if ($Uninstall) {
                Remove-DirectorySafe -TargetDir $skillDest
                Remove-MarkedBlock -FilePath $claudeMd
                Write-Host "[claude] Removed $skillDest and source-anchor block from $claudeMd"
            } else {
                Copy-DirectoryClean -Source $SkillSrc -Destination $skillDest
                Set-MarkedBlock -FilePath $claudeMd -Body $RuleBody
                Write-Host "[claude] Installed skill -> $skillDest"
                Write-Host "[claude] Installed guardrails -> $claudeMd"
            }
        }
        "agents" {
            $skillDest = Join-Path $ResolvedAgentsHome "skills\source-anchor"
            if ($Uninstall) {
                Remove-DirectorySafe -TargetDir $skillDest
                Write-Host "[agents] Removed $skillDest"
            } else {
                Copy-DirectoryClean -Source $SkillSrc -Destination $skillDest
                Write-Host "[agents] Installed shared skill -> $skillDest"
            }
        }
    }
}
