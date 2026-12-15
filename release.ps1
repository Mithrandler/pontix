# Publică o versiune pe GitHub Releases. Folosire: .\release.ps1 [-SkipBuild] [-Notes "text"] [-DryRun]
param(
    [switch]$SkipBuild,
    [string]$Notes = "",
    [switch]$DryRun
)
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $root

$verSrc = Get-Content (Join-Path $root "version.py") -Raw
if ($verSrc -notmatch 'VERSION\s*=\s*"([^"]+)"') { throw "VERSION negasit in version.py" }
$version = $Matches[1]
if ($verSrc -notmatch 'REPO\s*=\s*"([^"]+)"') { throw "REPO negasit in version.py" }
$repo = $Matches[1]
$tag = "v$version"

if (-not $SkipBuild) {
    [Environment]::CurrentDirectory = $root
    cmd /c "cd /d `"$root`" && echo.| `"$root\build.bat`""
    if ($LASTEXITCODE -ne 0) { throw "build.bat a esuat ($LASTEXITCODE)" }
}
$exe = Join-Path $root "dist\Pontix\Pontix.exe"
if (-not $SkipBuild -and (Get-Item $exe).LastWriteTime -lt (Get-Date).AddMinutes(-30)) { throw "Pontix.exe nu pare reconstruit" }
$zip = Join-Path $root "dist\Pontix.zip"
if (-not (Test-Path $zip)) { throw "dist\Pontix.zip lipseste" }
$hash = (Get-FileHash $zip -Algorithm SHA256).Hash.ToLower()
$shaFile = "$zip.sha256"
[System.IO.File]::WriteAllText($shaFile, "$hash  Pontix.zip`n", (New-Object System.Text.UTF8Encoding($false)))
Write-Host "SHA-256: $hash"

$tokFile = Join-Path ([Environment]::GetFolderPath('Desktop')) "git.txt"
if (-not (Test-Path $tokFile)) { throw "lipseste $tokFile" }
$lines = @(Get-Content $tokFile | Where-Object { $_.Trim() -ne "" } | ForEach-Object { $_.Trim() })
# tokenul = linia care arata ca un token GitHub (gho_/ghp_/github_pat_...); altfel ultima linie
$token = @($lines | Where-Object { $_ -match '^(gh[opsur]_|github_pat_)' }) | Select-Object -First 1
if (-not $token -and $lines.Count -gt 0) { $token = $lines[-1] }
if (-not $token) { throw "git.txt nu contine un token" }

function Hide-Token([string]$s) {
    if ($token) { return $s.Replace($token, "***") }
    return $s
}

$headers = @{
    "Authorization"        = "Bearer $token"
    "Accept"               = "application/vnd.github+json"
    "X-GitHub-Api-Version" = "2022-11-28"
}
$ua = "pontix-release"
$api = "https://api.github.com/repos/$repo"

try {
    $exists = $false
    try {
        Invoke-RestMethod -Uri "$api/releases/tags/$tag" -Headers $headers -UserAgent $ua -Method Get | Out-Null
        $exists = $true
    } catch {
        $code = $null
        if ($_.Exception.Response) { $code = [int]$_.Exception.Response.StatusCode }
        if ($code -ne 404) { throw }
    }
    if ($exists) { throw "tag $tag exista deja, mareste VERSION in version.py" }

    if ($DryRun) {
        Write-Host "[DryRun] Ar crea release $tag in $repo cu Pontix.zip si Pontix.zip.sha256. Nimic trimis."
        return
    }

    $body = @{
        tag_name         = $tag
        name             = "Pontix $version"
        body             = $Notes
        draft            = $false
        prerelease       = $false
        target_commitish = "main"
    } | ConvertTo-Json
    $rel = Invoke-RestMethod -Uri "$api/releases" -Headers $headers -UserAgent $ua -Method Post `
        -ContentType "application/json; charset=utf-8" -Body ([System.Text.Encoding]::UTF8.GetBytes($body))

    $upload = ($rel.upload_url -replace '\{.*$', '')
    Invoke-RestMethod -Uri "${upload}?name=Pontix.zip" -Headers $headers -UserAgent $ua -Method Post `
        -ContentType "application/zip" -InFile $zip | Out-Null
    Invoke-RestMethod -Uri "${upload}?name=Pontix.zip.sha256" -Headers $headers -UserAgent $ua -Method Post `
        -ContentType "text/plain" -InFile $shaFile | Out-Null
    Write-Host "Publicat: $($rel.html_url)"
} catch {
    Write-Host (Hide-Token ("EROARE: " + $_.Exception.Message))
    exit 1
}
