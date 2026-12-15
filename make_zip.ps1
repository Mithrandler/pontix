# Face dist\Pontix.zip din dist\Pontix\ FĂRĂ folderul Pontix-date (datele personale) și verifică rezultatul.
$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot
$src = "dist\Pontix"
$zip = "dist\Pontix.zip"
if (-not (Test-Path "$src\Pontix.exe")) { throw "Lipsește $src\Pontix.exe (build-ul a eșuat?)" }
if (Test-Path $zip) { Remove-Item $zip -Force }
$tmp = Join-Path $env:TEMP ("pontix-zip-" + [guid]::NewGuid().ToString("N"))
try {
    Copy-Item $src "$tmp\Pontix" -Recurse
    foreach ($d in "Pontaj-date","Pontix-date") { Remove-Item "$tmp\Pontix\$d" -Recurse -Force -ErrorAction SilentlyContinue }
    if (Test-Path "docs\CITESTE-MA.txt") { Copy-Item "docs\CITESTE-MA.txt" "$tmp\Pontix\CITESTE-MA.txt" }   # instrucțiuni pentru colegi
    if (Test-Path "docs\Deblocheaza.bat") { Copy-Item "docs\Deblocheaza.bat" "$tmp\Pontix\Deblocheaza.bat" }   # scoate marcajul „descărcat de pe internet” de pe fișiere
    Add-Type -AssemblyName System.IO.Compression.FileSystem
    [IO.Compression.ZipFile]::CreateFromDirectory("$tmp\Pontix", (Join-Path $PWD $zip), [IO.Compression.CompressionLevel]::Optimal, $true)
} finally {
    Remove-Item $tmp -Recurse -Force -ErrorAction SilentlyContinue
}
# verificare: în arhivă nu trebuie să apară nimic din Pontaj-date / Pontix-date
$z = [IO.Compression.ZipFile]::OpenRead((Join-Path $PWD $zip))
try {
    $bad = @($z.Entries | Where-Object { $_.FullName -match "Pontaj-date|Pontix-date" })
    $hasBat = @($z.Entries | Where-Object { $_.FullName -match "^Pontix[\\/]Deblocheaza\.bat$" }).Count -eq 1
    $hasExe = @($z.Entries | Where-Object { $_.FullName -match "^Pontix[\\/]Pontix\.exe$" }).Count -eq 1
} finally { $z.Dispose() }
if ($bad.Count -gt 0) { Remove-Item $zip -Force; throw "Arhiva conținea date (Pontaj-date/Pontix-date) ($($bad.Count) intrări); am șters-o." }
if (-not $hasExe) { throw "Arhiva nu conține Pontix\Pontix.exe." }
if (-not $hasBat) { throw "Arhiva nu conține Pontix\Deblocheaza.bat." }
"OK: $zip ($([math]::Round((Get-Item $zip).Length / 1MB, 1)) MB), fără Pontaj-date / Pontix-date."
