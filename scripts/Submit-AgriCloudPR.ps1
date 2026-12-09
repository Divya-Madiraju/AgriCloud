param(
    [string]$Title,
    [string]$CommitMessage,
    [string]$Body
)

$ErrorActionPreference = "Stop"

function Invoke-Checked {
    param([string]$Name, [scriptblock]$Command)

    Write-Host "`n========== $Name ==========" -ForegroundColor Cyan
    & $Command

    if ($LASTEXITCODE -ne 0) {
        throw "$Name failed. Stopping workflow."
    }
}

try {
    $repo = git rev-parse --show-toplevel
    if ($LASTEXITCODE -ne 0) { throw "Not inside a Git repository." }

    $branch = git branch --show-current

    if ($branch -eq "main" -or $branch -eq "master") {
        throw "Never create a PR directly from main/master. Switch to a feature branch."
    }

    if (-not $branch) { throw "Could not identify the current branch." }

    Write-Host "Branch: $branch" -ForegroundColor Green

    $status = @(git status --porcelain)

    if ($status.Count -eq 0) {
        throw "No changes found. Nothing to submit."
    }

    foreach ($line in $status) {
        $indexStatus = $line.Substring(0, 1)
        $worktreeStatus = $line.Substring(1, 1)

        if ($line.StartsWith("??") -or $worktreeStatus -ne " ") {
            throw "Unstaged or untracked changes found. Stage only the files intended for this PR, then retry."
        }
    }

    $staged = git diff --cached --name-only

    if (-not $staged) {
        throw "No staged changes. Use git add for the files you want to include."
    }

    Write-Host "`nFiles staged for this PR:" -ForegroundColor Yellow
    $staged

    if (-not $Title) {
        $Title = Read-Host "`nEnter PR title"
    }

    if (-not $CommitMessage) {
        $CommitMessage = Read-Host "Enter commit message"
    }

    if (-not $Body) {
        $Body = Read-Host "Enter a short PR description"
    }

    if (-not $Title.Trim() -or -not $CommitMessage.Trim() -or -not $Body.Trim()) {
        throw "PR title, commit message, and description are required."
    }

    $pythonExe = "C:\Users\JK\AppData\Local\Python\bin\python3.exe"

    if (-not (Test-Path $pythonExe)) {
        $pythonExe = (Get-Command python -ErrorAction Stop).Source
    }

    Invoke-Checked "Git patch validation" {
        git diff --cached --check
    }

    Invoke-Checked "Backend tests" {
        & $pythonExe -m pytest tests/ -q
    }

    Invoke-Checked "Frontend tests" {
        npm.cmd --prefix frontend run test
    }

    Invoke-Checked "Frontend production build" {
        npm.cmd --prefix frontend run build
    }

    Invoke-Checked "GitHub authentication" {
        gh auth status
    }

    Invoke-Checked "Create commit" {
        git commit -m $CommitMessage
    }

    Invoke-Checked "Push feature branch" {
        git push -u origin $branch
    }

    Write-Host "`nCreating GitHub pull request..." -ForegroundColor Cyan

    gh pr create --repo Divya-Madiraju/AgriCloud `
        --base main `
        --head $branch `
        --title $Title `
        --body $Body

    if ($LASTEXITCODE -ne 0) {
        throw "PR creation failed. Check whether a PR already exists."
    }

    $prNumber = gh pr view $branch --repo Divya-Madiraju/AgriCloud --json number --jq ".number"

    if ($LASTEXITCODE -ne 0 -or -not $prNumber) {
        throw "Could not retrieve the created PR number."
    }

    Write-Host "`nWaiting for GitHub Actions checks to appear..." -ForegroundColor Cyan

    $checksFound = $false

    for ($attempt = 1; $attempt -le 30; $attempt++) {
        $checkCountText = gh pr view $prNumber --repo Divya-Madiraju/AgriCloud --json statusCheckRollup --jq ".statusCheckRollup | length"

        if ($LASTEXITCODE -ne 0) {
            throw "Could not retrieve PR check status."
        }

        $checkCount = 0
        $parsed = [int]::TryParse(($checkCountText -join "").Trim(), [ref]$checkCount)

        if ($parsed -and $checkCount -gt 0) {
            $checksFound = $true
            break
        }

        Write-Host "Checks not registered yet. Attempt $attempt of 30. Waiting 10 seconds..."
        Start-Sleep -Seconds 10
    }

    if (-not $checksFound) {
        throw "No CI checks appeared within five minutes. Check GitHub Actions manually."
    }

    Write-Host "`nMonitoring GitHub Actions for PR #$prNumber..." -ForegroundColor Cyan

    gh pr checks $prNumber --repo Divya-Madiraju/AgriCloud --watch

    if ($LASTEXITCODE -ne 0) {
        throw "CI checks did not all pass. Do not merge this PR."
    }

    Write-Host "`nSUCCESS: PR #$prNumber is created and all checks passed." -ForegroundColor Green
    Write-Host "Review and merge it manually on GitHub when ready."
}
catch {
    Write-Host "`nWORKFLOW STOPPED: $_" -ForegroundColor Red
    exit 1
}
