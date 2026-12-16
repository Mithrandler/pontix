# Verificare completă „totul încape”: rulează ui_shot.ps1 -Check pe toate ecranele × mărimi × limbi (în paralel).
#   powershell -File tools\ui_matrix.ps1                      # tot
#   powershell -File tools\ui_matrix.ps1 -Only calendar       # doar cazurile al căror nume conține „calendar”
#   powershell -File tools\ui_matrix.ps1 -Sizes "804,560;984,660" -Langs ro   # doar unele mărimi / limbi (separate cu ;)
# Mărimi = zona utilă a ferestrei: 804×560 = minimul 820×600 din app.py (decis 16.12), 984×660 = fereastra implicită 1000×700.
# Ieșire: doar ce DEPĂȘEȘTE (+ rezumat). Cod de ieșire 1 dacă există probleme.
param(
  [string]$Only = "",
  [string]$Sizes = "804,560;884,600;984,660;1184,760;1400,900;1900,1000",
  [string]$Langs = "ro;en",
  [int]$Parallel = 6
)
$ErrorActionPreference = "Stop"
$SizeList = @($Sizes -split ";" | Where-Object { $_ }); $LangList = @($Langs -split "[;,]" | Where-Object { $_ })
$shot = Join-Path $PSScriptRoot "ui_shot.ps1"
$tmp = Join-Path $env:TEMP ("pontix-matrix-" + [guid]::NewGuid().ToString("N").Substring(0, 8))
New-Item -ItemType Directory $tmp | Out-Null

# cazuri: nume, rută, argumente suplimentare pentru ui_shot
$cases = [System.Collections.ArrayList]::new()
function Add-Case($n, $r, $a = @()) { [void]$cases.Add(@{ n = $n; r = $r; a = $a }) }
Add-Case "home" "home"
foreach ($s in "REST", "CD", "NONE") { Add-Case "home-$s" "home" @("-St", $s) }
Add-Case "home-numelung" "home" @("-Name", "Alexandru-Constantin Popescu-Ionescu")
foreach ($v in "luna", "saptamana", "zi", "an") { Add-Case "calendar/$v" "calendar/$v" }
foreach ($v in "luna", "saptamana") { Add-Case "calendar/$v+zi" "calendar/$v" @("-Day", "2026-11-26") }
Add-Case "calendar/zi+familie" "calendar/zi" @("-Day", "2026-11-27")
foreach ($v in "prezentare", "zile") { Add-Case "stats/$v" "stats/$v" }
foreach ($c in "cron", "diff", "evol", "pauze") { Add-Case "stats/grafice-$c" "stats/grafice" @("-Click", "#v-stats [data-id=$c]") }
foreach ($s in "conexiune", "program", "inceput", "concediu", "prior", "mementouri", "finalzi", "aplicatie") { Add-Case "settings/$s" "settings/$s" }
foreach ($h in "pontez", "cifre", "greseli", "notificari") {
  foreach ($i in 0..4) { Add-Case "help/$h-q$i" "help/$h" @("-Click", ".hq:nth-child($($i + 1)):not(.on) .hq-b") }
}
Add-Case "despre-licenta" "help" @("-Click", ".abt-l [data-a=lic]")
Add-Case "despre-componente" "help" @("-Click", ".abt-l [data-a=parts]")
if ($Only) { $cases = @($cases | Where-Object { $_.n -like "*$Only*" }) }

$jobs = foreach ($c in $cases) { foreach ($sz in $SizeList) { foreach ($l in $LangList) { @{ c = $c; s = $sz; l = $l } } } }
$k = 0; $running = @()
$all = foreach ($j in $jobs) {
  $k++
  $id = "{0:D4}" -f $k
  $out = Join-Path $tmp "$id.txt"
  $argList = @("-NoProfile", "-ExecutionPolicy", "Bypass", "-File", "`"$shot`"", "-Route", $j.c.r, "-Size", "`"$($j.s)`"", "-Lang", $j.l, "-Check", "-Out", "`"$tmp\$id.png`"") +
             ($j.c.a | ForEach-Object { if ($_ -match '\s|"|\[|\]|#') { '"' + ($_ -replace '"', '\"') + '"' } else { $_ } })
  while (@($running | Where-Object { -not $_.HasExited }).Count -ge $Parallel) { Start-Sleep -Milliseconds 200 }
  $running += Start-Process powershell -ArgumentList $argList -NoNewWindow -PassThru -RedirectStandardOutput $out -RedirectStandardError (Join-Path $tmp "$id.err")
  @{ id = $id; name = "$($j.c.n) $($j.s) $($j.l)"; out = $out }
}
$running | ForEach-Object { $_.WaitForExit() }

$bad = 0
foreach ($r in $all) {
  $txt = if (Test-Path $r.out) { (Get-Content $r.out -Raw -Encoding UTF8) } else { "" }
  if ($txt -match '^\s*OK\s') { continue }
  $bad++
  "DEPASESTE  $($r.name)"
  ($txt -split "`r?`n" | Select-Object -Skip 1 | Where-Object { $_.Trim() -and $_ -notmatch '^\s*\(viewport' }) | ForEach-Object { "    " + $_.Trim() }
  if (-not $txt.Trim()) { "    (fără rezultat: " + ((Get-Content (Join-Path $tmp "$($r.id).err") -Raw -ErrorAction SilentlyContinue) -replace '\s+', ' ').Trim() + ")" }
}
Remove-Item $tmp -Recurse -Force -ErrorAction SilentlyContinue
"---"
"Verificate: $($all.Count)   Cu probleme: $bad"
if ($bad) { exit 1 }
