param([string]$Destination = (Join-Path $env:USERPROFILE 'Desktop\CCT'))
$ErrorActionPreference = 'Stop'
$Repo = 'https://github.com/vesdf/CCTdetectandRecon.git'
Get-Command git -ErrorAction Stop | Out-Null
if (Test-Path -LiteralPath (Join-Path $Destination '.git')) {
    $Origin = git -C $Destination remote get-url origin
    if ($LASTEXITCODE -ne 0 -or $Origin -notin @($Repo, $Repo.Substring(0,$Repo.Length-4), 'git@github.com:vesdf/CCTdetectandRecon.git')) {
        throw 'Unexpected origin. No changes made.'
    }
    $Branch = git -C $Destination branch --show-current
    $Dirty = git -C $Destination status --porcelain
    if ($LASTEXITCODE -ne 0 -or $Branch -ne 'main' -or $Dirty) {
        throw 'Local changes or another branch detected. No changes made.'
    }
    git -C $Destination pull --ff-only origin main
} else {
    if ((Test-Path -LiteralPath $Destination) -and (Get-ChildItem -LiteralPath $Destination -Force)) {
        throw 'Destination is not empty. No files overwritten.'
    }
    git clone --branch main $Repo $Destination
}
if ($LASTEXITCODE -ne 0) { throw 'Git sync failed.' }
Set-Location -LiteralPath $Destination
git log -1 --oneline
if (Get-Command code -ErrorAction SilentlyContinue) { code .\CCT.code-workspace }
