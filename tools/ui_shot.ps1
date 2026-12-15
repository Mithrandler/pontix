# Captură de ecran a interfeței (Edge headless) cu API-ul mock, fără să pornești aplicația și fără server.
#   powershell -File tools\ui_shot.ps1 -Route home -Size 1000,700 -Out C:\tmp\azi.png
# Route: orice ia `window.__goto(route)` din aplicație (contractul noii interfețe) sau, pentru UI-ul vechi,
#        home | cal | yr | sum | set. Pentru submeniuri: ex. "stats/zile".
param(
  [string]$Route = "home",
  [string]$Size = "1000,700",
  [string]$Out = "$env:TEMP\pontaj-shot.png",
  [switch]$Regen,          # regenerează data.json din controller
  [switch]$Animations,     # lasă animațiile pornite (implicit sunt oprite ca să iasă cadre stabile)
  [switch]$Check           # nu face captură: verifică dacă vreun element derulează / își taie conținutul pe verticală
)
# -Check afișează „OK <ruta> <dimensiune>” sau lista elementelor care depășesc. Regula UI: fără scroll la 704,500
# (zona utilă a ferestrei minime 720×540 din app.py, fără bara de titlu) și la 984,660 (fereastra implicită 1000×700).
$ErrorActionPreference = "Stop"
$root = Split-Path $PSScriptRoot -Parent
$mockDir = Join-Path $PSScriptRoot "mock"; New-Item -ItemType Directory $mockDir -Force | Out-Null
$data = Join-Path $mockDir "data.json"
if ($Regen -or -not (Test-Path $data)) { python -I (Join-Path $PSScriptRoot "gen_mock_data.py") $data | Out-Null }
$enc = New-Object System.Text.UTF8Encoding($false)
$html = [IO.File]::ReadAllText((Join-Path $root "web\index.html"), $enc)
$json = [IO.File]::ReadAllText($data, $enc)
$base = "file:///" + ((Join-Path $root "web").Replace("\", "/")) + "/"
$mock = @"
<script>
const DATA = $json;
window.pywebview = { api: new Proxy({
  state: async()=>DATA.state, month: async()=>DATA.month, dashboard: async()=>DATA.dashboard, settings: async()=>DATA.settings,
  year: async()=>DATA.year, day: async()=>DATA.day, prior_list: async()=>DATA.prior, prior_suggest: async()=>({ok:true,target_min:8160}),
  toggle: async()=>({ok:true,state:DATA.state}),
  update_status: async()=>DATA.update, update_check_now: async()=>DATA.update,
  update_apply_now: async()=>({ok:true}), }, { get: (t, k) => t[k] || (async()=>({ok:true})) }) };
window.addEventListener('load', ()=>{ setTimeout(()=>{ window.dispatchEvent(new Event('pywebviewready')); setTimeout(()=>{
  const r = decodeURIComponent(location.hash.slice(1));
  if (window.__goto) window.__goto(r); else if (['cal','yr','sum','set'].includes(r) && window.setView) setView(r);
}, 900); }, 50); });
</script>
"@
if ($Check) { $mock += @"
<script>
window.addEventListener('load', ()=>{ setTimeout(()=>{
  const bad = [], name = e => e.tagName.toLowerCase() + (e.id ? '#' + e.id : '') + (e.className && typeof e.className === 'string' ? '.' + e.className.trim().split(/\s+/).join('.') : '');
  for (const e of document.querySelectorAll('body *')) {
    if (e.closest('[hidden], .setup, #tip, .toast, svg, [data-scroll-ok]') || e.tagName === 'TEXTAREA' || e.offsetParent === null) continue;   // data-scroll-ok = excepție aprobată (lista de pontări din panoul zilei)
    const cs = getComputedStyle(e);
    if (e.scrollHeight > e.clientHeight + 2 && cs.overflowY !== 'visible') bad.push(name(e) + ' ' + e.scrollHeight + '>' + e.clientHeight);
  }
  if (document.documentElement.scrollHeight > innerHeight + 2) bad.push('document ' + document.documentElement.scrollHeight + '>' + innerHeight);
  if (bad.length) bad.push('(viewport ' + innerWidth + 'x' + innerHeight + ')');
  const p = document.createElement('pre'); p.id = '__ovf'; p.textContent = bad.length ? bad.join('\n') : 'OK'; document.body.appendChild(p);
}, 2500); });
</script>
"@ }
$freeze = if ($Animations) { "" } else { "<style>*{animation:none!important;transition:none!important}</style>" }
$html = $html -replace "<head>", "<head><base href=`"$base`">"
$html = $html.Replace("</head>", "$freeze</head>").Replace("</body>", "$mock</body>")
$mockHtml = Join-Path $mockDir ("mock-" + [IO.Path]::GetFileNameWithoutExtension($Out) + ".html")   # unic per captură (rulări în paralel)
[IO.File]::WriteAllText($mockHtml, $html, $enc)
$edge = @("C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe", "C:\Program Files\Microsoft\Edge\Application\msedge.exe") | Where-Object { Test-Path $_ } | Select-Object -First 1
if (-not $edge) { throw "Edge nu a fost găsit" }
$url = "file:///" + $mockHtml.Replace("\", "/") + "#" + [uri]::EscapeDataString($Route)
if ($Check) {
  $ErrorActionPreference = "Continue"
  # în modul --dump-dom fereastra headless are „chrome” (24×92 px); mărim fereastra ca viewport-ul să fie exact -Size
  $wh = $Size.Split(","); $win = "$([int]$wh[0] + 24),$([int]$wh[1] + 92)"
  $dom = & $edge --headless=new --disable-gpu --hide-scrollbars --window-size=$win --virtual-time-budget=8000 --dump-dom $url 2>$null | Out-String
  Remove-Item $mockHtml -ErrorAction SilentlyContinue
  $m = [regex]::Match($dom, '<pre id="__ovf">([\s\S]*?)</pre>')
  $r = if ($m.Success) { [Net.WebUtility]::HtmlDecode($m.Groups[1].Value).Trim() } else { "EROARE: verificarea nu a rulat" }
  if ($r -eq "OK") { "OK      $Route $Size" } else { "DEPASESTE $Route $Size`n  " + ($r -replace "`n", "`n  ") }
  exit 0
}
if (Test-Path $Out) { Remove-Item $Out -Force }
$ErrorActionPreference = "Continue"      # Edge scrie mesajul „bytes written" pe stderr
& $edge --headless=new --disable-gpu --hide-scrollbars --window-size=$Size --virtual-time-budget=6000 "--screenshot=$Out" $url 2>$null | Out-Null
Remove-Item $mockHtml -ErrorAction SilentlyContinue
$ErrorActionPreference = "Stop"
if (-not (Test-Path $Out)) { throw "Captura nu s-a făcut" }
"OK: $Out"
